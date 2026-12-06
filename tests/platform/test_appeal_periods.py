"""HIF-215: the appeal periods come from the steps' dates, so app cases can take the recursos.

- Reposición: 5 días hábiles from the act (Ley 19.880 arts. 25, 59).
- Invalidación: 1 año from the act from Ley 21.850 (2026-11-01), 2 años before it (Ley 19.880 art. 53;
  corpus `seia/appeals-and-rca.md`, official).
- The Tribunal Ambiental: while the court period the reclamación's decision opened runs (Ley 19.300 art.
  20 e; art. 20 inc. 4 before Ley 21.850).

The act is the step that brought the case to its state; a clock step is no act. Each fact is added while
its period runs and never taken away: a period counted from the act, not its notification, can end early,
so a replayed record's own in-time fact still stands (the Kimal replay, #349). A live request carries no
facts (J-25), so on an app case the dates alone decide.
"""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient

from hif_db.models import CaseEvent
from platform_api.services import case_facts, case_periods
from platform_api.services import seia_fsm_gen as fsm

S, E, A = fsm.State, fsm.Event, fsm.Actor


def _step(seq: int, event: fsm.Event, source: fsm.State, target: fsm.State, day: date, *, by: fsm.Actor) -> CaseEvent:
    return CaseEvent(
        seq=seq,
        kind="step",
        event=event.value,
        actor=by.value,
        from_state=source.value,
        to_state=target.value,
        kernel_sha256="k",
        idempotency_key=f"k{seq}",
        occurred_at=datetime(day.year, day.month, day.day, 15, tzinfo=UTC),
    )


ICSARA_DAY = date(2027, 3, 1)  # a Monday
ICSARA = [_step(1, E.ISSUE_ICSARA, S.ADMITTED, S.AWAITING_ADENDA, ICSARA_DAY, by=A.SEA)]


def _facts(history: list[CaseEvent], on: date) -> frozenset[str]:
    return case_facts.guard_facts(history, {"is_eia"}, on=on)


def test_reposicion_runs_five_dias_habiles_from_the_act() -> None:
    last = fsm.add_dias_habiles(ICSARA_DAY, 5)
    assert "within_reposicion_period" in _facts(ICSARA, last)
    assert "within_reposicion_period" not in _facts(ICSARA, last + timedelta(days=1))


def test_invalidacion_runs_a_year_from_the_act_under_ley_21850() -> None:
    assert "within_invalidacion_period" in _facts(ICSARA, date(2028, 3, 1))
    assert "within_invalidacion_period" not in _facts(ICSARA, date(2028, 3, 2))


def test_invalidacion_ran_two_years_from_an_act_before_ley_21850() -> None:
    old = [_step(1, E.ISSUE_ICSARA, S.ADMITTED, S.AWAITING_ADENDA, date(2025, 3, 3), by=A.SEA)]
    assert "within_invalidacion_period" in _facts(old, date(2027, 3, 3))
    assert "within_invalidacion_period" not in _facts(old, date(2027, 3, 4))


def test_a_clock_step_is_no_act() -> None:
    rca = date(2027, 3, 1)
    history = [
        _step(1, E.QUALIFY_FAVOURABLY, S.ICE_ISSUED, S.RCA_FAVOURABLE, rca, by=A.SEA),
        _step(2, E.BECOMES_FIRM, S.RCA_FAVOURABLE, S.RCA_FIRM_FAVOURABLE, date(2027, 5, 3), by=A.CLOCK),
    ]
    assert "within_reposicion_period" not in _facts(history, date(2027, 5, 4))


def test_the_tribunal_may_be_sued_while_the_court_period_runs() -> None:
    decided = date(2027, 3, 1)
    history = [_step(1, E.REJECT_RECLAMACION, S.RECLAMACION_ON_FAVOURABLE, S.DECIDED_ON_FAVOURABLE, decided, by=A.SEA)]
    last = fsm.add_dias_habiles(decided, 20)
    assert "within_court_period" in _facts(history, last)
    late = _facts(history, last + timedelta(days=1))
    assert "within_court_period" not in late
    assert "court_period_lapsed" in late


def test_a_replayed_record_keeps_its_own_in_time_facts() -> None:
    late = fsm.add_dias_habiles(ICSARA_DAY, 30)
    given = {"is_eia", "within_reposicion_period"}
    assert "within_reposicion_period" in case_facts.guard_facts(ICSARA, given, on=late)


def test_the_server_derives_every_appeal_period_fact() -> None:
    assert {"within_reposicion_period", "within_invalidacion_period", "within_court_period"} <= (
        case_periods.APPEAL_FACTS
    )


def test_on_an_app_case_the_titular_files_a_reposicion_against_the_admission(client: TestClient) -> None:
    body = {"name": "Planta Sintética", "instrument": "EIA", "idempotency_key": "rep-project"}
    case_id = client.post("/api/projects", json=body).json()["case_id"]
    for n, (event, actor) in enumerate((("assess_listed", "titular"), ("file_eia", "titular"), ("admit", "sea"))):
        step = {"event": event, "actor": actor, "idempotency_key": f"rep-{n}"}
        assert client.post(f"/api/cases/{case_id}/events", json=step).status_code == 200
    view = client.get(f"/api/cases/{case_id}", params={"actor": "titular"}).json()
    assert any(e["event"] == "file_reposicion" for e in view["enabled"])

    filed = client.post(
        f"/api/cases/{case_id}/events",
        json={"event": "file_reposicion", "actor": "titular", "idempotency_key": "rep-filed"},
    )

    assert filed.status_code == 200, filed.text
    assert "within_reposicion_period" in filed.json()["history"][-1]["guards"]
