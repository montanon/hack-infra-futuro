"""The similares report from the inventory and the downloaded indexes (HIF-239)."""

from collections.abc import Callable
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, DocumentType, Expediente, ExpedienteFetch
from hif_db.repositories import ExpedienteFetchRepository
from platform_api.services.expedientes import MAX_PENDING_FETCHES

QUERY = {"lon": "-70.66", "lat": "-33.44", "letra_tipologia": "x.1", "comuna": "Pudahuel"}

Factory = Callable[..., Expediente]


def _documents(session: Session, row: Expediente, names: list[str]) -> None:
    for n, name in enumerate(names):
        kind = session.scalar(select(DocumentType).where(col(DocumentType.name) == name))
        if kind is None:
            kind = DocumentType(slug=name.lower().replace(" ", "-"), name=name, category="other")
            session.add(kind)
            session.flush()
        session.add(Document(expediente_id=row.id, source_ref=f"idx/{row.id}/{n}", document_type_id=kind.id))
    session.flush()


def _queued(session: Session) -> set[int]:
    return set(session.scalars(select(col(ExpedienteFetch.seia_id))))


def test_days_to_rca_come_from_the_inventory_with_their_source(client: TestClient, make_project: Factory) -> None:
    for seia_id in (9100000001, 9100000002):
        make_project(id_expediente=seia_id, filed_on=date(2023, 1, 1), qualified_on=date(2023, 4, 11))
    body = client.get("/api/similares", params=QUERY).json()
    cited = body["prediction"]["dias_hasta_rca"]
    assert cited["value"] == 100.0
    assert cited["source"] == "inventario"
    assert {c["source"] for c in cited["citations"]} == {"inventario"}
    assert {c["actuacion_row"] for c in cited["citations"]} == {None}


def test_icsara_rounds_are_counted_from_stored_documents(
    client: TestClient, session: Session, make_project: Factory
) -> None:
    first = make_project(id_expediente=9100000011)
    second = make_project(id_expediente=9100000012)
    _documents(session, first, ["ICSARA", "Adenda", "Solicitud de Aclaraciones"])
    _documents(session, second, ["Informe ICSARA", "Resolución"])
    body = client.get("/api/similares", params=QUERY).json()
    cited = body["prediction"]["icsara_rounds"]
    assert cited["value"] == 1.5
    assert cited["source"] == "documentos"
    coverage = {s["id_expediente"]: s["expediente_coverage"] for s in body["similars"]}
    assert coverage == {"9100000011": "indice_descargado", "9100000012": "indice_descargado"}
    assert body["coverage"]["sin_expediente"] == []


def test_an_index_without_icsara_counts_zero_only_when_its_fetch_is_done(
    client: TestClient, session: Session, make_project: Factory
) -> None:
    repo = ExpedienteFetchRepository(session)
    for seia_id in (9100000021, 9100000022):
        _documents(session, make_project(id_expediente=seia_id), ["Resolución"])
    repo.finish(repo.request(9100000021).id, "done", None)
    repo.request(9100000022)
    body = client.get("/api/similares", params=QUERY).json()
    # Only one index is known to be complete: one count is not enough for a median.
    assert body["prediction"]["icsara_rounds"] is None


def test_the_report_queues_similars_without_pack_or_documents(
    client: TestClient, session: Session, make_project: Factory
) -> None:
    make_project(id_expediente=9100000031)
    _documents(session, make_project(id_expediente=9100000032), ["ICSARA"])
    body = client.get("/api/similares", params=QUERY).json()
    assert body["coverage"]["sin_expediente"] == ["9100000031"]
    assert _queued(session) == {9100000031}
    client.get("/api/similares", params=QUERY)
    assert session.scalar(select(func.count()).select_from(ExpedienteFetch)) == 1


def test_a_full_queue_does_not_block_the_report(client: TestClient, session: Session, make_project: Factory) -> None:
    make_project(id_expediente=9100000041)
    repo = ExpedienteFetchRepository(session)
    for n in range(MAX_PENDING_FETCHES):
        repo.request(5_000_000 + n)
    response = client.get("/api/similares", params=QUERY)
    assert response.status_code == 200
    assert 9100000041 not in _queued(session)


@pytest.mark.parametrize("estado", ["Aprobado", "Rechazado"])
def test_outcomes_carry_a_spanish_label(client: TestClient, make_project: Factory, estado: str) -> None:
    for seia_id in (9100000051, 9100000052):
        make_project(id_expediente=seia_id, estado=estado)
    prevalence = client.get("/api/similares", params=QUERY).json()["prediction"]["outcome_prevalence"]
    assert [(p["label_es"], p["fraction"]) for p in prevalence] == [(estado, 1.0)]
