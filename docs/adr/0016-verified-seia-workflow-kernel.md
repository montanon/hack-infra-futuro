# 0016. Run every SEIA case through one Lean-verified state machine, with the Python generated from Lean
- Status: Accepted
- Date: 2026-12-05
- Linear: HIF-5 (project P-HIF-8, milestone "Verified workflow kernel")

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
target, legal source). Lean proves the kernel's properties over that table: every non-terminal
state has a legal next step; no RCA without an ICE; the clock is stopped during an Adenda; a
deemed grant needs the denuncia and 5 días; only the listed actor fires each event; días hábiles
arithmetic is monotone and skips holidays.

A Lean program emits the Python machine, `app/services/seia_fsm_gen.py`, from the same table.
It is committed and never edited by hand; CI regenerates it and fails on any diff, as with the
API types (ADR-0004). The application changes a case's state **only** through this machine; a
transition it rejects is returned with its legal reason (HTTP 409 at the API).

TLA+ (`specs/seia_procedure/`, ADR-0007) models the parallel protocol with a planted-bug config.
TLC traces are replayed against the generated Python, so the three agree.

Transitions that rest on a fact the corpus marks *inferred* carry that tag; no proof depends on
them. **Fallback:** if the first spike (one state, one event, Lean → Python, checked in CI) is
not green within 2 hours, Lean stays the specification and the Python is written by hand and
conformance-tested against Lean's table; that switch is recorded by superseding this ADR.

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
- Harder: a rule change needs the Lean edit, the proofs, `make` regeneration and the TLA+ check;
  the team must read some Lean. Lean runs in Docker, like `make tla`.
- Enforced by: the Lean build and proofs in CI, the drift check on `seia_fsm_gen.py`, the TLA+
  job, and the trace-replay tests. Until those land, review enforces it (`REVIEW.md`).
