"""Gap A: a seeded ICSARA observation carries its chapter's title when the corpus documents the
round's chapter table, by one rule for every expediente; a round with no table keeps the number only."""

import csv
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Icsara, Observation, Project
from scripts.seia_replay.chapters import CHAPTER_TITLES
from scripts.seia_replay.replay import CASES, Case, Outcome
from scripts.seia_replay.seed import GOLD, gold_key, seed_case
from tests.seia_replay.manifests import DIA_HAPPY, write_manifest

SEIA_ID = "100"
TITLES = {(SEIA_ID, 1): {"I": "Descripción del proyecto", "II": "Área de influencia"}}


@pytest.fixture
def synthetic(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Path, dict[tuple[str, int], Path]]:
    monkeypatch.setitem(CASES, SEIA_ID, Case("Synthetic DIA", "dia", Outcome.FAVOURABLE, "synthetic"))
    data = write_manifest(tmp_path, f"{SEIA_ID}.txt", DIA_HAPPY)
    gold = tmp_path / "gold.csv"
    gold.write_text("obs_id,chapter,label\nK1-I-0005,I,x\nK1-II-0012,II,x\n")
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


def _titles(session: Session, expediente: Expediente) -> list[tuple[str, str | None]]:
    rows = session.scalars(
        select(Observation)
        .join(Icsara, col(Icsara.id) == col(Observation.icsara_id))
        .where(col(Icsara.expediente_id) == expediente.id)
    )
    return sorted((o.chapter_no, o.chapter_title) for o in rows)


def test_with_a_table_every_observation_gets_its_chapter_title(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    seed_case(session, data, SEIA_ID, gold, chapter_titles=TITLES, windows={}, simulations={})
    assert _titles(session, expediente) == [("I", "Descripción del proyecto"), ("II", "Área de influencia")]


def test_without_a_table_titles_stay_null(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    seed_case(session, data, SEIA_ID, gold, chapter_titles={}, windows={}, simulations={})
    assert _titles(session, expediente) == [("I", None), ("II", None)]


def test_a_rerun_is_idempotent(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    seed_case(session, data, SEIA_ID, gold, chapter_titles=TITLES, windows={}, simulations={})
    seed_case(session, data, SEIA_ID, gold, chapter_titles=TITLES, windows={}, simulations={})
    assert _titles(session, expediente) == [("I", "Descripción del proyecto"), ("II", "Área de influencia")]


def test_an_existing_row_with_a_null_title_gets_it_on_a_rerun(
    session: Session, synthetic: tuple[Path, dict[tuple[str, int], Path]], expediente: Expediente
) -> None:
    data, gold = synthetic
    seed_case(session, data, SEIA_ID, gold, chapter_titles={}, windows={}, simulations={})
    seed_case(session, data, SEIA_ID, gold, chapter_titles=TITLES, windows={}, simulations={})
    assert _titles(session, expediente) == [("I", "Descripción del proyecto"), ("II", "Área de influencia")]


def test_each_corpus_table_covers_every_chapter_its_gold_uses() -> None:
    assert CHAPTER_TITLES, "the corpus documents at least one ICSARA's chapters"
    for round_key, table in CHAPTER_TITLES.items():
        with GOLD[round_key].open(encoding="utf-8", newline="") as handle:
            chapters = {gold_key(row["obs_id"])[0] for row in csv.DictReader(handle)}
        assert chapters <= set(table), round_key
