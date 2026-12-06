"""HIF-155: every benchmark demo seeds, re-seeds to nothing new, and resets without touching its history.

The demos' records live in the private data/seia submodule, which CI lacks: each demo replays a synthetic
record of its instrument here. Its gold, windows and names are the real ones, from the corpus.
"""

import csv
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Observation, ParticipationProcess, Project
from platform_api.services import cases
from platform_api.services.seia_fsm_gen import Actor, Event, State
from scripts.seia_replay.demos import DEMOS, current_simulation, seed_demo
from scripts.seia_replay.replay import CASES, Outcome
from scripts.seia_replay.seed import GOLD, SIMULATION_DAYS, SIMULATIONS, WINDOWS, SeedError, gold_key, is_icsara
from tests.seia_replay.test_replay import DIA_HAPPY, EIA_TO_RCA, row, write_manifest

TODAY = date(2026, 12, 6)
# EDCSCL11 was withdrawn after its ICSARA, before any RCA: so is its synthetic record.
DIA_WITHDRAWN = [*DIA_HAPPY[:5], row(6, "Carta solicitud de desistimiento", "01/04/2024 10:00:00")]


def write_demo_records(tmp_path: Path) -> Path:
    """A synthetic record per demo, of its instrument, under the demo's real expediente id."""
    for expediente in DEMOS.values():
        case = CASES[expediente]
        rows = EIA_TO_RCA if case.kind == "eia" else DIA_HAPPY if case.rca is not Outcome.UNRECORDED else DIA_WITHDRAWN
        write_manifest(tmp_path, f"{expediente}.txt", rows)
    return tmp_path


def store_demo_expedientes(session: Session) -> dict[str, Expediente]:
    """The real expedientes, as the SEIA snapshot loads them (make import-seed)."""
    stored = {}
    for slug, seia_id in DEMOS.items():
        project = Project(key=f"seia:{seia_id}", name=CASES[seia_id].name)
        session.add(project)
        session.flush()
        expediente = Expediente(project_id=project.id, seia_id=int(seia_id), name=project.name)
        session.add(expediente)
        session.flush()
        stored[slug] = expediente
    return stored


def seed_all(session: Session, data: Path, *, reset: bool = False) -> dict[str, int]:
    """Seed every demo; the simulation case id of each."""
    seeded = {}
    for slug in DEMOS:
        report = seed_demo(session, data, slug, reset=reset, today=TODAY)
        assert report.simulation_case_id is not None
        seeded[slug] = report.simulation_case_id
    return seeded


@pytest.fixture
def data(tmp_path: Path) -> Path:
    return write_demo_records(tmp_path)


@pytest.fixture
def stored(session: Session) -> dict[str, Expediente]:
    return store_demo_expedientes(session)


def test_every_demo_is_a_replay_case_with_its_gold_on_disk() -> None:
    assert sorted(DEMOS) == ["cerrillos", "edcscl11", "kimal", "st5"]
    assert set(DEMOS.values()) == set(CASES) == set(SIMULATIONS)
    for path in GOLD.values():
        assert path.is_file(), path


def test_gold_keys_give_chapter_and_number_for_every_gold_set() -> None:
    assert gold_key("K1-I-0005") == ("I", "5")
    assert gold_key("R1-C1-001") == ("1", "1")
    assert gold_key("R2-C10-10.3") == ("10", "10.3")
    for path in GOLD.values():
        with path.open(encoding="utf-8", newline="") as handle:
            keys = [row["obs_id"] for row in csv.DictReader(handle)]
        assert len({gold_key(k) for k in keys}) == len(keys), f"two observations share a number in {path}"


def test_st5_gold_has_its_two_rounds_as_counted_in_the_corpus() -> None:
    sizes = []
    for path in (GOLD[DEMOS["st5"], 1], GOLD[DEMOS["st5"], 2]):
        with path.open(encoding="utf-8", newline="") as handle:
            sizes.append(sum(1 for _ in csv.DictReader(handle)))
    assert sizes == [125, 46]  # benchmark-cases.md: 125 observations, then 46 in the complementario


@pytest.mark.parametrize(
    ("doc_type", "expected"),
    [
        ("Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones a la DIA (ICSARA)", True),
        (
            "Informe consolidado complementario de solicitud de aclaraciones, rectificaciones o ampliaciones "
            "a la Adenda DIA",
            True,  # ST5's complementario, filed without the "(ICSARA)" tag
        ),
        ("Informe consolidado de la evaluación de impacto ambiental (ICE)", False),
        ("Adenda complementaria", False),
    ],
)
def test_an_icsara_is_recognised_by_what_it_is(doc_type: str, expected: bool) -> None:
    assert is_icsara(doc_type) is expected


