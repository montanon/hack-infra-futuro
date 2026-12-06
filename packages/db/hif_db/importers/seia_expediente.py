"""A seed expediente's e-SEIA document index (``data/seed/seia/expedientes/expediente_<id>_documentos.csv``)
with its files (``..._archivos.csv``): documents, the parties that send and receive them, and the files
(design §5.6). The index rows are the records, ``evaluacion/<numero>``; every table is derived from them.

- **Parties.** A sender or recipient named in ``data/seed/reference/organizations.csv`` is that
  organisation, in its role. Any other name is a natural person: its name is redacted from the record
  before anything is stored, and it loads as an unnamed party keyed by where it appears
  (``evaluacion/38#0`` for a sender, ``#1`` for a recipient). "N destinatarios" names no one: the count
  goes in ``document.attributes``. Load ``seia-organizations`` and ``seia-document-types`` first, and
  the expediente itself (``seia-snapshot``).
- **Files.** A row's files are its ``archivos`` rows, matched by document id, and the file its URL points
  at when that URL is a file rather than e-SEIA's document page. Sixteen ``archivos`` rows carry no
  document id: they are those direct URLs. Every file is known only by its URL (``seia-url``), so it has
  no blob yet.
- **Columns.** ``identificador_expediente`` (``2020-02-60-4``) is the folio; the CSV's ``folio``
  (``0191/2020``) is the official number. Dates are e-SEIA's local time (America/Santiago).
"""

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Final
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.importers._hash import content_sha256
from hif_db.importers.seia_reference import OrganizationRef, read_organizations
from hif_db.importing import Derived, SourceRecord
from hif_db.models import (
    DataSource,
    Document,
    DocumentFile,
    DocumentRecipient,
    DocumentType,
    Expediente,
    Organization,
    Party,
)
from hif_db.repositories import DocumentFileRepository, DocumentRecipientRepository, DocumentRepository, PartyRepository

SOURCE: Final = DataSource(
    slug="seia-expediente-seed",
    title="e-SEIA document index of the seed expedientes",
    kind="file",
    publisher="Servicio de Evaluación Ambiental (SEA)",
    url="https://seia.sea.gob.cl",
    personal_data_note="Natural persons named as senders or recipients are redacted before storage and load unnamed.",
)
TABLES: Final = (PartyRepository, DocumentRepository, DocumentRecipientRepository, DocumentFileRepository)
REDACTED: Final = "<persona>"
PERSON_ROLE: Final = "interesado"  # actors register: a natural person with a direct interest (Ley 19.880 art. 21)
PART: Final = "evaluacion"
SEIA_URL: Final = "seia-url"
LOCAL_TIME: Final = ZoneInfo("America/Santiago")
_COUNT = re.compile(r"(\d+) destinatarios")
_DOCUMENT_PAGE = "documento.php"
_EXPEDIENTE_ID = re.compile(r"expediente_(\d+)_documentos\.csv")


def reference_path(index: Path) -> Path:
    """``data/seed/reference/organizations.csv``, beside the ``seia`` seed folder of ``index``."""
    return index.parents[2] / "reference" / "organizations.csv"


@dataclass(frozen=True)
class OrgParty:
    """A curated organisation, in its role."""

    role: str
    organization: str  # slug


@dataclass(frozen=True)
class PersonParty:
    """A person, loaded unnamed: known only by where they appear in the index."""

    appearance_ref: str
    label: str


# Who a name in the index is. A name that is neither (an empty cell, "N destinatarios") is no one: None.
type NamedParty = OrgParty | PersonParty


@dataclass
class Tally:
    persons: int = 0  # names not in the curated organisations, loaded unnamed
    unknown_types: Counter[str] = field(default_factory=Counter)


