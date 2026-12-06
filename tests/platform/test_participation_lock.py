"""A citizen's observation cannot slip in after the SEA closes the PAC.

A close_pac committing between the window check and the insert would let an observation in after the
close. The filing holds a share lock on the case row (the close's compare-and-set updates it) from before
it reads the history until it commits.
"""

from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event as sa_event
from sqlalchemy.orm import Session

from hif_db.models import Expediente, ParticipationProcess, Project
from platform_api.api.routers.participation import utc_now
from platform_api.services import cases, participation
from platform_api.services import seia_fsm_gen as fsm


def test_filing_locks_the_case_before_reading_whether_the_sea_closed_the_pac(
    client: TestClient, session: Session
) -> None:
    now = datetime.now(UTC)
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: now
    today = now.astimezone(participation.CHILE).date()
    project = Project(key="seia:22", name="Línea Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=22, name="Línea Sintética EIA", instrument="EIA")
    session.add(expediente)
    session.flush()
    case = cases.open_case(
        session, expediente_id=expediente.id, mode="live", state=fsm.State.ADMITTED, facts={"is_eia"}
    )
    window = ParticipationProcess(
        expediente_id=expediente.id, kind="pac", round=1, opens_on=today - timedelta(days=1), closes_on=today
    )
    session.add(window)
    session.flush()
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *args: object) -> None:
        statements.append(" ".join(statement.split()))

    engine = session.get_bind()
    sa_event.listen(engine, "before_cursor_execute", record)
    try:
        filed = client.post(
            f"/api/cases/{case.id}/participation/{window.id}/observations",
            json={"text": "Me preocupa el agua.", "idempotency_key": "k-1"},
        )
    finally:
        sa_event.remove(engine, "before_cursor_execute", record)

    assert filed.status_code == 201, filed.text
    locked = [i for i, s in enumerate(statements) if "FROM seia_case" in s and s.endswith("FOR SHARE")]
    history = [i for i, s in enumerate(statements) if "FROM case_event" in s and "ORDER BY case_event.seq" in s]
    assert locked, statements
    assert history, statements
    assert locked[0] < history[0], statements
