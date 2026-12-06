# Sponsors and their APIs

Who the organisers and sponsors are, what they give, and how to call their APIs. Read a
sponsor's file before writing a request; then the official page it links for the exact
endpoint. When the file and the live docs disagree, the live docs win: update the file.

| Sponsor | What | Confidence | Read |
|---|---|---|---|
| All organisers and sponsors | Who each one is, their role at the event, their developer surface | official | [profiles.md](profiles.md) |
| Payku | **Track 03 (Fintech y Dinero) sponsor.** Payment gateway: pay-ins, payouts, refunds, subscriptions, escrow; the `Sign` header | official | [payku.md](payku.md) |
| Croma | Government-data API and MCP for agents: auth, Chilean sources, endpoints, Extract, agent Browser, credit costs, starter repos | official | [croma.md](croma.md) |
| ElevenLabs, Firecrawl, Wispr Flow, Markip | Perks for everyone and developer docs | official | [others.md](others.md) |
| Flyra | **Not a current sponsor.** Field-service CRM: REST API, named actions, MCP server (kept for reference) | official | [flyra.md](flyra.md) |
| Velum Labs: Inkling 2 Mini API | Velum Labs' hackathon model API (Inkling 2 Mini): base URL, auth, routes, limits, and our client in the platform API | official | [velum.md](velum.md) |

## Rules for any sponsor integration

1. Keys go in `.env` (git-ignored), read through the app's `settings.py` (`apps/<app>/api/<app>_api/settings.py`); never in code, tests,
   commits or prompts.
2. Anything that moves money or messages real people runs in the sandbox until a human
   says otherwise.
3. Webhooks are at-least-once: deduplicate with a database constraint and confirm state with
   a GET before acting (see `specs/webhook_idempotency/`).
