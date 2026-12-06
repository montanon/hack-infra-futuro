# 0035. Call models through the Responses API, with GPT-6 Luna beside Velum's Inkling
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-147 (number reserved in HIF-125)

## Context
- ADR-0026 chose Pydantic AI and one model layer (`platform_api.services.llm`) on Velum's Inkling,
  and put Inkling on **Chat Completions**, rejecting the Responses API because Pydantic AI's
  Responses model relies on OpenAI-only features (stored responses, encrypted reasoning). This ADR
  replaces that API clause only; the rest of ADR-0026 stands.
- The SEIA evaluator (HIF-147) reads a whole DIA in one call: the frozen ST5 filing is 1,009,844
  characters, about 250k-340k tokens, and a real ICSARA needs about 15k-17k output tokens. Inkling
  2 Mini caps output at 16,384 tokens (corpus `sponsors/velum.md`). In the HIF-147 iteration 3 run,
  Inkling answered in plain text three times instead of calling the output tool, and no usage was
  logged (`docs/research/hif-147-seia-evaluator-iterations.md`).
- **GPT-6 Luna** (https://developers.openai.com/api/docs/models/gpt-6-luna, fetched 2026-12-06):
  context 1,050,000 tokens, max input 922,000, max output 128,000; `reasoning.effort` none, low,
  medium (default), high, xhigh, max; structured outputs and function calling on the Responses
  API, but on Chat Completions function calling only with `reasoning_effort` none. $0.10 per 1M
  input and $0.50 per 1M output; a prompt over 272K input tokens costs 2x input and 1.5x output
  for the whole request.
- The evaluator runs unattended in production, so a mode that drops tool calling at some
  reasoning efforts is not acceptable. Velum lists `POST /v1/responses` as a supported route
  (corpus `sponsors/velum.md`).
- Pydantic AI 2.79.0 has the switches a compatible server needs: `openai_store`,
  `openai_send_reasoning_ids`, the profile flag `openai_supports_encrypted_reasoning_content`;
  `openai_previous_response_id` is opt-in.
- The user decided (2026-12-06): Responses only, no Chat Completions; one generalised factory with
  an endpoint config, no separate provider module; per-run hard cap of 3,000,000 total tokens.

## Decision
We will call every model through the **Responses API**, with `OpenAIResponsesModel`, from one
factory in `platform_api.services.llm` (`responses_model`, `model_agent`) that takes an endpoint's
settings (`ModelEndpointSettings`: base URL, key, model, timeout, transport retries, output
retries, reasoning effort). Two endpoints are configured:

- **Velum** `inkling-2-mini` at `https://inkling.velum.sh/v1` (`PLATFORM_VELUM_*`), with responses
  not stored, no item ids and no encrypted reasoning sent back.
- **OpenAI** `gpt-6-luna` at `https://api.openai.com/v1` (`PLATFORM_OPENAI_*`), with responses not
  stored and a stated `reasoning.effort` (default `medium`).

`PLATFORM_LLM_PROVIDER` (`velum` | `openai`, default `velum`) selects one. No request continues a
stored response (`previous_response_id`). GPT-6 Luna joins Inkling because it holds a whole filing
(about 1M tokens of context) and a whole ICSARA (128k output). `velum_model`, `velum_agent`,
`velum_http_client`, `VelumSettingsDep` and `VelumClientDep` remain as wrappers.

A SEIA evaluator run is bounded by `SeiaEvaluatorSettings` (`PLATFORM_SEIA_EVALUATOR_*`): at most
**3,000,000 total tokens** per run (input and output of every request, output retries included),
at most 900,000 input tokens per request (under Luna's 922,000), one transport retry, a 900 s
attempt and a 3,600 s run deadline. Exceeding the cap ends the run with `UsageLimitExceeded`, and
it is not retried.

## Alternatives considered
- **Keep Chat Completions** (ADR-0026): Luna loses function calling, and with it structured
  output, at any reasoning effort above none.
- **A second provider module or factory beside `velum_model`**: two code paths for one wire
  protocol, so retries, timeouts and fallbacks would be decided twice.
- **Split the filing into one call per ICSARA chapter** to fit Inkling's 16k output: about 11 calls
  per run, cross-chapter evidence routed away, and 1.2M-1.7M tokens per run
  (`docs/research/hif-147-seia-evaluator-plan-adversarial-review.md`, B1). Dropped by the user
  while a single Luna call is measured first.

## Consequences
- Velum over `/v1/responses` is not yet proven at evaluator scale: one live probe (about 100k
  tokens with structured output, up to 3 tries) decides whether Velum stays in the evaluator. If
  it fails, Luna is the only evaluator endpoint, and the user decides; there is no fallback to Chat
  Completions.
- The production default provider is open: the code default is `velum`, and
  `infra/app_env.tf` sets `PLATFORM_LLM_PROVIDER=velum`, while ADR-0026 notes the Velum key expires
  after the event.
- The token cap is checked after each response, so a single request can overshoot it by its own
  size. The server's 922k input limit and one transport retry bound that; the 900k per-request
  input limit is also checked after the response, so it stops the run after such a request. A response that omits usage
  makes the cap unenforceable, so the evaluator's entry point turns
  `UsageLimitUnavailableWarning` into an error.
- Long silent requests need a runner outside the HTTP path and keepalive or streaming behind the
  NAT gateway (350 s idle); that is HIF-219, not this decision.
- Enforced by `tests/platform/test_llm.py`, `test_llm_endpoints.py` and `test_llm_api.py` (the
  Responses wire, the endpoint configs, the selector, the limits), and by rule 10 of
  `.agents/rules/python.md` in review.
