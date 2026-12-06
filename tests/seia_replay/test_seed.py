"""HIF-139: seeding a real case through the case service, from the replay of its record (HIF-103).

Synthetic manifests in the private repo's format, so these run in CI on PostGIS.
"""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Icsara, Observation, ParticipationProcess, Project
from platform_api.services import cases
from platform_api.services.seia_fsm_gen import Actor, Event, State
from scripts.seia_replay.replay import CASES, Case, Outcome
from scripts.seia_replay.seed import SIMULATION_REASON, SeedError, Simulation, Window, seed_case
from tests.seia_replay.manifests import DIA_HAPPY, row, write_manifest

SEIA_ID = "100"


@pytest.fixture
def synthetic(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Path, dict[tuple[str, int], Path]]:
    monkeypatch.setitem(CASES, SEIA_ID, Case("Synthetic DIA", "dia", Outcome.FAVOURABLE, "synthetic"))
    data = write_manifest(tmp_path, f"{SEIA_ID}.txt", DIA_HAPPY)
    gold = tmp_path / "gold.csv"
    gold.write_text("obs_id,chapter,label\nK1-I-0005,I,pre_filing_detectable\nK1-II-0012,II,expert_judgement\n")
    return data, {(SEIA_ID, 1): gold}


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key=f"seia:{SEIA_ID}", name="Synthetic")
    session.add(project)
    session.flush()
    stored = Expediente(project_id=project.id, seia_id=int(SEIA_ID), name="Synthetic DIA")
    session.add(stored)
    session.flush()
    return stored


