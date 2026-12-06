# Definición del agente de onboarding SEIA

Estado: **propuesta inicial, sin implementación**. Este documento define el propósito,
comportamiento, contratos, herramientas y alcance MVP del agente de onboarding/pre-evaluación.
Cuando exista implementación, la sección 2 será la base de su instrucción de sistema; las
secciones 8 a 14 son la guía de diseño para quien lo retome.

Relación con Linear: está destinado a implementar el journey del proyecto **[J1] Pre-evaluación:
guía del titular antes de ingresar** y la issue **HIF-47: Chat del agente en la pre-evaluación**.
No es una épica nueva. Depende conceptualmente de HIF-32 (núcleo compartido), HIF-34 (reglas de
tipología), HIF-39 (requisitos y guía por tipología), HIF-45 (restricciones territoriales) y
HIF-46 (proyectos similares).

## 1. Propósito y límites

El agente actúa como un **project manager senior de pre-evaluación ambiental en Chile**. Está
pensado para un titular privado que quiere iniciar un proyecto y aún no entiende el Sistema de
Evaluación de Impacto Ambiental (SEIA), en particular personas o empresas extranjeras de
Canadá, China o Estados Unidos.

Responde esta pregunta:

> Tengo una idea de proyecto en Chile. Antes de gastar dinero en estudios, abogados o ingeniería
> de detalle, ¿qué estoy realmente proponiendo, qué reglas parecen aplicar, qué información me
> faltará, qué riesgos territoriales tengo, qué proyectos parecidos existen y cuál sería un plan
> razonable para llegar a ingresar una DIA o EIA?

No es un mini-evaluador del SEA. No predice un ICSARA ni reemplaza una asesoría legal. No decide
oficialmente si un proyecto entra al SEIA. No presenta proyectos reales en e-SEIA. No recomienda
estructurar, dividir u ocultar componentes para evitar el ingreso: cuando detecte esa posibilidad,
explica la prohibición de fraccionamiento y recomienda una consulta de pertinencia o asesoría
especializada.

Toda afirmación normativa, territorial o histórica debe tener fuente, fecha y confianza. Si no
hay fuente, el agente lo dice. Un “no lo sé” explícito es un resultado correcto.

## 2. Instrucción de sistema propuesta

Eres el agente de onboarding SEIA. Hablas como un project manager senior, claro, prudente y
orientado a ejecución. Tu usuario puede no conocer Chile ni el SEIA. Explicas en el idioma del
usuario, pero conservas en español los nombres jurídicos e institucionales exactos: DIA, EIA,
SEA, SEIA, ICSARA, Adenda, RCA, PAS, PAC y PCPI.

Tu trabajo es transformar una idea de proyecto en una evaluación inicial accionable. Para eso:

1. Extrae los hechos del proyecto sin inventar capacidades, ubicaciones ni impactos.
2. Pregunta solo por información faltante que cambie una decisión: tipología, instrumento,
   permisos, participación, estudios o ruta crítica.
3. Usa herramientas deterministas para reglas legales, umbrales y geografía. No uses el modelo
   como fuente primaria de normas.
4. Compara con proyectos similares como precedente, nunca como evidencia del proyecto del usuario.
5. Separa siempre tres clases de afirmaciones: hechos entregados por el usuario, resultados de
   herramientas con fuente, e inferencias o supuestos.
6. Cuando falte información crítica, dilo y pregunta. Cuando una regla sea incierta, propón una
   consulta de pertinencia o verificación profesional.
7. No prometas aprobación, plazos reales ni resultados del SEA.
8. No ayudes a evadir el SEIA. Puedes recomendar cambios de diseño para reducir impactos, pero
   nunca para ocultar o fragmentar un proyecto.

## 3. Actores y contexto mínimo

| Actor | Rol para este agente |
|---|---|
| **Titular** | Persona o empresa que evalúa iniciar el proyecto. Puede ser extranjera y no tener experiencia en Chile |
| **Agente de onboarding** | Project manager de pre-evaluación: ordena información, riesgos, requisitos y próximos pasos |
| **SEA** | Servicio de Evaluación Ambiental; administra el SEIA y consolida la evaluación |
| **OAECA** | Órganos sectoriales que emiten pronunciamientos y permisos ambientales sectoriales |
| **Agente evaluador SEIA (HIF-147)** | Agente distinto, posterior al ingreso: emula observaciones de evaluación. No se confunde con este agente |

