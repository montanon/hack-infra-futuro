# One entry point for every gate. CI runs the same targets, so "green locally" means green in CI.
.DEFAULT_GOAL := help
SHELL := /bin/bash
PLATFORM_WEB := cd apps/platform/web &&
WEB_PKG := cd packages/web &&
TEST_DB := DB_NAME=hif_test
# The private submodule; point it at an empty dir to try the public demo (make demo-up SEIA_DATA=/tmp/none).
SEIA_DATA ?= data/seia
# Empty on a public clone: the demo targets then seed from the corpus alone (J-03).
HAS_SEIA := $(and $(wildcard $(SEIA_DATA)/geodata/layers/ine/ine-comunas-2024.geojson),$(wildcard $(SEIA_DATA)/manifests))
PUBLIC_FLAG := $(if $(HAS_SEIA),,--public)

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

setup: ## Install Python + web deps (one npm workspace, ADR-0021) and the git hooks
	uv sync
	npm ci
	git config core.hooksPath .githooks
	uv run python -m scripts.link_agents
	@test -f .env || cp .env.sample .env

link-agents: ## (Re)create the .claude/ and .kiro/ links into .agents/ (junctions on Windows)
	uv run python -m scripts.link_agents

sync-agents: ## Regenerate Kiro's subagents and Devin's rules from .agents/
	uv run python -m scripts.sync_agents
	uv run python -m scripts.sync_devin_rules

db: ## Start only the database (Compose)
	docker compose up -d --wait db

up: ## Build and start the whole stack (Compose): db, platform API, platform web
	docker compose up -d --build --wait

down: ## Stop the stack (Compose); the database volume is kept
	docker compose down

migrate: ## Apply migrations to the dev database
	uv run alembic upgrade head

import-seed: ## Load the territory (needs the private data/seia submodule), the comuna aliases, the SEIA snapshot and the seed expediente's documents into the dev database
	uv run python -m hif_db.importers territory $(SEIA_DATA)/geodata/layers/ine/ine-comunas-2024.geojson
	uv run python -m hif_db.importers comuna-alias data/seed/territory/comuna_aliases.csv
	uv run python -m hif_db.importers seia-snapshot data/seed/seia/proyectos_seia.csv
	uv run python -m hif_db.importers seia-document-types data/seed/reference/document_types.csv
	uv run python -m hif_db.importers seia-organizations data/seed/reference/organizations.csv
	uv run python -m hif_db.importers seia-expediente data/seed/seia/expedientes/expediente_2147933035_documentos.csv

seed-kimal: ## Replay the Kimal - Lo Aguirre case into the dev database through the kernel (after import-seed; needs data/seia)
	uv run python -m scripts.seia_replay.seed --data $(SEIA_DATA)

import-cases: ## Open an imported case for every SEIA expediente in a kernel end state (after import-seed; idempotent)
	uv run python -m scripts.seia_replay.import_cases

seed-demos: ## Seed every demo (Kimal, Cerrillos, ST5, EDCSCL11): replay, gold, PAC windows, simulation (after import-seed; needs data/seia)
	uv run python -m scripts.seia_replay.demos --data $(SEIA_DATA)

seed-demo: ## Seed one demo: make seed-demo CASE=kimal|cerrillos|st5|edcscl11
	@test -n "$(CASE)" || { echo "usage: make seed-demo CASE=kimal|cerrillos|st5|edcscl11"; exit 2; }
	uv run python -m scripts.seia_replay.demos --data $(SEIA_DATA) $(PUBLIC_FLAG) $(CASE)

demo-reset: ## Open a fresh simulation for every demo, or for CASE=<slug>; old cases keep their history (public demos on a public clone)
	uv run python -m scripts.seia_replay.demos --data $(SEIA_DATA) --reset $(PUBLIC_FLAG) $(CASE)

demo-live: ## Play a real expediente live onto a new simulation, with its PDFs: make demo-live CASE=kimal [PACE=2] [UNTIL=YYYY-MM-DD] [LIVE_CASE=N to continue] (local, needs data/seia)
	@test -n "$(CASE)" || { echo "usage: make demo-live CASE=kimal|cerrillos|st5|edcscl11 [PACE=2] [UNTIL=YYYY-MM-DD] [LIVE_CASE=N]"; exit 2; }
	uv run python -m scripts.seia_replay.live --data $(SEIA_DATA) --pace $(or $(PACE),2) $(if $(UNTIL),--until $(UNTIL)) $(if $(LIVE_CASE),--case $(LIVE_CASE)) $(CASE)

