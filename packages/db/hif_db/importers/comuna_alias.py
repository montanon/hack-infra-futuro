"""Comuna aliases (``data/seed/territory/comuna_aliases.csv``): the other spellings sources give a
comuna, curated by the team (HIF-86). Each row names its comuna by ``name_key``, so the CUT is looked up
once the territory is loaded. A row with an empty alias or comuna, or whose comuna does not exist, loads
nothing and counts as rejected; a repeated alias counts once, the last row winning.
"""

import csv
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.importers._hash import content_sha256
from hif_db.importing import Derived, SourceRecord
from hif_db.models import Comuna, ComunaAlias, DataSource
from hif_db.repositories import ComunaAliasRepository
from hif_db.text import name_key

SOURCE: Final = DataSource(
    slug="hif-comuna-aliases",
    title="Comuna name variants seen in sources (curated)",
    kind="file",
    publisher="Hack Infra Futuro team",
    personal_data_note="None: place names.",
)
TABLES: Final = (ComunaAliasRepository,)


@dataclass(frozen=True)
class ComunaAliasAdapter:
    path: Path
    data_source_slug: str = SOURCE.slug
    version: str = "1"

    def records(self) -> Iterator[SourceRecord]:
        with self.path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                yield SourceRecord(name_key(row.get("alias_key") or ""), dict(row), ())

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        if table is not ComunaAlias:
            return Derived(())
        latest = {r.source_ref: r for r in records}  # a repeated alias: the last row wins, once
        wanted = {_target(r) for r in latest.values()}
        cuts = dict(
            session.execute(select(col(Comuna.name_key), col(Comuna.cut)).where(col(Comuna.name_key).in_(wanted))).all()
        )
        rows: list[SQLModel] = []
        origins: list[str] = []
        for record in latest.values():
            target = _target(record)
            if not record.source_ref or target not in cuts:
                continue
            note = record.payload.get("note") or None
            alias = ComunaAlias(alias_key=record.source_ref, comuna_cut=cuts[target], note=note)
            alias.content_sha256 = content_sha256(
                self.version, {"alias_key": alias.alias_key, "comuna": target, "note": note}
            )
            rows.append(alias)
            origins.append(record.source_ref)
        return Derived(rows, rejected=len(latest) - len(rows), origins=origins)


def _target(record: SourceRecord) -> str:
    """The comuna the row names, normalised; empty when it names none (no comuna has an empty key)."""
    return name_key(record.payload.get("comuna_name_key") or "")
