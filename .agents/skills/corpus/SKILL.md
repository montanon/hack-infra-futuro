---
name: corpus
description: |-
  Reference corpus for this project: the Hack Infra Futuro 2026 hackathon (dates, schedule, deadline, tracks, prizes, rules, judging), its organisers and sponsors (profiles; Payku payments API, Croma government data, ElevenLabs/Firecrawl perks), Chile's environmental assessment system SEIA/SEA (entry, DIA vs EIA, deadlines, diagrams, participation, appeals, SMA, data), open geodata for Chile (comunas, census manzanas, cuencas, protected areas, PRC zoning, hazards: sources, endpoints, CRS, licences), reference products we model ours on (Oneleet: three-party compliance, controls and evidence, audit state machines, Trust Center) sourced economy figures for the SEIA (investment submitted and approved, real evaluation time against the legal deadline, cost of permitting delay, the Dominga case, the savings model) and this repository's stack (version pins, diagnosed pitfalls).
  TRIGGER — read BEFORE answering or writing code, never from memory — whenever: the prompt mentions the hackathon, a deadline, a track, a prize, the judges or the submission; names an organiser or sponsor (Velum Labs, indies, Alianza Emprende, UDD, Payku, Croma, ElevenLabs, Firecrawl, Wispr Flow, Markip, CENIA, Buk, CChC, Wallbit) or code calls one of their APIs; mentions SEIA, SEA, DIA, EIA, RCA, ICSARA, SMA, an expediente, environmental permits or "permisología"; mentions Oneleet or asks how a reference product models controls, evidence, audits or a trust page; quotes a figure about the SEIA's money, delay, GDP share or Dominga (pitch, slides, savings); asks for maps or spatial layers of Chile (límites comunales, cuencas, censo, plan regulador, áreas protegidas, riesgos) or code loads one; or a dependency is added or upgraded, or a tool fails in a way that looks like a version problem.
  SKIP for questions about this repository's own code, which the code answers.
---

# Corpus

What the team knows about the event, the sponsors and the stack, organised for progressive
disclosure: this file is the index, each topic folder has a `README.md` that says which file
answers what, and the facts live in those files. Open only what the question needs.

## Topics

| Topic | Covers | Start at |
|---|---|---|
| Hackathon | Dates, venue, schedule, the Sunday 13:00 deadline, the five tracks (ours: 01), prizes, judging rubric, submission | [hackathon/README.md](hackathon/README.md) |
| Sponsors | Organiser and sponsor profiles; sponsor APIs (auth, endpoints, statuses, sandbox data, documented gaps) and perks | [sponsors/README.md](sponsors/README.md) |
| Stack | Pinned versions and why; errors already diagnosed and their fixes | [stack/README.md](stack/README.md) |
| SEIA (environmental assessment, Chile) | How projects enter Chile's SEIA, DIA vs EIA, every stage and deadline, participation, appeals, enforcement, systems and data, reforms | [seia/README.md](seia/README.md) |
| Geodata (Chile) | Open maps and spatial layers for Chile: boundaries and census, watersheds and water, environmental and SEIA layers, urban planning and services, hazards and imagery, and how to load and serve them | [geodata/README.md](geodata/README.md) |
| Reference products | Products we study as models for ours: what they do, their data model and workflows, and which patterns we reference (Oneleet) | [references/README.md](references/README.md) |
| Economy of the SEIA (figures for the pitch) | Sourced figures on how much money moves through the SEIA, how long evaluation really takes against the legal deadline, what delay costs, the Dominga case, and the savings model for the HIF-105 pitch | [economy/README.md](economy/README.md) |
| Live sources | The official URL behind every topic, for anything the files do not cover | [shared/live-sources.md](shared/live-sources.md) |

## Never guess

Field names, endpoints, auth headers, statuses, dates and rules come from these files or from
the live sources they cite, never from recall. If a file does not cover what you need, fetch
the page listed in `shared/live-sources.md`, use it, then add what you learned to the file.

If a fetch fails (the page renders only in a browser, or the host refuses automated
requests), do not keep retrying: say what is missing, use the file's documented fallback, and
ask the user to open the page or confirm the fact.

## Trust

Every fact file starts with four lines: a title, `Sources`, `Last verified` and `Confidence`.

| Confidence | Meaning | How to use it |
|---|---|---|
| `official` | From the owner's own docs or announcement | Use it; cite the source |
| `second-hand` | From someone's notes of the official text | Use it to plan; confirm before it decides real work |
| `unverified` | Inferred, incomplete or from a third party | Treat as a lead; verify first |

Say the confidence when you answer.

## Warning: stale priors

Facts that changed or that are easy to get wrong. The files are authoritative over anything
recalled.

