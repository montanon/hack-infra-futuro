"""A recurso the record shows admitted was brought in time, whatever the RCA's date says.

Found replaying Kimal (2160211381): the RCA of 2025-11-13, whose 30 días hábiles end on 2025-12-29; the
citizens' reclamación of 2026-01-06, which the SEA admitted. A PAC observer's 30 días run from their own
notification of the RCA (Ley 19.300 arts. 20, 29), a date the replay does not have. Since HIF-215 the
period's facts came from the RCA's date alone, so the replay refused a recurso the SEA had admitted, and
`make demo-up` failed on the private data.

A replayed step (one with its record's date, ``occurred_at``) keeps the in-time fact its record states. A
live step never has ``occurred_at`` and its facts are never read (J-25), so it is still judged by the dates.
"""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Expediente, Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

S, E, A = fsm.State, fsm.Event, fsm.Actor
IN_TIME = "within_reclamacion_period"


def _at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 15, tzinfo=UTC)


@pytest.fixture
def decided(session: Session) -> SeiaCase:
    project = Project(key="seia:2160", name="Línea Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=2160, name="Línea Sintética EIA", instrument="EIA")
    session.add(expediente)
    session.flush()
    case = cases.open_case(session, expediente_id=expediente.id, mode="replay", state=S.ICE_ISSUED, facts={"is_eia"})
    cases.apply_event(
        session, case.id, E.QUALIFY_FAVOURABLY, A.SEA, idempotency_key="rca", occurred_at=_at(date(2025, 11, 13))
    )
    cases.apply_event(
        session,
        case.id,
        E.FILE_RECLAMACION,
        A.TITULAR,
        idempotency_key="rec-titular",
        occurred_at=_at(date(2025, 12, 28)),
    )
    return case


def test_a_recorded_reclamacion_the_sea_admitted_is_in_time(session: Session, decided: SeiaCase) -> None:
    case = cases.apply_event(
        session,
        decided.id,
        E.FILE_RECLAMACION,
        A.CITIZEN,
        idempotency_key="rec-vecinos",
        facts={"actor_has_standing", IN_TIME},
        occurred_at=_at(date(2026, 1, 6)),
    )
    assert case.state == S.RECLAMACION_ON_FAVOURABLE.value


def test_a_live_late_reclamacion_is_still_refused_whatever_the_caller_says(session: Session, decided: SeiaCase) -> None:
    with pytest.raises(cases.StepRejectedError, match=IN_TIME):
        cases.apply_event(
            session,
            decided.id,
            E.FILE_RECLAMACION,
            A.CITIZEN,
            idempotency_key="rec-tarde",
            facts={"actor_has_standing", IN_TIME},
        )