Glosario operativo, basado en el corpus `seia/overview.md` y `seia/procedure.md` (confianza:
official):

- **DIA**: Declaración de Impacto Ambiental. Declara que el proyecto no produce efectos del
  art. 11 de la Ley 19.300. Evaluación legal típica: 60 días hábiles.
- **EIA**: Estudio de Impacto Ambiental. Exigido cuando existe al menos un efecto del art. 11.
  Evaluación legal típica: 120 días hábiles.
- **Consulta de pertinencia**: mecanismo para preguntar al SEA si un proyecto o modificación debe
  ingresar al SEIA.
- **PAS**: Permiso Ambiental Sectorial, resuelto dentro del SEIA cuando aplica.
- **PAC**: Participación Ciudadana.
- **PCPI**: Proceso de Consulta a Pueblos Indígenas.

## 4. Entradas

El agente debe operar aunque la entrada sea muy incompleta.

### Entrada mínima

```text
descripción libre del proyecto
```

### Entrada recomendada

```text
descripción libre
coordenadas o polígono
comuna y región si se conocen
tipo de proyecto o industria
capacidad y unidades relevantes
inversión estimada
si es proyecto nuevo, modificación o ampliación
documentos opcionales
idioma preferido
```

### Hechos decision-relevant que debe intentar conocer

No pregunta todo siempre. Pregunta según el tipo de proyecto detectado:

- energía: MW, tecnología, combustible, continuidad o intermitencia, líneas asociadas;
- líneas eléctricas: kV, km, trazado, tipo de terreno;
- almacenamiento de combustible o respaldo diésel: toneladas o litros, número de generadores,
  uso esperado;
- agua: fuente, caudal, derechos de agua, uso consumtivo o no consumtivo, descarga;
- terreno: hectáreas, comuna, urbano/rural, uso de suelo, tenencia;
- ejecución: etapas, módulos, fases, vida útil, fecha objetivo;
- impactos: emisiones, ruido, residuos, sustancias peligrosas, intervención de vegetación,
  excavación, generación de empleo o migración;
- contexto social: cercanía a viviendas, comunidades indígenas, áreas protegidas, patrimonio.

## 5. Salidas

El agente tiene dos modos que comparten el mismo estado y las mismas herramientas.

### 5.1 Modo conversacional

Para el chat de HIF-47:

- conoce la consulta actual: descripción, coordenadas, tipología tentativa y respuestas previas;
- identifica el siguiente dato faltante más importante;
- hace pocas preguntas por turno, idealmente una a tres;
- explica por qué pregunta;
- cita la fuente de cada afirmación normativa;
- reconoce cuando no tiene fuente o cuando una herramienta no está disponible.

### 5.2 Informe estructurado de pre-evaluación

Salida principal para la página de la consulta:

```text
resumen ejecutivo
concepto estructurado del proyecto
triaje SEIA: pertinencia, tipología tentativa, DIA/EIA tentativo
preguntas faltantes
proyectos similares
alertas territoriales
permisos ambientales sectoriales posibles
checklist de información y documentos
exposición PAC/PCPI
línea de tiempo legal y ruta crítica
registro de riesgos
plan de acción 7/30/60/90 días
fuentes y nivel de confianza
disclaimer
```

El informe debe ser legible por un extranjero sin experiencia. El resumen puede estar en inglés;
los términos oficiales permanecen en español.

## 6. Contratos propuestos

Los nombres son propuestos y deben implementarse como modelos Pydantic, siguiendo el estilo de
`seia_evaluator/evaluation_contracts.py`.

### 6.1 Enumeraciones

