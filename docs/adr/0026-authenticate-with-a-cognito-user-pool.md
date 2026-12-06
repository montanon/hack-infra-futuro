# 0026. Authenticate people with an Amazon Cognito user pool; the API checks access tokens
- Status: Proposed
- Date: 2026-12-06
- Linear: HIF-111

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
- **Fail closed.** Without that configuration (local dev, tests) the API still starts and serves
  reads, but a write answers 503 "authentication is not configured". It never accepts a write
  without a verified caller.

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
- `/api/me` cannot return the e-mail from the access token; the web app shows the e-mail from the ID
  token, for display only. Authorization never reads the ID token.
- Accounts are made by an operator (`aws cognito-idp admin-create-user`, see `infra/README.md`).
  Opening self sign-up is a one-line Terraform change.
- The first `terraform apply` after release creates the pool, the client and the managed login
  domain, and registers a new api task definition revision with the four variables; CI's next
  deploy starts from it (ADR-0017).
- Deleting the pool deletes every account. `deletion_protection` is on.
- Checks: `tests/platform/test_auth.py` (valid, bad signature, expired, ID token, other client,
  unknown key, not configured), the web tests in `apps/platform/web/src/api/auth.test.ts`, and
  `terraform validate`.
