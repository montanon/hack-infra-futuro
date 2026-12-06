# 0029. Authenticate people with an Amazon Cognito user pool; the API checks access tokens
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-111

- Accepted 2026-12-06 (HIF-186): implemented in `apps/platform/api/platform_api/services/auth.py`, `apps/platform/web/src/api/cognito.ts` and `infra/cognito.tf`. `case_event` does not record the caller yet, so the Context's "nothing recorded who acted on a case" still holds for case steps (HIF-206).
## Context
The platform had no authentication: anyone could call a write endpoint, and nothing recorded who
acted on a case. Reads must stay open, because all project data is public (ADR-0024). The stack
already runs on AWS from Terraform (ADR-0017), so an AWS-managed identity service adds no new
vendor, account or bill. The code is public (ADR-0008): nothing secret may sit in the web bundle.

Facts that shaped the choices (Amazon Cognito developer guide, read 2026-12-06):
- A user pool signs tokens with RS256 and publishes its keys at
  `https://cognito-idp.<region>.amazonaws.com/<pool id>/.well-known/jwks.json`; the issuer is that
  URL without the suffix.
- An access token carries `token_use = "access"`, `client_id`, `sub`, `username`, `scope` and
  `cognito:groups`, but no `aud` and no `email`. An ID token carries `token_use = "id"`, `aud`
  and `email`.
- The managed login pages support the authorization code grant with PKCE for an app client that
  has no secret, which is how a browser app is meant to sign in.

## Decision
We will authenticate people with one Cognito user pool, created in `infra/cognito.tf`.

- **Sign-in.** The web app sends people to Cognito's managed login with the authorization code
  grant and PKCE (S256), through a public app client (no secret). Sign-in is by e-mail, verified by
  code; self sign-up is off, so an operator creates accounts. Callback and sign-out URLs are each
  app's host and `http://localhost:5173/`.
- **Tokens in the browser.** Access, ID and refresh tokens live in `sessionStorage` (one tab, gone
  when it closes). The app refreshes the access token shortly before it expires. Every request from
  `web/src/api/` carries `Authorization: Bearer <access token>`.
- **The API checks access tokens, not ID tokens.** A FastAPI dependency (`require_user`) verifies
  the RS256 signature against the pool's JWKS (cached; an unknown `kid` refetches once, for key
  rotation), then `iss`, `exp`, `token_use == "access"` and `client_id`. Any failure is 401 with
  `WWW-Authenticate: Bearer`. Every write route depends on it; reads do not.
- **Configuration at runtime.** The api task gets `PLATFORM_COGNITO_REGION`,
  `PLATFORM_COGNITO_USER_POOL_ID`, `PLATFORM_COGNITO_CLIENT_ID` and `PLATFORM_COGNITO_DOMAIN` from
  Terraform. The web app reads them from `GET /api/auth/config`, so its image is built once with no
  build-time variables. None of these values is secret.
- **The verified e-mail.** Access tokens carry no e-mail, so the API asks the pool's `userInfo`
  endpoint with the caller's token, checks it answers for the same `sub` with `email_verified`,
  and caches the e-mail per user for five minutes. An unverified e-mail is 403. `GET /api/me`
  returns `sub`, `username`, `email`, `groups` and `scopes`.
- **Three modes, chosen once at start-up by `PLATFORM_AUTH_MODE`.** `cognito` is set by Terraform
  in production; `cognito` with any `PLATFORM_COGNITO_*` missing stops the start-up. `dev` lets
  every request through as `PLATFORM_DEV_USER_EMAIL` (default `dev@localhost`), with no token, for
  local work: Compose and `make dev-platform-api` default to it, and the web app shows the dev user
  instead of a sign-in button. `disabled`, the default when nothing is set, still serves reads but
  answers every write 503 "authentication is not configured": a deploy that lost its configuration
  fails closed, never open.

## Alternatives considered
- **Auth0, Clerk or another hosted identity vendor**: polished sign-in UI and SDKs, but a new
  vendor and account, and a dashboard outside Terraform.
- **Our own users table with password hashing and sessions**: full control, but we would own
  password storage, reset e-mails, lockout and MFA, the parts most often done wrong.
- **ALB authentication (`authenticate-cognito` listener action)**: no frontend code, but it
  authenticates every path, including the public reads, and passes identity in an ALB-specific
  header the API would have to trust, with nothing to run locally.
- **AWS Amplify libraries in the web app**: they do the PKCE flow for us, but add a large
  dependency tree for about 150 lines of standard OAuth code we can test directly.
- **Tokens in an httpOnly cookie set by the API (backend-for-frontend)**: safer against XSS, but
  needs a client secret, a server-side token exchange and CSRF protection. A larger change; worth it
  if the app ever handles data that is not public.
- **Verify ID tokens in the API**: they carry `email`, but they are meant for the client. Access
  tokens are what OAuth scopes and Cognito revocation apply to.

## Consequences
- A script injected into the page could read the tokens from `sessionStorage`. The app renders no
  user HTML and the data is public, so we accept it for now; the cookie alternative above is the way
  out.
- Each new user costs one `userInfo` call to Cognito, then none for five minutes. If Cognito is
  unreachable, writes answer 503. The web app shows the e-mail of the ID token, for display only;
  authorization never reads the ID token.
- `PLATFORM_AUTH_MODE=dev` anywhere but a laptop would let anyone write as the dev user. Terraform
  sets `cognito` in production, the API refuses to start in dev mode on ECS (it sees
  `ECS_CONTAINER_METADATA_URI*`), and it logs a warning whenever dev mode is on.
- Revocation is not instant: a token revoked at sign-out still verifies offline until it expires
  (at most 60 minutes), and a cached e-mail is trusted for up to five minutes. A refused `userInfo`
  call (401/403) is a 401 for the caller; a Cognito outage is a 503.
- `http://localhost:5173/` is an allowed redirect of the production client, so developers can sign
  in against the real pool. A local process listening there could receive an authorization code;
  PKCE makes it useless without the verifier, which never leaves the browser tab that started the
  sign-in. Set `cognito_local_redirect_urls = []` to close it.
- Accounts are made by an operator (`aws cognito-idp admin-create-user`, see `infra/README.md`).
  Opening self sign-up is a one-line Terraform change.
- The first `terraform apply` after release creates the pool, the client and the managed login
  domain, and registers a new api task definition revision with the four variables; CI's next
  deploy starts from it (ADR-0017).
- Deleting the pool deletes every account. `deletion_protection` is on.
- Checks: `tests/platform/test_auth.py` (valid, bad signature, expired, ID token, other client,
  unknown key, unverified e-mail, dev mode, not configured), the web tests in `apps/platform/web/src/api/cognito.test.ts` and `features/auth/AuthControl.test.tsx`, and
  `terraform validate`.
