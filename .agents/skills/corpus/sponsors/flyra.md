# Flyra
- Sources: https://developers.flyra.io/llms.txt, https://developers.flyra.io/developers/mcp
- Last verified: 2026-11-29
- Confidence: official

Field-service software for home-service businesses (window cleaning, pressure washing,
gutters, lighting, door-to-door sales): leads and inbox, schedule and jobs, estimates and
payments, a door-to-door map, automations, team and reports, subscriptions. Docs:
https://developers.flyra.io. OpenAPI 3.1: https://developers.flyra.io/openapi.json.

## API

- Versioned by date in the path: `/v2026-06-01/...` (current version `2026-06-01`).
- The legacy unversioned `/api/public/*` paths return `Deprecation: true` and
  **`Sunset: 2026-12-01`**: use only the versioned paths.
- Auth: `Authorization: Bearer flr_live_<key>`. An org admin creates keys at
  https://app.flyra.io/developer, each scoped to resource × verb (`jobs:read`, `jobs:write`, ...).
  401 `{"error":"API key expired"}` or `{"error":"Invalid or revoked API key"}`; 403
  `{"error":"...","code":"scope_denied","required_scope":"jobs:write"}`.

| Area | Endpoints (prefix `/v2026-06-01`) | Scope |
|---|---|---|
| Jobs | `GET /jobs` (filters `status`, `customer_id`, `since`), `GET /jobs/{id}`, `POST /jobs` (upserts the customer by email/phone, then schedules), `PATCH`/`DELETE /jobs/{id}` | `jobs:read` / `jobs:write` |
| Customers | `GET /customers` (`search`, `email`, `phone`), `POST /customers` (deduplicated on email + phone), `PATCH /customers/{id}` | `customers:*` |
| Leads | `GET /leads` (`search`, `stage`, `status`, `pipeline_id`, `since`), `POST /leads` (idempotent on `external_lead_id`; fires the new-lead automation), `PATCH /leads/{id}` | `leads:*` |
| Estimates | `GET /estimates`, `POST /estimates` (totals computed server-side), `POST /estimates/{id}/send` | `estimates:*`, `sms:send` |
| Price book | `GET /services`, `POST /services` | `services:*` |
| Subscriptions | `GET /subscriptions[/{id}]`, `POST /subscriptions` (from a template) | `subscriptions:*` |
| Payments | `GET /payments?from=...`, `POST /invoices/{id}/record-payment` (idempotent on `idempotency_key`) | `invoices:read` / `invoices:write` |
| SMS | `POST /messages` (`customer_id` or `to_phone` in E.164, `body`, optional `media_urls`), `GET /conversations` (`updated_since` for polling), `GET`/`POST /conversations/{id}/messages`, `GET /sms-credits` | `sms:send` / `sms:read` |
| Email | `POST /emails`, `GET /email-threads[/{id}]` | `email:send` / `email:read` |
| Calls | `GET /calls[/{id}]` (read-only: the API does not place calls) | `calls:read` |
| Named actions | `GET /actions` (every action with its scope and input JSON Schema), `POST /actions/{tool_name}` with the tool's inputs as the body → `{"data": ...}` | the action's own |

Every MCP tool is also a named action. Examples from the MCP tool table:
`flyra_search_customers`, `flyra_create_job`, `flyra_transition_job_status`,
`flyra_send_sms`, `flyra_charge_invoice`, `flyra_refund_payment`,
`flyra_cancel_subscription`, `flyra_set_employee_availability`. List them with
`GET /actions` before relying on a name.

- Rate limits per key: **200 reads and 100 writes per 15 minutes**. 429 carries
  `Retry-After` and `X-RateLimit-*` headers. Back off; do not hammer it from parallel agents.
- Errors: `{"error": string, "code"?: string, "hint"?: string, "errors"?: [{field, message}], "required_scope"?: string}`.
  Codes: `validation_error`, `scope_denied`, `duplicate_customer`, `not_found`,
  `rate_limited`, `opted_out`.
- Automations: 229 triggers (new lead, booked appointment, finished job, unpaid invoice,
  ...) with actions including SMS, email, review requests and outbound webhooks.

## MCP server

- Endpoint `https://mcp.flyra.io/mcp` (Streamable HTTP). File-configured clients send the
  same `Authorization: Bearer flr_live_...` key; Claude.ai and ChatGPT connect with OAuth.
- Claude Code: `claude mcp add flyra https://mcp.flyra.io/mcp --transport http --header "Authorization: Bearer $FLYRA_API_KEY"`
  (keep the key in the environment, not in a committed file), then `claude mcp list`.
- Smoke test: `npx @modelcontextprotocol/inspector https://mcp.flyra.io/mcp`.
- Tool count is inconsistent in the docs (a curated table of 24 tools; elsewhere "more than
  170" tools and "527 actions"). Trust `GET /actions` and the client's tool list.

## Not in docs

Pagination scheme for list endpoints, webhook payload and signature format, exact
rate-limit header names, pricing and trial terms. A participant's notes mention plans of
USD 198-448 a month and a 7-day trial (second-hand; check https://flyra.io/pricing).
