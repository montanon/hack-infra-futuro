"""Data access. Repositories take a session and return ORM objects; no HTTP types in here."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from hif_db.models import Item


def add_item(session: Session, name: str) -> Item:
    item = Item(name=name)
    session.add(item)
    session.commit()
    return item


def list_items(session: Session, limit: int) -> Sequence[Item]:
    return session.scalars(select(Item).order_by(Item.id).limit(limit)).all()
