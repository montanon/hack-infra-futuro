# HIF-147: plan de trabajo para el agente evaluador SEIA

- Fecha: 2026-12-06
- Estado: v3. Reemplaza el loop abortado (run `wf_a195fbceb50ff3fd`, iteraciones 1-3).
- Cambios desde v2 (decisiones del usuario):
  - El tope por corrida del agente es **3.000.000 tokens en total**, no 600.000
    (`PLATFORM_SEIA_EVALUATOR_MAX_TOTAL_TOKENS`, por defecto `3_000_000`; ADR-0035).
  - Cada request tiene un límite de entrada de **900.000 tokens**
    (`PLATFORM_SEIA_EVALUATOR_MAX_REQUEST_INPUT_TOKENS`), dentro del máximo de entrada de
    GPT-6 Luna (922.000).
  - **Se descarta la división por capítulo (F2).** La ronda 1 es una sola llamada con GPT-6 Luna
    (128k tokens de salida); solo si la línea base muestra que no cubre todos los capítulos se
    vuelve a planificar.
- Branch: `feat/hif-147-seia-evaluator-agent` (PR borrador #165, base `alonso`)

## 1. Dónde estamos

Las tres iteraciones corrieron con Velum `inkling-2-mini`, siempre con la misma entrada (la DIA de
ST5 congelada, sha256 `01654d44…6474c`). Las métricas son las de `eval/metrics-definition.md`
(versión vieja, con el defecto de la sección 2):

| Iteración | Observaciones | Recall detectable | Recall juicio experto | Precisión | Resultado |
|---|---|---|---|---|---|
| 1 | 16 | 0,077 | 0,010 | 0,188 | ok |
| 2 | 64 (19 duplicadas) | 0,269 | 0,082 | 0,234 | ok |
| 3 | — | 0 | 0 | — | falla: el modelo respondió en texto plano 3 veces en vez de la salida estructurada |

El detalle está en `hif-147-seia-evaluator-iterations.md` y la revisión en
`hif-147-seia-evaluator-review-parallel.md`.

## 2. Por qué paramos el loop

1. **Todo lo que se corrigió fue el prompt.** La definición pasó de 396 a 703 líneas y el Python
   solo creció 16 líneas.
2. **El problema de fondo es la arquitectura.** Una sola llamada lee ~300k tokens, hace de ~15
   organismos y devuelve el ICSARA entero. Inkling tiene un tope de 16.384 tokens de salida y un
   ICSARA real (~125 observaciones) necesita ~15k-17k. La falla de la iteración 3 es probablemente
   eso (confianza media, porque no se registraba el uso de tokens).
3. **La métrica castigaba dividir observaciones**, que es exactamente lo que le pedíamos al agente.
4. **Hay sobreajuste.** El checklist de la §11 de la definición parafrasea lo que el agente no
   encontró en ST5. Por eso ST5 quedó como caso de desarrollo.

## 3. Reglas de trabajo

- **Una hipótesis por iteración.** Cada una registra hipótesis → cambio → resultado.
- **Diagnóstico antes de edición.** Ante una falla o una corrida sin salida, primero se miran el
  uso de tokens, el `finish_reason` y los reintentos.
- **Presupuesto de prompt.** La definición `.md` no crece en líneas netas. El conocimiento por
  capítulo o tema va a skills que se cargan solo cuando hacen falta.
- **Cortes duros contra loops infinitos:**
  - Por corrida del agente: un tope de **3.000.000 tokens en total**, sumando entrada, salida y
    reintentos de todas las llamadas (`UsageLimits(total_tokens_limit=3_000_000)`, configurable
    con `PLATFORM_SEIA_EVALUATOR_MAX_TOTAL_TOKENS`). Si se pasa, la corrida termina con un error
    tipado y no se reintenta.
  - Por request: un límite de entrada de 900.000 tokens
    (`PLATFORM_SEIA_EVALUATOR_MAX_REQUEST_INPUT_TOKENS`, máximo 922.000).
  - Por bloque de refinamiento: máximo **3 iteraciones**, y un corte si el recall detectable no
    sube al menos 0,05 en dos iteraciones seguidas. Al cortar se vuelve a planificar, nunca se
    sigue solo.
  - El fixer no tiene reintentos ilimitados: si los tests no pasan después de 2 intentos, se
    detiene y reporta.
- **Separación de roles.** El evaluador ve el gold. El fixer solo recibe clases de error
  parafraseadas. Nada de un caso de test entra a la carpeta del agente, y se revisa con grep en
  cada iteración.
- **Comparaciones justas:** mismo commit, misma entrada, misma métrica y un evaluador nuevo.
- **Commit y push** después de cada paso.

## 4. Fases

### F0. Medir y corregir la métrica
- `run-meta.json` registra, sin contenido, `result.usage()` (requests y tokens de entrada, salida
  y razonamiento), `finish_reason` y el tiempo por request.
- Métrica nueva:
  - **Dividir una observación del SEA en varias está permitido.** Las observaciones extra que
    calzan con una fila del gold ya acertada se cuentan aparte como duplicadas y no bajan la
    precisión.
  - La precisión se reporta por separado para las categorías formales y para
    `aclaracion_o_estudio`. El objetivo aplica a las formales.
- Ahorrar tokens no es prioridad, porque los modelos son baratos. Lo único que importa es el tope
  de 3,0M tokens por corrida.
- Se vuelven a puntuar las iteraciones 1 y 2 y se diagnostica la 3 con datos.

### F1. Capa de modelos y ejecución en producción
- **Responses API para todo; nada de Chat Completions.** Es un proceso productivo sin supervisión.
- No se agrega otro proveedor. Se generaliza la función de HIF-109 para que reciba una
  configuración de endpoint (`base_url`, key, modelo, timeout, reintentos, esfuerzo de
  razonamiento):
  - **OpenAI `gpt-6-luna`** (`https://api.openai.com/v1`): se prueba primero.
  - **Velum `inkling-2-mini`** (`https://inkling.velum.sh/v1`): es la preferida a mediano plazo.
    Se apagan las funciones exclusivas de OpenAI en Responses (respuestas guardadas, razonamiento
    cifrado) y se verifica `/v1/responses` en vivo. Si no funciona, se reporta, sin volver en
    silencio a Chat Completions.
- Variables:
  - `PLATFORM_LLM_PROVIDER` (`velum` | `openai`).
  - `PLATFORM_OPENAI_API_KEY` y, opcionales, `PLATFORM_OPENAI_MODEL`, `_BASE_URL`,
    `_TIMEOUT_SECONDS`, `_MAX_RETRIES` y `_REASONING_EFFORT`.
  - `PLATFORM_VELUM_*` siguen igual.
  - Todas van a `.env.sample`.
- **Tiempos altos:** cada request tiene un timeout alto (orden de 15 minutos) y la corrida un
  plazo total con `asyncio.timeout` (orden de 60 minutos). Los valores exactos se fijan con los
  datos de F0.
- **Infraestructura:** una corrida dura 15-25 minutos y no puede ir como request HTTP síncrono.
  El ALB no define `idle_timeout` en `infra/alb.tf`, así que usa el de AWS, 60 s, y cortaría
  cualquier request largo. Subir ese timeout no es la solución. La corrida va como **trabajo en
  segundo plano** con un registro de estado (en el diseño de datos, §5.9 `checker_run.status`):
  - la API crea el trabajo y responde 202;
  - un worker lo ejecuta;
  - la UI consulta el estado.

  Un deploy reinicia las tareas ECS, así que el trabajo tiene que ser reanudable o reintentable
  sin duplicar resultados. Se puede seguir el patrón del worker de notificaciones (HIF-115,
  `SKIP LOCKED`). **Esto queda fuera de F1:** F1 deja el agente invocable desde un worker. El
  endpoint y el worker son un issue aparte, coordinado con Seba.
- La ronda 1 no llama a la tool de similares mientras sea el placeholder. `dev` ya tiene
  `services/similares.py` (HIF-46), y conectarlo es parte de F3.
- Hecho cuando: hay tests sin red de ambas configuraciones y del selector, y una prueba en vivo
  con salida estructurada en cada endpoint.

### F2. Evaluar por partes: una llamada por capítulo del ICSARA (descartada en v3)
El usuario descartó esta fase: la ronda 1 es una sola llamada con GPT-6 Luna. Se conserva el
texto de v2 como referencia, por si la línea base muestra que hace falta.

- Un mapa determinista enruta las secciones de la DIA a los 11 capítulos del ICSARA de una DIA.
  Cada llamada recibe solo sus secciones y el skill de su capítulo.
- Las llamadas corren en paralelo con un semáforo. La numeración y la unión se hacen en código.
- Al final, una pasada corta de consistencia entre capítulos trabaja sobre un resumen de cifras
  clave, sin el expediente crudo.
- El expediente se pasa como Markdown, no como JSON con `\n` escapados.
- El checklist de la §11 sale de la definición y se reparte en skills por capítulo, generalizado
  y sin detalles de ST5.
- Todas las llamadas de una corrida comparten el tope de 3,0M tokens.
- Hecho cuando: Luna (y Velum, si F1 lo valida) corren con el mismo commit y la misma entrada, y
  un evaluador nuevo los puntúa con la métrica de F0.

### F3. Datos: desarrollo, test y casos bajo demanda
- **Desarrollo:** ST5, con la que se afina.
- **Test limpio:** al menos un caso sin tocar. Cerrillos no sirve como entrada porque faltan sus
  capítulos de la DIA. Candidatas: 3 a 5 DIAs aprobadas de data centers de la RM (hay 26 en
  e-SEIA, 18 aprobadas); después, una rechazada y una no admitida.
- **Casos bajo demanda, sin contaminar el contexto** (por ejemplo, una planta solar):
  - Una tool de recuperación devuelve resúmenes comprimidos de casos afines solo cuando el agente
    los pide para un capítulo o una necesidad especial.
  - No entran al prompt base.
  - Tienen tope de tamaño por resultado (por ejemplo, ~400 palabras por caso).
  - Respetan la lista de exclusión de casos de test y el corte `filed_before` (HIF-161).
  - Fuente: los paquetes de contexto dentro de la carpeta del agente (empaquetados en la imagen)
    o el servicio de similares de `dev`.
  - Los casos se extraen de `data/seia` con un script que escribe el resumen, nunca el texto
    crudo.
- **Unidades de test por capítulo:** pares (sección de la DIA, observaciones del capítulo) de
  varios proyectos.
- El caso de test solo se corre en hitos, nunca dentro del loop del fixer.

### F4. Refinamiento con reglas
- Bloques de máximo 3 iteraciones, con las reglas de la sección 3.
- Orden de las mejoras:
  1. Enrutamiento y skills por capítulo.
  2. Redacción del prompt.
  3. Recién después, personas por organismo (municipalidad, DGA, SEREMIs), si el recall de
     juicio experto sigue bajo.

### F5. Contratos con Seba (antes de la ronda 2)
"S5" es la sección 5.7 del diseño de datos (`docs/design/data-model.md`, HIF-64,
`hif_db/models/evaluation.py`): las tablas `icsara`, `observation`, `pronouncement`,
`observation_attribution`, `adenda` y `pas`. Hay que acordar con Seba
(`hif-147-seia-evaluator-review-parallel.md` §4 P1 y §5):

1. **Identidad de una observación.** S5 usa:
   - `obs_key` (`R1-C1-001`);
   - `chapter_no` como texto (`"1"`, `"XVII"` para un EIA);
   - `chapter_title`;
   - `number` como texto (`"10.7"`).

   El agente hoy usa un `number` entero y un capítulo en texto libre, así que no hay forma de
   cruzar ambos.
2. **Respuestas de la Adenda por observación.** S5 guarda la Adenda a nivel de documento. La UI
   del titular (HIF-142) recoge una respuesta por observación, pero no hay tabla para eso.
3. **PAC y pronunciamientos como entrada de la ronda 2.** Sin la PAC, la ronda 2 no puede
   reproducir unas 20 de las 46 observaciones del ICSARA complementario de ST5.
4. **El kernel manda.** El agente debe recibir los movimientos permitidos (`/api/cases/{id}/moves`)
   y no proponer un ICSARA que el kernel no permite. Hoy re-deduce el régimen desde texto libre.
5. **Un solo vocabulario:**
   - tipos de observación: hoy hay tres taxonomías (agente, gold y similares);
   - resultados del ICE: `favorable` frente a `recommends_approval`.
6. **Las corridas del agente son filas `checker_run` / `finding`** (§5.9) y se ejecutan como
   trabajos en segundo plano.

### F6. Ronda 2
- Solo cuando la ronda 1 pase su objetivo en el caso de test limpio.

## 5. Infraestructura (estado)
- **En el repo (`alonso`, ya mergeado aquí):**
  - Secretos: `PLATFORM_OPENAI_API_KEY` → `hif/openai-api-key` y `PLATFORM_VELUM_API_KEY` →
    `hif/velum-labs-api-key` (`infra/variables.tf`, `app_secrets`).
  - Variables: `PLATFORM_LLM_PROVIDER=velum` y `PLATFORM_OPENAI_MODEL=gpt-6-luna`
    (`infra/app_env.tf`).
- **En AWS:** el usuario cargó los valores. Hay que confirmar que los nombres sean exactamente
  `hif/openai-api-key` y `hif/velum-labs-api-key`. Si un secreto existe sin el prefijo `hif/`,
  Terraform crea otro con un placeholder y ECS inyecta el placeholder.
- **Pendiente para producción:** el endpoint asíncrono y el worker (F1, issue aparte).
- **Local:** `PLATFORM_OPENAI_API_KEY` está en el `.env` principal.

## 6. Ejecución
1. Revisión adversarial de este plan por otro agente. Sus hallazgos se integran antes de lanzar.
2. Un workflow con F0 + F1, con la primera corrida en GPT-6 Luna.
3. ~~Un workflow con F2~~: descartado en v3; tras F0 + F1 vienen las corridas de línea base con
   GPT-6 Luna (entrada completa y deduplicada, dos corridas cada una, mismo commit).
4. F3, F4 y F5 en paralelo según los datos disponibles. F5 depende de Seba.
