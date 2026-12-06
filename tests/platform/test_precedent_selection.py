"""Precedent selection by similarity for live DIA field review (HIF-261), with the model mocked."""

import json
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Expediente
from platform_api.services import precedent_field_review
from platform_api.services.precedent_field_review import precedent_rows
from platform_api.settings import get_velum_settings
from tests.platform.test_llm import KEY
from tests.platform.test_precedent_field_review import ADVICE, TEXT, answering, never_called, post


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("PLATFORM_LLM_PROVIDER", "velum")
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    monkeypatch.setenv("PLATFORM_VELUM_MAX_RETRIES", "0")
    get_velum_settings.cache_clear()
    yield
    get_velum_settings.cache_clear()


def _write_problems(tmp_path: Path, expediente: str, problems: Sequence[Mapping[str, object]]) -> None:
    problems_dir = tmp_path / "problems"
    problems_dir.mkdir(exist_ok=True)
    (problems_dir / f"{expediente}.json").write_text(json.dumps({"problems": list(problems)}), encoding="utf-8")


def test_two_projects_with_different_tipologias_get_different_precedents(
    session: Session,
    make_project: Callable[..., Expediente],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    make_project(
        seia_id=9000000101,
        name="Línea AT Sur",
        letra_tipologia="b.1",
        comunas="Colina",
        region="XIII",
        via="DIA",
    )
    make_project(
        seia_id=9000000202,
        name="Data Center Norte",
        letra_tipologia="ñ.3",
        comunas="Colina",
        region="XIII",
        via="DIA",
    )
    _write_problems(
        tmp_path,
        "9000000101",
        [
            {
                "id": "R1-B1-1",
                "round": 1,
                "theme": "normativa",
                "summary": "Acredite el cumplimiento de la norma eléctrica.",
            }
        ],
    )
    _write_problems(
        tmp_path,
        "9000000202",
        [{"id": "R1-N3-1", "round": 1, "theme": "normativa", "summary": "Acredite el cumplimiento del D.S. 38."}],
    )
    _write_problems(
        tmp_path,
        "2155167505",
        [{"id": "R1-FIXED-1", "round": 1, "theme": "normativa", "summary": "Acredite el cumplimiento general."}],
    )
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()
    model = answering(
        [
            {"problem_id": "R1-B1-1", "status": "parcial", "where": None, "advice": ADVICE},
            {"problem_id": "R1-N3-1", "status": "parcial", "where": None, "advice": ADVICE},
            {"problem_id": "R1-FIXED-1", "status": "parcial", "where": None, "advice": ADVICE},
        ]
    )

    try:
        resp_b1 = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "b.1", "comuna": "Colina", "instrumento": "DIA"},
            session=session,
        )
        resp_n3 = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "ñ.3", "comuna": "Colina", "instrumento": "DIA"},
            session=session,
        )
    finally:
        precedent_rows.cache_clear()

    assert resp_b1.status_code == 200
    assert resp_n3.status_code == 200
    b1_prec = resp_b1.json()["findings"][0]["precedent"]
    n3_prec = resp_n3.json()["findings"][0]["precedent"]
    assert b1_prec["expediente"] != n3_prec["expediente"]
    assert b1_prec["expediente"] == "9000000101"
    assert b1_prec["project"] == "Línea AT Sur"
    assert n3_prec["expediente"] == "9000000202"
    assert n3_prec["project"] == "Data Center Norte"


