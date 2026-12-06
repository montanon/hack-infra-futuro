# 0024. Treat all project data as public; drop the customer-data ban
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-95
## Context
`AGENTS.md` hard rule 4 banned "secrets, customer data or internal URLs" in the repository, and
ADR-0008 repeats the ban. All the data this project handles comes from public sources (the SEIA
snapshot, SEA and SMA datasets, INE territory). The ban made agents hesitate over public columns
such as `USUARIO` in the SEIA seed (HIF-95) and protected nothing. HIF-69 already removed the
matching personal-data bullet from `AGENTS.md` §7; rule 4 was left for a decision that needs an ADR
(`AGENTS.md` §14).
## Decision
We will treat all project data as public. Hard rule 4 keeps the ban on secrets and internal URLs
and no longer mentions customer data. No column of the SEIA seed is excluded for privacy reasons.
## Alternatives considered
- **Keep the rule and drop `USUARIO` from the seed**: the data is public, so dropping it loses
  provenance and protects no one.
- **Keep the rule and ignore it for public sources**: a rule that is routinely bypassed teaches
  agents to bypass the others.
## Consequences
- Agents may read, commit and print values from the public datasets, including names in them.
- ADR-0008's phrase "no customer data" is removed. ADR-0014 (Proposed) now justifies the SEIA
  documents submodule by size and Git LFS, not by privacy.
- Corpus notes, docstrings and hand-offs that told agents to keep names, e-mails or addresses out
  of fixtures, logs or the repo are removed.
- Secrets stay banned: CI job `gitleaks` and the `.env` read deny are unchanged.
