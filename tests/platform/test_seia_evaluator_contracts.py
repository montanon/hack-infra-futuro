"""The SEIA evaluator's typed contracts and its context-pack selector."""

import pytest
from pydantic import ValidationError

from platform_api.services.seia_evaluator.context_packs import (
    CONTEXT_PACKS,
    ContextPack,
    ContextPackMetadata,
    ContextPackSelector,
    PackKind,
    PackLocation,
    render_context_packs,
    select_context_packs,
)
from platform_api.services.seia_evaluator.evaluation_contracts import (
    ComplementaryIcsaraProposal,
    FollowUpKind,
    FollowUpObservation,
    Instrument,
    ObservationCategory,
    RoundOneEvaluation,
    RoundOneRequest,
    RoundTwoRequest,
    SeiaPhase,
    SpecialNeed,
    VerdictProposal,
)
from tests.platform.seia_evaluator_support import (
    SYNTHETIC_EXPEDIENTE_ID,
    complementary_args,
    follow_up_args,
    observation_args,
    project,
    round_one_args,
    round_one_request,
    round_two_request,
)

P2A = SeiaPhase.P2A_ICSARA_ROUND_ONE
Meta = ContextPackMetadata
SKILL = PackKind.SKILL

# ── Round 1 and round 2 models ──────────────────────────────────────────────────


def test_round_one_request_and_evaluation_accept_valid_data() -> None:
    request = RoundOneRequest.model_validate_json(round_one_request().model_dump_json())
    evaluation = RoundOneEvaluation.model_validate(round_one_args(1, 2))

    assert request.project.instrument is Instrument.DIA
    assert request.project.special_needs == [SpecialNeed.WATER_CLIMATE, SpecialNeed.FUEL_GENERATORS]
    assert [o.category for o in evaluation.observations] == [ObservationCategory.MISSING_INFORMATION] * 2


def test_round_one_request_rejects_an_empty_filing() -> None:
    with pytest.raises(ValidationError, match="filing"):
        RoundOneRequest(project=project(), filing=[])


def test_an_observation_rejects_an_unknown_category() -> None:
    with pytest.raises(ValidationError, match="category"):
        RoundOneEvaluation.model_validate(round_one_args(1, category="categoria_inventada"))


def test_an_observation_number_starts_at_one() -> None:
    with pytest.raises(ValidationError, match="number"):
        RoundOneEvaluation.model_validate({"summary": "s", "observations": [observation_args(0)]})


def test_round_two_request_and_outputs_accept_valid_data() -> None:
    request = RoundTwoRequest.model_validate_json(round_two_request().model_dump_json())
    proposal = ComplementaryIcsaraProposal.model_validate(complementary_args(follow_up_args("10.7", "reitera", 3)))
    verdict = VerdictProposal.model_validate({"decision": "favorable", "rationale": "Resuelto."})

    assert [o.number for o in request.icsara] == [1, 2, 3]
    assert proposal.observations[0].follow_up is FollowUpKind.REITERATE
    assert verdict.conditions == []


@pytest.mark.parametrize("number", ["1", "1.", "a.1", "1.2.3"])
def test_a_follow_up_number_must_be_n_dot_m(number: str) -> None:
    with pytest.raises(ValidationError, match="number"):
        FollowUpObservation.model_validate(follow_up_args(number, "reitera", 1))


def test_a_complementary_icsara_needs_at_least_one_observation() -> None:
    with pytest.raises(ValidationError, match="observations"):
        ComplementaryIcsaraProposal.model_validate(complementary_args())


def test_round_two_request_rejects_an_empty_icsara() -> None:
    with pytest.raises(ValidationError, match="icsara"):
        RoundTwoRequest(project=project(), icsara=[], adenda=[])


# ── Context-pack selector ───────────────────────────────────────────────────────


def pack(metadata: ContextPackMetadata) -> ContextPack:
    return ContextPack(metadata, f"cuerpo {metadata.pack_id}")


def selected_ids(packs: list[ContextPack], selector: ContextPackSelector) -> list[str]:
    return [p.metadata.pack_id for p in select_context_packs(packs, selector)]


def project_selector(excluded: frozenset[str] = frozenset()) -> ContextPackSelector:
    return ContextPackSelector.for_project(project(), P2A, excluded)


def test_the_selector_is_built_from_the_project() -> None:
    selector = project_selector()

    assert selector.phase is P2A
    assert selector.instrument is Instrument.DIA
    assert selector.typology == "b.1"
    assert selector.comunas == {"Cerrillos"}
    assert selector.needs == {SpecialNeed.WATER_CLIMATE, SpecialNeed.FUEL_GENERATORS}


def test_packs_match_on_phase_instrument_and_needs_and_keep_registry_order() -> None:
    packs = [
        pack(Meta("any", SKILL)),
        pack(Meta("eia-only", SKILL, instruments=frozenset({Instrument.EIA}))),
        pack(Meta("p2a-dia", SKILL, phases=frozenset({P2A}), instruments=frozenset({Instrument.DIA}))),
        pack(Meta("p2b-only", SKILL, phases=frozenset({SeiaPhase.P2B_ADENDA_REVIEW}))),
        pack(Meta("water", SKILL, needs=frozenset({SpecialNeed.WATER_CLIMATE, SpecialNeed.HERITAGE}))),
        pack(Meta("heritage", SKILL, needs=frozenset({SpecialNeed.HERITAGE}))),
    ]

    assert selected_ids(packs, project_selector()) == ["any", "p2a-dia", "water"]


def test_packs_match_on_typology_location_and_regime() -> None:
    packs = [
        pack(Meta("b1", SKILL, typologies=frozenset({"b.1"}))),
        pack(Meta("n3", SKILL, typologies=frozenset({"ñ.3"}))),
        pack(Meta("cerrillos", SKILL, location=PackLocation(region="Metropolitana", comuna="Cerrillos"))),
        pack(Meta("valparaiso", SKILL, location=PackLocation(region="Valparaíso"))),
        pack(Meta("urban", SKILL, location=PackLocation(urban=True))),
        pack(Meta("special-regime", SKILL, regimes=frozenset({"art-25-septies"}))),
    ]

    # The project's `urban` and `regime` are None, so packs that require a value are not selected.
    assert selected_ids(packs, project_selector()) == ["b1", "cerrillos"]


def test_packs_from_a_denied_expediente_are_dropped() -> None:
    packs = [
        pack(Meta("own-case", PackKind.CASE, expediente_id=SYNTHETIC_EXPEDIENTE_ID)),
        pack(Meta("derived-from-test", SKILL, derived_from_cases=frozenset({"8000000002", "8000000003"}))),
        pack(Meta("clean", SKILL, derived_from_cases=frozenset({"8000000004"}))),
    ]

    selector = project_selector(frozenset({SYNTHETIC_EXPEDIENTE_ID, "8000000003"}))

    assert selected_ids(packs, selector) == ["clean"]


def test_no_packs_render_as_an_empty_block() -> None:
    assert CONTEXT_PACKS == ()
    assert render_context_packs(select_context_packs(CONTEXT_PACKS, project_selector())) == ""


def test_rendered_packs_carry_their_id_and_body() -> None:
    rendered = render_context_packs([pack(Meta("base", SKILL)), pack(Meta("water", SKILL))])

    assert rendered.startswith("## Paquetes de contexto seleccionados")
    assert rendered.index("`base`") < rendered.index("cuerpo base") < rendered.index("`water`")
