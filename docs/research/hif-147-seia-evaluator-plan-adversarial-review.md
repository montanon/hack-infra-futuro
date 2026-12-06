# Adversarial review of the HIF-147 work plan v2

- Plan: `docs/research/hif-147-seia-evaluator-work-plan.md` at `1dd7eff` (branch
  `feat/hif-147-seia-evaluator-agent`, worktree `.worktrees/hif-147`).
- Reviewer: separate session, read-only. Nothing was edited, staged or committed (except this
  file, the requested output). No live model call. Nothing from `data/seia` is quoted; only
  aggregate sizes and counts computed locally. `.env` was not read (only the presence of a key
  line was checked, without printing it).
- Versions checked: `pydantic-ai-slim` 2.79.0 and `openai` 3.65.0 (`uv.lock`, `.venv`). GPT-6 Luna
  facts from https://developers.openai.com/api/docs/models/gpt-6-luna (fetched 2026-12-06).
- Review time: Sunday 2026-12-06 05:17 (-03). Submission is 13:00; the schedule advises a
  feature freeze around 10:00 (`.agents/skills/corpus/hackathon/schedule.md:31,44`).

## Summary answer

**Go with changes.** The direction is right: measure first, fix the metric, move to Luna, then
fan out by ICSARA chapter. Four parts of the plan would still produce a useless or unbounded loop
and must change before the workflow starts:

1. **The 600k cap does not fit the fan-out, and as written it cannot be enforced.** Routing
   with the project description shared across chapters needs about 1.2M-1.7M tokens per run
   with no retries. Pydantic AI checks the cap only after each response, so 11 parallel calls
   can overshoot it by the size of every call in flight. It is not enforced at all when the
   server omits usage, and SDK transport retries are never counted. A shared budget across
   several `agent.run` calls works (`usage=`), but the default `request_limit=8` then breaks a
   12-call run.
2. **The stop rules measure noise.** +0.05 is 1.3 of 26 rows. One evaluator's partial-match
   calls moved iteration 2 by 0.038 (0.269 vs 0.231). The gold labels themselves have kappa 0.71.
   "Two consecutive iterations" can only fire at iteration 3, which is also the hard cap, so the
   rule never acts. The target under the new metric is not stated.
3. **Production infrastructure.** API tasks reach the internet through a NAT gateway. A NAT
   gateway drops a TCP connection after 350 s of silence, so a 15-minute non-streamed request
   fails in production even though it works on a laptop. Also, the proposed in-process worker
   (the notifications pattern) dies on every deploy, and retries after a restart are a token
   loop that no per-run cap sees.
4. **Responses for every agent reverses ADR-0026**, which chose Chat Completions and rejected
   Responses by name. That needs an ADR. The plan also calls Velum the preferred production
   model, but the corpus and ADR-0026 both say the Velum key expires after the event.

None of the user's fixed decisions is technically impossible. Responses-only works with Pydantic
AI on OpenAI and is configurable for a compatible server; whether Velum's `/v1/responses`
holds up is a live question. The 600k figure was given as "como 600K o algo así", so it can be
replaced by a value derived from measured input sizes without overriding the user's intent:
no infinite loops.

## Findings

Severity: **blocking** = the workflow would loop, spend without bound, or reach a conclusion the
data cannot support; **should-fix** = a likely failure or rework; **note** = a small correction.

### B1. Blocking. The token cap is incompatible with the fan-out and is not enforced the way the plan says

