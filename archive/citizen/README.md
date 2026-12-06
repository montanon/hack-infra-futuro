# Parked citizen app
The citizen API, web, Dockerfiles and tests from ADR-0016. They are parked here, outside the uv workspace, Compose, CI, the images and Terraform (ADR-0022). Nothing in this folder runs or is checked.
The Dockerfiles keep their `apps/citizen/...` paths so a restore is three moves:
`git mv archive/citizen/api apps/citizen/api`, `git mv archive/citizen/web apps/citizen/web`, `git mv archive/citizen/tests tests/citizen`.
Then re-add it where `git show d89b73f` shows it (uv workspace in `pyproject.toml`, Compose, `Makefile`, CI, `scripts/deploy.sh`, the Terraform `apps` entry), run `uv lock` and `make gen-api`.
