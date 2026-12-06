"""The SEIA national inventory snapshot (``data/seed/seia/proyectos_seia.csv``, retrieved 2026-12-02 from
the SEA's public ArcGIS service; design §5.4 and §7.7; ``docs/data/seia-seed.md``).

The snapshot is authoritative for every expediente column. Each CSV row is one record:

- its project, keyed ``seia:<ID_EXPEDIENTE>`` (only inserted: folds are curation, ``ProjectRepository``);
- its expediente, keyed by ``seia_id``, derived once the project has an id (``project_id`` never
  changes after insert);
- the comunas it lists, matched by ``name_key`` across the country, derived once the expediente has an id.

Rules from the seed's documentation: ``1900-01-01`` is an unknown date; a point at whole degrees in
both coordinates is a placeholder, not a location; the ``_ISO`` date columns are the ones to read. A
point off the loaded territory (HIF-70's rule, ``hif_db.offshore``) is graded ``offshore``, kept as published.
``USUARIO`` (SEA staff usernames) is dropped from the stored payload. ``TITULAR`` stays as published,
on the expediente only. A row that breaks a rule (an unknown status, a bad id) loads nothing and counts
as rejected, as does a listed comuna name that matches no comuna or alias (it stays in ``comunas_text``). A listed
name that is a province's (the SEA lists "Malleco") is left unlinked at region level, not rejected; the
report's notes count both kinds by name.
"""

import csv
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Final

from sqlalchemy import delete, select, tuple_
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db import spatial
from hif_db.importers._hash import content_sha256
from hif_db.importing import Derived, SourceRecord
from hif_db.models import Comuna, ComunaAlias, DataSource, Expediente, ExpedienteComuna, Project, Provincia
from hif_db.models.project import INSTRUMENTS, LISTING_STATUSES
from hif_db.offshore import offshore
from hif_db.repositories import ExpedienteComunaRepository, ExpedienteRepository, ProjectRepository
from hif_db.text import name_key

SOURCE: Final = DataSource(
    slug="sea-arcgis-snapshot-2026-12-02",
    title="SEIA national project inventory, snapshot of 2026-12-02",
    kind="file",
    publisher="Servicio de Evaluación Ambiental (SEA)",
    url="https://seia.sea.gob.cl",
    personal_data_note="TITULAR names the registered owner, kept as published; USUARIO (SEA staff usernames) is dropped.",
)
TABLES: Final = (ProjectRepository, ExpedienteRepository, ExpedienteComunaRepository)
REDACTED: Final = ("USUARIO",)
UNKNOWN_DATE: Final = "1900-01-01"
# A coordinate this close to a whole degree is a placeholder with upstream noise (-70.99999999999994,
# -70.00000441099996). The seed's own definition (tests/seed/test_seia_seed.py: 483 rows).
WHOLE_DEGREE: Final = 1e-5
MAX_LON: Final = 180.0
MAX_LAT: Final = 90.0
MAX_BIGINT: Final = 2**63 - 1

# The expediente columns this source writes, which its content hash covers (the location as its
# coordinates, not its binary form).
HASHED: Final = (
    "seia_id", "origin", "name", "instrument", "listing_status", "titular_name",
    "location_quality", "typology_letter", "typology_name", "region_label", "comunas_text",
    "filed_on", "qualified_on", "modified_on", "investment_usd", "url", "attributes",
)  # fmt: skip
# The upstream ids kept for reference, namespaced by source (design §5: attributes).
UPSTREAM_IDS: Final = ("ID_TIPOLOGIA", "ID_LISTA_TIPOLOGIA", "ID_ESTADO", "ID_DOC_EIA_DIA", "WORK_ID")


class RejectedRowError(ValueError):
    """A row that breaks one of the snapshot's rules."""


@dataclass(frozen=True)
class Listing:
    """One CSV row, checked and in our terms."""

    seia_id: int
    name: str
    instrument: str
    listing_status: str
    titular_name: str | None
    lon_lat: tuple[float, float] | None
    placeholder: bool
    typology_letter: str | None
    typology_name: str | None
    region_label: str | None
    comuna_names: tuple[str, ...]
    filed_on: date | None
    qualified_on: date | None
    modified_on: date | None
    investment_usd: Decimal | None
    url: str | None
    upstream: Mapping[str, str]

    @property
    def project_key(self) -> str:
        return f"seia:{self.seia_id}"


def parse(row: Mapping[str, str]) -> Listing:
    """The row as a ``Listing``, or ``RejectedRowError`` saying which rule it breaks: a malformed
    coordinate or date rejects its row, never the run."""
    try:
        return _parse(row)
    except RejectedRowError:
        raise
    except ValueError as exc:
        raise RejectedRowError(f"{row['ID_EXPEDIENTE'].strip()}: {exc}") from exc


