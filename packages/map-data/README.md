# packages/map-data

The map's project dataset, **generated** by `make map-data` (which runs
`scripts/build_map_dataset.py`) from the team's private SEIA data pipeline (`data/seia`,
ADR-0014) and committed so the app and CI work without access to that pipeline.

- `projects.json` — one row per project: id, name, position, instrument, status, comuna,
  sector, filing year, and `location_suspect`. Unknowns are `null`, never invented. The column
  order is fixed, and `make check-map-data` fails if the artefact and the code that writes it
  drift apart. The platform's map no longer reads this file: it reads the projects API (HIF-131).
- `location_suspect` is `true` when the coordinate could not be reconciled with Chile's
  territory plus a 100 km marine buffer (the SEA's "validated" export ships some continental
  projects in the open Pacific — HIF-70). The row stays, coordinates unmodified; the map does
  not draw it and the UI discloses the count.
- `manifest.json` — provenance: every source file, its publisher, its licence, the capture
  date, the scope and the counts (including the `location_suspect` count).

## Licence: this data is NOT under the repository's MIT licence

The repository's `LICENSE` covers its code, not this data. Per `geodata/SOURCES.md` in the
pipeline repository: the SEA layers state **no licence**, and the SMA enrichment is labelled
**cc-nc** (non-commercial) on datos.gob.cl. The dataset is committed because the hackathon
demo needs it and the underlying numbers are public government data, but reusing it —
commercially or otherwise — is governed by those sources' terms, not by MIT. Every use in the
app carries the publishers' attribution (see `manifest.json`).

## Regenerating

```bash
SEIA_DATA_DIR=/path/to/seia-benchmark-data make map-data
```

Without the data the build prints a message and exits 0 without writing anything — that is
the expected outcome in CI and for anyone without access, not an error (ADR-0014).
