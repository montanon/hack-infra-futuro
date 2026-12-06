"""Comuna aliases (``data/seed/territory/comuna_aliases.csv``): the other spellings sources give a
comuna, curated by the team (HIF-86). Each row names its comuna by ``name_key``, so the CUT is looked up
once the territory is loaded; an alias whose comuna does not exist loads nothing and counts as rejected.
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
                yield SourceRecord(name_key(row["alias_key"]), dict(row), ())

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        if table is not ComunaAlias:
            return Derived(())
        wanted = {name_key(r.payload["comuna_name_key"]) for r in records}
        cuts = dict(
            session.execute(select(col(Comuna.name_key), col(Comuna.cut)).where(col(Comuna.name_key).in_(wanted))).all()
        )
        rows: list[SQLModel] = []
        origins: list[str] = []
        for record in records:
            target = name_key(record.payload["comuna_name_key"])
            if target not in cuts:
                continue
            note = record.payload.get("note") or None
            alias = ComunaAlias(alias_key=record.source_ref, comuna_cut=cuts[target], note=note)
            alias.content_sha256 = content_sha256(
                self.version, {"alias_key": alias.alias_key, "comuna": target, "note": note}
            )
            rows.append(alias)
            origins.append(record.source_ref)
        return Derived(rows, rejected=len(records) - len(rows), origins=origins)
