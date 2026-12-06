"""HIF-142: GET /api/cases/{id}/icsara lists the case's ICSARAs, newest first, with their observations."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Document, Expediente, Icsara, Observation, Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:142", name="Synthetic line")
    session.add(project)
    session.flush()
    found = Expediente(project_id=project.id, seia_id=142, name="Synthetic EIA")
    session.add(found)
    session.flush()
    return found


@pytest.fixture
def case(session: Session, expediente: Expediente) -> SeiaCase:
    return cases.open_case(session, expediente_id=expediente.id, mode="live", state=fsm.State.AWAITING_ADENDA)


def _icsara(session: Session, expediente: Expediente, sequence: int, keys: list[str]) -> Icsara:
    document = Document(expediente_id=expediente.id, source_ref=f"evaluacion/{sequence}")
    session.add(document)
    session.flush()
    icsara = Icsara(expediente_id=expediente.id, document_id=document.id, sequence=sequence, kind="icsara")
    session.add(icsara)
    session.flush()
    for n, key in enumerate(keys, start=1):
        session.add(Observation(icsara_id=icsara.id, obs_key=key, chapter_no="1", number=str(n)))
    session.flush()
    return icsara


def test_lists_icsaras_newest_first_with_observations_in_order(
    client: TestClient, session: Session, expediente: Expediente, case: SeiaCase
) -> None:
    _icsara(session, expediente, 1, ["R1-C1-001", "R1-C1-002"])
    _icsara(session, expediente, 2, ["R2-C1-001"])

    response = client.get(f"/api/cases/{case.id}/icsara")

    assert response.status_code == 200
    body = response.json()
    assert [i["sequence"] for i in body] == [2, 1]
    assert [o["obs_key"] for o in body[1]["observations"]] == ["R1-C1-001", "R1-C1-002"]
    assert body[0]["observations"][0]["text"] is None


def test_a_case_with_no_icsara_is_an_empty_list(client: TestClient, case: SeiaCase) -> None:
    response = client.get(f"/api/cases/{case.id}/icsara")

    assert response.status_code == 200
    assert response.json() == []


def test_an_unknown_case_is_404(client: TestClient) -> None:
    assert client.get("/api/cases/999999999/icsara").status_code == 404


def _sibling(session: Session, expediente: Expediente) -> Expediente:
    """A platform expediente of the same project, with no ICSARA of its own."""
    sibling = Expediente(project_id=expediente.project_id, origin="platform", name="Synthetic EIA (simulación)")
    session.add(sibling)
    session.flush()
    return sibling


def test_a_simulation_reads_the_icsaras_of_its_projects_real_expediente(
    client: TestClient, session: Session, expediente: Expediente
) -> None:
    _icsara(session, expediente, 1, ["R1-C1-001"])
    simulation = cases.open_case(
        session, expediente_id=_sibling(session, expediente).id, mode="simulation", state=fsm.State.ADMITTED
    )

    body = client.get(f"/api/cases/{simulation.id}/icsara").json()

    assert [o["obs_key"] for o in body[0]["observations"]] == ["R1-C1-001"]


def test_a_live_case_never_borrows_another_expedientes_icsara(
    client: TestClient, session: Session, expediente: Expediente
) -> None:
    _icsara(session, expediente, 1, ["R1-C1-001"])
    live = cases.open_case(
        session, expediente_id=_sibling(session, expediente).id, mode="live", state=fsm.State.ADMITTED
    )

    assert client.get(f"/api/cases/{live.id}/icsara").json() == []
