"""HIF-213: the titular's answers to an ICSARA live on the server, per case, so the evaluador can read them.

``PUT /api/cases/{case}/icsara/{icsara}/answers/{observation}`` saves one answer (the titular only);
``GET /api/cases/{case}/icsara/{icsara}/answers`` reads them back (the titular and the evaluador).
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Document, Expediente, Icsara, Observation, Project, SeiaCase
from platform_api.api.auth import get_authenticator
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import Caller


@dataclass(frozen=True)
class RoleAuthenticator:
    """A signed-in (Cognito) user in one role group, without a token."""

    group: str

    def authenticate(self, token: str | None) -> Caller:
        del token
        return Caller(
            sub=f"user-{self.group}", username=self.group, email="", groups=(self.group,), scopes=(), mode="cognito"
        )


@pytest.fixture
def as_role(client: TestClient) -> Iterator[Callable[[str], TestClient]]:
    app = client.app
    assert isinstance(app, FastAPI)

    def _as(group: str) -> TestClient:
        app.dependency_overrides[get_authenticator] = lambda: RoleAuthenticator(group)
        return client

    return _as


@dataclass(frozen=True)
class Round:
    case: SeiaCase
    icsara: Icsara
    observations: list[Observation]


def _expediente(session: Session, project: Project, *, origin: str = "seia") -> Expediente:
    found = Expediente(
        project_id=project.id, origin=origin, name="Línea Sintética", seia_id=None if origin != "seia" else 213
    )
    session.add(found)
    session.flush()
    return found


def _icsara(session: Session, expediente: Expediente, keys: list[str]) -> tuple[Icsara, list[Observation]]:
    document = Document(expediente_id=expediente.id, source_ref="evaluacion/icsara-1")
    session.add(document)
    session.flush()
    icsara = Icsara(expediente_id=expediente.id, document_id=document.id, sequence=1, kind="icsara")
    session.add(icsara)
    session.flush()
    observations = [
        Observation(icsara_id=icsara.id, obs_key=k, chapter_no="1", number=str(n)) for n, k in enumerate(keys, 1)
    ]
    session.add_all(observations)
    session.flush()
    return icsara, observations


@pytest.fixture
def project(session: Session) -> Project:
    found = Project(key="seia:213", name="Línea Sintética")
    session.add(found)
    session.flush()
    return found


@pytest.fixture
def live(session: Session, project: Project) -> Round:
    expediente = _expediente(session, project)
    icsara, observations = _icsara(session, expediente, ["R1-C1-001", "R1-C1-002"])
    case = cases.open_case(session, expediente_id=expediente.id, mode="live", state=fsm.State.AWAITING_ADENDA)
    return Round(case, icsara, observations)


def _url(r: Round, observation: Observation | None = None) -> str:
    base = f"/api/cases/{r.case.id}/icsara/{r.icsara.id}/answers"
    return base if observation is None else f"{base}/{observation.id}"


def _answers(client: TestClient, r: Round) -> dict[int, str]:
    response = client.get(_url(r))
    assert response.status_code == 200, response.text
    return {a["observation_id"]: a["text"] for a in response.json()["answers"]}


def test_the_titular_saves_answers_and_the_evaluador_reads_them(
    as_role: Callable[[str], TestClient], live: Round
) -> None:
    titular = as_role("titular")
    first, second = live.observations
    saved = titular.put(_url(live, first), json={"text": "Se adjunta el estudio hidrogeológico."})
    assert saved.status_code == 200, saved.text
    assert [a["observation_id"] for a in saved.json()["answers"]] == [first.id]
    titular.put(_url(live, second), json={"text": "Ver anexo 3."})

    evaluador = as_role("evaluador")
    assert _answers(evaluador, live) == {first.id: "Se adjunta el estudio hidrogeológico.", second.id: "Ver anexo 3."}


def test_saving_again_replaces_the_answer(client: TestClient, live: Round) -> None:
    first = live.observations[0]
    client.put(_url(live, first), json={"text": "Borrador."})
    client.put(_url(live, first), json={"text": "Versión final."})

    assert _answers(client, live) == {first.id: "Versión final."}


def test_empty_text_clears_the_answer(client: TestClient, live: Round) -> None:
    first = live.observations[0]
    client.put(_url(live, first), json={"text": "Borrador."})
    cleared = client.put(_url(live, first), json={"text": "   "})

    assert cleared.status_code == 200
    assert cleared.json() == {"answers": []}
    assert _answers(client, live) == {}


def test_an_icsara_with_no_answers_reads_empty(client: TestClient, live: Round) -> None:
    assert _answers(client, live) == {}


def test_a_vecino_cannot_answer_or_read_the_drafts(as_role: Callable[[str], TestClient], live: Round) -> None:
    vecino = as_role("vecino")
    assert vecino.put(_url(live, live.observations[0]), json={"text": "No soy el titular."}).status_code == 403
    assert vecino.get(_url(live)).status_code == 403


def test_the_evaluador_cannot_answer_for_the_titular(as_role: Callable[[str], TestClient], live: Round) -> None:
    evaluador = as_role("evaluador")
    assert evaluador.put(_url(live, live.observations[0]), json={"text": "Respuesta ajena."}).status_code == 403


def test_answers_belong_to_their_case(client: TestClient, session: Session, project: Project, live: Round) -> None:
    """A simulation answers its project's real observations: another simulation of the same project keeps its own."""
    first = live.observations[0]
    sims = [
        cases.open_case(
            session,
            expediente_id=_expediente(session, project, origin="platform").id,
            mode="simulation",
            state=fsm.State.AWAITING_ADENDA,
        )
        for _ in range(2)
    ]
    a, b = (Round(s, live.icsara, live.observations) for s in sims)
    assert client.put(_url(a, first), json={"text": "Respuesta de la simulación A."}).status_code == 200

    assert _answers(client, a) == {first.id: "Respuesta de la simulación A."}
    assert _answers(client, b) == {}
    assert _answers(client, live) == {}


def test_a_real_expediente_replay_is_read_only(client: TestClient, session: Session, live: Round) -> None:
    replay = cases.open_case(
        session, expediente_id=live.case.expediente_id, mode="replay", state=fsm.State.AWAITING_ADENDA
    )
    r = Round(replay, live.icsara, live.observations)
    assert client.put(_url(r, live.observations[0]), json={"text": "No."}).status_code == 409


def test_unknown_case_icsara_or_observation_is_404(
    client: TestClient, session: Session, project: Project, live: Round
) -> None:
    other_icsara, other_obs = _icsara(session, _expediente(session, project, origin="platform"), ["R1-C9-001"])
    unknown_case = Round(SeiaCase(id=999999999, mode="live", state="admitted"), live.icsara, live.observations)
    assert client.get(_url(unknown_case)).status_code == 404
    # An ICSARA that is not the case's, and an observation of another ICSARA.
    assert client.get(_url(Round(live.case, other_icsara, other_obs))).status_code == 404
    assert client.put(_url(live, other_obs[0]), json={"text": "x"}).status_code == 404