| Area | Stale prior | Current |
|---|---|---|
| Event dates | 7-8 November 2026 (an old landing page) | 5-6 December 2026 |
| Submission deadline | Sunday 10:30 (participant notes) | **Sunday 13:00**; building starts Saturday 17:30; table judging 13:45-15:45 (official deck) |
| Team size | 2 to 4 (old landing) | Solo or up to 4 |
| Tracks | Flyra track; "Agent-ready business"; then Agent-ready government, Agent infrastructure and Payku (site, 2026-11-29) | **Five tracks** (kickoff 2026-12-05): 01 Ciudades y Territorio (CChC, **ours**), 02 Digital Twins / movilidad (Patagónica), 03 Fintech (Payku), 04 Industrias Olvidadas, 05 Infra y Dev Tools |
| Prize split | Unknown | USD 2,000 per track winner + USD 2,000 grand winner; no cash for 2nd/3rd |
| Judging | Criteria announced at the kickoff | Impact 35%, Creativity 25%, Functionality 25%, Technical complexity 15%; table tournament then stage final |
| Croma coverage | 9 countries (event site); 11 countries, 92 sources (docs, Nov) | 145 sources in 11 countries (Croma's event guide, 2026-12-05) |
| Croma API host | Unknown (docs only) | `https://api.croma.run`, every call a `POST` with a JSON body |
| SEIA judicial review deadline | 30 días (Reglamento art. 81) | 20 días (Ley 19.300 art. 20 as replaced by Ley 21.850, in force 2026-11-01); confirm with a lawyer |
| Ley 21.850 effective date | 2026-10-17 (publication) | **2026-11-01** (noveno transitorio); the art. 10 c change waits for the new RSEIA |
| SEIA reform | Boletín 16552-12 enacted; Comité de Ministros abolished | **Not law** (Cámara, second stage, 2026-12-05); the changes in force 2026-11-01 came from **Ley 21.850**; Comité de Ministros still decides EIA appeals |
| SEIA power plants | No threshold (Ley 21.850 text of art. 10 c) | **> 3 MW** until the new RSEIA is published (deferred) |
| SEIA deadlines | Calendar days | Días hábiles (Ley 19.300 art. 88; RSEIA art. 23); RCA injunctions run in días corridos |
| RSEIA thresholds | DS 40 as of DS 30/2023 (e.g. flammable storage 80,000 kg; lines > 23 kV) | **DS 17/2025**, version 2026-01-21: flammable storage ≥ 1,000 t; lines > 23 kV and > 2 km; about twenty thresholds changed |
| Ley 19.300 version 2027-11-13 | Unknown norm | **Ley 21.813** (desalination, DO 2026-05-12) adds art. 10 t) |
| Payku `Sign` encoding | `encodeURIComponent` on values (space → `%20`) | Form encoding (space → `+`); see `sponsors/payku.md` |
| Payku rejection status | One value | `rejected` on the transaction, `failed` in the webhook example: handle both |
| Payku errors | Non-2xx means failure | Many errors return HTTP 200: check the body's `status` |
| Flyra paths | `/api/public/*` | `/v2026-06-01/*`; the legacy paths sunset on 2026-12-01 |
| Dominga length and status | "12 years", approved or rejected as one event | **13 years** since the 2013-09-13 filing (2026-12); Comité de Ministros rejected it in 2017, 2023 and 2025; the company disputes the last (`economy/dominga.md`) |
| SEIA "share of GDP" | A published % of GDP or of investment is subject to the SEIA | **No official figure.** The SEA publishes declared capex (US$41,530 M approved in 2025, US$72,310 M submitted in 2024); any ratio to GDP is our own (`economy/seia-investment.md`) |
| Cost of "permisología" | One number (0.9% of GDP, or 7.3%) | A range by study: OTEI above US$1,300 M (2025, partial), USS US$2,960 M (0.83-0.9% of GDP); the CEP's 7.3% is all regulatory red tape, not the SEIA (`economy/permitting-delays.md`) |
| TypeScript | Latest (7.x) | `~5.9` until typescript-eslint and openapi-typescript accept newer |

## Subcommands

When the request is a bare subcommand (`/corpus <subcommand>`), follow its action.

| Subcommand | Action |
|---|---|
| `kickoff` | At the opening talk: walk the checklist in `hackathon/rules-and-judging.md` with the user, record each answer with confidence `official` and the source "kickoff, 2026-12-05", and update `schedule.md` and `tracks.md` with anything announced. |
| `verify <topic>` | Re-read every live source for the topic (`shared/live-sources.md`), update the files where the source changed, and set `Last verified` to today on each file you confirmed. Report what changed. |
| `stale` | Run `uv run python scripts/checks/corpus_check.py --max-age-days 7` and list the files to re-verify. |
| `ingest <source or topic>` | Load the `corpus-ingest` skill and follow it: pull the source, consolidate it into a new or existing file, update the indexes, check, open a PR. |

## Adding or updating

For anything beyond a one-line fix, use the `corpus-ingest` skill; it scaffolds files with
`scripts/corpus_tool.py` so headers and index rows are right.

- When you learn something newer: update the fact, add its source, set today's date.
- New file: put it in its topic folder with the four header lines and link it from that
  folder's `README.md`.
- New topic: a folder with a `README.md`, linked from the Topics table above, and its official
  URLs added to `shared/live-sources.md`.

`make contracts` runs `scripts/checks/corpus_check.py`: it fails on a missing header, an
impossible or future date, or a file that no index links to.
