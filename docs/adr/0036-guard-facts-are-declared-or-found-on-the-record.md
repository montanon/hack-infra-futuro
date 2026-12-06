# 0036. Record the guard facts the server cannot derive as declarations or findings, by actor, with a source
- Status: Proposed
- Date: 2026-12-06
- Linear: HIF-216 (part of HIF-212, the end-to-end gap map)

## Context
Some of the kernel's guards are facts no date or step can show: `no_art_11_effect` on `file_dia`,
`indigenous_directly_affected` and `indigenous_land_nearby` for the PCPI, `adenda_substantive` and
`new_round_due` for a new participation round, `actor_has_standing` for a citizen's recursos. Since J-25
(#228) a step request carries no facts, and rightly: a client that asserts its own guards can take any
step. Today these facts come only from seed data, so on a case made in the app their buttons show and
always fail. One example: a DIA registered with `POST /api/projects` (HIF-40) can never be filed.

The law says who establishes each fact, and it is not always the SEA:

- **The titular declares** that a DIA's project has no art. 11 effect, under oath, with the antecedents
  that justify it (Ley 19.300 arts. 2 f, 12 bis b and 18). The SEA can only overturn that afterwards: it
  ends the procedure within 30 días (art. 18 bis) or rejects the DIA (art. 19). Source: corpus
  `seia/entry.md`, "Who says a DIA has no art. 11 effect".
- **The SEA finds** what it decides by resolution: that an Adenda changes the project substantially
  (a new PAC round, Ley art. 29 and 30 bis), and that a project directly affects indigenous groups (the
  PCPI, ILO Convention 169 and RSEIA art. 85). Source: corpus `seia/participation.md`.
- **The record shows** some facts once the right step or row exists: `pac_due` on a DIA follows from a
  granted `request_pac`, and a citizen's standing to claim that their observations were not considered
  (Ley art. 20, 29 and 30 bis) follows from an observation they filed in that case's PAC.

## Decision
We will keep facts out of step requests (J-25), and add three sources the server owns:

1. **Derived from the record**, in `case_facts`, like the period facts (ADR-0031): `pac_due` on a DIA
   from a granted `request_pac`, and `actor_has_standing` from the caller's observation in the case's PAC.
2. **Declared by an actor with a step**, when the law makes that actor's own statement the fact: the step
   carries the declaration, and the server records it only for that step and that actor. The first and,
   for now, only declaration is `no_art_11_effect`, made by the titular with `file_dia` (the sworn DIA).
3. **Found by an actor**, as a recorded finding on the case: the fact, who recorded it, when, and its legal
   source, stored and audited like a step, never edited. Only the actor the law names may record it: the SEA
   for `adenda_substantive` and `indigenous_directly_affected`. An evaluador gets a "Registrar antecedente"
   action for these.

One table maps each fact to its source (derived, declared by an actor at a step, or found by an actor)
and its legal citation. A fact with no row cannot be declared or found by anyone. Adding a fact means
adding a row with its source in the corpus first (rule 10).

## Alternatives considered
- **Let the evaluador record any missing fact**: simple, but it lets the SEA assert the titular's sworn
  declaration, and a citizen's standing, which the law does not give it.
- **Let the step request carry facts again, checked against the caller's role**: it reopens J-25. Every
  guard becomes as trustworthy as the role check, and a declaration is no longer tied to the step it was
  made with.
- **Encode the facts in the Lean kernel as steps** (a `declare_no_art_11_effect` step, a `find_...`
  step): faithful, but it multiplies kernel states and transitions for what is data about a step, and
  it is a kernel change during the hackathon freeze.

## Consequences
- A DIA made in the app can be filed. The titular's buttons stop showing moves that always fail, for the
  facts with a row.
- A finding is never edited: a correction is a new finding that supersedes it. The case history shows
  both.
- We must watch that nobody adds a row without its legal source. A test checks that every row in the
  fact-source table cites a source and names an actor, and that a step request carrying facts is still
  refused (`tests/platform/test_case_actor_identity.py`, J-25).
- Not decided here: how the SEA's art. 18 bis termination, which overturns the titular's declaration, is
  modelled. Today it is the kernel step that ends the DIA, and it needs no fact.
