"""Replaying real expedientes through the SEIA kernel (HIF-103).

The synthetic manifests below use the private repo's format, so these run in CI; the last test
uses the real cases and skips when the private `data/seia` submodule is absent.
"""

import os
from pathlib import Path

import pytest

from platform_api.services.seia_fsm_gen import State
from scripts.seia_replay.doc_types import UnmappedDocTypeError, classify
from scripts.seia_replay.manifest import read_case
from scripts.seia_replay.replay import CASES, format_report, replay

ROOT = Path(__file__).resolve().parents[2]


def write_manifest(tmp_path: Path, name: str, lines: list[str]) -> Path:
    folder = tmp_path / "manifests"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def row(no: int, doc_type: str, date: str) -> str:
    return f"{no} ¦  ¦  ¦ {doc_type} ¦ Sender ¦  ¦ {date} ¦ documento:{1000 + no}"


DIA_HAPPY = [
    row(1, "Declaración de impacto ambiental (DIA)", "01/02/2024 10:00:00"),
    row(2, "Resolución de Admisibilidad", "05/02/2024 10:00:00"),
    row(3, "Oficio pronunciamiento con observaciones a la DIA", "01/03/2024 10:00:00"),
    row(
        4,
        "Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones a la DIA (ICSARA)",
        "10/03/2024 10:00:00",
    ),
    row(5, "Notificación de documento", "10/03/2024 11:00:00"),
    row(6, "Adenda", "10/05/2024 10:00:00"),
    row(7, "Oficio pronunciamiento conforme sobre adenda", "01/06/2024 10:00:00"),
    row(8, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/07/2024 10:00:00"),
    row(9, "Resolución de Calificación Ambiental (RCA)", "01/08/2024 10:00:00"),
]


def test_a_dia_that_follows_the_law_replays_to_a_favourable_rca(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", DIA_HAPPY)
    report = replay("100", read_case(data, "100"), kind="dia")
    assert report.final_state is State.RCA_FAVOURABLE
    assert report.rejections == []
    assert report.accepted == 8
    assert report.skipped == 1


def test_documents_replay_in_date_order_not_row_order(tmp_path: Path) -> None:
    shuffled = [DIA_HAPPY[1], DIA_HAPPY[0], *DIA_HAPPY[2:]]
    shuffled[0] = shuffled[0].replace("2 ¦", "1 ¦", 1)
    shuffled[1] = shuffled[1].replace("1 ¦", "2 ¦", 1)
    data = write_manifest(tmp_path, "100.txt", shuffled)
    report = replay("100", read_case(data, "100"), kind="dia")
    assert report.rejections == []
    assert report.final_state is State.RCA_FAVOURABLE


def test_a_date_without_a_time_sorts_as_the_start_of_that_day(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", [*DIA_HAPPY[:2], row(3, "Notificación de documento", "05/02/2024")])
    [first, second, third] = read_case(data, "100")
    assert (first.no, second.no, third.no) == (1, 3, 2)


def test_a_rejected_step_is_reported_and_the_case_stays_where_it_was(tmp_path: Path) -> None:
    data = write_manifest(
        tmp_path,
        "100.txt",
        [
            DIA_HAPPY[0],
            row(2, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "02/02/2024 10:00:00"),
        ],
    )
    report = replay("100", read_case(data, "100"), kind="dia")
    assert report.final_state is State.FILED
    [rejection] = report.rejections
    assert rejection.step == 2
    assert rejection.doc_type.startswith("Informe consolidado de la evaluación")
    assert "issue_ice is not allowed in state filed" in rejection.reason


def test_an_act_the_kernel_does_not_model_is_reported_as_a_rejection(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", DIA_HAPPY)
    write_manifest(
        tmp_path,
        "100-recursos.txt",
        [
            "## 900 Solicitud de invalidación (RCA); appeals tab: filed 01/09/2024, Resuelto (Rechazado)",
            row(1, "Recurso de Invalidación", "01/09/2024 10:00:00"),
        ],
    )
    report = replay("100", read_case(data, "100"), kind="dia")
    [rejection] = report.rejections
    assert rejection.doc_type == "Recurso de Invalidación"
    assert rejection.reason.startswith("no kernel event")
    assert report.final_state is State.RCA_FAVOURABLE


def test_a_document_type_with_no_rule_stops_the_replay_by_name(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", [row(1, "Un tipo de documento nuevo", "01/02/2024 10:00:00")])
    with pytest.raises(UnmappedDocTypeError, match="Un tipo de documento nuevo"):
        replay("100", read_case(data, "100"), kind="dia")


def test_the_report_names_each_figure_the_issue_asks_for(tmp_path: Path) -> None:
    data = write_manifest(
        tmp_path,
        "100.txt",
        [
            DIA_HAPPY[0],
            row(2, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "02/02/2024 10:00:00"),
        ],
    )
    text = format_report(replay("100", read_case(data, "100"), kind="dia"))
    for label in ("accepted", "final state: filed", "first rejection: step 2", "skipped", "inferred rows used"):
        assert label in text


def real_data() -> Path:
    return Path(os.environ.get("SEIA_DATA", ROOT / "data" / "seia"))


@pytest.mark.skipif(not (real_data() / "manifests").is_dir(), reason="private data/seia submodule not checked out")
def test_every_real_document_type_has_a_rule_and_every_case_replays() -> None:
    for expediente, (_name, kind) in CASES.items():
        docs = read_case(real_data(), expediente)
        assert docs, expediente
        for doc in docs:
            classify(doc, kind)
        report = replay(expediente, docs, kind=kind)
        assert report.accepted > 0
