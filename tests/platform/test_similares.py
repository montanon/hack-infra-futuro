"""The similar-projects report endpoint (HIF-46).

Two kinds of tests live here:

- Green today: validation at the edge, the empty report, the services layer against a fake
  ``similar_projects``, and the schema conversion against hand-built contract objects.
- Red while the service is a stub (expected): the DB-backed acceptance tests at the bottom.
  They assert the frozen contract end to end and go green at integration time, unchanged.
"""

import itertools
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Expediente as SeiaProject
from hif_similares.actors import EmisorKind
from hif_similares.expediente import (
    Actuacion,
    Expediente,
    ExpedienteCoverage,
    Hito,
    Problem,
    ProblemsCoverage,
)
from hif_similares.matching import ScoredSimilar, Subject
from hif_similares.predict import CitedNumber, Prediction
from hif_similares.service import ResultCoverage, Similar, SimilaresResult
from hif_similares.themes import Theme
from hif_similares.unify import CatalogEntry, Citation, UnifiedHito
from platform_api.api.schemas import SimilaresResultOut
from platform_api.services import similares as similares_service

QUERY = {"lon": "-70.66", "lat": "-33.44", "letra_tipologia": "x.1", "comuna": "Pudahuel"}


@dataclass(frozen=True)
class OutcomePrevalence:
    """Stand-in for the corrected contract's hif_similares.predict.OutcomePrevalence (HIF-37).

    The in-branch stub still annotates outcome_prevalence as plain pairs; the schema validates
    by attributes, so this stand-in serializes exactly like the real dataclass will.
    """

    label: str
    fraction: float
    citations: tuple[str, ...]


def _actuacion(row: int, doc_type: str, day: date | None, hito: Hito | None) -> Actuacion:
    return Actuacion(
        row=row,
        doc_type=doc_type,
        date=day,
        folio=None,
        numero_oficial=None,
        emisor_kind=EmisorKind.SEA,
        agency="Servicio de Evaluación Ambiental",
        hito=hito,
    )


def _contract_result() -> SimilaresResult:
    """A complete SimilaresResult built from the frozen dataclasses, 2161802015-shaped."""
    actuaciones = (
        _actuacion(1, "Presentación", date(2024, 4, 11), Hito.PRESENTACION),
        _actuacion(2, "ICSARA", date(2024, 5, 24), Hito.ICSARA_1),
        _actuacion(3, "RCA", date(2024, 12, 20), Hito.RCA),
    )
    problems = (
        Problem(
            id="P1",
            round=1,
            actuacion_row=2,
            theme=Theme.PAS,
            kind="permiso faltante",
            detectable=True,
            evidence_refs=("ev-1",),
            outcome="subsanado",
            summary="Síntesis sintética del problema",
            agency="DGA",
        ),
    )
    expediente = Expediente(
        id="2161802015",
        source="synthetic",
        captured="2026-12-05",
        actuaciones=actuaciones,
        hitos={Hito.PRESENTACION: 1, Hito.ICSARA_1: 2, Hito.RCA: 3},
        problems=problems,
        coverage=ExpedienteCoverage(rows=3, rows_with_date=3, senders_unclassified=0, level="full", missing=()),
        problems_coverage=ProblemsCoverage(mined_rows=(2,), not_mined_rows=(), level="full", note="todo minado"),
    )
    citation = Citation(expediente="2161802015", actuacion_row=2, problem_id="P1")
    entry = CatalogEntry(theme=Theme.PAS, kind="permiso faltante", n_expedientes=1, n_problems=1, citations=(citation,))
    return SimilaresResult(
        similars=(
            Similar(
                scored=ScoredSimilar(
                    id_expediente="2161802015", score=42, reasons=("misma comuna", "misma tipología exacta")
                ),
                expediente=expediente,
                expediente_coverage="full",
                estado="Aprobado",
                lon=-70.7,
                lat=-33.5,
            ),
            Similar(
                scored=ScoredSimilar(id_expediente="9999999999", score=7, reasons=("misma región",)),
                expediente=None,
                expediente_coverage="sin_expediente",
                estado="No calificado",
                lon=-71.1,
                lat=-34.2,
            ),
        ),
        timeline=(
            UnifiedHito(
                hito=Hito.ICSARA_1,
                n=1,
                dates=(("2161802015", date(2024, 5, 24)),),
                mediana_dias_desde_presentacion=43,
                nota="días calendario desde presentación",
            ),
        ),
        catalog=(entry,),
        prediction=Prediction(
            dias_hasta_rca=CitedNumber(value=253.0, citations=(citation, citation)),
            icsara_rounds=CitedNumber(value=2.0, citations=(citation, citation)),
            problemas_esperados=(entry,),
            outcome_prevalence=(OutcomePrevalence(label="approved", fraction=1.0, citations=("2161802015",)),),  # type: ignore[arg-type]  # in-branch stub still annotates pairs
            note="estimación con dos expedientes",
        ),
        coverage=ResultCoverage(
            stage=1,
            widened=(),
            considered=2,
            sin_expediente=("9999999999",),
            sin_problemas=(),
            nota="cobertura sintética",
        ),
    )


