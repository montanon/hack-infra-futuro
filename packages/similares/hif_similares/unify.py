"""Unification of expedientes into one timeline and one problem catalog (HIF-37 plan, decision 16)."""

import statistics
from dataclasses import dataclass
from datetime import date

from hif_similares.expediente import Expediente, Hito, dias_entre, hito_date
from hif_similares.themes import Theme


@dataclass(frozen=True)
class Citation:
    expediente: str
    actuacion_row: int
    problem_id: str | None
    source: str = "expediente"


@dataclass(frozen=True)
class SourceCitation:
    """A citation that is not a row of a mined pack (HIF-239): an expediente whose inventory dates
    ("inventario") or downloaded e-SEIA index ("documentos") back a prediction number."""

    expediente: str
    source: str
    actuacion_row: None = None
    problem_id: None = None


@dataclass(frozen=True)
class UnifiedHito:
    hito: Hito
    n: int
    dates: tuple[tuple[str, date], ...]
    mediana_dias_desde_presentacion: int | None
    nota: str


@dataclass(frozen=True)
class CatalogEntry:
    theme: Theme
    kind: str | None
    n_expedientes: int
    n_problems: int
    citations: tuple[Citation, ...]


def unify_timeline(expedientes: tuple[Expediente, ...]) -> tuple[UnifiedHito, ...]:
    """One row per hito present in any expediente, ordered by the Hito enum order."""
    entries: list[UnifiedHito] = []
    for hito in Hito:
        n = sum(1 for expediente in expedientes if hito in expediente.hitos)
        if n == 0:
            continue
        dates = tuple(
            (expediente.id, when) for expediente in expedientes if (when := hito_date(expediente, hito)) is not None
        )
        day_diffs = [
            diff for expediente in expedientes if (diff := dias_entre(expediente, Hito.PRESENTACION, hito)) is not None
        ]
        mediana = round(statistics.median(day_diffs)) if day_diffs else None
        nota = (
            f"mediana de {mediana} días calendario desde la presentación, sobre {len(day_diffs)} expediente(s)"
            if mediana is not None
            else "sin datos suficientes para la mediana de días calendario desde la presentación"
        )
        entries.append(
            UnifiedHito(
                hito=hito,
                n=n,
                dates=dates,
                mediana_dias_desde_presentacion=mediana,
                nota=nota,
            )
        )
    return tuple(entries)


def unify_problems(expedientes: tuple[Expediente, ...]) -> tuple[CatalogEntry, ...]:
    """One entry per (theme, kind) across every matched expediente's mined problems."""
    grouped: dict[tuple[Theme, str | None], list[Citation]] = {}
    expedientes_by_key: dict[tuple[Theme, str | None], set[str]] = {}
    for expediente in expedientes:
        for problem in expediente.problems:
            key = (problem.theme, problem.kind)
            grouped.setdefault(key, []).append(
                Citation(expediente=expediente.id, actuacion_row=problem.actuacion_row, problem_id=problem.id)
            )
            expedientes_by_key.setdefault(key, set()).add(expediente.id)

    theme_order = {theme: index for index, theme in enumerate(Theme)}
    entries = [
        CatalogEntry(
            theme=theme,
            kind=kind,
            n_expedientes=len(expedientes_by_key[(theme, kind)]),
            n_problems=len(citations),
            citations=tuple(citations),
        )
        for (theme, kind), citations in grouped.items()
    ]
    entries.sort(key=lambda entry: (theme_order[entry.theme], entry.kind or ""))
    return tuple(entries)