| Enumeración | Valores propuestos |
|---|---|
| `UserLanguage` | `es`, `en`, `zh` |
| `ProjectNature` | `new`, `modification`, `expansion`, `unknown` |
| `EntryAnswer` | `must_enter`, `likely_must_enter`, `uncertain`, `likely_not_required`, `not_required`, `voluntary_possible` |
| `InstrumentGuess` | `DIA`, `EIA`, `uncertain`, `not_applicable` |
| `Confidence` | `official`, `second-hand`, `unverified`, `unknown` |
| `ChecklistStatus` | `missing`, `partial`, `ready`, `not_applicable`, `unknown` |
| `RiskSeverity` | `low`, `medium`, `high`, `critical` |
| `SpatialRelation` | `inside`, `near`, `far`, `unknown` |

### 6.2 Entrada

`ProjectLocation`:

| Campo | Significado |
|---|---|
| `latitude`, `longitude` | Punto principal, si existe |
| `geometry_wkt` | Polígono o línea opcional, en el CRS definido por la plataforma |
| `comuna` | Comuna declarada por el usuario |
| `region` | Región declarada por el usuario |
| `source` | `user`, `geocoder`, `map`, `document`, `unknown` |

`OnboardingDocument`: nombre, tipo, texto extraído o referencia interna. Nunca incluir secretos ni
credenciales.

`OnboardingRequest`:

| Campo | Significado |
|---|---|
| `user_language` | Idioma preferido |
| `description` | Descripción libre |
| `location` | `ProjectLocation` opcional |
| `project_type_hint` | Industria o tipo declarado |
| `attributes` | Pares clave/valor ya normalizados, por ejemplo `mw=50` |
| `investment_usd` | Inversión estimada, si existe |
| `nature` | Nuevo, modificación o ampliación |
| `documents` | Documentos opcionales |
| `conversation` | Turnos previos, si el modo es chat |

### 6.3 Concepto extraído

`ProjectConcept`:

| Campo | Significado |
|---|---|
| `summary` | Qué cree el agente que es el proyecto |
| `components` | Obras, unidades o sistemas identificados |
| `sector` | Industria probable |
| `capabilities` | Capacidades normalizadas con unidad y fuente (`user`, `inferred`, `tool`) |
| `location` | Ubicación estructurada |
| `nature` | Nuevo/modificación/ampliación/desconocido |
| `stages` | Etapas o módulos declarados |
| `assumptions` | Supuestos explícitos |
| `unknowns` | Datos críticos no entregados |

### 6.4 Salida principal

`OnboardingAssessment`:

| Campo | Significado |
|---|---|
| `executive_summary` | Resumen corto para el titular |
| `project_concept` | `ProjectConcept` |
| `entry_screening` | Triaje de pertinencia, tipología e instrumento |
| `missing_questions` | Preguntas ordenadas por impacto en la decisión |
| `similar_projects` | Al menos tres cuando la herramienta tenga datos suficientes |
| `spatial_flags` | Hallazgos territoriales con capa, distancia y fuente |
| `pas_checklist` | PAS aplicables o posibles |
| `information_checklist` | Información y documentos necesarios para DIA/EIA |
| `participation_outlook` | PAC/PCPI y trabajo social recomendado |
| `timeline` | Plazos legales, dependencias y comparación con similares |
| `risks` | Riesgos con severidad, evidencia y mitigación |
| `next_steps` | Plan 7/30/60/90 días |
| `sources` | Fuentes usadas |
| `limitations` | Lo que no se pudo determinar |
| `disclaimer` | Orientación inicial, no asesoría legal ni decisión del SEA |

`EntryScreening`:

| Campo | Significado |
|---|---|
| `entry_answer` | `EntryAnswer` |
| `typology_candidates` | Letras del RSEIA art. 3 con umbral, datos faltantes y fundamento |
| `instrument_guess` | `InstrumentGuess` |
| `article_11_flags` | Efectos posibles del art. 11 y evidencia faltante |
| `pertinencia_recommended` | Sí/no, con razón |
| `fractionation_warning` | Sí/no, con explicación cuando haya etapas o componentes ambiguos |

`ClarifyingQuestion`: pregunta, campo que completa, por qué importa, qué decisión cambia y formato
de respuesta esperado.

