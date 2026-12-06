# Judge-style review, round 1 (HIF-181)

- Commit reviewed: `413b7a0f56eebf28c5b5e3fda6422130a71cfc8b` (`origin/dev`, the GitHub default branch)
- Date: 2026-12-06
- Rubric: Impacto 35%, Creatividad 25%, Funcionalidad 25%, Complejidad técnica 15%
  (`.agents/skills/corpus/hackathon/rules-and-judging.md`, official)
- Static reading only, the app was not run. See [Method](#8-method).

## 1. Verdict

The engineering under this project is real and unusually deep for a hackathon: a Lean-verified
SEIA state machine generates the Python the API runs, a TLA+-checked compare-and-set writer and
Postgres triggers guard every case step, and the pitch's numbers are sourced and replayed against
real expedientes. A judge who follows the README will not see that work: `make up` cannot start
the API because its image leaves out `hif_similares`, a fresh clone has no data and no way to
open a case, and the README describes an agent-tooling template instead of the product. Fix the
image, seed demo data and cases, and rewrite the README's top before anything else; those three
changes alone would move Funcionalidad from 3 to about 6.

| Criterion | Weight | Score (1-10) | Justification |
|---|---|---|---|
| Impacto | 35% | 5 | The problem is sized with sourced figures (`pitch/sources.md:26-109`), but the README carries no impact statement (`README.md:5-7`), the citizen side is a placeholder (`ObservationsScreen.tsx:42-45`) and the hero case's delay sits in stages the kernel does not model (`pitch/evidence/replay-2026-12-06.txt:7-18`) |
| Creatividad | 25% | 6 | A Lean-proved legal state machine whose rows cite their article (`formal/lean/Seia/Proofs.lean:22,158`) plus a replay against real cases is novel for SEIA, but no judge-facing text says so or contrasts it with e-SEIA, Prisma or Revi, and the landing's headline "agent" has no route (`LandingScreen.tsx:11,33-34`) |
| Funcionalidad | 25% | 3 | The API image cannot import `hif_similares` (`apps/platform/api/Dockerfile:6-9`, `services/similares.py:11-14`), nothing creates a case (`services/cases.py:67`, only test callers), two of three audience tabs are placeholders, and the pitch's demo manifest is empty (`pitch/demos/manifest.js:3`). The map works from committed data |
| Complejidad técnica | 15% | 8 | Lean-generated kernel with CI drift check, CAS writer with savepoint and idempotency (`services/cases.py:98-153`), DB triggers, strict mypy/TS, about 1,000 Python tests. Docked for trusting client `actor`/`facts` (`api/routes.py:226-239`) and a full-table scan in the core matcher (`matching.py:280`) |
| **Weighted total** | | **5.2 / 10** | 5×0.35 + 6×0.25 + 3×0.25 + 8×0.15 = 1.75 + 1.50 + 0.75 + 1.20 |

### Blockers

| Id | Blocker | Evidence |
|---|---|---|
| J-01 | The API container cannot start: its image does not contain `hif_similares`, which the routes import at load time | `apps/platform/api/Dockerfile:6-9`; `apps/platform/api/pyproject.toml:6-16` (no `hif-similares`); `.dockerignore:3-10` (allowlist omits `packages/similares`, `packages/documents`); root `pyproject.toml:25` lists both as workspace members; `api/routes.py:38`; `services/similares.py:11-14`; `.github/workflows/ci.yml` builds no image |
| J-02 | No code path creates a SEIA case, so the Evaluación screen answers "No se pudo cargar el caso" for every number and the kernel is unreachable from the UI | `services/cases.py:67` (`open_case`, callers only in `tests/platform/test_cases.py:37,158` and `tests/platform/notifications/test_fanout.py:82`); `api/routes.py:204-246` (no create or list route); `Makefile:37-40`; `EvaluadorScreen.tsx:15-19` |
| J-03 | A fresh public clone has no data: `make import-seed` starts with a file from the private submodule, and the README never mentions seeding | `Makefile:37-38`; `.gitmodules`; `README.md:12-63` (no seed step); `matching.py:280-294` returns "no comparable project" on an empty table |
| J-04 | The README presents the repository as "a starter for teams that build with AI agents", not as the SEIA product | `README.md:5-7`; sections at `README.md:12-124`; no problem, users, demo path or template declaration |

## 2. Strengths a judge would notice

- **A verified kernel that the running code uses.** `formal/lean/Seia/Proofs.lean` proves, among
  others, `only_sea_admits` (`:22`) and `deemed_grant_needs_denuncia_and_5_dias` (`:158`), with no
  `sorry` in `formal/lean`. `seia_fsm_gen.py` is generated from it, `KERNEL_SHA256` is stored on
  every case and event (`services/cases.py:82,136`), and CI regenerates and diffs it
  (`Makefile:127-131`, `ci.yml:154-183`).
- **Concurrency done properly.** `services/cases.py:98-153` takes the step through the kernel,
  appends the event in a savepoint, compare-and-sets the version, checks the SQLSTATE on conflict
  and replays the first outcome for a repeated idempotency key. The protocol is modelled in
  `specs/case_writer/` with a planted-bug config, and real-database race tests exist
  (`tests/platform/test_cases.py:187-211`). Migration `20261206_0015_case_state_trigger.py`
  refuses a state change with no matching event and makes `case_event` append-only.
- **A typed contract end to end.** The nine routes, `openapi.json` and `schema.gen.ts` agree; all
  HTTP goes through `apps/platform/web/src/api/client.ts`; ESLint bans `fetch` elsewhere; CI's
  `contracts` job fails on drift. CI is green on `413b7a0` (lens A, `gh run list`).
- **Strict typing and lint with no shortcuts.** mypy strict, a wide ruff set with raw SQL banned,
  TypeScript `strict` + `noUncheckedIndexedAccess` + `exactOptionalPropertyTypes`
  (`packages/web/tsconfig.base.json:9-11`), ESLint `strictTypeChecked`
  (`packages/web/eslint/index.js:85`). Every `noqa`/`type: ignore` carries a reason.
- **Honest, sourced pitch.** Every on-slide number has an ID, source, date and confidence
  (`pitch/sources.md:26-109`); lens F recomputed N4, N6, C×σ and both savings scenarios and they
  match. The benchmark (142 of 180 real steps accepted) comes from `scripts/seia_replay/replay.py`
  with its output committed (`pitch/evidence/replay-2026-12-06.txt`).
- **A map that works with no API.** `packages/map-data/projects.json` is committed with a
  manifest of sources and licences (`packages/map-data/README.md:18-25`), and includes Dominga.
- **Security hygiene.** No secrets in tree or history (lens C scanned 941 files and 970 commits);
  gitleaks runs over full history in CI (`ci.yml:185-201`); the Cognito token check accepts RS256
  only, checks `token_use`/`client_id`, refuses redirects on JWKS fetches
  (`services/auth.py:149-168,223-239`); PKCE S256 in the browser (`api/cognito.ts:54-69`); Compose
  binds to 127.0.0.1 and pins third-party images by digest (`compose.yaml:84,95`).
- **Visible, traceable effort inside the event window.** 661 commits from 2026-12-05 17:47 to
  2026-12-06 02:58, 86 `HIF-*` ids in messages, 165 of 190 PRs naming a Linear issue, 31 ADRs with
  a generated index, four hand-offs (lens E, from `git log` and `gh pr list`). The template start
  is named honestly in `9806f68`.

## 3. Bugs (code that would fail)

| Id | Bug | Evidence | Fix |
|---|---|---|---|
| J-01 | `make up` and the production deploy build an API image without `hif_similares`; uvicorn (or `uv sync --frozen`) fails, the health check never passes, `platform-web` never starts | See blockers. `compose.yaml:71-73` waits for a healthy API; `scripts/deploy.sh:64` builds the same Dockerfile | Add `"hif-similares"` with `{ workspace = true }` to `apps/platform/api/pyproject.toml`, `uv lock`; `COPY packages/similares` (and every workspace member's `pyproject.toml`, or drop `packages/documents` from the image's sync) and allow them in `.dockerignore`; add a CI job that builds the image and imports `platform_api.main` |
| J-08 | Any signed-in caller can act as any kernel role and supply the guard facts, so `only_sea_admits` and the deemed-approval guard do not hold at the API | `api/schemas.py:278-284` (`actor`, free `facts: list[str]`); `api/routes.py:226-239` passes both through; `services/cases.py:119` merges request facts into the guard set; `seia_fsm_gen.py:1967` says the caller computes facts from the case; `web/src/features/evaluador/role.ts:10-11` hard-codes `"sea"` | Map the caller's Cognito groups or case membership to allowed actors (403 otherwise); accept only a per-actor allowlist of attestable facts (422 otherwise); tests for both |
| J-09 | Stage 1 of the similares matcher ("same comuna") never fires on data loaded by the production importer | `matching.py:239-242` compares `Expediente.comunas_text`; `seia_snapshot.py:231,246` stores only the *unresolved* names there, so it is `NULL` for every matched row; the tests load through a second loader that stores the full list (`scripts/seia_projects_load.py:128`, lens A); the web never sends `comuna` (`SimilaresConsulta.tsx:78`) | Match through `expediente_comuna` (resolved CUTs), derive the subject's comuna from the point in PostGIS, test against the `seia_snapshot` importer, retire the second loader |
| J-21 | The similares panel stays on "Cargando informe…" when the API answers an empty error body | `client.ts:170-171` throws only on a truthy `error`, then returns `undefined`; `SimilaresConsulta.tsx:85` reads `report.similars` inside the success handler, whose throw the sibling rejection handler (`:88`) does not catch; the team already guards the sibling call (`client.ts:119-121`) | `if (data === undefined) throw new Error("No se pudo cargar el informe…")`; add a client test with an empty 502 |
| J-11 | Notification e-mails can never be sent, and their link opens the landing page | `fanout.py:46-98` (`on_step`) writes only for `app_user` case members; `AppUserRepository.sync_profile` (`packages/db/hif_db/repositories/notifications.py:38`) has callers only in tests; `fanout.py:88` links `/casos/{id}`, a route the web app does not have (screens are `?screen=<id>`) | Call `sync_profile` in `require_caller`; let a user follow a case; link to `?screen=evaluador&case=<id>` and read that parameter |
| J-19 | The always-rendered empty project card covers the "Fly Chile" button, the zoom controls and the similares report heading | `ProjectCard.tsx:79-84` renders for `kind: "none"`; `map/projects.css:3-6,178-181` (absolute, z-index 10, top-right); `map/chile-map.css:70-74` (same corner, no z-index) | Render the card only when something is selected and move it to the bottom right; give the fly button its own corner |
| J-25 | Guarded moves are offered but always rejected, because every move is sent with `facts: []` | `features/evaluador/data.ts:46`; `CaseMoves.tsx:44-48` ("Falta acreditar") | Let the evaluator tick the missing facts (within J-08's allowlist) or hide guarded moves |
| J-26 | The year sliders can cross, giving an empty map with no hint why | `components/ProjectFilters.tsx:83-108`; `ProjectOverlay.tsx:176-180` | Clamp each slider at the other's value |

## 4. Inconsistencies

| Where | Says | Code or other source says |
|---|---|---|
| `docs/adr/0018-verified-seia-workflow-kernel.md:43,69` | "**None of this exists yet**"; "Enforced by (planned)" | The index marks it Accepted (`docs/adr/README.md`), and `formal/lean/`, `scripts/gen_fsm.py`, `make check-fsm-drift` and the CI `lean` job all exist |
| `docs/adr/README.md` | 0019, 0020, 0021, 0023, 0025-0029, 0031, 0032 are Proposed; 0030 is missing | The code implements them (for example Cognito, S3, the outbox, docparse); no note explains the 0030 gap |
| `README.md:28-29` | `make up` "builds three images, starts three containers" | `compose.yaml:4,23,63,83,94`: five services (`db`, `platform-api`, `platform-web`, `s3`, `s3-init`) |
| `README.md:79` | Deploys go "through the `DEPLOY_HOOK_URL` secret" | `.github/workflows/deploy.yml:4,21-23` uses AWS access keys and `scripts/deploy.sh` |
| `README.md:96` | "Still to do: a dry run … before the hackathon" | The hackathon is under way |
| `README.md:109-119` (Layout) | Lists apps, packages/db, packages/web, tests, specs | Omits `formal/`, `packages/similares/`, `packages/documents/`, `services/`, `infra/`, `pitch/` |
| Landing (`LandingScreen.tsx:11,33-34`; `audiences.ts:36-40,52`) | "Un agente que cita", "un agente que conoce el SEIA", "Borradores de observaciones" | No route uses `VelumClientDep` or calls `velum_agent`; they appear only in docstrings and definitions (`services/llm.py:15,96`, `api/llm.py:3-4,28-30`) |
| `pitch/content/notes.js:76` | "Esto no es una maqueta: es la plataforma de hoy" | `pitch/demos/manifest.js:3` lists no scenes; two of the four promised clips have no screen |
| `pitch/demos/manifest.js:1` | "Generated by tools/record-demos.mjs" | `pitch/tools/` has no `record-demos.mjs` |
| `pitch/README.md:19` vs `pitch/scenes/s07-demo.js:3-4` | The demo scene "se omite" when empty | The scene code says it is "never skipped" and renders a placeholder |
| `seia_fsm_gen.py:1967` | "`facts` … the caller computes them from the case" | `api/routes.py:233` passes the client's `facts` |
| `services/similares.py:3` | "the API layer never imports `hif_similares`" (justifying a 130-line hand mapper) | No import-linter contract forbids it (lens B, `pyproject.toml:136-138`), and `api/routes.py:11-14` already imports `hif_db` repositories directly |
| `docs/adr/0029-authenticate-with-a-cognito-user-pool.md:7-8` | Auth was added because "nothing recorded who acted on a case" | `CaseEvent` still has no user column (`packages/db/hif_db/models/case.py:103-124`); `caller.sub` reaches only the fan-out |
| `docs/data/seia-seed.md:4-6` | The seed is "not loaded into PostgreSQL yet" | `packages/db/hif_db/importers/seia_snapshot.py` and `Makefile:39` load it |
| Two loaders for one CSV | `seia_snapshot` stores unresolved comunas in `comunas_text` | `scripts/seia_projects_load.py:128` stores the full list; the matcher's tests use the second one (J-09) |
| Navigation names | Landing: "Empresas con proyectos / Agentes de gobierno / Ciudadanía" (`audiences.ts:20,33,46`) | Top bar: "Titulares de proyectos / Evaluación / Ciudadanos" (`app/screens.tsx:26-55`); "Mapa de proyectos" (static JSON) and "Proyectos" (database) are two maps of the same thing |
| `docs/field-guide/index.md:22` | `cd web && npm ci` | The app is at `apps/platform/web` |
| `docs/adr/0003-backend-layers.md:10` | Code "under `app/`" | It lives under `apps/platform/api/platform_api/` |
| `components/citations.ts:4-7` and `components/similaresReportMarkdown.ts:6-9` | `formatCitation` | Implemented twice |

## 5. Top 10 improvements before Sunday 13:00

Ordered by weighted rubric points gained per hour. Point estimates are the reviewers' judgement,
not measurements. Items 5 and 7 depend on item 1; item 7 also depends on item 5.

| # | Improvement | Fixes | Effort | Raises | Est. gain (weighted) |
|---|---|---|---|---|---|
| 1 | Fix the API image: declare `hif-similares`, copy it into the image, allow it in `.dockerignore`, re-lock; add a CI job that builds the image and imports `platform_api.main` | J-01 | S (30 min; +1 h for the CI job) | Funcionalidad | +0.5 |
| 2 | Reword the landing copy to what ships ("Cada paso cita su artículo de ley; cada predicción cita expedientes reales"), mark agent bullets "próximamente" | J-05 | S (15 min) | Creatividad, Impacto | +0.15 |
| 3 | Rewrite the README's top: product name and pitch, two sourced problem numbers, the three users, what works today, a 5-step demo script (`make up` → seed → `?screen=mapa` → double-click with a tipología → open a seeded case), a "Qué existe / qué hacemos distinto" table (e-SEIA, Prisma, Revi), and a "Built at the event / from the template" section citing `9806f68`. Move agent tooling under "How we built it" | J-04, J-15, J-24, J-27 | S-M (1 h) | Impacto, Creatividad | +0.6 |
| 4 | Reframe the pitch: Dominga as a one-line hook, then ST5 or Kimal where the waiting-share model applies; state that appeals are out of scope; add one sourced citizen metric (PAC requests, T9 "+159/+234 días"); disclose that q labels are AI-generated | J-22, J-23, F-14 | S (1 h) | Impacto | +0.35 |
| 5 | Seed demo data from public files: commit the public INE comuna layer under `data/seed/` (or skip the territory step when the submodule is absent), add a seed that opens the replayed expedientes as cases via `cases.open_case` and replays their steps, run both from a one-shot Compose service, and prefill or list the case ids on Evaluación | J-02, J-03 | M (2 h) | Funcionalidad | +0.5 |
| 6 | Polish the first two minutes: translate the map's English strings, stop the empty card covering the fly and zoom buttons, fix the "Cargando informe…" hang | J-18, J-19, J-21 | S (1 h) | Funcionalidad | +0.25 |
| 7 | Record the demo clips (map flight, similares report with citations, a kernel step refused with its article, the replay table), fill `pitch/demos/manifest.js`, drop the titular and ICSARA slots | J-07 | M (1.5 h) | Funcionalidad, Impacto | +0.3 |
| 8 | Replace the two placeholders: Titulares opens the similares consulta with a preselected tipología; Ciudadanos lists projects near a comuna from `/api/projects`. Otherwise remove both tabs | J-06 | S-M (1.5 h) | Funcionalidad, Impacto | +0.25 |
| 9 | Add a dated status update to ADR-0018 listing what exists and where; accept the implemented ADRs; explain 0030; `make adr-index` | J-14 | S (30 min) | Complejidad técnica | +0.08 |
| 10 | Land the open kernel and demo-path work: get PR #160 green, release `seba → dev` and `ricky → dev`, then a `dev → main` release so the deployed app matches the repository | J-12, J-13 | M (2 h, mostly CI and review) | Funcionalidad, Complejidad técnica | +0.3 |

Next after these: enforce actor and facts at the API (J-08, M, Complejidad técnica +0.15) and
push the matcher's filters into SQL with PostGIS (J-10, M).

## 6. All findings

Severity: blocker (the main flow or a judge's first reading fails), major, minor. Source lenses:
A funcionalidad, B complejidad, C security, D frontend, E process, F docs and impact.

| Id | Sev. | Criterion | Finding | Evidence | Fix | Effort | Lenses |
|---|---|---|---|---|---|---|---|
| J-01 | blocker | Funcionalidad | API image lacks `hif_similares` | §1 blockers | §3 | S (M with CI) | A1, B1, C-01, F-02 |
| J-02 | blocker | Funcionalidad | Nothing creates a case; kernel unreachable from UI | §1 blockers | Seed cases (§5 #5) | M | A2, B2, D1, F-05 |
| J-03 | blocker | Funcionalidad | Fresh clone has no data; seed needs private submodule; README silent | §1 blockers | §5 #5, document in README | S-M | A3, E7, F-05 |
| J-04 | blocker | Impacto, Creatividad | README describes the template | §1 blockers | §5 #3 | S-M | A7, B8, E1, F-01 |
| J-05 | major | Creatividad, Funcionalidad | Landing promises an AI agent; no route runs one; LLM, voice (`services/voice/`, 726 lines) and legal clock are unwired | `LandingScreen.tsx:11,33-34`; `audiences.ts:36-40,52`; `api/llm.py:28-30` (deps unused); `seia_fsm_gen.py:2315` (`add_dias_habiles`, called only inside the file and tests); agent is draft PR #165 | Reword now; later ship one cited agent endpoint on the demo path | S (reword), L (agent) | A5, B5, D7, F-03 |
| J-06 | major | Funcionalidad, Impacto | Two of three audience tabs are "en construcción" | `ObservationsScreen.tsx:42-45`; `ProponentsScreen.tsx:31-34`; `app/screens.tsx:24-38` | §5 #8 | S-M | A4, D6, F-04 |
| J-07 | major | Funcionalidad | Pitch demo slide is a placeholder; generator script missing | `pitch/demos/manifest.js:1-3`; `pitch/scenes/s07-demo.js:13-24`; `notes.js:76,81-84`; no `pitch/tools/record-demos.mjs` | §5 #7 | M | A6, F-04, F-12 |
| J-08 | major | Complejidad técnica | API trusts client `actor` and `facts` (broken access control) | §3 | §3 | M | B4, C-02 |
| J-09 | major | Funcionalidad | Comuna stage of the matcher is dead on production data; tests use another loader | §3 | §3 | M | A9 |
| J-10 | major | Complejidad técnica | Matcher loads all ~30,000 expedientes per request, filters in Python, decodes points by hand, O(n²) year step | `matching.py:280` (`select(Expediente)` unfiltered), `:301,312-316`; contrast `repositories/project_groups.py:59-94` (`ST_DWithin`) | Push tipología/region predicates into SQL, use `ST_DWithin`/`ST_X`, compute year diff in `score_candidate` | M | A14, B7 |
| J-11 | major | Funcionalidad | Notifications unreachable; e-mail link dead | §3 | §3 | M | A8 |
| J-12 | major | Complejidad técnica, Funcionalidad | Latest kernel and demo-path work is not on `dev`; the only end-to-end three-role test is in open PR #160 with a red `python` check | `origin/dev..origin/seba` = 198 commits, `..origin/ricky` = 22 (lens B); PRs #160, #170, #174, #190 open (lens E) | §5 #10 | M | B3, E4 |
| J-13 | major | Funcionalidad | Production (`main`) is 508 commits behind `dev`; the deployed app predates the kernel UI and similares | `origin/main` = `ce3fe55` (PR #41); `deploy.yml:5-7` deploys on push to `main` (lens E) | Release `dev → main` after J-01 and J-12; record the deployed commit in the README | S | E5, F-10 |
| J-14 | major | Complejidad técnica | ADR-0018 says the kernel does not exist; 13 implemented ADRs still Proposed; 0030 missing | `docs/adr/0018-verified-seia-workflow-kernel.md:43,69`; `docs/adr/README.md` | §5 #9 | S | B6, E11, F-11 |
| J-15 | major | Event rules, Complejidad técnica | Template use declared only in a commit message, not in the README | `9806f68` (192 files, 15,429 lines, ADRs 0001-0012); `rules-and-judging.md` "Safe assumptions" asks for a README declaration | Section in README (§5 #3) | S | E2, F-09, B8 |
| J-16 | major | Complejidad técnica | Five PRs merged with a failing check (#171, #140 `red-first`; #88, #78, #79 `web`) | `gh pr view` check rollups (lens E); `README.md:75` promises merges "once CI is green" | Comment on each PR with the cause (#171's local red-first evidence is in its body); require CI on `dev` via branch protection | S-M | E3 |
| J-17 | major | Complejidad técnica | No PR has a GitHub review; nearly every merged PR was merged by its own author | Examples: PRs #195, #194, #193 (self-merged, no review). Counts from a `gh pr list --state merged` query at delivery time, later than the reviewed commit `413b7a0`: 175 merged, 173 self-merged, 0 with a GitHub review (lens E had 167 of 169 self-merged) | A teammate approves each release PR; post the review-lens verdict as a PR review; explain the review model in the README | S | E6 |
| J-18 | major | Funcionalidad | English strings on the main demo screen and in error messages | `ChileMap.tsx:103,216,221-223,228,232`; `client.ts:37,43,69,94-96`; `mapData.ts:8` | Translate; keep technical detail out of user messages | S | D2 |
| J-19 | major | Funcionalidad | Empty project card covers fly button, zoom and report heading | §3 | §3 | S | D3 |
| J-20 | major | Funcionalidad, Complejidad técnica | The similares report, the main output, has no styling and shows raw scores and bare ids | No CSS targets `.similares-report`/`.coverage-box` (lens D); bare `<table>` in `SimilaresTable.tsx:15`, `ExpedienteHistory.tsx:10`, `ProblemCatalog.tsx:34`, `UnifiedTimeline.tsx:15`; raw score at `SimilaresTable.tsx:28` | Use the kit's `Table`, `Card`, `Stat`, `Badge`; lead with the prediction; round scores; show `estado` | M | D4 |
| J-21 | major | Funcionalidad | Similares panel hangs on empty error body | §3 | §3 | S | A10, D5 |
| J-22 | major | Impacto | Dominga's delay lies in appeals and political review, which the kernel does not model; the savings model rests on ST5 and Kimal | `pitch/content/dominga-timeline.js:9-16`; recursos and invalidación rejected as "not modelled" (`replay-2026-12-06.txt:7-18`, Cerrillos case); `pitch/sources.md:51,103`; `notes.js:48` ("Si hay recurso") | §5 #4 | S | F-06 |
| J-23 | major | Impacto | Track 01 is a society track, but only titulares' benefit is quantified and the citizen journey is unbuilt; the replay rejects all 15 ST5 PAC requests | `tracks.md:10,14,36-38`; `pitch/content/figures.js:4-13`; `ObservationsScreen.tsx:42-45`; `replay-2026-12-06.txt:35` | §5 #4; accept `request_pac` in `awaiting_adenda` or show it as a known gap | S (pitch), M (kernel) | F-07 |
| J-24 | major | Creatividad | No text contrasts the project with e-SEIA, Prisma or Revi (CChC's own tool) | `sponsors/profiles.md:28`; `hackathon/tracks.md:43`; `docs/handoffs/2026-12-05_demo-spine.md:33` records this risk | Table in README and one line on the solution slide | S | F-08 |
| J-25 | minor | Funcionalidad | Guarded moves always rejected (`facts: []`) | §3 | §3 | S-M | A11 |
| J-26 | minor | Funcionalidad | Year sliders can cross | §3 | §3 | S | D16 |
| J-27 | minor | Funcionalidad | README stale: container count, port table, deploy path, pre-event to-do, layout; requirements mix "to run" and "to contribute" | §4 rows for `README.md`; `README.md:22-23` | Update; split requirements | S | B10, E8, F-10, E7 |
| J-28 | minor | Complejidad técnica | Other stale docs: seed doc, corpus geodata path, field-guide path, ADR-0003 path | §4 | Update the four texts | S | F-11, B6 |
| J-29 | minor | Creatividad, Complejidad técnica | Template `items` CRUD still served; API waits on `s3-init` though no API code reads S3 settings | `api/routes.py:78-89`; `client.ts:47-57`; `compose.yaml:41-55,83-110` | Remove `items` (route, service, model, client, drop migration, `make gen-api`) or label it; drop the API's `depends_on: s3-init` | S | A13, B8, E12, D11 |
| J-30 | minor | Complejidad técnica | Built-but-unmounted web components | `features/evaluador/CaseQueue.tsx`, `IcsaraObservations.tsx`, `data.ts:55-90` (used only by tests) | Mount when endpoints land or move to their branches | S | A11, D11 |
| J-31 | minor | Complejidad técnica | 130-line hand mapper with `Any` to honour a layer rule no contract enforces | `services/similares.py:44-173`, `:124` | Add a `forbidden` contract and type the mapper, or build Pydantic models `from_attributes` | S-M | B9 |
| J-32 | minor | Complejidad técnica | Two test files one test away from the 400-line megafile gate | `tests/platform/test_similares.py` (399), `tests/seia_replay/test_replay.py` (393); `scripts/checks/megafile_check.py:18` | Split by concern before adding tests | S | B11 |
| J-33 | minor | Complejidad técnica | A case step does not record who fired it | `packages/db/hif_db/models/case.py:103-124`; ADR-0029:7-8 | Nullable `triggered_by_sub` on `case_event`, migration, expose in `CaseEventOut`, `make gen-api` | S-M | C-03 |
| J-34 | minor | Complejidad técnica | Auth tests cover only `/api/items`; no inventory test that every write route needs `require_caller` | `tests/platform/test_auth.py:53-54`; no 401 test in `tests/platform/test_cases.py` | Route-inventory test; one 401 test on `applyCaseEvent` | S | C-04 |
| J-35 | minor | Complejidad técnica | No browser security headers while tokens sit in `sessionStorage` | `apps/platform/web/nginx.conf.template:2-27`; ADR-0029:29-31,69-71 | CSP (tested with MapLibre), `nosniff`, `Referrer-Policy`, HSTS | S-M | C-05 |
| J-36 | minor | Complejidad técnica | Deploy uses long-lived AWS keys; Actions pinned by mutable tags | `.github/workflows/deploy.yml:4,21-23`; `ci.yml:24,52,69` | GitHub OIDC with `role-to-assume`; pin actions to SHAs | M | C-06 |
| J-37 | minor | Event rules, Creatividad | README says "MIT" for everything; seed and similares data have no licence note | `README.md` § License (last lines); `data/seed/seia/`; `packages/similares/hif_similares/data/` | "Data" paragraph plus short READMEs like `packages/map-data/README.md` | S | C-07 |
| J-38 | minor | Polish | A committed evidence log contains a team member's absolute local paths (not a secret) | `pitch/evidence/replay-2026-12-06.txt:1-2` | Strip the two warning lines; extend the local-path test to `pitch/evidence/` | S | C-08, F-12 |
| J-39 | minor | Impacto | Pitch docs contradict pitch code (`ask_es` absent, no B1 coverage row) | `pitch/README.md:19`; `pitch/sources.md:123-148`; `pitch/evidence/numbers.md:10` | Align | S | F-12 |
| J-40 | minor | Impacto | Savings scenarios rest on AI-made labels; the slide does not say so | `pitch/sources.md:104-105`; `docs/handoffs/2026-12-05_demo-spine.md:70`; `notes.js:57` | Add "etiquetas generadas por IA, sin revisión humana" | S | F-14 |
| J-41 | minor | Creatividad | Users and screens go by different names; two maps of the same projects | §4 "Navigation names" | One name per user; rename "Proyectos" to "Proyectos cercanos" or merge | S | D8, F-13 |
| J-42 | minor | Funcionalidad | `.env.sample` omits `PLATFORM_AUTH_MODE`, `PLATFORM_COGNITO_*`, `NOTIFY_*`, `RESEND_API_KEY`; `main.py:1` documents a plain uvicorn start that refuses writes | `settings.py:21-24,35-44`; `compose.yaml:35`; `Makefile:42-43` | List them with safe defaults; point `main.py:1` at `make dev-platform-api` | S | A12 |
| J-43 | minor | Funcionalidad | Main flow is mouse-only; no `h1` on the map screen; no a11y lint | `SimilaresConsulta.tsx:57-99`; `ProjectCard.tsx:90`; `packages/web/eslint/index.js:84-93` | "Consultar el centro del mapa" button, hidden `h1`, `eslint-plugin-jsx-a11y` | M | D9 |
| J-44 | minor | Funcionalidad | Map panels have fixed widths and no breakpoints | `map/projects.css:23,181`; `similares-consulta.css:46` | One breakpoint below ~48rem with bottom sheets | M | D10 |
| J-45 | minor | Complejidad técnica | `formatCitation` implemented twice | `components/citations.ts:4-7`; `components/similaresReportMarkdown.ts:6-9` | Import from `citations.ts` | S | D12 |
| J-46 | minor | Impacto | e-SEIA links returned by the API are never shown | `schema.gen.ts:520,557`; `ProyectosScreen.tsx:84-93` | "Ver en e-SEIA" links | S | D13 |
| J-47 | minor | Funcionalidad | Generic empty state on Proyectos | `ProyectosScreen.tsx:50-54`; `packages/web/src/query/QueryView.tsx:29` | Specific `EmptyState` | S | D14 |
| J-48 | minor | Polish | Stale comments ("Spike for ICK-13", non-existent path), plural status label on a single project, no favicon, brand is the event name | `ChileMap.tsx:16-18,67-68`; `ProjectCard.tsx:39`; `index.html:1-12`; `App.tsx:24` | Update comments, singular labels, favicon and product name | S | D15, F-01 |
| J-49 | minor | Visible effort | History noise: 266 merge commits, sync PRs of +286,630 lines (#56), empty and wip commits | lens E (`df3aee5`, `a89d9b7`, `9d46496`, #56, #125, #149) | Explain `chore: sync` PRs in the README; keep feature PRs small; do not rewrite history | S | E9 |
| J-50 | minor | Visible effort | Six author names for four people; no `.mailmap`; non-code work not credited | `git log` (lens E) | `.mailmap`; team section crediting research and pitch | S | E10 |
| J-51 | minor | Visible effort | Hand-offs stop at 00:09; 325 commits after midnight have none | `docs/handoffs/` (lens E) | One hand-off per person at the next shift change | S | E13 |

## 7. Comparison with earlier rounds

No earlier report exists in `docs/reviews/`; this is round 1. Round 2 should compare against the
ids above (J-01 to J-51) and the scores in §1.

## 8. Method

- Commit reviewed: `413b7a0f56eebf28c5b5e3fda6422130a71cfc8b` on `origin/dev`, in the worktree
  `.worktrees/hif-181-judge-review` (branch `chore/hif-181-judge-review`).
- Lenses run, each as an independent read-only subagent: A Funcionalidad (main flow end to end),
  B Complejidad técnica and code quality, C security and public-repo hygiene, D frontend and UX,
  E evidence of work and process, F docs versus code, Impacto and Creatividad.
- Static reading only, the app was not run. No tests, Docker, make, npm or uv were executed. The
  lenses used file reads, `git log` and `gh pr list/view/run list`.
- The aggregator merged duplicates (51 consolidated findings from 76 lens findings), reconciled
  severities, and spot-checked every blocker and major finding by opening the cited file and line.

### Appendix: spot-check results

**Confirmed by opening the cited lines:** J-01 (Dockerfile, both `pyproject.toml` files,
`.dockerignore`, `routes.py:38`, `services/similares.py:11-14`, no docker step in `ci.yml`), J-02
(`open_case` callers), J-03 (`Makefile:37-40`, README), J-04 (README), J-05 (landing copy;
`VelumClientDep` appears only in its definition and docstrings), J-06, J-07 (manifest, no
`record-demos.mjs`), J-08 (`schemas.py`, `routes.py`, `cases.py:119`, `seia_fsm_gen.py:1967`,
`Proofs.lean:22,158`, `role.ts`), J-09 (`matching.py:239-242`, `seia_snapshot.py:231,246`), J-10
(`matching.py:280,301,312-316`), J-11 (`fanout.py:88`, `sync_profile` callers), J-14 (ADR-0018 and
the index), J-18 (`ChileMap.tsx` strings), J-19 (`ProjectCard.tsx`, both CSS files), J-21
(`client.ts:170-171`, `SimilaresConsulta.tsx:85-88`), J-38 (paths present; not copied here),
README deploy text versus `deploy.yml`, `docs/data/seia-seed.md:4-6`.

**Corrected:**
- J-22 (F-06): the cited replay lines (`replay-2026-12-06.txt:7-18`) are the Cerrillos Data
  Center case, not Dominga. The argument holds, because they show the kernel rejecting recursos
  and invalidación as "not modelled", which is where Dominga's delay lies. The evidence is
  reworded accordingly.
- Commit times for when `hif_similares` reached the workspace differ between lenses (A: 00:08-00:23;
  B: 23:47; F: 23:27). They are not needed for J-01 and are omitted.

**Severity reconciled:** J-04 raised to blocker (A and B had major; E and F blocker), because an AI
judge reads the README first and scores Impacto and Creatividad from it. F-03 and F-04 lowered from
blocker to major (J-05, J-07): both are fixable in under an hour and do not stop the main flow.
J-21 kept at major (D) over minor (A), since it hangs the live demo.

**Not re-verified by the aggregator:** claims that rest only on `git` or `gh` output (commit and
PR counts, J-12, J-13, J-16, J-17, J-49, J-50, J-51) are kept as reported by lenses B and E. The
aggregator had no shell in this step, so it could not re-run those commands. J-17 was re-checked
with `gh` at delivery time; its row carries the live counts and example PRs.

**Dropped:** none. Every blocker and major finding's evidence held on inspection.