- **Plan:** §3 "Cortes duros" (`UsageLimits(total_tokens_limit=600_000)`, "sumando entrada,
  salida y reintentos de todas las llamadas"), §F2 "Todas las llamadas de una corrida comparten
  el tope de 600k tokens".
- **Evidence**
  - **Input sizes**, computed from `eval/frozen-input.json`: 1,009,844 characters in 11 sections.
    At 3-4 characters per token:
    - Cap. 1 (description): 23.6%, ~60-80k tokens.
    - Cap. 3 (art. 11): 20.0%, ~50-67k.
    - Cap. 10 Ficha: 26.8%, ~68-90k.
    - Cap. 6 (normativa and PAS): 9.0%, ~23-30k.
    - Cap. 2, 4 and 5 together: 18%, ~46-61k.
  - **The gold needs Cap. 1 outside ICSARA chapter 1.** In
    `.agents/skills/corpus/seia/gold/st5-icsara1.csv`, 12 of the 26 detectable rows are ICSARA
    chapter 1. The cross-chapter rows R1-C5-067, R1-C5-072, R1-C9-082 and R1-C11-116 cite
    `dia-cap1` as well as the chapter they are routed to. So the routed calls for ICSARA chapters
    5, 9 and 11 need Cap. 1.
  - **Budget estimate.**
    - With Cap. 1 and the form as a shared base in each of the 11 calls: about 1.05M-1.34M input
      tokens, plus 0.1M of instructions, plus 0.05M-0.2M of output and reasoning. That is
      **1.2M-1.7M with no retry**.
    - With strict routing (each section in one call; Cap. 4 and Cap. 6 in two or three): about
      0.5M-0.7M. That is at the cap with no headroom, and it gives up the cross-chapter evidence
      above.
  - **How Pydantic AI 2.79.0 checks the cap** (`.venv/.../pydantic_ai/usage.py`):
    - `check_before_request` (lines 638-655) tests `usage.total_tokens > total_tokens_limit`
      against the tokens **already used**, not the next request's. Token limits are "checked
      after each response" (line 552). A request that starts at 590k is sent and billed.
    - Under a semaphore of k, all k in-flight calls pass the check before any of them reports
      usage. The overshoot is up to k × the per-call size.
    - When a response omits usage, the limits "cannot be fully enforced", and you only get a
      `UsageLimitUnavailableWarning` (lines 712-720). This is open for Velum: its usage
      reporting is not in the docs (`corpus sponsors/velum.md`).
    - `request_limit` and the token limits ignore SDK/HTTP transport retries (lines 564-570). A
      timed-out 15-minute attempt that the server still processed is billed and never counted.
      So "sumando reintentos" cannot be enforced.
    - `input_tokens` includes cached-prefix tokens (line 597), so caching does not stretch the
      cap.
  - **Sharing across runs is possible.** `agent.run(..., usage=...)` uses the object you pass
    (`agent/__init__.py:2129`, `usage = usage or RunUsage()`). The docstring says a run "given
    `usage=` counts on from that usage" (`usage.py:554-557`). One `RunUsage` passed to every
    chapter run makes them share the cap. But the module's
    `DEFAULT_USAGE_LIMITS = UsageLimits(request_limit=8, tool_calls_limit=4)`
    (`seia_evaluator_agent.py:130`) would then count all 12 runs' requests together, and the
    run would fail with `UsageLimitExceeded` on the 9th request.
  - **Pre-flight counting.** `count_tokens_before_request=True` enforces only the input limits
    ahead of a request, never `total_tokens_limit`. It is supported for OpenAI Responses
    (`usage.py:604-613`); on Velum it is unknown.
- **Failure scenarios**
  - (a) Shared base plus a 600k cap: every run fails with `UsageLimitExceeded` after about half
    the chapters. The loop reads that as "the agent fails".
  - (b) Strict routing to stay under 600k: the cross-chapter rows become unreachable by
    construction (at least 4 of 26 detectable rows, 0.154 of recall). The loop then tries to fix
    them with prompt text.
  - (c) On Velum with no usage reported, the cap is silently inert.
- **Proposed change**
  1. Define the budget in three layers:
     - per call: `per_request_input_tokens_limit` of about 250k, which also keeps each call
       below Luna's 272k price step;
     - per run: one shared `RunUsage`, with `total_tokens_limit` set from a deterministic
       pre-flight estimate (routed characters ÷ 3, plus instructions, plus an output allowance
       per call, × 1.3) and a hard ceiling. Recommend 1.5M, about $0.15 a run on Luna;
     - `request_limit` = 3 × the number of calls, and `tool_calls_limit` sized the same way.
  2. Refuse a run before any call when the estimate is above the ceiling.
  3. Turn `UsageLimitUnavailableWarning` into an error (`warnings.simplefilter("error", ...)` in
     the run entry point), so a provider without usage fails closed.
  4. Set SDK `max_retries` to 1 for long calls, and add a test with `FunctionModel` showing the
     shared cap stops a multi-run fan-out.
  5. Keep 600k as the cap of the single-call Luna baseline, which is one ~300k request plus at
     most one output retry.
  6. Ask the user to confirm the 1.5M ceiling. The alternative is to keep 600k and accept strict
     routing; state its cost of at least 0.154 of reachable detectable recall.

### B2. Blocking. The stop rules and the target cannot tell signal from noise

- **Plan:** §3 "máximo 3 iteraciones, y un corte si el recall detectable no sube al menos 0,05 en
  dos iteraciones seguidas"; §F0 metric; §F2 "Hecho cuando ... un evaluador nuevo los puntúa".
- **Evidence**
  - The denominator is 26 detectable rows, so one row is 0.038. The 0.05 threshold is 1.3 rows.
  - **Evaluator variance.** The iteration-2 evaluator counted 4 "generous partials". Without
    them, detectable recall is 0.231 instead of 0.269, and precision 0.172 instead of 0.234
    (`eval/iter-2/evaluation.md`, Metrics). That spread comes from one evaluator's judgement on
    one output.
  - **Gold noise.** The gold labels are model-annotated, with agreement 111/125 and Cohen's
    kappa 0.71 (`corpus seia/gold-st5-icsara1.md:21-22,69`). 14 of the 26 detectable rows have
    `confidence` medium or low (count from `gold/st5-icsara1.csv`).
  - **Sampling variance.** Run-to-run variance has never been measured: each iteration is one
    run.
  - **The stagnation rule is dead.** With at most 3 iterations, "two consecutive iterations
    below +0.05" needs iterations 2 and 3. It can only fire at iteration 3, which is also when
    the hard cap stops the block.
  - **The target is not restated.** `metrics-definition.md` has `detectableRecall >= 0.80 and
    precision >= 0.80`. The plan changes precision but never says the new target. Four of the 26
    detectable rows are annex-only and not in the input (`metrics-definition.md`, Diagnostic),
    so 0.80 means 21 of the 22 visible rows (95%). That is not a reachable bar for a loop. F6
    ("ronda 2 solo cuando la ronda 1 pase su objetivo") then never opens.
  - **Enforceability.** The token cap is in code. The 3-iteration cap can be a workflow loop
    bound. The "+0.05" rule has no machine-readable source: `eval/iter-2/evaluation.json` has
    only `iteration` and `targetMet` as top-level scalars, and `loop-gate.json` only a verdict
    and finding ids.
- **Failure scenario:** iteration 2 gains one row (+0.038, under the threshold) and iteration 3
  loses one. Each delta is within one evaluator's partial-match calls. The block "stops for
  stagnation", or continues, on noise, and the replan inherits a conclusion the data does not
  support.
- **Proposed change**
  1. Count rows, not ratios. A change is an improvement only if matched detectable rows rise by
     at least 3 (about 0.115) with formal precision not lower. A block stops after any single
     iteration below that, or after 3 iterations, whichever comes first.
  2. Pre-register the target on input-visible detectable rows (22), for example ≥ 0.6 visible
     detectable recall and ≥ 0.6 formal precision for the development case, and a separate,
     written target for the clean test case. These numbers are a decision for the user; the
     plan must state some number.
  3. At each milestone run every configuration twice. Tokens are cheap; report both runs and
     their mean.
  4. The evaluator writes a match ledger: (agent observation number, gold `obs_id`, `full` or
     `partial`, a one-line reason) in `evaluation.json`, plus numeric fields (`matchedDetectable`,
     `matchedFormalPrecision`, `duplicates`, `repeats`).
  5. A small script outside the repo (`eval/gate.py`) computes the stop decision from two
     `evaluation.json` files. The LLM never decides "stop or continue".
  6. In F0, have one evaluator session re-score iterations 1 and 2 under the old metric too. The
     difference from the recorded scores is a free estimate of evaluator drift.

### B3. Blocking for READY (process). Responses "para todo" reverses ADR-0026 without an ADR

- **Plan:** §F1 "Responses API para todo; nada de Chat Completions"; "Se generaliza la función
  de HIF-109".
- **Evidence**
  - `docs/adr/0026-pydantic-ai-agents-on-velum-inkling.md` (Accepted) decides "Inkling over
    **Chat Completions**" and lists "The Responses API instead of Chat Completions" as a rejected
    alternative.
  - The same decision is written into `llm.py:1-60` (the `velum_model` docstring) and the field
    guide ("velum_agent ... on Velum's Inkling").
  - It is enforced by `.agents/rules/python.md` rule 10 and `tests/platform/test_llm.py`
    (16 tests).
  - AGENTS.md §5 (definition of done) requires an ADR for a hard-to-reverse decision.
    `scripts/checks/decision_refs_check.py` fails on citations of a superseded ADR, so every
    `ADR-0026` reference must be updated when 0026 is superseded.
- **Failure scenario:** the F1 PR changes the shared factory. Review (`review-pr`, Codex rules:
  "a rule or gate loosened with no ADR") flags it, or `decision_refs_check` fails after someone
  marks 0026 superseded. Either way, `pr.sh ready` does not print READY before the freeze.
- **Proposed change:** add an F1 step to write ADR-0027, "Responses API and endpoint configs for
  agents", which supersedes 0026's API-surface clause only, then run `make adr-index`. Scope it
  to the evaluator. Other agents keep Chat Completions until they opt in through the endpoint
  config. There are none on `dev` yet (`api/routers/llm.py` has no routes), so "para todo" adds
  nothing today but churn. Keep `velum_model`, `velum_http_client`, `VelumClientDep` and
  `VelumSettingsDep` as thin wrappers so `api/llm.py`, `main.py` and the 16 tests keep their
  names.

### S1. Should-fix (blocking for the production claim). 15-minute silent requests die behind the NAT gateway

- **Plan:** §F1 "cada request tiene un timeout alto (orden de 15 minutos)"; §F1 Infraestructura.
- **Evidence**
  - API tasks run in private subnets with `assign_public_ip = false` (`infra/ecs_apps.tf:101-103`)
    and route out through `aws_nat_gateway.main` (`infra/network.tf:45,70`).
  - AWS: "If a connection that's using a NAT gateway is idle for 350 seconds or more, the
    connection times out", and the gateway then answers with RST
    (https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-troubleshooting.html#nat-gateway-troubleshooting-timeout).
  - A non-streamed Responses call sends no bytes until it completes. Iterations 1-3 took
    875-1338 s on a laptop, where no NAT sits in between.
- **Failure scenario:** in ECS, a chapter call that reasons for more than 6 minutes gets RST. The
  SDK treats that as a connection error and retries up to `max_retries` times, and each attempt
  is billed server-side but not counted (B1). The job ends in `ModelConnectionError` after up to
  75 minutes.
- **Proposed change:** in F1, make the model factory either stream the response (Pydantic AI
  streams when the run uses `event_stream_handler` or `run_stream`/`iter`; Luna supports
  streaming) or set TCP keepalive below 350 s on the HTTP transport. Streaming is preferred: it
  also gives liveness for logs. Record "NAT idle 350 s" as a requirement of the worker issue.
  Also consider Luna's `openai_background=True` (Responses background mode with polling,
  `_settings.py:459-465`). It needs a stored response, so it applies to OpenAI only. The ALB
  60 s default is irrelevant to the worker, because the worker is not behind the ALB; it matters
  only for the 202 and status-polling endpoints, which are fast.

### S2. Should-fix. The in-process worker pattern loses runs on every deploy, and job retries escape the cap

- **Plan:** §F1 "Se puede seguir el patrón del worker de notificaciones (HIF-115, `SKIP LOCKED`)";
  "reanudable o reintentable sin duplicar resultados"; §F5.6.
- **Evidence**
  - The notification worker runs inside the API task's lifespan
    (`platform_api/main.py:43,56`).
  - The API service deploys with `deployment_minimum_healthy_percent = 100` and
    `deployment_maximum_percent = 200` (`infra/ecs_apps.tf:95-96`), with a 30 s
    `deregistration_delay` (`infra/alb.tf:21`).
  - The API container sets no `stopTimeout` (only the db container has one:
    `infra/ecs.tf:63-65`), so Fargate's 30 s default applies (120 s is the maximum).
  - The API task has 256 CPU units and 512 MB (`infra/variables.tf:136,142`).
  - `checker_run`, `finding` and `finding_match` belong to slice **S6 (HIF-65)**
    (`docs/design/data-model.md:884`), and `packages/db/hif_db/models/` has no `benchmark.py`.
- **Failure scenario:** each push to `dev` during the hackathon restarts the API task. A 20-minute
  evaluation is killed 30 s after SIGTERM, and "retry on restart" starts it again with a fresh
  per-run cap. Ten deploys mean ten full spends, which is the unbounded loop the user asked to
  prevent.
- **Proposed change:** keep F1 free of infra changes (the plan is right there). Write these
  requirements into the separate worker issue now:
  - the job runs outside the API service (a one-off `aws ecs run-task`, like `migrate` in
    `ecs_apps.tf:125-145`, or a small worker service with `stopTimeout = 120`);
  - `max_attempts = 2`, and a token ledger per job that sums all attempts against one ceiling;
  - per-chapter checkpointing, so a retry reruns only the chapters that did not finish;
  - a lease with a heartbeat;
  - idempotent `finding_key` values;
  - the job table depends on HIF-65 (S6), which is not built yet.

### S3. Should-fix. F1 changes two variables, and F1+F2 three; the first Luna run is not pinned

- **Plan:** §3 "Una hipótesis por iteración"; §6.2 "Un workflow con F0 + F1, con la primera
  corrida en GPT-6 Luna".
- **Evidence:** F1 changes the provider (Velum to Luna) and the API surface (Chat Completions to
  Responses) at once. The definition differs between iterations (`9a07fd8`, `5c4cc2e`,
  `afd39f7`), and the plan does not say which one the Luna baseline uses.
- **Failure scenario:** Luna scores 0.35. Nobody can tell whether the model, the API surface,
  the definition at HEAD or sampling noise caused it, so F2's gain has no baseline.
- **Proposed change**
  1. Luna baseline: single call, definition and code pinned to a named commit (recommend HEAD,
     which is what iteration 3 ran), Responses API, a stated `reasoning_effort` (Luna's default
     is `medium`), two runs.
  2. Velum `/v1/responses` probe: one realistic-size call (≥ 100k tokens of the frozen input,
     structured output, three tries). It reports pass or fail. It is not a scoring run.
  3. F2: same model and effort as step 1, fan-out only, two runs.

### S4. Should-fix. Filing-to-ICSARA routing is brittle, and the cross-chapter pass is not specified

- **Plan:** §F2 "Un mapa determinista enruta las secciones de la DIA a los 11 capítulos ... una
  pasada corta de consistencia entre capítulos trabaja sobre un resumen de cifras clave".
- **Evidence**
  - **ST5's filing numbering differs from the ICSARA's.** In the filing, Cap. 2 is contingencias
    (ICSARA ch. 5), Cap. 3 is art. 11 (ICSARA ch. 4), Cap. 4 is PPP regional and comunal
    (ICSARA ch. 7 and 8), Cap. 6 is normativa plus PAS (ICSARA ch. 2 and 3) and Cap. 10 is the
    Ficha (ICSARA ch. 6). There is no Cap. 8 or 9 (`eval/frozen-input.json` titles; review
    C7).
  - EDCSCL11's DIA is a single 1.3 MB HTML page (case-taxonomy table, line 163). Cap. 3 uses
    unnumbered uppercase headings (`expediente-anatomy.md:169-176`).
  - The gold has 6 `cross_chapter_mismatch` and 5 `internal_contradiction` rows among its 26
    detectable rows (42%). An EIA has 17 ICSARA chapters
    (`hif-147-seia-evaluator-case-taxonomy.md:93`).
- **Failure scenarios**
  - (a) A test DIA titles its contingency chapter "Capítulo 5. Plan de Prevención de
    Contingencias". A number-keyed map sends it to ICSARA ch. 5 by luck, or to ch. 8 by number,
    and a section matching no key is silently dropped.
  - (b) "Resumen de cifras clave" is left to the coder. One coder makes each chapter call emit
    figures, another adds an extraction LLM call, and the consistency findings collide with the
    chapter calls' own `inconsistencia` items with no dedupe rule.
- **Proposed change**
  1. Route by normalised title keywords, never by number. Send the form and Cap. 1
     (description) to every call as a shared base; this is why B1 needs the larger ceiling.
  2. Send any unmatched section to ICSARA ch. 11 and to the shared base, and log it in
     `run-meta.json`.
  3. Raise an error for `Instrument.EIA`.
  4. Test the router with the chapter-title lists of at least three DIAs (titles are public
     metadata).
  5. Each chapter call returns `observations` plus `key_figures:
     list[KeyFigure(name, value, unit, filing_reference)]`, capped at about 30.
  6. The consistency pass receives only the merged `key_figures` and returns `inconsistencia`
     items, each with an owning ICSARA chapter.
  7. Code drops a consistency item when the owning chapter already has an `inconsistencia`
     citing the same `filing_reference`. Code numbers 1..n in chapter order, and
     `check_round_one`'s numbering retry goes away (review 3.1).

### S5. Should-fix. The metric changes can be gamed

- **Plan:** §F0 "Las observaciones extra que calzan con una fila del gold ya acertada se cuentan
  aparte como duplicadas y no bajan la precisión"; "El objetivo aplica a las formales".
- **Evidence**
  - Iteration 2's 19 duplicates "repeat an earlier one in another chapter"
    (`eval/iter-2/evaluation.md`). They are repeats of the same request, which definition
    rule 16 forbids, not splits of a multi-request row.
  - The agent chooses its own `category`, so it decides whether an item falls under the formal
    precision target.
- **Failure scenarios**
  - (a) A fan-out where each chapter restates the same likely request scores as if it were
    clean, yet a human evaluator gets five copies.
  - (b) The agent labels uncertain formal claims `aclaracion_o_estudio`. Formal precision rises
    and no target notices.
- **Proposed change**
  1. Split extra matches into **split**, a different explicit request of the same gold row,
     which is neutral, and **repeat**, the same request again, which counts as noise in
     precision.
  2. Report a duplicate rate with a ceiling (for example repeats ≤ 10% of outputs).
  3. Keep an overall precision floor next to the formal target. Report category accuracy on
     matched items as a guard, and count `aclaracion_o_estudio` items matching a detectable
     gold row as category errors.

### S6. Should-fix. Velum: production preference against key expiry, and the Responses fallback

- **Plan:** §F1 "Velum `inkling-2-mini` ... es la preferida a mediano plazo ... Si no funciona,
  se reporta"; §5 `PLATFORM_LLM_PROVIDER=velum` in `infra/app_env.tf`.
- **Evidence: key expiry**
  - `corpus sponsors/velum.md` says the key is "valid only during the event". ADR-0026
    Consequences: "After the event the key expires".
  - Production sets `PLATFORM_LLM_PROVIDER = velum` (`infra/app_env.tf:14`).
- **Evidence: Responses on a compatible server**
  - The corpus lists `POST /v1/responses` as Velum's preferred route. Pydantic AI 2.79.0 has the
    compatibility switches:
    - `openai_store` (`_settings.py:82`);
    - `openai_send_reasoning_ids` (`:307`);
    - profile `openai_responses_requires_store_false` (`_responses_model.py:2249-2252`);
    - profile `openai_supports_strict_tool_definition` (`profiles/openai.py:322`).
  - `openai_previous_response_id` (`:337`) needs stored responses: never on Velum.
  - In iteration 3, Velum answered with plain text three times (`eval/iter-3/AGENT_FAILURE.md`),
    although Pydantic AI sends `tool_choice='required'` when only output tools are allowed
    (`_responses_model.py:2436-2443`, `_chat_model.py:987-989`). That is evidence Velum may not
    honour `tool_choice`, or that output was cut, on either API.
- **Failure scenarios**
  - (a) After the event, production keeps `velum` and every evaluation fails with 401.
  - (b) The Velum probe fails, and the workflow waits for a decision nobody wrote down.
- **Proposed change**
  1. The production default is `openai` until a post-event Velum agreement exists; ask the user
     to confirm. Change `infra/app_env.tf:14` in the worker issue, not in F1.
  2. Pre-state the fallback: if the Velum probe (S3 step 2) fails, Velum is out of the evaluator
     path, Luna is the only endpoint, and the user decides whether to revisit. Chat Completions
     comes back only on an explicit user decision.
  3. On Velum, set `openai_store=False` and `openai_send_reasoning_ids=False` and never use
     `previous_response_id`.
  4. On Luna, use strict structured output (`NativeOutput`, or `ToolOutput` with a strict
     schema), so the plain-text failure class cannot recur.

### S7. Should-fix. The leakage controls are weaker than they read, and the similares data is not neutral

- **Plan:** §3 "El fixer solo recibe clases de error parafraseadas ... se revisa con grep"; §F3
  on-demand cases and "el servicio de similares de `dev`".
- **Evidence**
  - **Grep finds names, not paraphrases.** It found 0 ST5 terms, yet the §11 checklist
    paraphrases ST5's missed rows one to one (review-parallel 4.1).
  - **Errors already reach the fixer at object level.** `eval/iter-2/evaluation.md` describes
    misses at object level ("wrong vehicle emission standard", "superseded national energy
    policy"), and a fixer that reads it has seen row-level answers.
  - **The similares data holds the likely test candidates.**
    `packages/similares/hif_similares/data/problems/` holds problem summaries for 6
    expedientes: 2143763121 (Cerrillos), 2152236746 (EDCSCL11), 2161802015 (ST5) and three
    others (2152904629, 2152920300, 2155167505). These are likely the RM data-centre DIAs that
    F3 would pick as the clean test.
  - **Undated precedents pass the date cutoff** (`seia_evaluator_tools.py:52-55`; review 4.3).
  - **The similares service is not a drop-in finder.** `services/similares.py:15-40` needs a
    sync `Session` and `lon`/`lat`. `SimilarProjectsFinder` takes typology, region and comuna,
    and `ProjectProfile` has no coordinates.
- **Failure scenarios**
  - (a) The clean test case is 2152920300. Its ICSARA problems are already committed in
    similares and were read while building that package, so the score is not clean.
  - (b) F3 wires similares in an afternoon and finds it needs a DB session and coordinates the
    agent does not have.
- **Proposed change**
  1. Define "clases de error" as a closed list: (ICSARA chapter × category × one of about 10
     generic defect classes), with counts only. The evaluator writes that list to a separate
     `fixer-brief.json`, and the fixer reads only that file.
  2. State that ST5 scores are development scores forever, whatever the checklist provenance.
  3. Pick the clean test case outside the 6 similares expedientes, or put it in
     `excluded_expedientes` and make the adapter fail closed.
  4. Drop undated precedents when `filed_before` is set.
  5. Defer the similares adapter until it can take a DB session and coordinates. Use code-side
     prefetch (S8) from packs in the agent folder instead.

### S8. Should-fix. A model-invoked retrieval tool multiplies tokens in a fan-out

- **Plan:** §F3 "Una tool de recuperación devuelve resúmenes ... solo cuando el agente los pide".
- **Evidence:** each tool round-trip resends the whole conversation. Review C8: the
  always-unavailable tool made iteration 1 send the ~300k prompt at least twice. In a fan-out, a
  tool call in each of 11 calls doubles about 1.2M of input. Cached input still counts in full
  toward the cap (`usage.py:597`).
- **Failure scenario:** chapter calls call the tool "to be safe", so token use doubles and B1's
  ceiling trips on a normal run.
- **Proposed change:** implement "on demand" as **code-side prefetch per chapter**. A
  deterministic rule picks the chapter and need (for example special need `water-climate`,
  ICSARA ch. 4), and the case summaries (≤ 400 words each) go into that chapter's call only.
  The base context stays clean, which meets the user's "sin contaminar el contexto". Remove the
  tool from round 1 while it is a placeholder (review R4). Add a model-invoked tool only if a
  measured need appears.

### S9. Should-fix. The clean test case costs hours the plan does not budget

- **Plan:** §F3 "Test limpio: al menos un caso ... 3 a 5 DIAs"; §F6.
- **Evidence:**
  - A test case needs the DIA chapter PDFs (the manual `walk` in `case-taxonomy.md:179`),
    extraction (`eval/assemble_input.py`), the ICSARA texts, and detectable/judgement labels
    from two blind passes as in `gold-st5-icsara1.md`. The gate metric is detectable recall,
    which cannot be computed without labels.
  - EDCSCL11 is a train case, and Cerrillos lacks its chapters (developer guide, dataset split).
- **Failure scenario:** F6's gate needs a labelled clean case. Nobody labels one before the
  freeze, so round 2 is blocked and the demo has no honest score.
- **Proposed change:** start one clean case now, in parallel, with a separate agent that never
  sees agent output: fetch, extract, label, and record the sha256. Pre-register its target
  (B2). Defer cases 2-5, the rejected case and the not-admitted case, and the per-chapter "test
  units".

### S10. Should-fix. Scope against the timeline

- **Plan:** §4 F0-F6, §6.
- **Evidence:** it is 05:17 now and the freeze is about 10:00, so about 4.7 hours. One live run
  takes 15-25 minutes and one evaluation 10-20. F0 plus F1 plus the ADR is about 2-2.5 hours.
  F2 is about 2-3 hours. F3-F5 are several hours more and depend on Seba.
- **Proposed change.** Before the freeze:
  - F0;
  - a minimal F1 (endpoint config, Responses, OpenAI settings, the Velum probe, ADR-0027);
  - the Luna baseline;
  - a minimal F2 (title routing, shared base, per-chapter checklist files, code numbering, and
    the `key_figures` consistency pass);
  - the clean-case preparation in parallel (S9).

  Defer:
  - the retrieval tool and the similares adapter;
  - per-agency personas (F4.3);
  - F5 points 2-4 and 6 (keep 1, observation identity, and 5, the vocabulary, which are
    cheap);
  - the worker issue;
  - F6.

  For the demo, a stored Luna run shown read-only may be worth more than an asynchronous
  endpoint.

### S11. Should-fix. "Se diagnostica la 3 con datos": there are no data

- **Plan:** §F0 last bullet.
- **Evidence:** `eval/iter-3/run-meta.json` has `token_usage: null`, no `finish_reason` and no
  message history.
- **Failure scenario:** a fixer spends a 15-minute Velum run reproducing `afd39f7` to diagnose an
  architecture F2 replaces.
- **Proposed change:** drop it, or time-box it to one rerun with the new `run-meta.json`, only if
  the Velum probe passes.

### Notes

- **N1. "S5" is a build slice, not a section.** S5 is the evaluation slice (HIF-64), whose
  tables are in §5.7 (`data-model.md:883`). `checker_run` and `finding` are §5.9 tables but slice
  **S6 (HIF-65)**, and they are not built (no `benchmark.py`). §F5.6 and §F1 should say S6 and
  name the dependency.
- **N2. `.env.sample` has no `PLATFORM_OPENAI_*` yet** (lines 34-36 hold only Velum), although
  the user asked for it (message 8). `infra/variables.tf:271` says "the name the code reads", but
  `settings.py` has no OpenAI settings yet. The worktree `.env` has a `PLATFORM_OPENAI_API_KEY`
  line (presence checked only).
- **N3. AWS secrets.** Terraform creates `hif/<name>` (`infra/app_secrets.tf:9`). If the user
  created `hif/openai-api-key` by hand before Terraform did, `apply` fails with
  `ResourceExistsException` and needs `terraform import`. If the user created it without the
  prefix, Terraform makes a placeholder twin, which is the case the plan already covers. Add the
  first case to the §5 check.
- **N4. File size limit.** `seia_evaluator_agent.py` is 313 lines and the test file about 359;
  the limit is 400 (`megafile_check.py`). Put the fan-out in a new module (for example
  `chapter_fanout.py`) and its tests in a new file.
- **N5. Per-chapter skills.** `ContextPackMetadata` has no chapter axis
  (`context_packs.py:40-58`). Use plain files `chapters/NN.md` in the agent folder, loaded by
  chapter number, rather than extending the pack selector. That is simpler and needs no new
  abstraction.
- **N6. Luna facts.** Context 1,050,000, max input 922,000, max output 128,000. Reasoning
  effort runs from none to max, with default `medium`. Prompts over 272k input tokens are
  billed at 2× input and 1.5× output. The Build tier allows 2M TPM, so use a semaphore of 3-4.
  Record `reasoning_effort` in `run-meta.json`.
- **N7. Timeouts.** `asyncio.timeout` around a `TaskGroup` cancels every chapter. State the
  policy: the run fails as a whole, no partial ICSARA is written, and `run-meta.json` names the
  chapter that tripped the cap or the timeout. A partial ICSARA would mislead a human evaluator.
- **N8. Branch rules.** AGENTS.md rule 9 (one issue per branch) yields to the user's explicit
  "una sola branch" instruction. Say so in the PR #165 body, so review does not flag it.
- **N9. Strict schemas.** In strict mode, Pydantic AI moves `minLength` and `pattern` into
  descriptions (`_strict_supports_length_constraints = False`, `profiles/openai.py:1044`), and
  validation stays client-side. No contract change is needed.

## Concrete edits to the plan text

1. **§3, "Por corrida del agente"**: replace the bullet with:
   "Por corrida: un `RunUsage` compartido por todas las llamadas, con
   `total_tokens_limit` = estimación previa × 1,3 y techo de 1,5M (confirmar con el usuario; la
   línea base de una sola llamada usa 600k), `per_request_input_tokens_limit` ≈ 250k,
   `request_limit` = 3 × llamadas. Antes de llamar al modelo, si la estimación supera el techo,
   la corrida no empieza. `UsageLimitUnavailableWarning` es error. `max_retries` del SDK = 1.
   El tope se revisa después de cada respuesta: el exceso posible es una llamada por cada slot
   del semáforo, y está acotado por el tope por request."
2. **§3, "Por bloque de refinamiento"**: replace it with:
   "Máximo 3 iteraciones. Una iteración mejora solo si suma ≥ 3 filas detectables acertadas y
   no baja la precisión formal; si no mejora, el bloque se corta ahí. La decisión la calcula
   `eval/gate.py` desde `evaluation.json`, no un agente. En cada hito, dos corridas por
   configuración."
3. **§3, "Separación de roles"**: replace "clases de error parafraseadas" with "un
   `fixer-brief.json` con conteos por (capítulo × categoría × clase genérica de una lista
   cerrada), sin texto por fila". Add: "Los puntajes de ST5 son de desarrollo para siempre; el
   grep detecta nombres, no paráfrasis."
4. **§F0, metric**: replace the duplicates bullet with "split" (neutral) and "repetición"
   (counts as noise), a repeat-rate ceiling, and an overall precision floor. Add the explicit
   target on input-visible detectable rows (the number to be fixed with the user) and the match
   ledger in `evaluation.json`. Replace "se diagnostica la 3 con datos" with "la 3 no se
   diagnostica (no hay datos); F2 reemplaza esa arquitectura".
5. **§F1, first bullet**: replace "Responses API para todo" with "Responses API para el
   evaluador; los demás agentes cambian solo por configuración. ADR-0027 reemplaza la cláusula
   de API de ADR-0026; `make adr-index`. `velum_model` y las dependencias de `api/llm.py`
   quedan como envoltorios."
6. **§F1, Velum**: add "Ajustes en Velum: `openai_store=False`,
   `openai_send_reasoning_ids=False`, nunca `previous_response_id`. La prueba en vivo usa ≥ 100k
   tokens de la entrada congelada y salida estructurada, con 3 intentos. Si falla, Velum queda
   fuera del evaluador y decide el usuario." Add "En Luna, salida estructurada estricta."
7. **§F1, "Tiempos altos"**: add "Las llamadas largas van en streaming (o con TCP keepalive
   < 350 s): el NAT gateway de producción corta conexiones inactivas a los 350 s."
8. **§F1, Infraestructura**: add the worker-issue requirements from S2 (outside the API service,
   `stopTimeout` 120, `max_attempts` 2, a token ledger summed over attempts, per-chapter
   checkpoint, lease, dependency on S6/HIF-65). Replace "§5.9 `checker_run.status`" with "S6
   (HIF-65, §5.9), aún sin construir".
9. **§F1, new bullet**: "Primera corrida en Luna: una sola llamada, definición fijada en
   `<commit>`, `reasoning_effort` explícito, dos corridas."
10. **§F2, map**: replace it with "Enrutamiento por palabras clave del título, nunca por
    número. El formulario y el Cap. 1 van a todas las llamadas como base común. Las secciones
    sin match van al capítulo 11 y se registran. EIA: error. Tests con los títulos de ≥ 3 DIAs."
    Specify `key_figures` in each chapter output, the consistency pass over `key_figures` only,
    the owning chapter, the dedupe by `filing_reference`, and code numbering. Add "Módulo nuevo
    `chapter_fanout.py`; skills en `chapters/NN.md`."
11. **§F2, "Todas las llamadas ... 600k"**: replace it with a reference to the new §3 budget.
12. **§F3, on-demand cases**: replace "Una tool de recuperación" with "Prefetch en código por
    capítulo y necesidad (sin tool del modelo); resúmenes ≤ 400 palabras, solo en la llamada de
    ese capítulo." Add "El caso de test limpio no es ninguno de los 6 expedientes de
    `hif_similares/data/problems/`. Se prepara ahora, en paralelo y etiquetado a ciegas, por un
    agente que nunca ve salidas del agente." Defer "unidades de test por capítulo" and cases
    2-5.
13. **§F5.6**: replace "§5.9" with "S6 (HIF-65, §5.9; no construido)".
14. **§5**: add the `ResourceExistsException`/`terraform import` case. Add "Producción usa
    `openai` por defecto hasta que exista un acuerdo con Velum después del evento (la key de
    Velum vence al terminar el evento)." Add "`.env.sample` aún no tiene `PLATFORM_OPENAI_*`."
15. **§6**: insert the freeze-aware order: F0 → minimal F1 + ADR-0027 → Luna baseline →
    minimal F2, with the clean-case preparation in parallel, and list the deferred items from
    S10.

## Verdict

**Go with changes.** The phases are in the right order, and nothing the user fixed is impossible.
Responses-only is supported for OpenAI and configurable for a compatible server, and the shared
token budget works across several `agent.run` calls through `usage=`. As written, though, the
workflow would either trip its own 600k cap on every fan-out run or route the cross-chapter
evidence away to stay under it. Its stop rule reacts to differences smaller than one
evaluator's judgement calls, and its production design would lose runs on every deploy and
behind the NAT gateway. Apply edits 1-2, 4-7 and 10 before launching the F0+F1 workflow, and
ask the user two questions: whether a 1.5M ceiling may replace "~600k", and what target to
pre-register. Start the clean-case preparation in parallel. Defer the retrieval tool, the
similares wiring, the personas, most of F5 and the worker until after the freeze.
