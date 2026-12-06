"""Deterministic removal of repeated filing text. Every text here is synthetic, written for these tests."""

from platform_api.services.seia_evaluator.evaluation_contracts import FilingSection, RoundOneRequest
from platform_api.services.seia_evaluator.filing_dedupe import (
    DedupeCounts,
    InputSize,
    InputVariant,
    dedupe_filing,
    prepare_round_one_request,
)
from tests.platform.seia_evaluator_support import project

GENERATORS = "El proyecto contempla doce generadores de respaldo de 2.000 kW cada uno."
TANKS = "Cada generador tiene un estanque de combustible para ocho horas de autonomía."
WATER_ONE = "El consumo de agua de enfriamiento es de 15 m3 por día en la operación."
WATER_TWO = "El consumo de agua de enfriamiento es de 18 m3 por día en la operación."


def section(chapter: str, *pages: str, first_page: int = 1) -> FilingSection:
    return FilingSection(
        chapter=chapter, text="\n\n".join(f"[página {first_page + i}]\n{body}" for i, body in enumerate(pages))
    )


def texts(filing: list[FilingSection]) -> list[str]:
    return [s.text for s in dedupe_filing(filing)[0]]


def test_a_later_copy_of_a_line_becomes_a_marker_naming_where_it_first_appeared() -> None:
    first, later = texts([section("Capítulo 1", "Intro.", GENERATORS, first_page=33), section("Ficha", GENERATORS)])

    assert GENERATORS in first
    assert GENERATORS not in later
    assert "[repetido de Capítulo 1, p. 34]" in later


def test_consecutive_repeated_lines_collapse_into_one_marker() -> None:
    _, later = texts([section("Capítulo 1", f"{GENERATORS}\n{TANKS}"), section("Ficha", f"{GENERATORS}\n\n{TANKS}")])

    assert later == "[página 1]\n[repetido de Capítulo 1, p. 1]"


def test_a_figure_that_differs_between_chapters_is_kept_in_both() -> None:
    first, later = texts([section("Capítulo 1", WATER_ONE), section("Capítulo 4", WATER_TWO)])

    assert WATER_ONE in first
    assert WATER_TWO in later
    assert "repetido" not in later


def test_short_lines_are_never_replaced_on_their_own() -> None:
    _, later = texts([section("Capítulo 1", "Tabla 1-4\nSí"), section("Ficha", "Tabla 1-4\nSí")])

    assert later == "[página 1]\nTabla 1-4\nSí"


def test_a_repeated_short_line_inside_a_repeated_block_goes_with_it() -> None:
    _, later = texts(
        [
            section("Capítulo 1", f"{GENERATORS}\nTabla 1-4\n{TANKS}"),
            section("Ficha", f"{GENERATORS}\nTabla 1-4\n{TANKS}"),
        ]
    )

    assert later == "[página 1]\n[repetido de Capítulo 1, p. 1]"


def test_page_headers_and_footers_repeated_across_pages_are_removed() -> None:
    header = "Capítulo 2 Plan de contingencias, DIA Proyecto Sintético 2-{n}"
    footer = "Consultora Sintética Limitada, documento de prueba"
    bodies = ["Riesgo de derrame de combustible.", "Riesgo de incendio en sala eléctrica.", "Riesgo de sismo.", "Fin."]
    pages = [f"{header.format(n=n)}\n{body}\n{footer}" for n, body in enumerate(bodies, start=1)]

    (cleaned,) = texts([section("Capítulo 2", *pages)])

    assert "Plan de contingencias, DIA" not in cleaned
    assert footer not in cleaned
    assert all(body in cleaned for body in bodies)


def test_a_table_spanning_pages_keeps_every_row_that_differs_in_a_figure() -> None:
    """Rows alike but for their figures sit at every page's edges; none is a header."""
    rows = [
        [f"V{6 * p + r} | {345_100 + 7 * (6 * p + r)} | {6_290_000 + 13 * (6 * p + r)}" for r in range(6)]
        for p in range(6)
    ]
    footer = "Página {n} de 6"

    filing = [section("Anexo 3", *[f"{chr(10).join(page)}\n{footer.format(n=n)}" for n, page in enumerate(rows, 1)])]
    (cleaned,) = texts(filing)

    assert all(row in cleaned for page in rows for row in page)
    assert "Página" not in cleaned
    assert dedupe_filing(filing)[1] == DedupeCounts(header_lines=6, repeated_lines=0)


def test_a_header_with_the_page_number_is_removed_but_a_figure_equal_to_it_elsewhere_stays() -> None:
    pages = [
        f"Capítulo 5 DIA Sintética, p. {n}\nCaudal medido de {n} l/s en la estación {n}.\nFin de página."
        for n in range(1, 5)
    ]

    (cleaned,) = texts([section("Capítulo 5", *pages)])

    assert "DIA Sintética" not in cleaned
    assert all(f"Caudal medido de {n} l/s en la estación {n}." in cleaned for n in range(1, 5))


def test_an_identical_header_is_removed_even_where_it_holds_a_figure_equal_to_the_page() -> None:
    header = "DIA Proyecto Sintético, Anexo 3"

    (cleaned,) = texts([section("Anexo 3", *[f"{header}\nDato {letter}.\nOtro dato {letter}." for letter in "ABCDE"])])

    assert header not in cleaned
    assert all(f"Otro dato {letter}." in cleaned for letter in "ABCDE")


def test_a_section_with_fewer_than_three_pages_keeps_its_edges() -> None:
    footer = "Consultora Sintética Limitada, documento de prueba"

    (cleaned,) = texts([section("Capítulo 7", f"Compromiso uno.\n{footer}", f"Compromiso dos.\n{footer}")])

    assert cleaned.count(footer) == 1  # the second is a repetition, not a footer
    assert "[repetido de Capítulo 7, p. 1]" in cleaned


def test_text_without_page_markers_gets_a_marker_without_a_page() -> None:
    _, later = texts(
        [FilingSection(chapter="Formulario", text=GENERATORS), FilingSection(chapter="Ficha", text=GENERATORS)]
    )

    assert later == "[repetido de Formulario]"


def request(*filing: FilingSection) -> RoundOneRequest:
    return RoundOneRequest(project=project(), filing=list(filing))


def test_the_full_variant_sends_the_request_unchanged() -> None:
    original = request(section("Capítulo 1", GENERATORS), section("Ficha", GENERATORS))

    prepared, before, after, counts = prepare_round_one_request(original, InputVariant.FULL)

    assert prepared is original
    assert counts is None
    assert before == after == InputSize.of(original)


def test_the_dedupe_variant_leaves_the_callers_request_alone_and_reports_both_sizes() -> None:
    original = request(section("Capítulo 1", GENERATORS), section("Ficha", GENERATORS))
    copy = original.model_copy(deep=True)

    prepared, before, after, counts = prepare_round_one_request(original, InputVariant.DEDUPE)

    assert original == copy
    assert prepared.filing[1].text != original.filing[1].text
    assert before == InputSize.of(original)
    assert after == InputSize.of(prepared)
    assert after.characters < before.characters
    assert after.estimated_tokens < before.estimated_tokens
    assert counts == DedupeCounts(header_lines=0, repeated_lines=1)
