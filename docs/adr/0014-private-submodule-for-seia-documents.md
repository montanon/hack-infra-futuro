# 0014. Keep raw SEIA documents in a private submodule
- Status: Proposed
- Date: 2026-12-05
- Linear: none yet (benchmark-cases work, session "sea-benchmark")

## Context
Our benchmark is three real e-SEIA expedientes (`.agents/skills/corpus/seia/benchmark-cases.md`).
Their documents name citizens who asked for participation, officials and proponents' staff,
with e-mails and phone numbers. This repository is public under MIT, and AGENTS.md (hard rule 4,
§7) keeps personal data out of it. Teammates still need the same files to build and evaluate.

## Decision
We will keep the raw documents, their full manifests and the fetch script in the private
repository `montanon/seia-benchmark-data`, mounted here as the submodule `data/seia`. Only
people with access to that repository get its contents (`git submodule update --init data/seia`).
This repository holds the submodule pointer and the redacted case write-up, nothing more.
Large binaries in the private repo go through Git LFS.

## Alternatives considered
- **Commit the documents here**: publishes personal data; history cannot be cleaned reliably.
- **Linear attachments**: private, but unversioned and hard to process in bulk.
- **Manifest and fetch script only**: reproducible, but e-SEIA refuses scripted clients
  (HTTP 500, a JavaScript challenge), so teammates could not rebuild the files.

## Consequences
- The private repo's name and commit are public; its contents are not.
- CI never needs the submodule: `actions/checkout` does not fetch submodules by default. A
  job that later needs the data must use a token scoped to that repository.
- Access is managed per person on the private repo; keep it private.
- Whoever updates the data commits in `data/seia`, pushes there, then commits the new
  pointer here.
- **Working without access**: `make setup` does not initialise the submodule, and
  `git submodule update --init` (or `git clone --recurse-submodules`) fails with an auth error
  for anyone without access to the private repo; the rest of the repository works without it.
  Code, tests and agents must treat an empty `data/seia` as "data not available" and skip,
  never fail. Linters and repo tests exclude `data/` (`pyproject.toml`, `tests/repo`).
- e-SEIA serves most files only to browsers; the private repo's `scripts/manual.py` organises
  downloading them by hand. We do not disguise scripts as browsers.
