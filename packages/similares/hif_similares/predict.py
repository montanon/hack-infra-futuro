"""Cited predictions for a future project (HIF-37 plan, decision 17)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hif_similares.expediente import Expediente, Hito, ProblemsArtifact, dias_entre
from hif_similares.unify import CatalogEntry, Citation, unify_problems

if TYPE_CHECKING:
    from hif_similares.service import Similar

_MIN_CITATIONS = 2
_ICSARA_HITOS: tuple[Hito, ...] = (Hito.ICSARA_1, Hito.ICSARA_2)

_APPROVED = {"Aprobado"}
_REJECTED = {"Rechazado"}


@dataclass(frozen=True)
class CitedNumber:
    value: float
    citations: tuple[Citation, ...]


@dataclass(frozen=True)
class OutcomePrevalence:
    label: str
    fraction: float
    citations: tuple[str, ...]  # expediente ids whose inventory estado supports the fraction


@dataclass(frozen=True)
class Prediction:
    dias_hasta_rca: CitedNumber | None
    icsara_rounds: CitedNumber | None
    problemas_esperados: tuple[CatalogEntry, ...]
    outcome_prevalence: tuple[OutcomePrevalence, ...]
    note: str


def _outcome_class(estado: str) -> str | None:
    if estado in _APPROVED:
        return "approved"
    if estado in _REJECTED:
        return "rejected"
    return None


def _dias_hasta_rca(expedientes: tuple[Expediente, ...]) -> CitedNumber | None:
    citations: list[Citation] = []
    values: list[int] = []
    for expediente in expedientes:
        dias = dias_entre(expediente, Hito.PRESENTACION, Hito.RCA)
        row = expediente.hitos.get(Hito.RCA)
        if dias is None or row is None:
            continue
        citations.append(Citation(expediente=expediente.id, actuacion_row=row, problem_id=None))
        values.append(dias)
    if len(citations) < _MIN_CITATIONS:
        return None
    return CitedNumber(value=float(statistics.median(values)), citations=tuple(citations))


def _icsara_rounds(expedientes: tuple[Expediente, ...]) -> CitedNumber | None:
    citations: list[Citation] = []
    values: list[int] = []
    for expediente in expedientes:
        rounds = [hito for hito in _ICSARA_HITOS if hito in expediente.hitos]
        if not rounds:
            continue
        row = expediente.hitos[rounds[0]]
        citations.append(Citation(expediente=expediente.id, actuacion_row=row, problem_id=None))
        values.append(len(rounds))
    if len(citations) < _MIN_CITATIONS:
        return None
    return CitedNumber(value=float(statistics.median(values)), citations=tuple(citations))


def _outcome_prevalence(similars: tuple[Similar, ...]) -> tuple[OutcomePrevalence, ...]:
    by_class: dict[str, list[str]] = {}
    for similar in similars:
        if similar.estado is None:
            continue
        outcome_class = _outcome_class(similar.estado)
        if outcome_class is None:
            continue
        by_class.setdefault(outcome_class, []).append(similar.scored.id_expediente)
    total = sum(len(ids) for ids in by_class.values())
    if len({expediente for ids in by_class.values() for expediente in ids}) < _MIN_CITATIONS:
        return ()
    return tuple(
        sorted(
            (
                OutcomePrevalence(label=label, fraction=len(ids) / total, citations=tuple(ids))
                for label, ids in by_class.items()
            ),
            key=lambda item: item.label,
        )
    )


def predict(similars: tuple[Similar, ...], artifacts: tuple[ProblemsArtifact, ...] = ()) -> Prediction:
    expedientes = tuple(similar.expediente for similar in similars if similar.expediente is not None)

    dias_hasta_rca = _dias_hasta_rca(expedientes)
    icsara_rounds = _icsara_rounds(expedientes)
    # Pack-less mined artifacts cite expediente + actuación, so they also back the
    # prediction's expected problems (HIF-148); timeline numbers above stay pack-only.
    problemas_esperados = unify_problems(expedientes, artifacts)
    outcome_prevalence = _outcome_prevalence(similars)

    missing_notes: list[str] = []
    if dias_hasta_rca is None:
        missing_notes.append(
            "not enough cited expedientes (need >= 2) with a known días hasta RCA to predict dias_hasta_rca"
        )
    if icsara_rounds is None:
        missing_notes.append(
            "not enough cited expedientes (need >= 2) with a known number of rondas ICSARA to predict icsara_rounds"
        )
    if not outcome_prevalence:
        missing_notes.append(
            "not enough cited expedientes (need >= 2) with a known outcome (aprobado/rechazado) to predict outcome_prevalence"
        )
    note = "; ".join(missing_notes)

    return Prediction(
        dias_hasta_rca=dias_hasta_rca,
        icsara_rounds=icsara_rounds,
        problemas_esperados=problemas_esperados,
        outcome_prevalence=outcome_prevalence,
        note=note,
    )
