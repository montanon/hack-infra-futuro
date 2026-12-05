---
trigger: glob
globs:
  - "app/db/**"
  - "alembic/**"
---
<!-- Generated from .agents/rules/database.md by `make sync-agents`. Edit the source. -->
# Database rules

1. Every model change ships with a migration in the same PR:
   `make migration m="add items.price"`, then read the generated file: autogenerate misses
   renames, server defaults and some constraints.
2. **One head.** If CI's `alembic: expected 1 head` fails after merging `dev`, run
   `uv run alembic merge heads -m "merge heads"`. Never delete or renumber a merged migration.
3. Never edit a migration that is already on `dev` or `main`: write a new one.
4. `downgrade()` reverses `upgrade()`, or raises with a reason when it cannot (data loss).
5. Uniqueness that protects correctness (an idempotency key, one row per external id) is a
   database constraint, not a check in Python: a check-then-insert races (see the TLA+ spec).
6. Repositories (`app/db/repositories.py`) take a `Session` and return ORM objects; they
   never import from `app/api`.
