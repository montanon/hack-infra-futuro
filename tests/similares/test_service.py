"""Acceptance tests for the similares service: unification and cited predictions (HIF-37, task unify-predict)."""

import itertools
from collections.abc import Callable

from sqlalchemy.orm import Session

from hif_db.models import Expediente
from hif_similares.expediente import Hito
from hif_similares.matching import subject_from_query
from hif_similares.service import similar_projects, similar_projects_for_expediente


def _corpus_rows(make_project: Callable[..., Expediente]) -> None:
    make_project(id_expediente="2143763121", letra_tipologia="x.1", comunas="Pudahuel")
    make_project(id_expediente="2152236746", letra_tipologia="x.1", comunas="Pudahuel")
    make_project(id_expediente="2161802015", letra_tipologia="x.1", comunas="Pudahuel")


def test_each_similar_carries_its_complete_ordered_expediente(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    _corpus_rows(make_project)
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    with_expediente = [s for s in result.similars if s.expediente is not None]
    assert len(with_expediente) == 3
    for similar in with_expediente:
        assert similar.expediente is not None
        rows = [a.row for a in similar.expediente.actuaciones]
        assert all(first < second for first, second in itertools.pairwise(rows))
        assert similar.expediente_coverage == "full"


def test_the_unified_timeline_has_one_row_per_hito_with_the_median_days_and_a_count(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    _corpus_rows(make_project)
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    hitos = [entry.hito for entry in result.timeline]
    assert hitos == sorted(hitos, key=list(Hito).index)
    assert len(set(hitos)) == len(hitos)
    icsara = next(entry for entry in result.timeline if entry.hito is Hito.ICSARA_1)
    assert icsara.n == 3
    # pinned from the real benchmark data: 43, 46 and 53 calendar days from presentación
    assert icsara.mediana_dias_desde_presentacion == 46
    assert "calendario" in icsara.nota or "calendar" in icsara.nota


def test_the_problem_catalog_groups_by_theme_and_kind_and_cites_every_source(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    _corpus_rows(make_project)
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    assert result.catalog
    pairs = [(entry.theme, entry.kind) for entry in result.catalog]
    assert len(set(pairs)) == len(pairs)
    for entry in result.catalog:
        assert len(entry.citations) >= 1
        for citation in entry.citations:
            # only 2161802015 (ST5) has mined problems
            assert citation.expediente == "2161802015"
            assert citation.actuacion_row >= 1
            assert citation.problem_id


def test_the_prediction_cites_at_least_two_expedientes_for_every_number(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    _corpus_rows(make_project)
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    assert result.prediction.dias_hasta_rca is not None
    assert len(result.prediction.dias_hasta_rca.citations) >= 2
    assert result.prediction.icsara_rounds is not None
    assert len(result.prediction.icsara_rounds.citations) >= 2


def test_a_prediction_with_one_citation_is_none_and_says_why(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    make_project(id_expediente="2161802015", letra_tipologia="x.1", comunas="Pudahuel")
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    assert len(result.similars) == 1
    assert result.prediction.dias_hasta_rca is None
    assert result.prediction.icsara_rounds is None
    assert result.prediction.note


def test_mined_problems_of_a_matched_candidate_without_a_pack_enter_the_catalog(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-148: a matched candidate with a committed, non-empty problems artifact (HIF-129)
    but no expediente pack stays ``sin_expediente`` for the timeline, yet its mined problems
    must reach the catalog and the prediction's cited problems."""
    subject_row = make_project()
    make_project(id_expediente="2152236746", letra_tipologia="x.1", comunas="Pudahuel")
    # 2152904629 (EDCSCL01): 43 mined problems committed, no expediente pack
    make_project(id_expediente="2152904629", letra_tipologia="x.1", comunas="Pudahuel")
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))

    similar = next(s for s in result.similars if s.scored.id_expediente == "2152904629")
    assert similar.expediente is None
    assert similar.expediente_coverage == "sin_expediente"
    assert "2152904629" in result.coverage.sin_expediente

    cited = {citation.expediente for entry in result.catalog for citation in entry.citations}
    assert "2152904629" in cited
    assert sum(entry.n_problems for entry in result.catalog) == 43
    predicted = {citation.expediente for entry in result.prediction.problemas_esperados for citation in entry.citations}
    assert "2152904629" in predicted


def test_a_full_expediente_with_unmined_icsara_rounds_contributes_nothing_and_says_why(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    """HIF-148 pin: EDCSCL11's committed problems artifact is a non-empty file with zero mined
    problems (level ``none``: its ICSARA PDFs were never fetched, ADR-0014). Its catalog
    contribution is correctly empty and ``coverage.sin_problemas`` says why."""
    subject_row = make_project()
    make_project(id_expediente="2152236746", letra_tipologia="x.1", comunas="Pudahuel")
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))

    similar = next(s for s in result.similars if s.scored.id_expediente == "2152236746")
    assert similar.expediente_coverage == "full"
    assert similar.expediente is not None
    assert similar.expediente.problems == ()
    assert result.catalog == ()
    assert result.coverage.sin_problemas == ("2152236746",)


def test_coverage_lists_the_similars_whose_expediente_is_not_available(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project()
    _corpus_rows(make_project)
    make_project(id_expediente="9999999999", letra_tipologia="x.1", comunas="Pudahuel")
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    assert result.coverage.sin_expediente == ("9999999999",)


def test_a_subject_with_no_similars_returns_an_empty_result_and_no_prediction(
    session: Session, make_project: Callable[..., Expediente]
) -> None:
    subject_row = make_project(letra_tipologia="zz.9", via="EIA", region="II", comunas="Taltal")
    result = similar_projects_for_expediente(session, str(subject_row.seia_id))
    assert result.similars == ()
    assert result.timeline == ()
    assert result.catalog == ()
    assert result.prediction.dias_hasta_rca is None


def test_the_service_accepts_a_query_subject(session: Session, make_project: Callable[..., Expediente]) -> None:
    _corpus_rows(make_project)
    subject = subject_from_query(lon=-70.66, lat=-33.44, letra_tipologia="x.1", comuna="Pudahuel")
    result = similar_projects(session, subject)
    assert len(result.similars) == 3
    assert result.prediction.dias_hasta_rca is not None
