"""HIF-164: the demo database's check passes on a built demo database and fails loudly on what is missing."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Expediente, ParticipationProcess, Project
from platform_api.services import cases
from platform_api.services.seia_fsm_gen import Actor, Event, State
from scripts.demo_check import counts
from scripts.seia_replay.demos import current_simulation
from scripts.seia_replay.seed import SIMULATION_DAYS
from tests.seia_replay.test_demos import TODAY, seed_all, store_demo_expedientes, write_demo_records


def _expediente(session: Session, seia_id: int, quality: str) -> Expediente:
    project = Project(key=f"seia:{seia_id}", name=f"Proyecto {seia_id}")
    session.add(project)
    session.flush()
    expediente = Expediente(
        project_id=project.id,
        seia_id=seia_id,
        name=project.name,
        location=spatial.point(-70.65, -33.45),
        location_quality=quality,
    )
    session.add(expediente)
    session.flush()
    return expediente


def _import_case(session: Session, expediente: Expediente) -> None:
    """A case opened at the snapshot's status, as ``make import-cases`` opens it: no kernel step."""
    cases.open_case(
        session,
        mode="replay",
        state=State.RCA_FAVOURABLE,
        expediente_id=expediente.id,
        assumption=cases.Assumption("SEIA snapshot 2026-12-02: ESTADO_EVALUACION=Aprobado", f"test:{expediente.id}"),
    )


@pytest.fixture
def built(session: Session, tmp_path: Path) -> Session:
    """A demo database as ``make demo-up`` leaves it, at the test's size, but with no point at sea."""
    _import_case(session, _expediente(session, 1, "surveyed"))
    store_demo_expedientes(session)
    seed_all(session, write_demo_records(tmp_path))
    return session


def _wrong(session: Session, today: date = TODAY) -> list[str]:
    return [c.what for c in counts(session, today) if not c.ok]


def test_a_built_demo_database_passes(built: Session) -> None:
    _expediente(built, 2, "offshore")

    found = counts(built, TODAY)

    assert [c.what for c in found if not c.ok] == []
    by_what = {c.what: c.value for c in found}
    assert (by_what["projects on the map"], by_what["points left off the map as offshore"]) == (1, 1)
    assert by_what["imported cases"] == 1  # the demos' replay cases have steps, so they are not counted


def test_an_empty_database_fails_on_every_count_but_the_missing_cases(session: Session) -> None:
    # 16 counts: the map 2, imported cases 2, each demo 3. An empty database is missing no case.
    assert len(counts(session, TODAY)) == 2 + 2 + 3 * 4
    assert "expedientes in an end state with no case" not in _wrong(session)
    assert len(_wrong(session)) == 15


def test_no_offshore_points_means_the_snapshot_came_before_the_territory(built: Session) -> None:
    assert _wrong(built) == ["points left off the map as offshore"]


def test_a_closed_simulation_window_fails_until_the_demo_is_reseeded(built: Session) -> None:
    later = TODAY + timedelta(days=SIMULATION_DAYS + 1)

    assert _wrong(built, later) == [
        "points left off the map as offshore",
        *(f"{slug}: open PAC windows on the simulation" for slug in ("kimal", "cerrillos", "st5", "edcscl11")),
    ]


def test_a_window_that_has_not_opened_yet_is_not_open(built: Session) -> None:
    # The simulations' windows open today; the real ones closed long ago.
    built.execute(
        update(ParticipationProcess)
        .where(col(ParticipationProcess.opens_on) == TODAY)
        .values(opens_on=TODAY + timedelta(days=1))
    )

    assert "kimal: open PAC windows on the simulation" in _wrong(built)


def test_an_end_state_expediente_left_without_a_case_fails(built: Session) -> None:
    left = _expediente(built, 3, "surveyed")
    left.listing_status = "Aprobado"
    built.flush()

    assert _wrong(built) == ["points left off the map as offshore", "expedientes in an end state with no case"]


def test_a_simulation_window_the_sea_closed_fails_though_its_dates_are_open(built: Session) -> None:
    # J-03: the app reads a window as closed once the case's steps closed it (participation.for_case);
    # demo-check must agree, or it reports ok on a demo whose citizen sees a closed PAC.
    simulation = current_simulation(built, "kimal")
    assert simulation is not None
    cases.apply_event(built, simulation, Event.CLOSE_PAC, Actor.SEA, idempotency_key="test:close-pac")

    assert _wrong(built) == ["points left off the map as offshore", "kimal: open PAC windows on the simulation"]
