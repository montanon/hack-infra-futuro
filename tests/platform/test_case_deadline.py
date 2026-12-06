"""``GET /api/cases``: a live or simulation case's next deadline, the last day of its earliest open
participation window, and the días hábiles left until it (the kernel's calendar, ADR-0031)."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from hif_db.models import Expediente, ParticipationProcess, Project, SeiaCase
from platform_api.api.routers.participation import utc_now
from platform_api.services import cases, participation
from platform_api.services import seia_fsm_gen as fsm

# Sunday 2026-12-06, noon in Santiago. Tuesday 2026-12-08 is a holiday (Inmaculada Concepción).
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 6)


def pin(client: TestClient, now: datetime) -> date:
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: now
    return now.astimezone(participation.CHILE).date()


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:7301", name="Línea Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=7301, name="Línea Sintética EIA", instrument="EIA")
    session.add(expediente)
    session.flush()
    return expediente


@pytest.fixture
def opened(session: Session, expediente: Expediente) -> Callable[[str], SeiaCase]:
    def open_(mode: str) -> SeiaCase:  # an EIA, as its expediente: its PAC is open from admission (pac_open)
        return cases.open_case(
            session, expediente_id=expediente.id, mode=mode, state=fsm.State.ADMITTED, facts={"is_eia"}
        )

    return open_


def window(session: Session, expediente: Expediente, opens: date, closes: date, rnd: int = 1) -> None:
    session.add(
        ParticipationProcess(expediente_id=expediente.id, kind="pac", round=rnd, opens_on=opens, closes_on=closes)
    )
    session.flush()


def listed(client: TestClient, case: SeiaCase) -> dict[str, Any]:
    [row] = [r for r in client.get("/api/cases").json() if r["id"] == case.id]
    return dict(row)


@pytest.mark.parametrize("mode", ["live", "simulation"])
def test_an_open_window_gives_its_last_day_and_the_dias_habiles_left(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase], mode: str
) -> None:
    pin(client, NOW)
    case = opened(mode)
    window(session, expediente, TODAY - timedelta(days=5), date(2026, 12, 20))

    row = listed(client, case)

    # Mon 7, Wed 9 to Fri 11, Mon 14 to Fri 18: 9 días hábiles (the 8th is a holiday).
    assert (row["next_deadline"], row["business_days_left"]) == ("2026-12-20", 9)


def test_the_earliest_open_window_is_the_deadline(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, NOW)
    case = opened("live")
    window(session, expediente, TODAY - timedelta(days=5), date(2027, 1, 20), rnd=1)
    window(session, expediente, TODAY - timedelta(days=1), date(2026, 12, 10), rnd=2)
    window(session, expediente, TODAY - timedelta(days=60), TODAY - timedelta(days=30), rnd=3)  # already closed

    assert listed(client, case)["next_deadline"] == "2026-12-10"


def test_a_window_closed_by_its_dates_gives_no_deadline(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, NOW)
    case = opened("live")
    window(session, expediente, TODAY - timedelta(days=40), TODAY - timedelta(days=1))

    row = listed(client, case)

    assert (row["next_deadline"], row["business_days_left"]) == (None, None)


def test_a_window_the_sea_closed_gives_no_deadline(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, NOW)
    case = opened("simulation")
    window(session, expediente, TODAY - timedelta(days=5), TODAY + timedelta(days=20))
    assert listed(client, case)["next_deadline"] is not None

    cases.apply_event(
        session, case.id, fsm.Event.CLOSE_PAC, fsm.Actor.SEA, idempotency_key="close-pac", occurred_at=NOW
    )

    row = listed(client, case)
    assert (row["next_deadline"], row["business_days_left"]) == (None, None)


def test_a_replay_case_gives_no_deadline(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, NOW)
    case = opened("replay")
    window(session, expediente, TODAY - timedelta(days=5), date(2026, 12, 20))

    row = listed(client, case)

    assert (row["next_deadline"], row["business_days_left"]) == (None, None)


def test_a_deadline_today_leaves_zero_dias_habiles(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, datetime(2026, 12, 7, 15, 0, tzinfo=UTC))  # Monday
    case = opened("live")
    window(session, expediente, date(2026, 12, 1), date(2026, 12, 7))

    assert (listed(client, case)["next_deadline"], listed(client, case)["business_days_left"]) == ("2026-12-07", 0)


def test_today_is_the_date_in_chile_not_in_utc(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, datetime(2026, 12, 8, 1, 0, tzinfo=UTC))  # still Monday the 7th, 22:00 in Santiago
    case = opened("live")
    window(session, expediente, date(2026, 12, 1), date(2026, 12, 7))

    row = listed(client, case)

    assert (row["next_deadline"], row["business_days_left"]) == ("2026-12-07", 0)


def test_a_window_with_no_last_day_and_a_case_with_no_expediente_give_no_deadline(
    client: TestClient, session: Session, expediente: Expediente, opened: Callable[[str], SeiaCase]
) -> None:
    pin(client, NOW)
    case = opened("live")
    session.add(ParticipationProcess(expediente_id=expediente.id, kind="pac", round=1, opens_on=TODAY, closes_on=None))
    draft = cases.open_case(session, project_id=expediente.project_id, mode="simulation", state=fsm.State.IDEA)

    assert (listed(client, case)["next_deadline"], listed(client, draft)["next_deadline"]) == (None, None)


def test_the_list_reads_deadlines_in_a_constant_number_of_queries(client: TestClient, session: Session) -> None:
    """Deadlines for the whole page come from one windows query and one history query, not two per row."""
    pin(client, NOW)

    def add_live_case(seia_id: int) -> None:
        project = Project(key=f"seia:{seia_id}", name=f"Proyecto {seia_id}")
        session.add(project)
        session.flush()
        exp = Expediente(project_id=project.id, seia_id=seia_id, name=f"Expediente {seia_id}", instrument="EIA")
        session.add(exp)
        session.flush()
        cases.open_case(session, expediente_id=exp.id, mode="live", state=fsm.State.ADMITTED, facts={"is_eia"})
        window(session, exp, TODAY - timedelta(days=5), date(2026, 12, 20))

    def count_queries() -> int:
        seen: list[str] = []

        def record(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
            seen.append(statement)

        engine = session.get_bind().engine
        event.listen(engine, "before_cursor_execute", record)
        try:
            rows = client.get("/api/cases").json()
        finally:
            event.remove(engine, "before_cursor_execute", record)
        assert all(r["next_deadline"] == "2026-12-20" for r in rows if r["mode"] == "live")
        return len(seen)

    add_live_case(7401)
    baseline = count_queries()
    for seia_id in range(7402, 7408):
        add_live_case(seia_id)
    assert count_queries() == baseline
