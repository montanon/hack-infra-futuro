"""Datacenter ST5 (DIA, id_expediente 2161802015) as kernel steps, from the public record (HIF-22).

Every step cites its document as the corpus gives it: `.agents/skills/corpus/seia/benchmark-cases.md`
§2 (timeline, "ST5 in numbers") and `participation.md` (official, read 2026-12-05). It needs no
private data. The demo seeds a richer version of the same case, replayed from the full record
(`scripts/seia_replay/seed.py`, HIF-155): this fixture is the public subset the tests pin.

Agency pronouncements, publications and all but the first of the 16 PAC requests are left out:
none of them moves the case. Every act is before Ley 21.850, so each carries `law_before_21850`
(ADR-0033).

Facts the corpus does not state, assumed so the kernel's guards hold (each is what the record's
outcome implies, not a fact read in it): `no_art_11_effect` (a DIA the SEA admitted and approved),
`pac_due`, `pac_unopened` (its first PAC) and `pac_period_lapsed` (the corpus infers the PAC opened), `icsara_rounds_left` (a second
ICSARA was issued), `participation_closed` from the Adenda on (the record's PAC end, 2024-08-22).
"""

from dataclasses import dataclass
from datetime import date

from platform_api.services.seia_fsm_gen import Actor, Event


@dataclass(frozen=True)
class TimelineStep:
    day: date
    event: Event
    actor: Actor
    facts: frozenset[str]
    source: str  # the document, as the corpus names it


def _facts(*names: str) -> frozenset[str]:
    return frozenset({"is_dia", "law_before_21850", *names})


CORPUS = "corpus seia/benchmark-cases.md §2"

ST5: tuple[TimelineStep, ...] = (
    TimelineStep(
        date(2024, 4, 11),
        Event.FILE_DIA,
        Actor.TITULAR,
        _facts("no_art_11_effect"),
        "corpus seia/expediente-anatomy.md: DIA form, idDocumento=2161802019, filed 2024-04-11",
    ),
    TimelineStep(date(2024, 4, 18), Event.ADMIT, Actor.SEA, _facts(), f"{CORPUS}: admitted, Res. 202413001177"),
    TimelineStep(
        date(2024, 5, 28),
        Event.REQUEST_PAC,
        Actor.CITIZEN,
        _facts(),
        f"{CORPUS}: the first of 16 PAC requests from natural persons (2024-05-28 to 06-14)",
    ),
    TimelineStep(
        date(2024, 6, 3),
        Event.ISSUE_ICSARA,
        Actor.SEA,
        _facts("icsara_rounds_left"),
        f"{CORPUS}: ICSARA No. 202413103279",
    ),
    TimelineStep(
        date(2024, 7, 5),
        Event.OPEN_PAC,
        Actor.SEA,
        _facts("pac_due", "pac_unopened"),
        f"{CORPUS}: resolution deciding the PAC requests, No. 202413001287 (opens the PAC)",
    ),
    TimelineStep(
        date(2024, 8, 23),
        Event.PAC_PERIOD_ENDS,
        Actor.CLOCK,
        _facts("pac_period_lapsed"),
        f"{CORPUS}, ST5 in numbers: 'Fin Participación Ciudadana 2024-08-22' (the day after it)",
    ),
    TimelineStep(
        date(2024, 11, 11), Event.FILE_ADENDA, Actor.TITULAR, _facts("participation_closed"), f"{CORPUS}: Adenda"
    ),
    TimelineStep(
        date(2024, 12, 16),
        Event.ISSUE_ICSARA,
        Actor.SEA,
        _facts("icsara_rounds_left", "participation_closed"),
        f"{CORPUS}: ICSARA complementario No. 202413103678",
    ),
    TimelineStep(
        date(2025, 3, 18),
        Event.FILE_ADENDA,
        Actor.TITULAR,
        _facts("participation_closed"),
        f"{CORPUS}: Adenda complementaria",
    ),
    TimelineStep(date(2025, 4, 10), Event.ISSUE_ICE, Actor.SEA, _facts("participation_closed"), f"{CORPUS}: ICE"),
    TimelineStep(
        date(2025, 4, 30),
        Event.QUALIFY_FAVOURABLY,
        Actor.SEA,
        _facts("participation_closed"),
        f"{CORPUS}: RCA 202513001172, approved",
    ),
)

# The record's own clock (corpus §2, "ST5 in numbers": e-SEIA Plazos view)
EVALUATION_DEADLINE = date(2025, 4, 21)  # "Plazo Evaluación"
DIAS_LEGALES = 78  # "78 legales"
PAC_ENDED = date(2024, 8, 22)  # "Fin Participación Ciudadana"
