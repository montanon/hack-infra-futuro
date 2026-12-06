# 0037. Record the guard facts the server cannot derive as declarations or findings, by actor, with a source
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-216 (part of HIF-212, the end-to-end gap map)

## Context
Some of the kernel's guards are facts that no date and no other step settles:
- `no_art_11_effect` on `file_dia`;
- `pac_due` on `open_pac`;
- `indigenous_directly_affected` and `indigenous_land_nearby` for the PCPI and its meetings;
- `adenda_substantive` and `new_round_due` for a new participation round;
- `actor_has_standing`, `actor_directly_affected`, `actor_filed_reclamacion` and
  `actor_requested_invalidacion` for the recursos of a citizen or a titular.

Since J-25 (#228) a step request carries no facts, and rightly: a client that asserts its own guards
can take any step. Today these facts come only from seed data, so on a case made in the app their
buttons show and always fail. For example, a DIA registered with `POST /api/projects` (HIF-40) can
never be filed.

The law says who establishes each fact, and it is not always the SEA:

- **The titular declares** that a DIA's project has no art. 11 effect. It does so under oath, with the
  antecedents that justify it (Ley 19.300 arts. 2 f, 12 bis b and 18). The SEA can only overturn that
  afterwards: it ends the procedure within 30 días (art. 18 bis) or rejects the DIA (art. 19). Source:
  corpus `seia/entry.md`, "Who says a DIA has no art. 11 effect".
- **The SEA finds** what it decides by resolution. A DIA's PAC is due only when it orders one, which
  needs both a valid request (2 organisations or 10 natural persons, within 30 días) and environmental
  burdens (Ley art. 30 bis). A citizen's `request_pac` step is the request, not the order. The SEA also
  finds that an Adenda changes the project substantially (a new round, Ley arts. 29 and 30 bis), and that
  a project directly affects indigenous groups (the PCPI, ILO Convention 169, RSEIA art. 85). Source:
  corpus `seia/participation.md`.
- **The record shows** who brought which recurso: `actor_filed_reclamacion` and
  `actor_requested_invalidacion` are steps of the caller in the case's history.
- **Standing is not one fact.** `actor_has_standing` guards recursos with different tests:
  - The reclamación for observations not considered (Ley 19.300 arts. 20, 29 and 30 bis) belongs to
    whoever filed observations in the PAC, which the record shows.
  - Reposición and invalidación (Ley 19.880 arts. 53 and 59) belong to an *interesado* (art. 21), which
    only the deciding authority settles. Source: corpus `seia/appeals-and-rca.md`.

## Decision
We will keep facts out of step requests (J-25), and add two sources the server owns:

1. **Derived from the record**, in `case_facts`, like the period facts (ADR-0031):
   - `actor_filed_reclamacion` and `actor_requested_invalidacion`, from the caller's own steps;
   - `actor_has_standing` for the reclamación of arts. 20, 29 and 30 bis, from the caller's observation in
     the case's PAC.
2. **Stated by an actor with the step that rests on it**, when the law makes that actor's statement or
   finding the fact. The step carries it, the server accepts it only from that actor with that step, and
   it is kept in the step's guards, never stored on the case. Each of these facts guards one step only:
   - the titular **declares** `no_art_11_effect` with `file_dia` (the sworn DIA);
   - the SEA **finds** `pac_due` with `open_pac`, only after a `request_pac` in the case (its order);
   - the SEA finds `adenda_substantive` with `open_new_participation_round`;
   - the SEA finds `indigenous_directly_affected` with `open_pcpi`, and `indigenous_land_nearby` with
     `hold_indigenous_meetings` (RSEIA arts. 85 and 86).

   `new_round_due` is derived instead: an EIA, or a DIA that had its PAC (RSEIA arts. 92 and 96). No
   request may state it; the replay of a real expediente, whose PAC may predate its history, still does. A case
   view lists, with each move, what the actor may state with it (`declarable`), so the screen can ask.

One table maps each fact, and for `actor_has_standing` each recurso, to its source and its legal
citation. A fact with no row cannot be declared or found by anyone. Adding a fact means adding a row with
its source in the corpus first (rule 10).

Standing for reposición and invalidación (*interesado*) and `actor_directly_affected` for a revisión are
**not decided here**. Their steps stay unavailable on cases made in the app until they are, which is no
worse than today.

## Alternatives considered
- **Let the evaluador record any missing fact**: simple, but it lets the SEA assert the titular's sworn
  declaration, and a citizen's standing, which the law does not give it.
- **Let the step request carry facts again, checked against the caller's role**: it reopens J-25. Every
  guard becomes as trustworthy as the role check, and a declaration is no longer tied to the step it was
  made with.
- **Derive `pac_due` from the first `request_pac`**: it would open a DIA's PAC on one person's request,
  where the law needs 2 organisations or 10 people plus the SEA's finding of burdens.
- **Store each SEA finding as its own record**, with a "Registrar antecedente" action, before the step:
  it shows a finding the SEA has not acted on yet, but it needs a table, a migration and a screen. A
  finding no step rests on changes nothing, and each of these facts guards one SEA step only.
- **Encode the facts in the Lean kernel as steps** (a `declare_no_art_11_effect` step, an `order_pac` step):
  faithful, but it multiplies kernel states and transitions for what is data about a step. It is also a
  kernel change during the hackathon freeze. An `order_pac` step may still be the better model later.

## Consequences
- A DIA made in the app can be filed, a DIA's PAC can be ordered and opened, and a citizen who filed
  observations can bring the reclamación. The other buttons that always fail stop showing for the facts
  with a row.
- A statement is part of its step and, like the step, never edited. The case history shows it in the
  step's guards.
- `actor_has_standing` becomes per recurso. The kernel keeps one fact name, so the server computes it
  for the step being taken.
- **Needed first for the facts derived per caller:** a stored step (`case_event`) records the kernel
  role (`actor`) and an optional `party_id`, not who took it. To derive "this caller filed the
  reclamación" or "this caller sent observations", each step and each observation must record its
  caller. That means a migration. **Decided (2026-12-06): each step records the Cognito subject (`sub`)
  of the login that sent it.** It is the simplest, it works with today's logins, and a `party` can link to
  it later. The stated facts don't need it.
- We must watch that nobody adds a row without its legal source. A test checks that every row cites a
  source and names an actor, and that a step request carrying facts is still refused
  (`tests/platform/test_case_actor_identity.py`, J-25).
- Not decided here: how the SEA's art. 18 bis termination, which overturns the titular's declaration, is
  modelled. Today it is the kernel step that ends the DIA, and it needs no fact.
