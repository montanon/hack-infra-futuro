"""The loop that runs delivery passes beside the API (ADR-0028).

A pass is blocking database and HTTP work, so it runs in a thread. A pass that raises is logged and
the loop goes on; ``stop`` ends the wait at once, so shutdown never waits out the interval. Several API
tasks may each run the loop: ``SKIP LOCKED`` gives every delivery to one of them.
"""

import asyncio
import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial

from hif_db.service import get_database_service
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
    run = partial(
        deliver_due,
        get_database_service(),
        mailer,
        now=lambda: datetime.now(UTC),
        base_url=settings.app_base_url,
        limit=settings.batch_size,
        should_stop=stop.is_set,  # a plain flag read; safe from the pass's thread
    )
    close = mailer.close if isinstance(mailer, ResendMailer) else _nothing
    return DeliveryPass(run=run, close=close)


def _nothing() -> None:
    return None
