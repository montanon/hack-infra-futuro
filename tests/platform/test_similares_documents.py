"""Each similar carries its stored e-SEIA documents and its download status (HIF-243)."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, DocumentFile, DocumentType, Expediente
from hif_db.repositories import ExpedienteFetchRepository

QUERY = {"lon": "-70.66", "lat": "-33.44", "letra_tipologia": "x.1", "comuna": "Pudahuel"}

Factory = Callable[..., Expediente]


def _document(
    session: Session, row: Expediente, kind: str, day: datetime | None, *, n: int, url: str | None = None
) -> None:
    doc_type = session.scalar(select(DocumentType).where(col(DocumentType.name) == kind))
    if doc_type is None:
        doc_type = DocumentType(slug=kind.lower().replace(" ", "-"), name=kind, category="other")
        session.add(doc_type)
        session.flush()
    doc = Document(
        expediente_id=row.id,
        source_ref=f"doc/{row.id}/{n}",
        document_type_id=doc_type.id,
        generated_at=day,
        official_number=f"N-{n}",
    )
    session.add(doc)
    session.flush()
    if url is not None:
        session.add(DocumentFile(document_id=doc.id, storage="seia-url", path=url))
        session.flush()


def _similars(client: TestClient) -> dict[str, dict[str, Any]]:
    return {s["id_expediente"]: s for s in client.get("/api/similares", params=QUERY).json()["similars"]}


def test_documents_are_grouped_per_similar_and_sorted_by_date(
    client: TestClient, session: Session, make_project: Factory
) -> None:
    first = make_project(id_expediente=9200000001)
    second = make_project(id_expediente=9200000002)
    _document(session, first, "Resolución", datetime(2022, 5, 1, tzinfo=UTC), n=1, url="https://seia/r1")
    _document(session, first, "ICSARA", datetime(2021, 3, 2, tzinfo=UTC), n=2)
    _document(session, second, "Adenda", datetime(2020, 1, 1, tzinfo=UTC), n=3, url="https://seia/a1")
    found = _similars(client)
    one = found["9200000001"]["documents"]
    assert [(d["kind"], d["date"], d["url"]) for d in one] == [
        ("ICSARA", "2021-03-02", None),
        ("Resolución", "2022-05-01", "https://seia/r1"),
    ]
    assert one[0]["title"] == "N-2"
    assert [d["kind"] for d in found["9200000002"]["documents"]] == ["Adenda"]


def test_a_similar_without_index_has_no_documents(client: TestClient, make_project: Factory) -> None:
    make_project(id_expediente=9200000011)
    only = _similars(client)["9200000011"]
    assert only["documents"] == []


def test_the_fetch_status_is_reported_per_similar(client: TestClient, session: Session, make_project: Factory) -> None:
    make_project(id_expediente=9200000021)
    make_project(id_expediente=9200000022)
    repo = ExpedienteFetchRepository(session)
    repo.finish(repo.request(9200000021).id, "failed", "boom")
    found = _similars(client)
    assert found["9200000021"]["fetch_status"] == "failed"
    # The report itself queued the other one (HIF-239).
    assert found["9200000022"]["fetch_status"] == "pending"


def test_documents_cost_the_same_queries_for_one_similar_or_many(
    client: TestClient, session: Session, make_project: Factory
) -> None:
    def count_queries() -> int:
        seen: list[str] = []

        def record(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
            seen.append(statement)

        engine = session.get_bind().engine
        event.listen(engine, "before_cursor_execute", record)
        try:
            client.get("/api/similares", params=QUERY)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return sum("FROM document" in q for q in seen)

    first = make_project(id_expediente=9200000031)
    _document(session, first, "ICSARA", None, n=1)
    baseline = count_queries()
    for seia_id in range(9200000032, 9200000037):
        _document(session, make_project(id_expediente=seia_id), "ICSARA", None, n=seia_id)
    assert count_queries() == baseline