def _parse(row: Mapping[str, str]) -> Listing:
    raw_id = row["ID_EXPEDIENTE"].strip()
    if not raw_id.isdigit() or not 0 < int(raw_id) <= MAX_BIGINT:
        raise RejectedRowError(f"ID_EXPEDIENTE {raw_id!r} is not a positive bigint")
    name = row["NOMBRE_PROYECTO"].strip()
    if not name:
        raise RejectedRowError(f"{raw_id}: no project name")
    instrument = row["VIA_EVALUACION"].strip()
    if instrument not in INSTRUMENTS:
        raise RejectedRowError(f"{raw_id}: instrument {instrument!r} is not one of {INSTRUMENTS}")
    status = row["ESTADO_EVALUACION"].strip()
    if status not in LISTING_STATUSES:
        raise RejectedRowError(f"{raw_id}: status {status!r} is not an e-SEIA status")
    lon_lat = _point(row["LON"], row["LAT"])
    return Listing(
        seia_id=int(raw_id),
        name=name,
        instrument=instrument,
        listing_status=status,
        titular_name=_text(row["TITULAR"]),
        lon_lat=lon_lat,
        placeholder=lon_lat is not None and all(abs(v - round(v)) < WHOLE_DEGREE for v in lon_lat),
        typology_letter=_text(row["LETRA_TIPOLOGIA"]),
        typology_name=_text(row["NOMBRE_TIPOLOGIA"]),
        region_label=_text(row["REGION"]),
        comuna_names=tuple(n.strip() for n in row["COMUNAS"].split("-") if n.strip()),
        filed_on=_date(row["FECHA_PRESENTACION_ISO"]),
        qualified_on=_date(row["FECHA_CALIFICACION_ISO"]),
        modified_on=_date(row["FECHA_MODIFICACION_ISO"]),
        investment_usd=_money(raw_id, row["INVERSION_US"]),
        url=_text(row["URL_EXPEDIENTE"]),
        upstream={k.lower(): row[k].strip() for k in UPSTREAM_IDS if row[k].strip()},
    )


@dataclass(frozen=True)
class Places:
    """How listed names resolve: a comuna's own ``name_key``, then a curated alias; a name that is a
    province's (and no comuna's) is recognised as province-level and left unlinked."""

    cuts: Mapping[str, str]
    provinces: frozenset[str]

    @classmethod
    def load(cls, session: Session) -> "Places":
        own = dict(session.execute(select(col(Comuna.name_key), col(Comuna.cut))).all())
        aliases = dict(session.execute(select(col(ComunaAlias.alias_key), col(ComunaAlias.comuna_cut))).all())
        provinces = frozenset(session.scalars(select(col(Provincia.name_key))))
        return cls({**aliases, **own}, provinces - own.keys())


@dataclass
class NameTally:
    """Listed names the run could not link, by ``name_key``, over the whole run."""

    province_level: Counter[str] = field(default_factory=Counter)
    unresolved: Counter[str] = field(default_factory=Counter)

    def notes(self) -> list[str]:
        lines = []
        if self.province_level:
            total = self.province_level.total()
            lines.append(f"province-level names left unlinked, {total} mentions: {_listed(self.province_level)}")
        if self.unresolved:
            total = self.unresolved.total()
            lines.append(f"names that matched no comuna or alias, {total} mentions: {_listed(self.unresolved)}")
        return lines


# Names a note lists at most, most frequent first: enough to see the next gap, short enough to read.
NOTE_NAMES: Final = 20


def _listed(counts: Counter[str]) -> str:
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    shown = ", ".join(f"{name} ({n})" for name, n in ranked[:NOTE_NAMES])
    return shown + (f" and {len(ranked) - NOTE_NAMES} more" if len(ranked) > NOTE_NAMES else "")