@dataclass(frozen=True)
class ExpedienteAdapter:
    path: Path  # ..._documentos.csv; ..._archivos.csv sits beside it
    organizations: dict[str, OrganizationRef]
    seia_id: int
    data_source_slug: str = SOURCE.slug
    version: str = "1"
    tally: Tally = field(default_factory=Tally, compare=False)

    @classmethod
    def at(cls, path: Path) -> "ExpedienteAdapter":
        match = _EXPEDIENTE_ID.fullmatch(path.name)
        if match is None:
            raise ValueError(f"{path.name} is not an expediente_<id>_documentos.csv file")
        return cls(path, read_organizations(reference_path(path)), int(match.group(1)))

    # ── records ───────────────────────────────────────────────────────────────────

    def records(self) -> Iterator[SourceRecord]:
        by_document, by_url = self._archivos()
        with self.path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                files = list(by_document.get(row["id_documento"], [])) if row["id_documento"] else []
                url = row["documento_url"]
                if url and _DOCUMENT_PAGE not in url and url not in {f["url"] for f in files}:
                    files.append({"nombre": by_url.get(url, ""), "url": url})
                payload: dict[str, Any] = {**row, "archivos": files}
                redacted = tuple(k for k in ("remitido_por", "destinado_a") if self._is_person(row[k]))
                for key in redacted:
                    payload[key] = REDACTED
                self.tally.persons += len(redacted)
                yield SourceRecord(f"{PART}/{row['numero']}", payload, (), redacted)

    def _archivos(self) -> tuple[dict[str, list[dict[str, str]]], dict[str, str]]:
        """Files by document id, and the names of the files known only by URL."""
        by_document: dict[str, list[dict[str, str]]] = defaultdict(list)
        by_url: dict[str, str] = {}
        archivos = self.path.with_name(self.path.name.replace("_documentos.csv", "_archivos.csv"))
        with archivos.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["id_documento"]:
                    by_document[row["id_documento"]].append({"nombre": row["nombre"], "url": row["url"]})
                else:
                    by_url[row["url"]] = row["nombre"]
        return by_document, by_url

    def _is_person(self, name: str) -> bool:
        return bool(name) and _COUNT.fullmatch(name) is None and name not in self.organizations

    def notes(self) -> list[str]:
        lines = []
        if self.tally.persons:
            lines.append(
                f"{self.tally.persons} sender or recipient names are not curated organisations: loaded unnamed"
            )
        if self.tally.unknown_types:
            listed = ", ".join(f"{n} ({c})" for n, c in self.tally.unknown_types.most_common())
            lines.append(f"rows rejected for a document type not in the curated list: {listed}")
        return lines

    # ── derive ────────────────────────────────────────────────────────────────────

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        expediente = self._expediente(session)
        if table is Party:
            return self._parties(records, expediente, session)
        if table is Document:
            return self._documents(records, expediente, session)
        if table is DocumentRecipient:
            return self._recipients(records, expediente, session)
        if table is DocumentFile:
            return self._files(records, expediente, session)
        return Derived(())

    def _expediente(self, session: Session) -> int:
        found = session.scalar(select(col(Expediente.id)).where(col(Expediente.seia_id) == self.seia_id))
        if found is None:
            raise LookupError(f"expediente {self.seia_id} is not loaded: import seia-snapshot first")
        return found

    def _sender(self, record: SourceRecord) -> NamedParty | None:
        return self._party(record.payload["remitido_por"], record.source_ref, 0, "sender")

    def _recipient(self, record: SourceRecord) -> NamedParty | None:
        return self._party(record.payload["destinado_a"], record.source_ref, 1, "recipient 1")

    def _party(self, name: str, source_ref: str, ordinal: int, what: str) -> NamedParty | None:
        if name == REDACTED:
            return PersonParty(f"{source_ref}#{ordinal}", f"{what} of {source_ref}")
        org = self.organizations.get(name)
        return None if org is None else OrgParty(org.role, org.slug)

    def _parties(self, records: Sequence[SourceRecord], expediente: int, session: Session) -> Derived:
        # A row rejected for its document type loads no document, so none of its parties either.
        types = _type_ids(session, records)
        loaded = [r for r in records if r.payload["documento"] in types]
        named = [(r.source_ref, p) for r in loaded for p in (self._sender(r), self._recipient(r)) if p is not None]
        orgs = _organization_ids(session, {p.organization for _, p in named if isinstance(p, OrgParty)})
        rows: list[SQLModel] = []
        for _, p in named:
            match p:
                case OrgParty(role, slug):
                    party = Party(expediente_id=expediente, kind="organization", organization_id=orgs[slug], role=role)
                    identity: dict[str, str] = {"kind": "organization", "role": role, "organization": slug}
                case PersonParty(ref, label):
                    party = Party(
                        expediente_id=expediente,
                        kind="natural_person",
                        role=PERSON_ROLE,
                        appearance_ref=ref,
                        label=label,
                    )
                    identity = {"kind": "natural_person", "role": PERSON_ROLE, "appearance_ref": ref, "label": label}
            party.content_sha256 = content_sha256(self.version, identity)
            rows.append(party)
        return Derived(rows, origins=[ref for ref, _ in named])

    def _documents(self, records: Sequence[SourceRecord], expediente: int, session: Session) -> Derived:
        types = _type_ids(session, records)
        parties = _party_ids(session, expediente)
        orgs = _organization_ids(session, {o.slug for o in self.organizations.values()})
        rows: list[SQLModel] = []
        origins: list[str] = []
        for record in records:
            row = record.payload
            if row["documento"] not in types:
                self.tally.unknown_types[row["documento"]] += 1
                continue
            sender = self._sender(record)
            sender_id = None if sender is None else parties[_party_key(sender, orgs)]
            attributes: dict[str, Any] = {}
            if count := _COUNT.fullmatch(row["destinado_a"]):
                attributes["recipient_count"] = int(count.group(1))
            if _DOCUMENT_PAGE in row["documento_url"]:
                attributes["url"] = row["documento_url"]
            document = Document(
                expediente_id=expediente,
                source_ref=record.source_ref,
                index_seia_id=self.seia_id,
                part=PART,
                row_no=int(row["numero"]),
                folio=row["identificador_expediente"] or None,
                official_number=row["folio"] or None,
                document_type_id=types[row["documento"]],
                sender_party_id=sender_id,
                generated_at=_local_time(row["fecha_generacion"]),
                seia_document_id=int(row["id_documento"]) if row["id_documento"] else None,
                attributes=attributes,
            )
            document.content_sha256 = content_sha256(
                self.version,
                {
                    "source_ref": record.source_ref,
                    "folio": document.folio,
                    "official_number": document.official_number,
                    "type": row["documento"],
                    "sender": None if sender is None else _party_key(sender, orgs),
                    "generated_at": row["fecha_generacion"],
                    "seia_document_id": document.seia_document_id,
                    "attributes": attributes,
                },
            )
            rows.append(document)
            origins.append(record.source_ref)
        return Derived(rows, rejected=len(records) - len(rows), origins=origins)

    def _recipients(self, records: Sequence[SourceRecord], expediente: int, session: Session) -> Derived:
        documents = _document_ids(session, expediente, [r.source_ref for r in records])
        parties = _party_ids(session, expediente)
        orgs = _organization_ids(session, {o.slug for o in self.organizations.values()})
        rows: list[SQLModel] = []
        origins: list[str] = []
        for record in records:
            recipient = self._recipient(record)
            if recipient is None or record.source_ref not in documents:
                continue
            rows.append(
                DocumentRecipient(
                    document_id=documents[record.source_ref], party_id=parties[_party_key(recipient, orgs)]
                )
            )
            origins.append(record.source_ref)
        return Derived(rows, origins=origins)

    def _files(self, records: Sequence[SourceRecord], expediente: int, session: Session) -> Derived:
        documents = _document_ids(session, expediente, [r.source_ref for r in records])
        rows: list[SQLModel] = []
        origins: list[str] = []
        for record in records:
            if record.source_ref not in documents:
                continue
            for archivo in record.payload["archivos"]:
                name = unicodedata.normalize("NFC", archivo["nombre"]) or None
                file = DocumentFile(
                    document_id=documents[record.source_ref], storage=SEIA_URL, path=archivo["url"], original_name=name
                )
                file.content_sha256 = content_sha256(
                    self.version, {"document": record.source_ref, "path": file.path, "original_name": name}
                )
                rows.append(file)
                origins.append(record.source_ref)
        return Derived(rows, origins=origins)


