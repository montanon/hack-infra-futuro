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

_No iterations yet._
