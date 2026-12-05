# What to look for, by kind of task

Lists for step 3 of the skill. Pick the items the context of step 1 needs; if the task fits no
section, use the six axes as they are. Adapted from BipBop Labs' `research-first` (MIT).

## Software (a feature, a library, an API design)

**Define first:** language, framework and exact versions (`.agents/skills/corpus/stack/versions.md`),
where it runs, and security or compliance constraints.

**Mandatory:** protocol and format specifications (RFCs, W3C, WHATWG); compliance that touches
code, such as PCI DSS for payments, Chile's personal-data law and accessibility (WCAG).

**Guidance and practice:**
- What this repository already does in similar cases, searched before the internet, and the
  ADRs that constrain it (layers, ADR 0003; generated API types, ADR 0004).
- The official docs and changelog of the pinned version, not the latest.
- OWASP Cheat Sheets and ASVS for authentication, user input, secrets and permissions.
- A maintained library that already solves the problem: recent activity, licence, adoption.
- Reference implementations: their code, tests and the PRs that changed them, found by API
  names, error messages or config file names.

**What goes wrong:** open issues and CVEs of candidate libraries; public postmortems of the same
kind of system; why people abandoned a popular approach; closed issues and reverts in projects
that built the same thing. For retries, duplicates or concurrency on money or state, consider a
TLA+ model (skill `tla-spec`).

## A sponsor or third-party API (Payku, Croma, ElevenLabs, Firecrawl, ...)

**Define first:** which calls the feature needs, sandbox or production (sandbox until a person
says otherwise, AGENTS.md §7), and whether money moves.

**Look in order:** the corpus entry for the sponsor (`.agents/skills/corpus/sponsors/`); the
provider's own docs, OpenAPI spec or `llms.txt`; their official SDK and its tests; public
repositories that call the same endpoints (search the endpoint path or header name).

**What goes wrong:** webhook retries and duplicates (idempotency, `specs/webhook_idempotency/`),
signature checks, rate limits, sandbox and production differences, timeouts. New facts go to
the corpus with `corpus-ingest`.

## SEIA and Chilean regulation

**Define first:** which instrument (DIA or EIA), which stage, which actor (proponent, SEA,
community, SMA), and the date the rule must hold on.

**Look in order:** the corpus topic `.agents/skills/corpus/seia/`; the law and regulation text
(Ley 19.300 and the SEIA regulation) and SEA's official guides; then expert analysis. Check the
date: reforms change deadlines and procedures, and the corpus lists pending ones.

**What goes wrong:** citing a repealed or reformed rule, mixing DIA and EIA deadlines, treating
a guide as the law. Say in one line that the brief is not legal advice.

## Processes and policies (onboarding, incidents, approvals)

**Define first:** the team size, who runs the process, and the law that applies.

**Guidance and practice:** recognised frameworks (ISO, NIST, the sector's standard); public
handbooks of comparable organisations; this repository's own process (`AGENTS.md`, the skills,
the ADRs): a new process must fit the existing ones.

**What goes wrong:** processes copied from much larger organisations; steps without an owner;
rules nobody can follow, so nobody does.
