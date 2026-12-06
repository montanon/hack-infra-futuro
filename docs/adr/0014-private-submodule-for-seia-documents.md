# 0014. Keep raw SEIA documents in a private submodule
- Status: Accepted
- Date: 2026-12-05
- Linear: none yet (benchmark-cases work, session "sea-benchmark")

- Accepted 2026-12-06 (HIF-186): implemented in `.gitmodules` (`data/seia`); `make import-seed` and `make demo-up` read it.
## Context
Our benchmark is three real e-SEIA expedientes (`.agents/skills/corpus/seia/benchmark-cases.md`).
Their documents are public, but they are large (about 1.1 GB of annexes alone), need Git LFS, and
e-SEIA serves most of them only to browsers. Teammates still need the same files to build and
evaluate. All project data is public (ADR-0024), so privacy is not a reason to keep them out.

## Decision
We will keep the raw documents, their full manifests and the fetch script in the separate
repository `montanon/seia-benchmark-data`, mounted here as the submodule `data/seia`. Only
people with access to that repository get its contents (`git submodule update --init data/seia`).
This repository holds the submodule pointer and the case write-up, nothing more.
Large binaries in the private repo go through Git LFS.

## Alternatives considered
- **Commit the documents here**: adds gigabytes of binaries to this repository's history, past the LFS quota.
- **Linear attachments**: private, but unversioned and hard to process in bulk.
- **Manifest and fetch script only**: reproducible, but e-SEIA refuses scripted clients
  (HTTP 500, a JavaScript challenge), so teammates could not rebuild the files.

## Consequences
- The data repo's name and commit are public; its contents are shared per person.
- CI never needs the submodule: `actions/checkout` does not fetch submodules by default. A
  job that later needs the data must use a token scoped to that repository.
- Access is managed per person on the data repo.
- Whoever updates the data commits in `data/seia`, pushes there, then commits the new
  pointer here.
- **Working without access**: `make setup` does not initialise the submodule, and
  `git submodule update --init` (or `git clone --recurse-submodules`) fails with an auth error
  for anyone without access to the private repo; the rest of the repository works without it.
  Code, tests and agents must treat an empty `data/seia` as "data not available" and skip,
  never fail. Linters and repo tests exclude `data/` (`pyproject.toml`, `tests/repo`).
- e-SEIA serves most files only to browsers; the private repo's `scripts/manual.py` organises
  downloading them by hand. We do not disguise scripts as browsers.
