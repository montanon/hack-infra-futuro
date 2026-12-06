"""Database health check, shared by every app's health endpoint."""

import logging

from sqlalchemy import literal, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def database_ok(session: Session) -> bool:
    try:
        session.execute(select(literal(1)))
    except SQLAlchemyError:
        # The health endpoint reports this as 503; the traceback goes to the log.
        logger.warning("database health check failed", exc_info=True)
        return False
    return True
