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


def test_the_seeded_simulation_answers_the_real_icsara_after_the_evaluador_issues_it(
    client: TestClient, session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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
    simulation = report.simulation_case_id
    assert _observations(client, simulation) == [2]  # the real round and its gold, as the seed loads it

    cases.apply_event(session, simulation, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, idempotency_key="demo-icsara")

    assert _observations(client, simulation) == [2]
