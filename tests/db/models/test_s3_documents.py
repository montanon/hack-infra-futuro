"""S3 (HIF-63): documents, parties and files. Every key and CHECK rejects a bad row on real Postgres, and
the committed seed expediente (ADR-0019) fits the tables without a schema change. No names of people."""

import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import (
    Document,
    DocumentFile,
    DocumentRecipient,
    DocumentType,
    Expediente,
    Organization,
    Party,
    Project,
)

SEED = Path(__file__).resolve().parents[3] / "data/seed/seia/expedientes"
SEED_ID = 2147933035


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:1", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=1, name="Synthetic DIA")
    session.add(e)
    session.flush()
    return e


@pytest.fixture
def org(session: Session) -> Organization:
    o = Organization(slug="sea-ii", name="SEA, Región de Antofagasta", kind="sea_office")
    session.add(o)
    session.flush()
    return o


def test_a_document_has_exactly_one_owner(session: Session, expediente: Expediente) -> None:
    rejects(session, Document(source_ref="evaluacion/1"))
    rejects(session, Document(expediente_id=expediente.id, project_id=expediente.project_id, source_ref="evaluacion/1"))


def test_document_key_per_owner(session: Session, expediente: Expediente) -> None:
    session.add(Document(expediente_id=expediente.id, source_ref="evaluacion/1"))
    session.add(Document(project_id=expediente.project_id, source_ref="evaluacion/1"))  # another owner
    session.flush()
    rejects(session, Document(expediente_id=expediente.id, source_ref="evaluacion/1"))
    rejects(session, Document(project_id=expediente.project_id, source_ref="evaluacion/1"))  # NULLS NOT DISTINCT


def test_a_folio_may_repeat(session: Session, expediente: Expediente) -> None:
    # A resolution and its notification share one folio in the seed expediente.
    session.add_all(
        Document(expediente_id=expediente.id, source_ref=f"evaluacion/{n}", folio="2020-02-60-9") for n in (7, 9)
    )
    session.flush()


@pytest.mark.parametrize("kw", [{"part": "anexos"}, {"tier": 3}], ids=["part", "tier"])
def test_document_vocabularies(session: Session, expediente: Expediente, kw: dict[str, object]) -> None:
    rejects(session, Document(expediente_id=expediente.id, source_ref="x", **kw))  # type: ignore[arg-type]  # bad values on purpose


def test_a_document_is_not_its_own_parent(session: Session, expediente: Expediente) -> None:
    d = Document(expediente_id=expediente.id, source_ref="evaluacion/1")
    session.add(d)
    session.flush()
    savepoint = session.begin_nested()
    d.parent_document_id = d.id
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def test_document_type_keys(session: Session) -> None:
    session.add(DocumentType(slug="extracto", name="Extracto", category="publicity"))
    session.flush()
    rejects(session, DocumentType(slug="extracto", name="Other", category="publicity"))
    rejects(session, DocumentType(slug="other", name="Extracto", category="publicity"))
    rejects(session, DocumentType(slug="x", name="X", category="gossip"))


def test_party_kinds(session: Session, expediente: Expediente, org: Organization) -> None:
    e = expediente.id
    rejects(session, Party(expediente_id=e, kind="organization", role="titular"))  # no organisation
    rejects(session, Party(expediente_id=e, kind="natural_person", role="observante-pac"))  # no appearance
    rejects(
        session, Party(expediente_id=e, kind="natural_person", role="x", organization_id=org.id, appearance_ref="a#1")
    )
    rejects(session, Party(expediente_id=e, kind="natural_person", role="x", appearance_ref="a#1", member_count=10))
    rejects(session, Party(expediente_id=e, kind="group", role="solicitante-pac", appearance_ref="a#1", member_count=1))
    rejects(session, Party(expediente_id=e, kind="robot", role="x", appearance_ref="a#1"))
    rejects(session, Party(kind="organization", role="titular", organization_id=org.id))  # no owner
    session.add(
        Party(expediente_id=e, kind="group", role="solicitante-pac", appearance_ref="evaluacion/38#1", member_count=10)
    )
    session.flush()


def test_party_key_uses_the_ordinal(session: Session, expediente: Expediente, org: Organization) -> None:
    e = expediente.id
    session.add_all(
        [
            Party(expediente_id=e, kind="natural_person", role="observante-pac", appearance_ref="evaluacion/38#1"),
            Party(expediente_id=e, kind="natural_person", role="observante-pac", appearance_ref="evaluacion/38#2"),
            Party(expediente_id=e, kind="organization", role="destinatario", organization_id=org.id),
        ]
    )
    session.flush()
    rejects(
        session, Party(expediente_id=e, kind="natural_person", role="observante-pac", appearance_ref="evaluacion/38#2")
    )
    rejects(session, Party(expediente_id=e, kind="organization", role="destinatario", organization_id=org.id))


def test_party_constraint_name_is_the_explicit_one(session: Session) -> None:
    names = {
        r[0]
        for r in session.connection().exec_driver_sql(
            "SELECT conname FROM pg_constraint WHERE conrelid = 'party'::regclass AND contype = 'u'"
        )
    }
    assert names == {"uq_party_natural_key"}