demo-up: ## Build the demo database from scratch, in order, then check its counts (idempotent). Without the private data/seia submodule (a public clone), builds the public demo instead
ifeq ($(HAS_SEIA),)
	@echo "demo-up: $(SEIA_DATA) is missing (a private submodule); building the PUBLIC demo from data/seed and the corpus"
	$(MAKE) demo-up-public
else
	$(MAKE) demo-up-private
endif

demo-up-private: ## demo-up with the private data/seia submodule: the full replay of every demo
	$(MAKE) object-store-check
	$(MAKE) migrate
	$(MAKE) import-seed
	$(MAKE) import-cases
	$(MAKE) seed-demos
	$(MAKE) demo-check

demo-up-public: ## demo-up from a public clone (J-03): no territory, Kimal and ST5 from the corpus alone, then the public check
	$(MAKE) object-store-check
	$(MAKE) migrate
	$(MAKE) import-seed-public
	$(MAKE) import-cases
	uv run python -m scripts.seia_replay.demos --public
	$(MAKE) demo-check PUBLIC_FLAG=--public

import-seed-public: ## import-seed without the private territory layer: the map draws its points, no comuna outlines and no offshore check
	@echo "import-seed-public: NOTE: skipping the comuna territory layer (private data/seia): the map has no comuna outlines, no comuna matching and no offshore check"
	uv run python -m hif_db.importers comuna-alias data/seed/territory/comuna_aliases.csv
	uv run python -m hif_db.importers seia-snapshot data/seed/seia/proyectos_seia.csv
	uv run python -m hif_db.importers seia-document-types data/seed/reference/document_types.csv
	uv run python -m hif_db.importers seia-organizations data/seed/reference/organizations.csv
	uv run python -m hif_db.importers seia-expediente data/seed/seia/expedientes/expediente_2147933035_documentos.csv

object-store-check: ## Fail unless the titular's uploads have a real object store (s3-compatible RustFS from compose; HIF-104)
	uv run python -m scripts.object_store_check

demo-check: ## Print the demo database's counts and fail loudly if any is wrong (the last step of demo-up)
	uv run python -m scripts.demo_check $(PUBLIC_FLAG)

dev-platform-api: ## Run the platform API with reload on :8000, as the dev user unless PLATFORM_AUTH_MODE is set (ADR-0029)
	PLATFORM_AUTH_MODE=$${PLATFORM_AUTH_MODE:-dev} uv run uvicorn platform_api.main:app --reload --port 8000


dev-platform-web: ## Run the platform web app on :5173 (proxies /api to :8000)
	$(PLATFORM_WEB) npm run dev


fmt: ## Format and auto-fix everything
	uv run ruff format .
	uv run ruff check . --fix
	$(WEB_PKG) npx prettier --write . && npx eslint . --fix
	$(PLATFORM_WEB) npx prettier --write . && npx eslint . --fix

lint: ## Lint + types, backend and web
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run lint-imports
	$(WEB_PKG) npm run -s lint && npm run -s format:check && npm run -s typecheck
	$(PLATFORM_WEB) npm run -s lint && npm run -s format:check && npm run -s typecheck

test: ## All tests, backend and web (pytest-xdist: one database per worker, tests/conftest.py)
	uv run pytest -n auto
	$(WEB_PKG) npm test
	$(PLATFORM_WEB) npm test

gen-api: ## Regenerate the platform's web/openapi.json and frontend API types from its backend
	uv run python -m scripts.export_openapi
	$(PLATFORM_WEB) npm run -s gen:api

map-data: ## Rebuild packages/map-data from the SEIA pipeline (skips cleanly without data, ADR-0014)
	uv run python -m scripts.build_map_dataset

map-data-enrich: ## Merge kernel-only projects into the committed map dataset (fallback without the pipeline, HIF-167)
	uv run python -m scripts.enrich_map_dataset_kernel

check-map-data: ## Fail if the committed map dataset drifted from the code that writes/reads it
	uv run python -m scripts.checks.map_data_check

expediente-pack: ## Rebuild packages/similares artifacts from the private corpus (skips cleanly without data, ADR-0014)
	uv run python -m scripts.build_expediente_pack

check-expediente-data: ## Fail if the committed expediente artifacts drifted from the contract
	uv run python -m scripts.checks.expediente_data_check

check-api-drift: gen-api ## Fail if the committed frontend types do not match the backend
	git diff --exit-code -- apps/platform/web/openapi.json apps/platform/web/src/api/schema.gen.ts

check-migrations: ## One Alembic head, upgrade/downgrade round-trip, and models match the migrations (on hif_test)
	uv run python scripts/checks/alembic_single_head.py
	$(TEST_DB) uv run alembic upgrade head
	$(TEST_DB) uv run alembic downgrade base
	$(TEST_DB) uv run alembic upgrade head
	$(TEST_DB) uv run alembic check

