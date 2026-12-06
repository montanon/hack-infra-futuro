"""Business rules for items. Services own validation and call repositories; they never import the API layer."""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from hif_db import repositories
from hif_db.models import Item

MAX_PAGE = 100


class InvalidItemError(ValueError):
    """The item breaks a business rule; the API maps it to 422."""


def create_item(session: Session, name: str) -> Item:
    clean = name.strip()
    if not clean:
        raise InvalidItemError("name must not be blank")
    return repositories.add_item(session, clean)


def list_items(session: Session, limit: int = 20) -> Sequence[Item]:
    return repositories.list_items(session, min(max(limit, 1), MAX_PAGE))
