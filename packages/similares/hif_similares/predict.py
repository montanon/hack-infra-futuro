"""Cited predictions for a future project (HIF-37 plan, decision 17)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hif_similares.expediente import Expediente, Hito, dias_entre
from hif_similares.unify import CatalogEntry, Citation, SourceCitation, unify_problems

if TYPE_CHECKING:
    from hif_similares.service import Similar

_MIN_CITATIONS = 2
_ICSARA_HITOS: tuple[Hito, ...] = (Hito.ICSARA_1, Hito.ICSARA_2)

_APPROVED = {"Aprobado"}
_REJECTED = {"Rechazado"}


SOURCE_EXPEDIENTE = "expediente"
SOURCE_INVENTARIO = "inventario"
SOURCE_DOCUMENTOS = "documentos"

_OUTCOME_LABELS_ES = {"approved": "Aprobado", "rejected": "Rechazado"}


def outcome_label_es(label: str) -> str:
    """The Spanish display label of an outcome class; the machine key stays stable."""
    return _OUTCOME_LABELS_ES.get(label, label)


@dataclass(frozen=True)
class CitedNumber:
    value: float
    citations: tuple[Citation | SourceCitation, ...]
    # Where the number comes from: one of the SOURCE_* constants.
    source: str = SOURCE_EXPEDIENTE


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


def _dias_hasta_rca_from_pack(expedientes: tuple[Expediente, ...]) -> CitedNumber | None:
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


def _icsara_rounds_from_pack(expedientes: tuple[Expediente, ...]) -> CitedNumber | None:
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


def _dias_hasta_rca_from_inventory(similars: tuple[Similar, ...]) -> CitedNumber | None:
    """Median days between the inventory's presentation and qualification dates (HIF-239)."""
    citations: list[SourceCitation] = []
    values: list[int] = []
    for similar in similars:
        if similar.filed_on is None or similar.qualified_on is None:
            continue
        days = (similar.qualified_on - similar.filed_on).days
        if days < 0:
            continue
        citations.append(SourceCitation(expediente=similar.scored.id_expediente, source=SOURCE_INVENTARIO))
        values.append(days)
    if len(citations) < _MIN_CITATIONS:
        return None
    return CitedNumber(value=float(statistics.median(values)), citations=tuple(citations), source=SOURCE_INVENTARIO)


def _icsara_rounds_from_documents(similars: tuple[Similar, ...]) -> CitedNumber | None:
    """Median ICSARA documents in the downloaded e-SEIA indexes (HIF-239)."""
    citations: list[SourceCitation] = []
    values: list[int] = []
    for similar in similars:
        if similar.icsara_documents is None:
            continue
        citations.append(SourceCitation(expediente=similar.scored.id_expediente, source=SOURCE_DOCUMENTOS))
        values.append(similar.icsara_documents)
    if len(citations) < _MIN_CITATIONS:
        return None
    return CitedNumber(value=float(statistics.median(values)), citations=tuple(citations), source=SOURCE_DOCUMENTOS)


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


def predict(similars: tuple[Similar, ...]) -> Prediction:
    expedientes = tuple(similar.expediente for similar in similars if similar.expediente is not None)

    dias_hasta_rca = _dias_hasta_rca_from_pack(expedientes) or _dias_hasta_rca_from_inventory(similars)
    icsara_rounds = _icsara_rounds_from_pack(expedientes) or _icsara_rounds_from_documents(similars)
    problemas_esperados = unify_problems(expedientes)
    outcome_prevalence = _outcome_prevalence(similars)

    missing_notes: list[str] = []
    if dias_hasta_rca is None:
        missing_notes.append(
            "faltan proyectos similares (se necesitan al menos 2) con fecha de presentación y de calificación conocidas para predecir los días hasta la RCA"
        )
    if icsara_rounds is None:
        missing_notes.append(
            "faltan proyectos similares (se necesitan al menos 2) con rondas ICSARA conocidas (expediente minado o documentos descargados) para predecir las rondas ICSARA"
        )
    if not outcome_prevalence:
        missing_notes.append(
            "faltan expedientes citados (se necesitan al menos 2) con resultado conocido (aprobado/rechazado) para predecir los resultados"
        )
    note = "; ".join(missing_notes)

    return Prediction(
        dias_hasta_rca=dias_hasta_rca,
        icsara_rounds=icsara_rounds,
        problemas_esperados=problemas_esperados,
        outcome_prevalence=outcome_prevalence,
        note=note,
    )
