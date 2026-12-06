"""Context packs: in-context knowledge selected per SEIA phase, project class, location and special needs.

[proposal] The axes and the front-matter keys come from the HIF-147 case-taxonomy investigation
(SEIA_EVALUATOR_DEVELOPER_GUIDE.md). "Training" means putting packs into the agent's context; there is
no fine-tuning. A pack is either a skill (general knowledge, written in our own words) or a case pack
(one training expediente, summarised). Packs live under this folder, never in `.agents/` or `data/`,
because the API image ships only `apps/platform/api` and `packages/db`.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, Self

from platform_api.services.seia_evaluator.evaluation_contracts import (
    Instrument,
    ProjectProfile,
    SeiaPhase,
    SpecialNeed,
)

DEFAULT_PACK_MAX_WORDS = 1500


class PackKind(StrEnum):
    SKILL = "skill"
    CASE = "case"


@dataclass(frozen=True)
class PackLocation:
    """Where a pack applies; ``None`` means any."""

    sea_office: str | None = None
    region: str | None = None
    comuna: str | None = None
    urban: bool | None = None


@dataclass(frozen=True)
class ContextPackMetadata:
    """A pack's front matter. Every empty set (or ``None``) means "any"."""

    pack_id: str
    kind: PackKind
    phases: frozenset[SeiaPhase] = field(default_factory=frozenset)
    instruments: frozenset[Instrument] = field(default_factory=frozenset)
    typologies: frozenset[str] = field(default_factory=frozenset)
    location: PackLocation = field(default_factory=PackLocation)
    needs: frozenset[SpecialNeed] = field(default_factory=frozenset)
    regimes: frozenset[str] = field(default_factory=frozenset)
    # Expedientes this pack was written from; the selector drops it when any is denied (leakage rule).
    derived_from_cases: frozenset[str] = field(default_factory=frozenset)
    expediente_id: str | None = None  # case packs only
    sources: tuple[str, ...] = ()
    confidence: Literal["official", "second-hand", "unverified"] = "unverified"
    max_words: int = DEFAULT_PACK_MAX_WORDS


@dataclass(frozen=True)
class ContextPack:
    metadata: ContextPackMetadata
    body: str


@dataclass(frozen=True)
class ContextPackSelector:
    """The project's values on every axis, plus the expedientes no pack may come from."""

    phase: SeiaPhase
    instrument: Instrument
    typology: str | None = None
    sea_office: str | None = None
    regions: frozenset[str] = field(default_factory=frozenset)
    comunas: frozenset[str] = field(default_factory=frozenset)
    urban: bool | None = None
    needs: frozenset[SpecialNeed] = field(default_factory=frozenset)
    regime: str | None = None
    excluded_expedientes: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def for_project(cls, project: ProjectProfile, phase: SeiaPhase, excluded_expedientes: frozenset[str]) -> Self:
        return cls(
            phase=phase,
            instrument=project.instrument,
            typology=project.typology,
            sea_office=project.sea_office,
            regions=frozenset(project.regions),
            comunas=frozenset(project.comunas),
            urban=project.urban,
            needs=frozenset(project.special_needs),
            regime=project.regime,
            excluded_expedientes=excluded_expedientes,
        )


def _in_or_any[T](values: frozenset[T], value: T | None) -> bool:
    """An empty pack axis matches anything; a set axis needs the selector's value."""
    return not values or (value is not None and value in values)


def _equal_or_any[T](pack_value: T | None, value: T | None) -> bool:
    return pack_value is None or (value is not None and pack_value == value)


def _is_leaked(metadata: ContextPackMetadata, excluded: frozenset[str]) -> bool:
    return metadata.expediente_id in excluded or not metadata.derived_from_cases.isdisjoint(excluded)


def _matches(metadata: ContextPackMetadata, selector: ContextPackSelector) -> bool:
    location = metadata.location
    return all(
        (
            _in_or_any(metadata.phases, selector.phase),
            _in_or_any(metadata.instruments, selector.instrument),
            _in_or_any(metadata.typologies, selector.typology),
            _in_or_any(metadata.regimes, selector.regime),
            _equal_or_any(location.sea_office, selector.sea_office),
            _equal_or_any(location.urban, selector.urban),
            location.region is None or location.region in selector.regions,
            location.comuna is None or location.comuna in selector.comunas,
            not metadata.needs or not metadata.needs.isdisjoint(selector.needs),
        )
    )


def select_context_packs(packs: Sequence[ContextPack], selector: ContextPackSelector) -> list[ContextPack]:
    """The packs whose every axis matches the selector and that derive from no denied expediente, in order."""
    return [
        pack
        for pack in packs
        if _matches(pack.metadata, selector) and not _is_leaked(pack.metadata, selector.excluded_expedientes)
    ]


def render_context_packs(packs: Sequence[ContextPack]) -> str:
    """The packs as a Spanish block appended to the instructions, or ``""`` when there are none."""
    if not packs:
        return ""
    sections = [f"### Paquete `{pack.metadata.pack_id}`\n\n{pack.body.strip()}" for pack in packs]
    return "## Paquetes de contexto seleccionados\n\n" + "\n\n".join(sections)


# TODO(HIF-147 follow-up): register skills and case packs written from data/seia train cases in a
# later session. Packs from a fold's test case must never be registered here (leakage rule).
CONTEXT_PACKS: tuple[ContextPack, ...] = ()
