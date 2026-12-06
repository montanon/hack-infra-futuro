"""Invalidación and reposición in the replay (HIF-120, ADR-0033).

An invalidación request holds standing and its period only when the SEA opened the procedure on
it, as a reclamación does when the SEA admits it (HIF-158). A reposición's period runs from the
notification of the act it challenges, which the record does not give: its filing is rejected for
that fact, and its rejection by the SEA is still replayed.
"""

from pathlib import Path

from platform_api.services.seia_fsm_gen import State
from scripts.seia_replay.manifest import read_case
from scripts.seia_replay.replay import CaseReport, Outcome, replay
from tests.seia_replay.manifests import DIA_HAPPY, row, write_manifest

INVALIDACION = "## 900 Solicitud de invalidación (RCA 1/2024); appeals tab: filed 01/09/2024, Resuelto (Rechazado)"


def _replay(tmp_path: Path, appeals: list[str]) -> CaseReport:
    data = write_manifest(tmp_path, "100.txt", DIA_HAPPY)
    write_manifest(tmp_path, "100-recursos.txt", appeals)
    return replay("100", read_case(data, "100"), kind="dia", rca=Outcome.FAVOURABLE)


def test_an_invalidacion_the_sea_opened_is_replayed_and_does_not_stop_the_rca_becoming_firm(tmp_path: Path) -> None:
    report = _replay(
        tmp_path,
        [
            INVALIDACION,
            row(1, "Recurso de Invalidación", "01/09/2024 10:00:00"),
            row(2, "Resolución Inicia proceso de invalidación", "15/09/2024 10:00:00"),
            row(3, "Rechaza solicitud de invalidación", "01/12/2024 10:00:00"),
            row(4, "Resolución rechaza recurso administrativo", "01/12/2024 10:05:00"),
        ],
    )
    assert report.rejections == []
    assert report.final_state is State.RCA_FIRM_FAVOURABLE  # invalidación does not suspend (art. 57)


def test_an_invalidacion_the_sea_never_opened_lacks_standing_and_its_period(tmp_path: Path) -> None:
    report = _replay(tmp_path, [INVALIDACION, row(1, "Recurso de Invalidación", "01/09/2024 10:00:00")])
    [rejection] = report.rejections
    assert "actor_has_standing" in rejection.reason
    assert "within_invalidacion_period" in rejection.reason


def test_a_reposicion_lacks_its_period_and_its_rejection_is_still_replayed(tmp_path: Path) -> None:
    report = _replay(
        tmp_path,
        [
            "## 901 Recurso de Reposición; appeals tab: filed 01/09/2024, Resuelto (Rechazado)",
            row(1, "Recurso de Reposición", "01/09/2024 10:00:00"),
            row(2, "Resolución rechaza recurso de reposición", "01/10/2024 10:00:00"),
        ],
    )
    [rejection] = report.rejections
    assert rejection.doc_type == "Recurso de Reposición"
    assert "notification date" in rejection.reason  # not judged: the record lacks it (HIF-174)
    assert report.final_state is State.RCA_FIRM_FAVOURABLE  # nor does reposición


def test_a_reposicion_filed_as_solicita_lo_que_indica_is_not_judged_either(tmp_path: Path) -> None:
    report = _replay(
        tmp_path,
        [
            "## 902 Reposición; appeals tab: filed 01/09/2024, Resuelto (Rechazado)",
            row(1, "Solicita lo que indica", "01/09/2024 10:00:00"),
        ],
    )
    [rejection] = report.rejections
    assert "notification date" in rejection.reason
