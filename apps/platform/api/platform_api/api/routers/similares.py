"""Similar projects near a point: a report of past SEIA projects like the one described."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from platform_api.api.deps import DbDep, SessionDep
from platform_api.api.similares_schemas import SimilaresResultOut
from platform_api.services import similares

router = APIRouter()


@router.get("/similares", operation_id="listSimilares")
def list_similares(
    session: SessionDep,
    db: DbDep,
    *,
    lon: Annotated[float, Query(ge=-180, le=180)],
    lat: Annotated[float, Query(ge=-90, le=90)],
    letra_tipologia: Annotated[str, Query(min_length=1, max_length=20)],
    comuna: Annotated[str | None, Query(max_length=500)] = None,
    region: Annotated[str | None, Query(max_length=10)] = None,
    via: Annotated[str | None, Query(max_length=10)] = None,
    inversion_us: Annotated[Decimal | None, Query(gt=0)] = None,
) -> SimilaresResultOut:
    # No similares is a report, not an error: the result is empty and its coverage says why.
    result = similares.similares_report(
        session,
        lon=lon,
        lat=lat,
        letra_tipologia=letra_tipologia,
        comuna=comuna,
        region=region,
        via=via,
        inversion_us=inversion_us,
    )
    # Similars with no pack and no stored documents get their e-SEIA index queued (HIF-239).
    similares.enqueue_missing_fetches(db, result)
    return SimilaresResultOut.model_validate(similares.similares_payload(session, result))