# ── lookups ───────────────────────────────────────────────────────────────────────

type PartyKey = tuple[str, int | None, str | None]  # role, organization id, appearance ref


def _party_key(party: NamedParty, orgs: dict[str, int]) -> PartyKey:
    match party:
        case OrgParty(role, slug):
            return (role, orgs[slug], None)
        case PersonParty(ref, _):
            return (PERSON_ROLE, None, ref)


def _type_ids(session: Session, records: Sequence[SourceRecord]) -> dict[str, int]:
    """The curated document types the records name, by their exact e-SEIA label."""
    names = {r.payload["documento"] for r in records}
    found = session.execute(
        select(col(DocumentType.name), col(DocumentType.id)).where(col(DocumentType.name).in_(names))
    )
    return dict(found.all())


def _organization_ids(session: Session, slugs: set[str]) -> dict[str, int]:
    found = dict(
        session.execute(
            select(col(Organization.slug), col(Organization.id)).where(col(Organization.slug).in_(slugs))
        ).all()
    )
    missing = slugs - found.keys()
    if missing:
        raise LookupError(f"organisations {sorted(missing)} are not loaded: import seia-organizations first")
    return found


def _party_ids(session: Session, expediente: int) -> dict[PartyKey, int]:
    found = session.execute(
        select(col(Party.role), col(Party.organization_id), col(Party.appearance_ref), col(Party.id)).where(
            col(Party.expediente_id) == expediente
        )
    )
    return {(role, org, ref): id_ for role, org, ref, id_ in found}


def _document_ids(session: Session, expediente: int, source_refs: list[str]) -> dict[str, int]:
    found = session.execute(
        select(col(Document.source_ref), col(Document.id)).where(
            col(Document.expediente_id) == expediente, col(Document.source_ref).in_(source_refs)
        )
    )
    return dict(found.all())


def _local_time(value: str) -> datetime | None:
    """e-SEIA's ``12/08/2020 15:14:07``, in Chile's time zone; ``None`` when the index leaves it empty."""
    return datetime.strptime(value, "%d/%m/%Y %H:%M:%S").replace(tzinfo=LOCAL_TIME) if value else None
