# HIF-147: plan de trabajo para el agente evaluador SEIA

- Fecha: 2026-12-06
- Estado: propuesta. Reemplaza el loop de evaluación abortado (run `wf_a195fbceb50ff3fd`, iteraciones 1-3).
- Branch: `feat/hif-147-seia-evaluator-agent` (PR borrador #165, base `alonso`)

## 1. Dónde estamos

Las tres iteraciones corrieron con Velum `inkling-2-mini`, siempre con la misma entrada (DIA de
ST5 congelada, sha256 `01654d44…6474c`):

| Iteración | Observaciones | Recall detectable | Recall juicio experto | Precisión | Resultado |
|---|---|---|---|---|---|
| 1 | 16 | 0,077 | 0,010 | 0,188 | ok |
| 2 | 64 (19 duplicadas) | 0,269 | 0,082 | 0,234 | ok |
| 3 | — | 0 | 0 | — | falla: el modelo respondió texto plano 3 veces en vez de la salida estructurada |

Las métricas vienen de `eval/metrics-definition.md`, una versión que tiene el defecto descrito en
la sección 2. Detalle por iteración en `hif-147-seia-evaluator-iterations.md`; revisión en
`hif-147-seia-evaluator-review-parallel.md`.

## 2. Por qué paramos el loop

1. **Todas las correcciones fueron texto de prompt.** La definición pasó de 396 a 703 líneas y el
   Python creció 16 líneas. El prompt se infla y el problema de fondo no cambia.
2. **El cuello de botella es la arquitectura.** Una sola llamada lee ~300k tokens, hace de ~15
   organismos y devuelve el ICSARA entero. Inkling tiene un tope de 16.384 tokens de salida, y un
   ICSARA real (~125 observaciones) necesita ~15k-17k. La falla de la iteración 3 es
   probablemente eso (confianza media; no se registraba el uso de tokens).
3. **La métrica castiga lo que pedimos.** Si el agente divide una observación del SEA en tres,
   cuenta 1 acierto y 2 inventadas. El fixer optimizaba contra una métrica equivocada.
4. **Sobreajuste.** El checklist de la sección 11 de la definición parafrasea las observaciones
   de ST5 que el agente no encontró. ST5 es ahora caso de desarrollo; sus puntajes no son un
   resultado.

## 3. Reglas de trabajo (para cualquier agente o persona)

- **Una hipótesis por iteración.** Cada iteración registra: hipótesis → cambio → resultado. Si
  el cambio no tiene una hipótesis medible, no se hace.
- **Diagnosticar antes de editar.** Si una corrida falla o no tiene salida, primero se miran el
  uso de tokens, el `finish_reason` y los reintentos. Recién después se toca el prompt.
- **Presupuesto de prompt.** La definición `.md` no crece en líneas netas. El conocimiento por
  capítulo o tema va a skills que se cargan solo cuando hacen falta.
- **Regla de corte.** Máximo 3 iteraciones por bloque de cambios. El loop para si el recall
  detectable no sube al menos 0,05 en dos iteraciones seguidas, y se vuelve a planificar.
- **Separación de roles.** El evaluador ve el gold. El fixer recibe solo clases de error
  parafraseadas, nunca el texto del gold. Ningún dato de un caso de test entra en la carpeta del
  agente (se revisa con grep en cada iteración).
- **Comparaciones justas.** Mismo commit, misma entrada, misma métrica, evaluador nuevo.
- **Todo se commitea y pushea** en la branch del feature después de cada paso.

## 4. Fases

### F0. Medir y corregir la métrica (antes de cualquier ajuste)
- Registrar `result.usage()` (requests, tokens de entrada, salida y razonamiento), `finish_reason`
  y tiempo por request en `run-meta.json`, sin contenido.
- Métrica nueva:
  - Crédito muchos a uno: las observaciones extra que calzan con una fila del gold ya acertada
    cuentan como duplicadas y quedan fuera del denominador de precisión.
  - La precisión se reporta por separado para las categorías formales y para
    `aclaracion_o_estudio`. El objetivo de precisión aplica solo a las formales.
- Volver a puntuar las iteraciones 1 y 2 con la métrica nueva.
- Hecho cuando: el log de iteraciones tiene las filas 1-2 repuntuadas y la iteración 3 tiene un
  diagnóstico con datos.

### F1. Capa de modelos: Responses API, una función y dos configuraciones
- Producción sin supervisión: **nada de Chat Completions**. Todo pasa por `OpenAIResponsesModel`.
- No se agrega otro proveedor. Se generaliza la función de HIF-109 para que reciba una
  configuración de endpoint (`base_url`, key, modelo, timeout, reintentos, esfuerzo de
  razonamiento):
  - OpenAI: `https://api.openai.com/v1`, `gpt-6-luna`. **Es la primera que se prueba.**
  - Velum: `https://inkling.velum.sh/v1`, `inkling-2-mini`. Es la preferida a mediano plazo.
- Para Velum se apagan las funciones exclusivas de OpenAI en Responses (respuestas guardadas,
  razonamiento cifrado) y se verifica `/v1/responses` en vivo. Si no funciona, se reporta, sin
  volver en silencio a Chat Completions.
- Variables:
  - `PLATFORM_LLM_PROVIDER` (`velum` | `openai`).
  - `PLATFORM_OPENAI_API_KEY`, más opcionales `PLATFORM_OPENAI_MODEL`, `_BASE_URL`,
    `_TIMEOUT_SECONDS`, `_MAX_RETRIES` y `_REASONING_EFFORT`.
  - Las `PLATFORM_VELUM_*` siguen como están.
  - Se agregan a `.env.sample`.
- Límites explícitos: `max_tokens`, límites de tokens en `UsageLimits` y un plazo total con
  `asyncio`. La ronda 1 no llama a la tool de similares mientras sea un placeholder que siempre
  responde "no disponible".
- GPT-6 Luna (página oficial, 2026-12-06):
  - Contexto de 1.050.000 tokens, con entrada máxima de 922.000 y salida máxima de 128.000.
  - Precio: US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida.
  - Sobre 272k tokens de entrada la tarifa sube (2x la entrada, 1,5x la salida). Una corrida
    completa de ST5 cuesta unos US$ 0,07.
- Hecho cuando: hay tests sin red de ambas configuraciones y del selector, y una prueba en vivo
  con salida estructurada en cada endpoint.

### F2. Evaluar por partes: una llamada por capítulo del ICSARA
- Un mapa determinista enruta las secciones de la DIA a los 11 capítulos del ICSARA de una DIA.
  Cada llamada recibe solo sus secciones y el skill de su capítulo.
- Las llamadas corren en paralelo con un semáforo. La numeración y la unión se hacen en código.
  Al final, una pasada corta de consistencia entre capítulos trabaja sobre un resumen de cifras
  clave, sin el expediente crudo.
- El expediente se pasa como Markdown, no como JSON con `\n` escapados.
- El checklist de la sección 11 sale de la definición y se reparte en skills por capítulo,
  generalizado (sin detalles de ST5).
- Ventajas:
  - Ninguna llamada se acerca al tope de salida.
  - La cobertura de capítulos queda garantizada por construcción.
  - Cada llamada lee menos.
  - Las partes se pueden reutilizar en otros tipos de proyecto.
- Hecho cuando: Luna y Velum corren con el mismo commit y la misma entrada, cada uno puntuado por
  un evaluador nuevo con la métrica de F0.

### F3. Datos: separar desarrollo de test
- **Desarrollo:** ST5, con la que se afina.
- **Test limpio:** se necesita al menos un caso sin tocar. Cerrillos no sirve como entrada porque
  faltan sus capítulos de la DIA. Candidatas: 3 a 5 DIAs aprobadas de data centers de la RM
  (hay 26 en e-SEIA, 18 aprobadas), descargadas a mano a `data/seia`, y después una rechazada y
  una no admitida.
- **Unidades de test por capítulo:** los pares (sección de la DIA, observaciones del capítulo)
  de varios proyectos dan más ejemplos y menos sobreajuste a un solo proyecto.
- El caso de test se corre solo en hitos, nunca dentro del loop del fixer.

### F4. Refinamiento con reglas
- Bloques de máximo 3 iteraciones, con las reglas de la sección 3, usando Luna (y Velum cuando
  ambas configuraciones funcionen).
- Orden de mejoras:
  1. Calidad del enrutamiento y de los skills por capítulo.
  2. Redacción del prompt.
  3. Recién después, personas por organismo (municipalidad, DGA, SEREMIs), si el recall de
     juicio experto sigue bajo.

### F5. Contratos con Seba (antes de construir la ronda 2)
La revisión paralela (sección 5) encontró 6 diferencias con el modelo S5 (HIF-64) y con el kernel:
- claves y numeración de las observaciones;
- el campo de capítulo;
- el padre de la ronda 2;
- las respuestas de la Adenda;
- la entrada de PAC;
- cómo se relacionan el veredicto y las "rondas restantes" con las transiciones del kernel.

Hay que acordarlas con Seba. La ronda 2 no puede reproducir ~43 % de un ICSARA complementario
real sin la PAC.

### F6. Ronda 2
- Solo después de que la ronda 1 pase su objetivo en el caso de test limpio.

## 5. Infraestructura (estado)
- Ya está en `alonso`, y se mergeó a esta branch:
  - el secreto `PLATFORM_OPENAI_API_KEY` → `hif/openai-api-key` en `infra/variables.tf`;
  - `PLATFORM_LLM_PROVIDER=velum` y `PLATFORM_OPENAI_MODEL=gpt-6-luna` en `infra/app_env.tf`.
- Pendiente de una persona: cargar el valor del secreto en Secrets Manager y reiniciar la API.
- El código que lee `PLATFORM_LLM_PROVIDER` y `PLATFORM_OPENAI_*` llega con F1.
- Local: el usuario completa `PLATFORM_OPENAI_API_KEY` en `.env`.

## 6. Próximo paso
F0 y F1 en un solo workflow, con la primera corrida en GPT-6 Luna. F2 va en un workflow aparte,
una vez que F0 y F1 estén verdes.
