"""HIF-217 regression: on a seeded demo simulation, the evaluador's live ``issue_icsara`` must leave the
titular answering the real ICSARA's gold observations.

The seed puts the real ICSARA and its gold on the real expediente, and the simulation reads its project's
ICSARAs from there (``icsara.for_case``, as Kimal's 346 observations). An empty ICSARA created on the
simulation's own expediente hid them, and the demo broke at its ICSARA step.

The seed is the real one (``seed_case``), on a synthetic record in the private repo's format, so this runs
in CI. The simulation is Kimal's shape: an EIA, admitted.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Expediente, Project
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.replay import CASES, Case, Outcome
from scripts.seia_replay.seed import SIMULATIONS, seed_case
from tests.seia_replay.manifests import DIA_HAPPY, write_manifest

SEIA_ID = "100"
GOLD = "obs_id,chapter,label\nK1-I-0005,I,pre_filing_detectable\nK1-II-0012,II,expert_judgement\n"


def _observations(client: TestClient, case_id: int) -> list[int]:
    response = client.get(f"/api/cases/{case_id}/icsara")
    assert response.status_code == 200
    return [len(icsara["observations"]) for icsara in response.json()]


@pytest.fixture
def seeded(session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    """The real seed, with the demo's Kimal-shaped simulation; its case id. The real record has one ICSARA."""
    monkeypatch.setitem(CASES, SEIA_ID, Case("Synthetic DIA", "dia", Outcome.FAVOURABLE, "synthetic"))
    data = write_manifest(tmp_path, f"{SEIA_ID}.txt", DIA_HAPPY)
    gold = tmp_path / "gold.csv"
    gold.write_text(GOLD)
    project = Project(key=f"seia:{SEIA_ID}", name="Synthetic")
    session.add(project)
    session.flush()
    session.add(Expediente(project_id=project.id, seia_id=int(SEIA_ID), name="Synthetic DIA"))
    session.flush()
    kimal = SIMULATIONS["2160211381"]  # the demo's own simulation shape
    report = seed_case(
        session, data, SEIA_ID, {(SEIA_ID, 1): gold}, simulations={SEIA_ID: kimal}, today=cases.legal_day(None)
    )
    assert report.simulation_case_id is not None
    return report.simulation_case_id


def _issue(session: Session, case_id: int, n: int) -> None:
    cases.apply_event(session, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, idempotency_key=f"icsara-{n}")


def test_the_seeded_simulation_answers_the_real_icsara_after_the_evaluador_issues_it(
    client: TestClient, session: Session, seeded: int
) -> None:
    assert _observations(client, seeded) == [2]  # the real round and its gold, as the seed loads it

    _issue(session, seeded, 1)

    assert _observations(client, seeded) == [2]


def test_a_second_round_the_record_lacks_is_added_beside_the_real_one(
    client: TestClient, session: Session, seeded: int
) -> None:
    _issue(session, seeded, 1)
    cases.apply_event(session, seeded, fsm.Event.FILE_ADENDA, fsm.Actor.TITULAR, idempotency_key="adenda-1")
    _issue(session, seeded, 2)

    assert _observations(client, seeded) == [0, 2]  # newest first: the simulation's round 2, then the real one


def test_another_simulation_of_the_project_never_shows_this_ones_rounds(
    client: TestClient, session: Session, seeded: int
) -> None:
    _issue(session, seeded, 1)
    cases.apply_event(session, seeded, fsm.Event.FILE_ADENDA, fsm.Actor.TITULAR, idempotency_key="adenda-1")
    _issue(session, seeded, 2)
    own = cases.get_case(session, seeded).expediente_id
    assert own is not None
    project = session.get(Expediente, own)
    assert project is not None
    other_expediente = Expediente(project_id=project.project_id, origin="platform", name="Otra simulación")
    session.add(other_expediente)
    session.flush()
    other = cases.open_case(
        session, expediente_id=other_expediente.id, mode="simulation", state=fsm.State.ADMITTED, facts={"is_eia"}
    )

    assert _observations(client, other.id) == [2]  # only the real round, not the first simulation's round 2
    _issue(session, other.id, 1)
    assert _observations(client, other.id) == [2]
