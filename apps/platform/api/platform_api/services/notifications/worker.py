"""The loop that runs delivery passes beside the API (ADR-0028).

A pass is blocking database and HTTP work, so it runs in a thread. A pass that raises is logged and
the loop goes on; ``stop`` ends the wait at once, so shutdown never waits out the interval. Several API
tasks may each run the loop: ``SKIP LOCKED`` gives every delivery to one of them.
"""

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial

from hif_db.service import DatabaseService, get_database_service
from platform_api.services import case_clock, case_periods
from platform_api.services.notifications import reminders
from platform_api.services.notifications.delivery import deliver_due
from platform_api.services.notifications.mailer import ResendMailer, mailer_from_settings
from platform_api.services.notifications.settings import NotifySettings

log = logging.getLogger(__name__)


async def run_worker(pass_fn: Callable[[], object], *, interval: float, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(pass_fn)
        except Exception:  # one bad pass must not end the loop; the next one retries
            log.exception("notification delivery pass failed")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval)


@dataclass(frozen=True)
class DeliveryPass:
    """The pass the app runs, and what to close when the app stops."""

    run: Callable[[], object]
    close: Callable[[], None]


def delivery_pass(settings: NotifySettings, stop: asyncio.Event) -> DeliveryPass:
    """Real database, the configured mailer, the wall clock; a pass ends early once ``stop`` is set."""
    mailer = mailer_from_settings(settings)
    db = get_database_service()
    deliver = partial(
        deliver_due,
        db,
        mailer,
        now=lambda: datetime.now(UTC),
        base_url=settings.app_base_url,
        limit=settings.batch_size,
        should_stop=stop.is_set,  # a plain flag read; safe from the pass's thread
    )
    hourly = HourlySweep(lambda: _sweep(db))

    def run() -> object:
        hourly.maybe_run()
        return deliver()

    close = mailer.close if isinstance(mailer, ResendMailer) else _nothing
    return DeliveryPass(run=run, close=close)


class HourlySweep:
    """Runs the deadline-reminder sweep (HIF-122) at most once per ``every`` seconds, on the delivery
    loop. A failing sweep is logged and retried at the next window; deliveries go on regardless."""

    def __init__(
        self, sweep: Callable[[], object], *, every: float = 3600.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._sweep, self._every, self._clock = sweep, every, clock
        self._last: float | None = None

    def maybe_run(self) -> None:
        now = self._clock()
        if self._last is not None and now - self._last < self._every:
            return
        self._last = now
        try:
            self._sweep()
        except Exception:  # a bad sweep must not stop email delivery
            log.exception("deadline reminder sweep failed")


def _sweep(db: DatabaseService) -> int:
    """The hourly work: deadline reminders, then the live clock (HIF-215), each in its own transaction so
    a failing clock never loses the reminders."""
    with db.transaction() as session:
        sent = reminders.sweep(session)
    with db.transaction() as session:
        case_clock.sweep(session, today=datetime.now(case_periods.CHILE).date())
    return sent


def _nothing() -> None:
    return None
