"""Business rules for the similar-projects report (HIF-46).

Services own the call into ``hif_similares``: the API layer never imports it (ADR 0003).
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, DocumentType, ExpedienteFetch, Region
from hif_db.models import Expediente as InventoryRow
from hif_db.repositories import ComunaRepository, DocumentRepository, ExpedienteFetchRepository
from hif_db.service import DatabaseService
from hif_similares.expediente import Expediente
from hif_similares.matching import subject_from_query
from hif_similares.predict import CitedNumber, outcome_label_es
from hif_similares.service import IndexInfo, SimilaresResult, apply_index, similar_projects
from hif_similares.unify import CatalogEntry, Citation, SourceCitation, UnifiedHito
from platform_api.services.expedientes import document_record, request_if_room, sort_records

_ICSARA_MARKERS = ("icsara", "solicitud de aclaraciones")


def _is_icsara(type_name: str | None) -> bool:
    name = (type_name or "").lower()
    return any(marker in name for marker in _ICSARA_MARKERS)


def index_info(session: Session, seia_ids: Sequence[int]) -> dict[str, IndexInfo]:
    """What the downloaded e-SEIA indexes say, by seia id, in three queries (HIF-239).

    Only expedientes with stored documents appear. The ICSARA count is the number of documents
    whose type names an ICSARA or a "solicitud de aclaraciones"; zero counts only when the index
    is complete (its fetch is ``done``), otherwise the round count is unknown (``None``).
    """
    if not seia_ids:
        return {}
    inventory = {
        row.id: row.seia_id
        for row in session.scalars(select(InventoryRow).where(col(InventoryRow.seia_id).in_(list(seia_ids))))
        if row.seia_id is not None and row.id is not None
    }
    if not inventory:
        return {}
    totals: dict[int, int] = {}
    icsara: dict[int, int] = {}
    for expediente_id, type_name in session.execute(
        select(col(Document.expediente_id), col(DocumentType.name))
        .outerjoin(DocumentType, col(DocumentType.id) == col(Document.document_type_id))
        .where(col(Document.expediente_id).in_(list(inventory)))
    ):
        if expediente_id is None:
            continue
        totals[expediente_id] = totals.get(expediente_id, 0) + 1
        if _is_icsara(type_name):
            icsara[expediente_id] = icsara.get(expediente_id, 0) + 1
    done = set(
        session.scalars(
            select(col(ExpedienteFetch.seia_id)).where(
                col(ExpedienteFetch.seia_id).in_(list(seia_ids)), col(ExpedienteFetch.status) == "done"
            )
        )
    )
    found: dict[str, IndexInfo] = {}
    for expediente_id, total in totals.items():
        seia_id = inventory[expediente_id]
        count = icsara.get(expediente_id, 0)
        rounds = count if count > 0 else (0 if seia_id in done else None)
        found[str(seia_id)] = IndexInfo(documents=total, icsara=rounds)
    return found


def enqueue_missing_fetches(db: DatabaseService, result: SimilaresResult) -> list[int]:
    """Queue the index download of every similar with neither a mined pack nor stored documents.

    Bounded by the queue cap and idempotent; a similar missing from the inventory is skipped.
    Returns the seia ids that now have a fetch row.
    """
    wanted = [
        int(s.scored.id_expediente)
        for s in result.similars
        if s.expediente is None and s.index_documents == 0 and s.scored.id_expediente.isdigit()
    ]
    if not wanted:
        return []
    with db.transaction() as session:
        known = set(session.scalars(select(col(InventoryRow.seia_id)).where(col(InventoryRow.seia_id).in_(wanted))))
        repo = ExpedienteFetchRepository(session)
        return [s for s in wanted if s in known and request_if_room(repo, s) is not None]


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
    result = similar_projects(session, subject)
    ids = [int(s.scored.id_expediente) for s in result.similars if s.scored.id_expediente.isdigit()]
    return apply_index(result, index_info(session, ids))


def _citation_payload(citation: Citation | SourceCitation) -> dict[str, Any]:
    return {
        "expediente": citation.expediente,
        "actuacion_row": citation.actuacion_row,
        "problem_id": citation.problem_id,
        "source": citation.source,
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


def _cited_number_payload(number: CitedNumber | None) -> dict[str, Any] | None:
    if number is None:
        return None
    return {
        "value": number.value,
        "source": number.source,
        "citations": [_citation_payload(c) for c in number.citations],
    }


def _inventory_by_id(session: Session, result: SimilaresResult) -> dict[str, InventoryRow]:
    """The inventory rows of every similar, by e-SEIA id, in one query (no N+1)."""
    ids = [int(s.scored.id_expediente) for s in result.similars if s.scored.id_expediente.isdigit()]
    if not ids:
        return {}
    rows = session.scalars(select(InventoryRow).where(col(InventoryRow.seia_id).in_(ids))).all()
    return {str(row.seia_id): row for row in rows}


def _documents_by_id(session: Session, inventory: Mapping[str, InventoryRow]) -> dict[str, list[dict[str, Any]]]:
    """Each similar's stored index documents as dated records, in one query for all of them (HIF-243)."""
    by_expediente = {row.id: seia for seia, row in inventory.items() if row.id is not None}
    grouped = DocumentRepository(session).for_expedientes(list(by_expediente))
    return {
        by_expediente[expediente_id]: [
            {"date": r.date, "kind": r.kind, "title": r.title, "url": r.url}
            for r in sort_records([document_record(row.document, row.type_name, row.url) for row in rows])
        ]
        for expediente_id, rows in grouped.items()
    }


def _fetch_status_by_id(session: Session, inventory: Mapping[str, InventoryRow]) -> dict[str, str]:
    """The on-demand fetch status of each similar that was ever requested, in one query."""
    seia_ids = [row.seia_id for row in inventory.values() if row.seia_id is not None]
    if not seia_ids:
        return {}
    rows = session.execute(
        select(col(ExpedienteFetch.seia_id), col(ExpedienteFetch.status)).where(
            col(ExpedienteFetch.seia_id).in_(seia_ids)
        )
    )
    return {str(seia_id): status for seia_id, status in rows}


def similares_payload(session: Session, result: SimilaresResult) -> dict[str, Any]:
    """``to_payload`` plus each similar's inventory identity (name, titular, tipología, year),
    its stored e-SEIA documents and the status of its index download."""
    inventory = _inventory_by_id(session, result)
    return to_payload(result, inventory, _documents_by_id(session, inventory), _fetch_status_by_id(session, inventory))


def to_payload(
    result: SimilaresResult,
    inventory: Mapping[str, InventoryRow] | None = None,
    documents: Mapping[str, list[dict[str, Any]]] | None = None,
    fetch_status: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """The report as plain data shaped like ``SimilaresResultOut``.

    The API layer never imports ``hif_similares`` (ADR 0003), so the frozen dataclasses are
    unfolded here, where importing them is allowed. Dates stay ``date`` objects and enums
    become their string values; Pydantic validates the rest.
    """
    prediction = result.prediction
    coverage = result.coverage
    inventory = inventory or {}
    documents = documents or {}
    fetch_status = fetch_status or {}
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
                "index_documents": s.index_documents,
                "estado": s.estado,
                "lon": s.lon,
                "lat": s.lat,
                "expediente": expediente_payload(s.expediente) if s.expediente is not None else None,
                "documents": documents.get(s.scored.id_expediente, []),
                "fetch_status": fetch_status.get(s.scored.id_expediente),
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
                {
                    "label": entry.label,
                    "label_es": outcome_label_es(entry.label),
                    "fraction": entry.fraction,
                    "citations": list(entry.citations),
                }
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
