"""Repositories for organisations and their aliases (design §5.3)."""

from typing import ClassVar

from hif_db.models import Organization, OrganizationAlias
from hif_db.repository import BaseRepository


class OrganizationRepository(BaseRepository[Organization]):
    model = Organization
    natural_key: ClassVar[tuple[str, ...]] = ("slug",)


class OrganizationAliasRepository(BaseRepository[OrganizationAlias]):
    """An alias, once assigned, stays with its organisation: re-pointing one is a curation decision,
    not an import. A re-run therefore never updates an alias; a conflict counts as unchanged."""

    model = OrganizationAlias
    natural_key: ClassVar[tuple[str, ...]] = ("scheme", "alias")
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "organization_id"})
