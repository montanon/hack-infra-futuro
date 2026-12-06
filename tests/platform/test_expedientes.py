"""GET /api/expedientes/{seia_id} (HIF-51): one expediente as e-SEIA lists it, plus its extracted
document pack when the expediente was mined. Synthetic rows on real PostGIS; the pack assertions
use the real committed artifact 2161802015 (packages/similares data), never an invented one.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import spatial
from hif_db.models import (
    Document,
    DocumentFile,
    DocumentType,
    Expediente,
    ExpedienteFetch,
    Proceeding,
    ProceedingDocument,
    Project,
)
from hif_db.repositories import ExpedienteFetchRepository

# Plaza de Armas, Santiago.
LON, LAT = -70.6506, -33.4378

# A real mined expediente: its artifact ships in packages/similares/hif_similares/data.
MINED = 2161802015


def _expediente(
    session: Session,
    seia_id: int,
    *,
    quality: str = "surveyed",
    filed: date | None = date(2020, 1, 1),
    qualified: date | None = None,
) -> Expediente:
    project = Project(key=f"seia:{seia_id}", name=f"Proyecto {seia_id}")
    session.add(project)
    session.flush()
    expediente = Expediente(
        project_id=project.id,
        seia_id=seia_id,
        name=f"Expediente {seia_id}",
        instrument="EIA",
        listing_status="En Calificación",
        titular_name="Titular SA",
        location=spatial.point(LON, LAT) if quality != "missing" else None,
        location_quality=quality,
        typology_letter="x.1",
        typology_name="Centro de almacenamiento de datos",
        region_label="RM",
        filed_on=filed,
        qualified_on=qualified,
        investment_usd=Decimal(123000000),
    )
    session.add(expediente)
    session.flush()
    return expediente


@pytest.fixture
def seeded(session: Session) -> None:
    _expediente(session, MINED)  # its artifact exists: the pack comes along
    _expediente(session, 999)  # inventory-only: no artifact, no pack


def test_an_expediente_comes_with_its_listing_data(client: TestClient, seeded: None) -> None:
    response = client.get("/api/expedientes/999")

    assert response.status_code == 200
    expediente = response.json()["expediente"]
    assert expediente["seia_id"] == 999
    assert expediente["name"] == "Expediente 999"
    assert expediente["titular_name"] == "Titular SA"
    assert expediente["typology_name"] == "Centro de almacenamiento de datos"
    assert expediente["region_label"] == "RM"
    assert expediente["listing_status"] == "En Calificación"
    assert Decimal(str(expediente["investment_usd"])) == Decimal(123000000)
    assert expediente["filed_on"] == "2020-01-01"
    assert expediente["qualified_on"] is None
    assert (expediente["location_quality"], round(float(str(expediente["lon"])), 4)) == ("surveyed", LON)


def test_an_inventory_only_expediente_has_no_pack_and_says_so(client: TestClient, seeded: None) -> None:
    # Not mined: pack is null — the honest empty state, never invented history.
    assert client.get("/api/expedientes/999").json()["pack"] is None


def test_a_mined_expediente_comes_with_its_real_pack(client: TestClient, seeded: None) -> None:
    response = client.get(f"/api/expedientes/{MINED}")

    assert response.status_code == 200
    pack = response.json()["pack"]
    assert pack is not None
    assert pack["id"] == str(MINED)
    # The real artifact: 116 actuaciones, two ICSARA rounds and the RCA.
    assert len(pack["actuaciones"]) == 116
    assert pack["hitos"]["icsara_1"] == 40
    assert pack["hitos"]["icsara_2"] == 89
    assert pack["hitos"]["rca"] == 113
    rows = {a["row"]: a for a in pack["actuaciones"]}
    assert rows[2]["date"] == "2024-04-11"  # presentación
    assert rows[113]["date"] == "2025-04-30"  # RCA


def test_a_placeholder_point_is_not_given_as_a_location(client: TestClient, session: Session) -> None:
    _expediente(session, 998, quality="placeholder")

    expediente = client.get("/api/expedientes/998").json()["expediente"]
    assert (expediente["location_quality"], expediente["lon"], expediente["lat"]) == (
        "placeholder",
        None,
        None,
    )


def test_a_missing_expediente_is_404(client: TestClient, seeded: None) -> None:
    assert client.get("/api/expedientes/123456789").status_code == 404


@pytest.mark.parametrize("seia_id", ["0", "99999999999999999999", "abc"])
def test_an_impossible_expediente_id_is_422(client: TestClient, seia_id: str) -> None:
    assert client.get(f"/api/expedientes/{seia_id}").status_code == 422


def _proceeding_with_document(session: Session, expediente: Expediente) -> None:
    dtype = DocumentType(slug="resolucion", name="Resolución", category="decision")
    session.add(dtype)
    session.flush()
    late = Proceeding(expediente_id=expediente.id, source_ref="R-2", kind="reposicion", filed_on=date(2021, 5, 1))
    undated = Proceeding(expediente_id=expediente.id, source_ref="R-3", kind="casacion")
    early = Proceeding(expediente_id=expediente.id, source_ref="R-1", kind="reposicion", filed_on=date(2020, 3, 1))
    session.add_all([late, undated, early])
    session.flush()
    document = Document(
        expediente_id=expediente.id,
        source_ref="recursos/1/1",
        document_type_id=dtype.id,
        official_number="Res. Ex. 12",
        generated_at=datetime(2020, 6, 1, 12, tzinfo=UTC),
    )
    session.add(document)
    session.flush()
    session.add(DocumentFile(document_id=document.id, storage="seia-url", path="https://seia.test/doc/1"))
    session.add(ProceedingDocument(proceeding_id=early.id, document_id=document.id, role="ruling"))
    session.flush()


def test_records_list_proceedings_and_documents_oldest_first_with_urls(client: TestClient, session: Session) -> None:
    _proceeding_with_document(session, _expediente(session, 997))

    records = client.get("/api/expedientes/997").json()["records"]

    assert [(r["date"], r["kind"], r["title"], r["url"]) for r in records] == [
        ("2020-03-01", "reposicion", "R-1", None),
        ("2020-06-01", "Resolución", "Res. Ex. 12", "https://seia.test/doc/1"),
        ("2021-05-01", "reposicion", "R-2", None),
        (None, "casacion", "R-3", None),
    ]


def test_an_expediente_without_proceedings_has_no_records(client: TestClient, seeded: None) -> None:
    assert client.get("/api/expedientes/999").json()["records"] == []


def test_a_mined_expediente_still_carries_its_records(client: TestClient, session: Session) -> None:
    _proceeding_with_document(session, _expediente(session, MINED))

    body = client.get(f"/api/expedientes/{MINED}").json()

    assert body["pack"] is not None
    assert len(body["records"]) == 4


def _fetch_rows(session: Session, seia_id: int) -> int:
    stmt = select(func.count()).select_from(ExpedienteFetch).where(col(ExpedienteFetch.seia_id) == seia_id)
    return session.scalar(stmt) or 0


def test_an_expediente_with_no_data_queues_one_fetch(client: TestClient, session: Session, seeded: None) -> None:
    first = client.get("/api/expedientes/999").json()["fetch"]
    second = client.get("/api/expedientes/999").json()["fetch"]

    assert first == {"status": "pending", "documents_total": None, "documents_done": 0, "error": None}
    assert second == first
    assert _fetch_rows(session, 999) == 1


def test_an_expediente_with_records_queues_nothing(client: TestClient, session: Session) -> None:
    _proceeding_with_document(session, _expediente(session, 997))

    assert client.get("/api/expedientes/997").json()["fetch"] is None
    assert _fetch_rows(session, 997) == 0


def test_a_mined_expediente_queues_nothing(client: TestClient, session: Session, seeded: None) -> None:
    assert client.get(f"/api/expedientes/{MINED}").json()["fetch"] is None


def test_a_full_queue_does_not_enqueue(client: TestClient, session: Session, seeded: None) -> None:
    repo = ExpedienteFetchRepository(session)
    for n in range(50):
        repo.request(5_000_000 + n)

    assert client.get("/api/expedientes/999").json()["fetch"] is None
    assert _fetch_rows(session, 999) == 0


def test_an_existing_fetch_is_reported_even_when_the_queue_is_full(
    client: TestClient, session: Session, seeded: None
) -> None:
    repo = ExpedienteFetchRepository(session)
    repo.finish(repo.request(999).id, "failed", "boom")
    for n in range(50):
        repo.request(5_000_000 + n)

    fetch = client.get("/api/expedientes/999").json()["fetch"]

    assert (fetch["status"], fetch["error"]) == ("failed", "boom")


def test_retrying_a_failed_fetch_queues_it_again(client: TestClient, session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    repo.finish(repo.request(999).id, "failed", "boom")

    response = client.post("/api/expedientes/999/fetch")

    assert response.status_code == 200
    assert response.json() == {"status": "pending", "documents_total": None, "documents_done": 0, "error": None}


def test_retrying_with_no_fetch_is_404(client: TestClient) -> None:
    assert client.post("/api/expedientes/999/fetch").status_code == 404


def _age_fetch(session: Session, seia_id: int, age: timedelta) -> None:
    """Pretend the fetch was requested ``age`` ago."""
    session.execute(
        update(ExpedienteFetch)
        .where(col(ExpedienteFetch.seia_id) == seia_id)
        .values(requested_at=datetime.now(UTC) - age)
    )


def test_a_pending_fetch_nobody_picked_up_reports_stalled(client: TestClient, session: Session, seeded: None) -> None:
    ExpedienteFetchRepository(session).request(999)
    _age_fetch(session, 999, timedelta(minutes=6))

    assert client.get("/api/expedientes/999").json()["fetch"]["status"] == "stalled"
    # Only a reported status: the row is still pending.
    row = ExpedienteFetchRepository(session).get(999)
    assert row is not None
    assert row.status == "pending"


def test_a_fresh_pending_fetch_stays_pending(client: TestClient, session: Session, seeded: None) -> None:
    ExpedienteFetchRepository(session).request(999)
    _age_fetch(session, 999, timedelta(minutes=4))

    assert client.get("/api/expedientes/999").json()["fetch"]["status"] == "pending"


def test_a_running_fetch_is_never_stalled(client: TestClient, session: Session, seeded: None) -> None:
    repo = ExpedienteFetchRepository(session)
    repo.request(999)
    repo.claim_next()
    _age_fetch(session, 999, timedelta(hours=2))

    assert client.get("/api/expedientes/999").json()["fetch"]["status"] == "running"


def test_retrying_an_old_failed_fetch_starts_a_fresh_wait(client: TestClient, session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    repo.finish(repo.request(999).id, "failed", "boom")
    _age_fetch(session, 999, timedelta(hours=2))

    assert client.post("/api/expedientes/999/fetch").json()["status"] == "pending"


def test_a_fetch_queued_behind_a_running_one_is_not_stalled(
    client: TestClient, session: Session, seeded: None
) -> None:
    """The worker takes one expediente at a time: a backlog behind a live download is waiting, not stalled."""
    repo = ExpedienteFetchRepository(session)
    repo.request(1)
    repo.claim_next()
    repo.request(999)
    _age_fetch(session, 999, timedelta(minutes=6))

    assert client.get("/api/expedientes/999").json()["fetch"]["status"] == "pending"


def test_a_fetch_queued_behind_a_recent_finish_is_not_stalled(
    client: TestClient, session: Session, seeded: None
) -> None:
    """Between two expedientes nothing runs, but a fetch that finished moments ago shows the worker is alive."""
    repo = ExpedienteFetchRepository(session)
    repo.request(1)
    claimed = repo.claim_next()
    assert claimed is not None
    repo.finish(claimed.id, "done")
    repo.request(999)
    _age_fetch(session, 999, timedelta(minutes=6))

    assert client.get("/api/expedientes/999").json()["fetch"]["status"] == "pending"
