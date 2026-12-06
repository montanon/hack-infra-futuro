# Demo runbook: the Kimal simulation, three roles

For the presenter at the judges' table. UI text is quoted exactly as it appears on screen.

## 1. Setup (before the audience arrives)

| Step | Command | Notes |
|---|---|---|
| Build the demo database | `make demo-up` | 3 to 5 minutes, and safe to re-run. It needs the object store from compose. Without the private `data/seia` submodule it builds the public demo (below). See the table below for what it runs. |
| Fresh Kimal simulation | `make demo-reset CASE=kimal` | Run it between runs. It prints `simulation case <N>`, the case id you type below. The old case keeps its history. |
| API | `make dev-platform-api` | Port 8000, signed in as the dev user unless `PLATFORM_AUTH_MODE` is set (ADR-0029). |
| Web app | `make dev-platform-web` | Port 5173, proxying `/api` to port 8000. |

What `make demo-up` runs, in order:
1. `object-store-check`
2. `migrate`
3. `import-seed`: the territory, the comuna aliases and the SEIA snapshot
4. `import-cases`
5. `seed-demos`: Kimal, Cerrillos, ST5 and EDCSCL11, each with its replay, its gold set, its PAC windows and a simulation
6. `demo-check`

`demo-check` prints one line per count and names the target to re-run when one is wrong:
- projects on the map, and the points left out as offshore;
- imported cases, with no expediente in an end state missing its case;
- for each demo: its replay case, its simulation case, and an open PAC window on the simulation today.

**Sign-in, two ways:**
- **Development (rehearsal):** open `?screen=vecino&rol=vecino`, `?screen=evaluador&rol=evaluador` or `?screen=titular&rol=titular`. Use three tabs, one per role.
- **Real (submission):** "Ingresar" (`?screen=ingresar`) signs in through Cognito. Your Cognito group sets the role: `evaluador`, `titular` or `vecino`, in that priority. On the API, the evaluador acts as `sea`, the titular as `titular` and the vecino as `citizen`.

### Run the demo from a public clone

The `data/seia` submodule is private. Without it, `make demo-up` builds the **public demo** and says so:

```bash
git clone https://github.com/montanon/hack-infra-futuro && cd hack-infra-futuro
make setup
docker compose up -d --wait db s3 s3-init   # Postgres and the object store
make demo-up                                # notices data/seia is missing; runs demo-up-public
make dev-platform-api                       # and, in another terminal: make dev-platform-web
```

What the public demo has, all from committed public data (`data/seed/`, the corpus):
- the SEIA snapshot's projects on the map, but **no comuna territory** (that layer is in `data/seia`):
  no comuna outlines, no comuna matching, no offshore check;
- **Kimal – Lo Aguirre**: the simulation (an admitted EIA with its PAC open for 30 days), its
  round-1 ICSARA (index row 219, 2024-01-29) with the gold set's observation keys (no SEA text) and
  its two real PAC windows, from `.agents/skills/corpus/seia/benchmark-kimal-lo-aguirre.md`;
