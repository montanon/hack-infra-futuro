# Pitch SEIA (HIF-105)

Presentación HTML de 2 a 3 minutos, en español, narrada en vivo por una persona. Funciona **sin red**:
sin CDN ni fuentes remotas, con las librerías y los mapas incluidos en esta carpeta. Cada diapositiva
se mueve por dentro (el globo vuela a Dominga, el calendario se dibuja, los contadores suben, el
diagrama del proceso se transforma), no son láminas estáticas.

Todo vive en `docs/pitch/`. Cada número en pantalla sale de [`sources.md`](sources.md).

## Cómo presentar

```bash
open docs/pitch/index.html            # o abrirlo en Chrome: funciona desde file://
node docs/pitch/tools/serve.mjs       # opcional: http://127.0.0.1:8765/ (necesario para el modo de dos ventanas)
```

La primera escena queda lista en el globo: **→** comienza el vuelo y arranca el cronómetro.

| Tecla / gesto | Acción |
|---|---|
| `→`  `Espacio`  `Enter`  `AvPág` | Siguiente: si algo se mueve, lo completa hasta el próximo punto; si está en pausa, continúa; al final de la escena pasa a la siguiente |
| `←`  `Retroceso`  `RePág` | Punto anterior; al inicio de una escena, vuelve a la escena anterior |
| clic | Tercio izquierdo: anterior. Resto: siguiente. Deslizar en pantalla táctil también |
| `1`–`9`, `Inicio`, `Fin` | Saltar a una escena |
| `P` | Panel del presentador: notas en español del punto actual, siguiente escena, cronómetro y tiempo por diapositiva (verde, ámbar, rojo) |
| `T` | Reiniciar el cronómetro |
| `F` | Pantalla completa |
| `A` | Avance automático (`?auto=1` lo activa al abrir) |
| `B` | Pantalla negra |
| `V` | Vuelo en video en lugar del globo (respaldo; ver "Vuelo de respaldo") |
| `?` | Ayuda |

**Dos ventanas** (proyector y notas): sirve la carpeta con `serve.mjs`, abre `http://127.0.0.1:8765/`
en el proyector y `http://127.0.0.1:8765/?presenter=1` en tu pantalla. La segunda ventana muestra
notas y cronómetro, y sus teclas →/← controlan la primera. Sobre `file://` usa el panel `P` de la misma ventana.

Parámetros de la URL: `?scene=zoom&t=8000&paused=1` (mostrar un instante), `?auto=1&speed=4`,
`?motion=reduced|full`, `?presenter=1`, `?flight=video`, `#/3/1` (escena 3, punto 1).

**Movimiento reducido.** Con `prefers-reduced-motion` (o `?motion=reduced`) cada escena entra directo a su
último cuadro, los cambios de escena son un fundido de 200 ms y los contadores muestran su valor final.

## Orden, tiempos y guion

La duración de cada diapositiva es un *presupuesto de narración* (las escenas avanzan a mano). El guion de
cada punto está en `content/notes.js` (`notes_es`). `node tools/check-timing.mjs` y
`tests/repo/test_pitch_deck.py` comprueban que las plazas suman entre 2:00 y 3:00, que cada texto cabe a
150 palabras por minuto y que el guion completo cabe en 3:00 a 130.

| # | Escena (`id`) | Plaza | Qué se mueve |
|---|---|---|---|
| 1 | `zoom` Del mundo a Dominga | 0:15 | Globo en canvas: vuelo desde el Atlántico, zoom logarítmico (barra de escala de 2.000 km a 10 km), costa más fina al acercarse, marcador con ondas |
| 2 | `dominga` 13 años de papeles | 0:28 | 13 páginas caen del marcador sobre el eje; un cabezal recorre 2013–2026, dibuja los hitos y sube los contadores |
| 3 | `seia-money` El SEIA en cifras | 0:22 | Contadores de US$ 41.530 M y 99.793 M; dos cuadrículas de 10×10 (1 casilla = 1 % del PIB 2025) |
| 4 | `seia-delay` Dónde se atasca | 0:22 | Expedientes fluyen por DIA/EIA, ICSARA, Adenda… y se apilan en la vuelta; plazo legal contra tiempo real; costo como rango |
| 5 | `solution` Recomendaciones en cada etapa | 0:18 | El mismo diagrama se transforma: la vuelta se endereza y crece una recomendación por etapa (etiqueta "propuesta") |
| 6 | `savings` ¿Cuánto se podría evitar? | 0:20 | Fórmula `Ahorro ≈ C × σ × q`, tres insumos con su fuente y tres escenarios (etiqueta "estimación") |
| 7 | `demo` La plataforma hoy | 0:28 | Reproduce los clips de `demos/manifest.js`; sin clips la escena se omite |
| 8 | `close` Cierre | 0:12 | La pila de expedientes se disuelve en una línea; frase de impacto y petición |
| | **Total** | **2:45** | |

**Transición 1 → 2: iris + páginas que caen.** El marcador donde termina el vuelo abre un iris circular sobre
la diapositiva 2 mientras 13 páginas (una por año desde el ingreso en 2013) salen de él y caen sobre los 13
aniversarios del eje, donde las páginas reales toman el relevo. Se eligió porque el corte tiene un ancla
visual (el mismo marcador) y las páginas pasan a ser contenido de la diapositiva 2. Alternativa: cambiar
`transition.in` de `dominga` a `"iris"` (iris solo, sin páginas). Otras: `fade`, `push`, `wipe`, `morph`.