def test_every_demo_seeds_its_replay_windows_and_simulation(
    session: Session, data: Path, stored: dict[str, Expediente]
) -> None:
    seeded = seed_all(session, data)

    for slug, seia_id in DEMOS.items():
        real = stored[slug]
        windows = session.scalars(
            select(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == real.id)
        ).all()
        assert sorted((w.kind, w.round, w.opens_on, w.closes_on) for w in windows) == sorted(
            (w.kind, w.round, w.opens_on, w.closes_on) for w in WINDOWS.get(seia_id, ())
        )
        sim = cases.get_case(session, seeded[slug])
        sim_expediente = session.get(Expediente, sim.expediente_id)
        assert sim_expediente is not None
        assert (sim_expediente.name, sim_expediente.origin, sim_expediente.project_id) == (
            SIMULATIONS[seia_id].name,
            "platform",
            real.project_id,
        )
        fact = "is_eia" if CASES[seia_id].kind == "eia" else "is_dia"
        assert (sim.mode, sim.state, sim.facts) == ("simulation", "admitted", [fact])
        assert current_simulation(session, slug) == sim.id


def test_the_gold_observations_land_on_their_rounds(
    session: Session, data: Path, stored: dict[str, Expediente]
) -> None:
    seed_all(session, data)
    keys = set(session.scalars(select(col(Observation.obs_key))))
    # The synthetic DIA has one ICSARA, so ST5's first round lands and its second does not (the real record
    # has both); the synthetic EIA has none, so Kimal's gold is covered by test_seed.py instead.
    assert {k[:2] for k in keys} == {"R1"}
    assert len(keys) == 125


def test_seeding_again_adds_nothing(session: Session, data: Path, stored: dict[str, Expediente]) -> None:
    first = seed_all(session, data)
    events = session.scalar(select(col(CaseEvent.id)).order_by(col(CaseEvent.id).desc()).limit(1))
    again = seed_all(session, data)
    assert again == first
    assert session.scalar(select(col(CaseEvent.id)).order_by(col(CaseEvent.id).desc()).limit(1)) == events


def test_a_reset_opens_a_fresh_simulation_and_leaves_every_old_row_as_it_was(
    session: Session, data: Path, stored: dict[str, Expediente]
) -> None:
    old = seed_all(session, data)
    cases.apply_event(  # the rehearsal took a step on the old simulation
        session, old["kimal"], Event.ISSUE_ICSARA, Actor.SEA, idempotency_key="rehearsal-1"
    )
    before = [
        (e.id, e.case_id, e.seq, e.kind, e.event, e.from_state, e.to_state)
        for e in session.scalars(select(CaseEvent).order_by(col(CaseEvent.id)))
    ]

    fresh = seed_all(session, data, reset=True)

    after = [
        (e.id, e.case_id, e.seq, e.kind, e.event, e.from_state, e.to_state)
        for e in session.scalars(
            select(CaseEvent).where(col(CaseEvent.id) <= before[-1][0]).order_by(col(CaseEvent.id))
        )
    ]
    assert after == before  # append-only: nothing that existed changed (#105)
    for slug in DEMOS:
        assert fresh[slug] != old[slug]
        assert current_simulation(session, slug) == fresh[slug]
        assert cases.get_case(session, fresh[slug]).state == "admitted"
    assert cases.get_case(session, old["kimal"]).state == "awaiting_adenda"  # kept as the rehearsal left it


def test_the_fresh_simulation_has_its_own_open_window(
    session: Session, data: Path, stored: dict[str, Expediente]
) -> None:
    seed_all(session, data)
    fresh = seed_all(session, data, reset=True)
    sim = cases.get_case(session, fresh["st5"])
    [window] = session.scalars(
        select(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == sim.expediente_id)
    ).all()
    assert (window.kind, window.opens_on, window.closes_on) == ("pac", TODAY, TODAY + timedelta(days=SIMULATION_DAYS))


def test_an_unknown_demo_is_refused(session: Session, data: Path) -> None:
    with pytest.raises(SeedError, match="unknown demo"):
        seed_demo(session, data, "nope")


def test_a_case_imported_from_the_snapshot_is_refused_not_overwritten(
    session: Session, data: Path, stored: dict[str, Expediente]
) -> None:
    imported = cases.open_case(  # what the every-project import (#144) opens: the listed state, no step
        session,
        mode="replay",
        state=State.RCA_FAVOURABLE,
        expediente_id=stored["st5"].id,
        assumption=cases.Assumption("estado según el listado del SEIA", "import:st5"),
    )
    with pytest.raises(SeedError, match="imported case"):
        seed_demo(session, data, "st5", today=TODAY)
    assert cases.get_case(session, imported.id).version == 1  # untouched
