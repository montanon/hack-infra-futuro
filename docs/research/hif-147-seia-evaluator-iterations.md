# HIF-147: SEIA evaluator, adversarial evaluation iterations

## Purpose

The user asked for an adversarial loop on the SEIA evaluator agent
(`apps/platform/api/platform_api/services/seia_evaluator/`): run the real agent (live Velum) on a
fixed round-1 input, have a separate evaluator agent compare its output with what the SEA
actually answered, then reformulate the agent to fix the errors. The input stays the same in
every iteration; only the agent, and so its output, changes. This log records one entry per
iteration.

Tuning on this case makes it a **development case**: the scores below are development scores,
not results. A fresh, untouched test case is needed before claiming results (see the split
decision in `SEIA_EVALUATOR_DEVELOPER_GUIDE.md`).

Round 1 (`p2a`, ICSARA) only. Round 2 (Adenda review) is defined in the contracts but not
evaluated here, by the user's order.

## Fixed input

- **Case:** ST5 (id_expediente 2161802015), a DIA. Round-1 input: the Titular's initial filing
  as found in the private submodule, assembled once into `RoundOneRequest`
  (`evaluation_contracts.py`) and frozen.
- **Sources** (private, `data/seia`, not copied here):
  `data/seia/docs/2161802015/evaluacion/002_Declaración_de_impacto_ambiental_DIA/`: the form
  (`DIA-form.xml`) and the chapter PDFs listed for that row in `data/seia/index.csv`.
  The 10 chapter PDFs are Git LFS objects; their sha256 match `index.csv`.
- **Assembly:** one `RoundOneRequest` with 11 filing sections (the form, then the chapter files in
  chapter order, then the start-of-execution note and the annex index), text extracted with pypdf
  5.4.0 per page with page markers, whitespace normalised. The project profile holds only what the
  form states; `special_needs` is empty, because the needs found for this case came from
  documents dated after filing.
- **Size:** 1,055,154 bytes of JSON, about 1.01 million characters (about 151,000 words) of filing
  text, roughly 250,000 to 340,000 tokens.
- **Reduction:** none. Inkling 2 mini's context is 1,048,576 tokens (corpus `sponsors/velum.md`),
  so the whole filing fits.
- **sha256 of `frozen-input.json`:** `01654d4468ed1749a5b7658be09a5a4c679c86aed81d4991c3cf866000a6474c`.
- **Run command:** `uv run python -m platform_api.services.seia_evaluator.run_round_one
  <eval>/frozen-input.json <eval>/iter-<n>/raw-output.json`, from the worktree root, with
  `PLATFORM_VELUM_TIMEOUT_SECONDS=600` (exact line in `<eval>/RUN_COMMAND.md`).

## Gold (private, read only by the evaluator)

- Texts: `data/seia/gold/st5-icsara-observations.csv`.
- Labels: `.agents/skills/corpus/seia/gold/st5-icsara1.csv` (detectable vs expert judgement,
  kind) and `st5-attribution*.csv`; notes in `.agents/skills/corpus/seia/gold-st5-icsara1.md`
  and `gold-st5-attribution.md`.
- Scoring follows the case-taxonomy report
  (`docs/research/hif-147-seia-evaluator-case-taxonomy.md`): detectable and judgement
  observations scored separately; field-visit observations excluded.

## Budget and stopping target

- **Budget:** up to 6 iterations. Each iteration runs the agent on the frozen input, then a
  separate evaluator session (fresh context, not the fixer) scores it against the gold, then a
  fixer changes the agent, runs the agent tests and `make check-fast`, commits and pushes.
- **Target:** recall on detectable observations >= 0.80 and precision >= 0.80 (field-visit
  observations excluded).
- **Stopping:** early only when the target is met on two consecutive iterations, or on a Velum
  auth, quota or unavailable failure. The agent keeps being refined after the target is first met.

## Anti-overfitting rule

Fixes must be generic. No ST5 fact (its id, commune, figures, names or observation wording)
enters the agent folder. Each iteration greps the agent folder for ST5 markers and records the
result in its entry.

## Private artefacts (not committed)

Frozen input, raw outputs and evaluator reports live only in
`.agents/tasks/hif-147-seia-evaluator/eval/` (listed in `.git/info/exclude`): `frozen-input.json`,
`frozen-input.sha256`, `frozen-input.md`, `RUN_COMMAND.md` and one `iter-<n>/` folder per
iteration.

## Entries

Each entry: number, date, commit, input sha256, metrics, the evaluator's errors (paraphrased, no
verbatim gold text, no personal names), and what was changed to fix them.

### Iteration 1