def test_the_seed_takes_each_replayed_step_through_the_case_service(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic

    report = seed_case(session, data, SEIA_ID, gold)

    assert report.state is State.RCA_FAVOURABLE
    assert (report.steps_taken, report.steps_total, report.rejected) == (8, 8, 0)
    case = cases.get_case(session, report.case_id)
    assert (case.mode, case.expediente_id, case.version) == ("replay", expediente.id, 8)
    rows = cases.history(session, case.id)
    assert [r.seq for r in rows] == list(range(1, 9))
    assert all(r.kind == "step" and r.legal_source for r in rows)
    assert rows[0].occurred_at is not None
    assert rows[0].occurred_at.date().isoformat() == "2024-02-01"  # the DIA, filed


def test_the_seed_records_icsara_rounds_and_gold_observations_without_text(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic

    report = seed_case(session, data, SEIA_ID, gold)

    assert (report.icsara_rounds, report.observations) == (1, 2)
    [icsara] = session.scalars(select(Icsara).where(col(Icsara.expediente_id) == expediente.id)).all()
    assert (icsara.sequence, icsara.kind) == (1, "icsara")
    observations = session.scalars(select(Observation).where(col(Observation.icsara_id) == icsara.id)).all()
    assert sorted((o.obs_key, o.chapter_no, o.number, o.text) for o in observations) == [
        ("K1-I-0005", "I", "5", None),
        ("K1-II-0012", "II", "12", None),
    ]


def test_a_second_run_takes_no_new_step_and_adds_no_row(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    first = seed_case(session, data, SEIA_ID, gold)

    again = seed_case(session, data, SEIA_ID, gold)

    assert again.case_id == first.case_id
    assert (again.steps_taken, again.steps_total, again.state) == (0, 8, State.RCA_FAVOURABLE)
    events = session.scalar(select(func.count()).select_from(CaseEvent).where(col(CaseEvent.case_id) == first.case_id))
    assert events == 8
    assert session.scalar(select(func.count()).select_from(Observation)) == 2
    assert session.scalar(select(func.count()).select_from(Icsara)) == 1


def test_a_missing_expediente_is_an_error_and_writes_nothing(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]]
) -> None:
    data, gold = synthetic
    with pytest.raises(SeedError, match="not loaded"):
        seed_case(session, data, SEIA_ID, gold)
    assert session.scalar(select(func.count()).select_from(Icsara)) == 0


def test_a_missing_record_or_unknown_case_is_an_error(session: Session, tmp_path: Path) -> None:
    with pytest.raises(SeedError, match="data/seia"):
        seed_case(session, tmp_path, "2160211381")
    with pytest.raises(SeedError, match="unknown expediente"):
        seed_case(session, tmp_path, "1")


TODAY = date(2026, 12, 6)
WINDOWS = {
    SEIA_ID: (
        Window("pac", None, date(2023, 11, 13), None),
        Window("pac_new_round", 1, date(2024, 11, 27), date(2025, 1, 17)),
    )
}


def _windows(session: Session, expediente_id: int) -> list[tuple[str, int | None, date | None, date | None]]:
    rows = session.scalars(
        select(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == expediente_id)
    ).all()
    return sorted((p.kind, p.round, p.opens_on, p.closes_on) for p in rows)


SIMULATION_NAME = "Synthetic (simulación)"
DEMO = {SEIA_ID: Simulation(SIMULATION_NAME, State.ADMITTED, frozenset({"is_eia"}))}


def _seed_with_simulation(session: Session, data: Path, gold: dict[tuple[str, int], Path]) -> int:
    report = seed_case(session, data, SEIA_ID, gold, windows=WINDOWS, simulations=DEMO, today=TODAY)
    assert report.simulation_case_id is not None
    return report.simulation_case_id


def test_the_real_participation_windows_go_on_the_real_expediente_with_unknown_dates_left_null(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    _seed_with_simulation(session, data, gold)
    assert _windows(session, expediente.id) == [
        ("pac", None, date(2023, 11, 13), None),
        ("pac_new_round", 1, date(2024, 11, 27), date(2025, 1, 17)),
    ]


def test_the_simulation_has_its_own_expediente_a_case_behind_an_assumption_and_an_open_window(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic

    case_id = _seed_with_simulation(session, data, gold)

    case = cases.get_case(session, case_id)
    sim = session.get(Expediente, case.expediente_id)
    assert sim is not None
    assert (sim.name, sim.origin, sim.seia_id, sim.project_id) == (
        SIMULATION_NAME,
        "platform",
        None,
        expediente.project_id,
    )
    assert (case.mode, case.state, case.version, case.facts) == ("simulation", "admitted", 1, ["is_eia"])
    [row] = cases.history(session, case_id)
    assert (row.seq, row.kind, row.event, row.actor) == (1, "assumption", None, None)
    assert (row.from_state, row.to_state, row.legal_source) == ("admitted", "admitted", SIMULATION_REASON)
    assert _windows(session, sim.id) == [("pac", None, TODAY, date(2027, 1, 5))]


def test_an_assumed_case_takes_its_first_real_step_as_seq_2(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    case_id = _seed_with_simulation(session, data, gold)

    stepped = cases.apply_event(session, case_id, Event.ISSUE_ICSARA, Actor.SEA, idempotency_key="demo-1")

    assert (stepped.state, stepped.version) == ("awaiting_adenda", 2)
    assert [r.seq for r in cases.history(session, case_id)] == [1, 2]


def test_seeding_the_simulation_twice_keeps_one_expediente_case_and_window(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    first = _seed_with_simulation(session, data, gold)
    again = _seed_with_simulation(session, data, gold)
    assert again == first
    sims = session.scalars(select(Expediente).where(col(Expediente.origin) == "platform")).all()
    assert [e.name for e in sims] == [SIMULATION_NAME]
    assert session.scalar(select(func.count()).select_from(ParticipationProcess)) == 3


def test_a_case_opened_without_an_assumption_is_unchanged(session: Session, expediente: Expediente) -> None:
    case = cases.open_case(session, mode="live", state=State.FILED, expediente_id=expediente.id)
    assert case.version == 0
    assert list(cases.history(session, case.id)) == []


def test_a_closed_demo_window_reopens_for_30_days_from_the_next_seeding(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    case_id = _seed_with_simulation(session, data, gold)
    later = date(2027, 1, 20)

    seed_case(session, data, SEIA_ID, gold, windows=WINDOWS, simulations=DEMO, today=later)

    sim_id = cases.get_case(session, case_id).expediente_id
    assert sim_id is not None
    assert _windows(session, sim_id) == [("pac", None, later, date(2027, 2, 19))]
    assert _windows(session, expediente.id)[0] == ("pac", None, date(2023, 11, 13), None)  # real data unmoved


def test_a_round_with_no_gold_and_a_case_with_no_windows_or_simulation_load_nothing_more(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, _ = synthetic
    report = seed_case(session, data, SEIA_ID, {}, windows={}, simulations={})
    assert (report.icsara_rounds, report.observations, report.windows, report.simulation_case_id) == (1, 0, 0, None)
    assert session.scalar(select(func.count()).select_from(Observation)) == 0


def test_a_gold_key_repeated_is_stored_once(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente, tmp_path: Path
) -> None:
    data, _ = synthetic
    gold = tmp_path / "repeated.csv"
    gold.write_text("obs_id,chapter,label\nK1-I-0005,I,x\nK1-I-0005,I,x\n")
    report = seed_case(session, data, SEIA_ID, {(SEIA_ID, 1): gold})
    assert report.observations == 1
    assert session.scalar(select(func.count()).select_from(Observation)) == 1


def test_the_seed_takes_every_step_the_replay_accepts_on_a_record_with_a_decided_reposicion(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    """Cerrillos (HIF-254): the replay must judge a recurso's decision on the facts the case service derives,
    or the seed is refused at that step and the whole demo rolls back."""
    data, gold = synthetic
    write_manifest(
        data,
        f"{SEIA_ID}-recursos.txt",
        [
            "## 901 Recurso de Reposición; appeals tab: filed 01/09/2024, Resuelto (Rechazado)",
            row(1, "Recurso de Reposición", "01/09/2024 10:00:00"),
            row(2, "Resolución rechaza recurso de reposición", "01/10/2024 10:00:00"),
        ],
    )

    report = seed_case(session, data, SEIA_ID, gold)

    assert report.steps_taken == report.steps_total
    assert report.state is State.RCA_FIRM_FAVOURABLE
