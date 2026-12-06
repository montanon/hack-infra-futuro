"""Acceptance tests for deterministic project matching and the inventory loader (HIF-37, task project-matching)."""

import csv
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from hif_db.models import Expediente
from hif_similares import weights
from hif_similares.matching import (
    Subject,
    UnknownProjectError,
    find_similars,
    score_candidate,
    subject_from_expediente,
    subject_from_query,
)

CSV_HEADER = "OBJECTID,ID_EXPEDIENTE,NOMBRE_PROYECTO,FORMA_PRESENTACION,LETRA_TIPOLOGIA,REGION,TITULAR,ESTADO_EVALUACION,FECHA_PRESENTACION,X,Y,COMUNAS,USUARIO,MODIFICADO,FECHA_MODIFICACION,NUEVO_X,NUEVO_Y,FECHA_CALIFICACION,INVERSION_US,URL_EXPEDIENTE,NOMBRE_TIPOLOGIA,ID_DOC_EIA_DIA,ID_ESTADO,ID_LISTA_TIPOLOGIA,ID_TIPOLOGIA,WORK_ID,VIA_EVALUACION,LON,LAT,FECHA_PRESENTACION_ISO,FECHA_CALIFICACION_ISO,FECHA_MODIFICACION_ISO"


def _seed_csv(tmp_path: Path, ids: tuple[str, ...], calificacion_iso: str = "2023-05-04") -> Path:
    """A synthetic inventory CSV: no titular, no usuario, no real names."""
    columns = CSV_HEADER.split(",")
    rows: list[dict[str, str]] = []
    for n, expediente_id in enumerate(ids, start=1):
        row = dict.fromkeys(columns, "")
        row.update(
            {
                "OBJECTID": str(n),
                "ID_EXPEDIENTE": expediente_id,
                "NOMBRE_PROYECTO": f"Proyecto Sintético {n}",
                "LETRA_TIPOLOGIA": "x.1",
                "REGION": "XIII",
                "COMUNAS": "Pudahuel",
                "ESTADO_EVALUACION": "Aprobado",
                "VIA_EVALUACION": "DIA",
                "LON": "-70.66",
                "LAT": "-33.44",
                "TITULAR": "Titular Falso SpA con Nombre de Persona",
                "USUARIO": "Persona.Falsa",
                "FECHA_PRESENTACION_ISO": "2020-08-18",
                "FECHA_CALIFICACION_ISO": calificacion_iso,
                "FECHA_CALIFICACION": "-2208988800000" if calificacion_iso == "1900-01-01" else "1683158400000",
                "INVERSION_US": "1000000.0",
                "URL_EXPEDIENTE": f"https://example.invalid/{expediente_id}",
            }
        )
        rows.append(row)
    csv_path = tmp_path / "projects.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return csv_path


def _subject(
    *,
    letra_tipologia: str | None = "x.1",
    via: str | None = "DIA",
    comuna: str | None = "Pudahuel",
    region: str | None = "XIII",
    estado: str | None = "Aprobado",
    fecha_presentacion: date | None = date(2023, 1, 15),
    inversion_us: Decimal | None = Decimal(1000000),
    lon: float | None = -70.66,
    lat: float | None = -33.44,
    id_expediente: str | None = None,
) -> Subject:
    """A subject mirroring the ``make_project`` defaults."""
    return Subject(
        letra_tipologia=letra_tipologia,
        via=via,
        comuna=comuna,
        region=region,
        estado=estado,
        fecha_presentacion=fecha_presentacion,
        inversion_us=inversion_us,
        lon=lon,
        lat=lat,
        id_expediente=id_expediente,
    )


def test_the_weight_table_sums_to_one_hundred() -> None:
    exact = (
        weights.TIPOLOGY_EXACT
        + weights.SAME_COMUNA
        + weights.SAME_INSTRUMENT
        + weights.SAME_STATUS
        + weights.YEAR_CLOSE
        + weights.COST_CLOSE
    )
    assert exact == weights.MAX_SCORE == 100


