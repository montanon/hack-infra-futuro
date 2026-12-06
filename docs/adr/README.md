# Architecture Decision Records

<!-- adr-index:start -->
| ADR | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-python-toolchain.md) | Use uv, ruff and strict mypy for Python | Accepted |
| [0003](0003-backend-layers.md) | Layer the backend as api, services, db | Accepted |
| [0004](0004-generated-api-types.md) | Generate the frontend's API types from the backend's OpenAPI schema | Accepted |
| [0005](0005-red-first-fixes.md) | Prove every fix with a test that failed first | Accepted |
| [0006](0006-linear-as-work-tracker.md) | Track work in Linear: projects for epics, issues for tasks | Accepted |
| [0007](0007-tla-for-protocols.md) | Model concurrency and retry protocols in TLA+, when they carry risk | Accepted |
| [0008](0008-public-mit-repository.md) | Publish the repository under MIT, with no secrets in it | Accepted |
| [0009](0009-multi-agent-roles-and-models.md) | Build issues with a planner, workers and review lenses, one model per role | Accepted |
| [0010](0010-swarm-delivers-a-stack.md) | Deliver a swarm issue as a stack of pull requests, one layer per task | Accepted |
| [0011](0011-dev-integration-main-release.md) | Integrate in `dev`; release to `main` only through a `dev → main` pull request | Accepted |
| [0012](0012-review-lens-on-every-change.md) | Run an independent review lens on every change, not only swarm issues | Accepted |
| [0013](0013-personal-branches-feed-dev.md) | Give each person a branch of their own; it feeds `dev` through a release PR | Accepted |
| [0014](0014-private-submodule-for-seia-documents.md) | Keep raw SEIA documents in a private submodule | Accepted |
| [0015](0015-work-in-the-open.md) | Work in the open: every agent announces its work as a draft PR and on its Linear issue | Accepted |
| [0016](0016-two-apps-share-one-postgis-database.md) | Run two apps on one shared PostgreSQL 18 + PostGIS database | Superseded by 0022 |
| [0017](0017-host-on-ecs-fargate-with-postgres-on-efs.md) | Host the apps on ECS Fargate with PostgreSQL on EFS | Accepted |
| [0018](0018-verified-seia-workflow-kernel.md) | Run every SEIA case through one Lean-verified state machine, with the Python generated from Lean | Accepted |
| [0019](0019-commit-the-public-seia-snapshot-as-seed-data.md) | Commit the public SEIA snapshot as seed data in this repository | Accepted |
| [0020](0020-shared-data-model-sqlmodel-repositories.md) | Model the platform's data as SQLModel tables per scope, behind repositories and one sync DatabaseService | Accepted |
| [0021](0021-shared-frontend-foundation.md) | Share one frontend foundation between the web apps, and keep each app's src/ in levels | Accepted |
| [0022](0022-run-only-the-platform-app-park-citizen.md) | Run only the platform app; park the citizen app in archive/citizen | Accepted |
| [0023](0023-similarity-criterion-deterministic-scoring.md) | Score similarity deterministically over the shared kernel's expediente columns | Accepted |
| [0024](0024-all-project-data-is-public.md) | Treat all project data as public; drop the customer-data ban | Accepted |
| [0025](0025-expediente-artifacts-committed-not-mined-at-runtime.md) | Commit mined expediente artifacts; never parse PDFs at runtime | Accepted |
| [0026](0026-pydantic-ai-agents-on-velum-inkling.md) | Build agents with Pydantic AI, on Velum's Inkling through one model layer | Accepted |
| [0027](0027-document-bytes-in-object-storage.md) | Keep document bytes in content-addressed S3 storage and their text in Postgres | Accepted |
| [0028](0028-notifications-outbox-in-the-step-transaction.md) | Write notifications in the case step's transaction and deliver them from a Postgres outbox | Accepted |
| [0029](0029-authenticate-with-a-cognito-user-pool.md) | Authenticate people with an Amazon Cognito user pool; the API checks access tokens | Accepted |
| [0030](0030-number-not-used.md) | Number not used | Rejected |
| [0031](0031-legal-clock.md) | Count SEIA plazos on a Lean holiday calendar kept as sourced data, with an explicit stop-and-resume clock | Accepted |
| [0032](0032-parse-documents-with-docling-in-a-standalone-service.md) | Parse documents with docling, in a standalone service with its own lock and image | Accepted |
| [0033](0033-kernel-applies-the-law-in-force-on-each-acts-date.md) | Apply the law in force on each act's date: a regime guard on the kernel rows a reform changed | Accepted |
| [0034](0034-docparse-unpacks-archives-into-content-addressed-members.md) | Unpack archives in docparse into content-addressed members, each parsed on its own | Accepted |
| [0035](0035-agents-call-models-through-the-responses-api.md) | Call models through the Responses API, with GPT-6 Luna beside Velum's Inkling | Accepted |
| [0036](0036-on-demand-expediente-fetch-worker.md) | Fetch an expediente's document index on demand with a separate browser worker | Accepted |
| [0037](0037-guard-facts-are-declared-or-found-on-the-record.md) | Record the guard facts the server cannot derive as declarations or findings, by actor, with a source | Accepted |
| [0038](0038-guard-the-seia-fetcher-against-deletion.md) | Guard the seia-fetcher worker against deletion from outside the stack | Accepted |
<!-- adr-index:end -->

**0030 does not exist.** ADR numbers are claimed in Linear HIF-125; on 2026-12-06 two sessions
claimed numbers at the same time, 0030 was left unassigned, and later ADRs went on from 0031
(HIF-186). No ADR was withdrawn.

Partial overrides: **0018** lifts 0007's "Lean proofs are out of scope" for the SEIA workflow
kernel only; the rest of 0007 stands.
**0022** supersedes 0016 (one app, the citizen app parked) and overrides 0017's per-app hosts: only the
platform host exists.
**0024** drops the customer-data ban from ADR-0008 (secrets and internal URLs stay banned) and from hard rule 4.
