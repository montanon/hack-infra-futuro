# Demo runbook: the Kimal simulation, three roles

For the presenter at the 10:00 rehearsal and the 13:00 submission. It was checked against `seba`
at `94d71ba` (after #170). UI text is quoted exactly as it appears on screen.

## 1. Setup (before the audience arrives)

| Step | Command | Notes |
|---|---|---|
| Build the demo database | `make demo-up` | About 3 to 5 minutes, and safe to re-run. It needs the private `data/seia` submodule and the object store from compose. See the table below for what it runs. |
| Fresh Kimal simulation | `make demo-reset CASE=kimal` | Run it between runs. It prints `simulation case <N>`, the case id you type below. The old case keeps its history. |
| API | `make dev-platform-api` | Port 8000, signed in as the dev user unless `PLATFORM_AUTH_MODE` is set (ADR-0029): unset it for the rehearsal. |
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

## 2. Click path on the Kimal simulation

The simulation starts at "Admitido a trámite". It is an EIA: the kernel treats its PAC as open from admission (by law it runs 60 días from the extract's publication, Ley 19.300 art. 29). Write the case id `N` from `demo-reset` on a sticky note.

| # | Role, screen | Do | The screen should show |
|---|---|---|---|
| 1 | Vecino, top bar "Vecino" | "Ver el proyecto" on the Kimal card (badges "Simulación", "Caso destacado") | "¿En qué etapa está?". Under participation, a window "Participación ciudadana" marked "Abierta" |
| 2 | Vecino, same page | Write in "Tu observación", then "Enviar observación" | "Recibimos tu observación", then "Quedó registrada en este proceso de participación." |
| 3 | Evaluador, top bar "Evaluación" | "Número de caso" = `N`, then "Abrir". Then "Emitir ICSARA" | Before: "Caso N", the "simulación" badge, "Etapa actual: Admitido a trámite", and each move with "Fundamento: …". After: "Paso registrado: Esperando Adenda" |
| 4 | Titular, top bar "Titular" ("Mis proyectos") | Open `?screen=titular&caso=N`: the list keeps older Kimal simulations with the same name. Then the tab "Responder ICSARA" | 346 sampled observations of the real round-1 ICSARA (1,697 in all), one text box each |
| 5 | Titular, same tab | Answer two or three observations. Pick a PDF in "PDF de la Adenda", then "Presentar Adenda" | Once the PDF is picked: "Quedan … observaciones sin respuesta" (filing anyway is allowed). Then "Adenda presentada" |
| 6 | Titular, tab "Documentos" (optional) | "Subir un PDF al caso", then "Subir documento" | The file listed with its "Lectura" status. "Subir un documento no cambia el estado del caso." |
| 7 | Evaluador, reopen `N` | Look at "Emitir ICE" before closing anything | "Falta acreditar: participation_closed". The kernel will not issue the ICE while the PAC is open |
| 8 | Evaluador | "Cerrar participación ciudadana" | The case stays in "Revisión de Adenda". The "Cerrar participación ciudadana" button disappears: a closed PAC has nothing to close |
| 9 | Vecino, reload the case | (look) | The "Participación ciudadana" window is now "Cerrada", with "El SEA cerró esta etapa antes de su plazo; abrió el …". "Enviar observación" is gone. The timeline shows "Se cerró la participación ciudadana" |
| 10 | Evaluador | "Emitir ICE" | "Paso registrado: ICE emitido" |

The titular's buttons say "Presentar la Adenda" and the evaluador's say "Ingresar Adenda". It is the same kernel step, `file_adenda`.

## 3. Talking points, one per step

The kernel rows quoted here are from the generated kernel (`apps/platform/api/platform_api/services/seia_fsm_gen.py`).

- **1-2. The vecino:** observations are accepted only while a participation window is open. An EIA's PAC runs 60 días from the extract's publication (Ley 19.300 art. 29; corpus `seia/participation.md`); the simulation starts with it open.
- **3. ICSARA:** "Emitir ICSARA" from admitted cites **RSEIA arts. 38, 50**. Every move on screen comes with its article, because the Lean proof `every_row_cites_a_source` requires a legal source on every row.
- **4-5. Titular:** these are the real Kimal round-1 observations. The corpus gold set labels a sample of **346 of the 1,697** (second-hand; `seia/benchmark-kimal-lo-aguirre.md`, `gold-kimal-icsara1.md`). Filing the Adenda cites **RSEIA arts. 38, 41, 50, 53**.
- **7. A guarded step:**
  - The ICE cites **RSEIA arts. 44, 56** and needs `participation_closed`.
  - That fact is derived from the case's history, never typed in by a user (ADR-0018; `docs/design/data-model.md`, derived facts).
- **8. Closing the PAC:** it cites **Ley 19.300 arts. 29, 30 bis** and needs the PAC to be open. That matches the TLA+ spec's `ClosePac`.
- **10. Why verification matters:**
  - The rules are a table in Lean 4, with proofs checked by the Lean kernel: for example `table_deterministic`, `no_rca_without_ice` and `terminal_states_are_dead_ends`.
  - The Python is generated from that table, and CI fails on any drift (ADR-0018). Only the kernel changes a case's state.
  - TLA+ (`specs/seia_procedure`) model-checks the concurrent parts, such as two agencies, PAC and PCPI, and appeals. It has a planted-bug config that TLC must catch, and TLC behaviours replay against the generated Python.

## 4. Known gaps, and how to step around them live

- **The evaluador has no queue.** Type the case id in "Número de caso". `?screen=evaluador&caso=N` opens it directly.
- **There is no ownership model.** Every evaluador sees every case, and every titular sees every simulation. Always open the titular's case by `?caso=N`, never by its name in the list.
- **Raw guard codes:** the evaluador's "Falta acreditar:" line shows codes such as `participation_closed`. The titular's "Antes falta:" shows them in Spanish. Read them aloud as "the kernel needs participation closed".

## 5. If something breaks

| Symptom | Do |
|---|---|
| A step was taken out of order, or the case is in the wrong stage | `make demo-reset CASE=kimal`, note the new `N`, and restart from step 1. The old case keeps its history. |
| "El kernel rechazó el paso" | Read the reason and the "Fuente legal" aloud: refusing it is the feature. Then take the step the screen still offers. |
| "No se pudo cargar…" on any screen | Check that the API on port 8000 is up, then reload the page. |
| `demo-check` reports a wrong count | Run the target it names (`make seed-demos`, `make import-cases` or `make import-seed`). |
| Sign-in fails | Switch to the `?rol=` addresses (development build only). |
| One role screen fails | Fallback: top bar "Vista por actor". Type `N`, then "Abrir". All three columns ("Vecino", "Evaluador (SEA)", "Titular") show their moves with "Fundamento", and a step in one column refreshes the other two. |
