"""Business rules for the similar-projects report (HIF-46).

Services own the call into ``hif_similares``: the API layer never imports it (ADR 0003).
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from hif_similares.matching import subject_from_query
from hif_similares.service import SimilaresResult, similar_projects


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

    No reverse geocoding here: the caller supplies the comuna (or leaves it out and the
    matcher falls back to geographic proximity). A subject with no comparable projects is
    not an error: the result is empty and its coverage says why.
    """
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
