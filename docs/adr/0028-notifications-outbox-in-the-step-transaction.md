# 0028. Write notifications in the case step's transaction and deliver them from a Postgres outbox
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-112 (project "Notifications: tell each user when a case needs them")

- Accepted 2026-12-06 (HIF-186): implemented in `apps/platform/api/platform_api/services/notifications/` and migration `20261206_0013_notifications_users_inbox_outbox.py`.
## Context
A case moves through several hands: the private organisation that submits the project (the
titular), SEA and the agency reviewers, and citizens. Nobody is told when a case changes state
or when it is their turn, so steps wait. The platform must tell each user, in the app and by
email, without losing a notice when a process dies and without sending one twice when a step
or a send is retried.

Facts that shaped the choices:
- A case's state changes only in the case service (ADR-0018, HIF-20). Each change appends one
  `case_event` row with a per-case `seq` and an idempotency key, in one transaction, guarded by
  a compare-and-set on the case's `version`.
- The kernel's table says which actors may fire which events from a state, so "who acts next"
  is computable for every step.
- The platform runs as one API service on ECS Fargate with PostgreSQL (ADR-0017, ADR-0022).
  There is no Redis, no message broker and no worker service.
- Users sign in with a Cognito user pool (HIF-111, whose ADR is in review). Its access tokens carry `sub` but no
  `email` claim. The ID token carries the email.
- Resend's send endpoint takes an `Idempotency-Key` header, so a retried request with the same
  key sends one email.

## Decision
We will write the notices in the same transaction as the step that causes them, and treat
the database as the queue.

**Tables.**
- `app_user`: one row per Cognito `sub`, with the email and name taken from a verified ID token.
- `organization_member`: links users to organisations (a titular company, a SEA office, an
  agency).
- `case_follower`: a user, typically a citizen, who follows a case.
- `case_assignment`: an organisation assigned to a case in a kernel role, beyond the
  expediente's titular and evaluating office.
- `notification`: the in-app inbox. Unique `(user_id, dedup_key)`, where the key names the
  step (`case:{id}:seq:{seq}`), without the notice kind. A retried step, or the fan-out run again
  for it, can therefore never write a second notice for the same user.
- `notification_delivery`: the outbox, one row per notice and channel, unique
  `(notification_id, channel)`. Its `status` is `pending`, `sent`, `failed` or `skipped`, with
  `attempts` and `next_attempt_at`.

**Producer.** The case service writes the notices and their deliveries inside the step's
savepoint, after the compare-and-set succeeds. If the step rolls back, its notices roll back
with it. Cases in `replay` mode and rejected steps notify nobody.

**Worker.** A loop started with the API claims due deliveries with
`SELECT ... FOR UPDATE SKIP LOCKED`. It re-checks the recipient (still active, not opted out,
has an email) and sends through Resend with the delivery id as the idempotency key. A
transient failure is retried after 1, 5, 15 and 60 minutes; the fifth failure marks the
delivery `failed`. Several API tasks can run the loop at once: each row is claimed by one.
The same loop can later run as its own ECS service from the same image.

**Mailers.** `ResendMailer` sends when `RESEND_API_KEY` is set. Otherwise `FileMailer` writes
`.eml` files, so local runs and the demo never email anyone. Tests use a fake.

## Alternatives considered
- **Send from the request, after commit** (best effort): a crash or a provider error between the
  commit and the send loses the notice, and nothing retries it.
- **Derive notices from `case_event` with a cursor**: the bigint `id` is not commit order, so a
  cursor can skip a row that commits late. Per-case `seq` is ordered, but one cursor per case
  is more state than one row per notice.
- **A broker (SQS, Redis) or Celery**: one more service to run and pay for, and still a
  dual write unless an outbox feeds it. Postgres already gives atomicity with the step.
- **Amazon SES**: already on AWS, but sandbox exit and DKIM setup take longer. Resend has an
  idempotency key and a simpler API. The `Mailer` protocol keeps the choice cheap to change.

## Consequences
- A notice exists if and only if its step committed. A send happens at least once and, with the
  provider's idempotency key, once in practice. A crash between Resend's acceptance and our
  commit is covered by the key. Two limits (HIF-115): Resend keeps a key for 24 hours, so a
  retry after a longer outage can send a second copy; and the key includes a hash of the
  payload, so an email whose content changed between attempts (a renamed user) is a new send.
- The worker holds a row lock while it calls Resend. That is fine at this scale. A lease column
  is the next step if sends become slow.
- Fan-out cost grows with the number of members and followers per case, and is paid inside the
  step's transaction.
- Sending real email to people outside the team needs a person's go-ahead (AGENTS §6). Until
  then an allowlist limits who receives it (HIF-121).
- Enforced by tests on real Postgres: the unique keys and CHECKs in
  `tests/db/models/test_notifications.py`, and the fan-out and worker tests in HIF-113 and
  HIF-115.