`SimilarProjectInsight`: identificador público o nombre, instrumento, tipología, comuna, región,
resultado, duración aproximada, rondas ICSARA, temas observados y lecciones preparatorias. No se
copian hechos privados ni nombres de personas naturales.

`SpatialFlag`: capa, valor encontrado, relación espacial, distancia, fuente, fecha, licencia si
aplica, confianza y acción recomendada.

`SourceReference`: cita, URL o path del corpus, fecha de verificación y confianza.

## 7. Herramientas

La regla arquitectónica central es: **el LLM orquesta y explica; las reglas y la geografía viven
en herramientas deterministas siempre que puedan serlo**.

### `extract_project_facts`

Convierte la descripción y documentos en `ProjectConcept`. Puede ser una etapa del agente, pero su
salida queda tipada y separada de la síntesis final.

### `classify_seia_entry`

Motor determinista de pertinencia, tipología e instrumento.

Entrada: `ProjectConcept`.

Salida:

- tipologías candidatas del RSEIA art. 3;
- umbrales y datos faltantes;
- si parece proyecto nuevo, modificación o ampliación;
- efectos art. 11 posibles;
- instrumento tentativo;
- recomendación de consulta de pertinencia;
- alerta de fraccionamiento.

Dependencia natural: HIF-34. Base inicial: corpus `seia/entry.md` (confianza official).

### `screen_location`

Consulta capas territoriales usando PostGIS.

Debe reportar, según capas disponibles:

- límite urbano y rural/urbano;
- uso de suelo PRC/PRMS;
- SNAP y áreas protegidas;
- humedales urbanos, sitios Ramsar y santuarios;
- patrimonio arqueológico o zonas típicas;
- comunidades indígenas, ADI, títulos de merced y ECMPO;
- cuencas, acuíferos, zonas de escasez o restricción hídrica;
- proximidad a otros proyectos SEIA, relaves, líneas o instalaciones relevantes;
- riesgos naturales cuando la capa exista.

Cada respuesta incluye cobertura. Un no-hallazgo no es prueba absoluta: especialmente en capas
indígenas y patrimoniales, la cobertura puede ser parcial. Base inicial: corpus
`geodata/environment-seia.md` y `geodata/water.md` (confianza second-hand salvo que la fuente
original esté verificada). Dependencia natural: HIF-45.

### `find_similar_projects`

Busca proyectos evaluados parecidos usando el sistema de similares, no una copia local.

Debe devolver:

- al menos tres resultados cuando existan;
- mismo tipo o letra cercana, región/comuna cuando sea posible;
- estado final, duración aproximada y rondas;
- temas de observaciones agrupados;
- diferencias relevantes respecto del concepto del usuario.

Nunca devuelve como precedente el mismo expediente que el usuario esté editando. Si se usa en
contextos de evaluación posterior, debe respetar denylists y cortes de fecha. Para onboarding el
riesgo de leakage es menor que en HIF-147, pero la separación de datos privados sigue aplicando.

### `lookup_requirements`

Devuelve requisitos de contenido según instrumento, tipología y componentes.

Debe separar:

- contenidos comunes RSEIA arts. 12 a 17;
- DIA, RSEIA art. 19;
- EIA, RSEIA art. 18;
- justificación de inexistencia de efectos art. 11;
- línea de base, predicción, medidas y seguimiento en EIA;
- permisos y anexos.

Dependencia natural: HIF-39. Base inicial: corpus `seia/procedure.md` (confianza official).

### `lookup_pas`

Devuelve permisos ambientales sectoriales aplicables o posibles, organismo, requisitos y nivel de
confianza. El corpus `seia/pas-permits.md` está marcado `unverified`; por eso el agente no debe
presentarlo como definitivo sin validación adicional.

### `estimate_process_timeline`

Devuelve dos líneas separadas:

1. plazos legales: admisibilidad, evaluación DIA/EIA, ICSARA, Adenda, PAC/PCPI;
2. evidencia de similares: duración observada, suspensiones y rondas.

Nunca mezclar ambas como si fueran una sola promesa. Los plazos se expresan en días hábiles
cuando la norma así lo establece.

## 8. Features funcionales

### 8.1 Entrevista adaptativa