migration: ## New autogenerated migration: make migration m="add items.price"
	uv run alembic revision --autogenerate -m "$(m)"

adr-index: ## Regenerate the ADR index in docs/adr/README.md
	uv run python scripts/checks/adr_index.py --write

contracts: ## ADRs, skills, agents, corpora, migrations, API types, swarm guards
	uv run python scripts/checks/adr_index.py
	uv run python scripts/checks/skills_check.py
	uv run python -m scripts.sync_agents --check
	uv run python -m scripts.sync_devin_rules --check
	uv run python scripts/checks/megafile_check.py
	uv run python scripts/checks/decision_refs_check.py
	uv run python scripts/checks/field_guide_check.py
	uv run python scripts/checks/corpus_check.py
	uv run python -m scripts.checks.map_data_check
	uv run python -m scripts.checks.expediente_data_check
	$(MAKE) -s check-migrations check-api-drift

who: ## Who is working on what: open PRs grouped by person (ADR-0015)
	python3 .agents/hooks/team_activity.py

sync-status: ## Which of your branches fell behind dev or your personal branch, and the fix (ADR-0013)
	python3 .agents/hooks/sync_nudge.py

red-first: ## Prove this branch's new tests fail on the code before the fix
	@person=$$(git config hif.person) || { echo "set your branch first: git config hif.person <ricky|seba|alonso|trini>"; exit 2; }; \
	uv run python -m scripts.checks.red_first --base origin/$$person

lean: ## Build the Lean SEIA kernel and check its proofs (ADR-0018; needs elan)
	cd formal/lean && lake build

gen-fsm: lean ## Regenerate apps/platform/api/platform_api/services/seia_fsm_gen.py from the Lean table
	uv run python -m scripts.gen_fsm

check-fsm-drift: gen-fsm ## Fail if the committed kernel does not match the Lean table
	git diff --exit-code -- apps/platform/api/platform_api/services/seia_fsm_gen.py

tla: ## Model-check every TLA+ spec (TLC in Docker; TLA_DOCKER=0 uses local Java)
	TLA_DOCKER=$${TLA_DOCKER:-1} scripts/checks/tla_check.sh

tla-behaviours: ## Regenerate the TLC behaviours of specs/seia_procedure that the kernel replay test reads (Docker; HIF-21)
	uv run python -m scripts.tla_replay.simulate

secrets: ## Scan git history and the working tree for secrets
	gitleaks git --redact --no-banner .
	gitleaks dir --redact --no-banner .

check: lint test contracts ## Everything CI runs, except red-first and tla

# Runs on the pre-push hook (.githooks/pre-push). Same coverage as `make check`'s pytest run —
# xdist parallelises it against one database per worker — but -x stops at the first failure and
# web tests are skipped (CI runs them on every PR). mypy and the two web lint+typecheck jobs run in
# the background while pytest occupies the cores; each job's output prints after pytest, labelled,
# and a failure in any job fails the target. The hook stamps the tree it passed, so re-pushing an
# already-green tree (merge syncs, retries) skips the whole loop.
check-fast: ## Quick pre-push loop
	uv run ruff check .
	@logs=$$(mktemp -d); trap 'rm -rf "$$logs"' EXIT; \
	uv run mypy >"$$logs/mypy.log" 2>&1 & mypy_pid=$$!; \
	( $(WEB_PKG) npm run -s lint && npm run -s typecheck ) >"$$logs/web.log" 2>&1 & web_pid=$$!; \
	( $(PLATFORM_WEB) npm run -s lint && npm run -s typecheck ) >"$$logs/platform.log" 2>&1 & platform_pid=$$!; \
	uv run pytest -x -q -n auto; status=$$?; \
	for job in mypy:$$mypy_pid web:$$web_pid platform:$$platform_pid; do \
		name=$${job%%:*}; pid=$${job##*:}; \
		wait "$$pid" || status=1; \
		if [ -s "$$logs/$$name.log" ]; then echo "--- $$name ---"; cat "$$logs/$$name.log"; fi; \
	done; \
	exit $$status

.PHONY: demo-live who sync-status help setup link-agents sync-agents db up down migrate import-seed seed-kimal import-cases dev-platform-api dev-platform-web fmt lint test gen-api check-api-drift map-data map-data-enrich check-map-data check-migrations migration adr-index lean gen-fsm check-fsm-drift contracts red-first tla tla-behaviours secrets check check-fast expediente-pack check-expediente-data demo-up demo-up-private demo-up-public import-seed-public demo-check seed-demos seed-demo demo-reset object-store-check
