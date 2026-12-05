# Payku
- Sources: https://docs.payku.com/ai/payku-docs-es.md, https://docs.payku.com/cl/introduction/, https://docs.payku.com/cl/signature/, https://docs.payku.com/cl/api/wallet/ (docs version 2.1.01)
- Last verified: 2026-11-29
- Confidence: official

Payment gateway for Chile, Peru and Venezuela. This file covers the **Chile** API. The
full docs, as one Markdown file meant for AI tools: https://docs.payku.com/ai/payku-docs-es.md.
OpenAPI spec: https://docs.payku.com/specs/openapi-cl-es-v1.yaml. Postman collection (it
computes the `Sign` header itself): https://docs.payku.com/postman/payku-cl-es.postman_collection.json.

## Base URLs

| Environment | Base |
|---|---|
| Production | `https://app.payku.cl/api` |
| Sandbox | `https://des.payku.cl/api` |

Paths below are written as `/api/...` under those hosts. Accounts: https://app.payku.cl
(registration gives a **public** and a **private** token).

## Authentication

- Every request: `Authorization: Bearer <PUBLIC_TOKEN>`. Missing or wrong → 401
  `{"type":"Unauthorized","message_error":{"error":"waiting token public"}}`.
- The private token is never sent. It is the HMAC key of the `Sign` header, which is
  required on **subscriptions, nullification (refunds), mall and every wallet/payout
  endpoint**. The documented create-transaction, get-transaction and escrow requests send
  only `Authorization`.

### The `Sign` header

1. URL-encode the request path: `encodeURIComponent('/api/suclient')`.
2. Take the request parameters, **drop values that are objects or arrays**, sort by key,
   **form-encode** each value (a space becomes `+`, as PHP `urlencode`, JS `URLSearchParams`
   and Python `urllib.parse.quote_plus` do), format as `key=value`, join with `&`.
   `encodeURIComponent` on the values (space → `%20`) produces a wrong signature.
3. String to sign: `encodedPath + "&" + joinedParams`.
4. `Sign = HMAC-SHA256(stringToSign, PRIVATE_TOKEN)` as lowercase hex.

