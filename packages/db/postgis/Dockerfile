# PostgreSQL 18 + PostGIS for both architectures. The official postgis/postgis:18-* images are amd64 only
# (checked 2026-12-06), which forced emulation on Apple Silicon and rules out Graviton on ECS (ADR-0017).
# Debian's postgres image already carries the PGDG apt repository, which ships postgis for arm64 and amd64.
FROM postgres:18-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-18-postgis-3 postgresql-18-postgis-3-scripts \
    && rm -rf /var/lib/apt/lists/*
# Same job as the official image's init script: PostGIS in template1 (every new database gets it) and in
# POSTGRES_DB. Runs once, on an empty data directory.
COPY 10-postgis.sh /docker-entrypoint-initdb.d/10-postgis.sh
