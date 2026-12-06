"""Tests for the offline ICSARA/oficios miner (HIF-85).

All fixture text is synthetic, written for these tests: no real PDF content, no real
people's names (the invented names below belong to nobody and exist only to prove they are
stripped). The miner never runs at runtime; these tests exercise the pure parsing and the
artifact assembly with an injected text extractor, never a real PDF.
"""

import json
from pathlib import Path

from scripts.icsara_miner.attribution import attribute_agency
from scripts.icsara_miner.mine import (
    build_problems_artifact,
    compare_with_gold,
    find_actuacion_docs,
    mine_expediente,
)
from scripts.icsara_miner.parse import (
    extract_evidence_refs,
    extract_round1_citations,
    parse_icsara_text,
    split_oficio_items,
    theme_for_chapter,
)

# ── Synthetic fixture text ─────────────────────────────────────────────────────
# Layout mimics the e-SEIA ICSARA template: placeholder header, preamble carrying the
# evaluator contact and the titular's representative (invented names), arabic chapters,
# consecutive observation numbering, a numbered sub-item inside one observation, lettered
# bullets, signature noise on every page, and two small-indent trailing observations.

ROUND1_TEXT = """<NUM_ICSARA>
<CIUDAD_FECHA_INFORME>


Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones a la
Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Alfa"

Nombre del Titular      : Inventados SpA
Nombre              del
                        : Fabricio Nombre Inventado
Representante Legal
Dirección               : Calle Falsa 123

El presente Informe Consolidado contiene las observaciones generadas en virtud de la revisión.

Ante cualquier consulta comunicarse con Evaluadora Inventada Ficticia, dirección de correo
electrónico evaluadora.inventada@example.invalid, número telefónico 221234567

   1. Descripción de proyecto.

       1. Se solicita al Titular rectificar lo indicado en el numeral “1.5.1 Breve
          descripción del Proyecto”, presentado en el Capítulo 1 de la DIA, donde especifica
          una superficie útil construida sin sentido. Además, en la Tabla 1-4. Cuadro resumen
          de superficies del Proyecto, mostrada en el numeral 1.6.3 Superficie del Proyecto,
          del Capítulo 1 de la DIA, se indica otro valor.
                                                                       Firmado Digitalmente por Firmante Inventado Ficticio
                                                                       Fecha: 03-06-2024 23:47:46:803 UTC -04:00
                                                                       Razón:
                                                                       Lugar:

       2. En relación con la figura 1-4 Accesos al Proyecto, se solicita:
          a) Primero incluir el acceso norte.
          b) Segundo incluir el acceso sur.

     <footer1>
<QR> <footer2>
   2. Normativa Ambiental Aplicable

       3. Se solicita al Titular actualizar la normativa citada, puesto que la versión
          declarada se encuentra desactualizada, en contraste de lo expuesto en el numeral
          1.5.6 del Capítulo 1.

   3. Compromisos Voluntarios

       4. Se solicita al Titular incorporar un compromiso ambiental voluntario de educación.

124.        Se solicita al Titular actualizar el resumen del Estudio que no
       exceda de treinta páginas.

   125.      En consideración a la extensión de la DIA, se solicita al Titular que, en el
       informe de respuesta (ADENDA), se señale la página en la cual se subsana cada
       observación.


                                       <FIRMA_DIREC>
                                 Directora Inventada Ficticia
                                       Director/a Regional
                                Servicio de Evaluación Ambiental
                                Región Metropolitana de Santiago

Distribución:
<DISTRIB_CC>
"""

# Round-2 style: arabic chapters, N.M numbering, deep sub-items folded into the parent,
# citations back to round-1 answers with reiterate/complement verbs.
ROUND2_TEXT = """<NUM_ICSARA>
<CIUDAD_FECHA_INFORME>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones
Complementario a la Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Alfa"

Ante cualquier consulta comunicarse con Evaluadora Inventada Ficticia, dirección de correo
electrónico evaluadora.inventada@example.invalid, número telefónico 221234567.

1. Descripción de proyecto

1.1       Se indica al Titular que en la respuesta 1 de la Adenda, indica que rectificará lo
          declarado, por lo que se solicita complementar la respuesta con el detalle de las
          superficies.

1.2       Con relación a la respuesta 4 de la Adenda, se reitera al Titular la solicitud de
          uniformar la información a todos los capítulos.

2. Normativa Ambiental Aplicable

Aire

2.1       Respecto del cumplimiento de la normativa de emisiones, se solicita:

2.1.1     Ampliar la presentación estableciendo los medios de verificación.

2.1.2     Respecto de los sistemas de abatimiento, se solicita:

2.1.2.1   Ampliar la presentación incluyendo las fichas técnicas de los sistemas.

          Para validar las firmas de este documento usted debe ingresar a la siguiente url
          https://validador.sea.gob.cl/validar/9999999999

10. Participación Ciudadana

10.1      En relación con la respuesta 2 del Informe de Anexo PAC de la Adenda, se solicita
          al Titular complementar la respuesta de manera autocontenida.
"""

