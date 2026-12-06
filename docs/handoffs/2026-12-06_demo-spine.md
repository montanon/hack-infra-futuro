# Hand-off: a proposed demo spine, one ST5 thread through three parties (2026-12-06 00:00)

> **A proposal, not an instruction.** This hand-off is a suggestion and a reference for the team to discuss, adapt or reject. Nothing in it is decided. The Linear issues it names are a possible breakdown, not assigned work.

## State

**No code changed.** This hand-off records a proposal from one working session. A possible breakdown sits in Linear under **HIF-87** (project P-HIF-1), in Backlog, unassigned, in this suggested order:

| Order | Issue | What | Size |
|---|---|---|---|
| 1 | HIF-88 | Pick three real ST5 threads; recount the script's figures | 30 min |
| 2 | HIF-89 | `st5-threads.json` fixture, built by a script from the corpus gold CSVs | 1–2 h |
| 2 | HIF-90 | Kernel endpoint: allowed moves for a state and an actor, with `legal_source` | 1 h |
| 3 | HIF-91 | Thread panel in the project card (ST5 only): role switch, three dated stops | 2 h |
| 3 | HIF-92 | Match a typed worry to labelled rows: one AI call, cached demo worries, keyword fallback | 1–2 h |
| 4 | HIF-93 | Draft observation from a template (cut first) | 1 h |
| 5 | HIF-94 | Rehearsal: freeze 06:00, cold reads, five timed runs, recorded fallback | — |
| — | HIF-95 | **Needs a person:** `USUARIO` column in the public seed CSV may be personal data | — |

Rows with the same order number can run in parallel. **HIF-87** holds the full rationale, the facts to get right, the 90-second script and the judges' likely objections. Read it first.

## What the proposal says

- **The demo could follow one real question a neighbour asked about Datacenter ST5 (Pudahuel)**, through three roles: vecino, evaluador (SEA or an agency) and titular.
  - Reason: "three journeys" read as "e-SEIA with AI". The three parties never share a surface, so following one thread across them is the novel part (P-HIF-1's problem statement).
- **The case would be ST5, not Kimal.** ST5 is the only case with data for all three roles:
  - citizen threads in the second ICSARA;
  - all round-1 observations attributed to their agency;
  - every Adenda answer labelled;
  - a full dated timeline.

  It is also an urban DIA. Sources on `origin/seba`: `.agents/skills/corpus/seia/benchmark-cases.md`, `gold-st5-*.md`, `gold/st5-*.csv`.
- **It would leave out of the demo:**
  - Kimal;
  - the pre-filing journey (J1);
  - the agent panel;
  - the counterfactual "what if" replay;
  - live chapter retrieval;
  - any Lean explanation beyond one clause.
- **Ideas discussed and dropped in the session, and why:**
  - **Letting a user try illegal moves to show the kernel refusing them.** Users have no reason to break the law; the refusal is a safeguard, not a feature.
  - **Cinematic concept screens.** They were a second product that can't ship by the freeze.

## Next steps, if the team takes it up

1. **HIF-88:** open `gold/st5-icsara2.csv` on `origin/seba` and pick the three threads. Post the row ids on HIF-87.
2. In parallel, start **HIF-89** and **HIF-90**.

## Traps

- **ST5 is a DIA.** Participation is Ley 19.300 **art. 30 bis, 20 días**, not art. 29. That PAC was opened is *inferred* in the corpus.
- **The kernel does not compute deadlines.** It says who may do what, with the article. Dates come from the Plazos view in `benchmark-cases.md`.
- **Neighbours never raised dust in the data; only agencies did.** Choose the demo worry from the citizen threads.
- **The count of unanswered citizen threads is disputed.** One count gives 9 of 20; another gives 17 `unanswered_request` labels across all threads. Recount before it goes on screen.
- **Every label is model-labelled with no human review.** Say so on screen.
- **Never show PAC request letters or agency letters.** ICSARA and DIA text from `data/seia` (ADR-0014) stays out of the public repository unless a person agrees.
- **In zsh, write `"${B}:path"` in `git show`.** `$B:a…` is read as a modifier and breaks the command.
