"""Predictions from the inventory's dates and the downloaded indexes (HIF-239); pure, no database."""

from datetime import date

from hif_similares.matching import ScoredSimilar
from hif_similares.predict import SOURCE_DOCUMENTOS, SOURCE_INVENTARIO, outcome_label_es, predict
from hif_similares.service import Similar


def _similar(
    seia_id: str,
    *,
    filed: date | None = None,
    qualified: date | None = None,
    icsara: int | None = None,
) -> Similar:
    return Similar(
        scored=ScoredSimilar(id_expediente=seia_id, score=1, reasons=()),
        expediente=None,
        expediente_coverage="sin_expediente",
        estado="Aprobado",
        lon=None,
        lat=None,
        filed_on=filed,
        qualified_on=qualified,
        icsara_documents=icsara,
    )


def test_days_to_rca_is_the_median_of_the_inventory_dates() -> None:
    similars = (
        _similar("1", filed=date(2020, 1, 1), qualified=date(2020, 4, 10)),
        _similar("2", filed=date(2020, 1, 1), qualified=date(2020, 7, 19)),
        _similar("3", filed=date(2020, 1, 1), qualified=date(2021, 1, 1)),
    )
    cited = predict(similars).dias_hasta_rca
    assert cited is not None
    assert cited.value == 200.0
    assert cited.source == SOURCE_INVENTARIO
    assert [(c.expediente, c.source, c.actuacion_row) for c in cited.citations] == [
        ("1", SOURCE_INVENTARIO, None),
        ("2", SOURCE_INVENTARIO, None),
        ("3", SOURCE_INVENTARIO, None),
    ]


def test_days_to_rca_needs_two_similars_with_both_dates() -> None:
    similars = (
        _similar("1", filed=date(2020, 1, 1), qualified=date(2020, 4, 10)),
        _similar("2", filed=date(2020, 1, 1)),
        _similar("3", qualified=date(2020, 1, 1)),
    )
    prediction = predict(similars)
    assert prediction.dias_hasta_rca is None
    assert "días hasta la RCA" in prediction.note


def test_a_qualification_before_the_presentation_is_ignored() -> None:
    similars = (
        _similar("1", filed=date(2020, 1, 1), qualified=date(2019, 1, 1)),
        _similar("2", filed=date(2020, 1, 1), qualified=date(2020, 2, 1)),
    )
    assert predict(similars).dias_hasta_rca is None


def test_icsara_rounds_come_from_the_downloaded_documents() -> None:
    cited = predict((_similar("1", icsara=2), _similar("2", icsara=0), _similar("3", icsara=None))).icsara_rounds
    assert cited is not None
    assert cited.value == 1.0
    assert cited.source == SOURCE_DOCUMENTOS
    assert [c.expediente for c in cited.citations] == ["1", "2"]


def test_icsara_rounds_need_two_similars_with_a_known_count() -> None:
    assert predict((_similar("1", icsara=2), _similar("2"))).icsara_rounds is None


def test_outcome_labels_are_spanish_and_unknown_keys_pass_through() -> None:
    assert outcome_label_es("approved") == "Aprobado"
    assert outcome_label_es("rejected") == "Rechazado"
    assert outcome_label_es("other") == "other"