Test vector from the docs (the key is the docs' published sample, not a credential): path
`/api/suclient`, params `email=johndoe@example.com, name=John Doe, phone=923122312,
address=Moneda 101, country=Chile, region=Metropolitana, city=Santiago, postal_code=850000`,
key `fe551abcef62fcf002dc598922e68f0a`, expected
`c9c86202b1246f6ebeb080d08b3b99a22d36d0e8cffb7fd4e65af0fea4dd12bb`. <!-- gitleaks:allow -->
Reproduced on 2026-11-29 with `quote_plus` values; with `%20` it gives a different hash.
Write the signer test-first against this vector.

**Not in docs:** what to sign for a GET or DELETE without parameters, and whether a JSON
body is signed differently from form-style parameters. Test against the sandbox.

## Core endpoints

| Action | Method and path | Sign |
|---|---|---|
| Create a payment (pay-in) | `POST /api/transaction` | no |
| Get a payment | `GET /api/transaction/{id}` (id `trx...`, or `payment_key`, or `transaction_key`) | no |
| List payments | `GET /api/transaction?date_init=&date_end=&success=true&page=1&per_page=100` (max 4000) | no |
| Refund (nullification) | `POST /api/nullification`; `GET /api/nullification/{id}` | yes |
| Pay a third party (payout) | `POST /api/wallet/payout` | yes |
| Withdraw to the merchant account | `POST /api/wallet/withdraw` | yes |
| Wallet balance, movements | `GET /api/wallet`, `GET /api/wallet/list`, `GET /api/wallet/{id}` | yes |
| Payout status | `GET /api/payout/{id}`, `GET /api/payoutv3/{id}` (v3 adds `reason_rejection`) | yes |
| Escrow status | `POST /api/escrow` with `{"transactions": ["trx..."]}` (escrow accounts authorised by Payku) | no |
| Subscriptions | `POST/GET /api/sususcription` (sic, double "s"), `GET/DELETE /api/sususcription/{id}`, `POST /api/sutransaction` (usage charge) | yes |

### Create a payment: `POST /api/transaction`

Fields: `email` (≤100), `order` (≤40, your order number), `subject` (≤2000), `amount`
(integer), `currency` (`CLP`), `payment` (method id, below), `urlreturn` (≤200, where the
payer lands), `urlnotify` (≤600, the webhook), optional `expired`
(`"YYYY-MM-DD HH:MM:SS"`, more than 5 minutes ahead in Santiago time; requires
`urlreturn`), optional `additional_parameters` (object; required for methods 4, 19 and 26).

Payment method ids: 1 Webpay · 4 Etpay (transfer) · 6 Pago46 · 9 Mach · 19 Fintoc
(transfer) · 23 Tenpo · 26 Floid (transfer) · 31 Google Pay and Apple Pay · 99 all ·
100/101/102 Webpay Plus with 1-3 / 4-6 / 7-12 instalments.

Response: `{"status":"pending","id":"trx...","url":"https://.../url_de_pago"}`. Redirect the
payer to `url`.

### Statuses

| Object | Values |
|---|---|
| Transaction `status` | `register`, `pending`, `success`, `rejected` |
| `gateway_response.status` | `pending`, `success`, `rejected`, `refunded partial`, `refunded` |
| `nullify.status` | `pending`, `awaiting_funds`, `waiting_bank_details`, `complete`, `reverse_completed`, `reverse_deleted` |
| Payout `status` | `pending`, `processing`, `success`, `banking_error`, `fraud_prevention` |
| Subscription `status` | `register`, `active`, `finish`, `delete`, `cancel`, `suspended` |
| Escrow `status` | `not found`, `pending`, `liquidate`, `pending for deposit`, `paid` |

### Payout: `POST /api/wallet/payout`

Required: `email`, `subject`, `currency`, `order`, `amount` (integer), `accountbank_name`,
`accountbank_rut` (format `111111111`), `accountbank_sbif` (bank code, e.g. `0001`),
`accountbank_type` (`1` checking, `2` vista/Cuenta RUT, `3` savings), `accountbank_num`.
Optional: `phone`, `url_notify`, `additional_parameters`. Response:
`{"status":"success","identifier_wallet":"...","identifier_payout":"..."}`.

Sandbox amounts: 1000, 2000 and 3000 are approved automatically; 1500, 2500 and 3500 are
rejected automatically.

## Webhooks (`urlnotify`)

Payku POSTs `transaction_id`, `payment_key`, `transaction_key`, `verification_key`,
`order` and `status` to your `urlnotify`. The docs' example uses `"status": "failed"` for a
rejection, while the transaction object uses `rejected`: handle both.

**Not in docs:** a signature on notifications, the retry policy, the expected response
code. So: treat the webhook as a hint, never as proof. On every notification,
`GET /api/transaction/{transaction_id}`, compare `status` and `verification_key`, and act
only on what the GET returns. Deduplicate by `transaction_id` with a unique database
constraint, because notifications can repeat.

## Errors, limits, idempotency

- Every response is JSON, and **many errors arrive with HTTP 200**: check the body's
  `status` (`"success"` or `"failed"`), not only the HTTP code. Example 400:
  `{"status":"failed","type":"Unprocessable Entity","message_error":"subject:invalid,amount:is empty"}`.
- Rate limits: **not in docs** (429 exists, with no numbers).
- Idempotency keys: **not in docs**. Make retries safe yourself: one unique `order` per
  payment intent stored before the call, and on a timeout list or GET before creating again.

## Sandbox test data

| Card | Number | CVV | Result |
|---|---|---|---|
| VISA | 4051 8856 0044 6623 | 123 | approved |
| AMEX | 3700 0000 0002 032 | 1234 | approved |
| MASTERCARD | 5186 0595 5959 0568 | 123 | rejected |
| Redcompra (debit) | 4051 8842 3993 7763 | — | approved |
| Redcompra (debit) | 5186 0085 4123 3829 | — | rejected |
| Prepaid VISA | 4051 8860 0005 6590 | 123 | approved |
| Prepaid MASTERCARD | 5186 1741 1062 9480 | 123 | rejected |

Any expiry date. Bank-login screens in test: RUT `11.111.111-1`, password `123`.

## Not read yet

Marketplace, Mall, Events, Reconciliation and the full refund field list. Read those pages
before using them: https://docs.payku.com/cl/introduction/ links each one.