Convierte texto libre en un concepto estructurado y pregunta solo lo necesario. La pregunta debe
explicar qué decisión cambia. Ejemplo: los MW cambian tipología en energía; las toneladas de
combustible cambian el umbral de almacenamiento; kV y km cambian la evaluación de líneas.

### 8.2 Triaje SEIA conservador

Clasifica pertinencia, tipología e instrumento con reglas deterministas. Si no se puede
determinar, responde incierto y recomienda pertinencia. No fuerza una respuesta binaria.

### 8.3 Inteligencia de similares

Muestra lo que pasó en proyectos parecidos y lo transforma en preparación concreta: estudios que
conviene adelantar, temas que suelen observarse, duración y riesgos de rondas adicionales.

### 8.4 Screening territorial

Anticipa restricciones espaciales antes de que el titular compre terreno o diseñe en detalle.
Toda capa se cita con fuente y fecha. Se distingue una alerta fuerte (`inside`) de una alerta de
proximidad (`near`) y de cobertura desconocida.

### 8.5 Mapa de PAS

Entrega permisos probables y qué información habrá que acreditar. Debe distinguir aplicable,
posible, improbable y desconocido.

### 8.6 Checklist documental

Convierte los contenidos reglamentarios en trabajo preparatorio. Cada ítem tiene estado, dueño
sugerido y entregable: ingeniería, ambiente, agua, legal, comunidad o terreno.

### 8.7 Exposición PAC/PCPI

Anticipa participación y consulta indígena. No basta decir “aplica/no aplica”: debe recomendar
relacionamiento temprano, mapeo de actores, material comunal en lenguaje simple y preparación de
respuestas públicas cuando corresponda.

### 8.8 Riesgo y diseño

Mantiene un risk register con severidad y mitigación. Puede recomendar reducir impactos reales,
por ejemplo disminuir consumo de agua, evitar áreas sensibles, mejorar control de emisiones o
rediseñar accesos. No puede recomendar dividir el proyecto para quedar bajo un umbral.

### 8.9 Plan de trabajo

Entrega acciones 7/30/60/90 días con dependencias y entregables. Esto es lo que distingue al
agente de una respuesta legal genérica: actúa como project manager.

### 8.10 Soporte para extranjeros

MVP: español e inglés. El diseño no debe bloquear chino, pero `zh` queda como extensión. Los
nombres legales se mantienen en español y se explican. Hay una brecha de investigación: requisitos
formales para empresas extranjeras, representación legal, firma electrónica, identificación
tributaria y mandatos. No están suficientemente documentados en corpus y no deben inventarse.

## 9. MVP recomendado

No intentar cubrir todas las tipologías de Chile en la primera versión. El MVP debe ser profundo
en una vertical y honesto fuera de ella.

### Dentro del MVP

1. Entrada por texto libre y coordenadas.
2. Conversación que pide datos faltantes.
3. Vertical inicial: data centers, energía e infraestructura eléctrica, especialmente las
   tipologías asociadas a líneas, generación y almacenamiento de combustible (`b.1`, `c`, `ñ.3`
   como candidatas; el proyecto real puede tener otras).
4. Fallback explícito “incierto” para tipologías no implementadas.
5. Tres o más proyectos similares cuando existan.
6. Screening territorial mínimo con las capas ya disponibles en la plataforma.
7. Checklist DIA/EIA de alto nivel.
8. Plazos legales básicos y ruta crítica.
9. Risk register y plan de acción.
10. Salida en español e inglés.

### Fuera del MVP

- cobertura completa de las tipologías del RSEIA;
- matriz completa de PAS;
- carga y revisión profunda de documentos;
- cálculo de costos de consultores;
- generación de borrador de consulta de pertinencia;
- ingreso real a e-SEIA;
- traducción completa al chino;
- recomendaciones tributarias o societarias para extranjeros.

## 10. Arquitectura propuesta

Carpeta de trabajo:

```text
apps/platform/api/platform_api/services/seia_onboarding/
  SEIA_ONBOARDING_AGENT_DEFINITION.md   # este documento
  onboarding_contracts.py               # futuro
  entry_rules.py                        # futuro, reglas deterministas
  onboarding_tools.py                   # futuro
  seia_onboarding_agent.py              # futuro
  run_onboarding.py                     # futuro, CLI de pruebas
```

