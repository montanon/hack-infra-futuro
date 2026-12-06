"""J-03: a public clone, with no data/seia, seeds Kimal and ST5 from the corpus alone, and demo-check passes it."""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Icsara, Observation, ParticipationProcess
from platform_api.services import cases, participation
from platform_api.services.seia_fsm_gen import State
from scripts.demo_check import counts
from scripts.seia_replay.demos import DEMOS, PUBLIC_DEMOS, current_simulation, seed_public_demo
from scripts.seia_replay.manifest import SANTIAGO
from scripts.seia_replay.public import PUBLIC_ICSARAS, seed_public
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


def _kimal_texts(session: Session, expediente_id: int) -> dict[str, str | None]:
    [icsara] = session.scalars(select(Icsara).where(col(Icsara.expediente_id) == expediente_id)).all()
    rows = session.scalars(select(Observation).where(col(Observation.icsara_id) == icsara.id)).all()
    return {row.obs_key: row.text for row in rows}


def _export(session: Session, path: Path, keys: set[str]) -> dict[str, str]:
    """A synthetic export of Kimal's round 1, by number as the export writes it; obs_key -> number."""
    query = select(col(Observation.obs_key), col(Observation.number)).where(col(Observation.obs_key).in_(keys))
    numbers: dict[str, str] = dict(session.execute(query).all())
    texts = {number: f"Texto sintético {number}" for number in numbers.values()}
    path.write_text(json.dumps({"rounds": [{"seia_id": KIMAL, "sequence": 1, "key": "number", "texts": texts}]}))
    return numbers


def test_the_public_seed_fills_null_texts_from_the_private_export_on_an_already_seeded_database(
    session: Session, tmp_path: Path
) -> None:
    real = store_demo_expedientes(session)["kimal"]
    export = tmp_path / "icsara_text.json"
    assert seed_public(session, KIMAL, today=TODAY, private_texts=export).texts == 0  # no export: a no-op
    before = _kimal_texts(session, real.id)
    assert set(before.values()) == {None}
    kept = min(before)
    session.scalars(select(Observation).where(col(Observation.obs_key) == kept)).one().text = "Ya cargado"
    session.flush()
    numbers = _export(session, export, set(before))

    report = seed_public(session, KIMAL, today=TODAY, private_texts=export)
    after = _kimal_texts(session, real.id)
    assert set(after) == set(before)  # no row added
    assert report.texts == len(before) - 1
    assert after[kept] == "Ya cargado"
    assert all(after[key] == f"Texto sintético {numbers[key]}" for key in after if key != kept)
    assert seed_public(session, KIMAL, today=TODAY, private_texts=export).texts == 0


def test_the_public_demos_command_fills_from_the_export_by_default(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # seed_public.sh runs `demos --public`, which seeds each demo with seed_public_demo and the default export.
    real = store_demo_expedientes(session)["kimal"]
    export = tmp_path / "icsara_text.json"
    monkeypatch.setattr(seed_public, "__kwdefaults__", {**(seed_public.__kwdefaults__ or {}), "private_texts": export})
    seed_public_demo(session, "kimal", today=TODAY)
    keys = set(_kimal_texts(session, real.id))
    _export(session, export, keys)
    assert seed_public_demo(session, "kimal", today=TODAY).texts == len(keys)
    assert None not in _kimal_texts(session, real.id).values()