# ── Validation at the edge (green today) ──────────────────────────────────────


def test_missing_lon_is_rejected(client: TestClient) -> None:
    params = {k: v for k, v in QUERY.items() if k != "lon"}
    assert client.get("/api/similares", params=params).status_code == 422


def test_a_non_numeric_lat_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"lat": "abc"}).status_code == 422


def test_an_empty_tipologia_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"letra_tipologia": ""}).status_code == 422


def test_a_lat_out_of_range_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"lat": "91"}).status_code == 422


def test_a_non_positive_inversion_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"inversion_us": "0"}).status_code == 422


# ── The empty report (green today and at integration: an empty inventory) ──────


def test_no_similares_is_a_200_with_an_empty_result_and_a_coverage_note(client: TestClient) -> None:
    response = client.get("/api/similares", params=QUERY)
    assert response.status_code == 200
    body = response.json()
    assert body["similars"] == []
    assert body["timeline"] == []
    assert body["catalog"] == []
    assert body["prediction"]["dias_hasta_rca"] is None
    assert body["prediction"]["icsara_rounds"] is None
    coverage = body["coverage"]
    for key in ("stage", "widened", "considered", "sin_expediente", "sin_problemas", "nota"):
        assert key in coverage


# ── Services layer against a fake similar_projects (green today) ──────────────


