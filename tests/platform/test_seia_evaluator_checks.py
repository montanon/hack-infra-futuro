"""The deterministic parts of the round-1 switches: mandatory-content checks, consensus merge and the
reference check of the verification pass. Synthetic text only; no model."""

import json
import re

import pytest

from platform_api.services.seia_evaluator.consensus import merge_by_consensus
from platform_api.services.seia_evaluator.evaluation_contracts import (
    Confidence,
    FilingSection,
    Instrument,
    Observation,
    ObservationCategory,
    RoundOneEvaluation,
    RoundOneRequest,
)
from platform_api.services.seia_evaluator.mandatory_checks import (
    CHECKLIST,
    CHECKLIST_PATH,
    CheckStatus,
    render_check_evidence,
    run_mandatory_checks,
    summarize_checks,
)
from platform_api.services.seia_evaluator.verification import FilingIndex, check_reference
from tests.platform.seia_evaluator_support import project

CONSTRUCTION = """[página 10]
2.4 Fase de construcción
La fase de construcción tendrá una fecha estimada de inicio en el mes 1 y de término en el mes 18.
El cronograma se presenta en la Tabla 2-3.
La mano de obra máxima será de 120 trabajadores.
La energía se obtendrá de la red y el agua potable se suministrará en bidones.
Los servicios higiénicos serán baños químicos. La alimentación se contratará a terceros.
El transporte del personal será en buses.
Las emisiones de material particulado se controlarán con humectación.
[página 11]
Los residuos se almacenarán temporalmente.
2.5 Fase de operación
La operación durará 30 años."""


def request_with(*sections: tuple[str, str], instrument: Instrument = Instrument.DIA) -> RoundOneRequest:
    return RoundOneRequest(
        project=project(instrument=instrument),
        filing=[FilingSection(chapter=chapter, text=text) for chapter, text in sections],
    )


def result(request: RoundOneRequest, item_id: str) -> tuple[CheckStatus, tuple[str, ...], str]:
    (found,) = [r for r in run_mandatory_checks(request) if r.item.item_id == item_id]
    return found.status, found.missing, render_check_evidence([found])


# ── Mandatory-content checks ────────────────────────────────────────────────────


def test_every_checklist_item_cites_an_article_of_the_regulation() -> None:
    assert len(CHECKLIST) >= 20
    assert len({item.item_id for item in CHECKLIST}) == len(CHECKLIST)
    for item in CHECKLIST:
        assert re.match(r"^(RSEIA|Ley 19\.300) art", item.article), item.item_id
        assert item.requirement
        assert item.icsara_chapter


def test_a_phase_with_every_required_element_under_its_heading_is_present() -> None:
    status, missing, evidence = result(request_with(("Capítulo 2 Descripción", CONSTRUCTION)), "fase-de-construccion")

    assert (status, missing) == (CheckStatus.PRESENT, ())
    assert "cronograma: «El cronograma se presenta en la Tabla 2-3.» (Capítulo 2 Descripción, p. 10)" in evidence
    assert "RSEIA art. 19 letra a.5" in evidence


def test_an_element_is_searched_only_under_its_heading() -> None:
    text = (
        CONSTRUCTION.replace("La mano de obra máxima será de 120 trabajadores.\n", "") + "\nMano de obra: 15 personas."
    )
    status, missing, evidence = result(request_with(("Capítulo 2", text)), "fase-de-construccion")

    assert status is CheckStatus.POSSIBLY_MISSING
    assert missing == ("mano de obra",)
    assert "No encontrado: mano de obra." in evidence
    assert "Buscado bajo su encabezado" in evidence


def test_a_missing_heading_is_possibly_missing_and_searched_everywhere() -> None:
    status, missing, evidence = result(
        request_with(("Capítulo 1", "El titular hará obras.\nLos residuos se retiran.")), "fase-de-construccion"
    )

    assert status is CheckStatus.POSSIBLY_MISSING
    assert missing[0] == "encabezado"
    assert "Buscado en toda la presentación" in evidence
    assert "residuos: «Los residuos se retiran.»" in evidence


def test_a_chapter_named_as_the_heading_is_searched_whole() -> None:
    plan = "Se identifican los riesgos de derrame.\nEl plan de emergencias informa a la Superintendencia."
    status, missing, _ = result(
        request_with(("Capítulo 5 Plan de Prevención de Contingencias y Emergencias", plan)),
        "plan-de-contingencias-y-emergencias",
    )

    assert (status, missing) == (CheckStatus.PRESENT, ())


def test_matching_ignores_accents_and_case() -> None:
    status, _, _ = result(
        request_with(("Capítulo 1", "EL INICIO DE LA EJECUCIÓN SERÁ LA INSTALACIÓN DE FAENAS.")), "inicio-de-ejecucion"
    )

    assert status is CheckStatus.PRESENT


