"""J-03: a public clone, with no data/seia, seeds Kimal and ST5 from the corpus alone, and demo-check passes it."""

import csv
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Icsara, Observation, ParticipationProcess
from platform_api.services import cases, participation
from platform_api.services.seia_fsm_gen import State
from scripts.demo_check import counts
from scripts.seia_replay.demos import DEMOS, PUBLIC_DEMOS, current_simulation, seed_public_demo
from scripts.seia_replay.manifest import SANTIAGO
from scripts.seia_replay.public import PUBLIC_ICSARAS
from scripts.seia_replay.seed import GOLD, KIMAL, MODE, SIMULATION_DAYS
from tests.scripts.test_demo_check import _expediente as expediente
from tests.scripts.test_demo_check import _import_case as import_case
from tests.seia_replay.test_demos import TODAY, store_demo_expedientes


def _seed(session: Session, *, reset: bool = False) -> dict[str, int]:
    return {slug: seed_public_demo(session, slug, reset=reset, today=TODAY).simulation_case_id for slug in PUBLIC_DEMOS}


def test_the_public_demos_are_kimal_and_st5_each_with_a_public_seed() -> None:
    assert sorted(PUBLIC_DEMOS) == ["kimal", "st5"]
    assert set(PUBLIC_DEMOS.values()) == set(PUBLIC_ICSARAS)


def test_kimal_is_an_admitted_eia_simulation_with_a_30_day_pac_open_and_icsara_round_1(session: Session) -> None:
    stored = store_demo_expedientes(session)
    simulation = _seed(session)["kimal"]

    case = cases.get_case(session, simulation)
    assert (case.mode, case.state, "is_eia" in case.facts) == ("simulation", State.ADMITTED.value, True)
    [pac] = [w for w in participation.for_case(session, simulation, TODAY).windows if w.process.kind == "pac"]
    assert (pac.status, pac.process.opens_on, pac.process.closes_on) == (
        "open",
        TODAY,
        TODAY + timedelta(days=SIMULATION_DAYS),
    )
    # Round 1 on the real expediente: index row 219, 2024-01-29 (corpus benchmark-kimal-lo-aguirre.md).
    real = stored["kimal"]
    [icsara] = session.scalars(select(Icsara).where(col(Icsara.expediente_id) == real.id)).all()
    document = session.get(Document, icsara.document_id)
    assert document is not None
    assert (icsara.sequence, document.source_ref, document.generated_at) == (
        1,
        "evaluacion/219",
        datetime(2024, 1, 29, tzinfo=SANTIAGO),
    )
    with GOLD[KIMAL, 1].open(encoding="utf-8", newline="") as handle:
        keys = {row["obs_id"] for row in csv.DictReader(handle)}
    stored_keys = set(session.scalars(select(col(Observation.obs_key)).where(col(Observation.icsara_id) == icsara.id)))
    assert stored_keys == keys
    # The real windows, from the corpus; and no replay case: the record's steps are private.
    real_windows = session.scalar(
        select(func.count()).select_from(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == real.id)
    )
    assert real_windows == 2
    assert cases.find_case(session, expediente_id=real.id, mode=MODE) is None


def test_st5_gets_its_simulation_and_real_window_but_no_round(session: Session) -> None:
    stored = store_demo_expedientes(session)
    simulation = _seed(session)["st5"]

    assert cases.get_case(session, simulation).state == State.ADMITTED.value
    assert (
        session.scalar(select(func.count()).select_from(Icsara).where(col(Icsara.expediente_id) == stored["st5"].id))
        == 0
    )


def test_reseeding_adds_nothing_and_a_reset_opens_a_fresh_simulation(session: Session) -> None:
    store_demo_expedientes(session)
    first = _seed(session)
    rows = session.scalar(select(func.count()).select_from(Observation))

    assert _seed(session) == first
    assert session.scalar(select(func.count()).select_from(Observation)) == rows
    fresh = _seed(session, reset=True)
    assert all(fresh[slug] > first[slug] for slug in PUBLIC_DEMOS)
    assert current_simulation(session, "kimal") == fresh["kimal"]


def test_demo_check_passes_a_public_demo_with_no_territory(session: Session) -> None:
    store_demo_expedientes(session)
    _seed(session)
    # A snapshot point with no territory loaded: on the map, never offshore; and its imported case.
    import_case(session, expediente(session, 1, "surveyed"))

    found = counts(session, TODAY, public=True)

    assert [c.what for c in found if not c.ok] == []
    assert not any(slug in c.what for c in found for slug in set(DEMOS) - set(PUBLIC_DEMOS))
    assert not any("replay case" in c.what for c in found)
