"""Clock events the replay fires between documents (HIF-128).

Corpus (official): a DIA's PAC lasts 20 días hábiles and ends with them (Ley 19.300 art. 30 bis);
an RCA no one challenges within 30 días becomes firm (art. 20). Periods are días hábiles from the
day after the act (ADR-0031).
"""

from datetime import date
from pathlib import Path

from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.seia_fsm_gen import Event, State, add_dias_habiles
from scripts.seia_replay.clock import OUTSIDE_CALENDAR, Deadline, deadline_after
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


FINAL_PAC_REPORT = "Informe final PAC"


def test_a_final_pac_report_after_the_clock_ended_the_pac_is_skipped_not_rejected(tmp_path: Path) -> None:
    rows = [*DIA_HAPPY, OPEN_PAC, row(21, FINAL_PAC_REPORT, "15/04/2024 10:00:00")]
    report = replay("100", _dia(tmp_path, rows), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.rejections == []
    assert report.skips["records the end of a PAC that its period already ended (clock)"] == 1


def test_a_pac_closed_by_its_report_is_not_closed_again_by_its_deadline(tmp_path: Path) -> None:
    # round 1 closes by its report on day 10; round 2 opens on day 12; round 1's deadline must not end round 2
    rows = [
        *DIA_HAPPY[:3],
        row(20, "Resolución que Resuelve Solicitud de Inicio de PAC", "01/03/2024 10:00:00"),
        row(21, FINAL_PAC_REPORT, "08/03/2024 10:00:00"),
        row(22, "Resolución que Resuelve Solicitud de Inicio de PAC", "12/03/2024 10:00:00"),
        row(23, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/04/2024 10:00:00"),
    ]
    report = replay("100", _dia(tmp_path, rows), kind="dia", rca=Outcome.FAVOURABLE)
    ice = next(r for r in report.rejections if r.doc_type.startswith("Informe consolidado de la evaluación"))
    assert "participation_closed" in ice.reason  # round 2's 20 días have not run by 1 Apr


def test_a_document_on_the_last_dia_is_still_inside_the_period(tmp_path: Path) -> None:

    last = add_dias_habiles(date(2024, 8, 1), 30)  # the RCA in DIA_HAPPY is dated 1 Aug 2024
    on_last = row(30, "Notificación de documento", f"{last:%d/%m/%Y} 10:00:00")
    report = replay("100", _dia(tmp_path, [*DIA_HAPPY, on_last]), kind="dia", rca=Outcome.FAVOURABLE)
    assert report.final_state is State.RCA_FAVOURABLE


def test_a_reversal_and_a_decision_open_the_court_period_by_the_law_of_their_date() -> None:

    facts = frozenset({"is_dia"})
    reversed_ = fsm.step(fsm.State.RECLAMACION_ON_FAVOURABLE, Event.UPHOLD_RECLAMACION_REVERSING, fsm.Actor.SEA, facts)
    rejected = fsm.step(fsm.State.RECLAMACION_ON_FAVOURABLE, Event.REJECT_RECLAMACION, fsm.Actor.SEA, facts)
    assert isinstance(reversed_, fsm.Transition)
    assert isinstance(rejected, fsm.Transition)
    before = deadline_after(reversed_, date(2026, 7, 1), "dia")
    after = deadline_after(rejected, date(2026, 12, 1), "dia")
    assert isinstance(before, Deadline)
    assert isinstance(after, Deadline)
    assert before.last_day == fsm.add_dias_habiles(date(2026, 7, 1), 30)  # art. 20 inc. 4, before Ley 21.850
    assert after.last_day == fsm.add_dias_habiles(date(2026, 12, 1), 20)  # art. 20 e, from it
    assert before.fact == after.fact == "court_period_lapsed"