def test_files_and_recipients(session: Session, expediente: Expediente, org: Organization) -> None:
    d = Document(expediente_id=expediente.id, source_ref="evaluacion/1")
    p = Party(expediente_id=expediente.id, kind="organization", role="destinatario", organization_id=org.id)
    session.add_all([d, p])
    session.flush()
    session.add(DocumentRecipient(document_id=d.id, party_id=p.id))
    session.add(DocumentFile(document_id=d.id, storage="seed", path="a.pdf", locator="dia-cap1"))
    session.flush()
    rejects(session, DocumentRecipient(document_id=d.id, party_id=p.id))
    rejects(session, DocumentFile(document_id=d.id, storage="seed", path="a.pdf"))
    rejects(session, DocumentFile(document_id=d.id, storage="seed", path="b.pdf", locator="dia-cap1"))
    rejects(session, DocumentFile(document_id=d.id, storage="ftp", path="c.pdf"))
    rejects(session, DocumentFile(document_id=d.id, storage="seed", path="d.pdf", sha256="nope"))
    rejects(session, DocumentFile(document_id=d.id, storage="seed", path="e.pdf", bytes=-1))


def test_the_seed_expediente_fits(session: Session) -> None:
    """Every index row and file of the committed seed expediente loads; sender and recipient text stays out
    (it goes to source_record; parties are resolved organisations)."""
    project = Project(key=f"seia:{SEED_ID}", name="Seed")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=SEED_ID, name="Seed EIA")
    session.add(e)
    session.flush()
    types: dict[str, DocumentType] = {}
    by_seia_doc: dict[str, Document] = {}
    by_url: dict[str, Document] = {}  # index rows with no document id link straight to their file
    with (SEED / f"expediente_{SEED_ID}_documentos.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        label = row["documento"]
        if label not in types:
            types[label] = DocumentType(slug=f"t{len(types)}", name=label, category="other")
            session.add(types[label])
            session.flush()
        doc = Document(
            expediente_id=e.id,
            source_ref=f"evaluacion/{row['numero']}",
            index_seia_id=SEED_ID,
            part="evaluacion",
            row_no=int(row["numero"]),
            folio=row["identificador_expediente"] or None,
            document_type_id=types[label].id,
            generated_at=datetime.strptime(row["fecha_generacion"], "%d/%m/%Y %H:%M:%S").replace(tzinfo=UTC),
            seia_document_id=int(row["id_documento"]) if row["id_documento"] else None,  # some rows have none
        )
        session.add(doc)
        if row["id_documento"]:
            by_seia_doc.setdefault(row["id_documento"], doc)
        by_url[row["documento_url"]] = doc
    session.flush()
    with (SEED / f"expediente_{SEED_ID}_archivos.csv").open(encoding="utf-8") as fh:
        files = list(csv.DictReader(fh))
    for f in files:
        owner = (by_seia_doc[f["id_documento"]] if f["id_documento"] else by_url[f["url"]]).id
        session.add(DocumentFile(document_id=owner, storage="seia-url", path=f["url"]))
    session.flush()
    assert session.scalar(select(func.count()).select_from(Document)) == len(rows)
    assert session.scalar(select(func.count()).select_from(DocumentFile)) == len(files)
    distinct_folios = session.scalar(select(func.count(col(Document.folio).distinct())))
    assert distinct_folios is not None
    assert distinct_folios < sum(1 for r in rows if r["identificador_expediente"])


def test_the_seed_timeline_points_at_index_rows() -> None:
    """The timeline is the index again, with the seed pipeline's event label: every row resolves to an index
    row by document id or URL, so it needs no table of its own (its label stays in source_record)."""
    with (SEED / f"expediente_{SEED_ID}_documentos.csv").open(encoding="utf-8") as fh:
        index = list(csv.DictReader(fh))
    with (SEED / f"expediente_{SEED_ID}_timeline.csv").open(encoding="utf-8") as fh:
        timeline = list(csv.DictReader(fh))
    ids = {r["id_documento"] for r in index if r["id_documento"]}
    urls = {r["documento_url"] for r in index}
    assert timeline
    assert all(t["id_documento"] in ids or t["url_fuente"] in urls for t in timeline)


def test_an_index_row_with_many_files(session: Session, expediente: Expediente) -> None:
    """data/seia's index.csv shape: up to 15 files on one index row, each with its own path and scorer locator."""
    d = Document(expediente_id=expediente.id, source_ref="evaluacion/3")
    session.add(d)
    session.flush()
    session.add_all(
        DocumentFile(
            document_id=d.id, storage="data-seia", path=f"x/evaluacion/3/{n:02d}.pdf", locator=f"dia-anexo-{n}"
        )
        for n in range(15)
    )
    session.add(DocumentFile(document_id=d.id, storage="data-seia", path="x/evaluacion/3/form.pdf"))  # no locator
    session.add(DocumentFile(document_id=d.id, storage="data-seia", path="x/evaluacion/3/extra.pdf"))  # nor this one
    session.flush()
    assert session.scalar(select(func.count()).select_from(DocumentFile)) == 17


def test_one_organisation_party_per_owner(session: Session, expediente: Expediente, org: Organization) -> None:
    session.add(Party(expediente_id=expediente.id, kind="organization", role="destinatario", organization_id=org.id))
    session.add(
        Party(project_id=expediente.project_id, kind="organization", role="destinatario", organization_id=org.id)
    )
    session.flush()
    rejects(
        session,
        Party(project_id=expediente.project_id, kind="organization", role="destinatario", organization_id=org.id),
    )
