"""HIF-215: the live clock. On a case the platform runs, a period that runs out fires its clock step, and
the period's facts come from the dates of the steps that started it (ADR-0031; corpus
`seia/appeals-and-rca.md`, `seia/participation.md`):

- the RCA starts the reclamación period, 30 días hábiles (Ley 19.300 art. 20); once it has passed,
  the RCA becomes firm;
- a DIA's PAC runs 20 días hábiles from its opening (Ley 19.300 art. 30 bis), then ends.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, time
from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Expediente, Project, SeiaCase
from hif_db.service import DatabaseService
from platform_api.services import case_clock, cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import reminders as notification_reminders
from platform_api.services.notifications import worker

E, A, S = fsm.Event, fsm.Actor, fsm.State
ISSUED = date(2026, 12, 7)  # a Monday
AT = datetime.combine(ISSUED, time(15), tzinfo=UTC)  # 12:00 in Chile, the same day
LAST_DAY = fsm.add_dias_habiles(ISSUED, 30)


def _case(session: Session, *, state: fsm.State, facts: set[str], mode: str = "live") -> SeiaCase:
    project = Project(key=f"seia:clock-{state.value}-{mode}-{len(facts)}", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, origin="platform", name="Synthetic (simulación)")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode=mode, state=state, facts=facts)


def _rca(session: Session, *, mode: str = "live") -> SeiaCase:
    case = _case(session, state=S.ICE_ISSUED, facts={"is_eia"}, mode=mode)
    cases.apply_event(session, case.id, E.QUALIFY_FAVOURABLY, A.SEA, idempotency_key="rca", occurred_at=AT)
    return case


def _state(session: Session, case: SeiaCase) -> fsm.State:
    return fsm.State(cases.get_case(session, case.id).state)


def test_an_rca_becomes_firm_the_day_after_its_reclamacion_period(session: Session) -> None:
    case = _rca(session)

    case_clock.sweep(session, today=LAST_DAY)
    assert _state(session, case) is S.RCA_FAVOURABLE

    fired = case_clock.sweep(session, today=fsm.add_dias_habiles(LAST_DAY, 1))
    assert _state(session, case) is S.RCA_FIRM_FAVOURABLE
    assert fired == 1


def test_a_second_sweep_fires_nothing_again(session: Session) -> None:
    case = _rca(session)
    after = fsm.add_dias_habiles(LAST_DAY, 1)

    case_clock.sweep(session, today=after)
    version = cases.get_case(session, case.id).version

    assert case_clock.sweep(session, today=after) == 0
    assert cases.get_case(session, case.id).version == version


@pytest.mark.parametrize("mode", ["replay", "simulation"])
def test_the_clock_runs_on_live_cases_only(session: Session, mode: str) -> None:
    # A replay is the SEIA's record; a simulation (a fork retaken at a 2023 RCA) must not become firm on
    # its own mid-demo. Live cases only, until simulations get their own clock (HIF-215).
    case = _rca(session, mode=mode)

    case_clock.sweep(session, today=fsm.add_dias_habiles(LAST_DAY, 1))

    assert _state(session, case) is S.RCA_FAVOURABLE


def test_the_reclamacion_period_facts_come_from_the_rcas_date(session: Session) -> None:
    case = _rca(session)
    history = cases.history(session, case.id)

    during = cases.guard_facts(history, case.facts, on=LAST_DAY)
    after = cases.guard_facts(history, case.facts, on=fsm.add_dias_habiles(LAST_DAY, 1))

    assert "within_reclamacion_period" in during
    assert "reclamacion_period_lapsed" not in during
    assert "reclamacion_period_lapsed" in after
    assert "within_reclamacion_period" not in after


def test_a_dias_pac_ends_on_its_own_after_20_dias_habiles(session: Session) -> None:
    case = _case(session, state=S.ADMITTED, facts={"is_dia", "pac_due"})
    cases.apply_event(session, case.id, E.OPEN_PAC, A.SEA, idempotency_key="pac", occurred_at=AT)

    case_clock.sweep(session, today=fsm.add_dias_habiles(fsm.add_dias_habiles(ISSUED, 20), 1))

    assert cases.history(session, case.id)[-1].event == E.PAC_PERIOD_ENDS


@pytest.mark.parametrize("state", [S.RCA_FAVOURABLE, S.ADMITTED])
def test_a_case_opened_past_the_step_that_starts_a_period_has_no_clock(session: Session, state: fsm.State) -> None:
    # A seeded simulation has no dated RCA or PAC opening step: its period is not guessed.
    case = _case(session, state=state, facts={"is_dia", "pac_due"})

    assert case_clock.sweep(session, today=date(2027, 6, 1)) == 0
    assert _state(session, case) is state


def test_the_worker_sweeps_the_clock_hourly_after_the_reminders(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[str] = []

    class _Db:
        """A stand-in for the database service: only its transaction, which yields no real session."""

        @contextmanager
        def transaction(self) -> Iterator[object]:
            yield object()

    def reminders(_session: object) -> int:
        ran.append("reminders")
        return 0

    def clock(_session: object, *, today: date) -> int:
        ran.append(f"clock {type(today).__name__}")
        return 0

    monkeypatch.setattr(notification_reminders, "sweep", reminders)
    monkeypatch.setattr(case_clock, "sweep", clock)

    worker._sweep(cast("DatabaseService", _Db()))

    assert ran == ["reminders", "clock date"]


def test_a_reclamacion_after_the_period_is_refused_whatever_the_caller_says(session: Session) -> None:
    case = _rca(session)
    late = datetime.combine(fsm.add_dias_habiles(LAST_DAY, 1), time(15), tzinfo=UTC)

    with pytest.raises(cases.StepRejectedError):
        cases.apply_event(
            session,
            case.id,
            E.FILE_RECLAMACION,
            A.TITULAR,
            idempotency_key="late",
            facts={"within_reclamacion_period"},
            occurred_at=late,
        )


def test_a_reclamacion_filed_in_time_stops_the_clock(session: Session) -> None:
    case = _rca(session)
    in_time = datetime.combine(LAST_DAY, time(15), tzinfo=UTC)
    cases.apply_event(session, case.id, E.FILE_RECLAMACION, A.TITULAR, idempotency_key="claim", occurred_at=in_time)

    assert case_clock.sweep(session, today=fsm.add_dias_habiles(LAST_DAY, 1)) == 0
    assert _state(session, case) is S.RECLAMACION_ON_FAVOURABLE


def test_a_step_that_keeps_the_rca_keeps_its_period_running(session: Session) -> None:
    case = _rca(session)
    cases.apply_event(
        session,
        case.id,
        E.FILE_REPOSICION,
        A.TITULAR,
        idempotency_key="repo",
        facts={"within_reposicion_period"},
        occurred_at=AT,
    )

    case_clock.sweep(session, today=fsm.add_dias_habiles(LAST_DAY, 1))

    assert _state(session, case) is S.RCA_FIRM_FAVOURABLE


def test_one_failing_case_does_not_stop_the_sweep(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = _rca(session), _case(session, state=S.ICE_ISSUED, facts={"is_eia", "x"})
    cases.apply_event(session, second.id, E.QUALIFY_FAVOURABLY, A.SEA, idempotency_key="rca-2", occurred_at=AT)
    real = cases.apply_event

    def flaky(*args: Any, **kwargs: Any) -> SeiaCase:
        if args[1] == first.id:
            raise RuntimeError("notification failed")
        return real(*args, **kwargs)

    monkeypatch.setattr(cases, "apply_event", flaky)
    fired = case_clock.sweep(session, today=fsm.add_dias_habiles(LAST_DAY, 1))

    assert (fired, _state(session, first), _state(session, second)) == (1, S.RCA_FAVOURABLE, S.RCA_FIRM_FAVOURABLE)
