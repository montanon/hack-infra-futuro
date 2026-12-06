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
| `seia_procedure/` (planned, ADR-0016) | The SEIA's parallel steps and overlapping appeals reach only legal states; traces replay against the Python generated from Lean | to be defined |
| `webhook_idempotency/` | A duplicated or concurrent payment webhook fulfils an order once | `FulfilledAtMostOnce`, `EventuallyFulfilled` |