# Round-2 style B: roman-numeral chapters, consecutive observation numbering across
# chapters, decimal sub-items, thematic subheadings (EDCSCL01/SCALA complementario style).
ROMAN_ROUND2_TEXT = """<NUM_ICSARA>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones
Complementario a la Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Beta"

I. Descripción de proyecto
General
    1.   Se reitera la observación 2 del ICSARA, respecto de presentar un plano a escala
       adecuada con la ubicación de cada fotografía.
    2. En el plano adjunto en el Anexo A-02 de la Adenda, el bloque E se encuentra dividido
       en 3 partes, se solicita aclarar.
II. Normativa de carácter ambiental aplicable
General
     13. En la forma de cumplimiento del D.S. inventado, se solicita ampliar y detallar la
        forma que dará cumplimiento durante la fase de operación.
"""

# Per-chapter N.M. numbering with trailing periods and flush-left items (SCL02 style).
PERCHAPTER_TEXT = """<NUM_ICSARA>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones a la
Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Gamma"

1. Descripción de proyecto


Descripción y alcances del proyecto


    1.1. Se solicita al Titular aclarar la relación del proyecto en evaluación con el
         proyecto contiguo, señalado en el punto 1.9.9.1 de la DIA.

1.2. En la Respuesta 1.7 de la Adenda el Titular declara una superficie distinta.

2. Normativa de carácter ambiental aplicable

    2.1. Se solicita actualizar la normativa citada en el Capítulo 6.

4. Fichas

    4.1. Se solicita corregir la ficha resumen de la fase de operación.
"""


def test_round1_consecutive_numbering_across_chapters() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1", "2", "3", "4", "124", "125"]
    chapters = [ch.number for ch in parsed.chapters]
    assert chapters == [1, 2, 3]
    assert parsed.chapters[0].theme == "descripcion_proyecto"
    assert parsed.chapters[1].theme == "normativa"
    assert parsed.chapters[2].theme == "compromisos_voluntarios"


def test_small_indent_trailing_observations_are_not_missed() -> None:
    parsed = parse_icsara_text(ROUND1_TEXT)
    last = parsed.chapters[-1].observations[-1]
    assert last.label == "125"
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
    assert labels == ["1", "2", "13"]


def test_perchapter_trailing_dot_numbering_and_flush_left() -> None:
    parsed = parse_icsara_text(PERCHAPTER_TEXT)
    labels = [obs.label for ch in parsed.chapters for obs in ch.observations]
    assert labels == ["1.1", "1.2", "2.1", "4.1"]
    assert parsed.chapters[2].theme == "ficha_resumen"  # "Fichas" alone
    assert parsed.chapters[1].theme == "normativa"  # "de carácter ambiental" variant


def test_theme_for_unknown_chapter_is_otras() -> None:
    assert theme_for_chapter("Relación con las políticas y planes evaluados estratégicamente") == "planes_regionales"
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


