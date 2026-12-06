"""Resolving the query point's comuna and region server-side (HIF-170).

A double-click query sends only lon/lat/letra_tipologia. The service resolves the point
against the INE comuna polygon layer so the comuna and region stages can fire; a point
outside every outline stays honestly unresolved and the matcher falls back to distance
bands. Split out of test_similares.py (megafile limit).
"""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Comuna, Region
from hif_similares.matching import Subject
from hif_similares.service import SimilaresResult
from platform_api.services import similares as similares_service
from tests.platform.test_similares import _contract_result


def _square_around(lon: float, lat: float, half: float = 0.5) -> Any:
    """A square MULTIPOLYGON centred on (lon, lat), as EWKT (GeoAlchemy2 accepts it for a geometry column)."""
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return f"SRID=4326;MULTIPOLYGON((({w} {s},{e} {s},{e} {n},{w} {n},{w} {s})))"


def _capture_subject(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    captured: dict[str, Any] = {}

    def fake_similar_projects(s: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
        captured["subject"] = subject
        return _contract_result()

    monkeypatch.setattr("platform_api.services.similares_adapter.similar_projects", fake_similar_projects)
    return captured


def _seed_santiago(session: Session) -> None:
    session.add(Region(code=13, name="Metropolitana de Santiago", roman="RM"))
    session.flush()  # no ORM relationship orders the inserts: the region must exist first
    session.add(
        Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago", geom=_square_around(-70.66, -33.44))
    )
    session.flush()


def test_the_service_resolves_the_points_comuna_and_region_when_the_caller_omits_them(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_santiago(session)
    captured = _capture_subject(monkeypatch)
    similares_service.similares_report(session, lon=-70.66, lat=-33.44, letra_tipologia="x.1")
    subject = captured["subject"]
    assert subject.comuna == "Santiago"
    assert subject.region == "RM"


def test_the_service_leaves_geography_unset_when_no_comuna_covers_the_point(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A point outside every comuna outline (the sea, a border gap) is honestly unresolved."""
    _seed_santiago(session)
    captured = _capture_subject(monkeypatch)
    similares_service.similares_report(session, lon=-69.5, lat=-20.2, letra_tipologia="x.1")
    subject = captured["subject"]
    assert subject.comuna is None
    assert subject.region is None


def test_a_caller_supplied_comuna_is_never_overwritten(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _seed_santiago(session)
    captured = _capture_subject(monkeypatch)
    similares_service.similares_report(session, lon=-70.66, lat=-33.44, letra_tipologia="x.1", comuna="Pudahuel")
    subject = captured["subject"]
    assert subject.comuna == "Pudahuel"
    assert subject.region == "RM"  # the region the caller left out is still resolved
