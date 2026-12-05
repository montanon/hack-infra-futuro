# Croma
- Sources: https://usecroma.com/es/blog/croma-en-hack-infra-futuro (Croma's participant guide for the event, read in a browser 2026-12-05), https://platform.hackinfrafuturo.cl/dashboard#coupons-panel (coupon, read 2026-12-05), https://docs.usecroma.com/ (docs home, read 2026-11-29), https://hackinfrafuturo.cl (sponsor section, read in a browser 2026-11-29)
- Last verified: 2026-12-05
- Confidence: official

An API and MCP server for **official government data**. Each source is an endpoint that takes
a small JSON body and returns typed JSON; every endpoint is also an MCP tool. Beyond
government sources it has web search, page extraction, research and an agent browser.

## Traps

- **Base URL is `https://api.croma.run`**, not `usecroma.com` (that is the website; the
  dashboard is `platform.usecroma.com`).
- **Every call in the guide is a `POST` with a JSON body**, even lookups (closing a browser
  session is a `DELETE`). The guide shows responses wrapped in `data` for Ley Chile, Extract
  (`data.result`) and Browser (`data.session_id`); for Research it names `report` and
  `sources` without showing the wrapper. Log one real response before parsing.
- **The hackathon plan is tied to the email you registered for the event with** (both the
  guide and the platform's Cupones panel say so). Create the Croma account with that same
  email; the plan is applied to it, with no code to redeem.
- Keys look like `croma_live_...`: keep them in `.env` as `CROMA_API_KEY`, never in code.
- Coverage numbers disagree between pages: the event site says 9 countries, the docs (Nov)
  said 11 countries and 92 sources, the guide (Dec) says **145 sources in 11 countries**.
  For Chile the docs said 10 sources; the guide's table shows 11. Trust the guide, and treat
  its table as a sample: check the API reference for a given source.

## Setup

| | |
|---|---|
| Account and key | Sign up at https://platform.usecroma.com with the event email, then generate an API key |
| Auth | `Authorization: Bearer $CROMA_API_KEY`, `Content-Type: application/json` |
| MCP server | `https://api.croma.run/mcp` (all endpoints as tools); setup per client: https://docs.usecroma.com/mcp-server.md |
| Docs | https://docs.usecroma.com/ · for LLMs https://docs.usecroma.com/llms.txt · API reference https://docs.usecroma.com/api-reference/overview.md |
| Credits | A live query costs **10 credits**, a dataset query **1**; cached answers and failed requests cost nothing. Hobby plan = 20,000 credits, about 2,000 live queries |
| Help during the event | Croma's team is on site for the 24 hours and **can add a new source during the hack** if asked (reply to Croma's email or write to support@usecroma.com) |

## Chilean sources (guide, 2026-12-05)

| Source | What it returns | Guide slug |
|---|---|---|
| Ley Chile (BCN) | Laws, codes, decrees and treaties with their text in force | `leychile` |
| Poder Judicial | Rulings of the Supreme Court and appeal, civil, criminal, family and labour courts | `pjud` |
| Tribunal Constitucional | Rulings | `tribunal-constitucional` |
| Contraloría | Dictámenes | `contraloria` |
| SII | Oficios, circulars and resolutions | `sii` |
| **SII Mapas** | **Fiscal valuation (avalúo) of a property by its rol** | `sii-mapas` |
| CMF | Regulation, rulings and sanctions | `cmf` |
| Dirección del Trabajo | Labour doctrine | `direccion-del-trabajo` |
| SUSESO | Social security rulings | `suseso` |
| Tribunales Tributarios y Aduaneros | Rulings | `tta` |
| **Red Movilidad** (Santiago) | Bus, Metro and train stops, routes and timetables, and **live arrivals at a stop** | `red-movilidad` |

**Not shown in the guide's list:** SEIA/SEA, SMA/SNIFA, municipal zoning (PRC), company
registries or sanctions for Chile. Check the API reference's source list first; if they are
missing, use Extract or Browser on their public pages, or ask Croma to add the source.

## Endpoints shown in the guide

| Endpoint | Body (example) | Returns |
|---|---|---|
| `/cl/leychile/norms-search/v1` | `{"query": "...", "type": "ley"}` | Matching norms with their ids |
| `/cl/leychile/norm/v1` | `{"norm_id": "Ley 21450"}` | The norm's text in force |
| `/cl/red-movilidad/stops-search/v1`, `/cl/red-movilidad/route/v1`, `/cl/red-movilidad/stop-arrivals/v1` | Not in the guide: see the API reference | Stops, a route, live arrivals |
| `/global/web-search/v1` | `{"query": "...", "limit": 10}` | Web results for agents |
| `/global/extract/markdown/v1` | `{"url": "...", "include_metadata": true}` | The page as Markdown. Add `"effort": "max"` for pages rendered in the browser |
| `/global/extract/json/v1` | `{"url": "...", "json_schema": {...}}` | An object matching your JSON Schema, in `data.result`. The schema's `description` fields steer the extraction |
| `/global/research/v1` | `{"query": "..."}` | `report` (Markdown) and `sources` |

**Not in the guide:** the request fields of the other Chilean sources. Read the API reference
before calling them.

## Browser (agent browser, early alpha)

A real browser Croma runs for you, driven over HTTP or MCP. **Free during the alpha** and
already enabled on the hackathon plan. Expect bugs; Croma asks for feedback.

| Step | Call |
|---|---|
| Open | `POST /browser/sessions` with `{"url": "...", "filter": "inputs"}` → `session_id` and the page's elements, each with a `ref`. Opening takes 10-15 s |
| Act | `POST /browser/sessions/{id}/act` with `{"actions": [...]}`: up to **20 steps** per call, in order. Steps: `fill`, `click`, `wait_for`, `read`, `select`, `check`, `press`, `scroll`, `screenshot`, `navigate`, `back` |
| Close | `DELETE /browser/sessions/{id}` |

Paths are relative to `https://api.croma.run`, like the other endpoints. **Not in the guide:**
the other `filter` values, the session lifetime, and the error and rate-limit formats.

Limits: **3 open sessions at a time, 200 per day per organisation**; refs change on every page
load (use the ones the last call returned); it does not work on pages that ask for a
password, a one-time code or a card. Runnable examples:
https://github.com/croma-labs/croma-browser-examples.

## Open-source starting points (github.com/croma-labs)

| Repo | What it is |
|---|---|
| `santiago-3d` | 3D map of Santiago's Metro, trains and bus stops with live arrivals (three Red Movilidad endpoints, no dependencies); live at https://santiago.usecroma.com |
| `ventanilla` | A complete citizen chat built on Croma |
| `croma-chat-template` | A chat with Croma tools, ready to clone |
| `croma-browser-examples` | The agent browser in JavaScript and Python |
| `croma-n8n-templates`, `croma-notebooks`, `dian-facturacion-example` | n8n flows, analysis notebooks, a Next.js example |

## Event perks and visibility

Everyone: 1 month Hobby (20,000 credits). 1st place: 3 months Pro per member (350,000
credits/month). 2nd and 3rd: 2 months Standard per member (100,000 credits/month)
([../hackathon/prizes.md](../hackathon/prizes.md)). Croma asks teams to tag it when they
publish (Instagram and X: `@use_croma`) and says it will share the projects; this fits the
submission requirement to publish online.
