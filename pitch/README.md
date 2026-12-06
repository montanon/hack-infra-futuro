# Pitch SEIA (HIF-105)

Presentación HTML de 2 a 3 minutos, en español, narrada en vivo. Funciona sin red (sin CDN ni fuentes
remotas). Todo lo del pitch vive en esta carpeta; nada fuera de `pitch/` depende de ella.
Cada cifra en pantalla sale de [`sources.md`](sources.md) y [`sources-economy/`](sources-economy/README.md)
(fuente, fecha y confianza; cumple la regla 10 de AGENTS.md).

## Presentar
```bash
open pitch/index.html             # funciona desde file://
node pitch/tools/serve.mjs        # opcional: http://127.0.0.1:8765/ (modo de dos ventanas: ?presenter=1)
```
`→` / `Espacio` / clic: siguiente. `←`: anterior. `1`-`9`: saltar a una escena. `P`: notas y cronómetro.
`F`: pantalla completa. `T`: reiniciar cronómetro. `?`: ayuda.

## Escenas (3:00, lo presenta Trini)
Cuatro partes, marcadas arriba a la izquierda de cada diapo (`section_es` en `content/notes.js`):
**1 · El problema** `zoom` (globo a Dominga) → `dominga` (13 años, un clic por sello) → `cost` (días y plata, 2 clics);
**2 · La solución** `solution` (la frase de Territoria y el agente, un clic por tarea) → `jobs` (empleos, agua, energía y comunidades) → `demo` (muro de capturas) → `video` (grabación de la app, `media/video/demo.mp4`; parte sola y se avanza cuando quieras);
**3 · Lo que nos diferencia** `compare` (en qué nos diferenciamos, 2 clics);
**4 · Qué sigue** `savings` (llevarlo a todo el SEIA: el ahorro estimado);
luego `close` (la frase otra vez), `team` (fotos del equipo en `media/team/`, llamado y gracias) y `sources` (siempre última). Guion hablado: [GUION.md](GUION.md).
`scenes/s06b-benchmark.js` y `scenes/diagram.js` siguen en el repositorio pero fuera de este corte de 3 minutos.
Los íconos de los dibujos están en `scenes/icons.js`.
Guion y tiempos en `content/notes.js`; cifras en `content/figures.js` (IDs de `sources.md`).
La petición final (`ask_es`) es provisional. La escena `demo` se omite mientras `demos/manifest.js` esté vacío.

## Cambiar el tema
Toda la identidad está en `theme/`: `tokens.css` (colores, fuentes, tamaños), `fonts.css`, `theme.js`, `logo.svg`.

## Demos y verificación
```bash
cd pitch/tools && npm install   # Playwright; no es parte del repo ni del CI
node verify.mjs                 # capturas por escena, errores de consola, peticiones externas, desbordes
node check-timing.mjs           # el guion cabe en 2:00-3:00
```
Los clips de demo (`demos/clips/*.webm` y `.mp4`) son grabaciones de la aplicación real; no se simula
ninguna función. Para volver a grabarlos, con una base de demo (`make demo-up`), la API en modo `dev`
(`make dev-platform-api`), la web (`make dev-platform-web`) y `ffmpeg` en el PATH:
```bash
make demo-reset CASE=kimal                       # imprime "simulation case <N>"
cd pitch/tools && node record-demos.mjs --case <N> --web http://localhost:5173
```
El script graba cinco clips (mapa, titular, observaciones, evaluador y revisión con el agente), hace
avanzar el caso `N` (ICSARA, una respuesta, la Adenda, cierre de la participación, ICE) y reescribe
`demos/manifest.js`. Úsalo sobre una simulación recién creada; `--only mapa,titular` graba solo esos
clips y el manifiesto conserva los demás. En un clon público las observaciones del ICSARA no traen
texto (solo su número y capítulo); con el submódulo privado, sí.

## Mantener la rama al día con `dev`
```bash
git fetch origin && git merge origin/dev
```

Librerías incluidas: d3 7.9.2 (ISC) y Natural Earth (dominio público); ver `vendor/LICENSES.md` y `geo/README.md`.

## Una sola página (para mostrar desde GitHub)

`territoria-pitch.html` es todo el pitch en un solo archivo: estilos, código, imágenes y el video de la demo van
dentro. Se abre con doble clic, sin servidor. Es un archivo generado: después de cambiar el deck,
vuelve a crearlo con `node tools/build-single.mjs` y súbelo junto con el cambio.

Para verlo en el navegador desde GitHub:
https://htmlpreview.github.io/?https://github.com/montanon/hack-infra-futuro/blob/trini/pitch/territoria-pitch.html
