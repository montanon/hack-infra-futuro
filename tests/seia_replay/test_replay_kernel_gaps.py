"""Kernel gaps the real cases exposed (HIF-103), each closed by its own issue."""

from pathlib import Path

from platform_api.services.seia_fsm_gen import State
from scripts.seia_replay.manifest import read_case
from scripts.seia_replay.replay import Outcome, replay
from tests.seia_replay.manifests import DIA_HAPPY, EIA_START, row, write_manifest


def test_a_late_agency_report_while_the_adenda_is_pending_is_recorded_not_rejected(tmp_path: Path) -> None:
    # HIF-114: every real case has one (Cerrillos 4, ST5 3, EDCSCL11 1, Kimal 50).
    late = row(10, "Oficio pronunciamiento con observaciones a la DIA", "01/04/2024 10:00:00")
    data = write_manifest(tmp_path, "100.txt", [*DIA_HAPPY, late])
    report = replay("100", read_case(data, "100"), kind="dia", rca=Outcome.FAVOURABLE)

    assert report.rejections == []
    assert report.final_state is State.RCA_FAVOURABLE


def test_an_agencys_visacion_of_an_eias_ice_is_recorded_before_the_rca(tmp_path: Path) -> None:
    # HIF-116: RSEIA art. 44; Kimal has 76 of them.
    pac = [row(3, "Oficio envío de EIA a participación ciudadana", "06/02/2024 10:00:00")]
    pac.append(row(4, "Informe final PAC", "01/06/2024 10:00:00"))
    ice = row(5, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/07/2024 10:00:00")
    visa = row(6, "Visación informe consolidado de la evaluación", "03/07/2024 10:00:00")
    data = write_manifest(tmp_path, "100.txt", [*EIA_START, *pac, ice, visa])
    report = replay("100", read_case(data, "100"), kind="eia")

    assert report.rejections == []
    assert report.final_state is State.ICE_ISSUED


def test_a_dias_pac_ordered_after_the_first_icsara_is_accepted(tmp_path: Path) -> None:
    # HIF-118: RSEIA art. 53; ST5's PAC opened a month after its ICSARA.
    late_open = row(6, "Resolución que Resuelve Solicitud de Inicio de PAC", "20/05/2024 10:00:00")
    docs = [*DIA_HAPPY[:6], late_open, *DIA_HAPPY[6:]]
    data = write_manifest(tmp_path, "100.txt", docs)
    report = replay("100", read_case(data, "100"), kind="dia", rca=Outcome.FAVOURABLE)

    assert not [r for r in report.rejections if "open_pac" in r.reason]
