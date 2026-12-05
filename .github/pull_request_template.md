Fixes TEAM-

## What

## Why

## How it was verified
- [ ] `make check` green
- [ ] API changed → `make gen-api` and the regenerated types are committed
- [ ] Model changed → migration added, `make check-migrations` green
- [ ] Hard-to-reverse decision → ADR in `docs/adr/`

## Red-first evidence (bug fixes, `fix/*` branches)
<!-- Paste the failing test output from BEFORE the fix. CI re-checks it. -->
