"""Clock events the replay fires between documents (HIF-128).

Corpus (official): a DIA's PAC lasts 20 días hábiles and ends with them (Ley 19.300 art. 30 bis);
an RCA no one challenges within 30 días becomes firm (art. 20). Periods are días hábiles from the
day after the act (ADR-0031).
"""

from pathlib import Path

from platform_api.services.seia_fsm_gen import Event, State
from scripts.seia_replay.clock import OUTSIDE_CALENDAR
from scripts.seia_replay.manifest import Doc, read_case
from scripts.seia_replay.replay import Outcome, replay
from tests.seia_replay.manifests import DIA_HAPPY, row, write_manifest

OPEN_PAC = row(20, "Resolución que Resuelve Solicitud de Inicio de PAC", "01/03/2024 10:00:00")
LATER = row(30, "Notificación de documento", "01/12/2024 10:00:00")  # a paper that moves nothing


def _dia(tmp_path: Path, rows: list[str], appeals: list[str] | None = None) -> list[Doc]:
    data = write_manifest(tmp_path, "100.txt", rows)
    if appeals:
        write_manifest(tmp_path, "100-recursos.txt", appeals)
    return read_case(data, "100")


def test_a_dias_pac_ends_by_the_clock_so_its_ice_and_rca_are_accepted(tmp_path: Path) -> None:
    report = replay("100", _dia(tmp_path, [*DIA_HAPPY, OPEN_PAC]), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.rejections == []
    assert report.clock[Event.PAC_PERIOD_ENDS.value] == 1
    assert report.final_state is State.RCA_FAVOURABLE


def test_an_unchallenged_rca_becomes_firm_once_its_30_dias_lapse(tmp_path: Path) -> None:
    report = replay("100", _dia(tmp_path, [*DIA_HAPPY, LATER]), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.final_state is State.RCA_FIRM_FAVOURABLE
    clock_step = report.steps[-1]
    assert clock_step.event is Event.BECOMES_FIRM
    assert clock_step.doc.part == "clock"  # its own idempotency key when seeded
    assert "reclamacion_period_lapsed" in clock_step.facts


def test_the_record_ending_at_the_rca_leaves_it_in_force_not_firm(tmp_path: Path) -> None:
    report = replay("100", _dia(tmp_path, DIA_HAPPY), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.final_state is State.RCA_FAVOURABLE
    assert not report.clock


def test_a_reclamacion_filed_in_time_keeps_the_rca_from_becoming_firm(tmp_path: Path) -> None:
    appeals = [
        "## 900 Recurso de Reclamación; appeals tab: filed 05/08/2024, Resuelto (Rechazado)",
        row(1, "Recurso de reclamación", "05/08/2024 10:00:00"),
        row(2, "Resolución admite a trámite recurso de reclamación", "10/08/2024 10:00:00"),
    ]
    report = replay("100", _dia(tmp_path, [*DIA_HAPPY, LATER], appeals), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.final_state is State.RECLAMACION_ON_FAVOURABLE
    assert not report.clock


def test_a_period_before_the_holiday_calendar_is_reported_not_guessed(tmp_path: Path) -> None:
    old = [r.replace("/2024 ", "/2020 ") for r in [*DIA_HAPPY, LATER]]
    report = replay("100", _dia(tmp_path, old), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.final_state is State.RCA_FAVOURABLE
    assert report.skips[OUTSIDE_CALENDAR] == 1
