# 0026. Build agents with Pydantic AI, on Velum's Inkling through one model layer
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-109

- Amended 2026-12-06 by [ADR-0035](0035-agents-call-models-through-the-responses-api.md) (HIF-147): agents call models through the Responses API, not Chat Completions, and OpenAI's GPT-6 Luna (about 1M tokens of context, 128k output) is allowed beside Inkling as a second endpoint configuration of the same model layer.
- Accepted 2026-12-06 (HIF-186): implemented in `apps/platform/api/platform_api/services/llm.py` and `api/llm.py`, tested by `tests/platform/test_llm.py`. No route runs an agent on `dev` yet (HIF-147).
## Context
- The hackathon gives every participant unlimited tokens on Velum Labs' **Inkling 2 Mini** for the
  event, behind an OpenAI-compatible API (`/v1/chat/completions`, `/v1/responses`), Bearer key, 1M
  context, 16,384 output tokens. Rate limits, retry headers and tool-calling support are not
  documented; tool calling, which Pydantic AI uses for structured output, works (live test,
  2026-12-06; corpus `sponsors/velum.md`).
- The backend is Python with Pydantic models everywhere (FastAPI, pydantic-settings). Agents must
  return structured data we can validate, store and show, not free text.
- A demo that dies on one 503 loses the Functionality criterion (25%); a model call must survive
  transient failures and, if Velum is down, move to another model.
- No model-calling code existed before this decision.

## Decision
We will build agents with **Pydantic AI** (`pydantic-ai-slim[openai]`), and every agent will get its
model from `platform_api.services.llm`:

- Inkling through `OpenAICompatibleProvider`, configured by `VelumSettings` (`PLATFORM_VELUM_*`).
  The API surface (the Responses API) and the second endpoint (GPT-6 Luna) are set by ADR-0035.
- Transient failures (408, 409, 429, 5xx, timeouts, dropped connections) are retried by the OpenAI
  SDK with backoff that honours `Retry-After`, up to `max_retries`; other 4xx fail at once.
- Optional fallback models answer only for transient failures (`TRANSIENT_FAILURES`), so a bad key or
  a bad request still surfaces.
- Output is a Pydantic model; invalid output is sent back to the model up to `output_retries` times.

## Alternatives considered
- **The OpenAI SDK directly**: retries come free, but structured output, validation feedback, tools
  and fallback would be ours to write and test; Pydantic AI already does them with the same SDK.
- **LangChain / LangGraph**: a larger surface and its own message and output types; output
  validation is not built on the Pydantic models we already use, and we need no graph runtime.
- The choice between Chat Completions and the Responses API is ADR-0035's.

## Consequences
- Agents are one call: `velum_agent(settings, client, OutputType, instructions)`. The caller owns
  the HTTP client (`velum_http_client()`, used with `async with`; in the API, one per app
  lifespan), so no connection outlives its use.
- Tests never hit the network: `agent.override(model=FunctionModel(...))` or a mocked transport
  (`tests/platform/test_llm.py`). A live check runs with `HIF_LIVE_LLM=1`.
- After the event the key expires: switching provider means new `PLATFORM_VELUM_*` values, or a new
  factory beside `velum_model`; agents do not change.
- Pydantic AI moves fast (2.79 with `httpx2` at adoption); upgrades go one at a time, with
  `tests/platform/test_llm.py` as the gate.
- The API opens one client for its lifetime (`platform_api.main` lifespan); routes take
  `VelumSettingsDep` and `VelumClientDep` (`platform_api.api.llm`), and model failures map to 503
  (transient, or no key) or 502.
- Enforced by `tests/platform/test_llm.py` and `test_llm_api.py` (retry, fallback, output and HTTP
  mapping), and by rule 10 of `.agents/rules/python.md` and rule 7 of `.agents/rules/api.md` in
  review: a model client built outside `platform_api.services.llm` is a finding.
