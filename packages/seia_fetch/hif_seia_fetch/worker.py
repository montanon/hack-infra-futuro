"""The fetch worker: claim one pending expediente, read its index through a real browser, store it.

``python -m hif_seia_fetch.worker`` loops forever; ``--once`` processes at most one job and exits.
"""

import argparse
import logging
import time
from collections.abc import Callable
from typing import Final

from sqlalchemy.orm import Session

from hif_db.repositories import ExpedienteFetchRepository
from hif_db.service import make_engine
from hif_db.settings import get_database_settings
from hif_seia_fetch.browser import FetchError, FirefoxPageSource, PageSource
from hif_seia_fetch.index import detect_challenge, parse_index
from hif_seia_fetch.store import expediente_id, store_rows

logger = logging.getLogger(__name__)
INDEX_URL: Final = "https://seia.sea.gob.cl/expediente/xhr_expediente2.php?id_expediente={seia_id}"
IDLE_SECONDS: Final = 5.0


def process_next(session: Session, source: PageSource) -> bool:
    """Claim and run one job; False when the queue is empty."""
    fetches = ExpedienteFetchRepository(session)
    job = fetches.claim_next()
    session.commit()
    if job is None:
        return False
    job_id, seia_id = job.id, job.seia_id
    expediente = expediente_id(session, seia_id)
    if expediente is None:
        fetches.finish(job_id, "failed", "expediente no está en el inventario")
        session.commit()
        return True
    try:
        html = source.get(INDEX_URL.format(seia_id=seia_id))
        if detect_challenge(html):
            fetches.finish(job_id, "blocked", "anti-bot challenge")
        else:
            rows = parse_index(html)
            fetches.set_total(job_id, len(rows))
            session.commit()
            store_rows(session, job_id, seia_id, expediente, rows)
            fetches.finish(job_id, "done")
    except Exception as exc:  # the job must end failed with its reason, never be left running
        session.rollback()
        logger.exception("fetch of expediente %s failed", seia_id)
        message = str(exc) if isinstance(exc, FetchError) else f"{type(exc).__name__}: {exc}"
        fetches.finish(job_id, "failed", message[:500])
    session.commit()
    return True


def run(
    session_factory: Callable[[], Session],
    source: PageSource,
    once: bool = False,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    while True:
        with session_factory() as session:
            worked = process_next(session, source)
        if once:
            return
        if not worked:
            sleep(IDLE_SECONDS)


def main() -> None:
    parser = argparse.ArgumentParser(description="e-SEIA expediente index fetcher")
    parser.add_argument("--once", action="store_true", help="process at most one job, then exit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    engine = make_engine(get_database_settings().url())
    source = FirefoxPageSource()
    try:
        run(lambda: Session(engine), source, once=args.once)
    finally:
        source.close()


if __name__ == "__main__":
    main()
