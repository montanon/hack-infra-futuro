"""The loop that runs delivery passes beside the API (ADR-0028).

A pass is blocking database and HTTP work, so it runs in a thread. A pass that raises is logged and
the loop goes on; ``stop`` ends the wait at once, so shutdown never waits out the interval. Several API
tasks may each run the loop: ``SKIP LOCKED`` gives every delivery to one of them.
"""

import asyncio
import contextlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial

from hif_db.service import get_database_service
from platform_api.services.notifications.delivery import deliver_due
from platform_api.services.notifications.mailer import mailer_from_settings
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


def delivery_pass(settings: NotifySettings) -> Callable[[], object]:
    """The pass the app runs: real database, the configured mailer, the wall clock."""
    return partial(
        deliver_due,
        get_database_service(),
        mailer_from_settings(settings),
        now=lambda: datetime.now(UTC),
        base_url=settings.app_base_url,
        limit=settings.batch_size,
    )