### Abierto para decidir

1. **La petición final** es un texto provisional: `ask_es` en `content/notes.js` ("Piloto con titulares y acceso a datos del SEA").
2. La identidad visual es provisional (ver "Cambiar el tema").
3. El punto del marcador es el del propio SEA (G4 en `sources.md`), a 4,7 km del de Wikipedia/OCMAL; ninguno se contrastó con las coordenadas UTM del EIA.
4. σ (fracción de tiempo suspendido) sale de 2 expedientes y q de etiquetas propias sin piloto; la diapositiva 6 lo dice. El tablero de plazos del SEA reemplazaría a σ.
5. El guion de la escena 7 (`demo`) describe mapa, filtros y ficha; ajústalo si cambian los clips.

## Cambiar el tema

Toda la identidad está en `theme/`; ningún otro archivo sabe de colores ni fuentes (un test lo exige).

1. `theme/tokens.css`: colores (`--c-*`), familias (`--font-*`), tamaños (`--text-*`), duraciones y curvas.
2. `theme/fonts.css` y `theme/fonts/`: declara los `woff2` con `url()` relativa y asigna `--font-display` y `--font-body` en `tokens.css`.
3. `theme/theme.js` y `theme/logo.svg`: nombre y logo. El canvas y el SVG leen los mismos valores con `Pitch.theme.token("--c-blue")`.

## Añadir una escena

1. Crea `scenes/s09-nombre.js` (menos de 400 líneas) y agrégalo en `index.html` después de las demás escenas.
2. Añade su entrada en `content/notes.js` (`title_es`, `slotMs`, `notes_es` por punto, `copy_es`). Las cifras van en `content/figures.js` con un ID de `sources.md` y se leen con `Pitch.fig("ID")`.

```js
Pitch.scene({
  id: "nombre", title: N.title_es, slotMs: N.slotMs,
  beats: [{ id: "pausa", label: "Pausa", atMs: 6000 }],       // puntos donde espera una pulsación
  transition: { in: "fade" },                                  // fade | push | wipe | iris | morph | iris-pages
  mount(root, ctx) {                                           // ctx: stage, theme, fig, util, motion, shared
    const tl = Pitch.timeline({ lengthMs: 20000 });
    tl.at(0, 3000, (e, u) => { /* setter puro del progreso e (con easing) y u (lineal) */ }, { ease: "cubicInOut" });
    return { timeline: tl, resize() {}, destroy() {} };
  },
});
```

Los segmentos son funciones puras del progreso, así que cualquier `seek` da el mismo cuadro (capturas, vuelo en video, retroceso). Para cada cifra nueva, añade su fila a `sources.md`; `tests/repo/test_pitch_deck.py` falla si falta.

## Demos

`demos/manifest.js` (`Pitch.demos = {...}`) lista los clips que reproduce la escena 7: `id`, `title_es`, `caption_es`,
`clip` (ruta sin extensión; se cargan `.webm` y `.mp4`), `seconds`, opcional `poster`. Lo genera el script de grabación
(`tools/record-demos.mjs`, siguiente fase de HIF-105); mientras esté vacío, la escena 7 no aparece. No se simula ninguna función que no exista.

### Vuelo de respaldo

`demos/clips/flight.mp4` es el vuelo del globo renderizado cuadro a cuadro (`tools/render-flight.mjs`, siguiente fase).
Se usa con `?flight=video`, con la tecla `V` o si el canvas falla. Aún no está generado.

## Verificación

```bash
uv run pytest tests/repo/test_pitch_deck.py          # límites de líneas, sin red, tema, fuentes de cada cifra, guion
node docs/pitch/tools/check-timing.mjs               # tiempos del guion
cd docs/pitch/tools && npm ci && node verify.mjs     # Chrome headless: capturas por escena, consola, peticiones externas, desbordes, recorrido
```

`verify.mjs` abre el deck por `file://` y por `http://127.0.0.1`, a 1920×1080 y 1366×768, y escribe `evidence/report.md`,
`evidence/numbers.md` y las hojas de contacto `evidence/contact-*.jpg` (las capturas sueltas quedan fuera de git).
Playwright vive solo en `docs/pitch/tools/` (no es un workspace de la raíz: `npm ci` y el CI del repo no lo instalan).

## Librerías y datos incluidos

d3 7.9.2 (ISC) y datos de Natural Earth (dominio público): ver [`vendor/LICENSES.md`](vendor/LICENSES.md) y [`geo/README.md`](geo/README.md).
Los mapas se regeneran con `node tools/build-geo.mjs` (necesita red una vez). No se usa GSAP: su licencia no es OSI y el repositorio es público bajo MIT.

## Mantener la rama al día con `dev`

```bash
git fetch origin && git merge origin/dev
```

Merge simple, sin rebase. `docs/pitch/` no se solapa con otros cambios, así que no se esperan conflictos.

## Fuentes

[`sources.md`](sources.md): cada número en pantalla, su fuente, fecha y confianza; y el wording obligatorio ("equivale a", "cálculo propio", "estimación", rango de costos, "2 expedientes", "días hábiles" junto a "días corridos", Dominga "en disputa").
