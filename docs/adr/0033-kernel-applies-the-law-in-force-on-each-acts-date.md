# 0033. Apply the law in force on each act's date: a regime guard on the kernel rows a reform changed
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-120 (project "SEIA Orchestrator", milestone "Verified workflow kernel")

- Accepted 2026-12-06 (HIF-186): implemented in `formal/lean/Seia/Kernel.lean` (`step_needs_one_regime`), `formal/lean/Seia/Proofs.lean` (`regime_rows`), tested by `tests/platform/test_seia_fsm_regime.py`.
## Context
The kernel (ADR-0018) models one legal regime: Ley 19.300, Ley 19.880 and Ley 20.600 as amended
by Ley 21.850, in force 2026-11-01 (`.agents/skills/corpus/seia/reforms.md`). Phase 4 says so:
"Only the current regime is modelled" (`formal/lean/Seia/Phase4.lean`).

The four benchmark cases (`scripts/seia_replay/replay.py`, `CASES`) have their appeals before
2026-11-01: Cerrillos in 2019-2021, Kimal in 2025-2026. The replay (HIF-103) reports their
invalidación and reposición acts as not modelled. Cerrillos's 2020 path was invalidación of its
RCA, then the Tribunal Ambiental. Ley 21.850 closed that path:
- the invalidación period went from two years to one (Ley 19.880 art. 53, amended by Ley 21.850
  art. 4);
- an invalidación decision on an RCA no longer goes to the Tribunal under Ley 20.600 art. 17 N° 8.

The pre-reform rules, read from BCN's dated versions, are in `seia/appeals-and-rca.md`, "Before
Ley 21.850". A kernel of current law alone cannot replay these cases; it can only call their real
acts wrong. Ley 21.850 has no transitional rule for pending cases (`reforms.md`, all 24
transitorios read).

## Decision
We will mark each kernel row that a reform changed with a regime guard: `law_before_21850` or
`law_from_21850`. A row a reform did not change carries no regime guard and holds in both
regimes.

**The regime comes from the act's date.** `regime_fact(day)` is generated from Lean, with
`LAW_21850_IN_FORCE = 2026-11-01`. The replay derives it from each document's date. The app's
case service derives it from the date of the step, next to the case-kind facts `is_dia` /
`is_eia` (HIF-162): the server computes them, never the client.

**`step` refuses an inconsistent regime.** If the facts hold both regime facts, `step` returns
`none` before reading the table, and the Python `Rejection` names the conflict. This is proved in
Lean (`step_needs_one_regime`). If the facts hold neither, unguarded rows still apply. A versioned
row is rejected with its regime guard named as the missing fact, so the error is not silent.

**Determinism.** `table_deterministic` ("each key has at most one row") still holds. No rule the
benchmark needs has a pre-reform twin on the same key: the periods that changed (invalidación from
two years to one, the Tribunal from 30 días to 20) are facts the caller computes, not rows. If a
pair of twins is ever needed, `table_deterministic` becomes `table_deterministic_per_regime`:
- two rows that share a key both carry a regime guard, and the guards are opposite;
- an unguarded row never shares a key with a guarded one.

With `step_needs_one_regime`, at most one row of a key then holds. That change of proof gate rests
on this ADR (AGENTS.md rule 8).

**Liveness is proved per regime.** `inRegime other rows` drops the rows guarded by the other
regime. `liveness_in_each_regime` restates progress, and the reachability of a final decision,
over those rows for each regime.

**Terms already running on 2026-11-01 are not modelled.** The regime picks the rows. Whether a
period has run is a fact the caller computes (`within_*_period`), and the replay asserts it only
where the record shows the agency admitted the act (HIF-158). Whether a two-year invalidación term
that began before 2026-11-01 keeps its length is a question about intertemporal law. Ley 21.850
does not answer it, and the corpus has no source. It stays out until a source is found
(HIF-128 computes periods).

**Inferred rows.** A row whose rule rests on a corpus fact marked `second-hand` or `unverified`
gets `inferred := true`. That includes the art. 17 N° 8 claim against an invalidación decision on
an RCA before the reform.

**Scope.** HIF-120 adds `Seia/Recursos.lean`:
- invalidación and reposición against any act from admission on, shared by both regimes; neither
  moves the case;
- the claim to the Tribunal against an invalidación decision, guarded `law_before_21850` and marked
  `inferred`, only in the states that carry an RCA (HIF-174).

Since a recurso stays open in almost every state, the case inbox does not count one as work waiting
on a party; the case's actions still offer it (`RECURSO_EVENTS`, HIF-174). The benchmark replay does
not judge a reposición filing: its period runs from the notification of the act it challenges, and the
record gives neither that date nor the filer's standing.

It also guards art. 20 g's deemed rejection `law_from_21850`. Other changes in `reforms.md` stay
unguarded until a case meets them; each one needs its own issue.

## Alternatives considered
- **Current law only, and label older acts** "under the law before Ley 21.850": the smallest
  change, and it fits phase 4 as written. sea-flow preferred it (HIF-120 comments). The product
  owner rejected it on 2026-12-06: the benchmark exists to check the kernel against real cases,
  and their appeals ran under the earlier law.
- **One table per regime, with `step` choosing the table by date**: each table is simple, but
  every unchanged row is duplicated and proved twice. A fix to a shared rule could be applied to
  one table and not the other.
- **A regime parameter on `step`**: the inconsistency above could not happen. But it changes the
  signature that the app (HIF-20), the TLC conformance replay (HIF-21), the database trigger
  (HIF-106) and the OpenAPI share. A fact plus `step_needs_one_regime` gives the same guarantee
  without that change.

## Consequences
- Easier: the replay checks real cases against the law they ran under. A future reform is one
  more guard pair, not a new kernel.
- Harder: every caller must pass the regime fact. A recurso can be brought in every state from
  admission on, which adds several hundred self-loop rows to the generated table.
- To watch: unguarded rows claim to hold in both regimes. That claim is only as good as
  `reforms.md`'s list of changes. A lawyer should confirm two points: that the act's date selects
  the regime, and how terms already running are treated.
- Enforced by: `step_needs_one_regime`, `regime_rows`, `table_deterministic` and
  `liveness_in_each_regime` (`make lean`); the drift check of the regenerated Python (`make check-fsm-drift`), a test of `regime_fact` at
  2026-10-31 and 2026-11-01, and the replay's re-pinned real cases.
