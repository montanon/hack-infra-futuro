"""The titular answers an ICSARA only while the case awaits the Adenda (the round is open).

Before an ICSARA is issued (admitted), once the Adenda is filed (adenda_review) and after the ICE, the
answers are history: a save is 409 with a Spanish reason, and reading them stays allowed.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Expediente, Icsara, IcsaraAnswer, Observation, Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm


def _round(session: Session, mode: str, state: fsm.State) -> tuple[SeiaCase, Icsara, Observation]:
    project = Project(key="seia:214", name="Línea Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, origin="seia", name="Línea Sintética", seia_id=214)
    session.add(expediente)
    session.flush()
    document = Document(expediente_id=expediente.id, source_ref="evaluacion/icsara-1")
    session.add(document)
    session.flush()
    icsara = Icsara(expediente_id=expediente.id, document_id=document.id, sequence=1, kind="icsara")
    session.add(icsara)
    session.flush()
    observation = Observation(icsara_id=icsara.id, obs_key="R1-C1-001", chapter_no="1", number="1")
    session.add(observation)
    session.flush()
    case = cases.open_case(session, expediente_id=expediente.id, mode=mode, state=state)
    return case, icsara, observation


@pytest.mark.parametrize("mode", ["live", "simulation"])
@pytest.mark.parametrize("state", [fsm.State.ADMITTED, fsm.State.ADENDA_REVIEW, fsm.State.ICE_ISSUED])
def test_answers_are_closed_outside_the_adenda_wait(
    client: TestClient, session: Session, mode: str, state: fsm.State
) -> None:
    case, icsara, observation = _round(session, mode, state)
    url = f"/api/cases/{case.id}/icsara/{icsara.id}/answers"

    saved = client.put(f"{url}/{observation.id}", json={"text": "Respuesta tardía."})

    assert saved.status_code == 409, saved.text
    assert "Adenda" in saved.json()["detail"]
    assert session.scalars(select(IcsaraAnswer).where(col(IcsaraAnswer.case_id) == case.id)).all() == []
    read = client.get(url)
    assert read.status_code == 200, read.text
    assert read.json() == {"answers": []}


def test_answers_are_open_while_the_case_awaits_the_adenda(client: TestClient, session: Session) -> None:
    case, icsara, observation = _round(session, "simulation", fsm.State.AWAITING_ADENDA)

    saved = client.put(
        f"/api/cases/{case.id}/icsara/{icsara.id}/answers/{observation.id}", json={"text": "Ver anexo 3."}
    )

    assert saved.status_code == 200, saved.text
