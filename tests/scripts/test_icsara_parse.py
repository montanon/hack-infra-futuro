"""Unit tests for the ICSARA parser and per-observation extractors (HIF-85)."""

from scripts.icsara_miner.attribution import attribute_agency
from scripts.icsara_miner.extract import (
    classify_kind,
    extract_citations,
    extract_evidence_refs,
    extract_round1_citations,
)
from scripts.icsara_miner.parse import (
    parse_icsara_text,
    split_oficio_items,
    theme_for_chapter,
)
from tests.scripts.icsara_fixtures import PERCHAPTER_TEXT, ROMAN_ROUND2_TEXT, ROUND1_TEXT, ROUND2_TEXT


def test_round1_consecutive_numbering_across_chapters() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1", "2", "3", "4", "5", "6"]
    chapters = [ch.number for ch in parsed.chapters]
    assert chapters == [1, 2, 3]
    assert parsed.chapters[0].theme == "descripcion_proyecto"
    assert parsed.chapters[1].theme == "normativa"
    assert parsed.chapters[2].theme == "compromisos_voluntarios"


def test_small_indent_trailing_observations_are_not_missed() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    last = parsed.chapters[-1].observations[-1]
    assert last.label == "6"
    assert "ADENDA" in last.text


def test_signature_and_footer_noise_never_enters_observations() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    full = " ".join(obs.text for ch in parsed.chapters for obs in ch.observations)
    assert "Firmado Digitalmente" not in full
    assert "footer" not in full
    assert "validador" not in full


def test_no_invented_person_name_survives_anywhere() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    full = " ".join(obs.text for ch in parsed.chapters for obs in ch.observations)
    for forbidden in ("Fabricio Nombre Inventado", "Evaluadora Inventada", "Firmante Inventado", "Directora Inventada"):
        assert forbidden not in full


def test_round2_perchapter_numbering_folds_deep_subitems() -> None:
    parsed = parse_icsara_text(ROUND2_TEXT)
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1.1", "1.2", "2.1", "10.1"]
    obs21 = parsed.chapters[1].observations[0]
    assert "fichas técnicas" in obs21.text  # the deep 2.1.2.1 sub-item folded in
    assert parsed.chapters[2].theme == "otras"  # no PAC theme in the enum; documented


def test_roman_chapters_with_consecutive_observations() -> None:
    parsed = parse_icsara_text(ROMAN_ROUND2_TEXT)
    assert [ch.number for ch in parsed.chapters] == [1, 2]
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1", "2", "3"]


def test_perchapter_trailing_dot_numbering_and_flush_left() -> None:
    parsed = parse_icsara_text(PERCHAPTER_TEXT)
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1.1", "1.2", "2.1", "4.1"]
    assert parsed.chapters[2].theme == "ficha_resumen"  # "Fichas" alone
    assert parsed.chapters[1].theme == "normativa"  # "de carácter ambiental" variant


def test_theme_for_unknown_chapter_is_otras() -> None:
    # No PAC theme and no estratégicas theme exist in the HIF-37 enum: both stay "otras".
    assert theme_for_chapter("Relación con las políticas y planes evaluados estratégicamente") == "otras"
    assert theme_for_chapter("Participación Ciudadana") == "otras"
    assert theme_for_chapter("Capítulo sin equivalente conocido") == "otras"
    assert theme_for_chapter("Establecimiento del inicio de ejecución de proyecto") == "descripcion_proyecto"
    assert theme_for_chapter("Compatibilidad territorial") == "compatibilidad_territorial"


def test_evidence_refs_follow_the_gold_format() -> None:
    refs = extract_evidence_refs(
        "Lo indicado en el numeral 1.5.1 Breve descripción, en la Tabla 1-4 del Capítulo 1, "
        "la figura 1-4 Accesos y el Anexo 3.3 de la DIA."
    )
    assert "dia-cap1#1.5.1" in refs
    assert "dia-cap1#Tabla 1-4" in refs
    assert "dia-cap1#Figura 1-4" in refs


def test_round1_citations_carry_the_outcome_verb() -> None:
    citations = extract_round1_citations(ROUND2_TEXT)
    by_ref = dict(citations)
    assert by_ref["1"] == "complement"
    assert by_ref["4"] == "reiterated"
    # PAC-thread citations ("Informe de Anexo PAC") never attribute a round-1 outcome.
    assert "2" not in by_ref


def test_citation_sub_letter_suffixes_and_missing_adenda_tail() -> None:
    text = (
        "En la respuesta 52.f de la Adenda, relacionada con entregar los valores, "
        "se solicita complementar la información. "
        "Se solicita complementar la respuesta 55 letra d), explicando la suficiencia."
    )
    by_ref = dict(extract_round1_citations(text))
    assert by_ref["52"] == "complement"
    assert by_ref["55"] == "complement"


