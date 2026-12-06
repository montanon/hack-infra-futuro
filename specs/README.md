# Specs (TLA+)

Small models of the flows where order and duplication matter: payments, webhooks, retries,
queues, anything two workers can touch at once. See ADR 0007 for when to write one.

Each spec folder holds the module and one or more TLC configs:

- `Name.cfg` must **pass** (no invariant or property violated).
- `Name_buggy.cfg` must **fail with a counterexample**: a known-bad variant that shows the
  model catches the bug it guards against. A model that cannot find a planted bug proves
  little about the real one.

Run them all with `make tla` (TLC in Docker, no local Java needed) or
`scripts/checks/tla_check.sh` with Java 11+ installed. CI runs them when `specs/` changes.

| Spec | Guards | Invariants |
|---|---|---|
| `seia_procedure/` (ADR-0018) | The SEIA's parallel steps (two agencies, PAC, PCPI, one Adenda round, a new participation round) and overlapping appeals and court proceedings reach only legal states, in the kernel's names so traces can replay against the Python generated from Lean. Buggy: the ICE is issued while a report is past its deadline, without the deemed-report rule | `NoRcaWithoutIce`, `ClockStoppedDuringAdenda`, `AtMostOneFinalRca`, `IceOnlyOnSettledReports`, `EveryCaseEnds` |
| `webhook_idempotency/` | A duplicated or concurrent payment webhook fulfils an order once | `FulfilledAtMostOnce`, `EventuallyFulfilled` |
