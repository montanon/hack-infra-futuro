# Croma
- Sources: https://docs.usecroma.com/ (docs home, read 2026-11-29), https://hackinfrafuturo.cl (sponsor section, read in a browser 2026-11-29); https://usecroma.com returned HTTP 404
- Last verified: 2026-11-29
- Confidence: official

An API and MCP server for **official government data**: company registries, court cases,
sanctions lists, laws and official gazettes. The natural data source for the agent-ready
government track.

| | |
|---|---|
| Coverage | Docs: **11 countries, 92 sources, including 10 for Chile**. The event site says "9 países" and lists court cases, companies, sanctions, vehicles, procurement and legislation. The docs are newer: trust them, and check the source list for what you need |
| Docs | https://docs.usecroma.com/ · docs for LLMs: https://docs.usecroma.com/llms.txt |
| Start | Quickstart https://docs.usecroma.com/quickstart.md · MCP server https://docs.usecroma.com/mcp-server.md · API reference https://docs.usecroma.com/api-reference/overview.md |
| Features named in the docs | API keys, credits, rate limits, batch and async jobs |
| Event perks | Everyone: 1 month Hobby (20,000 credits). 1st place: 3 months Pro per member. 2nd and 3rd: 2 months Standard per member ([../hackathon/prizes.md](../hackathon/prizes.md)) |

**Not ingested yet:** the auth header, endpoints, the Chilean source list and the MCP setup.
Read `llms.txt` and the MCP page with the `corpus-ingest` skill before writing code against it.
Check how and when the event credits are claimed, so they are not spent before the event.