def test_the_same_typology_in_the_same_comuna_scores_highest(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject = _subject()
    twin = make_project()
    distant = make_project(
        region="II",
        comunas="Taltal",
        letra_tipologia="x.2",
        via="EIA",
        estado="Rechazado",
        fecha_presentacion=date(2015, 1, 1),
        inversion_us=Decimal(900000000),
    )
    twin_score = score_candidate(subject, twin)
    assert twin_score.score == weights.MAX_SCORE
    assert twin_score.score > score_candidate(subject, distant).score
    assert any("tipolog" in reason for reason in twin_score.reasons)


def test_candidates_degrade_from_comuna_to_region_to_the_letter_and_record_the_stage(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_a = make_project(letra_tipologia="a.1", comunas="Pudahuel")
    for _ in range(3):
        make_project(letra_tipologia="a.1", comunas="Pudahuel")
    similars_a, coverage_a = find_similars(session, subject_from_expediente(session, str(subject_a.seia_id)))
    assert len(similars_a) == 3
    assert coverage_a.stage == 1
    assert coverage_a.widened == ()

    subject_b = make_project(letra_tipologia="b.1", comunas="Maipú")
    for _ in range(3):
        make_project(letra_tipologia="b.1", comunas="Cerrillos")
    similars_b, coverage_b = find_similars(session, subject_from_expediente(session, str(subject_b.seia_id)))
    assert len(similars_b) == 3
    assert coverage_b.stage == 2
    assert "comuna" in coverage_b.widened

    subject_c = make_project(letra_tipologia="c.9", comunas="Pudahuel")
    for _ in range(3):
        make_project(letra_tipologia="c.2", region="II", comunas="Taltal")
    similars_c, coverage_c = find_similars(session, subject_from_expediente(session, str(subject_c.seia_id)))
    assert len(similars_c) == 3
    assert coverage_c.stage == 4
    assert "region" in coverage_c.widened


def test_the_subject_is_never_its_own_similar(session: Session, make_project: Callable[..., Expediente]) -> None:
    subject_row = make_project(letra_tipologia="d.1")
    for _ in range(3):
        make_project(letra_tipologia="d.1")
    similars, _coverage = find_similars(session, subject_from_expediente(session, str(subject_row.seia_id)))
    assert str(subject_row.seia_id) not in {s.id_expediente for s in similars}


def test_ties_break_by_year_then_by_id(session: Session, make_project: Callable[..., Expediente]) -> None:
    subject_row = make_project(letra_tipologia="e.1", fecha_presentacion=date(2020, 6, 1))
    near_hi = make_project(id_expediente="9000000099", letra_tipologia="e.1", fecha_presentacion=date(2019, 6, 1))
    near_lo = make_project(id_expediente="9000000002", letra_tipologia="e.1", fecha_presentacion=date(2019, 6, 1))
    far = make_project(letra_tipologia="e.1", fecha_presentacion=date(2018, 6, 1))
    similars, _coverage = find_similars(session, subject_from_expediente(session, str(subject_row.seia_id)))
    assert [s.id_expediente for s in similars] == [str(near_lo.seia_id), str(near_hi.seia_id), str(far.seia_id)]


def test_an_unknown_project_id_raises_unknown_project_error(session: Session) -> None:
    with pytest.raises(UnknownProjectError, match="2147933035"):
        subject_from_expediente(session, "2147933035")


def test_a_subject_with_no_comparable_project_comes_back_empty_with_a_reason(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project(letra_tipologia="zz.9", via="EIA", comunas="Taltal", region="II")
    similars, coverage = find_similars(session, subject_from_expediente(session, str(subject_row.seia_id)))
    assert similars == ()
    assert coverage.note == "ningún proyecto comparable en el inventario"


def test_a_query_subject_matches_without_any_expediente_row(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject = subject_from_query(lon=-70.66, lat=-33.44, letra_tipologia="x.1", comuna="Pudahuel")
    for _ in range(3):
        make_project(letra_tipologia="x.1", comunas="Pudahuel")
    similars, _coverage = find_similars(session, subject)
    assert len(similars) == 3
    assert subject.id_expediente is None


def test_a_query_scores_near_candidates_above_far_ones(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-170: the flat-35 bug — before the fix every query candidate scores only TIPOLOGY_EXACT."""
    subject = subject_from_query(lon=-70.0, lat=-30.0, letra_tipologia="c.1")
    near = make_project(letra_tipologia="c.1", lon=-70.02, lat=-30.0)  # ~2 km
    mid = make_project(letra_tipologia="c.1", lon=-70.3, lat=-30.0)  # ~29 km
    far = make_project(letra_tipologia="c.1", lon=-70.66, lat=-33.44)  # hundreds of km
    near_score = score_candidate(subject, near)
    mid_score = score_candidate(subject, mid)
    far_score = score_candidate(subject, far)
    assert near_score.score > mid_score.score > far_score.score
    assert far_score.score == weights.TIPOLOGY_EXACT
    assert any("10 km" in reason for reason in near_score.reasons)
    assert any("50 km" in reason for reason in mid_score.reasons)


def test_the_distance_bands_edges(session: Session, make_project: Callable[..., Expediente]) -> None:
    """A candidate past the near band but inside the mid band scores the mid weight, not the near one."""
    subject = subject_from_query(lon=-70.0, lat=-30.0, letra_tipologia="c.1")
    in_near = make_project(letra_tipologia="c.1", lon=-70.05, lat=-30.0)  # ~5 km
    in_mid = make_project(letra_tipologia="c.1", lon=-70.4, lat=-30.0)  # ~39 km
    assert score_candidate(subject, in_near).score == weights.TIPOLOGY_EXACT + weights.PROXIMITY_NEAR
    assert score_candidate(subject, in_mid).score == weights.TIPOLOGY_EXACT + weights.PROXIMITY_MID


def test_tied_query_scores_break_by_distance_before_id(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-170: before the fix a tie fell to id_expediente ascending — the oldest nationwide, never the nearest."""
    subject = subject_from_query(lon=-70.0, lat=-30.0, letra_tipologia="c.1")
    nearer = make_project(id_expediente="9000000050", letra_tipologia="c.1", lon=-70.02, lat=-30.0)  # ~2 km
    farther = make_project(id_expediente="9000000040", letra_tipologia="c.1", lon=-70.08, lat=-30.0)  # ~8 km
    similars, _coverage = find_similars(session, subject)
    assert nearer.seia_id != farther.seia_id
    assert [s.id_expediente for s in similars] == ["9000000050", "9000000040"]


def test_a_query_in_a_dense_area_returns_the_nearest_candidates_first(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-170 acceptance: a query in a solar-dense area (Iquique-ish) ranks by closeness, not by id."""
    subject = subject_from_query(lon=-69.5, lat=-20.2, letra_tipologia="c.3")
    make_project(id_expediente="9000000001", letra_tipologia="c.3", lon=-70.66, lat=-33.44)  # far, lowest id
    make_project(id_expediente="9000000002", letra_tipologia="c.3", lon=-72.0, lat=-37.0)  # farther
    make_project(id_expediente="9000000084", letra_tipologia="c.3", lon=-69.9, lat=-20.2)  # ~42 km
    make_project(id_expediente="9000000083", letra_tipologia="c.3", lon=-69.56, lat=-20.2)  # ~6 km
    make_project(id_expediente="9000000082", letra_tipologia="c.3", lon=-69.52, lat=-20.2)  # ~2 km
    similars, coverage = find_similars(session, subject, limit=5)
    assert [s.id_expediente for s in similars] == [
        "9000000082",
        "9000000083",
        "9000000084",
        "9000000001",
        "9000000002",
    ]
    scores = [s.score for s in similars]
    assert scores == sorted(scores, reverse=True)
    assert len(set(scores)) > 1  # not the flat 35 of the bug
    assert coverage.considered == 5


def test_an_expediente_subject_never_scores_the_distance_bands(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-170 review: bands are for query subjects only. An expediente subject keeps the textual
    geography it always had — a different comuna 5 km away scores the region at most, never proximity."""
    subject_row = make_project(letra_tipologia="e.1", comunas="Pudahuel", lon=-70.0, lat=-30.0)
    same_region = make_project(
        letra_tipologia="e.1",
        comunas="Lampa",
        via="EIA",
        estado="Rechazado",
        fecha_presentacion=date(2015, 1, 1),
        inversion_us=Decimal(900000000),
        lon=-70.05,
        lat=-30.0,
    )  # ~5 km away, another comuna, same region
    other_region = make_project(
        letra_tipologia="e.1",
        comunas="Taltal",
        region="II",
        via="EIA",
        estado="Rechazado",
        fecha_presentacion=date(2015, 1, 1),
        inversion_us=Decimal(900000000),
        lon=-70.05,
        lat=-30.0,
    )  # ~5 km away, another comuna and another region
    subject = subject_from_expediente(session, str(subject_row.seia_id))
    near_scored = score_candidate(subject, same_region)
    assert near_scored.score == weights.TIPOLOGY_EXACT + weights.SAME_REGION
    assert "misma región" in near_scored.reasons
    far_scored = score_candidate(subject, other_region)
    assert far_scored.score == weights.TIPOLOGY_EXACT
    for scored in (near_scored, far_scored):
        assert all("km" not in reason for reason in scored.reasons)


def test_a_query_coverage_never_claims_geography_the_subject_lacks(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-170: widened must not list comuna/region as relaxed when the query never had them."""
    subject = subject_from_query(lon=-70.0, lat=-30.0, letra_tipologia="c.1")
    for _ in range(3):
        make_project(letra_tipologia="c.1", lon=-70.02, lat=-30.0)
    _similars, coverage = find_similars(session, subject)
    assert "comuna" not in coverage.widened
    assert "region" not in coverage.widened
    assert "distancia" in coverage.note


def test_missing_dimensions_score_zero_not_a_crash(session: Session, make_project: Callable[..., Expediente]) -> None:
    subject = subject_from_query(lon=-70.66, lat=-33.44, letra_tipologia="x.1")
    candidate = make_project()
    scored = score_candidate(subject, candidate)
    # no via/year/cost points when the subject lacks them; comuna matches via the query arg
    assert scored.score == weights.TIPOLOGY_EXACT + weights.SAME_COMUNA


def test_the_loader_upserts_without_duplicating(session: Session, tmp_path: Path) -> None:
    from scripts.seia_projects_load import load_projects

    csv_path = _seed_csv(tmp_path, ("9000000011", "9000000012", "9000000013", "9000000014", "9000000015"))
    assert load_projects(session, csv_path) == 5
    assert load_projects(session, csv_path) == 5
    assert len(session.scalars(select(Expediente)).all()) == 5


def test_the_qualification_sentinel_loads_as_null(session: Session, tmp_path: Path) -> None:
    from scripts.seia_projects_load import load_projects

    csv_path = _seed_csv(tmp_path, ("9000000021",), calificacion_iso="1900-01-01")
    load_projects(session, csv_path)
    row = session.scalars(select(Expediente)).one()
    assert row.qualified_on is None


def test_the_loader_never_stores_a_titular(session: Session, tmp_path: Path) -> None:
    """The kernel can carry a titular (ADR-0020); the similares inventory load never writes it."""
    from scripts.seia_projects_load import load_projects

    csv_path = _seed_csv(tmp_path, ("9000000031",))
    load_projects(session, csv_path)
    row = session.scalars(select(Expediente)).one()
    assert row.titular_name is None
    assert row.titular_id is None
