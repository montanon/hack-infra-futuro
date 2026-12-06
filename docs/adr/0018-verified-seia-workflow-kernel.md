# 0018. Run every SEIA case through one Lean-verified state machine, with the Python generated from Lean
- Status: Accepted
- Date: 2026-12-05
- Linear: HIF-13 (project "SEIA Orchestrator", milestone "Verified workflow kernel")
- Renumbered from 0016 on 2026-12-05, when `dev` published its own 0016 and 0017; paths updated
  for the two-app layout (ADR-0016), reasoning unchanged.
- Status update 2026-12-06 (HIF-186): built as decided, without the fallback. The paragraph "None of
  this exists yet" below describes 2026-12-05; what exists now is in [Status update](#status-update-2026-12-06).

## Context
The SEIA Orchestrator (P-HIF-8) replays a real case through roles that each move it forward:
titular, SEA, agencies, municipality, citizens, courts, SMA. The legal process is a state
machine with paused clocks (Adenda), parallel steps (agency reports, PAC, PCPI), deemed outcomes
(positive silence) and branches that overlap (appeals and court cases). It is written down in
`.agents/skills/corpus/seia/process-map.md` and `pas-permits.md`, sourced to Ley 19.300, the
RSEIA, Ley 20.600, Ley 19.880 and LOSMA. If each screen or endpoint encodes its own reading of it,
the demo can reach states the law does not allow, and nobody can say which rule was broken.
ADR-0007 adopted TLA+ for protocols and said Lean is out of scope; that was about payments and
webhooks. This decision overrides that one sentence for the SEIA kernel only; the rest of
ADR-0007 stands.

## Decision
We will define the **whole** SEIA process (entry, admission, evaluation, PAS, qualification,
positive silence, appeals and courts, RCA life, caducidad, revisión, SMA enforcement) once, in
Lean 4 under `formal/lean/`, as a finite table of transitions (state, event, actor, guard,
target, legal source). Lean proves the kernel's properties over that table, each citing its
article in the Lean source (from `.agents/skills/corpus/seia/process-map.md`): every
non-terminal state has a legal next step; no RCA without an ICE; the clock is stopped during an
Adenda; a deemed grant needs the denuncia and 5 días (Ley 19.880 art. 64); only the listed actor
fires each event; días hábiles arithmetic is monotone and skips holidays. A transition or actor
that rests on a fact the corpus marks *inferred* (`pas-permits.md`, `actors.md`) carries an
`inferred` tag in the table, and no proof depends on one.

A Lean program emits the Python machine, `apps/platform/api/platform_api/services/seia_fsm_gen.py`, from the same table,
with a header naming the Lean source and its hash. It is committed and never edited by hand;
CI regenerates it and fails on any diff, as with the API types (ADR-0004). Like
`schema.gen.ts`, it is excluded from formatting and lint, with that reason in the config. The
application changes a case's state **only** through this machine; a transition it rejects is
returned with its legal reason (HTTP 409 at the API).

TLA+ (`specs/seia_procedure/`, ADR-0007) models the parallel protocol, with a planted-bug config.
Behaviours from TLC's simulation mode (`-simulate`) are replayed against the generated Python,
which must accept each step and reach the same state.

**Status update (2026-12-06): all of this exists.** The Lean table and proofs are in
`formal/lean/Seia/` (`Proofs.lean`, with the clock in `Calendar.lean` and `ClockProofs.lean`), the
generator is `scripts/gen_fsm.py` (`make gen-fsm`), the drift check is `make check-fsm-drift`, run by
the CI `lean` job, and the TLA+ spec is `specs/seia_procedure/` with replay tests against the
generated Python. The spike's fallback below was not needed. (On 2026-12-05 none of it existed:
it was the milestone's issues in P-HIF-8.)

**Fallback.** The first issue is a spike: one state and one event, Lean to Python, green when
the Lean build and the generator run in CI and a pytest on the generated file passes. Its
assignee records the start in a `Started:` comment on that issue. If it is not green 2 hours
later, the assignee says so on the issue and supersedes this ADR: Lean stays the
specification, the Python becomes a hand-written `apps/platform/api/platform_api/services/seia_fsm.py` (no `_gen`, so the
never-edit rule does not apply to it), and a conformance test against the Lean table replaces
the drift check.

## Alternatives considered
- **Hand-written Python with tests only**: fastest, but the legal rules live in code nobody
  proves, and drift between screens shows up during the demo.
- **TLA+ only**: checks the protocol's interleavings, but does not bind the running code to the
  model, and proofs about the clock arithmetic are awkward in TLC.
- **Lean as specification, Python by hand plus conformance tests**: weaker binding than
  generation; kept as the fallback above.

## Consequences
- Easier: one place to change a legal rule; every transition cites its article; the audit trail
  and the 409 messages come from the table.
- Harder: a rule change needs the Lean edit, the proofs, regeneration (a `make` target the spike
  adds) and the TLA+ check; the team must read some Lean. Lean runs in Docker, like `make tla`.
- AGENTS.md hard rule 5 lists `seia_fsm_gen.py` only once the drift check exists.
- Enforced by: the Lean build and proofs in CI (`lean` job), the drift check on
  `seia_fsm_gen.py` (`make check-fsm-drift`), the TLA+ job and the replay tests.

## Status update (2026-12-06)
Added by HIF-186; the decision above is unchanged. Everything it planned exists on `dev`:
- **Lean table and proofs:** `formal/lean/Seia/` (`Table.lean`, the phase files, `Kernel.lean`,
  `Proofs.lean`, `ClockProofs.lean`, `Calendar.lean`), 74 theorems and no `sorry`. `make lean`
  builds it and checks the proofs.
- **Generated Python:** `scripts/gen_fsm.py` writes
  `apps/platform/api/platform_api/services/seia_fsm_gen.py` (`make gen-fsm`). The fallback's
  hand-written `seia_fsm.py` was never needed.
- **Drift check:** `make check-fsm-drift`, and the CI job `lean` in `.github/workflows/ci.yml`.
  AGENTS.md hard rule 5 lists `seia_fsm_gen.py`.
- **TLA+ and replay:** `specs/seia_procedure/` with a planted-bug config; `make tla-behaviours`
  writes the TLC behaviours that `tests/kernel/test_tla_behaviours.py` replays against the
  generated Python.
- **Enforced by:** the CI jobs `lean`, `tla` and `python` (the replay and kernel tests).
