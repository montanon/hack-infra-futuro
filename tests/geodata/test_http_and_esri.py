"""The downloader's HTTP client and the Esri JSON to GeoJSON conversion."""

import urllib.error

import pytest

from scripts.geodata.esri import esri_geometry
from scripts.geodata.http import USER_AGENT, Fetcher
from tests.geodata.fakeweb import FakeWeb


def test_requests_identify_the_script_honestly() -> None:
    web = FakeWeb().on("example.org", body=b"ok")
    Fetcher(web, sleep=lambda _: None).get("https://example.org/a")
    ua = web.requests[0].get_header("User-agent")
    assert ua == USER_AGENT
    assert ua.startswith("hack-infra-futuro-geodata/")
    assert "github.com/montanon/hack-infra-futuro" in ua
    assert "Mozilla" not in ua


def test_accented_urls_are_percent_encoded_before_sending() -> None:
    web = FakeWeb().on("AMENAZA_VOLCÁNICA_2024", body=b"ok")
    Fetcher(web, sleep=lambda _: None).get("https://example.org/AMENAZA_VOLCÁNICA_2024/FeatureServer?f=json")
    sent = web.requests[0].full_url
    assert sent.isascii()
    assert "AMENAZA_VOLC%C3%81NICA_2024/FeatureServer?f=json" in sent


def test_a_failing_request_is_retried_then_raised() -> None:
    web = FakeWeb().on("example.org", status=500)
    with pytest.raises(urllib.error.HTTPError):
        Fetcher(web, tries=3, sleep=lambda _: None).get("https://example.org/x")
    assert len(web.requests) == 3


def test_esri_point_becomes_a_geojson_point() -> None:
    assert esri_geometry({"x": -70.6, "y": -33.4}) == {"type": "Point", "coordinates": [-70.6, -33.4]}


def test_esri_point_without_coordinates_has_no_geometry() -> None:
    assert esri_geometry({"x": None, "y": None}) is None
    assert esri_geometry(None) is None


def test_esri_polyline_becomes_a_multilinestring() -> None:
    paths = [[[0, 0], [1, 1]], [[2, 2], [3, 3]]]
    assert esri_geometry({"paths": paths}) == {"type": "MultiLineString", "coordinates": paths}


OUTER_A = [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]  # clockwise: an outer ring in Esri JSON
HOLE_A = [[2, 2], [4, 2], [4, 4], [2, 4], [2, 2]]  # counter-clockwise: a hole
OUTER_B = [[20, 0], [20, 5], [25, 5], [25, 0], [20, 0]]


def test_esri_polygon_keeps_its_hole_inside_its_outer_ring() -> None:
    assert esri_geometry({"rings": [OUTER_A, HOLE_A]}) == {
        "type": "MultiPolygon",
        "coordinates": [[OUTER_A, HOLE_A]],
    }


def test_esri_polygon_with_two_outer_rings_becomes_two_polygons() -> None:
    assert esri_geometry({"rings": [OUTER_A, HOLE_A, OUTER_B]}) == {
        "type": "MultiPolygon",
        "coordinates": [[OUTER_A, HOLE_A], [OUTER_B]],
    }


def test_a_missing_page_is_not_retried() -> None:
    web = FakeWeb().on("example.org", status=404)
    with pytest.raises(urllib.error.HTTPError):
        Fetcher(web, tries=3, sleep=lambda _: None).get("https://example.org/gone")
    assert len(web.requests) == 1


def test_rate_limiting_is_retried() -> None:
    web = FakeWeb().on("example.org", status=429)
    with pytest.raises(urllib.error.HTTPError):
        Fetcher(web, tries=2, sleep=lambda _: None).get("https://example.org/busy")
    assert len(web.requests) == 2
