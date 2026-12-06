"""Business rules for the similar-projects report (HIF-46).

Services own the call into ``hif_similares``: the API layer never imports it (ADR 0003).
"""

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente as InventoryRow
from hif_db.models import Region
from hif_db.repositories import ComunaRepository
from hif_similares.expediente import Expediente
from hif_similares.matching import subject_from_query
from hif_similares.service import SimilaresResult, similar_projects
from hif_similares.unify import CatalogEntry, Citation, UnifiedHito


def _resolve_geography(session: Session, lon: float, lat: float) -> tuple[str | None, str | None]:
    """The comuna and region the point falls in, from the INE comuna polygon layer (HIF-170).

    The region label is ``Region.roman`` — the same labels the SEIA snapshot's REGION column
    uses, so it joins exactly with the inventory rows. A point outside every comuna outline
    (the sea, a border gap) or a territory layer not loaded resolves to ``(None, None)``:
    honest, and the matcher falls back to distance bands.
    """
    comuna = ComunaRepository(session).containing(lon, lat)
    if comuna is None:
        return None, None
    region = session.get(Region, comuna.region_code)
    return comuna.name, (region.roman if region is not None else None)


def similares_report(
    session: Session,
    *,
    lon: float,
    lat: float,
    letra_tipologia: str,
    comuna: str | None = None,
    region: str | None = None,
    via: str | None = None,
    inversion_us: Decimal | None = None,
) -> SimilaresResult:
    """The similar-projects report for a query subject: a point plus a tipología.

    The map's double-click query sends no geography: whatever of comuna/region the caller
    leaves out is resolved from the point against the comuna polygon layer, so the comuna
    and region stages can fire (HIF-170). A subject with no comparable projects is not an
    error: the result is empty and its coverage says why.
    """
    if comuna is None or region is None:
        resolved_comuna, resolved_region = _resolve_geography(session, lon, lat)
        comuna = comuna if comuna is not None else resolved_comuna
        region = region if region is not None else resolved_region
    subject = subject_from_query(
        lon=lon,
        lat=lat,
        letra_tipologia=letra_tipologia,
        comuna=comuna,
        region=region,
        via=via,
        inversion_us=inversion_us,
    )
    return similar_projects(session, subject)


def _citation_payload(citation: Citation) -> dict[str, Any]:
    return {
        "expediente": citation.expediente,
        "actuacion_row": citation.actuacion_row,
        "problem_id": citation.problem_id,
    }


def expediente_payload(expediente: Expediente) -> dict[str, Any]:
    return {
        "id": expediente.id,
        "source": expediente.source,
        "captured": expediente.captured,
        "actuaciones": [
            {
                "row": a.row,
                "doc_type": a.doc_type,
                "date": a.date,
                "folio": a.folio,
                "numero_oficial": a.numero_oficial,
                "emisor_kind": str(a.emisor_kind),
                "agency": a.agency,
                "hito": str(a.hito) if a.hito is not None else None,
            }
            for a in expediente.actuaciones
        ],
        "hitos": {str(hito): row for hito, row in expediente.hitos.items()},
        "problems": [
            {
                "id": p.id,
                "round": p.round,
                "actuacion_row": p.actuacion_row,
                "theme": str(p.theme),
                "kind": p.kind,
                "detectable": p.detectable,
                "evidence_refs": list(p.evidence_refs),
                "outcome": p.outcome,
                "summary": p.summary,
                "agency": p.agency,
            }
            for p in expediente.problems
        ],
        "coverage": {
            "rows": expediente.coverage.rows,
            "rows_with_date": expediente.coverage.rows_with_date,
            "senders_unclassified": expediente.coverage.senders_unclassified,
            "level": expediente.coverage.level,
            "missing": list(expediente.coverage.missing),
        },
        "problems_coverage": {
            "mined_rows": list(expediente.problems_coverage.mined_rows),
            "not_mined_rows": list(expediente.problems_coverage.not_mined_rows),
            "level": expediente.problems_coverage.level,
            "note": expediente.problems_coverage.note,
        },
    }


