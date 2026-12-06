"""The live clock (HIF-215): fires the clock steps whose period has run out, on live cases. The worker calls ``sweep`` once an hour (``notifications/worker.py``).

Each clock step's idempotency key names the step that started its period, so a second sweep, or two workers
sweeping at once, take it once (``cases.apply_event``). The step's legal time is the first moment of
the day after that last día hábil, in Chile. A replay is the SEIA's record: the clock leaves it alone.
"""

import logging
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import SeiaCase
from platform_api.services import case_periods, cases
from platform_api.services import seia_fsm_gen as fsm

log = logging.getLogger(__name__)

# Live cases only. A simulation replays real dates (a fork retaken at a 2023 RCA): swept, it would become
# firm on its own within the hour, mid-demo. Simulations get a clock of their own later (HIF-215).
CLOCK_MODES = ("live",)


def sweep(session: Session, *, today: date) -> int:
    """Fire every clock step due on ``today`` (its period's last day has passed); the number fired."""
    fired = 0
    ids = session.scalars(
        select(col(SeiaCase.id)).where(col(SeiaCase.mode).in_(CLOCK_MODES)).order_by(col(SeiaCase.id))
    )
    for case_id in list(ids):
        case = cases.get_case(session, case_id)
        is_dia = "is_dia" in cases.guard_facts(cases.history(session, case_id), case.facts, on=today)
        for due in case_periods.running(cases.history(session, case_id), is_dia=is_dia):
            if due.lapsed_on(today) and _fire(session, case_id, due):
                fired += 1
    return fired


def _fire(session: Session, case_id: int, due: case_periods.Running) -> bool:
    key = f"clock:{due.period.event.value}:{due.started_by}"
    at = datetime.combine(due.last_day + timedelta(days=1), time.min, tzinfo=case_periods.CHILE)
    before = cases.get_case(session, case_id).version
    try:
        with session.begin_nested():
            after = cases.apply_event(
                session, case_id, due.period.event, fsm.Actor.CLOCK, idempotency_key=key, system=True, occurred_at=at
            )
    except (cases.StepRejectedError, cases.StaleCaseError) as exc:
        # The case moved on (a reclamación filed in time) or another worker got there: nothing is due.
        log.info("clock step %s on case %s not taken: %s", due.period.event.value, case_id, exc)
        return False
    except Exception:  # one bad case must not stop the clock for the others; its savepoint is rolled back
        log.exception("clock step %s on case %s failed", due.period.event.value, case_id)
        return False
    return after.version != before
