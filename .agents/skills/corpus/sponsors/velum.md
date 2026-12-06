# Velum Labs: Inkling 2 Mini API
- Sources: https://platform.hackinfrafuturo.cl (signed in, Cupones, 2026-12-06), https://gist.github.com/000alen/5426026200fa7c95254b67eb12cea96d
- Last verified: 2026-12-06
- Confidence: official

<!-- Facts in your own words, each traceable to a source above. Mark gaps as **not in docs**. -->

The hackathon perk "tokens infinitos" (opening deck, slides 7 and 10) is one model, **Inkling 2
Mini**, behind an OpenAI-compatible API. Each participant gets a personal key on the participant
platform under **Cupones → Velum Labs**; it is valid only during the event.

## Endpoint

| Property | Value |
|---|---|
| Base URL | `https://inkling.velum.sh/v1` |
| Model id | `inkling-2-mini` |
| Auth | `Authorization: Bearer <key>`; keys start `rk_live_` |
| Routes | `POST /v1/responses` (the guide calls it preferred), `POST /v1/chat/completions`, `GET /v1/models` |
| Anthropic `/v1/messages` | Not exposed (404) |
| Context / max output | 1,048,576 tokens / 16,384 tokens |
| Reasoning | On by default, server-side |
| Tool calling (OpenAI `tools`) | Works: Pydantic AI's structured output came back validated (our live test, 2026-12-06) |
| Rate limits, retry headers | **not in docs** |

The guide (linked from the platform's Velum card) is a prompt for configuring Codex, OpenCode,
Pi and Claude Code. It tells the agent to ask for the key in chat: do not; the key goes in `.env`.

## In this repository

- `PLATFORM_VELUM_API_KEY` in `.env` (template in `.env.sample`); optional
  `PLATFORM_VELUM_BASE_URL`, `_MODEL`, `_MAX_RETRIES`, `_TIMEOUT_SECONDS`, `_OUTPUT_RETRIES`.
- `apps/platform/api/platform_api/services/llm.py`: `velum_agent(settings, client, OutputType, instructions)`
  builds a Pydantic AI agent over Chat Completions with SDK retries (408, 409, 429, 5xx, timeouts,
  connection errors; Retry-After honoured), fallback models for transient failures only, and
  validated output. Open the client with `async with velum_http_client(settings) as client:`.
- Routes take `VelumSettingsDep` and `VelumClientDep` from `platform_api/api/llm.py`; the app opens
  one client for its lifetime and maps model failures to 503 (transient) or 502, and a missing key
  to 503.
- Live check: `HIF_LIVE_LLM=1 uv run pytest tests/platform/test_llm_live.py`.