def test_oficio_items_split_on_numbering() -> None:
    items = split_oficio_items(
        "Estimados: 1. Presentar el balance hídrico del proyecto con el detalle de consumos.\n"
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


# ── Artifact assembly ──────────────────────────────────────────────────────────

MANIFEST = """# grupo evaluación
1 ¦ 100 ¦ 2024-13-1-1 ¦ Declaración de impacto ambiental (DIA) ¦ Inventados SpA ¦ Servicio Evaluación Ambiental ¦ 11/04/2024 10:00:00 ¦ documento:1
37 ¦ 101 ¦ 2024-13-1-37 ¦ Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones a la DIA (ICSARA) ¦ Servicio Evaluación Ambiental Región Metropolitana ¦ Inventados SpA ¦ 03/06/2024 18:00:00 ¦ documento:37
89 ¦ 102 ¦ 2024-13-1-89 ¦ Informe consolidado complementario de solicitud de aclaraciones, rectificaciones o ampliaciones a la Adenda DIA ¦ Servicio Evaluación Ambiental Región Metropolitana ¦ Inventados SpA ¦ 16/12/2024 20:00:00 ¦ documento:89
"""


def _write_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    (data_dir / "manifests").mkdir(parents=True)
    (data_dir / "manifests" / "9999999999.txt").write_text(MANIFEST, encoding="utf-8")
    eval_dir = data_dir / "docs" / "9999999999" / "evaluacion"
    (eval_dir / "037_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci").mkdir(parents=True)
    (eval_dir / "037_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci" / "fake.pdf").write_bytes(
        b"%PDF fake"
    )
    (eval_dir / "089_Informe_consolidado_complementario_de_solicitud_de_aclaracio").mkdir(parents=True)
    (eval_dir / "089_Informe_consolidado_complementario_de_solicitud_de_aclaracio" / "fake2.pdf").write_bytes(
        b"%PDF fake"
    )
    return data_dir


def _fake_extractor(data_dir: Path, row: int) -> str | None:
    return {37: ROUND1_TEXT, 89: ROUND2_TEXT}.get(row)


def test_find_actuacion_docs_matches_row_prefix(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    pdfs = find_actuacion_docs(data_dir, "9999999999", 37)
    assert len(pdfs) == 1
    assert pdfs[0].name == "fake.pdf"
    assert find_actuacion_docs(data_dir, "9999999999", 40) == []


def test_mine_expediente_builds_the_hif37_artifact(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    problems = artifact["problems"]
    first = problems[0]
    assert first["id"] == "R1-C1-1"
    assert first["round"] == 1
    assert first["actuacion_row"] == 37
    assert first["theme"] == "descripcion_proyecto"
    assert first["outcome"] == "complement"  # cited by round-2 obs 1.1
    assert first["agency"] is None
    assert first["evidence_refs"]
    assert first["summary"]
    r2 = [p for p in problems if p["round"] == 2]
    assert r2[0]["actuacion_row"] == 89
    assert r2[0]["outcome"] is None


def test_outcome_reiterated_beats_complement(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    by_id = {p["id"]: p for p in artifact["problems"]}
    assert by_id["R1-C1-4"]["outcome"] is None  # never cited in round 2
    assert by_id["R1-C1-1"]["outcome"] == "complement"


def test_coverage_declares_not_mined_rows_and_unattributed(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    coverage = artifact["problems_coverage"]
    assert coverage["mined_rows"] == [37, 89]
    assert coverage["not_mined_rows"] == []
    assert coverage["unattributed"] == len(artifact["problems"])
    assert coverage["level"] == "full"


def test_unmined_icsara_row_is_declared_never_invented(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=lambda _d, _r: None)
    assert artifact["problems"] == []
    coverage = artifact["problems_coverage"]
    assert coverage["mined_rows"] == []
    assert coverage["not_mined_rows"] == [37, 89]
    assert coverage["level"] == "none"


def test_artifact_never_contains_person_names(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    blob = json.dumps(artifact, ensure_ascii=False)
    for forbidden in ("Fabricio Nombre Inventado", "Evaluadora Inventada", "Firmante Inventado", "Directora Inventada"):
        assert forbidden not in blob


def test_artifact_matches_the_expediente_reader_contract(tmp_path: Path) -> None:
    from hif_similares.expediente import _problem_from_json

    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    for raw in artifact["problems"]:
        problem = _problem_from_json(raw)  # raises on contract violation
        assert problem.round in (1, 2)


# ── Gold comparison ────────────────────────────────────────────────────────────

GOLD_ROWS = [
    {"obs_id": "R1-C1-001", "dia_chapter": "Descripción de proyecto", "round2_outcome": "complement"},
    {"obs_id": "R1-C1-002", "dia_chapter": "Descripción de proyecto", "round2_outcome": ""},
    {"obs_id": "R1-C2-003", "dia_chapter": "Normativa ambiental aplicable", "round2_outcome": "reiterated"},
]


def test_compare_with_gold_reports_matched_missing_extra(tmp_path: Path) -> None:
    data_dir = _write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=_fake_extractor)
    report = compare_with_gold(artifact["problems"], GOLD_ROWS)
    assert report["gold_total"] == 3
    assert report["reproduced"] == 2  # R1-C1-001 and R1-C2-003 (obs 3, chapter 2)
    assert report["missing"] == ["R1-C1-002"]
    assert report["extra"] == ["R1-C1-4", "R1-C1-124", "R1-C1-125"]
    assert report["outcome_agreement"]["R1-C1-001"] is True
    assert report["outcome_agreement"]["R1-C2-003"] is False


def test_build_problems_artifact_is_json_serialisable() -> None:
    artifact = build_problems_artifact(
        problems=[],
        mined_rows=[37],
        not_mined_rows=[89],
        unattributed=0,
        notes={"89": "no PDF downloaded"},
    )
    blob = json.dumps(artifact, ensure_ascii=False)
    assert '"not_mined_rows": [89]' in blob
