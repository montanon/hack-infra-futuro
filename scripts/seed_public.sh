#!/usr/bin/env sh
# Seed the public demo (J-03) into the database the environment points at: the SEIA snapshot the map draws, the
# reference data, the seed expediente, an imported case per closed expediente, the public demos, then their check.
# The same steps as `make demo-up-public`, without make or uv, so it runs inside the platform-api image (HIF-235):
# `scripts/deploy.sh --seed` runs it as a one-off ECS task. Every step is idempotent: running it twice adds nothing.
set -eu
cd "$(dirname "$0")/.."
step() { echo "==> $*"; "$@"; }
step alembic upgrade head
step python -m hif_db.importers comuna-alias data/seed/territory/comuna_aliases.csv
step python -m hif_db.importers seia-snapshot data/seed/seia/proyectos_seia.csv
step python -m hif_db.importers seia-document-types data/seed/reference/document_types.csv
step python -m hif_db.importers seia-organizations data/seed/reference/organizations.csv
step python -m hif_db.importers seia-expediente data/seed/seia/expedientes/expediente_2147933035_documentos.csv
step python -m scripts.seia_replay.import_cases
step python -m scripts.seia_replay.demos --public
step python -m scripts.demo_check --public