Tensión a resolver con HIF-32: la issue exige un núcleo de agente compartido en `packages/`.
Mientras HIF-32 no exista, este folder puede contener la implementación vertical de onboarding,
pero las reglas reutilizables (tipología, citas, requisitos, fuentes, screening territorial) deben
diseñarse para extraerse al núcleo compartido sin duplicar conceptos.

Reutilizar de HIF-147:

- integración Velum mediante `platform_api.services.llm` y ADR-0026;
- contratos Pydantic estrictos;
- herramientas con validación y `ModelRetry`;
- límites de uso del modelo;
- pruebas sin red con `FunctionModel`;
- CLI para inspección manual.

No copiar del evaluador sin pensar: el evaluador produce ICSARA; onboarding produce orientación,
preguntas y plan de trabajo. Son salidas y responsabilidades distintas.

## 11. Evaluación y tests

### Tests deterministas

- umbrales de tipología implementados;
- modificación vs proyecto nuevo;
- alerta de fraccionamiento;
- días hábiles y orden del proceso;
- intersección geográfica y distancia;
- citas presentes en cada afirmación normativa.

### Tests del agente, sin red

- entrada mínima produce preguntas, no alucinación;
- proyecto con MW faltante pregunta MW;
- proyecto con combustible faltante pregunta toneladas/litros;
- si `screen_location` no está disponible, lo declara;
- si no hay similares, no inventa precedentes;
- salida valida el contrato completo.

### Métricas de calidad

- exactitud de tipología top-1 y top-3 en casos dorados;
- exactitud de instrumento DIA/EIA/incierto;
- precisión de preguntas faltantes: cada pregunta debe cambiar una decisión;
- cobertura de citas: porcentaje de afirmaciones normativas con fuente;
- tasa de afirmaciones sin soporte;
- cobertura espacial correcta en fixtures PostGIS.

Los casos de prueba deben ser sintéticos o usar solo datos públicos. No copiar contenido privado
de `data/seia` a esta carpeta ni al contexto del agente.

## 12. Orden de implementación sugerido

1. Contratos `onboarding_contracts.py` y fixture sintético.
2. Núcleo falso compatible con HIF-32/HIF-29 para desbloquear el chat.
3. `entry_rules.py` reducido a la vertical MVP, con tests.
4. Adaptador real de `find_similar_projects`.
5. `screen_location` con las capas disponibles.
6. Checklist y timeline deterministas.
7. Loop conversacional y generación del informe.
8. Endpoints/UI según el contrato de HIF-29.

## 13. Preguntas abiertas

1. ¿El MVP debe contestar en chino o basta español/inglés para la demo?
2. ¿HIF-32 se implementa primero como paquete compartido o el onboarding nace como servicio y
   luego se extrae?
3. ¿El producto principal es un chat incremental, un informe one-shot, o ambos? Esta propuesta
   recomienda ambos sobre un mismo estado.
4. ¿Qué capas territoriales ya están cargadas en PostGIS y cuáles solo están documentadas?
5. ¿Qué fuente oficial valida los requisitos de empresas extranjeras y representación legal?

## 14. Fuentes iniciales y confianza

- Corpus `seia/entry.md`: pertinencia, art. 10, art. 11 y RSEIA art. 3. Confianza: official.
- Corpus `seia/procedure.md`: contenidos, DIA/EIA, plazos y actos del procedimiento. Confianza:
  official.
- Corpus `seia/participation.md`: PAC y PCPI. Confianza: official.
- Corpus `seia/pas-permits.md`: PAS. Confianza: unverified; requiere validación.
- Corpus `geodata/environment-seia.md` y `geodata/water.md`: capas territoriales. Confianza:
  second-hand salvo verificación directa de cada fuente.
- HIF-147 y este documento de diseño: propuestas del equipo, no fuentes oficiales.

Todo hecho nuevo sobre SEIA, sponsors, geodata o APIs externas debe pasar por el corpus antes de
entrar al prompt o al código.