- **Date:** 2026-12-06 (run 06:23-06:44 UTC, 1,287 s, exit 0).
- **Tested commit:** `9a07fd8b4424e8cbde351534c27580641d069799`.
- **Model:** Velum `inkling-2-mini` (live), default settings.
- **Input sha256:** `01654d4468ed1749a5b7658be09a5a4c679c86aed81d4991c3cf866000a6474c` (check OK).
- **Metrics** (field-visit excluded: 2 rows):

  | Metric | Value |
  |---|---|
  | Gold detectable / judgement | 26 / 97 |
  | Agent observations | 16 |
  | Matched (detectable + judgement) | 3 (2 + 1) |
  | **Detectable recall** | **0.077** (2/26) |
  | Judgement recall | 0.010 (1/97) |
  | **Precision** | **0.188** (3/16) |
  | Category / chapter / legal-basis accuracy (matched) | 0.667 / 1.000 / 0.667 |
  | Detectable recall on input-visible rows (diagnostic) | 0.091 (2/22) |

  Target met: no.
- **Evaluator's errors** (paraphrased):
  - *Missed formal defects (24 of 26 detectable).* A malformed surface figure that disagrees
    with the surface table; an unclear floor count; no single start-of-execution act (RSEIA
    art. 16); a building level shown only in an annex map; an access road described as existing
    but drawn as unbuilt; works named in the text but missing from the works tables; permanent
    works without location, surface and use; construction actions incomplete against the SEA
    phase guide, with a self-contradiction on use of natural resources; an unfinished sentence;
    an emission standard for one vehicle class applied to another; a leftover reference from
    another project; a water-quality norm analysis for the wrong basin; spill risk analysed for
    operation only although construction stores hazardous substances; two tables with the same
    risk name and different content; communal-plan objectives skipped with an invalid reason; a
    superseded national policy; a utility named differently across chapters plus a missing
    certificate; annex index gaps and empty or missing annex files (four of these are
    annex-only and not in the input).
  - *Missed judgement requests (96 of 97).* No observation at all in six of the eleven ICSARA
    chapters (applicable norms, summary sheet, communal plans, regional policy, territorial
    compatibility, voluntary commitments); in the other chapters, no clarification, extra-study
    or regulatory-reminder requests.
  - *Invented (13 of 16).* Mostly figure-by-figure numeric cross-checks the SEA did not raise;
    one claim was an extraction artefact (tables delivered as images read as "missing"); one
    cited a value not in the text; one likely confused total and monthly units; two flagged
    fields that the e-SEIA system fills or that the form lists as attached documents.
  - *Wrong category.* A permit-applicability request filed as erroneous information instead of
    a clarification request.
  - *Wrong legal basis.* RSEIA art. 12 (modification of an existing project) cited for
    contradictions in a new project's description (three observations).
  - *Format.* 16 observations against 123 scored gold rows; `aclaracion_o_estudio` never used.
  - *Summary.* The overall summary listed only the agent's own findings, omitted the main
    review themes, and had a grammar slip.
- **Changes** (evaluated in iteration 2):
  - `4116860` (definition and guide). New section 11, a generic round-1 review checklist for a
    DIA: a formal pass for every chapter (malformed figures and counts, unfinished text,
    leftovers from other projects, a norm, territory or policy version that does not apply,
    works missing from tables, analyses limited to one phase, cross-chapter mismatches, cited
    support that is not attached, invalid reasons to skip an analysis) and an evaluator pass
    per ICSARA chapter (typical clarification, study, reminder and voluntary-commitment
    requests). Flow step 4 walks the 11 chapters one by one with both passes. Section 6 says
    when to use `aclaracion_o_estudio` (including doubtful permit applicability) and that most
    round-1 observations are expert judgement. Rule 5 lists the topic of each RSEIA
    common-content article (art. 12 only for modifications). New rules 11-15: cover every
    chapter and expect many dozens of observations; no figure-by-figure cross-checks unless
    both values are quoted, comparable and define the project; no observations on PDF
    extraction artefacts; none on e-SEIA system fields or declared attachments; the summary
    names the main themes.
  - `90dfb2a` (code). The round-1 user prompt ends with `ROUND_ONE_CLOSING_REMINDER`, restating
    the key rules after the filing (the filing is hundreds of thousands of tokens long). New
    test for it.
  - Verification: `uv run pytest tests/platform/test_seia_evaluator_agent.py -q` (24 passed);
    `make check-fast` with the push environment (exit 0).
- **Anti-overfitting check:** `grep -rniF -f <terms> --include='*.py' --include='*.md'
  apps/platform/api/platform_api/services/seia_evaluator/`, where `<terms>` is the case id
  plus the evaluator's `caseSpecificTerms` (51 terms): 14 hits, all pre-existing (the case
  label in the developer guide's split-decision text, which the task requires, and one corpus
  gold file path in a code comment); 0 hits in the definition; 0 hits in the lines added this
  iteration (`git diff -U0 | grep '^+' | grep -ciF -f <terms>`).