- **ST5**: its simulation and its real PAC window;
- no replay cases (the record's documents are private), and no Cerrillos or EDCSCL11 demo.

On a public clone `make demo-check` runs the public check (`scripts.demo_check --public`) and `make demo-reset CASE=kimal` works as
above. To try the public path on a checkout that has the submodule: `make demo-up SEIA_DATA=/tmp/empty`.

## 1b. Live play of a whole real expediente (local only)

`make demo-live CASE=kimal` plays the real record from filing to the RCA onto a **new** simulation case (HIF-248).
It goes through the documents oldest first. For each one, it uploads the document's real PDFs from `data/seia`
to the case, then takes the kernel steps the replay takes for it, dated with the act's real date. Then it waits
`PACE` seconds (default 2). It prints `case <N>` first: open `?screen=evaluador&caso=N` and the titular's
"Documentos" tab, and reload them to watch the case advance.

| Option | What |
|---|---|
| `PACE=0.5` | Seconds after each document that takes a step or has files |
| `UNTIL=2024-03-01` | Stop after that day, for example just before the ICSARA, and talk |
| `LIVE_CASE=N` | Continue case `N` from where it stopped: nothing is taken or uploaded twice |

The role screens follow the case on their own. An open simulation re-reads itself every 2 seconds, and a
role's own views (ICSARAs, timeline) refresh when the case moves, so there's no need to reload. The case gets
the real record's participation windows with their real dates. When the record's PAC opens, a vecino sends
one observation, plainly labelled as a demo, dated that day (for Kimal, 2023-11-13). The vecino screen reads
each window's status against today's date. Kimal's first PAC has no closing date on record, so it shows
"Abierta" until the play reaches the SEA closing it, and you can send your own observation from the vecino
screen until then. A window whose real closing date has passed (Kimal's second round, closed 2025-01-17)
shows "Cerrada".

The PDFs are SEA's documents from the private submodule, so the command refuses AWS S3 (a deployed bucket),
and it does nothing on a public clone. Kimal has about 450 PDFs (about 900 MB), so a full play with files takes
a while: use `UNTIL`, or `uv run python -m scripts.seia_replay.live --no-files kimal` for the steps alone.

## 2. Click path on the Kimal simulation

The simulation starts at "Admitido a trámite" (stage "Evaluación" in "¿En qué va?"). It is an EIA, so its PAC is open from admission (Ley 19.300 art. 29). Write the case id `N` from `demo-reset` on a sticky note.

| # | Role, screen | Do | The screen should show |
|---|---|---|---|
| 1 | Vecino, top bar "Mis proyectos" | "Ver el proyecto" on the Kimal card (badges "Simulación", "Caso destacado") | On tab "Resumen", the stage in plain words ("En evaluación ambiental" under "¿En qué va?") and "Escribir mi observación" under "¿Puedo participar?" |
| 2 | Vecino, same page | Click "Escribir mi observación" (opens tab "Participa"). Write in "Tu observación", check the three boxes under "Antes de enviar, revisa que tu observación:", click "Enviar observación", then confirm "Enviar" in "¿Enviar tu observación?" | A window "Participación ciudadana" marked "Abierta", then after sending: "Recibimos tu observación", with its "Comprobante N.º …" |
| 3 | Evaluador, top bar "Casos" | Open case `N` from the list ("Número de caso" = `N`, then "Abrir", also works). Under "Qué puedes hacer ahora" (tab "Ahora te toca"), click "Emitir ICSARA", then confirm "Emitir ICSARA" in "¿Emitir ICSARA?" | Before: the "SIMULACIÓN" chip, `#N`, the "¿En qué va?" stepper at "Evaluación", and "Emitir ICSARA" showing "Pasa a: Esperando Adenda" and "Fundamento: RSEIA arts. 38, 50". The dialog shows "El caso pasará de «Admitido a trámite» a «Esperando Adenda»." After: toast "Listo: Emitir ICSARA. RSEIA arts. 38, 50", and "¿En qué va?" moves to "ICSARA y Adenda" |
| 4 | Titular, top bar "Mis proyectos" | Open the Kimal row, which shows "SIMULACIÓN". Then the tab "Preguntas del SEA (ICSARA)" | Round 1 of the real ICSARA: 346 observations (a labelled sample of the 1,697), one text box each |
| 5 | Titular, same tab | Answer two or three observations. Pick a PDF in "PDF de la Adenda", then "Presentar la Adenda" | "Quedan … observaciones sin respuesta" (filing anyway is allowed), then "Adenda presentada" |
| 6 | Titular, tab "Documentos" (optional) | "Subir un PDF al caso", then "Subir documento" | The file listed with its "Lectura" status. "Subir un documento no cambia el estado del caso." |
| 7 | Evaluador, reopen `N` | Look at "Emitir ICE" under "Aún no disponibles" before closing anything | "Falta acreditar: que se cierre la participación ciudadana". The kernel will not issue the ICE while the PAC is open |
| 8 | Evaluador | Under "Otras acciones", click "Cerrar participación ciudadana", then confirm "Cerrar participación ciudadana" in "¿Cerrar participación ciudadana?" | The dialog shows "La etapa del caso no cambia: sigue en «Revisión de Adenda»." After: toast "Listo: Cerrar participación ciudadana. Ley 19.300 arts. 29, 30 bis". The "Cerrar participación ciudadana" button disappears: a closed PAC has nothing to close |
| 9 | Vecino, reload the case | Check tabs "Historia" and "Participa" | In "Historia": "Se cerró la participación ciudadana". In "Participa": the window badge reads "Cerrada", with "El SEA cerró esta etapa antes de su plazo" |
| 10 | Evaluador | Under "Ahora te toca", click "Emitir ICE", then confirm "Emitir ICE" in "¿Emitir ICE?" | The dialog shows "El caso pasará de «Revisión de Adenda» a «ICE emitido»." After: toast "Listo: Emitir ICE. RSEIA arts. 44, 56", and "¿En qué va?" moves to "Informe final (ICE)" |

The titular's button says "Presentar la Adenda" and the evaluador's "Historia" tab labels it "Ingresar Adenda". It is the same kernel step, `file_adenda`.

## 3. Talking points, one per step

The kernel rows quoted here are from the generated kernel (`apps/platform/api/platform_api/services/seia_fsm_gen.py`).

- **1-2. The vecino:** observations are accepted only while a participation window is open. An EIA's PAC runs from admission (Ley 19.300 art. 29; corpus `seia/participation.md`).
- **3. ICSARA:** "Emitir ICSARA" from admitted cites **RSEIA arts. 38, 50**. Every move on screen comes with its article, because the Lean proof `every_row_cites_a_source` requires a legal source on every row.
- **4-5. Titular:** these are the real Kimal round-1 observations. The corpus gold set labels **346 of the 1,697** (`seia/benchmark-kimal-lo-aguirre.md`, `gold-kimal-icsara1.md`). Filing the Adenda cites **RSEIA arts. 38, 41, 50, 53**.
- **7. A guarded step:**
  - The ICE cites **RSEIA arts. 44, 56** and needs `participation_closed`.
  - That fact is derived from the case's history, never typed in by a user (ADR-0018; `docs/design/data-model.md`).
- **8. Closing the PAC:** it cites **Ley 19.300 arts. 29, 30 bis** and needs the PAC to be open. That matches the TLA+ spec's `ClosePac`.
- **10. Why verification matters:**
  - The rules are a table in Lean 4, with proofs checked by the Lean kernel: for example `table_deterministic`, `no_rca_without_ice` and `terminal_states_are_dead_ends`.
  - The Python is generated from that table, and CI fails on any drift (ADR-0018). Only the kernel changes a case's state.
  - TLA+ (`specs/seia_procedure`) model-checks the concurrent parts, such as two agencies, PAC and PCPI, and appeals. It has a planted-bug config that TLC must catch, and TLC behaviours replay against the generated Python.

## 4. Known gaps, and how to step around them live

- **There is no ownership model.** Every evaluador sees every case, and every titular sees every simulation. Do not open a second titular tab on another case: open Kimal by name.
- **After step 8 the PAC is closed for the vecino too** (#170, merged). The window badge reads "Cerrada", with "El SEA cerró esta etapa antes de su plazo", and the API refuses a late observation with 409. To show an observation being accepted, do steps 1-2 before step 8.

## 5. If something breaks

| Symptom | Do |
|---|---|
| A step was taken out of order, or the case is in the wrong stage | `make demo-reset CASE=kimal`, note the new `N`, and restart from step 1. The old case keeps its history. |
| "El procedimiento no permite este paso" | Read the reason and the "Fuente:" citation aloud: refusing it is the feature. Then take the step the screen still offers. |
| "No se pudo cargar…" on any screen | Check that the API on port 8000 is up, then reload the page. |
| `demo-check` reports a wrong count | Run the target it names (`make seed-demos`, `make import-cases` or `make import-seed`). |
| Sign-in fails | Switch to the `?rol=` addresses, or use "Modo demo" on "Ingresar" (dev auth mode only, ADR-0029). |
| One role screen fails | There is no separate multi-actor fallback screen. Reload the tab or reopen the case directly by URL (`?screen=vecino&caso=N`, `?screen=evaluador&caso=N`, or `?screen=titular&caso=N`; add `&rol=<role>` in dev auth mode). If that role's view still fails, the other two role tabs keep reading the same case `N`, and you can inspect or advance the case from the API docs at `http://localhost:8000/docs`. |

## 6. Revisión con precedentes (HIF-246)

An agentic pre-filing review: before the titular files a DIA, the agent reads it against what the SEA asked comparable projects in their first ICSARA, and the evaluador receives the same case with an independent review guide. We proved it with a blind test on Datacenter ST5 (Pudahuel): the agent never saw ST5's real ICSARA, only its original DIA and the precedents.

What is real and what is replayed:
- **Findings:** on ST5's original DIA they replay one recorded `gpt-6-luna` run; the run chip on screen gives its date, time and model (editing a chapter in "Nuevo ingreso" can run a live review on that chapter).
- **Precedent funnel:** computed from the committed SEIA inventory.
- **Matches (backtest, for the pitch — not on screen):** a second model proposed 26 matches between the agent's warnings and ST5's 125 real first-ICSARA observations; checking each by hand kept 21 concrete matches.
- **Small n:** one comparable project with a first ICSARA (Data Center SCL02-SCL03). The screen says so: "Basado en 1 expediente comparable con primer ICSARA (RM)."

### Setup

- Run the API and the web app as in section 1. The review is a frontend replay of a committed fixture; it needs no database step.
- Screens: `?screen=nuevo-ingreso&rol=titular` and `?screen=guia-revision&rol=evaluador`. Use two tabs, titular and evaluador: the evaluador tab updates when the titular files.
- Clear the demo state between runs, in the DevTools console of the app's tab, then reload:

```js
["hif.precedentes.dispositions.v1", "hif.precedentes.submission.v1", "hif.precedentes.icsara-draft.v1"].forEach((k) => localStorage.removeItem(k));
```

### Click path

| # | Screen | Click | What appears |
|---|---|---|---|
| 1 | Titular, "Nuevo ingreso" | (open; the draft loads prefilled) | "Borrador de ingreso · Datacenter ST5", prefilled with ST5's original DIA chapter by chapter ("Empezar un borrador en blanco" clears it) |
| 2 | Same | "Revisar con el agente" | Each field shows "En espera de revisión…", then a spinner line, then its verdict: ✓ "Sin observaciones según precedentes", ◐ "Cubierto en parte" or ✗ "El SEA pidió esto a un proyecto similar y no lo encontramos en este texto". "Observación del agente" cards appear under each ✗ and ◐ |
| 3 | Same, two ✗ cards | "Lo corregí" on one, "No aplica" on another | The cards collapse to "Lo corregiste" and "Marcaste que no aplica" |
| 4 | Same | "Presentar al SEA" | Until every ✗ is answered, the screen lists what is left: "Responde N temas que no encontramos («Lo corregí» o «No aplica»)." Once answered and submitted: "Ingreso enviado con tu autorrevisión adjunta." |
| 5 | Evaluador, "Guía de revisión" | (look) | "Ingreso recibido · Datacenter ST5" (with badge "Autorrevisión del titular adjunta"); the agent's own verdict per chapter, ordered by how often comparable expedientes were asked, not by the titular's answers; the titular's answers collapsed under "Declarado por el titular (no verificado)"; "Información adicional del agente"; "Evaluador multipaso SEIA · corrida grabada" with model, date (`6 de diciembre de 2026`) and metrics from the offline ST5 benchmark |
| 6 | Evaluador, "Guía de revisión" (after step 4) | "Revisar con el agente", then "Incluir en el ICSARA", "Editar" or "Descartar" on proposed observations, then "Copiar borrador del ICSARA" | Each chapter runs the agent cascade (✗ "Temas no encontrados", ◐ "Temas parciales", ✓ "Sin temas abiertos") and opens "Observación propuesta para el ICSARA" cards ordered by precedent weight, with the titular's answer as a muted "Declarado por el titular (no verificado): …" line. Included cards turn ✓ "Incluida", the summary counts "… en el borrador del ICSARA", and "Copiar borrador del ICSARA" copies the numbered draft |

### Talking points, one per step

- **Pitch:** "Antes de presentar, ves lo que el SEA ya les pidió a proyectos como el tuyo; y al SEA le llega el expediente con la guía de revisión hecha."
- **1. The DIA:** the real, original ST5 DIA as filed; nothing was edited to make the demo work.
- **2. The review:** each verdict cites a precedent: "Lo que el SEA pidió a {proyecto} (extracto)". The advice is the agent's generalised question, shown apart from the quote.
- **3. Answers:** one click per topic. The titular decides; the agent never blocks filing on its own.
- **4. Filing:** this is a simulation; nothing reaches the SEA.
- **5. Evaluador:** the guide is the agent's independent reading. What the titular declared is collapsed and labelled unverified. Below the brief, "Evaluador multipaso SEIA · corrida grabada" shows the recorded 2026-12-06 CLI benchmark on ST5 (`GPT-6 Luna` vs `Velum inkling-2-mini`, best variant `Sin duplicados`, full multi-pass comparison, and the caveat that ST5 is a development case; details in `docs/research/hif-147-seia-evaluator-results.md`).
- **6. ICSARA draft:** the evaluador reviews the received filing with the agent to draft ICSARA observations, includes, edits or discards each, and copies the draft. As the summary notes: "No es un acto del SEA hasta que el evaluador lo emite."
- **Evidence (say it, it is not a screen):** ST5 got 125 observations in its first ICSARA; we hid them from the agent and compared afterwards (21 concrete matches, hand-checked from 26 model-proposed matches). The backtest lives in `scripts/precedentes` and its result goes in the pitch deck; the app no longer shows it (HIF-251).

Questions to expect:
- **"Is this live?"** On the prefilled ST5 draft, no: it replays one recorded `gpt-6-luna` run, and the chip says when and with which model (editing a chapter in "Nuevo ingreso" can run a live review on that chapter). Running the full DIA review again takes minutes, not a live demo.
- **"How do you know it's right?"** The blind test: a second model proposed 26 matches against ST5's 125 real first-ICSARA observations, and we checked each by hand, keeping 21 concrete matches. It is one comparable project, so read it as a signal, not a rate.
- **"Does it work for a mine in Atacama?"** The precedent ranking already covers the whole SEIA inventory. The observations are mined for 4 expedientes so far; the pipeline is the same for any type and region.
- **"Doesn't this help titulares game the SEA?"** The evaluador gets an independent guide, ordered by what comparable expedientes were asked, with the titular's answers marked "no verificado".
- **"Does 'Presentar' actually file?"** No, it is simulated. The footer says it: "Revisión automática y voluntaria. No es un acto del SEA ni reemplaza la admisibilidad ni la evaluación."

### If something breaks

| Symptom | Do |
|---|---|
| No wifi | The map inset in "Nuevo ingreso" disappears; everything else works offline. |
| The model run is missing from the fixture | The run chip says "Aún no hay una corrida del modelo registrada para esta prueba." Show the outline and the guide, and say the run is missing. |
| Old answers, an old filing, or an old ICSARA draft on screen | Run the localStorage snippet above in each tab and reload. |