def test_pac_citations_are_flagged_not_dropped() -> None:
    # The PAC thread cites "respuesta N del Informe de Anexo PAC", never round 1.
    text = (
        "Se solicita complementar la respuesta 1 del Informe de Anexo PAC de la Adenda, "
        "mediante la correcta referenciación a las fuentes técnicas que respaldan la información."
    )
    citations = extract_citations(text)
    assert len(citations) == 1
    assert citations[0].label == "1"
    assert citations[0].outcome == "complement"
    assert citations[0].pac is True
    assert extract_round1_citations(text) == []


def test_pac_observacion_citations_are_flagged_too() -> None:
    # ST5 obs 10.8/10.15: the PAC thread is also cited as "observación N del Informe…".
    text = (
        "Se reitera la observación 11 del Informe de Anexo PAC de la Adenda en lo relativo "
        "a las cantidades de los residuos electrónicos del proyecto y su disposición."
    )
    citations = extract_citations(text)
    assert len(citations) == 1
    assert citations[0].label == "11"
    assert citations[0].outcome == "reiterated"
    assert citations[0].pac is True
    assert extract_round1_citations(text) == []


def test_abbreviation_dots_do_not_cut_the_citing_sentence() -> None:
    # ST5 obs 8.2: the outcome verb sits after "vialidades: Av. La Oración, …".
    text = (
        "Con relación a la respuesta 81 de la Adenda, los antecedentes presentados no "
        "informan el origen de las vialidades: Av. La Oración, calle Los Alerces y calle "
        "Los Olivos, por ello se reitera la observación, por cuanto debe informar y "
        "acreditar si las vías están afectas a Declaratoria de Utilidad Pública."
    )
    assert dict(extract_round1_citations(text))["81"] == "reiterated"


def test_kind_heuristic_follows_the_gold_rule_order_and_stays_null_otherwise() -> None:
    assert classify_kind("La cifra declarada está en contraste de lo expuesto en el numeral 1.5.6.") == (
        "internal_contradiction"
    )
    assert classify_kind("Se solicita uniformar la información aportada a todos los capítulos.") == (
        "cross_chapter_mismatch"
    )
    assert classify_kind("El balance hídrico no se presenta en la DIA.") == "missing_mandatory"
    assert classify_kind("La normativa citada se encuentra desactualizada.") == "other"
    assert classify_kind("Se solicita mayor detalle de las obras temporales.") is None


def test_oficio_items_split_on_numbering() -> None:
    items = split_oficio_items(
        "Estimados señores:\n"
        "1. Presentar el balance hídrico del proyecto con el detalle de consumos.\n"
        "2. Actualizar la normativa de emisiones citada en el capítulo.\nAtte."
    )
    assert len(items) == 2
    assert "balance hídrico" in items[0]


def test_attribution_by_token_overlap_with_canonical_agency() -> None:
    oficios = [
        (
            "SEREMI de Salud - Evaluador Inventado Ficticio, Jefe",
            ["Presentar el balance hídrico de los procesos y actividades del proyecto con consumos por fase."],
        )
    ]
    agency = attribute_agency(
        "Se solicita al Titular presentar un Balance Hídrico de los procesos y actividades "
        "que componen el proyecto, considerando los consumos de cada fase.",
        oficios,
    )
    assert agency == "SEREMI de Salud"  # cut at the first separator, person name dropped


def test_attribution_is_null_without_matching_oficios() -> None:
    assert attribute_agency("Se solicita aclarar la cantidad de pisos del edificio.", []) is None
    agency = attribute_agency(
        "Se solicita aclarar la cantidad de pisos del edificio.",
        [("DGA", ["Presentar la autorización de captación de aguas subterráneas."])],
    )
    assert agency is None


def test_attribution_is_null_when_two_agencies_tie() -> None:
    text = "Presentar el balance hídrico del proyecto con consumos por fase."
    item = ["Presentar el balance hídrico del proyecto con consumos por fase."]
    assert attribute_agency(text, [("DGA", item), ("SEREMI de Salud", item)]) is None


def test_explicit_declaration_in_the_observation_text_wins() -> None:
    agency = attribute_agency(
        "Se solicita presentar el certificado sanitario, a requerimiento de la "
        "SEREMI de Salud - Oficial Inventado Ficticio, Jefe de División.",
        [],
    )
    assert agency == "SEREMI de Salud"  # the appended official's name is cut away
