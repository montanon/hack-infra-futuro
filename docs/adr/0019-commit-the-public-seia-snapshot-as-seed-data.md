# 0019. Commit the public SEIA snapshot as seed data in this repository
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-26
- Accepted 2026-12-06 (HIF-186): implemented in `data/seed/seia/`, documented in `docs/data/seia-seed.md`, checked by `tests/seed/test_seia_seed.py`.
## Context
Both apps need the national SEIA project inventory (30,002 projects), one project's real polygons,
the ArcGIS layer catalog and one expedition's timeline to build against. The files total about 75 MB
(largest: `proyectos_seia.geojson`, 34 MB). They come from the SEA's public ArcGIS service, snapshot
2026-12-02.

ADR-0014 keeps raw SEIA *documents* in a separate data repository because they are large. The
inventory is smaller: public registry rows, with the project owner and the SEA usernames that appear
to have edited points. The corpus (`geodata/README.md`) advises keeping
large geodata out of this public repository and in the private submodule; that advice was written
for the 2 GB geodata download, not for this snapshot.

Repository facts: the repository is public under MIT (ADR-0008). GitHub rejects a single file
above 100 MB and warns above 50 MB; no seed file is near either. CI does not fetch submodules
(ADR-0014), so data in the private submodule is absent from CI and from anyone without access.
## Decision
We will commit the snapshot unchanged under `data/seed/seia/`, with a `manifest.json` of SHA-256 and
record counts, and document it in `docs/data/seia-seed.md`. The seed is the single source for loading
the database; no second copy is made. We keep `TITULAR` and `USUARIO` as published.

Files in this directory change only by replacing the whole snapshot in one pull request.
## Alternatives considered
- **Private submodule `data/seia`**: keeps history small, but CI and every teammate without access
  have no seed, and tests could not check it. The team needs the seed to run anywhere.
- **Git LFS**: the repository has no LFS setup; adds a quota and a dependency for 75 MB.
- **A sample of the inventory**: smaller history, but the team asked for all the data, and a sample
  makes counts and joins untestable against the real inventory.
- **A download script, nothing committed**: the SEA endpoints have no stable contract and refuse
  some clients, so the demo would depend on a live government server.
## Consequences
- The repository grows by about 75 MB, and history keeps it even if the files are deleted later.
  Each refresh adds another copy of the changed files: refresh rarely, and only through one PR.
- The seed is available to CI, to every clone and to the loader that HIF-27 enables.
- `TITULAR` and `USUARIO` are published in the repository. No column is excluded: all project
  data is public (ADR-0024), so neither needs to be dropped or purged from history.
- Enforced by `tests/seed/test_seia_seed.py` (counts, joins, checksums, no token or local path in
  the seed) and `uv run python -m scripts.seia_seed_manifest --check`.