### Iteration 2

- **Date:** 2026-12-06 (run 06:59-07:21 UTC, 1,338 s, exit 0).
- **Tested commit:** `5c4cc2e5a3134dd05fe7d936f0d134238a4d52e7`.
- **Model:** Velum `inkling-2-mini` (live), default settings.
- **Input sha256:** `01654d4468ed1749a5b7658be09a5a4c679c86aed81d4991c3cf866000a6474c` (check OK).
- **Metrics** (field-visit excluded: 2 rows):

  | Metric | Iteration 1 | Iteration 2 |
  |---|---|---|
  | Gold detectable / judgement | 26 / 97 | 26 / 97 |
  | Agent observations | 16 | 64 |
  | Matched (detectable + judgement) | 3 (2 + 1) | 15 (7 + 8) |
  | Invented (duplicates included) | 13 | 49 (19 duplicates) |
  | **Detectable recall** | 0.077 | **0.269** (7/26) |
  | Judgement recall | 0.010 | 0.082 (8/97) |
  | **Precision** | 0.188 | **0.234** (15/64) |
  | Category / chapter / legal-basis accuracy (matched) | 0.667 / 1.000 / 0.667 | 0.533 / 0.867 / 1.000 |
  | Detectable recall on input-visible rows (diagnostic) | 0.091 | 0.318 (7/22) |

  Target met: no. Four matches are partial (one request of a multi-request row); without them
  detectable recall would be 0.231 and precision 0.172.
- **Evaluator's errors** (paraphrased, E1-E74):
  - *Missed formal defects (19 of 26 detectable).* An unclear floor count between the brief
    description and the surface table; a building level shown only in an annex map; an access
    street described as existing but drawn unbuilt, with no builder or public status; temporary
    works described in the text but missing from the temporary-works table; permanent works
    without location, surface, level and use; construction actions incomplete against the SEA
    guide plus a self-contradiction on natural-resource use; an unintelligible sentence; an
    emission standard of one vehicle class applied to another; a water-quality norm of other
    basins analysed instead of the project's own; two contingency tables with the same risk
    name; a second spill table limited to one phase; a superseded national policy version; a
    utility named differently across chapters plus a cited certificate not attached; empty annex
    maps and a file pointing to another territory; four annex-only defects not in the input.
  - *Missed judgement requests (89 of 97).* Project description 27 (climate risk method,
    green and impervious areas, routes, utility feasibility, spill containment design, water
    balance, waste handling, landscaping, toilets, dust, closure soil management); applicable
    norms 4 (aviation authority consultation, noise plan, generator applicability, chance-find
    reminder); art. 11 evidence 12 (heritage and paleontology survey, emission and noise method,
    social fieldwork, protected trees, flora, tree replacement, traffic analyses); contingency
    plan 6; communal plans 3; regional plans 1; territorial compatibility 2; voluntary
    commitments 17 (many separate agency-specific commitments, not one generic list); other
    considerations 17 (mostly agency regulatory reminders).
  - *Invented, distinct (30).* Fifteen supported by the text but not raised (typos, name
    variants, speed limits, permit wording, a missing negation, phone formats); eight
    unsupported or misread (units compared across apparent and active power, a count
    contradiction that is not there, a subdivision count read as a contradiction, values not in
    the filing, a fixed-source noise norm proposed for road traffic, a table with content called
    empty, an annex that is in the index called missing); four extraction artefacts or
    blank-by-design forms reported as empty; three near misses to real requests.
  - *Duplicates (19 of 64).* The same request repeated in a second ICSARA chapter.
  - *Wrong category (7 of 15 matched).* Missing mandatory items and cross-chapter mismatches
    filed as `aclaracion_o_estudio`; judgement requests filed as `inconsistencia` or
    `informacion_erronea`; an annex-index defect not filed as `informacion_erronea`.
  - *Wrong chapter (2).* A traffic-access request under project description instead of art. 11
    evidence; a permit-applicability request under applicable regulation instead of sectoral
    permits.
  - *Format.* Effort concentrated on numeric and textual cross-checks in chapters 1 to 3 while
    the chapters where the SEA asks most get few or generic observations.
  - *Summary.* Names the agent's own findings as main themes and omits the main review themes
    (emission, noise and traffic methods, water supply and sanitary feasibility, stormwater,
    heritage and paleontology, agency voluntary commitments).
