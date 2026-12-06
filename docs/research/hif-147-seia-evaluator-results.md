# HIF-147: resultados del agente evaluador SEIA, ronda 1

- Fecha: 2026-12-06
- Branch: `feat/hif-147-seia-evaluator-agent` (PR borrador #165)
- Caso: **ST5** (DIA 2161802015), ronda 1. El agente recibe la DIA tal como se presentó y se compara
  con el primer ICSARA real.
- La entrada está congelada (sha256 `01654d44…6474c`) y es la misma en todas las corridas.
- **ST5 es un caso de desarrollo, no de test.** El prompt se ajustó con él, así que estos números
  sirven para comparar variantes entre sí. No sirven como resultado final. Para eso hace falta un
  caso limpio (plan v3, F3).

## Métrica (v2)

Cada salida la puntúa una sesión evaluadora nueva, que no edita el agente. La definición está en
`eval/metrics-definition.md` (local, fuera de git).

- **Recall detectable:** filas del gold que se podían detectar antes de presentar la DIA. Son 26.
- **Recall juicio experto:** filas que requieren criterio del evaluador. Son 97. Se excluyen las de
  la visita a terreno.
- **Precisión formal:** sobre las categorías dato faltante, información errónea e inconsistencia.
- **Precisión aclaraciones:** sobre la categoría `aclaracion_o_estudio`.
- **Repetición:** proporción de observaciones repetidas, que cuentan como ruido. Dividir una
  observación del SEA en varias no penaliza.

## Resultados

| Variante | Modelo | Corridas | Obs. | Recall detectable | Recall juicio experto | Precisión formal | Precisión aclaraciones | Repetición | Tiempo por corrida | Costo aprox. por corrida |
|---|---|---|---|---|---|---|---|---|---|---|
| Iteración 1 | Velum inkling-2-mini, Chat Completions | 1 | 16 | 0,077 | 0,000 | 0,125 | — | 0,000 | 1.287 s | — |
| Iteración 2 | Velum inkling-2-mini, Chat Completions | 1 | 64 | 0,231 | 0,031 | 0,070 | 0,300 | 0,266 | 1.338 s | — |
| Iteración 3 | Velum inkling-2-mini, Chat Completions | 1 | falló | — | — | — | — | — | 875 s | — |
| Entrada completa | GPT-6 Luna, Responses, medium | 2 | 62,5 | 0,250 | 0,222 | 0,386 | 0,502 | 0,047 | 64 s | US$ 0,06 |
| Sin duplicados | GPT-6 Luna, Responses, medium | 4 | 58 | **0,279** | **0,235** | **0,431** | **0,565** | **0,023** | 50 s | US$ 0,03 |
| Sin duplicados + chequeos + consenso de 3 + verificación | GPT-6 Luna, Responses, medium | 2 | 64,5 | *pendiente* | *pendiente* | *pendiente* | *pendiente* | *pendiente* | 112 s | US$ 0,05 |

La iteración 3 falló porque el modelo respondió tres veces en texto plano, en vez de la salida
estructurada.

Por corrida:

| Corrida | Commit | Obs. | Detectable | Juicio | Formal | Aclaraciones | Repetición | Tokens de entrada |
|---|---|---|---|---|---|---|---|---|
| luna-full-1 | d650994 | 53 | 0,269 | 0,186 | 0,438 | 0,514 | 0,038 | 277.945 |
| luna-full-2 | d650994 | 72 | 0,231 | 0,258 | 0,333 | 0,490 | 0,056 | 277.945 |
| luna-dedupe-1 | d650994 | 45 | 0,269 | 0,206 | 0,500 | 0,656 | 0,000 | 225.775 |
| luna-dedupe-2 | d650994 | 72 | 0,385 | 0,289 | 0,381 | 0,588 | 0,056 | 225.775 |
| luna-dedupe-3 | 5877a77 | 54 | 0,192 | 0,196 | 0,444 | 0,471 | 0,019 | 225.775 |
| luna-dedupe-4 | 5877a77 | 61 | 0,269 | 0,247 | 0,400 | 0,543 | 0,016 | 225.775 |
| luna-all-1 | b70e5fb | 66 | *pendiente* | | | | | 930.009 (707.598 en caché), 4 requests |
| luna-all-2 | b70e5fb | 63 | *pendiente* | | | | | 929.237 (463.904 en caché), 4 requests |

Notas:
- La entrada sin duplicados es idéntica en `d650994` y `5877a77`. El bug que corrigió `5877a77` no
  se activaba en ST5.
- Los costos son estimaciones con los precios oficiales de GPT-6 Luna (2026-12-06), y no se cobran
  como dos veces porque cada request queda bajo 272k tokens de entrada:
  - entrada: US$ 0,10 por millón;
  - entrada en caché: US$ 0,01 por millón;
  - salida: US$ 0,50 por millón;
  - sobre 272k tokens de entrada, el request cuesta el doble.

## Qué aprendimos

1. **Luna supera claramente a Velum** con el mismo prompt, sin ajustarlo:
   - recall de juicio experto de 7 a 9 veces mayor;
   - precisión formal de 5 a 6 veces mayor;
   - repeticiones a una décima parte;
   - unas 20 veces más rápido.
2. **Eliminar duplicados ayuda.** La entrada baja un 19 %, hasta 225.775 tokens, y queda bajo el
   umbral de 272k en que Luna cobra el doble. En promedio mejora todas las métricas: unas 0,8 filas
   detectables más y 4,5 puntos más de precisión formal.
3. **La variación entre corridas iguales es grande.** Con sin duplicados, el recall detectable fue
   de 0,192 a 0,385, es decir, de 5 a 10 filas de 26. Cualquier comparación necesita al menos 2
   corridas por variante.
4. **El recall detectable sigue siendo el punto débil**, con 7 de 26 filas en promedio.
5. **Combinación completa:**
   - el consenso de 3 entrega entre 40 y 49 observaciones por corrida, que se agrupan en 81 a 88
     grupos, de los que se conservan 66 a 71;
   - la verificación descarta 3 a 5 observaciones;
   - los chequeos encuentran 29 de 30 ítems de la norma presentes;
   - una corrida tarda unos 2 minutos y usa ~960k tokens, bajo el tope de 3M.
   - **Riesgo:** más de la mitad de lo conservado entra solo por "confianza alta" en una sola
     corrida (38 de 71 y 23 de 66), así que el consenso filtra poco. Está en revisión.

## Pendiente
- Los puntajes de `luna-all-1` y `luna-all-2`, y cuántas de las observaciones que descartó la
  verificación eran correctas.
- La revisión de código de los chequeos, el consenso y la verificación.
- Un caso de test limpio, para reportar un resultado real (plan v3, F3).
- La meta y la regla de corte, que aún no se fijan.
- Alinear la salida con S6, ya en `dev`:
  - `finding.kind` con el vocabulario del gold;
  - `refs` de 1 a 5 referencias;
  - `chapter_no` como texto.
- Para hablar con Seba:
  - `checker_run.expediente_id` es obligatorio, así que un titular no puede evaluar antes de
    presentar;
  - falta un estado `cancelled`.