def test_same_tipologia_picks_same_comuna_precedent_by_similarity(
    session: Session,
    make_project: Callable[..., Expediente],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    make_project(
        seia_id=9000000301,
        name="Línea AT Pudahuel",
        letra_tipologia="b.1",
        comunas="Pudahuel",
        region="XIII",
        via="DIA",
    )
    make_project(
        seia_id=9000000302,
        name="Línea AT Valparaíso",
        letra_tipologia="b.1",
        comunas="Valparaíso",
        region="V",
        via="DIA",
    )
    _write_problems(
        tmp_path,
        "9000000301",
        [{"id": "R1-PUD-1", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento normativo."}],
    )
    _write_problems(
        tmp_path,
        "9000000302",
        [{"id": "R1-VAL-1", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento normativo."}],
    )
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()
    model = answering(
        [
            {"problem_id": "R1-PUD-1", "status": "parcial", "where": None, "advice": ADVICE},
            {"problem_id": "R1-VAL-1", "status": "parcial", "where": None, "advice": ADVICE},
        ]
    )

    try:
        resp_pud = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "b.1", "comuna": "Pudahuel"},
            session=session,
        )
        resp_val = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "b.1", "comuna": "Valparaíso"},
            session=session,
        )
    finally:
        precedent_rows.cache_clear()

    assert resp_pud.status_code == 200
    assert resp_val.status_code == 200
    assert resp_pud.json()["findings"][0]["precedent"]["expediente"] == "9000000301"
    assert resp_val.json()["findings"][0]["precedent"]["expediente"] == "9000000302"


def test_tipologia_without_comparable_precedent_returns_sin_precedentes(
    session: Session,
    make_project: Callable[..., Expediente],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    make_project(
        seia_id=9000000401,
        name="Data Center Colina",
        letra_tipologia="ñ.3",
        comunas="Colina",
        region="XIII",
        via="DIA",
    )
    _write_problems(
        tmp_path,
        "9000000401",
        [{"id": "R1-N3-1", "round": 1, "theme": "normativa", "summary": "Acredite el D.S. 38."}],
    )
    _write_problems(
        tmp_path,
        "2155167505",
        [{"id": "R1-FIXED-1", "round": 1, "theme": "normativa", "summary": "Acredite el D.S. 38."}],
    )
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()

    try:
        response = post(
            never_called,
            {"theme": "normativa", "text": TEXT, "tipologia": "c", "comuna": "Colina"},
            session=session,
        )
    finally:
        precedent_rows.cache_clear()

    assert response.status_code == 200
    assert response.json() == {"findings": [], "model": None, "reason": "sin_precedentes"}


def test_unmined_or_round_two_only_candidate_is_skipped(
    session: Session,
    make_project: Callable[..., Expediente],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    make_project(
        seia_id=9000000501,
        name="Línea AT Ronda Dos",
        letra_tipologia="b.1",
        comunas="Colina",
        region="XIII",
        via="DIA",
    )
    make_project(
        seia_id=9000000502,
        name="Línea AT Sin Archivo",
        letra_tipologia="b.1",
        comunas="Colina",
        region="XIII",
        via="DIA",
    )
    make_project(
        seia_id=9000000503,
        name="Línea AT Con Ronda Uno",
        letra_tipologia="b.1",
        comunas="Pudahuel",
        region="XIII",
        via="DIA",
    )
    _write_problems(
        tmp_path,
        "9000000501",
        [{"id": "R2-ONLY", "round": 2, "theme": "normativa", "summary": "Segunda ronda, aclare."}],
    )
    _write_problems(
        tmp_path,
        "9000000503",
        [{"id": "R1-OK", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento normativo."}],
    )
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()
    model = answering([{"problem_id": "R1-OK", "status": "parcial", "where": None, "advice": ADVICE}])

    try:
        response = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "b.1", "comuna": "Colina"},
            session=session,
        )
    finally:
        precedent_rows.cache_clear()

    assert response.status_code == 200
    assert response.json()["findings"][0]["precedent"]["expediente"] == "9000000503"


def test_advice_naming_the_selected_precedent_is_dropped(
    session: Session,
    make_project: Callable[..., Expediente],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    make_project(
        seia_id=9000000601,
        name="Línea AT Sur LT09",
        letra_tipologia="b.1",
        comunas="Talca",
        region="VII",
        via="DIA",
    )
    _write_problems(
        tmp_path,
        "9000000601",
        [
            {"id": "R1-1", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento 1."},
            {"id": "R1-2", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento 2."},
            {"id": "R1-3", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento 3."},
            {"id": "R1-4", "round": 1, "theme": "normativa", "summary": "Acredite cumplimiento 4."},
        ],
    )
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()
    model = answering(
        [
            {
                "problem_id": "R1-1",
                "status": "parcial",
                "where": None,
                "advice": "El texto no aborda Talca. Indica la zona.",
            },
            {
                "problem_id": "R1-2",
                "status": "parcial",
                "where": None,
                "advice": "Como en Línea AT Sur LT09, indica la zona.",
            },
            {
                "problem_id": "R1-3",
                "status": "parcial",
                "where": None,
                "advice": "Ver expediente 9000000601. Indica la zona.",
            },
            {"problem_id": "R1-4", "status": "parcial", "where": None, "advice": ADVICE},
        ]
    )

    try:
        response = post(
            model,
            {"theme": "normativa", "text": TEXT, "tipologia": "b.1", "comuna": "Talca"},
            session=session,
        )
    finally:
        precedent_rows.cache_clear()

    assert response.status_code == 200
    assert [f["precedent"]["problem_id"] for f in response.json()["findings"]] == ["R1-4"]
