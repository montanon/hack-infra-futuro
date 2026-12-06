# 0033. Apply the law in force on each act's date: a regime guard on the kernel rows a reform changed
- Status: Proposed
- Date: 2026-12-06
- Linear: HIF-120 (project "SEIA Orchestrator", milestone "Verified workflow kernel")

## Context
The kernel (ADR-0018) models one legal regime: Ley 19.300, Ley 19.880 and Ley 20.600 as amended
by Ley 21.850, in force 2026-11-01 (`.agents/skills/corpus/seia/reforms.md`). Phase 4 says so:
"Only the current regime is modelled" (`formal/lean/Seia/Phase4.lean`).

Every benchmark case ran under the earlier regime. The replay (HIF-103, `scripts/seia_replay/`)
rejects 30 of their acts as "not modelled": Cerrillos 19 and Kimal 9 invalidación and reposición
acts. Cerrillos's 2020 path was invalidación of its RCA, then the Tribunal Ambiental. Ley 21.850
closed that path:
- the invalidación period went from two years to one (Ley 19.880 art. 53, amended by Ley 21.850
  art. 4);
- an invalidación decision on an RCA no longer goes to the Tribunal under Ley 20.600 art. 17 N° 8
  (`appeals-and-rca.md`).

A kernel of current law alone cannot replay these cases; it can only call their real acts wrong.
Ley 21.850 has no transitional rule for pending cases (`reforms.md`), so a case pending on
2026-11-01 meets the old rules before that day and the new ones after it. The regime therefore
depends on the act's date, not on the case's filing date.

## Decision
We will mark each kernel row that a reform changed with a regime guard: `law_before_21850` or
`law_from_21850`. A row a reform did not change carries no regime guard and holds in both
regimes. Every `step` gets exactly one regime fact, computed from the act's date by
`regime_fact(day)` and never supplied by a caller. That function is generated from Lean, with the
in-force date `LAW_21850_IN_FORCE = 2026-11-01`. The replay derives it from the document's date.
The app's case service derives it from the date of the step, the same way it must derive
`is_dia` / `is_eia` from the case's filing event (HIF-162): the server computes both the case-kind
facts and the regime fact.

Two rows may now share a (state, event, actor) key: a pre-reform row and its post-reform twin.
So we replace `table_deterministic` ("each key has at most one row") with
`table_deterministic_per_regime`: two rows that share a key carry opposite regime guards. Given
exactly one regime fact, at most one of them can hold. This changes a proof gate, and this ADR is
its justification (AGENTS.md rule 8).

Rows are versioned only where a case needs them. HIF-120 adds the invalidación and reposición rows
for both regimes, and marks the phase-4 rows that Ley 21.850 replaced as `law_from_21850`.
Pre-reform twins of those rows (art. 20 before its replacement) are added in the same issue when
the replay needs them. Other changes listed in `reforms.md` stay unguarded until a case meets
them; each one needs its own issue.

Lean proves three properties:
- no row carries both regime guards;
- `table_deterministic_per_regime`;
- the progress and reachability theorems hold in each regime.

The pre-reform rows come from BCN's dated versions of the law:
- Ley 19.300 as served for 2020 and 2025: art. 20, a 30-día reclamación, decided in 30 or 60
  días, then 30 días to the Tribunal; art. 24 bis absent;
- Ley 19.880 as served for 2020: art. 53, invalidación within two years, after a hearing;
- Ley 20.600 as served for 2020 and 2025: art. 17 N° 8, a claim against an invalidación decision
  within 30 días.

They are recorded in the corpus with their confidence. Whether art. 17 N° 8 covered an RCA is
case law, not statute: those rows are `inferred`.

## Alternatives considered
- **Current law only, and label older acts** "under the law before Ley 21.850": the smallest
  change, and it fits phase 4 as written (sea-flow preferred it). Rejected by the product owner
  on 2026-12-06: the benchmark exists to check the kernel against real cases, and all four ran
  under the earlier regime.
- **One table per regime, with `step` choosing the table by date**: each table is simple, but
  every unchanged row is duplicated and proved twice. A fix to a shared rule could be applied
  to one table and not the other.
- **A date parameter on `step`**: the most explicit, but it changes the signature that the app
  (HIF-20), the TLC conformance replay (HIF-21), the database trigger (HIF-106) and the OpenAPI
  share. A fact keeps the signature: the regime is one more fact, like `is_dia`.

## Consequences
- Easier: the replay checks real cases against the law they ran under. A future reform is one
  more guard pair, not a new kernel.
- Harder: callers must pass the regime fact. A caller that passes neither fact gets a guard
  rejection from every versioned row; that is loud, not silent. The app's case service must add
  it next to `is_dia` / `is_eia` (see HIF-162).
- To watch: unguarded rows claim to hold in both regimes. That claim is only as good as
  `reforms.md`'s list of changes. A lawyer should confirm that the act's date, not the filing
  date, selects the regime.
- Enforced by: the Lean theorems above (`make lean`), the drift check (`make check-fsm-drift`),
  a Python test of `regime_fact` at the in-force date, and the replay's pinned real-case results.
