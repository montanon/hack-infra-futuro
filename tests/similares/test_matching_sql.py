"""SQL push-down, PostGIS distance and resolved-comuna tests for the similares matcher (HIF-197)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal

from sqlalchemy import event
from sqlalchemy.orm import Session

from hif_db.models import Comuna, ComunaAlias, Expediente, ExpedienteComuna, Region
from hif_similares import weights
from hif_similares.matching import (
    Subject,
    find_similars,
    score_candidate,
    subject_from_expediente,
    subject_from_query,
)


@contextmanager
def _capture_queries(session: Session) -> Iterator[tuple[list[str], list[int]]]:
    statements: list[str] = []
    loaded_ids: list[int] = []
    bind = session.get_bind()

    def _on_execute(
        _conn: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        statements.append(statement)

    def _on_load(target: Expediente, _context: object) -> None:
        if target.seia_id is not None:
            loaded_ids.append(target.seia_id)

    event.listen(bind, "before_cursor_execute", _on_execute)
    event.listen(Expediente, "load", _on_load)
    try:
        yield statements, loaded_ids
    finally:
        event.remove(bind, "before_cursor_execute", _on_execute)
        event.remove(Expediente, "load", _on_load)


def _seed_rm_comunas(session: Session) -> None:
    session.add(Region(code=13, name="Metropolitana de Santiago", roman="XIII"))
    session.flush()
    session.add_all(
        [
            Comuna(cut="13124", region_code=13, name="Pudahuel", name_key="pudahuel"),
            Comuna(cut="13119", region_code=13, name="Maipú", name_key="maipu"),
        ]
    )
    session.flush()


def test_find_similars_filters_typology_and_region_in_sql_without_loading_unrelated_rows(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project(letra_tipologia="b.1", region="XIII", comunas="Maipú")
    subject = subject_from_expediente(session, str(subject_row.seia_id))
    for _ in range(4):
        make_project(letra_tipologia="b.1", region="XIII", comunas="Cerrillos")
    for _ in range(20):
        make_project(letra_tipologia="z.9", region="II", comunas="Taltal")

    session.expunge_all()
    with _capture_queries(session) as (statements, loaded_ids):
        similars, coverage = find_similars(session, subject)

    assert len(similars) == 4
    assert coverage.stage == 2
    assert len(loaded_ids) == 4
    expediente_sql = [s.lower() for s in statements if "from expediente" in s.lower()]
    assert expediente_sql
    assert all("where" in s and "typology_letter" in s for s in expediente_sql)
    assert any("region_label" in s for s in expediente_sql)


def test_find_similars_uses_postgis_st_dwithin_and_st_x_st_y_for_distance_queries(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject = subject_from_query(lon=-69.5, lat=-20.2, letra_tipologia="c.3")
    for offset in (0.01, 0.02, 0.03, 0.05, 0.12, 0.25):
        make_project(letra_tipologia="c.3", lon=-69.5 - offset, lat=-20.2)
    for _ in range(10):
        make_project(letra_tipologia="c.3", lon=-70.66, lat=-33.44)
    for _ in range(12):
        make_project(letra_tipologia="z.9", lon=-69.51, lat=-20.2)

    session.expunge_all()
    with _capture_queries(session) as (statements, loaded_ids):
        similars, _coverage = find_similars(session, subject, limit=5)

    assert len(similars) == 5
    assert len(loaded_ids) == 6
    joined = "\n".join(statements).lower()
    assert "st_dwithin" in joined
    assert "st_x" in joined
    assert "st_y" in joined
    scores = [s.score for s in similars]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] == weights.TIPOLOGY_EXACT + weights.PROXIMITY_NEAR


def test_comuna_stage_matches_and_scores_resolved_expediente_comuna_rows(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    _seed_rm_comunas(session)
    pudahuel_ids: set[str] = set()
    for _ in range(3):
        row = make_project(letra_tipologia="a.1", region="XIII", comunas=None)
        session.add(ExpedienteComuna(expediente_id=row.id, comuna_cut="13124", basis="listed"))
        pudahuel_ids.add(str(row.seia_id))
    for _ in range(5):
        row = make_project(letra_tipologia="a.1", region="XIII", comunas=None)
        session.add(ExpedienteComuna(expediente_id=row.id, comuna_cut="13119", basis="listed"))
    session.flush()

    query_subject = subject_from_query(lon=-70.75, lat=-33.44, letra_tipologia="a.1", comuna="PUDAHUEL", region="XIII")
    session.expunge_all()
    with _capture_queries(session) as (_statements, loaded_ids):
        similars, coverage = find_similars(session, query_subject)

    assert coverage.stage == 1
    assert coverage.widened == ()
    assert {s.id_expediente for s in similars} == pudahuel_ids
    assert len(loaded_ids) == 3
    for similar in similars:
        assert "misma comuna" in similar.reasons
        assert similar.score == weights.TIPOLOGY_EXACT + weights.SAME_COMUNA

    subject_row = make_project(letra_tipologia="a.1", region="XIII", comunas=None)
    session.add(ExpedienteComuna(expediente_id=subject_row.id, comuna_cut="13124", basis="listed"))
    session.flush()
    exp_subject = subject_from_expediente(session, str(subject_row.seia_id))
    assert exp_subject.comuna == "Pudahuel"

    session.expunge_all()
    exp_similars, exp_coverage = find_similars(session, exp_subject)
    assert exp_coverage.stage == 1
    assert exp_coverage.widened == ()
    assert {s.id_expediente for s in exp_similars} == pudahuel_ids
    assert all("misma comuna" in s.reasons for s in exp_similars)


def test_comuna_stage_resolves_comuna_alias_and_scores_same_comuna_when_widened(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    _seed_rm_comunas(session)
    session.add(ComunaAlias(alias_key="maipu comuna", comuna_cut="13119"))
    session.flush()

    same = make_project(letra_tipologia="k.1", region="XIII", comunas=None)
    session.add(ExpedienteComuna(expediente_id=same.id, comuna_cut="13119", basis="listed"))
    for _ in range(3):
        other = make_project(letra_tipologia="k.1", region="XIII", comunas=None)
        session.add(ExpedienteComuna(expediente_id=other.id, comuna_cut="13124", basis="listed"))
    session.flush()

    subject = subject_from_query(lon=-70.75, lat=-33.51, letra_tipologia="k.1", comuna="Maipú Comuna", region="XIII")
    similars, coverage = find_similars(session, subject)

    assert coverage.stage == 2
    assert "comuna" in coverage.widened
    assert similars[0].id_expediente == str(same.seia_id)
    assert "misma comuna" in similars[0].reasons
    assert similars[0].score > similars[1].score


def test_score_candidate_computes_year_diff(make_project: Callable[..., Expediente]) -> None:
    subject = Subject(
        letra_tipologia="x.1",
        via="DIA",
        comuna="Pudahuel",
        region="XIII",
        estado="Aprobado",
        fecha_presentacion=date(2023, 1, 15),
        inversion_us=Decimal(1000000),
        lon=-70.66,
        lat=-33.44,
        id_expediente=None,
    )
    candidate = make_project(fecha_presentacion=date(2020, 6, 1))
    missing_date = make_project(fecha_presentacion=None)

    assert score_candidate(subject, candidate).year_diff == 3
    assert score_candidate(subject, missing_date).year_diff is None

    query_subject = subject_from_query(lon=-70.66, lat=-33.44, letra_tipologia="x.1")
    assert score_candidate(query_subject, candidate).year_diff is None


def test_subject_from_expediente_uses_sql_st_x_st_y_and_ignores_placeholder_points(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    surveyed = make_project(lon=-70.7, lat=-33.5, location_quality="surveyed")
    placeholder = make_project(lon=-71.0, lat=-33.0, location_quality="placeholder")

    with _capture_queries(session) as (statements, _loaded_ids):
        s_surveyed = subject_from_expediente(session, str(surveyed.seia_id))
        s_placeholder = subject_from_expediente(session, str(placeholder.seia_id))

    assert (s_surveyed.lon, s_surveyed.lat) == (-70.7, -33.5)
    assert (s_placeholder.lon, s_placeholder.lat) == (None, None)
    joined = "\n".join(statements).lower()
    assert "st_x" in joined
    assert "st_y" in joined
