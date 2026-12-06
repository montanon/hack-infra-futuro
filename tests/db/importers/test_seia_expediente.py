"""The seed expediente importer (HIF-98): documents, parties and files from an e-SEIA document index,
and the two reads. Synthetic rows, then the committed seed itself. No person is ever named here: a
name the curated organisations do not list stands in for one."""

import csv
import io
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Text, cast, func, select
from sqlmodel import col

from hif_db.importers import seia_expediente, seia_reference, seia_snapshot
from hif_db.importers.__main__ import parse, run
from hif_db.importing import ImportReport, ImportRunError, TableCounts, run_import
from hif_db.models import Document, DocumentFile, DocumentRecipient, Expediente, Party
from hif_db.models import SourceRecord as StoredRecord
from hif_db.provenance import DbProvenance
from hif_db.repositories import DocumentRepository
from hif_db.service import DatabaseService
from tests.db.importers.snapshot_rows import row, write_csv

SEIA_ID = 9001
PERSON = "Remitente particular"  # not a curated organisation, so it counts as a natural person
SEED = Path(__file__).resolve().parents[3] / "data" / "seed"
REAL_INDEX = SEED / "seia" / "expedientes" / "expediente_2147933035_documentos.csv"

TYPES = [
    {"slug": "extracto", "name": "Extracto", "category": "publicity"},
    {"slug": "oficio", "name": "Oficio", "category": "pronouncement"},
]
ORGS = [
    {"slug": "sea-test", "kind": "sea_office", "role": "sea-direccion-regional", "eseia_name": "Oficina de Evaluación"},
    {"slug": "agencia-test", "kind": "agency", "role": "oaeca", "eseia_name": "Agencia Uno"},
]
INDEX_HEADER = [
    "numero", "folio", "identificador_expediente", "documento", "remitido_por", "destinado_a",
    "fecha_generacion", "documento_url", "id_documento",
]  # fmt: skip
PAGE = "https://seia.sea.gob.cl/documentos/documento.php?idDocumento=101"
DIRECT_LISTED = "https://seia.sea.gob.cl/archivos/2020/08/a.pdf"
DIRECT_ONLY = "https://seia.sea.gob.cl/archivos/2020/09/b.pdf"
INDEX = [
    ["1", "", "2020-02-60-1", "Extracto", "Agencia Uno", "", "12/08/2020 15:14:07", PAGE, "101"],
    ["2", "", "2020-02-60-2", "Oficio", "Oficina de Evaluación", "2 destinatarios", "13/08/2020 09:00:00", DIRECT_LISTED, ""],
    ["3", "0191/2020", "2020-02-60-3", "Oficio", "Oficina de Evaluación", PERSON, "", DIRECT_ONLY, ""],
    ["4", "", "2020-02-60-4", "Tipo sin curar", "Agencia Uno", "", "", "", ""],
]  # fmt: skip
ARCHIVOS = [
    ["Extracto", "101", "Plano general", "https://seia.sea.gob.cl/archivos/2020/08/plano.pdf"],
    ["Extracto", "101", "Anexo uno", "https://seia.sea.gob.cl/archivos/2020/08/anexo.pdf"],
    ["Oficio", "", "archivo descargable", DIRECT_LISTED],
]


