"""Replaying real expedientes through the SEIA kernel (HIF-103).

The synthetic manifests below use the private repo's format, so these run in CI; the last test
uses the real cases and skips when the private `data/seia` submodule is absent.
"""

import os
from pathlib import Path

import pytest

from platform_api.services.seia_fsm_gen import State
from scripts.seia_replay.doc_types import Skip, UnmappedDocTypeError, classify
from scripts.seia_replay.manifest import read_case
from scripts.seia_replay.replay import CASES, format_report, replay

ROOT = Path(__file__).resolve().parents[2]


def write_manifest(tmp_path: Path, name: str, lines: list[str]) -> Path:
    folder = tmp_path / "manifests"
    folder.mkdir(parents=True, exist_ok=True)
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


def test_a_document_type_with_no_rule_stops_the_replay_by_where_it_is_not_by_its_text(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", [row(1, "Un tipo de documento nuevo", "01/02/2024 10:00:00")])
    with pytest.raises(UnmappedDocTypeError, match=r"document 1 of evaluacion/index") as raised:
        replay("100", read_case(data, "100"), kind="dia")
    assert "nuevo" not in str(raised.value)
    assert raised.value.doc_type == "Un tipo de documento nuevo"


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


# Review findings (HIF-103 review lens)

EIA_START = [
    row(1, "Estudio de impacto ambiental", "01/02/2024 10:00:00"),
    row(2, "Resolución de Admisibilidad", "05/02/2024 10:00:00"),
]


def test_every_rule_that_can_be_printed_matches_a_whole_type_so_no_name_can_ride_along() -> None:
    from scripts.seia_replay.doc_types import RULES

    for rule in RULES:
        if not isinstance(rule.mapping, Skip):
            assert rule.pattern.startswith("^"), rule.pattern
            assert rule.pattern.endswith("$"), rule.pattern
        assert rule.pattern.strip("^$") not in (".", ".*"), "a catch-all hides new types"


def test_a_type_with_extra_text_after_a_known_one_is_unmapped_not_echoed(tmp_path: Path) -> None:
    data = write_manifest(
        tmp_path, "100.txt", [*DIA_HAPPY[:2], row(3, "Solicitud de inicio de PAC persona natural Juan", "06/02/2024")]
    )
    with pytest.raises(UnmappedDocTypeError) as raised:
        replay("100", read_case(data, "100"), kind="dia")
    assert "Juan" not in str(raised.value)


def test_an_unexpected_type_in_a_tab_is_unmapped_not_skipped(tmp_path: Path) -> None:
    data = write_manifest(
        tmp_path, "100-pcpi.txt", ["## pcpi Proceso de consulta", row(1, "Resolución de algo nuevo", "06/02/2024")]
    )
    with pytest.raises(UnmappedDocTypeError):
        replay("100", read_case(data, "100"), kind="eia")


def test_a_publication_is_the_titulars_extract_in_an_eia_and_seas_list_in_a_dia(tmp_path: Path) -> None:
    pub = row(3, "Registro de publicación en Diario Oficial", "06/02/2024 10:00:00")
    eia = replay("100", read_case(write_manifest(tmp_path / "e", "100.txt", [*EIA_START, pub]), "100"), kind="eia")
    dia = replay("100", read_case(write_manifest(tmp_path / "d", "100.txt", [*DIA_HAPPY[:2], pub]), "100"), kind="dia")
    assert (eia.accepted, eia.rejections) == (3, [])
    assert (dia.accepted, dia.rejections) == (3, [])
    assert dia.inferred
    assert not eia.inferred


def test_an_open_pac_blocks_the_ice_until_its_final_report(tmp_path: Path) -> None:
    ice = row(5, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/07/2024 10:00:00")
    opened = [*EIA_START, row(3, "Oficio envío de EIA a participación ciudadana", "06/02/2024 10:00:00")]
    blocked = replay("100", read_case(write_manifest(tmp_path / "a", "100.txt", [*opened, ice]), "100"), kind="eia")
    assert blocked.final_state is State.ADMITTED
    assert "participation_closed" in blocked.rejections[0].reason
    closed = [*opened, row(4, "Informe final PAC", "01/06/2024 10:00:00"), ice]
    passed = replay("100", read_case(write_manifest(tmp_path / "b", "100.txt", closed), "100"), kind="eia")
    assert passed.final_state is State.ICE_ISSUED


def test_a_pac_the_kernel_refused_to_open_still_counts_as_open(tmp_path: Path) -> None:
    late_open = row(5, "Resolución que Resuelve Solicitud de Inicio de PAC", "20/03/2024 10:00:00")
    docs = [*DIA_HAPPY[:4], late_open, *DIA_HAPPY[5:]]
    report = replay("100", read_case(write_manifest(tmp_path, "100.txt", docs), "100"), kind="dia")
    reasons = [r.reason for r in report.rejections]
    assert any("open_pac" in r for r in reasons)
    assert any("participation_closed" in r for r in reasons)


def test_a_final_report_for_a_pac_that_never_opened_is_a_rejection(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", [*EIA_START, row(3, "Informe final PAC", "06/02/2024 10:00:00")])
    [rejection] = replay("100", read_case(data, "100"), kind="eia").rejections
    assert "is not open" in rejection.reason


def test_a_guard_rejection_reports_the_kernels_legal_source(tmp_path: Path) -> None:
    opened = [*EIA_START, row(3, "Oficio envío de EIA a participación ciudadana", "06/02/2024 10:00:00")]
    ice = row(4, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/07/2024 10:00:00")
    report = replay("100", read_case(write_manifest(tmp_path, "100.txt", [*opened, ice]), "100"), kind="eia")
    assert report.rejections[0].legal_source == "RSEIA arts. 44, 56"
    assert "[RSEIA arts. 44, 56]" in format_report(report)


def test_a_manifest_with_an_extra_empty_column_reads_type_and_date(tmp_path: Path) -> None:
    line = "1 ¦ 22.371/19 ¦ ¦ Declaración de impacto ambiental (DIA) ¦ X ¦ ¦ 07/11/2019 08:42:19 ¦ ¦ URL x"
    [doc] = read_case(write_manifest(tmp_path, "100.txt", [line]), "100")
    assert (doc.doc_type, doc.date.year) == ("Declaración de impacto ambiental (DIA)", 2019)


def test_a_malformed_row_names_its_file_and_line(tmp_path: Path) -> None:
    data = write_manifest(tmp_path, "100.txt", [DIA_HAPPY[0], "not a row"])
    with pytest.raises(ValueError, match=r"100\.txt:2"):
        read_case(data, "100")


def test_the_command_exits_2_without_data_and_on_an_unknown_expediente(tmp_path: Path) -> None:
    from scripts.seia_replay.replay import main

    assert main(["--data", str(tmp_path)]) == 2
    write_manifest(tmp_path, "100.txt", DIA_HAPPY)
    with pytest.raises(SystemExit):
        main(["--data", str(tmp_path), "999"])