def test_the_service_builds_the_query_subject_and_passes_the_result_through(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, Any] = {}
    expected = _contract_result()

    def fake_similar_projects(s: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
        captured["session"] = s
        captured["subject"] = subject
        return expected

    monkeypatch.setattr(similares_service, "similar_projects", fake_similar_projects)
    result = similares_service.similares_report(
        session,
        lon=-70.66,
        lat=-33.44,
        letra_tipologia="x.1",
        comuna="Pudahuel",
        region="XIII",
        via="DIA",
        inversion_us=Decimal("1000000.0"),
    )
    assert result is expected
    subject = captured["subject"]
    assert isinstance(subject, Subject)
    assert (subject.lon, subject.lat) == (-70.66, -33.44)
    assert subject.letra_tipologia == "x.1"
    assert subject.comuna == "Pudahuel"
    assert subject.region == "XIII"
    assert subject.via == "DIA"
    assert subject.inversion_us == Decimal("1000000.0")
    assert subject.id_expediente is None


def test_the_service_omits_unset_optional_fields(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_similar_projects(s: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
        captured["subject"] = subject
        return _contract_result()

    monkeypatch.setattr(similares_service, "similar_projects", fake_similar_projects)
    similares_service.similares_report(session, lon=-70.66, lat=-33.44, letra_tipologia="x.1")
    subject = captured["subject"]
    # No comuna covers the point in an empty territory layer: geography stays unset.
    assert subject.comuna is None
    assert subject.region is None
    assert subject.via is None
    assert subject.inversion_us is None


def _square_around(lon: float, lat: float, half: float = 0.5) -> str:
    """A square MULTIPOLYGON centred on (lon, lat), as EWKT (GeoAlchemy2 accepts it for a geometry column)."""
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return f"SRID=4326;MULTIPOLYGON((({w} {s},{e} {s},{e} {n},{w} {n},{w} {s})))"


def _capture_subject(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    def fake_similar_projects(s: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
        captured["subject"] = subject
        return _contract_result()

    monkeypatch.setattr(similares_service, "similar_projects", fake_similar_projects)
    return captured


def test_the_service_resolves_the_points_comuna_and_region_when_the_caller_omits_them(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HIF-170: a double-click query sends no comuna/region; the point is resolved against the
    comuna polygon layer so stages 1-2 can fire and the coverage is honest."""
    from hif_db.models import Comuna, Region

    session.add(Region(code=13, name="Metropolitana de Santiago", roman="RM"))
    session.flush()  # no ORM relationship orders the inserts: the region must exist first
    session.add(
        Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago", geom=_square_around(-70.66, -33.44))
    )
    session.flush()
    captured = _capture_subject(monkeypatch)
    similares_service.similares_report(session, lon=-70.66, lat=-33.44, letra_tipologia="x.1")
    subject = captured["subject"]
    assert subject.comuna == "Santiago"
    assert subject.region == "RM"


def test_the_service_leaves_geography_unset_when_no_comuna_covers_the_point(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A point outside every comuna outline (the sea, a border gap) is honestly unresolved."""
    from hif_db.models import Comuna, Region

    session.add(Region(code=13, name="Metropolitana de Santiago", roman="RM"))
    session.flush()  # no ORM relationship orders the inserts: the region must exist first
    session.add(
        Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago", geom=_square_around(-70.66, -33.44))
    )
    session.flush()
    captured = _capture_subject(monkeypatch)
    similares_service.similares_report(session, lon=-69.5, lat=-20.2, letra_tipologia="x.1")
    subject = captured["subject"]
    assert subject.comuna is None
    assert subject.region is None


# ── Schema conversion against the frozen contract (green today) ───────────────


def test_the_response_schema_mirrors_the_contract() -> None:
    body = SimilaresResultOut.model_validate(similares_service.to_payload(_contract_result())).model_dump(mode="json")

    full, without = body["similars"]
    assert full["id_expediente"] == "2161802015"
    assert full["score"] == 42
    assert full["reasons"] == ["misma comuna", "misma tipología exacta"]
    assert full["expediente_coverage"] == "full"
    assert full["estado"] == "Aprobado"
    assert without["expediente"] is None
    assert without["expediente_coverage"] == "sin_expediente"
    assert without["estado"] == "No calificado"
    # The map draws each similar where it is: coordinates ride the contract (HIF-150).
    assert (full["lon"], full["lat"]) == (-70.7, -33.5)
    assert (without["lon"], without["lat"]) == (-71.1, -34.2)

    expediente = full["expediente"]
    assert expediente["id"] == "2161802015"
    rows = [a["row"] for a in expediente["actuaciones"]]
    assert rows == sorted(rows)
    first = expediente["actuaciones"][0]
    assert first["date"] == "2024-04-11"  # ISO string
    assert first["hito"] == "presentacion"
    assert first["emisor_kind"] == "sea"
    assert expediente["hitos"] == {"presentacion": 1, "icsara_1": 2, "rca": 3}
    assert expediente["problems"][0]["theme"] == "pas"
    assert expediente["coverage"]["level"] == "full"
    assert expediente["problems_coverage"]["mined_rows"] == [2]

    hito = body["timeline"][0]
    assert hito["hito"] == "icsara_1"
    assert hito["n"] == 1
    assert hito["dates"] == [{"expediente": "2161802015", "date": "2024-05-24"}]
    assert hito["mediana_dias_desde_presentacion"] == 43

    entry = body["catalog"][0]
    assert entry["theme"] == "pas"
    assert entry["kind"] == "permiso faltante"
    assert entry["n_expedientes"] == 1
    assert entry["n_problems"] == 1
    assert entry["citations"] == [{"expediente": "2161802015", "actuacion_row": 2, "problem_id": "P1"}]

    prediction = body["prediction"]
    assert prediction["dias_hasta_rca"]["value"] == 253.0
    assert len(prediction["dias_hasta_rca"]["citations"]) == 2
    assert prediction["icsara_rounds"]["value"] == 2.0
    assert prediction["problemas_esperados"][0]["theme"] == "pas"
    assert prediction["outcome_prevalence"] == [{"label": "approved", "fraction": 1.0, "citations": ["2161802015"]}]

    coverage = body["coverage"]
    assert coverage["stage"] == 1
    assert coverage["considered"] == 2
    assert coverage["sin_expediente"] == ["9999999999"]
    assert coverage["sin_problemas"] == []


def test_the_endpoint_serializes_a_full_result(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_similar_projects(s: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
        del s, subject, limit
        return _contract_result()

    monkeypatch.setattr(similares_service, "similar_projects", fake_similar_projects)
    response = client.get("/api/similares", params=QUERY)
    assert response.status_code == 200
    body = response.json()
    assert [s["id_expediente"] for s in body["similars"]] == ["2161802015", "9999999999"]
    assert body["timeline"][0]["mediana_dias_desde_presentacion"] == 43
    assert body["coverage"]["sin_expediente"] == ["9999999999"]


# ── DB-backed acceptance tests: RED while the service is a stub ───────────────
# Each asserts the frozen contract end to end; they go green at integration time without
# changes. The fixtures mirror tests/similares/test_service.py: the three expedientes with
# committed artifacts (2143763121, 2152236746, 2161802015) as x.1 projects in Pudahuel.


def _corpus_rows(make_project: Callable[..., SeiaProject]) -> None:
    make_project(id_expediente="2143763121", letra_tipologia="x.1", comunas="Pudahuel")
    make_project(id_expediente="2152236746", letra_tipologia="x.1", comunas="Pudahuel")
    make_project(id_expediente="2161802015", letra_tipologia="x.1", comunas="Pudahuel")


def test_each_similar_carries_its_complete_ordered_expediente(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    _corpus_rows(make_project)
    body = client.get("/api/similares", params=QUERY).json()
    with_expediente = [s for s in body["similars"] if s["expediente"] is not None]
    assert len(with_expediente) == 3
    for similar in with_expediente:
        rows = [a["row"] for a in similar["expediente"]["actuaciones"]]
        assert all(first < second for first, second in itertools.pairwise(rows))
        assert similar["expediente_coverage"] == "full"


def test_the_unified_timeline_has_the_median_days_per_hito(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    _corpus_rows(make_project)
    body = client.get("/api/similares", params=QUERY).json()
    hitos = [entry["hito"] for entry in body["timeline"]]
    assert len(set(hitos)) == len(hitos)
    icsara = next(entry for entry in body["timeline"] if entry["hito"] == "icsara_1")
    assert icsara["n"] == 3
    # pinned from the real benchmark data: 43, 46 and 53 calendar days from presentación
    assert icsara["mediana_dias_desde_presentacion"] == 46


def test_the_problem_catalog_cites_every_source(client: TestClient, make_project: Callable[..., SeiaProject]) -> None:
    _corpus_rows(make_project)
    body = client.get("/api/similares", params=QUERY).json()
    assert body["catalog"]
    pairs = [(entry["theme"], entry["kind"]) for entry in body["catalog"]]
    assert len(set(pairs)) == len(pairs)
    for entry in body["catalog"]:
        assert len(entry["citations"]) >= 1
        for citation in entry["citations"]:
            # only 2161802015 (ST5) has mined problems
            assert citation["expediente"] == "2161802015"
            assert citation["actuacion_row"] >= 1
            assert citation["problem_id"]


def test_the_prediction_cites_at_least_two_expedientes_per_number(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    _corpus_rows(make_project)
    body = client.get("/api/similares", params=QUERY).json()
    assert body["prediction"]["dias_hasta_rca"] is not None
    assert len(body["prediction"]["dias_hasta_rca"]["citations"]) >= 2
    assert body["prediction"]["icsara_rounds"] is not None
    assert len(body["prediction"]["icsara_rounds"]["citations"]) >= 2


def test_coverage_lists_similars_whose_expediente_is_not_available(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    _corpus_rows(make_project)
    make_project(id_expediente="9999999999", letra_tipologia="x.1", comunas="Pudahuel")
    body = client.get("/api/similares", params=QUERY).json()
    assert body["coverage"]["sin_expediente"] == ["9999999999"]


def test_each_similar_in_the_response_carries_its_inventory_coordinates(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    make_project(id_expediente="2143763121", letra_tipologia="x.1", comunas="Pudahuel", lon=-70.7, lat=-33.5)
    make_project(id_expediente="2152236746", letra_tipologia="x.1", comunas="Pudahuel", lon=-71.1, lat=-34.2)
    body = client.get("/api/similares", params=QUERY).json()
    coords = {s["id_expediente"]: (s["lon"], s["lat"]) for s in body["similars"]}
    assert coords["2143763121"] == (-70.7, -33.5)
    assert coords["2152236746"] == (-71.1, -34.2)
