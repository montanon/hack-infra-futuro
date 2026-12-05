# Oneleet: security and compliance platform (reference)
- Sources: https://docs.oneleet.com/ (controls, monitors, evidence, policies, risk-management, frameworks-and-requirements, people, vendors, detected-accounts, role-based-access-control, service-keys-and-mcp, audit-logs, notifications, questionnaires, penetration-testing pages), https://api.oneleet.com/api/v1/public/auditor/openapi.json, https://api.oneleet.com/api/v1/public/openapi.json, https://security.oneleet.com/, https://www.oneleet.com/platform, https://www.oneleet.com/frameworks/soc-2/, https://www.oneleet.com/pricing, https://www.oneleet.com/blog/oneleet-mcp, https://www.ycombinator.com/companies/oneleet, https://soc2auditors.org/software/oneleet/
- Last verified: 2026-12-05
- Confidence: second-hand

Confidence is mixed. Facts from Oneleet's docs, its OpenAPI specs and its own live Trust Center
are **official** (read 2026-12-05) and marked so. Company facts (funding, customers, pricing)
come from YC, a directory site and Oneleet's marketing, so the file is **second-hand**.
Marketing mockups on oneleet.com use invented data ("Acme"); only the docs, the API and the
live Trust Center show the real product. We studied it as a model for a multi-party
compliance platform; nothing here is about the SEIA.

## Traps first

- **"Passing" is Oneleet's approval, not the auditor's** (official, docs: controls,
  frameworks). Oneleet's experts review a control before the auditor sees it.
- **Oneleet does not certify.** A partner CPA firm signs the SOC 2 report; an accredited body
  issues ISO 27001 (official, framework pages). No CPA firm is named publicly.
- **Customers do not create controls.** The control catalogue and which frameworks are enabled
  are managed by Oneleet staff (official, docs).
- Integration counts conflict: "400+" and "640+" on marketing pages, about 27 documented
  systems per a directory site (second-hand). Not settled.
- **Not public:** prices (custom quotes only), the logged-in Dashboard, Journey and Program
  screens, the auditor portal UI and the Trust Center admin. No demo videos exist; demos are
  live sales calls.

## The company (second-hand)

Founded 2022, Y Combinator S22; a $33M Series A was announced in October 2025 (directory site
citing press). Claims 2,000+ customers. Pitch: "real security, zero theater": compliance
automation bundled with human pentests, code and attack-surface scanning, a device agent and
MDM, phishing training, a named vCISO and audit coordination, for one custom price.
Frameworks: SOC 2, ISO 27001, ISO 42001, HIPAA, GDPR, PCI DSS, HITRUST, DORA, NIST 800-171 and others.

## Three parties

| Party | Role | Sees and does |
|---|---|---|
| The customer company | Does the work | Connects tools, fixes failing checks, uploads evidence, signs policies |
| Oneleet (a Security Program Manager, SPM, plus experts) | Pre-reviews | Approves controls and evidence before the audit; filters the auditor's requests |
| The audit firm | Decides | Read-only access to controls, evidence, signatures and monitor history; approves per control; issues the report |

## App structure (official, docs screenshot of the admin sidebar)

Dashboard · Integrations · Settings. **Compliance:** Journey, Program (tabs Overview,
Frameworks, Requirements), Monitors, Policies, Evidence, Risk management, Trust center,
Questionnaires, Security training. **Security:** Attack surface, Application security (beta),
Code security, Dependency scanning, Penetration tests, Access reviews. **Organization:**
People, Devices, Vendors. Employees use a separate portal (portal.oneleet.com) to sign
policies, see device status and take training.

## Data model and statuses (official, docs)

| Entity | Key fields | Statuses |
|---|---|---|
| Framework → Requirement | Code such as `CC6.1` | Requirement is met only if it has at least one linked control and all are passing; completion % = passing / linked controls |
| Control | Owner, evidence, checks, review, activity, implementation notes (hidden from auditors) | Not started, In progress, In review, Needs changes, Passing, Failing |
| Check (of a control) | One of four kinds: Monitor, Policy, Integration, Evidence attached | Passing, Failing, In progress, Inactive; only a monitor check can make a control Failing |
| Monitor | Hourly automated test over assets; "How to remediate", rerun, history | Breaching SLA, Alerting, Passing, No applicable assets, Pending, Snoozed, Disabled |
| Evidence | Type link, note, document, image or file (≤ 40 MB); source; date inside the audit period; AI badge | Requests from Oneleet: Upcoming, Ready for review, In review, Approved, Needs changes |
| Policy | Versions (major requires new signatures), audience by group, reviewer | Draft, Waiting for review, Rejected, Published |
| Risk | Impact × likelihood (3×3 or 5×5), response (mitigate, transfer, avoid, accept), residual risk, linked controls, dated immutable snapshots | Needs assessment, Assessed, Archived |
| Vendor | Data inventory, sensitivity levels, risk level (suggested or overridden), questionnaire | Needs details, High, Moderate, Low risk |
| Pentest finding | Probability and impact; decision with a written reason | Open, Ready for review, Risk accepted, Rejected or closed |