def _unified_hito_payload(entry: UnifiedHito) -> dict[str, Any]:
    return {
        "hito": str(entry.hito),
        "n": entry.n,
        "dates": [{"expediente": expediente_id, "date": day} for expediente_id, day in entry.dates],
        "mediana_dias_desde_presentacion": entry.mediana_dias_desde_presentacion,
        "nota": entry.nota,
    }


def _catalog_entry_payload(entry: CatalogEntry) -> dict[str, Any]:
    return {
        "theme": str(entry.theme),
        "kind": entry.kind,
        "n_expedientes": entry.n_expedientes,
        "n_problems": entry.n_problems,
        "citations": [_citation_payload(c) for c in entry.citations],
    }


def _cited_number_payload(number: Any) -> dict[str, Any] | None:
    if number is None:
        return None
    return {"value": number.value, "citations": [_citation_payload(c) for c in number.citations]}


def _inventory_by_id(session: Session, result: SimilaresResult) -> dict[str, InventoryRow]:
    """The inventory rows of every similar, by e-SEIA id, in one query (no N+1)."""
    ids = [int(s.scored.id_expediente) for s in result.similars if s.scored.id_expediente.isdigit()]
    if not ids:
        return {}
    rows = session.scalars(select(InventoryRow).where(col(InventoryRow.seia_id).in_(ids))).all()
    return {str(row.seia_id): row for row in rows}


def similares_payload(session: Session, result: SimilaresResult) -> dict[str, Any]:
    """``to_payload`` plus each similar's inventory identity (name, titular, tipología, year)."""
    return to_payload(result, _inventory_by_id(session, result))


def to_payload(result: SimilaresResult, inventory: Mapping[str, InventoryRow] | None = None) -> dict[str, Any]:
    """The report as plain data shaped like ``SimilaresResultOut``.

    The API layer never imports ``hif_similares`` (ADR 0003), so the frozen dataclasses are
    unfolded here, where importing them is allowed. Dates stay ``date`` objects and enums
    become their string values; Pydantic validates the rest.
    """
    prediction = result.prediction
    coverage = result.coverage
    inventory = inventory or {}
    # Stable: among equal scores, similars with a mined expediente come first.
    ordered = sorted(result.similars, key=lambda s: (-s.scored.score, s.expediente_coverage == "sin_expediente"))
    return {
        "similars": [
            {
                "id_expediente": s.scored.id_expediente,
                "name": row.name if (row := inventory.get(s.scored.id_expediente)) else None,
                "titular": row.titular_name if row else None,
                "typology_name": row.typology_name if row else None,
                "presented_year": row.filed_on.year if row and row.filed_on else None,
                "score": s.scored.score,
                "reasons": list(s.scored.reasons),
                "expediente_coverage": s.expediente_coverage,
                "estado": s.estado,
                "lon": s.lon,
                "lat": s.lat,
                "expediente": expediente_payload(s.expediente) if s.expediente is not None else None,
            }
            for s in ordered
        ],
        "timeline": [_unified_hito_payload(entry) for entry in result.timeline],
        "catalog": [_catalog_entry_payload(entry) for entry in result.catalog],
        "prediction": {
            "dias_hasta_rca": _cited_number_payload(prediction.dias_hasta_rca),
            "icsara_rounds": _cited_number_payload(prediction.icsara_rounds),
            "problemas_esperados": [_catalog_entry_payload(e) for e in prediction.problemas_esperados],
            "outcome_prevalence": [
                {"label": entry.label, "fraction": entry.fraction, "citations": list(entry.citations)}
                for entry in prediction.outcome_prevalence
            ],
            "note": prediction.note,
        },
        "coverage": {
            "stage": coverage.stage,
            "widened": list(coverage.widened),
            "considered": coverage.considered,
            "sin_expediente": list(coverage.sin_expediente),
            "sin_problemas": list(coverage.sin_problemas),
            "nota": coverage.nota,
        },
    }
