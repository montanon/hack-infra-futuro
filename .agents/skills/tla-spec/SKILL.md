---
name: tla-spec
description: Model a concurrency, retry or duplication-sensitive flow (payments, webhooks, queues, multi-agent hand-offs) in TLA+ and check it with TLC, including a planted-bug variant. Use when a flow must happen exactly once, when two workers can touch the same state, or when asked to "verify", "model" or "prove" a protocol.
---

# Model a flow in TLA+

Worth it when a bug would come from an **interleaving**: a retry after a timeout, a webhook
delivered twice, two workers on one job, an agent and a human acting on the same record.
Not worth it for CRUD. Proofs in Lean are used only for the SEIA workflow kernel (ADR-0018);
there, the TLA+ spec checks the parallel protocol and its traces replay against the Python
generated from Lean.

## Steps

1. **State the promise** in one sentence: "an order is fulfilled at most once, and
   eventually". That becomes an invariant (safety) and a property (liveness).
2. **List the actors and the steps** each takes, at the granularity where the real code can
   be interrupted: every database round-trip or network call is its own step.
3. **Copy the shape** of [the example](../../../specs/webhook_idempotency/WebhookIdempotency.tla):
   `CONSTANTS` for actors and bounds, `VARIABLES`, `Init`, one action per step, `Next`,
   `Spec` with weak fairness, `TypeOK`, the invariant, the property.
4. **Write two configs**: `<Module>.cfg` with the design you intend to build (must pass) and
   `<Module>_buggy.cfg` with the naive version (must fail). If the buggy one passes, the
   model is too coarse to see the bug: split the steps further.
5. **Run** `make tla`. Small bounds (2-3 actors, 2-3 events) are enough.
6. **Read the counterexample** of the buggy config: it is the exact interleaving to defend
   against. Turn it into a test where you can (two threads, a duplicated webhook) and into a
   database constraint or atomic operation in the code.
7. Add the spec to the table in `specs/README.md` and name the code path it models in the
   module header. Link it from the Linear issue.

## Rules

- A spec that never failed has not been shown to check anything: keep the buggy config.
- Keep the model next to the code's reality; when the code changes the protocol, update the
  spec in the same PR.
