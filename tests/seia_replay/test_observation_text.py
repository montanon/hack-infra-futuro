"""A seeded ICSARA observation gets the SEA's text from the round's document in the private data, when
it is there: by number from the ICSARA's text, or by key from a CSV of the round's observations. Never
a new row, never over a stored text; with no document the text stays null. Synthetic fixtures only."""

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Icsara, Observation, Project
from scripts.seia_replay import observation_text
from scripts.seia_replay.replay import CASES, Case, Outcome
from scripts.seia_replay.seed import GOLD, seed_case
from tests.seia_replay.manifests import DIA_HAPPY, write_manifest

SEIA_ID = "100"
GOLD_CSV = "obs_id,chapter,label\nK1-I-0001,I,x\nK1-I-0002,I,x\nK1-II-0004,II,x\n"
ICSARA = (
    "Informe de prueba\n"
    "     I.      Primer capítulo\n"
    "1. Primera observación,\n"
    "   en dos líneas.\n"
    "2.\n"
    "3. Tercera, que no está en la gold.\n"
    "\n"
    "     II.     Segundo capítulo\n"
    "4.Cuarta observación.\n"
)
ROWS = (
    "obs_id,round,icsara_number,text\nK1-I-0001,1,1,Texto uno\nK1-II-0004,1,4,Texto cuatro\nK1-I-0002,2,2,Otra ronda\n"
)
TEXTS = {(SEIA_ID, 1): "docs/icsara.txt"}


@pytest.fixture
def data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, session: Session) -> tuple[Path, dict[tuple[str, int], Path]]:
    monkeypatch.setitem(CASES, SEIA_ID, Case("Synthetic DIA", "dia", Outcome.FAVOURABLE, "synthetic"))
    root = write_manifest(tmp_path, f"{SEIA_ID}.txt", DIA_HAPPY)
    gold = tmp_path / "gold.csv"
    gold.write_text(GOLD_CSV, encoding="utf-8")
    project = Project(key=f"seia:{SEIA_ID}", name="Synthetic")
    session.add(project)
    session.flush()
    session.add(Expediente(project_id=project.id, seia_id=int(SEIA_ID), name="Synthetic DIA"))
    session.flush()
    return root, {(SEIA_ID, 1): gold}


def _write(root: Path, relative: str, content: str) -> None:
    (root / relative).parent.mkdir(parents=True, exist_ok=True)
    (root / relative).write_text(content, encoding="utf-8")


def _seed(session: Session, data: tuple[Path, dict[tuple[str, int], Path]], texts: dict[tuple[str, int], str]) -> None:
    root, gold = data
    seed_case(session, root, SEIA_ID, gold, windows={}, simulations={}, observation_texts=texts)


def _texts(session: Session) -> dict[str, str | None]:
    rows = session.scalars(
        select(Observation)
        .join(Icsara, col(Icsara.id) == col(Observation.icsara_id))
        .join(Expediente, col(Expediente.id) == col(Icsara.expediente_id))
        .where(col(Expediente.seia_id) == int(SEIA_ID))
    )
    return {o.obs_key: o.text for o in rows}


def test_observations_get_their_text_by_number_from_the_rounds_icsara(
    session: Session, data: tuple[Path, dict[tuple[str, int], Path]]
) -> None:
    _write(data[0], "docs/icsara.txt", ICSARA)
    _seed(session, data, TEXTS)
    # 2 is an empty entry: null. 3 is not in the gold: no new row.
    assert _texts(session) == {
        "K1-I-0001": "Primera observación, en dos líneas.",
        "K1-I-0002": None,
        "K1-II-0004": "Cuarta observación.",
    }


def test_without_the_document_the_text_stays_null(
    session: Session, data: tuple[Path, dict[tuple[str, int], Path]]
) -> None:
    _seed(session, data, TEXTS)
    assert set(_texts(session).values()) == {None}


def test_a_stored_text_is_never_overwritten_and_a_rerun_fills_what_is_missing(
    session: Session, data: tuple[Path, dict[tuple[str, int], Path]]
) -> None:
    _seed(session, data, {})
    row = session.scalars(select(Observation).where(col(Observation.obs_key) == "K1-I-0001")).one()
    row.text = "Ya cargado"
    session.flush()
    _write(data[0], "docs/icsara.txt", ICSARA)
    _seed(session, data, TEXTS)
    _seed(session, data, TEXTS)
    assert _texts(session) == {"K1-I-0001": "Ya cargado", "K1-I-0002": None, "K1-II-0004": "Cuarta observación."}


def test_a_csv_of_the_rounds_observations_gives_text_by_key_for_that_round_only(
    session: Session, data: tuple[Path, dict[tuple[str, int], Path]]
) -> None:
    _write(data[0], "gold/rows.csv", ROWS)
    _seed(session, data, {(SEIA_ID, 1): "gold/rows.csv"})
    assert _texts(session) == {"K1-I-0001": "Texto uno", "K1-I-0002": None, "K1-II-0004": "Texto cuatro"}


def test_a_pdf_without_pdftotext_leaves_the_text_null(
    session: Session, data: tuple[Path, dict[tuple[str, int], Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(data[0], "docs/icsara.pdf", "%PDF-1.4 not really")
    monkeypatch.setattr("shutil.which", lambda _: None)
    _seed(session, data, {(SEIA_ID, 1): "docs/icsara.pdf"})
    assert set(_texts(session).values()) == {None}


def test_every_configured_round_has_a_gold_set() -> None:
    assert set(observation_text.OBSERVATION_TEXTS) <= set(GOLD)