Exceptions need a reason: snoozing or disabling a monitor (admin only, with a review date
for disabling) and accepting a pentest risk all require text, are written to the audit log,
and the auditor sees snoozes with their reasons.

## The audit flow (official, auditor OpenAPI 1.0.0)

The audit firm uses its own service key and routes under
`/api/v1/audit-firms/{audit-firm}/audit-portal/`.

**Control review by the auditor:** `OPEN` ⇄ `PENDING_EVIDENCE` (set automatically when the
auditor raises an evidence request) → `APPROVED`; `reopen` returns to `OPEN`.

**Evidence request from the auditor, mediated by the SPM:** `PENDING_SPM_REVIEW` →
`REJECTED_BY_SPM` (with a reason) or `AWAITING_EVIDENCE` → `EVIDENCE_SUBMITTED` →
`EVIDENCE_APPROVED` or `CHANGES_REQUESTED` → `CLOSED` when the firm approves the control.
Side exits: `WITHDRAWN` (only before `AWAITING_EVIDENCE`, irreversible) and
`EVIDENCE_REQUEST_REMOVED`. Transitions are kept as history; each request has a message thread.

Also: an audit list (client, framework, audit type, stage, status, observation period),
assignment of main and additional auditors, an audit-wide message thread with @mentions, and
an async ZIP snapshot of the whole audit (evidence, messages, risk assessment, access reviews,
pentest reports, vendor register).

## Trust Center (official, Oneleet's own page, security.oneleet.com, read in a browser)

Public page "Monitored and Powered by Oneleet", with "Updated N minutes ago". Tabs:
Compliance, Documents, Security Controls, Subprocessors, Vulnerability Disclosure Program.
- Compliance: status per framework (on 2026-12-05: SOC 2 Type 2 "In progress", ISO 27001
  "Certified"), featured documents, and about 90 controls written in plain language and
  grouped in about 10 domains (access control, data management, disaster recovery, email,
  endpoint, infrastructure, monitoring and incident response, organizational, risk...), each
  marked as passing. Controls can be filtered by framework; each shows a description and the
  frameworks it satisfies.
- Documents: name, access (Public or Restricted), "Request access". Visitors are emailed when a
  request is approved or denied; how approval works is **not in docs**.
- Subprocessors: cards with purpose, location flags and a PII tag; export.

## SLAs, notifications, questionnaires (official, docs and API schema)

- **SLAs** are hours per type: critical, high, medium, low and informational severity, plus
  policy signing, training, vendor assessment, risk assessment and access review. An SLA
  deadline = time the asset started alerting + the workspace's hours; "at risk" warnings come
  before a breach. The breach formula beyond that is **not in docs**.
- **Notifications**: email and Slack per event type; some emails are batched (sent after 15
  minutes without a new event, at most 30 minutes after the first); a periodic digest (daily
  to monthly, biweekly by default). Precedence: admin disable > member preference > workspace
  default > built-in. Auditor notifications are always on.
- **Questionnaires**: upload a CSV → AI autofill (usually under 5 minutes) → answers marked
  "Need review" (draft with a rationale citing sources) or "Need answer" (shown as Unknown,
  never guessed) → accept or edit → complete and export.

## API and MCP (official, docs)

REST API at `https://api.oneleet.com` with published OpenAPI specs (main and auditor);
service keys with `READ_`/`WRITE_` scopes and expiry (default 90 days); an MCP server at
`https://api.oneleet.com/mcp` where read tools run freely and write tools ask for
confirmation. CSV exports on most lists; audit-log export as JSONL. **No webhooks documented.**
Role-based access: system roles (Admin, Member, Auditor) plus custom organisation roles built
from read and write permissions per product area.

## Patterns we reference (team selection, recommendation)

1. One control satisfies many frameworks ("map once, comply with many").
2. Status is continuous: hourly checks, "updated N minutes ago", not a one-off snapshot.
3. Three parties: the doer, a pre-reviewer whose approval means "verified", and an independent
   certifier with its own read-only role and API.
4. Evidence is a first-class object with source, date, period, mapping and review state.
5. Requests are threads with a state machine and history; a mediator filters them.
6. Every exception carries a written reason, visible to the certifier.
7. A public projection of the private programme (Trust Center), in plain language.
8. AI drafts, a person approves; unknowns are shown as unknown, never guessed.
9. Every failure comes with "how to remediate".
