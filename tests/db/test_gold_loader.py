"""HIF-65: the corpus gold sets load into S6 with keys, chapters, labels and locators only, never text.

The ST5 and Kimal expedientes are synthetic rows carrying their public e-SEIA ids; the gold CSVs are the
corpus files themselves, so the row counts below are the corpus's."""

import csv
import json
import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.gold import GOLD_DIR, GOLD_SETS, GoldLoadError, load_gold
from hif_db.models import Document, Expediente, GoldItem, GoldLink, GoldSet, Icsara, Observation, Project

ST5, KIMAL = 2161802015, 2160211381
FREE_TEXT_COLUMNS = ("notes", "dia_chapter", "agency_attributed", "topic")


def _expediente(session: Session, seia_id: int) -> Expediente:
    project = Project(key=f"seia:{seia_id}", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=seia_id, name="Synthetic")
    session.add(e)
    session.flush()
    return e


@pytest.fixture
def expedientes(session: Session) -> dict[int, Expediente]:
    return {seia_id: _expediente(session, seia_id) for seia_id in (ST5, KIMAL)}


def _counts(session: Session, slug: str) -> tuple[int, int, int]:
    gold_set = session.scalars(select(GoldSet).where(col(GoldSet.slug) == slug)).one()
    items = session.scalar(select(func.count()).select_from(GoldItem).where(col(GoldItem.gold_set_id) == gold_set.id))
    detectable = session.scalar(
        select(func.count())
        .select_from(GoldItem)
        .where(col(GoldItem.gold_set_id) == gold_set.id, col(GoldItem.label) == "pre_filing_detectable")
    )
    links = session.scalar(
        select(func.count()).select_from(GoldLink).join(GoldItem).where(col(GoldItem.gold_set_id) == gold_set.id)
    )
    return items or 0, detectable or 0, links or 0


def test_loads_the_st5_and_kimal_gold_with_the_corpus_row_counts(
    session: Session, expedientes: dict[int, Expediente]
) -> None:
    loaded = load_gold(session, GOLD_DIR)

    assert {(g.slug, g.version, g.inserted) for g in loaded} == {
        ("st5-icsara1", 1, True),
        ("st5-icsara2", 1, True),
        ("kimal-icsara1", 1, True),
    }
    assert _counts(session, "st5-icsara1") == (125, 26, 0)
    assert _counts(session, "st5-icsara2") == (46, 26, 21)  # 21 linked to a round-1 parent
    assert _counts(session, "kimal-icsara1") == (346, 44, 0)
    chapters = set(
        session.scalars(select(col(GoldItem.chapter_no)).join(GoldSet).where(col(GoldSet.slug) == "kimal-icsara1"))
    )
    assert {"I", "V", "XV"} <= chapters
    parent = session.scalars(select(GoldLink).join(GoldItem).where(col(GoldItem.item_key) == "R2-C1-1.1")).one()
    assert (parent.relation, parent.target_type, parent.target_key) == (
        "parent_observation",
        "observation",
        "R1-C1-001",
    )


def test_no_text_field_is_filled(session: Session, expedientes: dict[int, Expediente]) -> None:
    load_gold(session, GOLD_DIR)
    stored = json.dumps(
        [
            [i.item_key, i.chapter_no, i.label, i.kind, i.evidence_refs, i.attributes]
            for i in session.scalars(select(GoldItem))
        ],
        ensure_ascii=False,
    )
    for spec in GOLD_SETS:
        with (GOLD_DIR / spec.file).open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                for column in FREE_TEXT_COLUMNS:
                    text = (row.get(column) or "").strip()
                    if len(text) > 12:
                        assert text not in stored, f"{spec.file}:{row['obs_id']} leaks its {column}"
    assert all(
        "notes" not in i.attributes and "annotator" not in i.attributes for i in session.scalars(select(GoldItem))
    )


def test_reloading_unchanged_gold_writes_nothing_and_a_changed_file_is_a_new_version(
    session: Session, expedientes: dict[int, Expediente], tmp_path: Path
) -> None:
    for spec in GOLD_SETS:
        shutil.copy(GOLD_DIR / spec.file, tmp_path / spec.file)
    load_gold(session, tmp_path)
    assert all(not g.inserted for g in load_gold(session, tmp_path))

    changed = tmp_path / "st5-icsara1.csv"
    changed.write_text(changed.read_text(encoding="utf-8").replace(",high,", ",medium,", 1), encoding="utf-8")
    again = {g.slug: g for g in load_gold(session, tmp_path)}
    assert (again["st5-icsara1"].version, again["st5-icsara1"].inserted) == (2, True)
    assert not again["kimal-icsara1"].inserted
    versions = session.scalars(select(col(GoldSet.version)).where(col(GoldSet.slug) == "st5-icsara1"))
    assert sorted(versions) == [1, 2]  # the first version is kept, never overwritten


def _observation(session: Session, expediente: Expediente, key: str) -> Observation:
    doc = Document(expediente_id=expediente.id, source_ref="evaluacion/icsara1")
    session.add(doc)
    session.flush()
    icsara = Icsara(expediente_id=expediente.id, document_id=doc.id, sequence=1, kind="icsara")
    session.add(icsara)
    session.flush()
    obs = Observation(icsara_id=icsara.id, obs_key=key, chapter_no="1", number="1")
    session.add(obs)
    session.flush()
    return obs


def _observation_links(session: Session) -> list[tuple[str, int | None]]:
    return [(k, o) for k, o in session.execute(select(col(GoldItem.item_key), col(GoldItem.observation_id)))]


def test_an_item_points_at_its_observation_when_the_icsara_is_imported(
    session: Session, expedientes: dict[int, Expediente]
) -> None:
    obs = _observation(session, expedientes[ST5], "R1-C1-001")

    load_gold(session, GOLD_DIR)

    rows = _observation_links(session)
    assert ("R1-C1-001", obs.id) in rows
    assert all(observation_id is None for key, observation_id in rows if key != "R1-C1-001")


def test_a_reload_links_observations_imported_after_the_gold(
    session: Session, expedientes: dict[int, Expediente]
) -> None:
    load_gold(session, GOLD_DIR)
    obs = _observation(session, expedientes[ST5], "R1-C1-001")

    again = load_gold(session, GOLD_DIR)

    assert all(not g.inserted for g in again)  # the files are unchanged: no new version
    assert ("R1-C1-001", obs.id) in _observation_links(session)


def test_a_row_outside_the_vocabulary_is_a_load_error_naming_file_and_key(
    session: Session, expedientes: dict[int, Expediente], tmp_path: Path
) -> None:
    for spec in GOLD_SETS:
        shutil.copy(GOLD_DIR / spec.file, tmp_path / spec.file)
    bad = tmp_path / "st5-icsara1.csv"
    bad.write_text(bad.read_text(encoding="utf-8").replace(",high,", ",certain,", 1), encoding="utf-8")
    with pytest.raises(GoldLoadError, match=r"st5-icsara1\.csv: R1-C1-001"):
        load_gold(session, tmp_path)


def test_a_missing_expediente_is_an_error_naming_it(session: Session) -> None:
    with pytest.raises(GoldLoadError, match=str(ST5)):
        load_gold(session, GOLD_DIR)