def test_an_eia_gets_no_dia_checks_and_the_summary_holds_no_text() -> None:
    eia = request_with(("Capítulo 1", CONSTRUCTION), instrument=Instrument.EIA)
    dia = request_with(("Capítulo 1", CONSTRUCTION))

    assert run_mandatory_checks(eia) == []
    assert render_check_evidence([]) == ""
    summary = summarize_checks(dia, run_mandatory_checks(dia))
    assert summary.applicable is True
    assert summary.present + len(summary.possibly_missing) == summary.items == len(CHECKLIST)
    assert "trabajadores" not in json.dumps(summary.__dict__)


@pytest.mark.parametrize("marker", ["2161802015", "ST5", "Equinix", "Pudahuel"])
def test_the_checklist_names_no_held_out_case(marker: str) -> None:
    assert marker not in CHECKLIST_PATH.read_text(encoding="utf-8")


# ── Consensus ───────────────────────────────────────────────────────────────────


def obs(
    summary: str, *, chapter: str = "Descripción de proyecto", confidence: Confidence = Confidence.MEDIUM
) -> Observation:
    return Observation(
        number=1,
        chapter=chapter,
        category=ObservationCategory.CLARIFICATION_OR_STUDY,
        summary=summary,
        confidence=confidence,
    )


def evaluation(*observations: Observation) -> RoundOneEvaluation:
    numbered = [o.model_copy(update={"number": n}) for n, o in enumerate(observations, start=1)]
    return RoundOneEvaluation(summary=f"Síntesis de {len(numbered)}", observations=numbered)


GENERATORS = "Se solicita detallar la potencia y las horas de operación de los generadores de respaldo."
GENERATORS_AGAIN = "Se solicita indicar las horas de operación y la potencia del generador de respaldo."
RAINWATER = "Se solicita describir el sistema de infiltración de aguas lluvia."
HERITAGE = "Se solicita presentar una inspección arqueológica del predio."
NOISE = "Se solicita rehacer la modelación de ruido de la fase de construcción."


def test_consensus_keeps_what_two_runs_agree_on_and_any_high_confidence_observation() -> None:
    runs = [
        evaluation(obs(GENERATORS), obs(RAINWATER)),
        evaluation(obs(GENERATORS_AGAIN), obs(HERITAGE, chapter="Antecedentes que justifiquen la inexistencia")),
        evaluation(obs(NOISE, confidence=Confidence.HIGH), obs(HERITAGE, chapter="Antecedentes que justifiquen")),
    ]

    merged, stats = merge_by_consensus(runs, runs_requested=3)

    assert [o.summary for o in merged.observations] == [GENERATORS, NOISE, HERITAGE]
    assert [o.number for o in merged.observations] == [1, 2, 3]
    assert merged.summary == "Síntesis de 2"
    assert (stats.observations_per_run, stats.clusters, stats.kept) == ([2, 2, 2], 4, 3)
    assert (stats.kept_by_agreement, stats.kept_by_confidence_only) == (2, 1)
    assert stats.cluster_sizes == {1: 2, 2: 2}


def test_consensus_never_merges_across_chapters_categories_or_within_one_run() -> None:
    other_chapter = obs(GENERATORS, chapter="Otras consideraciones relacionadas con el proceso de evaluación")
    runs = [evaluation(obs(GENERATORS), obs(GENERATORS_AGAIN)), evaluation(other_chapter)]

    merged, stats = merge_by_consensus(runs, runs_requested=2)

    assert merged.observations == []
    assert stats.clusters == 3


def test_consensus_with_one_surviving_run_keeps_all_of_it() -> None:
    merged, stats = merge_by_consensus([evaluation(obs(GENERATORS), obs(RAINWATER))], runs_requested=3)

    assert len(merged.observations) == 2
    assert (stats.runs_ok, stats.runs_failed, stats.min_agreeing_runs) == (1, 2, 1)


# ── The verification's reference check ─────────────────────────────────────────


INDEX_REQUEST = request_with(
    ("Capítulo 1", "[página 3]\n1.2.4 Obras\nTabla 1-5: superficies\nVer Anexo 4 y Figura 2."),
    ("Ficha", "[página 1]\nTabla N° 7 Ficha"),
)


@pytest.mark.parametrize(
    ("reference", "found", "missing"),
    [
        ("Capítulo 1, sección 1.2.4, p. 3, Tabla 1-5", ("página 3", "tabla 1-5", "sección 1.2.4"), ()),
        ("Capítulo 1, Tabla 9-9 y Anexo 12", (), ("tabla 9-9", "anexo 12")),
        ("Capítulo 1, Anexo 4, p. 88", ("anexo 4",), ("página 88",)),
        ("Ficha, Tabla Nº 7", ("tabla 7",), ()),
        ("Capítulo 1 Descripción del proyecto", (), ()),
        (None, (), ()),
    ],
)
def test_the_reference_check_looks_up_each_locator(
    reference: str | None, found: tuple[str, ...], missing: tuple[str, ...]
) -> None:
    check = check_reference(reference, FilingIndex.of(INDEX_REQUEST))

    assert (set(check.found), set(check.missing)) == (set(found), set(missing))
    assert check.all_missing == (bool(missing) and not found)
