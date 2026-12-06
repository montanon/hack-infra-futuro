# HIF-147 parallel review (read-only)

Reviewer: separate Kiro session, read-only. Reviewed `feat/hif-147-seia-evaluator-agent` at
`5c4cc2e` (the workflow committed iteration-1 fixes `4116860`, `90dfb2a` and `5c4cc2e` while this
review ran; line numbers below are at `5c4cc2e`). Diff base `origin/alonso`. Unit tests:
`uv run pytest tests/platform/test_seia_evaluator_agent.py tests/platform/test_seia_evaluator_contracts.py -q`
gives 41 passed. Linear read: HIF-64, HIF-138, HIF-139, HIF-141, HIF-142. No live Velum call. No
text from `data/seia` is quoted here; only paths and aggregate counts.

## 1. Summary

1. **Why iteration 1 scored 0.077 / 0.010 / 0.188.** The filing fits Inkling's context. The low
   score comes from the task shape: one request has to read ~300k tokens, act as the SEA plus
   about 14 sectoral agencies, and return the whole ICSARA in one output tool call. At iteration 1
   the prompt pushed toward numeric contradictions and gave no checklist and no coverage rule.
   The 16 observations used about 2k output tokens, far below the cap, so output truncation did
   not cause the iteration-1 result. It does block the goal: about 123 observations at the
   current verbosity need ~15k-17k output tokens, against a 16,384-token cap that may also have
   to hold reasoning tokens.
2. **What to change first.**
   1. Measure: log token usage, finish reason and per-request time.
   2. Fix the metric: the 0.80 precision target conflicts with the new "emit 100+ observations"
      rule.
   3. Fan out by ICSARA chapter, with a deterministic merge in code.
   4. Drop the always-unavailable tool from round 1. It costs a second ~300k-token request on
      every run.

   Prompt wording comes after these four.
3. **Contracts.** They are well typed, but they do not match Seba's S5 model or the kernel in
   six places: observation keys and numbering, the chapter field, the round-2 parent, Adenda
   answers, PAC input, and how the verdict and "rounds left" relate to kernel moves. Round 2
   cannot reproduce about 43% of a real ICSARA complementario (20 of ST5's 46 round-2 rows come
   from PAC), because `RoundTwoRequest` has no PAC input. Agree on these with Seba before round 2
   is built on (section 4).
4. **Overfitting.** The checklist committed in `4116860` (definition §11, lines 466-595) closely
   paraphrases ST5's missed rows (E1-E24). ST5 is already labelled a development case, so this is
   allowed. It does mean ST5 scores from iteration 2 on cannot be reported. The "cerca de 13%"
   figure (line 206) is Kimal's held-out EIA statistic (12.8%), not ST5's (26/125 = 21%), and
   has no source.

## 2. Diagnosis of the iteration-1 scores

Evidence base: `eval/iter-1/{output.json,evaluation.md,run-meta.json,run.log}`, `eval/frozen-input.md`,
corpus `sponsors/velum.md:21` (context 1,048,576 / max output 16,384; reasoning on by default;
rate limits not in docs).

