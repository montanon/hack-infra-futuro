"""Repository for stored objects."""

from typing import ClassVar

from hif_db.models import Blob
from hif_db.repository import BaseRepository


class BlobRepository(BaseRepository[Blob]):
    model = Blob
    natural_key: ClassVar[tuple[str, ...]] = ("sha256",)
    # verified_at is when the bytes were first checked against their hash; a re-import that finds the object
    # already stored changes nothing, so a second run reports every blob unchanged.
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "verified_at"})

    def by_sha256(self, sha: str) -> Blob | None:
        return self.get_by_key(sha256=sha)
