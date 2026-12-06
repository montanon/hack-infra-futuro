# 0008. Publish the repository under MIT, with no secrets in it
- Status: Accepted
- Date: 2026-11-29

## Context
The repository is shared widely and may be public. Any file in it may be read by anyone.

## Decision
We will license the code under MIT and treat every commit as public: no credentials, no
internal URLs (ADR-0024 dropped the customer-data ban: all project data is public). Secrets live in `.env` (git-ignored, `.env.example`
committed) or in the CI secret store.

## Alternatives considered
- **Private repository with a restrictive license**: limits who can use the code and forbids
  nothing that a leak would not already expose.

## Consequences
CI job `gitleaks` scans every push. `.claude/settings.json` denies agents read access to
`.env` files.