| # | Cause | Confidence for iter-1 | Evidence | Missing evidence | How to confirm |
|---|---|---|---|---|---|
| C1 | **Prompt and task design** (iter-1 definition at `9a07fd8`): no review checklist, no coverage rule, a category set and a 3-item example that lean toward formal defects, and "muy resumida" read as "few" | High | Output: 11/16 `inconsistencia`, 0 `aclaracion_o_estudio`, 6 of 11 chapters empty; the evaluator's invented items are mostly figure-by-figure cross-checks (E35-E47) | none | Iteration 2 (definition §11 and rules 11-15 now committed) shows whether the counts move |
| C2 | **One generic evaluator stands in for ~14 agencies.** A real ICSARA is the union of agency letters. ST5 round 1 attributes rows to 15 sources: the municipality 36, SEA 23, DGA 19, GORE 17, SEREMI MA 13, Salud 10, then 9 smaller ones (`corpus seia/gold/st5-attribution.csv`, `sources`) | High for judgement recall (0.010) | 96/97 judgement rows missed; zero output in the chapters that carry municipal and regional concerns (7, 8, 9, 10) | none | Per-agency or per-chapter fan-out (R3) on the same frozen input |
| C3 | **Long-context dilution.** ~1.01 M chars (250k-340k tokens) in one user message after the instructions; a "mini" model | Medium | All 16 `filing_reference` values point to the form or filing Cap. 1, 2, 3 or 6. None points past character ~720k: Cap. 7 (commitments), Cap. 10 (Ficha, 27% of the input), the start-of-execution note and the annex index give zero observations, though the gold has rows there (start act, annex index gaps, 20 commitment rows) | `usage.input_tokens` (not logged, `run-meta.json` `token_usage: null`); Inkling's effective long-context recall is **not in docs** | Log usage. Run a needle check: plant distinct defects at 10%/50%/90% of a synthetic 300k-token filing |
| C4 | **Silent truncation by the server** | Low | Format, tool name and Spanish chapter names followed the definition, so the instructions were seen. Exit 0, no context-length error (`llm.py:44-46` surfaces rejections) | Whether Velum truncates instead of rejecting: **not in docs** | Compare `usage.input_tokens` with a local count. A large gap means truncation |
| C5 | **Output-size ceiling** (16,384 tokens, shared with reasoning if the server counts it there) | Low for iter-1, **High for the target** | Iter-1 output: 6,195 bytes of observation JSON for 16 items (387 B/item; `chapter` 20% of it, `filing_reference` 18%), about 2k tokens. Scaled to 123 items: ~47 KB, ~15k-17k tokens at 2.8-3.2 B/token, before reasoning | Whether reasoning tokens share `max_tokens` on Velum; the server's default `max_tokens` (none is set: `llm.py:68-72` passes only `timeout` and `max_retries`) | Log `finish_reason` and `usage.details` (reasoning tokens) |
| C6 | **Input format** | Medium for precision | `seia_evaluator_agent.py:263` sends `request.model_dump_json(indent=2)`: the frozen input carries 22,370 escaped `\n` and all tables flattened into JSON strings. Image tables are absent (the evaluator's E36 is an extraction artefact). 4 of 26 detectable rows are annex-only | none | Render the filing as Markdown sections inside the agent; the frozen input does not change |
| C7 | **Chapter mapping not given** | Medium for coverage | The filing's own numbering (Cap. 2 contingencias, Cap. 3 art. 11, Cap. 4 PPP regional y comunal, Cap. 6 normativa + PAS, Cap. 7 compromisos, Cap. 10 ficha; `frozen-input.md`) differs from the 11 generic ICSARA chapters (definition line 219). The definition never says how they map | none | Add a deterministic filing-to-ICSARA chapter map, or fan out per ICSARA chapter |
| C8 | **Wasted requests and latency** | High (mechanism), Medium (count) | `run.log` shows the tool was called (`similar projects unavailable`), so the ~300k-token prompt went at least twice. 1,287 s with a 600 s per-attempt timeout (a non-streamed request gets no bytes until done) means at least 3 attempts (requests or SDK retries) | Request count, retries (usage not logged) | Log `result.usage().requests` and per-request time |
| C9 | **Usage limits** | Not a cause | `UsageLimits(request_limit=8, tool_calls_limit=4)` (`seia_evaluator_agent.py:130`); the run ended with exit 0 and a valid output | none | none |
| C10 | **Metric design** | High for "what to optimise" | `metrics-definition.md`: precision = matched / all agent observations, one-to-one. Definition rule 2 (line 268) asks for one problem per observation, and rule 11 (line 301) for "a menudo más de cien". A gold row with three requests, split into three observations, scores 1 match and 2 "invented". With ~120 outputs, precision >= 0.80 needs ~96 matches, while judgement recall is 0.01 | none | Change the metric (R2) before more tuning |

**Does the input fit?** Yes. 1,009,844 filing characters is ~250k-420k tokens even at a
pessimistic 2.4 chars/token, plus ~40k chars of definition. That is under 1,048,576. No
reduction is needed to fit. A reduction would help focus. Do it deterministically inside the
agent pipeline, so `frozen-input.json` and its sha256 stay fixed:
(a) Markdown rendering, not JSON;
(b) drop running headers and footers that repeat on more than half the pages of a section;
(c) route filing sections to ICSARA chapters (R3), so each call reads only the sections relevant
to it, and the Ficha resumen (27% of the input) goes only to chapter 6 and the cross-chapter
consistency pass.

## 3. What to change first (ordered)

- **R1. Measure before tuning** (should-fix, `run_round_one.py:23,34`). Write
  `result.usage()` next to the output: requests, input/output tokens, reasoning-token details,
  tool calls. Also write each response's `finish_reason` and wall time, with no message content.
  This needs `evaluate_round_one` to return the `AgentRunResult` (or usage) for the CLI. It
  settles C3, C4, C5 and C8.
- **R2. Make the metric match the rules** (blocking for the loop's conclusions,
  `eval/metrics-definition.md`).
  - Count extra agent observations that match an already-matched gold row as `duplicate`, and
    leave them out of the precision denominator (design §5.9 `finding_match.credited` already
    allows many-to-one).
  - Report precision separately for formal categories (`dato_faltante`, `informacion_erronea`,
    `inconsistencia`) and for `aclaracion_o_estudio`. Set the 0.80 precision target on formal
    outputs only.
  - Otherwise rule 11 and the precision target pull in opposite directions, and the fixer will
    oscillate.
- **R3. Fan out by ICSARA chapter, merge in code** (should-fix, `seia_evaluator_agent.py:153-176, 248-272`).
  - Run one `agent.run` per ICSARA chapter (11 for a DIA), concurrently under a semaphore. Each
    run gets the definition, that chapter's checklist, the filing sections routed to it, and an
    output type with that chapter's observations only.
  - Then run a short cross-chapter consistency pass over a compact digest (key figures per
    chapter), not over the raw filing.
  - Numbering (`1..n` in chapter order) is assigned in code. The `check_round_one` numbering
    retry (line 190) then goes away, and so does a full-context retry for a cosmetic error.
  - This removes the output ceiling (each call stays well under 16k tokens) and enforces
    coverage by construction rather than by rule 11. It also shortens each call's input.
  - Pydantic AI supports this as plain programmatic agent hand-off (several `run` calls
    orchestrated in code). An agency-persona fan-out (C2) is a later step on the same skeleton.
- **R4. No tool in round 1 while the placeholder is always unavailable** (should-fix, definition
  line 81, `seia_evaluator_agent.py:158`).
  - Option (a): build `round_one_agent` without `seia_evaluator_toolset` until HIF-37/HIF-46
    land.
  - Option (b): prefetch precedents in code before the run and put them in the instructions.
  - Either way, one ~300k-token request per run is saved. Option (b) is also the better
    long-term shape: retrieval is deterministic, and no tool round-trip resends the filing.
- **R5. Bound time and tokens** (should-fix, `seia_evaluator_agent.py:130`, `llm.py:68-72`).
  - Add `per_request_input_tokens_limit` / `total_tokens_limit` to `UsageLimits` (present in
    pydantic-ai 2.79.0).
  - Set an explicit `max_tokens` and, if Velum honours it, `thinking` in the agent's
    `model_settings`.
  - Put an overall deadline (`asyncio.timeout`) around the run.
  - Today the worst case is 8 requests × 5 attempts × 600 s, and nothing caps input tokens.
- **R6. Prompt fixes after R1-R4.** Add the filing-to-ICSARA chapter map (C7) and the Markdown
  rendering (C6). Keep the checklist generic (section 5, overfitting).

## 4. Findings by priority

### P1. Are the requests to the agent well defined? (contracts vs Seba's work)

Seba's sources:
- HIF-64 / `packages/db/hif_db/models/evaluation.py` and design `docs/design/data-model.md` §5.7, §5.9;
- the kernel `services/seia_fsm_gen.py` (ADR-0018);
- HIF-139 endpoints `/api/cases?actor=`, `/api/cases/{id}/events`, `/api/cases/{id}/moves`;
- HIF-141 (the evaluador UI shows ICSARA observations from the S5 tables);
- HIF-142 (the titular answers each open observation, then files the Adenda as a kernel step).

| # | Sev. | Where | Mismatch and failure scenario | Proposed fix / to agree with Seba |
|---|---|---|---|---|
| 1.1 | should-fix | `evaluation_contracts.py:103-116` vs `evaluation.py` `Observation` | Agent observations carry `number: int` and `chapter` as a free-text generic name. S5 has `obs_key` (`R1-C1-001`, `R2-C1-1.1`), `chapter_no` as printed (`"1"`, `"10"`, Roman `"XVII"` for an EIA), `chapter_title` and `number` as text (`"1"`, `"10.7"`). Scenario: HIF-141 shows the agent's draft next to the real ICSARA; nothing joins them, and an EIA's Roman chapters cannot be expressed. Chapter accuracy also depends on string matching (`metrics-definition.md`) | Agree on one observation identity: output `chapter_no` (`str`) and `chapter_title`, and derive `obs_key` in code with the gold's pattern. Make the DIA chapter a closed enum or a validated `chapter_no` in 1..11 (this also cuts ~20% of output bytes, C5) |
| 1.2 | should-fix | `evaluation_contracts.py:144-152` (`parent_number: int`) | Gold round-2 parents are keys (`st5-icsara2.csv` `parent_obs_id` = `R1-C1-001`), and S5 stores the parent as a `gold_link` `parent_observation` (a judgement, §5.9), not a column. Scenario: a round-2 request built from the S5 tables has text numbers and keys, not ints | Use `parent_key: str` (an `obs_key`). Agree whether the agent's parent reading lands in `gold_link`-like storage or in `finding.attributes` |
| 1.3 | blocking for round 2 | `evaluation_contracts.py:127-141` (`AdendaAnswer`, `RoundTwoRequest`) | S5 `Adenda` is document-level (`document_id`, `icsara_id`, `filed_on`). There is no per-observation answer table, but HIF-142's UI collects "an answer per observation". Gold `st5-adenda-answers.csv` has `answer_ref` (page) and `answer_status` (`complete` 78, `partial` 32, `deflected` 14, `missing` 1). Scenario: the titular UI writes answers somewhere the agent contract does not read, or the agent is fed a document blob it cannot key by observation | Decide with Seba where per-observation answers live (a new `adenda_answer(adenda_id, observation_id, text, document_ref)` table, or parsed from the Adenda document). Add `answer_ref` to `AdendaAnswer` so the agent can cite the page |
| 1.4 | blocking for round 2 | `RoundTwoRequest` (no PAC input) | 20 of ST5's 46 round-2 rows are PAC threads (`st5-icsara2.csv` `thread=pac`); the ICSARA complementario adds a Participación Ciudadana chapter (definition line 233). S7 holds `participation_process` and `citizen_observation` (§5.8). Scenario: round 2 can never reach recall above ~0.57 on ST5, whatever the prompt | Add `citizen_observations: list[CitizenObservationSummary]` (no personal data: theme and summary only) and a `FollowUpKind`/thread value for PAC-sourced items. Agree on the source table with Seba |
| 1.5 | should-fix | `RoundTwoRequest`, `RoundOneRequest` | No input for OAECA pronouncements (S5 `pronouncement.verdict` `conforme` / `con_observaciones` / ...). In the real process the ICSARA consolidates them, and round 2 depends on whether agencies are `conforme` with the Adenda. Scenario: the verdict proposal ignores an `inconforme` agency | Optional `pronouncements: list[PronouncementSummary(organization, subject, verdict, summary)]` on both requests. For round 1 in evaluation mode it must stay empty (post-filing data would leak the answer) |
| 1.6 | should-fix | `evaluation_contracts.py:85` (`regime: str`), definition §4 step 5 (line 103) | The kernel already models the special regime: event `declare_special_regime` (Actor.TITULAR, `seia_fsm_gen.py:487`) and guard `icsara_rounds_left` on a second `issue_icsara` (`:365-373`). The agent re-derives it from free text, so the same concept exists twice. Scenario: the kernel says no rounds are left, but the agent proposes an ICSARA complementario that HIF-141 cannot issue | Put the allowed kernel moves in the request (`allowed_events: set[Event]` from `/api/cases/{id}/moves`). Restrict `round_two_agent`'s output types in code: no `issue_icsara` means only `proponer_veredicto`. Keep §4 step 5 as an explanation, not as the mechanism |
| 1.7 | should-fix | `evaluation_contracts.py:65-71` vs §5.8 `qualification.outcome_stated` | Agent `favorable` / `favorable_con_condiciones` / `desfavorable` vs DB `favourable` / `favourable_with_conditions` / `unfavourable` / `recommends_approval` / `recommends_rejection`. ICE outcomes are `recommends_*`, and the agent's verdict is an ICE recommendation | Map agent values to `recommends_approval` / `recommends_rejection` (plus conditions), or agree on one vocabulary. Document the mapping in `evaluation_contracts.py` |
| 1.8 | should-fix | `evaluation_contracts.py:47-54` vs corpus gold `detect_kind` and `hif_similares` `kind` / `theme` / `detectable` | There are three taxonomies for one concept: the agent's Spanish categories, the gold `detect_kind` (`missing_mandatory`, `other`, `internal_contradiction`, `cross_chapter_mismatch`, `expert_judgement`, round-2 `unanswered_request`), and similares' `kind` + `detectable` + `theme` (`packages/similares/hif_similares/data/problems/*.json`). The mapping lives only in a code comment | Agree on one canonical key set (the gold's) and keep the Spanish labels as display text. Or add an explicit `to_gold_kind()` mapping with a test |
| 1.9 | should-fix | agent output vs §5.9 `checker` / `checker_run` / `finding` / `run_score` / `finding_match` | Design §5.9 already describes exactly this agent: a checker run with findings (`summary`, `kind`, `refs` 1-5, `attributes`), status, timestamps and cost, plus a score (`caught`, `noise`). `benchmark.py` is not in `hif_db/models/` yet. Scenario: the eval artefacts (`iter-N/`) and a later DB score use different shapes | Agree with Seba that `RoundOneEvaluation` maps onto `checker_run` + `finding`, and that the iteration metrics map onto `run_score` / `finding_match`. This also gives the asynchronous job record needed by 3.4 |
| 1.10 | note | `ProjectProfile` vs `Expediente` | `typology` ↔ `typology_letter` (both `x.1` style, OK); `regions: list` ↔ `region_label` (single); `comunas: list[str]` ↔ `ExpedienteComuna.comuna_cut` (CUT codes); `sea_office: str` ↔ `evaluating_office_id` FK; `expediente_id: str` ↔ `seia_id: BigInteger`; `urban`, `special_needs`, `regime` have no DB source | Write one `ProjectProfile.from_expediente(...)` in services when the agent gets wired to the API, and decide who sets `special_needs` (a deterministic detector over the filing, never post-filing documents) |
| 1.11 | note | `SeiaPhase` (`evaluation_contracts.py:18-29`) vs S5 `ICSARA_KINDS = (icsara, complementario, additional)` and kernel states `admitted` / `awaiting_adenda` / `adenda_review` / `ice_issued` | The agent's `p2a` / `p2b` / `p2c` is a third phase vocabulary. Harmless while marked [propuesta] | Map `p2a` → kernel `admitted` + `issue_icsara`, `p2b` → `adenda_review`, `p2c` → `icsara.kind = additional` in the developer guide |

**Kernel (ADR-0018):** the agent never changes case state (no import of `seia_fsm_gen`). That is
correct. Its output is a draft that a person turns into `issue_icsara` / `issue_ice` through the
HIF-141 UI. Write that rule into the definition §1 and the developer guide, so nobody later wires
the agent to post `/events`.

### P2. Input size vs Inkling's context

| # | Sev. | Where | Finding | Fix |
|---|---|---|---|---|
| 2.1 | note | `eval/frozen-input.md` "Reduction: none" | The arithmetic holds: it fits (section 2). The real risks are attention dilution (C3) and the output ceiling (C5), not fit | R1, R3 |
| 2.2 | should-fix | `seia_evaluator_agent.py:263` | JSON with `indent=2` around a 1 MB string: 22,370 escaped newlines, escaped quotes, and tables flattened | Render `FilingSection`s as `## {chapter}\n\n{text}` in the prompt (the contract stays JSON) |
| 2.3 | should-fix | `run_round_one.py` | Usage is not recorded, so "it fits" was never observed, only computed | R1 |

### P3. Agent-loop robustness

| # | Sev. | Where | Finding / scenario | Fix |
|---|---|---|---|---|
| 3.1 | should-fix | `seia_evaluator_agent.py:190-198` | A numbering slip in a 100-item output triggers `ModelRetry`. That resends ~300k input tokens and regenerates ~15k output tokens, and with `output_retries=2` it can fail the whole run after ~30 min | Renumber in code (sort by chapter order, assign 1..n). Keep `ModelRetry` only for semantic errors (`respuesta_insuficiente` in round 1) |
| 3.2 | should-fix | `seia_evaluator_agent.py:130`; `llm.py:68-72`; `settings.py:69-72` | No token limit, no `max_tokens`, no overall deadline. Non-streamed requests sit silent for up to 600 s, and SDK retries (4) multiply that. Worst case 8 × 5 × 600 s | R5. Consider `agent.iter` / `run_stream` so long generations keep the connection alive and partial output is observable |
| 3.3 | should-fix | `seia_evaluator_agent.py:158,171`; definition line 81 | A tool that always fails still costs a full-context round-trip each run (C8) | R4 |
| 3.4 | should-fix | integration (not in this diff) | A 20-minute synchronous call cannot sit behind an HTTP route (HIF-142 / HIF-141 flows) | Run it as a background job with a status record (§5.9 `checker_run.status`). Agree with Seba |
| 3.5 | note | `seia_evaluator_tools.py:52-55` | Tool retries (`ModelRetry` on blank typology or bad `limit`), the denylist from `ctx.deps`, re-filtering after the finder, and 4xx/5xx handling via `llm.py` are all sound and tested (`test_bad_tool_arguments_are_retried...`, `test_a_model_that_calls_the_tool_forever_hits_the_usage_limit`) | none |

### P4. Leakage, overfitting and privacy

| # | Sev. | Where | Finding / scenario | Fix |
|---|---|---|---|---|
| 4.1 | should-fix | definition §11, lines 474-495 (commit `4116860`); rules 12-14 (lines 307-324) | The "pasada formal" items line up one-to-one with ST5's missed rows E1-E24 (wrong vehicle-class standard, wrong-basin water norm, superseded national policy, two same-named risk tables, spill risk for one phase only, utility named differently across chapters, skipped communal-plan objectives, leftover references, annex-index gaps). Rules 13-14 answer the invented items E36, E46 and E47. The wording is generic and holds no ST5 term (the grep of `caseSpecificTerms` gives 0 hits in the agent folder), but scores on ST5 from iteration 2 on measure recall of the prompt, not of the agent | Keep the items, since they are real SEA habits. Freeze a fresh test case before any score is reported (the brief already says so). Write the provenance ("derived from the development case") into the developer guide's split section. Prefer adding checklist items that come from the train cases (Cerrillos, EDCSCL11) too, so the list is not ST5-shaped |
| 4.2 | should-fix | definition line 206 | "cerca de 13%" has no source and is the **Kimal** EIA gold statistic (`gold-kimal-icsara1.md:93`, 12.8%), a case reserved for the future EIA test. For a DIA, ST5 is 21% (26/125). Scenario: the prompt calibrates the DIA agent on a held-out EIA number | Remove the number or state "about one in five (DIA, development case)" with a corpus source. Add `Kimal` aggregates to the marker test's intent (a statistics leak is not caught by name markers) |
| 4.3 | should-fix | `seia_evaluator_tools.py:55`; test `...drops_denied_or_late_projects` expects `undated` to pass | A precedent with `filed_on=None` passes the cutoff. When Ricky's data has missing dates, a case filed after the evaluated one can enter context | In evaluation mode (`filed_before` set) drop undated precedents. Keep them only when no cutoff is set |
| 4.4 | note | `packages/similares/hif_similares/data/problems/2161802015.json` (171 problems, 125 round 1, outside this diff) | Ricky's committed packs already hold ST5's round-1 problem summaries. Today the placeholder protects the agent, and `_deps` always denies the request's own `expediente_id` (`seia_evaluator_agent.py:216-218`). The risk appears when the HIF-37/46 adapter is wired, if a test request omits `expediente_id` | Make `expediente_id` required when `excluded_expedientes` is used for evaluation, or fail closed in the adapter |
| 4.5 | note | `docs/research/hif-147-seia-evaluator-iterations.md` (iteration 1 entry) | The public log paraphrases ST5's missed observations in some detail, with no names, ids or figures. The ICSARA is a public SEIA document, so this is acceptable, but it publishes the dev-case answer key in prose | Keep the paraphrase at the category level ("wrong-scope norm", "annex index gap") in future entries |
| 4.6 | note | `tests/platform/test_seia_evaluator_agent.py:103` | The marker test covers only `AGENT_DEFINITION`, not `ROUND_ONE_CLOSING_REMINDER` or future pack bodies | Run the same markers over every string the agent sends: definition, reminder, and rendered packs |

No `data/seia` file or text is in the diff. The frozen input, PDFs and outputs sit in
`.git/info/exclude`d folders (`eval/`, `review/`).

### P5. Repo rules

- Layers: OK (services only; no API route). No migration or `gen-api` needed.
- Lint suppressions:
  - The four `noqa: ARG001` (`similar_projects.py:51-54`) carry reasons.
  - The `type: ignore[call-arg]` in `settings.py:81` predates this branch and has a reason.
- Megafile: `.py` files are under 400 lines. The largest is `test_seia_evaluator_agent.py` at
  ~359 lines, close to the limit; R3 tests should go in a new file. The definition `.md` is 595
  lines; `.md` is not checked (`megafile_check.py:20`).
- ADRs: ADR-0026 is cited in the docstring and the guide.
  - Note: cite ADR-0018 in the definition §1 or the guide for "the agent never moves case state"
    (P1 kernel note).
- Corpus facts: the definition cites `seia/overview.md` and `procedure.md`. The 13% figure (4.2)
  is the exception.
- Rule 11 (work in the open): draft PR #165 exists. Running `review-diff` per change is the
  workflow's job.

### P6. The definition `.md` as a document

It covers actors, glossary, both round flows, contracts, categories, chapters, tools, legal-basis
rules, días hábiles, "no inventar", the in-context evaluation protocol, and now a checklist.
Gaps:

| # | Sev. | Where | Gap | Fix |
|---|---|---|---|---|
| 6.1 | should-fix | §6 line 219 | No map from the filing's own chapter numbering to the 11 ICSARA chapters (C7) | Add a table: typical DIA filing chapter → ICSARA chapter(s). Or make it unnecessary with R3 routing |
| 6.2 | should-fix | rule 2 (line 268) vs metric | "Un solo problema por observación" conflicts with the SEA's habit of multi-request observations and with one-to-one scoring | Say: one observation per object, which may hold several related requests. Fix the metric per R2 |
| 6.3 | note | §1, §8 | No statement that the output is a draft for a human evaluator and never a kernel step (ADR-0018) | One sentence in §1 |
| 6.4 | note | §4 step 6 / §7 | Tells the model to call a tool that is always unavailable | R4 |
| 6.5 | note | §9 example | Three items with one each of `dato_faltante`, `inconsistencia` and `aclaracion_o_estudio` understate the real mix (~80% judgement) and size (dozens) | Show a 10-item excerpt spread over chapters, at least 7 of them `aclaracion_o_estudio`, still synthetic |
| 6.6 | note | whole file | 595 lines of instructions placed before a 300k-token message, plus a reminder after it (`90dfb2a`). This helps, but under R3 each call should receive the shared rules plus only its chapter's checklist | Split §11 per chapter into the context-pack mechanism already built (`context_packs.py`, `ContextPack` per phase and chapter) |

## 5. To agree with Seba (short list)

1. One observation identity: `obs_key` / `chapter_no` / `chapter_title` / text `number`. The agent emits them and code derives the key (1.1, 1.2).
2. Where per-observation Adenda answers are stored and how the agent reads them (1.3; HIF-142).
3. PAC and pronouncement inputs for round 2 (1.4, 1.5; S7 / S5 tables).
4. The agent receives the kernel's allowed moves, and its round-2 output types are restricted to them (1.6; HIF-139 `/moves`).
5. One vocabulary for observation kinds and ICE outcomes (1.7, 1.8).
6. The agent's runs are `checker_run` / `finding` rows (§5.9) and run as background jobs (1.9, 3.4).

## 6. Verification done

- `git log` / `git diff origin/alonso...HEAD` read at `c6e2475`, then `5c4cc2e`. Working-tree
  changes seen mid-review were committed by the workflow; nothing was edited by this review.
- `uv run pytest tests/platform/test_seia_evaluator_agent.py tests/platform/test_seia_evaluator_contracts.py -q`: 41 passed.
- Installed `pydantic-ai` 2.79.0: `UsageLimits` has `input_tokens_limit`, `output_tokens_limit`,
  `total_tokens_limit` and `per_request_input_tokens_limit`; `ModelSettings` has `max_tokens`,
  `thinking` and `request_timeout`.
- Aggregates computed locally from `eval/iter-1/output.json`, `eval/frozen-input.json` (section
  offsets, escape counts) and the corpus gold CSVs (label and thread counts). No text was copied.