def _write(path: Path, header: list[str], rows: list[list[str]] | list[dict[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows([[r[h] for h in header] if isinstance(r, dict) else r for r in rows])
    return path


def _load_expediente(db: DatabaseService, tmp_path: Path, seia_id: int) -> None:
    snapshot = write_csv(tmp_path / "snapshot.csv", row(seia_id))
    run_import(db, seia_snapshot.SnapshotAdapter(snapshot), seia_snapshot.TABLES, out=io.StringIO())


@pytest.fixture
def index(db: DatabaseService, tmp_path: Path) -> Path:
    """A synthetic seed tree, with the reference loaded and the expediente in the database."""
    seed = tmp_path / "seed"
    types = _write(seed / "reference" / "document_types.csv", ["slug", "name", "category"], TYPES)
    orgs = _write(seed / "reference" / "organizations.csv", ["slug", "kind", "role", "eseia_name"], ORGS)
    run_import(db, seia_reference.DocumentTypeAdapter(types), seia_reference.DOCUMENT_TYPE_TABLES, out=io.StringIO())
    run_import(db, seia_reference.OrganizationAdapter(orgs), seia_reference.ORGANIZATION_TABLES, out=io.StringIO())
    _load_expediente(db, tmp_path, SEIA_ID)
    folder = seed / "seia" / "expedientes"
    _write(folder / f"expediente_{SEIA_ID}_archivos.csv", ["documento", "id_documento", "nombre", "url"], ARCHIVOS)
    return _write(folder / f"expediente_{SEIA_ID}_documentos.csv", INDEX_HEADER, INDEX)


def _import(db: DatabaseService, index: Path) -> ImportReport:
    return run_import(
        db,
        seia_expediente.ExpedienteAdapter.at(index),
        seia_expediente.TABLES,
        out=io.StringIO(),
        provenance=DbProvenance(seia_expediente.SOURCE, seia_expediente.TABLES),
    )


def test_the_index_loads_in_order_with_its_folios_dates_and_sender(db: DatabaseService, index: Path) -> None:
    report = _import(db, index)

    assert report.tables["document"] == TableCounts(inserted=3, rejected=1)  # row 4's type is not curated
    with db.read() as s:
        expediente = s.scalars(select(col(Expediente.id)).where(col(Expediente.seia_id) == SEIA_ID)).one()
        docs = DocumentRepository(s).index(expediente)
        assert [d.source_ref for d in docs] == ["evaluacion/1", "evaluacion/2", "evaluacion/3"]
        first, second, third = docs
        assert (third.folio, third.official_number) == ("2020-02-60-3", "0191/2020")
        assert first.generated_at == datetime(2020, 8, 12, 19, 14, 7, tzinfo=UTC)  # 15:14 in Santiago, UTC-4
        assert third.generated_at is None
        assert (first.seia_document_id, second.seia_document_id) == (101, None)
        assert first.attributes == {"url": PAGE}
        assert second.attributes == {"recipient_count": 2}  # "2 destinatarios" names no one
        sender = s.execute(select(col(Party.kind), col(Party.role)).where(col(Party.id) == first.sender_party_id)).one()
        assert tuple(sender) == ("organization", "oaeca")


def test_files_come_from_archivos_and_from_a_url_that_is_a_file(db: DatabaseService, index: Path) -> None:
    _import(db, index)

    with db.read() as s:
        repo = DocumentRepository(s)
        by_ref = {d.source_ref: d.id for d in s.scalars(select(Document))}
        files = {ref: repo.with_files(id_).files for ref, id_ in by_ref.items()}
    assert [f.original_name for f in files["evaluacion/1"]] == ["Anexo uno", "Plano general"]  # by path
    # The archivos row with no document id is row 2's own URL: one file, named.
    assert [(f.path, f.original_name) for f in files["evaluacion/2"]] == [(DIRECT_LISTED, "archivo descargable")]
    assert [(f.path, f.original_name) for f in files["evaluacion/3"]] == [(DIRECT_ONLY, None)]
    every = [f for fs in files.values() for f in fs]
    assert {(f.storage, f.blob_id, f.sha256) for f in every} == {("seia-url", None, None)}  # not downloaded


def test_a_person_loads_unnamed_and_their_name_is_never_stored(db: DatabaseService, index: Path) -> None:
    report = _import(db, index)

    with db.read() as s:
        person = s.scalars(select(Party).where(col(Party.kind) == "natural_person")).one()
        assert (person.role, person.appearance_ref, person.label, person.organization_id) == (
            "interesado",
            "evaluacion/3#1",
            "recipient 1 of evaluacion/3",
            None,
        )
        third = s.scalars(select(Document).where(col(Document.source_ref) == "evaluacion/3")).one()
        assert s.scalars(
            select(col(DocumentRecipient.party_id)).where(col(DocumentRecipient.document_id) == third.id)
        ).all() == [person.id]
        stored = s.scalars(select(StoredRecord).where(col(StoredRecord.source_ref) == "evaluacion/3")).one()
        assert (stored.payload["destinado_a"], stored.redacted_fields) == ("<persona>", ["destinado_a"])
        assert (
            s.scalar(
                select(func.count())
                .select_from(StoredRecord)
                .where(cast(col(StoredRecord.payload), Text).contains(PERSON))
            )
            == 0
        )
    assert "1 sender or recipient names are not curated organisations: loaded unnamed" in report.notes


def test_a_person_sender_loads_unnamed_and_a_rejected_row_loads_no_party(db: DatabaseService, index: Path) -> None:
    _write(
        index,
        INDEX_HEADER,
        [
            ["1", "", "2020-02-60-1", "Oficio", PERSON, "Agencia Uno", "", "", ""],
            ["2", "", "2020-02-60-2", "Tipo sin curar", "Oficina de Evaluación", PERSON, "", "", ""],
        ],
    )

    _import(db, index)

    with db.read() as s:
        parties = s.execute(select(col(Party.kind), col(Party.appearance_ref), col(Party.label), col(Party.id))).all()
        document = s.scalars(select(Document)).one()
    assert sorted((kind, ref, label) for kind, ref, label, _ in parties) == [
        ("natural_person", "evaluacion/1#0", "sender of evaluacion/1"),
        ("organization", None, None),  # the recipient of row 1; row 2's sender and recipient are not loaded
    ]
    (person_id,) = [id_ for kind, _, _, id_ in parties if kind == "natural_person"]
    assert document.sender_party_id == person_id


def test_a_rerun_changes_nothing_and_an_uncurated_type_is_named(db: DatabaseService, index: Path) -> None:
    first = _import(db, index)
    again = _import(db, index)

    assert "rows rejected for a document type not in the curated list: Tipo sin curar (1)" in first.notes
    for table in ("party", "document", "document_recipient", "document_file"):
        counts = again.tables[table]
        assert (counts.inserted, counts.updated) == (0, 0), table


def test_the_expediente_and_the_reference_must_be_loaded_first(db: DatabaseService, index: Path) -> None:
    orphan = index.with_name("expediente_9002_documentos.csv")
    orphan.write_text(index.read_text(encoding="utf-8"), encoding="utf-8")
    index.with_name("expediente_9002_archivos.csv").write_text(
        index.with_name(f"expediente_{SEIA_ID}_archivos.csv").read_text(encoding="utf-8"), encoding="utf-8"
    )

    with pytest.raises(ImportRunError, match="import seia-snapshot first"):
        _import(db, orphan)


def test_with_files_refuses_an_unknown_document(db: DatabaseService) -> None:
    with db.read() as s, pytest.raises(LookupError, match="no document 999"):
        DocumentRepository(s).with_files(999)


def test_the_committed_seed_loads_through_the_command_line(db: DatabaseService, tmp_path: Path) -> None:
    _load_expediente(db, tmp_path, 2147933035)
    reference = SEED / "reference"

    assert run(parse(["seia-document-types", str(reference / "document_types.csv")]), db) == 0
    assert run(parse(["seia-organizations", str(reference / "organizations.csv")]), db) == 0
    assert run(parse(["seia-expediente", str(REAL_INDEX)]), db) == 0

    with db.read() as s:
        counted = {
            model.__tablename__: s.scalar(select(func.count()).select_from(model))
            for model in (Document, DocumentFile, DocumentRecipient)
        }
        persons = s.scalar(select(func.count()).select_from(Party).where(col(Party.kind) == "natural_person"))
        url_only = s.scalar(
            select(func.count())
            .select_from(DocumentFile)
            .where(col(DocumentFile.original_name) == "archivo descargable")
        )
        names = s.execute(
            select(StoredRecord.payload["remitido_por"].astext, StoredRecord.payload["destinado_a"].astext).where(
                col(StoredRecord.source_ref).like("evaluacion/%")
            )
        ).all()
    # 126 index rows; 109 files by document id and 38 direct file URLs; 74 rows name one recipient.
    assert counted == {"document": 126, "document_file": 147, "document_recipient": 74}
    assert (persons, url_only) == (1, 16)
    with (reference / "organizations.csv").open(encoding="utf-8") as f:
        curated = {row["eseia_name"] for row in csv.DictReader(f)}
    stored_names = {n for pair in names for n in pair}
    assert {n for n in stored_names if n and n != "<persona>" and not n.endswith(" destinatarios")} <= curated
