# 0036. Fetch an expediente's document index on demand with a separate browser worker
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-228

## Context
- **The e-SEIA answers only a real browser.** Honest script user agents get HTTP 500 (corpus `seia/expediente-anatomy.md`). The team rule is never to disguise a script. Firefox headless driven by Playwright gets 200 as itself.
- **The site must be treated gently.** At least 4 s between page loads, one expediente at a time, only the page document, and stop at the anti-bot challenge.
- **The ficha needs data for expedientes we have not mined.** Today an expediente with no pack and no records shows nothing.

## Decision
We will run a separate Compose worker service with Playwright and Firefox. It fetches only the expediente's document index, never the PDFs. The queue is the Postgres table `expediente_fetch` (one row per `seia_id`, status `pending`, `running`, `done`, `failed` or `blocked`). The API only enqueues (`GET /api/expedientes/{seia_id}` for an expediente with no data, bounded at 50 pending rows) and reports status; `POST /api/expedientes/{seia_id}/fetch` puts a failed or blocked fetch back in the queue. The worker claims rows with `FOR UPDATE SKIP LOCKED`.

## Alternatives considered
- **Browser inside the API process**: adds image weight and couples API failures to browser failures.
- **Downloading the PDFs**: takes too long and needs storage; the index is enough for the ficha.

## Consequences
- The API stays light and never touches the e-SEIA. The worker is the one place that does, and it enforces the politeness rules.
- A new service to deploy and watch; a blocked fetch needs a person to retry it.
- **Enforced by:** `tests/db/repositories/test_expediente_fetch.py` and `tests/platform/test_expedientes.py`.