- **Changes** (evaluated in iteration 3):
  - `95d4287` (definition and guide). Section 6: categories chosen in a fixed order
    (`dato_faltante` for a required content that is absent, `inconsistencia` for two passages
    or phases that disagree, `informacion_erronea` for wrong data and annex defects,
    `aclaracion_o_estudio` for everything that needs technical judgement), and a table of which
    ICSARA chapter owns each kind of request (traffic and access use per phase go to art. 11,
    permit applicability to sectoral permits, the summary sheet only gets one "update it"
    request). Rule 12 lists comparisons that are not contradictions (apparent vs active power,
    totals with reserve units, lots of a subdivision vs lots used, per-component areas of
    influence). Rule 13 extends extraction artefacts to schedules, coordinate and surface tables
    and blank-by-design forms. Rule 14: check the annex index before calling an annex missing.
    Rule 15: the summary names the evaluator-pass themes. New rules 16 (no duplicates; one
    request in its owning chapter), 17 (no typos or editorial slips), 18 (a detectable defect
    quotes the text; never cite a value that is not written) and 19 (evaluator requests
    outweigh the formal pass). Section 11: the evaluator pass per chapter expanded with generic
    requests (green and impervious areas, routes, climate risk method, water balance and
    efficiency, sanitary units, stormwater infiltration, spill containment design, waste by
    type, landscaping, closure soil; aviation-zone consultation, traffic mitigation
    applicability; emission and noise method rework, traffic delays, social fieldwork, heritage
    and paleontological survey, flora abundance, protected species and tree replacement;
    emergency contacts and municipal risk coordination; legible zoning figures; argued regional
    analysis; risk areas and property history; voluntary commitments one per observation from a
    list of common kinds; sectoral reminders one per observation), each to be used only when
    the filing triggers it.
  - `89d8db3` (code). `ROUND_ONE_CLOSING_REMINDER` restates rules 16 to 19, the category order
    and the chapter-ownership table after the filing.
  - Verification: `uv run pytest tests/platform/test_seia_evaluator_agent.py -q` (24 passed);
    `make check-fast` with the push environment (exit 0).
- **Anti-overfitting check:** `grep -rniF -f <terms> --include='*.py' --include='*.md'
  apps/platform/api/platform_api/services/seia_evaluator/`, where `<terms>` is the case id, the
  evaluator's `caseSpecificTerms` and a few distinctive gold phrases (90 terms): 14 hits, all
  pre-existing (the case label in the developer guide's split-decision text, which the task
  requires, and one corpus gold file path in a code comment); 0 hits in the definition; 0 hits
  in the lines added this iteration (`git diff -U0 | grep '^+' | grep -ciF -f <terms>`).

### Iteration 3

- **Date:** 2026-12-06 (run 07:36-07:50 UTC, 875 s, exit 1).
- **Tested commit:** `afd39f7e7bcf5caa1bf81aefa4f445a44c3758e6`.
- **Model:** Velum `inkling-2-mini` (live), default settings.
- **Input sha256:** `01654d4468ed1749a5b7658be09a5a4c679c86aed81d4991c3cf866000a6474c` (check OK).
- **Outcome:** agent failure, not a Velum failure. Velum answered every request (no HTTP error),
  but the model replied in plain text instead of calling `entregar_icsara`, on the first attempt
  and on both output retries, so the run ended with `UnexpectedModelBehavior: Exceeded maximum
  output retries (2)` and wrote no output. Scored as zero observations.
- **Metrics** (field-visit excluded: 2 rows):

  | Metric | Iteration 1 | Iteration 2 | Iteration 3 |
  |---|---|---|---|
  | Gold detectable / judgement | 26 / 97 | 26 / 97 | 26 / 97 |
  | Agent observations | 16 | 64 | 0 |
  | Matched (detectable + judgement) | 3 (2 + 1) | 15 (7 + 8) | 0 |
  | **Detectable recall** | 0.077 | 0.269 | **0.000** |
  | Judgement recall | 0.010 | 0.082 | 0.000 |
  | **Precision** | 0.188 | 0.234 | **n/a** (0/0) |
  | Category / chapter / legal-basis accuracy (matched) | 0.667 / 1.000 / 0.667 | 0.533 / 0.867 / 1.000 | n/a |
  | Detectable recall on input-visible rows (diagnostic) | 0.091 | 0.318 | 0.000 |

  Target met: no.
- **Evaluator's errors** (paraphrased, E1-E3):
  - *Format (E1).* No structured result: on the full filing the model answered in prose instead
    of the structured-output tool call, three times, and the run aborted after about 15
    minutes. An output-contract failure of the agent.
  - *Missed detectable (E2).* All 26 scored detectable observations missed, including the 7
    matched in iteration 2.
  - *Missed judgement (E3).* All 97 scored judgement observations missed, including the 8
    matched in iteration 2.
  - Iteration 2's content errors stay untested, because there was no output to score.
