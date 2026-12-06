from pathlib import Path

import pytest

from scripts.map_dataset.snifa import Enrichment, load_enrichment, parse_rca_year

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.parametrize(
    ("descripcion_corta", "expected_year"),
    [
        ("RCA 78-2003-VI", 2003),
        ("RCA 78-A-2003-XIII", 2003),
        ("NE 90-2000", None),
        ("", None),
    ],
)
def test_parse_rca_year(descripcion_corta: str, expected_year: int | None) -> None:
    assert parse_rca_year(descripcion_corta) == expected_year


def test_load_enrichment_picks_the_lowest_unidad_fiscalizable_id_deterministically() -> None:
    """Expediente 101 has two SNIFA rows (ids 5 and 2): the lower one must always win."""
    enrichment = load_enrichment(FIXTURES / "sample_uf_instrumentos.csv")

    assert enrichment[101].comuna == "Comuna Baja"


def test_load_enrichment_decodes_the_csv_as_iso_8859_1() -> None:
    enrichment = load_enrichment(FIXTURES / "sample_uf_instrumentos.csv")

    assert enrichment[102] == Enrichment(comuna="Comuna Sur", sector="Pesca y Acuicultura", year=2003)


def test_load_enrichment_leaves_the_year_unknown_when_the_rca_format_does_not_match() -> None:
    enrichment = load_enrichment(FIXTURES / "sample_uf_instrumentos.csv")

    assert enrichment[103].year is None
