# SEIA evaluator agent: developer guide

For people and coding agents who keep building this agent (Linear HIF-147). The agent's
behaviour lives in [SEIA_EVALUATOR_AGENT_DEFINITION.md](SEIA_EVALUATOR_AGENT_DEFINITION.md)
(Spanish, loaded verbatim as the system prompt). This guide covers the code around it. It is
never loaded into the agent's context.

## Purpose

The agent plays the SEA evaluator between two actors: the **Titular** (private project owner,
who files a DIA or EIA and later Adendas) and the **SEA/SEIA** (the state body that consolidates
the agencies' observations into an ICSARA and later proposes a verdict). It covers two phases:

| Phase | Input | Output tool | Output model |
|---|---|---|---|
| `p2a` round 1 | `RoundOneRequest` (project profile + filing by chapter) | `entregar_icsara` | `RoundOneEvaluation` |
| `p2b` round 2 | `RoundTwoRequest` (round-1 ICSARA + Adenda answers + corrected chapters) | `entregar_icsara_complementario` or `proponer_veredicto` | `ComplementaryIcsaraProposal` or `VerdictProposal` |

Round 1 is tested first and thoroughly. Round 2 is defined in the contracts and the definition,
but its evaluation starts only after round 1 passes its bar.

## Files and data flow

| File | What |
|---|---|
| `SEIA_EVALUATOR_AGENT_DEFINITION.md` | The system prompt: actors, glossary, flows, contracts, categories, tool, rules, example, evaluation |
| `evaluation_contracts.py` | Enums and Pydantic models for both rounds (English identifiers, Spanish `Field` descriptions) |
| `context_packs.py` | Context-pack metadata, the selector and the renderer; `CONTEXT_PACKS` is empty until packs exist |
| `similar_projects.py` | The similar-projects query/result models, the finder protocol and the placeholder finder |
| `seia_evaluator_tools.py` | `SeiaEvaluatorDeps` (frozen dataclass) and the `find_similar_projects` tool |
| `seia_evaluator_agent.py` | Module docstring (glossary, example workflow, expediente URLs, knowledge paths), the two agents, validators and `evaluate_round_one` / `evaluate_round_two` |
| `filing_dedupe.py` | Deterministic removal of repeated filing text (input variant `dedupe`) and the input size for logs |
| `run_record.py` | `RunRecord`: usage, each request's time, finish reason and tokens, filled while a run goes |
| `agent_definition.py` | Loads the definition, the system prompt of every agent here |
| `round_one_pipeline.py` | `RoundOneOptions` (the round-1 switches) and their order: checks, N calls and consensus, verification |
| `mandatory_checks.py`, `dia_mandatory_contents.json` | Deterministic checks of what a DIA must contain (switch `checks`); the checklist cites the Ley 19.300 / RSEIA article of each item |
| `consensus.py` | Deterministic merge of N round-1 evaluations (switch `consensus`) |
| `verification.py` | Reference check and verification call that drop unsupported observations (switch `verify`) |
| `run_round_one.py` | Command line: runs `evaluate_round_one` live on a `RoundOneRequest` JSON file, writes the `RoundOneEvaluation` JSON and its `<output>.run-meta.json`; also the endpoint probe |

Data flow:

```
evaluation_contracts  ->  context_packs  ->  similar_projects  ->  seia_evaluator_tools  ->  seia_evaluator_agent
   (typed I/O)            (select packs)     (finder protocol)     (deps + tool)            (agents, validators, entry points)
```

One run, round 1:

1. The caller builds a `RoundOneRequest` and calls `evaluate_round_one(request, settings, http_client,
   limits=..., input_variant=..., record=...)`. With `input_variant=dedupe`, `filing_dedupe` first drops
   page headers and footers and replaces later copies of a line with `[repetido de <sección>, p. N]`
   (identical text only; the caller's request is not changed).
2. The entry point builds `SeiaEvaluatorDeps`: the context-pack registry, a `ContextPackSelector`
   for phase `p2a`, the similar-projects finder, the denylist (`excluded_expedientes` plus the
   request's own `expediente_id`) and the cutoff `filed_before = project.filed_on`.
3. The agent's instructions are the definition file, then a dynamic block: the phase line and the
   rendered selected packs. The user prompt is the request JSON followed by
   `ROUND_ONE_CLOSING_REMINDER`, which restates the key round-1 rules (definition section 11
   checklist, the category order and chapter-ownership table of section 6, rules 5 and 11 to 19)
   after the filing, because a filing of hundreds of thousands of tokens pushes the definition
   far back in the context.
4. Round 1 has no tools: while the similar-projects finder is a placeholder, a tool round trip
   would resend the whole filing for an answer that is always "unavailable".
5. The model ends by calling `entregar_icsara`. Pydantic AI validates the schema; the output
   validator checks numbering and categories. A failure goes back to the model as a retry.
6. Limits (`SeiaEvaluatorSettings`, `PLATFORM_SEIA_EVALUATOR_*`, ADR-0035) end the run with a typed
   error, never retried:
   - **3,000,000 total tokens per run** (`MAX_TOTAL_TOKENS`): input and output, reasoning included,
     of every request, output retries included; checked after each response (`UsageLimitExceeded`);
   - 900,000 input tokens per request (`MAX_REQUEST_INPUT_TOKENS`, at most Luna's 922,000);
   - one request plus `output_retries` requests in round 1 (`UsageLimitExceeded`);
   - a 900 s attempt and one SDK transport retry (`REQUEST_TIMEOUT_SECONDS`,
     `TRANSPORT_MAX_RETRIES`), replacing the endpoint's values, since a transport retry is billed
     but never counted by the cap;
   - a 3,600 s run deadline (`RUN_TIMEOUT_SECONDS`, `TimeoutError`).
   Exhausted output retries raise `UnexpectedModelBehavior`. A response without usage would leave
   the cap unenforced: `run_round_one.py` turns `UsageLimitUnavailableWarning` into an error, and
   any other runner (the production job, HIF-219) must do the same.

Round 2 is the same with phase `p2b`, two output tools, the `find_similar_projects` tool (8
requests and 4 tool calls at most), and a validator that checks `parent_number` against the
round-1 numbers in the request. The tool passes the deps' denylist and cutoff to the finder
(never values from the model) and filters the results again after the call.

## Model and configuration

- The model comes only from `platform_api.services.llm` (ADR-0026, ADR-0035, python.md rule 10):
  `responses_model(settings, http_client)`, over the Responses API. The agents are module-level
  `Agent(None, ..., defer_model_check=True)` and get the model per run. Do not instantiate an
  OpenAI or Pydantic AI model or client in this package.
- The endpoint is `get_model_endpoint_settings()`: `PLATFORM_LLM_PROVIDER` `velum` (default,
  `VelumSettings`, `PLATFORM_VELUM_*`) or `openai` (`OpenAISettings`, `PLATFORM_OPENAI_*`,
  `gpt-6-luna`, reasoning effort `medium` unless `PLATFORM_OPENAI_REASONING_EFFORT` says otherwise).
  Keys come from `.env` only (template: `.env.sample`). Never put a key in code, tests or docs;
  tests use a fake key with `_env_file=None`.
- The output-retry budget is `settings.output_retries` (`AgentRetries(output=...)`).
- Pydantic AI is pinned at 2.79.0 (`pydantic-ai-slim[openai]`, from PR #106 / HIF-109).

## Runtime knowledge lives in this folder

The API Docker image copies only `pyproject.toml uv.lock alembic.ini README.md packages/db
apps/platform/api` (`apps/platform/api/Dockerfile`). So `.agents/skills/corpus/` and `data/seia/`
are **not** in the container. Everything the agent reads at runtime (the definition, skills, case
packs) must live under this folder and be loaded relative to the module (`Path(__file__)` or
`importlib.resources`), never from `.agents/` or `data/`.

`packages/similares` is not in the image either. The real similar-projects tool will need a
Dockerfile change (a follow-up, not HIF-147).

## Running the tests

Tests never touch the network: they use `FunctionModel` / `TestModel` through `agent.override`,
an unreachable httpx2 client, and `pydantic_ai.models.ALLOW_MODEL_REQUESTS = False`.

```sh
uv run pytest tests/platform/test_seia_evaluator_contracts.py tests/platform/test_seia_evaluator_agent.py -q
make db && make check    # the full gate, as CI runs it
```

Live checks follow the `HIF_LIVE_LLM=1` convention of `tests/platform/test_llm_live.py`. None is
added for this agent yet.

## Running round 1 live

`run_round_one.py` runs the real agent on the selected endpoint, for evaluation runs by hand or by a
loop:

```sh
PLATFORM_LLM_PROVIDER=openai uv run python -m platform_api.services.seia_evaluator.run_round_one \
    REQUEST.json OUTPUT.json [--input full|dedupe] [--checks] [--consensus N] [--verify] [--probe-tokens N]
```

`REQUEST.json` is a `RoundOneRequest`; `OUTPUT.json` receives the `RoundOneEvaluation`, and
`OUTPUT.run-meta.json` beside it (`runs/a.json` gets `runs/a.run-meta.json`, so runs sharing a
folder keep their own) the commit (and whether the tree was dirty), the request's sha256, the
endpoint (provider, API, model, reasoning effort), the limits, the input variant, its size
before and after dedupe and the header/footer and repeated lines the dedupe removed, and per attempt the outcome, error type, usage (requests, input, cached,
output and reasoning tokens), Pydantic AI's cost estimate and each request's time and finish
reason. It holds no filing or output text, and it is written when the run fails too. Run it from
the repository root, where the settings read `.env`. Endpoint errors (bad key, quota, outage)
propagate unchanged. `--probe-tokens N` is the endpoint probe of ADR-0035: the filing is cut to
about N tokens and the run tried up to 3 times, again only after invalid output (a usage limit,
timeout or HTTP error ends it at once); the run metadata says `passed`. Keep request and
output files of real cases outside the repository (`data/seia` content is private).

### Round-1 switches

Each is off by default (a plain run is one call, as before); any combination works, and
run-meta records them under `switches` with their stats. The base figures are the deduped
filing on GPT-6 Luna, reasoning `medium`: about 226k input tokens and 1 minute per call.

| Switch | What it does | Cost and time |
|---|---|---|
| `--checks` | Runs the `dia_mandatory_contents.json` checklist (built from Ley 19.300 art. 12 bis and RSEIA arts. 12 to 19 and 102 to 107, never from a case) over the filing: per item `present` or `possibly_missing`, with where it searched and what it found. The block goes into the prompt as evidence; the model decides (definition, section 4). DIA only. Run-meta `checks`: counts and the ids of the possibly missing items | No model call; about 1 s and a few thousand prompt tokens |
| `--consensus N` | N round-1 calls run concurrently (`asyncio.gather`) and `consensus.py` merges them: clusters by chapter, category and summary similarity; keeps a cluster found in at least 2 runs or with any `alta` member; numbers 1..n after the merge. A run with invalid output is left out; any other error ends the run. Run-meta `consensus`: per-run counts and cluster stats | N times the tokens and cost; wall time about that of the slowest call |
| `--verify` | Drops an observation whose `filing_reference` names only pages, tables, figures, annexes or sections that are not in the filing; sends the rest, with the filing, to one call (`entregar_verificacion`) that rejects unsupported ones. Run-meta `verification`: kept and dropped counts; `OUTPUT.verify-dropped.json`: the dropped observations and why | One more call with the filing, after the others: about one base call more |

All calls of a run share one usage: the 3,000,000-token cap and the run deadline count them
together, and the request limit is one request plus the output retries per call.
`--input dedupe --checks --consensus 3 --verify` is four calls, roughly 1M input tokens and
2 to 3 minutes (an estimate from the base figures, not yet measured).

A test asserts that the definition contains no marker of a held-out test case (its id, name,
owner or commune). Keep it passing: the definition is a prompt, and any test-case content in it
leaks into every run.

## How to extend

**Add a context pack.** Write it in your own words (no quotes, no natural-person names). Put it
under this folder, fill `ContextPackMetadata` (phases, instruments, typologies, location, needs,
regimes, `derived_from_cases`, `sources`, `confidence`, `max_words`) and register it in
`CONTEXT_PACKS`. An empty axis means "any". Set `derived_from_cases` honestly: the selector drops
a pack whose case ids intersect the denylist. Add a selector test for the new axis values.

**Add a special need.** Add the id to `SpecialNeed`, its trigger to section 10 of the
definition, and the packs that carry it. Keep the id in kebab case, as the others.

**Add a phase.** The phase codes already exist in `SeiaPhase`. To make the agent run a new
phase, add its request and output models to `evaluation_contracts.py`, a new agent with its own
output tool name and validator, an entry point, and a flow plus a contract section in the
definition. Mirror the round-1 tests.

**Add a tool.** Register it on `seia_evaluator_toolset` with a Spanish docstring (the model reads
it). Raise `ModelRetry` for bad arguments the model can fix; map expected outages to an answer
the model can act on (as `available=False`); let other errors propagate. Take any denylist,
cutoff or credentials from `ctx.deps`, never from model arguments. Describe the tool in section
7 of the definition. Mind `DEFAULT_USAGE_LIMITS`.

**Change a contract.** Field names and output tool names appear in the definition (section 5).
Change both in the same PR, or the prompt describes fields the schema does not have.

## Evaluation: in-context only

"Training" and "testing" mean only cases put into the agent's context, whole or compressed. No
fine-tuning, no LoRA. Train cases go into context as case packs; test cases are held out, and
the agent's output is scored against the real SEA answer.

The user's categories map to the gold taxonomy of the corpus labelling (`seia/gold-*.md`):

| Agent category | Gold label |
|---|---|
| `dato_faltante` | `missing_mandatory` |
| `informacion_erronea` | `other` (wrong, stale, leftover, unreadable) |
| `inconsistencia` | `internal_contradiction`, `cross_chapter_mismatch` |
| `aclaracion_o_estudio` | `expert_judgement` (clarifications, detail, studies, voluntary commitments) |
| `respuesta_insuficiente` (round 2 only) | round-2 `unanswered_request` |

Round-2 `follow_up` maps to the gold `round2_outcome`, plus `nueva` for new items.

## Dataset split decision (TEMPORARY)

Decided 2026-12-06 by the user, as a **temporary, experimental** choice to be revised after the
first experiments.

- **Round 1, fold F1:** train on Cerrillos Data Center (2143763121) and Data Center EDCSCL11
  (2152236746); ST5 was chosen as the test case (its id and details are in the case-taxonomy
  report, outside this folder).
- **Kimal - Lo Aguirre** (EIA, 2160211381) is held out of every DIA context, as the future first
  EIA test case.

**Update (2026-12-06): ST5 is now a development case, not a test case.** The HIF-147 adversarial
evaluation loop runs this agent on ST5's round-1 filing, has a separate evaluator compare the
output with ST5's real ICSARA, and changes the definition, packs and code to fix the errors it
finds (log: `docs/research/hif-147-seia-evaluator-iterations.md`, outside this folder). An agent
tuned on a case cannot be measured on it, so every ST5 score is a development score. Before
claiming any result, pick a fresh, untouched test case (closed, typical of its class, filed after
the train cases, never run in the loop and never read by the people or agents tuning it), hold it
out the same way, and score it once.

Fixes made in the loop must be generic: no ST5 fact (its id, commune, figures, names or the
wording of its observations) enters this folder. Each iteration checks this with a grep and
records the check in the log.

Rationale: all three DIAs are closed in evaluation and typical of their class (same instrument,
Región Metropolitana, regional office). ST5 is the best-labelled case in the corpus gold. F1 keeps
time order: both train cases were filed before ST5.
Cerrillos cannot be a round-1 test input, since its DIA chapters are missing from the submodule.

Consequences for the code: the fold's test ids go into `excluded_expedientes`; no pack derived
from a test case is registered; test-case gold (ST5's ICSARA observations, the corpus
`gold-st5-*.md` content) never enters this folder.

Still open (from the case-taxonomy investigation):
- F2 (train ST5 + Cerrillos, test EDCSCL11) breaks time order: report it separately, if run.
- Whether EDCSCL11's 1.3 MB DIA page holds full chapter text (not verified).
- Three DIAs cannot support class statistics; "typical" needs 3 to 5 more approved RM
  data-centre DIAs (26 on e-SEIA).
- No rejected, inadmissible or early-terminated case; no case under DS 17/2025 or Ley 21.850.
- Round 2 F1 would train on Cerrillos (Adenda plus ICSARA complementario) and test on ST5; now
  that ST5 is a round-1 development case, round 2 also needs a fresh test case.
- Score recall on detectable and judgement observations separately; exclude field-visit
  observations from recall; report predictions that match a court finding separately.

## Proposals from the case-taxonomy investigation [proposal]

These come from the HIF-147 case-taxonomy investigation (2026-12-06):
[`docs/research/hif-147-seia-evaluator-case-taxonomy.md`](../../../../../../docs/research/hif-147-seia-evaluator-case-taxonomy.md).
It names the held-out test case, so it stays outside this folder (the agent never reads it).
All are proposals and open decisions, except the temporary split above.

**Extraction per phase** [proposal]:

| Phase | From a train case (into context) | Test case: prompt | Test case: held-out gold (never in context) |
|---|---|---|---|
| `p2a` round 1 | Case card plus a round-1 digest: per chapter, one line per observation (<= 30 words, own words), with category, agency code and filing locator | The DIA/EIA as filed (form XML, chapter texts, annex list); nothing dated after filing | ICSARA observations, labels, attribution |
| `p2b` round 2 | Round-1 digest plus an Adenda answer digest (complete / partial / deflected / missing), the round-2 digest (items, parent, thread) and the verdict | Round-1 ICSARA plus the Adenda as filed (answers, corrected chapters, PAC annex) | ICSARA complementario items, answer statuses, the fact that a round 2 happened |
| `p3` verdict | ICE recommendation and main RCA conditions, summarised | The file up to the last Adenda complementaria | ICE recommendation, RCA outcome |

**Leakage controls** [proposal]:
- Never load corpus `gold-*` files, `benchmark-cases.md` case sections or the case-specific
  examples of `expediente-anatomy.md` into the agent.
- Skills are written from train cases only and record `derived_from_cases`; a test checks that no
  pack used in a fold derives from that fold's test case.
- The similar-projects wrapper drops denied ids after the call and applies `filed_before`.
- Train cases are filed before the test case; a `p2a` test prompt holds only documents dated on
  or before filing; a `p2b` prompt may hold the round-1 ICSARA but not the ICSARA complementario,
  ICE or RCA.
- Case cards carry titular and consultant hashes; a fold may not share them between train and test.
- The definition's example uses a train case (Cerrillos) with synthetic observations.

**Pack layout** [proposal], under this folder:

```
context/
  skills/   base/, phase/, class/, location/, needs/   (Markdown with front matter)
  cases/<id_expediente>/   card.json, p2a.train.json, p2b.train.json
  splits/   r1-f1.yaml   (train ids, test ids, denylist, filed_before, budget)
```

Skill front-matter keys, named as the fields of `ContextPackMetadata` so a loader maps them one
to one: `pack_id`, `kind`, `phases`, `instruments`, `typologies`, `location` (`sea_office`,
`region`, `comuna`, `urban`), `needs`, `regimes`, `derived_from_cases`, `expediente_id` (case
packs only), `sources`, `confidence`, `max_words`.

Case-pack schema: `id_expediente`, `phase`, `split_role`, `card` (instrument, typology,
trigger_component, region, comunas, office, filed_on, regime, outcome, rounds, needs, pas,
titular_hash, consultant_hash), `observations` (chapter, theme, category, agency, locator,
summary), `outcome_next`, `provenance` (source_rows, extracted_on, extractor).

**Size budgets** [proposal]: case card <= 400 words; observation line <= 30 words; skill <= 1,500
words; whole context excluding the test filing <= about 25,000 words (base + phase + class +
<= 4 needs + <= 3 train cases); the test filing goes chapter by chapter.

## Privacy

The repository is public (MIT). `data/seia/` is a private submodule with personal data (names,
e-mails, phones in expedientes). Copy nothing from it into the repo: reference only paths
(`data/seia/README.md`, `data/seia/index.csv`, the manifests). Packs hold own-words summaries,
ids, codes and locators only, with titulars and consultants as hashes. Verbatim texts and all
test gold stay in `data/seia`.

## Where to find knowledge

- `.agents/skills/corpus/seia/`: start at `README.md`. Glossary in `overview.md`, deadlines in
  `procedure.md`, ICSARA structure and e-SEIA URLs in `expediente-anatomy.md`, the cases in
  `benchmark-cases.md` and `benchmark-kimal-lo-aguirre.md`, PAS in `pas-permits.md`, PAC and PCPI
  in `participation.md`, the whole process in `process-map.md`.
- `data/seia/` (private submodule, not initialised in every checkout): `README.md`, `index.csv`,
  the manifests.
- This folder: the definition and this guide.

## Open points

- **Real similar-projects integration** (HIF-37/HIF-46, Ricky). `hif_similares.service.similar_projects(session, subject, limit=5)`
  has no date cutoff and excludes only expediente subjects (a query-built subject has no id), so
  the wrapper must keep filtering. Adding the cutoff in the package is an ADR-0023-level change.
  It also needs the package in the Docker image.
- **Velum context size** is not in the corpus; set the context budget once known.
- **Overfitting debt**: the section 11 checklist of the definition paraphrases what the agent
  missed in ST5, the development case. It stays as is while the measurement runs keep the prompt
  fixed; generalise it (by chapter, without ST5 detail) before scoring a clean test case.
- **Chapter vocabulary**: reuse `hif_similares.themes.Theme` (the 11 DIA ICSARA chapters) for
  `chapter`, so both packages share one vocabulary; EIA chapters need an extension.
- **PAS families**: the `pas` need may split into `pas:<family>` (health, CONAF, DGA, CMN, rural land).
- **ADR-0024 vs `data/seia/README.md`**: ADR-0024 says all project data is public; the submodule's
  README says it must stay private and never be copied. This guide follows the stricter README
  until a person settles it.
- **Round-2 evaluation** comes after round 1 is thoroughly tested.
- **Regime values**: `ProjectProfile.regime` is free text; the special-regime check (Ley 21.850,
  art. 25 septies) needs an agreed value once packs are tagged.