@dataclass(frozen=True)
class SnapshotAdapter:
    path: Path
    data_source_slug: str = SOURCE.slug
    version: str = "1"
    tally: NameTally = field(default_factory=NameTally, compare=False)

    def notes(self) -> list[str]:
        return self.tally.notes()

    def records(self) -> Iterator[SourceRecord]:
        with self.path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                payload = {k: v for k, v in row.items() if k not in REDACTED}
                try:
                    listing = parse(row)
                except RejectedRowError:
                    yield SourceRecord(row["ID_EXPEDIENTE"], payload, (), REDACTED)  # counted by derive
                    continue
                project = Project(key=listing.project_key, name=listing.name)  # no hash column: compared by content
                yield SourceRecord(str(listing.seia_id), payload, (project,), REDACTED)

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        if table is Expediente:
            return self._expedientes(records, session)
        if table is ExpedienteComuna:
            return self._comunas(records, session)
        return Derived(())

    def _expedientes(self, records: Sequence[SourceRecord], session: Session) -> Derived:
        listings, rejected = _listings(records)
        keys = [listing.project_key for listing in listings]
        projects = dict(
            session.execute(select(col(Project.key), col(Project.id)).where(col(Project.key).in_(keys))).all()
        )
        cuts = Places.load(session).cuts
        at_sea = offshore(session, ((li.seia_id, *li.lon_lat) for li in listings if li.lon_lat and not li.placeholder))
        rows = [
            self._expediente(listing, projects[listing.project_key], cuts, offshore=listing.seia_id in at_sea)
            for listing in listings
        ]
        return Derived(rows, rejected, origins=[str(listing.seia_id) for listing in listings])

    def _expediente(self, listing: Listing, project_id: int, cuts: Mapping[str, str], *, offshore: bool) -> Expediente:
        unresolved = [n for n in listing.comuna_names if name_key(n) not in cuts]
        location = spatial.point(*listing.lon_lat) if listing.lon_lat is not None else None
        expediente = Expediente(
            project_id=project_id,
            seia_id=listing.seia_id,
            origin="seia",
            name=listing.name,
            instrument=listing.instrument,
            listing_status=listing.listing_status,
            titular_name=listing.titular_name,
            location=location,
            location_quality="offshore" if offshore else _quality(listing),
            typology_letter=listing.typology_letter,
            typology_name=listing.typology_name,
            region_label=listing.region_label,
            comunas_text="-".join(unresolved) or None,
            filed_on=listing.filed_on,
            qualified_on=listing.qualified_on,
            modified_on=listing.modified_on,
            investment_usd=listing.investment_usd,
            url=listing.url,
            attributes={"snapshot": dict(listing.upstream)},
        )
        # The project goes into the hash by its key, never its id; project_id is insert-only.
        values = {name: getattr(expediente, name) for name in HASHED}
        # The resolved comunas are rows of their own, not columns: hash them too, so a changed list is a
        # changed expediente.
        listed = sorted({cuts[name_key(n)] for n in listing.comuna_names if name_key(n) in cuts})
        canonical = {**values, "lon_lat": listing.lon_lat, "project": listing.project_key, "comunas": listed}
        expediente.content_sha256 = content_sha256(self.version, canonical)
        return expediente

    def _comunas(self, records: Sequence[SourceRecord], session: Session) -> Derived:
        listings, rejected = _listings(records)
        seia_ids = [listing.seia_id for listing in listings]
        ids = dict(
            session.execute(
                select(col(Expediente.seia_id), col(Expediente.id)).where(col(Expediente.seia_id).in_(seia_ids))
            ).all()
        )
        places = Places.load(session)
        rows: list[SQLModel] = []
        origins: list[str] = []
        listed: set[tuple[int, str]] = set()
        for listing in listings:
            for comuna in listing.comuna_names:
                key = name_key(comuna)
                cut = places.cuts.get(key)
                if cut is None and key in places.provinces:
                    self.tally.province_level[key] += 1  # a province, not a comuna: left unlinked
                    continue
                if cut is None or listing.seia_id not in ids:
                    if cut is None:
                        self.tally.unresolved[key] += 1
                    rejected += 1
                    continue
                rows.append(ExpedienteComuna(expediente_id=ids[listing.seia_id], comuna_cut=cut, basis="listed"))
                origins.append(str(listing.seia_id))
                listed.add((ids[listing.seia_id], cut))
        _drop_unlisted(session, set(ids.values()), listed)
        return Derived(rows, rejected, origins)


def _drop_unlisted(session: Session, expediente_ids: set[int], listed: set[tuple[int, str]]) -> None:
    """The snapshot is authoritative for the comunas it lists: a comuna an expediente no longer lists
    loses its "listed" link (links found by other bases stay)."""
    current = session.execute(
        select(col(ExpedienteComuna.expediente_id), col(ExpedienteComuna.comuna_cut)).where(
            col(ExpedienteComuna.expediente_id).in_(expediente_ids), col(ExpedienteComuna.basis) == "listed"
        )
    )
    stale = [(e, c) for e, c in current if (e, c) not in listed]
    if stale:
        session.execute(
            delete(ExpedienteComuna).where(
                tuple_(col(ExpedienteComuna.expediente_id), col(ExpedienteComuna.comuna_cut)).in_(stale),
                col(ExpedienteComuna.basis) == "listed",
            )
        )


def _listings(records: Sequence[SourceRecord]) -> tuple[list[Listing], int]:
    """The batch's valid listings, and how many rows were not."""
    listings: list[Listing] = []
    rejected = 0
    for record in records:
        try:
            listings.append(parse({**record.payload, **dict.fromkeys(REDACTED, "")}))
        except RejectedRowError:
            rejected += 1
    return listings, rejected


def _quality(listing: Listing) -> str:
    if listing.lon_lat is None:
        return "missing"
    return "placeholder" if listing.placeholder else "surveyed"


def _text(value: str) -> str | None:
    return value.strip() or None


def _date(value: str) -> date | None:
    value = value.strip()
    if not value or value == UNKNOWN_DATE:
        return None
    return date.fromisoformat(value)


def _point(lon: str, lat: str) -> tuple[float, float] | None:
    if not lon.strip() or not lat.strip():
        return None
    point = (float(lon), float(lat))
    if not (-MAX_LON <= point[0] <= MAX_LON and -MAX_LAT <= point[1] <= MAX_LAT):
        return None
    return point


def _money(seia_id: str, value: str) -> Decimal | None:
    if not value.strip():
        return None
    try:
        amount = Decimal(value.strip())
    except InvalidOperation as exc:
        raise RejectedRowError(f"{seia_id}: INVERSION_US {value!r} is not a number") from exc
    if amount < 0:
        raise RejectedRowError(f"{seia_id}: INVERSION_US {value!r} is negative")
    return amount
