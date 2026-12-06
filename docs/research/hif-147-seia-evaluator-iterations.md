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
