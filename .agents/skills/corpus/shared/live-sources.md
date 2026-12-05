# Live sources
- Sources: the URLs below, each checked on the date given
- Last verified: 2026-12-05
- Confidence: official

The official page behind each topic. Fetch one when a corpus file does not cover what you
need, then fold what you learned back into the file.

## Hackathon

| What | URL | Automated fetch |
|---|---|---|
| Landing page and FAQ (dates, prizes, sponsors, tracks) | https://hackinfrafuturo.cl | Browser only. FAQ answers open one at a time; read them with a small script that clicks each question |
| Opening deck from the kickoff (tracks, prize split, rubric, judging, submission) | https://hackinfrafuturo.cl/welcome | Browser only; one slide per URL hash (`#1` to `#32`): set `location.hash` and read `document.body.innerText` |
| Participant platform (team, track selection, coupons, schedule, rubric, map) | https://platform.hackinfrafuturo.cl | Browser only, **signed in**. Never click "Inscribir a mi equipo" (it locks the team's track) |
| Sponsor deck (schedule, organisers, tiers) | https://hackinfrafuturo.cl/deck | Browser only; one slide at a time (arrow keys), slides 1-9 |
| Application and its conditions | https://hackinfrafuturo.cl/apply | Browser only. Do not accept the conditions on someone's behalf |
| Application edits | https://hackinfrafuturo.cl/postulacion | Browser only |
| Pre-event leaderboard | https://hackinfrafuturo.cl/leaderboard | Browser only |
| Code of conduct | https://indies.la/conducta/ | Yes |
| Earlier landing source (superseded, Nov dates) | https://github.com/indies-cl/infrastructure-hackathon | Yes (`gh api`) |
| Participant notes (second-hand, partly superseded) | https://github.com/domingobarandar-lang/hack-infra-futuro | Yes |

The judging rubric was published at the kickoff (2026-12-05) in the opening deck and on the platform.

## Sponsors

| Sponsor | What | URL | Automated fetch |
|---|---|---|---|
| Payku | Full docs as one Markdown file for AI tools | https://docs.payku.com/ai/payku-docs-es.md | Yes (large: read it in parts) |
| Payku | Chile introduction, per-section pages | https://docs.payku.com/cl/introduction/ | Yes |
| Payku | `Sign` header | https://docs.payku.com/cl/signature/ | Yes |
| Payku | Wallet and payouts | https://docs.payku.com/cl/api/wallet/ | Yes |
| Payku | OpenAPI spec (Chile) | https://docs.payku.com/specs/openapi-cl-es-v1.yaml | Yes |
| Flyra | Docs for LLMs | https://developers.flyra.io/llms.txt | Yes |
| Flyra | MCP setup | https://developers.flyra.io/developers/mcp | Yes |
| Flyra | OpenAPI 3.1 | https://developers.flyra.io/openapi.json | Yes |
| Flyra | Pricing | https://flyra.io/pricing | Not tried |
| Croma | Docs, LLM index | https://docs.usecroma.com/ , https://docs.usecroma.com/llms.txt | Yes (usecroma.com itself returns 404) |
| ElevenLabs | Docs, LLM index | https://elevenlabs.io/docs , https://elevenlabs.io/docs/llms.txt | Yes |
| Firecrawl | Docs, OpenAPI | https://docs.firecrawl.dev , https://docs.firecrawl.dev/api-reference/v2-openapi.json | Yes |
| Organisers and other sponsors | Own sites | see `sponsors/profiles.md` | Mostly yes; Payku, Alianza Emprende and Smart Plus Robotics render only in a browser |

## SEIA

| What | URL | Automated fetch |
|---|---|---|
| Ley 19.300, consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 | Yes (about 214,000 characters: read in parts). The bcn.cl HTML pages are browser only |
| Reglamento DS 40/2012, consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 | Yes (about 476,000 characters) |
| SEA process page and diagrams | https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental | Text yes; diagrams are images (`/sites/default/files/imce/2.2.png`, `3.1.png`, `3.1v2.png`): view them in a browser |
| SEA pages (SEIA, PAC, pertinencia, norms, guides, reports, terms) | https://www.sea.gob.cl/ | Yes |
| SEIA project search | https://seia.sea.gob.cl/busqueda/buscarProyecto.php | Browser only (automated fetches got HTTP 500); results come from a POST form |
| Pertinencias | https://pertinencia.sea.gob.cl/ , https://seia.sea.gob.cl/pertinencia/buscar.php | Not tried |
| SMA and SNIFA (enforcement, open data) | https://portal.sma.gob.cl/ , https://snifa.sma.gob.cl/DatosAbiertos | Yes |
| Tribunales Ambientales | https://tribunalambiental.cl/ , https://www.1ta.cl/ , https://3ta.cl/ | Yes |
| Bill status (reforms) | https://tramitacion.senado.cl , https://www.camara.cl | Senado partial; Cámara refuses (403). Use a browser |

## Stack

| What | URL |
|---|---|
| uv | https://docs.astral.sh/uv/ |
| FastAPI | https://fastapi.tiangolo.com |
| SQLAlchemy 2 | https://docs.sqlalchemy.org/en/20/ |
| Alembic | https://alembic.sqlalchemy.org |
| typescript-eslint (supported TypeScript range) | https://typescript-eslint.io/users/dependency-versions |
| openapi-typescript / openapi-fetch | https://openapi-ts.dev |
| Vitest | https://vitest.dev |
| TLA+ tools releases | https://github.com/tlaplus/tlaplus/releases |
| Stacked PRs, gh stack | https://docs.github.com/en/pull-requests/get-started/about-stacked-prs , https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands |
