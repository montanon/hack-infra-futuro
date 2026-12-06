"""HIF-140: a case's participation windows, and a citizen filing an observation in an open one."""

from datetime import UTC, date, datetime, timedelta

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event as sa_event
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CitizenObservation, Document, Expediente, ParticipationProcess, Party, Project, SeiaCase
from hif_db.repositories.participation import FiledObservation, ParticipationRepository
from hif_db.service import get_db
from platform_api.api.auth import get_authenticator
from platform_api.api.routers.participation import utc_now
from platform_api.main import create_app
from platform_api.services import cases, participation
from platform_api.services import seia_fsm_gen as fsm
from tests.platform.cognito_fake import FakePool
from tests.platform.conftest import SessionBoundService

# 15:00 UTC on 2026-12-06 is noon in Santiago: the same date on both sides.
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)


@pytest.fixture
def pinned(client: TestClient) -> TestClient:
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: NOW
    return client


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:21", name="Línea Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=21, name="Línea Sintética EIA", instrument="EIA")
    session.add(expediente)
    session.flush()
    return expediente


@pytest.fixture
def case(session: Session, expediente: Expediente) -> SeiaCase:
    # An EIA, as its expediente: its PAC is open from admission (pac_open, derived), so the SEA may close it.
    return cases.open_case(
        session, expediente_id=expediente.id, mode="live", state=fsm.State.ADMITTED, facts={"is_eia"}
    )


def window(
    session: Session, expediente: Expediente, opens: date | None, closes: date | None, rnd: int, *, kind: str = "pac"
) -> int:
    process = ParticipationProcess(expediente_id=expediente.id, kind=kind, round=rnd, opens_on=opens, closes_on=closes)
    session.add(process)
    session.flush()
    return process.id


def observe(
    client: TestClient, case_id: int, process_id: int, key: str = "k-1", text: str = "Me preocupa el agua."
) -> httpx2.Response:
    return client.post(
        f"/api/cases/{case_id}/participation/{process_id}/observations",
        json={"text": text, "idempotency_key": key},
    )


def test_windows_are_listed_with_their_status_today(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    closed = window(session, expediente, date(2026, 1, 5), date(2026, 3, 5), 1)
    open_ = window(session, expediente, date(2026, 11, 20), date(2026, 12, 6), 2)  # its last day
    upcoming = window(session, expediente, date(2027, 1, 10), date(2027, 2, 10), 3)
    unscheduled = window(session, expediente, None, None, 4)

    response = pinned.get(f"/api/cases/{case.id}/participation")

    assert response.status_code == 200
    body = response.json()
    assert (body["project_name"], body["expediente_name"]) == ("Línea Sintética", "Línea Sintética EIA")
    assert body["project_id"] == expediente.project_id
    assert [(w["id"], w["status"]) for w in body["windows"]] == [
        (closed, "closed"),
        (open_, "open"),
        (upcoming, "upcoming"),
        (unscheduled, "unscheduled"),
    ]
    assert body["windows"][1]["closes_on"] == "2026-12-06"


def test_a_case_with_no_windows_lists_none(pinned: TestClient, case: SeiaCase) -> None:
    response = pinned.get(f"/api/cases/{case.id}/participation")

    assert response.status_code == 200
    assert response.json()["windows"] == []


def test_an_unknown_case_is_404(pinned: TestClient) -> None:
    assert pinned.get("/api/cases/999999999/participation").status_code == 404


def test_an_observation_in_an_open_window_is_filed_anonymously(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)

    response = observe(pinned, case.id, process_id)

    assert response.status_code == 201
    body = response.json()
    assert body["participation_process_id"] == process_id
    observation = session.get(CitizenObservation, body["id"])
    assert observation is not None
    party = session.get(Party, observation.party_id)
    document = session.get(Document, observation.document_id)
    assert party is not None
    assert document is not None
    assert (party.kind, party.role, party.expediente_id) == ("natural_person", "observante-pac", expediente.id)
    assert document.attributes["text"] == "Me preocupa el agua."
    assert document.expediente_id == expediente.id
    listed = pinned.get(f"/api/cases/{case.id}/participation").json()
    assert listed["windows"][0]["observations"] == 1


def test_a_retry_with_the_same_key_returns_the_first_observation(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)

    first = observe(pinned, case.id, process_id).json()
    again = observe(pinned, case.id, process_id)

    assert again.status_code == 201
    assert again.json()["id"] == first["id"]
    rows = session.scalars(
        select(CitizenObservation).where(col(CitizenObservation.participation_process_id) == process_id)
    ).all()
    assert len(rows) == 1


def test_the_same_key_with_other_text_is_409(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)
    observe(pinned, case.id, process_id)

    assert observe(pinned, case.id, process_id, text="Otro texto distinto.").status_code == 409


@pytest.mark.parametrize(
    "refusal",
    [
        (date(2026, 1, 5), date(2026, 3, 5), "El plazo de participación ciudadana cerró el 5 de marzo de 2026"),
        (date(2027, 1, 10), date(2027, 2, 10), "El plazo de participación ciudadana abre el 10 de enero de 2027"),
        (None, None, "El plazo de participación ciudadana aún no tiene fecha de apertura"),
    ],
    ids=["closed", "upcoming", "unscheduled"],
)
def test_an_observation_outside_an_open_window_is_409_in_spanish_and_nothing_is_written(
    pinned: TestClient,
    session: Session,
    expediente: Expediente,
    case: SeiaCase,
    refusal: tuple[date | None, date | None, str],  # the window's opening and closing day, the 409's detail
) -> None:
    opens, closes, detail = refusal
    process_id = window(session, expediente, opens, closes, 1)

    response = observe(pinned, case.id, process_id)

    assert (response.status_code, response.json()["detail"]) == (409, detail)
    assert session.scalars(select(CitizenObservation)).all() == []


def test_a_window_of_another_expediente_is_404(pinned: TestClient, session: Session, case: SeiaCase) -> None:
    other_project = Project(key="seia:22", name="Otro")
    session.add(other_project)
    session.flush()
    other = Expediente(project_id=other_project.id, seia_id=22, name="Otro DIA")
    session.add(other)
    session.flush()
    process_id = window(session, other, date(2026, 11, 20), date(2026, 12, 20), 1)

    assert observe(pinned, case.id, process_id).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [{"text": "corto", "idempotency_key": "k"}, {"text": "Texto suficiente.", "idempotency_key": "no/slash"}],
    ids=["too-short", "bad-key"],
)
def test_an_invalid_observation_is_422(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase, payload: dict[str, str]
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)

    response = pinned.post(f"/api/cases/{case.id}/participation/{process_id}/observations", json=payload)

    assert response.status_code == 422


def test_a_concurrent_retry_that_loses_the_race_returns_the_first_observation(
    session: Session, expediente: Expediente, case: SeiaCase, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two requests with one key both read "not filed yet"; the second insert hits the unique key and
    must answer with the first observation, not a 500."""
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)
    first = participation.submit(
        session, case.id, process_id, text="Me preocupa el agua.", idempotency_key="k", now=NOW
    )
    real_by_key = ParticipationRepository.by_key
    reads: list[str] = []

    def stale_first_read(self: ParticipationRepository, expediente_id: int, key: str) -> FiledObservation | None:
        reads.append(key)
        return None if len(reads) == 1 else real_by_key(self, expediente_id, key)

    monkeypatch.setattr(ParticipationRepository, "by_key", stale_first_read)

    again = participation.submit(
        session, case.id, process_id, text="Me preocupa el agua.", idempotency_key="k", now=NOW
    )

    assert again.observation.id == first.observation.id
    assert len(reads) == 2
    assert len(session.scalars(select(CitizenObservation)).all()) == 1


def test_filing_an_observation_needs_a_signed_in_caller(
    session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1)
    app = create_app(worker=False)
    app.dependency_overrides[get_db] = lambda: SessionBoundService(session)
    app.dependency_overrides[get_authenticator] = lambda: FakePool().verifier()
    app.dependency_overrides[utc_now] = lambda: NOW
    with TestClient(app) as anonymous:
        assert observe(anonymous, case.id, process_id).status_code == 401
    assert session.scalars(select(CitizenObservation)).all() == []


def test_an_open_indigenous_consultation_takes_no_citizen_observation(
    pinned: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    process_id = window(session, expediente, date(2026, 11, 20), date(2026, 12, 20), 1, kind="pcpi")

    response = observe(pinned, case.id, process_id)

    assert response.status_code == 409
    assert response.json()["detail"] == "Esta consulta es con pueblos indígenas: no recibe observaciones del público"
    assert session.scalars(select(CitizenObservation)).all() == []


def test_a_simulation_on_its_own_platform_expediente_lists_and_takes_observations(
    pinned: TestClient, session: Session, expediente: Expediente
) -> None:
    demo = Expediente(project_id=expediente.project_id, origin="platform", name="Línea Sintética (simulación)")
    session.add(demo)
    session.flush()
    simulation = cases.open_case(session, expediente_id=demo.id, mode="simulation", state=fsm.State.ADMITTED)
    process_id = window(session, demo, date(2026, 12, 1), date(2026, 12, 31), 1)

    listed = pinned.get(f"/api/cases/{simulation.id}/participation").json()
    filed = observe(pinned, simulation.id, process_id)

    assert (listed["project_name"], [w["status"] for w in listed["windows"]]) == ("Línea Sintética", ["open"])
    assert filed.status_code == 201
    observation = session.get(CitizenObservation, filed.json()["id"])
    assert observation is not None
    document = session.get(Document, observation.document_id)
    assert document is not None
    assert document.expediente_id == demo.id


def test_a_case_owned_by_a_project_alone_names_it_and_has_no_windows(
    pinned: TestClient, session: Session, expediente: Expediente
) -> None:
    project_only = SeiaCase(
        project_id=expediente.project_id, mode="simulation", state=fsm.State.IDEA, kernel_sha256=fsm.KERNEL_SHA256
    )
    session.add(project_only)
    session.flush()

    body = pinned.get(f"/api/cases/{project_only.id}/participation").json()

    assert (body["project_id"], body["project_name"], body["windows"]) == (
        expediente.project_id,
        "Línea Sintética",
        [],
    )


# HIF-168: the SEA closing participation (close_pac, close_pcpi) closes that kind of window, whatever its
# dates. A step's day is when it was recorded, so these tests pin "now" to the real date.
def _real_now(client: TestClient, days: int = 0) -> date:
    now = datetime.now(UTC) + timedelta(days=days)
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: now
    return now.astimezone(participation.CHILE).date()


def _sea_closes(session: Session, case: SeiaCase, event: fsm.Event) -> None:
    cases.apply_event(session, case.id, event, fsm.Actor.SEA, idempotency_key=f"close-{event.value}")


def test_a_pac_window_still_in_its_dates_is_closed_once_the_sea_closed_the_pac(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    today = _real_now(client)
    process_id = window(session, expediente, today - timedelta(days=10), today + timedelta(days=20), 1)
    _sea_closes(session, case, fsm.Event.CLOSE_PAC)

    [listed] = client.get(f"/api/cases/{case.id}/participation").json()["windows"]
    response = observe(client, case.id, process_id)

    assert (listed["id"], listed["status"], listed["closed_by_sea"]) == (process_id, "closed", True)
    assert response.status_code == 409
    assert response.json()["detail"] == "El SEA cerró la participación ciudadana de este caso"
    assert session.scalars(select(CitizenObservation)).all() == []


def test_closing_the_pac_leaves_a_pcpi_window_open(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    today = _real_now(client)
    pcpi = ParticipationProcess(
        expediente_id=expediente.id, kind="pcpi", round=1, opens_on=today - timedelta(days=5), closes_on=None
    )
    session.add(pcpi)
    session.flush()
    # The case's PCPI opens as its window does: only an open PCPI can be closed (HIF-168, rehearsal 3).
    cases.apply_event(
        session,
        case.id,
        fsm.Event.OPEN_PCPI,
        fsm.Actor.SEA,
        idempotency_key="open-pcpi",
        facts={"indigenous_directly_affected"},
    )
    _sea_closes(session, case, fsm.Event.CLOSE_PAC)

    def status() -> str:
        [listed] = client.get(f"/api/cases/{case.id}/participation").json()["windows"]
        return str(listed["status"])

    assert status() == "open"
    _sea_closes(session, case, fsm.Event.CLOSE_PCPI)
    assert status() == "closed"


def test_a_new_round_opened_after_the_close_is_open(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    today = _real_now(client)
    first = window(session, expediente, today - timedelta(days=30), today + timedelta(days=5), 1)
    _sea_closes(session, case, fsm.Event.CLOSE_PAC)  # recorded today
    second = window(session, expediente, today + timedelta(days=1), today + timedelta(days=30), 2)

    _real_now(client, days=1)  # tomorrow: round 2 has opened since the close
    listed = client.get(f"/api/cases/{case.id}/participation").json()["windows"]

    assert [(w["id"], w["status"]) for w in listed] == [(first, "closed"), (second, "open")]
    assert observe(client, case.id, second).status_code == 201


def test_a_retry_of_an_observation_filed_before_the_close_still_returns_it(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    today = _real_now(client)
    process_id = window(session, expediente, today - timedelta(days=1), today + timedelta(days=20), 1)
    first = observe(client, case.id, process_id).json()
    _sea_closes(session, case, fsm.Event.CLOSE_PAC)

    again = observe(client, case.id, process_id)

    assert again.status_code == 201
    assert again.json()["id"] == first["id"]


def test_filing_locks_the_case_before_reading_whether_the_sea_closed_the_pac(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    """A close_pac committing between the window check and the insert would let an observation in after
    the close. The filing holds a share lock on the case row (the close's compare-and-set updates it)
    from before it reads the history until it commits."""
    today = _real_now(client)
    process_id = window(session, expediente, today - timedelta(days=1), today + timedelta(days=20), 1)
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *args: object) -> None:
        statements.append(" ".join(statement.split()))

    engine = session.get_bind()
    sa_event.listen(engine, "before_cursor_execute", record)
    try:
        assert observe(client, case.id, process_id).status_code == 201
    finally:
        sa_event.remove(engine, "before_cursor_execute", record)

    locked = [i for i, s in enumerate(statements) if "FROM seia_case" in s and s.endswith("FOR SHARE")]
    history = [i for i, s in enumerate(statements) if "FROM case_event" in s and "ORDER BY case_event.seq" in s]
    assert locked, statements
    assert history, statements
    assert locked[0] < history[0], statements
