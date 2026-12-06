"""Selection and mined-row loading for comparable SEIA precedents (HIF-246, HIF-261).

Chooses the most similar SEIA expediente in the database that has usable round-1 ICSARA
observations for a chapter's theme via ``hif_similares.matching``, and loads/filters its mined
problems artifact (dropping Ficha resumen templates and rows that may name a person).
"""

import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente
from hif_similares.expediente import DATA_DIR
from hif_similares.matching import Subject, coordinates, distance_km, score_candidate, subject_from_query
from hif_similares.themes import Theme

PRECEDENT_EXPEDIENTE = "2155167505"
PRECEDENT_PROJECT = "Data Center SCL02-SCL03"
# Where the default precedent sits (apps/platform/web/src/features/precedents/fixture.json).
PRECEDENT_COMUNAS = ("Colina",)

FORM_PLACEHOLDER = re.compile(r"\[[^\]]{3,}\]")
REQUEST_VERB = re.compile(r"solicita|deber[áa]|aclar|present|rectific|ampli|incorpor", re.IGNORECASE)
PERSON_MARKER = re.compile(r"\b(?:Sr|Sra|Srta|Don|Doña)\.?\s+[A-ZÁÉÍÓÚ]", re.UNICODE)
_COMUNA_SEPARATOR = re.compile(r"[-,/;]+")


@dataclass(frozen=True)
class ProjectContext:
    """Attributes of the submitted project used to choose a comparable precedent."""

    tipologia: str
    comuna: str | None = None
    region: str | None = None
    via: str | None = None
    lon: float | None = None
    lat: float | None = None
    exclude_expediente: str | None = None


@dataclass(frozen=True)
class Precedent:
    """The comparable SEIA expediente whose round-1 ICSARA rows ground the review."""

    expediente: str
    project: str
    comunas: tuple[str, ...] = ()
    tipologia: str | None = None
    region: str | None = None


DEFAULT_PRECEDENT = Precedent(
    expediente=PRECEDENT_EXPEDIENTE,
    project=PRECEDENT_PROJECT,
    comunas=PRECEDENT_COMUNAS,
    tipologia="ñ.3",
    region="RM",
)


@dataclass(frozen=True)
class PrecedentRow:
    id: str
    theme: Theme
    summary: str


def _usable(theme: str, summary: str) -> bool:
    form_section = theme == Theme.FICHA_RESUMEN and not REQUEST_VERB.search(summary)
    if FORM_PLACEHOLDER.search(summary) or "REPRESENTANTE LEGAL" in summary.upper() or form_section:
        return False
    return not PERSON_MARKER.search(summary)


def _tipology_letter(code: str) -> str:
    return code.strip().casefold().split(".", maxsplit=1)[0]


def _split_comunas(comunas_text: str | None) -> tuple[str, ...]:
    if not comunas_text:
        return ()
    return tuple(part.strip() for part in _COMUNA_SEPARATOR.split(comunas_text) if part.strip())


def _available_problem_ids(data_dir: Path | None = None) -> tuple[str, ...]:
    """Expediente ids that have a mined problems artifact under ``data_dir / 'problems'``."""
    root = DATA_DIR if data_dir is None else data_dir
    problems_dir = root / "problems"
    if not problems_dir.is_dir():
        return ()
    return tuple(sorted(path.stem for path in problems_dir.glob("*.json") if path.stem.isdigit()))


@cache
def precedent_rows(expediente: str = PRECEDENT_EXPEDIENTE, data_dir: Path | None = None) -> tuple[PrecedentRow, ...]:
    """The precedent's usable round-1 rows, from the committed problems artifact."""
    root = DATA_DIR if data_dir is None else data_dir
    path = root / "problems" / f"{expediente}.json"
    if not path.exists():
        return ()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        PrecedentRow(id=str(p["id"]), theme=Theme(p["theme"]), summary=str(p["summary"]))
        for p in raw.get("problems", [])
        if p.get("round") == 1 and _usable(str(p["theme"]), str(p["summary"]))
    )


def rows_for(
    theme: Theme,
    expediente: str = PRECEDENT_EXPEDIENTE,
    data_dir: Path | None = None,
) -> list[PrecedentRow]:
    return [row for row in precedent_rows(expediente, data_dir) if row.theme == theme]


def _subject_from_context(project: ProjectContext, tipologia: str) -> Subject:
    comuna = project.comuna.strip() if project.comuna and project.comuna.strip() else None
    region = project.region.strip() if project.region and project.region.strip() else None
    via = project.via.strip().upper() if project.via and project.via.strip() else None
    if project.lon is not None and project.lat is not None:
        return subject_from_query(
            lon=project.lon,
            lat=project.lat,
            letra_tipologia=tipologia,
            comuna=comuna,
            region=region,
            via=via,
        )
    return Subject(
        letra_tipologia=tipologia,
        via=via,
        comuna=comuna,
        region=region,
        estado=None,
        fecha_presentacion=None,
        inversion_us=None,
        lon=None,
        lat=None,
        id_expediente=None,
    )


def select_precedent(
    session: Session,
    project: ProjectContext,
    theme: Theme | None = None,
    *,
    data_dir: Path | None = None,
) -> Precedent | None:
    """Choose the most similar SEIA expediente with usable round-1 observations via ``hif_similares``.

    Only expedientes whose problems artifact has usable round-1 rows (for ``theme`` when given) and
    whose tipología shares at least the same art. 3 letter are eligible, mirroring
    ``hif_similares.matching``'s widest stage. Returns ``None`` when no comparable precedent exists.
    """
    tipologia = project.tipologia.strip().lower()
    if not tipologia:
        return None
    eligible_ids = [
        int(exp_id)
        for exp_id in _available_problem_ids(data_dir)
        if exp_id != project.exclude_expediente
        and (bool(rows_for(theme, exp_id, data_dir)) if theme is not None else bool(precedent_rows(exp_id, data_dir)))
    ]
    if not eligible_ids:
        return None
    candidates = list(session.scalars(select(Expediente).where(col(Expediente.seia_id).in_(eligible_ids))).all())
    target_letter = _tipology_letter(tipologia)
    comparable = [
        candidate
        for candidate in candidates
        if candidate.typology_letter is not None and _tipology_letter(candidate.typology_letter) == target_letter
    ]
    if not comparable:
        return None
    subject = _subject_from_context(project, tipologia)

    def _rank_key(candidate: Expediente) -> tuple[int, float, str]:
        scored = score_candidate(subject, candidate)
        dist = math.inf
        if subject.lon is not None and subject.lat is not None:
            c_lon, c_lat = coordinates(candidate)
            if c_lon is not None and c_lat is not None:
                dist = distance_km(subject.lon, subject.lat, c_lon, c_lat)
        return (-scored.score, dist, scored.id_expediente)

    best = min(comparable, key=_rank_key)
    return Precedent(
        expediente=str(best.seia_id),
        project=best.name,
        comunas=_split_comunas(best.comunas_text),
        tipologia=best.typology_letter,
        region=best.region_label,
    )
