"""Dumping ArcGIS REST layers and MMA WFS layers to GeoJSON files, with no network."""

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.geodata.arcgis import dump_layer, dump_service
from scripts.geodata.http import Fetcher
from scripts.geodata.wfs import dump_workspace
from tests.geodata.fakeweb import FakeWeb

LAYER = "https://gis.example.org/arcgis/rest/services/S/FeatureServer/3"


def fetcher(web: FakeWeb) -> Fetcher:
    return Fetcher(web, tries=1, sleep=lambda _: None)


def geo_feature(i: int) -> dict[str, object]:
    return {"type": "Feature", "properties": {"OBJECTID": i}, "geometry": {"type": "Point", "coordinates": [i, -i]}}


def esri_feature(i: int) -> dict[str, object]:
    return {"attributes": {"OBJECTID": i}, "geometry": {"x": i, "y": -i}}


def layer_meta(page: int, formats: str = "JSON, geoJSON") -> dict[str, object]:
    return {
        "name": "Comunas",
        "type": "Feature Layer",
        "objectIdField": "OBJECTID",
        "maxRecordCount": page,
        "supportedQueryFormats": formats,
    }


# Any: the GeoJSON the downloader wrote, read back as plain JSON.
def read(out: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(out.read_text())
    return data


def object_ids(out: Path) -> list[int]:
    return [f["properties"]["OBJECTID"] for f in read(out)["features"]]


def test_paging_follows_exceeded_transfer_limit(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=2))
        .on(
            "resultOffset=0",
            body={"features": [geo_feature(1), geo_feature(2)], "properties": {"exceededTransferLimit": True}},
        )
        .on("resultOffset=2", body={"features": [geo_feature(3)]})
    )
    out = tmp_path / "comunas.geojson"
    assert dump_layer(fetcher(web), LAYER, out) == 3
    assert object_ids(out) == [1, 2, 3]
    assert read(out)["source"] == LAYER


def test_paging_stops_after_a_short_page_without_the_flag(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=2))
        .on("resultOffset=0", body={"features": [geo_feature(1), geo_feature(2)]})
        .on("resultOffset=2", body={"features": [geo_feature(3)]})
    )
    out = tmp_path / "comunas.geojson"
    dump_layer(fetcher(web), LAYER, out)
    assert object_ids(out) == [1, 2, 3]
    assert not any("resultOffset=3" in u for u in web.urls())


def test_falls_back_to_esri_json_when_the_server_refuses_geojson(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=10))
        .on("f=geojson", body={"error": {"code": 400, "message": "Invalid format"}})
        .on("/query", "f=json", body={"features": [esri_feature(7)]})
    )
    out = tmp_path / "x.geojson"
    dump_layer(fetcher(web), LAYER, out)
    assert read(out)["features"] == [
        {"type": "Feature", "properties": {"OBJECTID": 7}, "geometry": {"type": "Point", "coordinates": [7, -7]}}
    ]


def test_falls_back_to_esri_json_when_the_geojson_request_errors(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=10))
        .on("f=geojson", status=500)
        .on("/query", "f=json", body={"features": [esri_feature(7)]})
    )
    out = tmp_path / "x.geojson"
    assert dump_layer(fetcher(web), LAYER, out) == 1


def test_uses_esri_json_when_geojson_is_not_listed(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=10, formats="JSON, AMF"))
        .on("/query", "f=json", body={"features": [esri_feature(1)]})
    )
    dump_layer(fetcher(web), LAYER, tmp_path / "x.geojson")
    assert not any("f=geojson" in u for u in web.urls())


def test_a_server_that_ignores_the_offset_is_an_error_not_a_loop(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=2))
        .on("/query", body={"features": [geo_feature(1), geo_feature(2)], "exceededTransferLimit": True})
    )
    with pytest.raises(RuntimeError, match="resultOffset"):
        dump_layer(fetcher(web), LAYER, tmp_path / "x.geojson")


def test_an_existing_layer_file_is_skipped(tmp_path: Path) -> None:
    out = tmp_path / "x.geojson"
    out.write_text(json.dumps({"type": "FeatureCollection", "features": [geo_feature(1)]}))
    web = FakeWeb()
    assert dump_layer(fetcher(web), LAYER, out) is None
    assert web.requests == []


SERVICE = "https://gis.example.org/arcgis/rest/services/S/FeatureServer"


def test_a_service_dumps_matching_layers_and_reports_the_one_that_failed(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(
            SERVICE + "?f=json",
            body={
                "layers": [
                    {"id": 0, "name": "Grupo", "subLayerIds": [1, 2]},
                    {"id": 1, "name": "Subestaciones"},
                    {"id": 2, "name": "Líneas"},
                    {"id": 3, "name": "Oficinas"},
                ]
            },
        )
        .on(SERVICE + "/1?f=json", body=layer_meta(page=10))
        .on(SERVICE + "/1/query", body={"features": [geo_feature(1)]})
        .on(SERVICE + "/2?f=json", status=500)
    )
    failures = dump_service(fetcher(web), SERVICE, tmp_path, r"Subestaci|L[ií]neas")
    assert (tmp_path / "01_Subestaciones.geojson").exists()
    assert len(failures) == 1
    assert "layer 2" in failures[0]
    assert not any("/3" in u for u in web.urls())
    assert not any(u.startswith(SERVICE + "/0") for u in web.urls())


WFS = "https://ide.example.org/geoserver/Medio_ambiente/wfs"
CAPS = """<WFS_Capabilities><FeatureTypeList>
<FeatureType><Name>Medio_ambiente:snaspe</Name></FeatureType>
<FeatureType><Name>Medio_ambiente:otra_cosa</Name></FeatureType>
</FeatureTypeList></WFS_Capabilities>"""
XSD = """<xsd:schema><xsd:complexType name="snaspeType"><xsd:sequence>
<xsd:element maxOccurs="1" minOccurs="0" name="geom" nillable="true" type="gml:MultiPolygonPropertyType"/>
<xsd:element maxOccurs="1" minOccurs="0" name="nombre" nillable="true" type="xsd:string"/>
<xsd:element maxOccurs="1" minOccurs="0" name="geom_3857" nillable="true" type="gml:MultiPolygonPropertyType"/>
</xsd:sequence></xsd:complexType><xsd:element name="snaspe" substitutionGroup="gml:_Feature" type="Medio_ambiente:snaspeType"/>
</xsd:schema>"""


def test_wfs_asks_for_every_property_except_the_web_mercator_geometry(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on("request=GetCapabilities", body=CAPS)
        .on("request=DescribeFeatureType", "typeName=Medio_ambiente:snaspe", body=XSD)
        .on("request=GetFeature", body={"type": "FeatureCollection", "features": [geo_feature(1)]})
    )
    failures = dump_workspace(fetcher(web), WFS, "snaspe", tmp_path)
    assert failures == []
    get_feature = next(u for u in web.urls() if "request=GetFeature" in u)
    assert "propertyName=geom,nombre&" in get_feature + "&"
    assert "srsName=EPSG:4326" in get_feature
    assert (tmp_path / "snaspe.geojson").exists()
    assert not any("otra_cosa" in u for u in web.urls())


def test_geojson_refused_on_a_later_page_continues_in_esri_json_from_that_offset(tmp_path: Path) -> None:
    web = (
        FakeWeb()
        .on(LAYER + "?f=json", body=layer_meta(page=2))
        .on(
            "resultOffset=0",
            "f=geojson",
            body={"features": [geo_feature(1), geo_feature(2)], "exceededTransferLimit": True},
        )
        .on("resultOffset=2", "f=geojson", status=500)
        .on("resultOffset=2", "f=json", body={"features": [esri_feature(3)]})
    )
    out = tmp_path / "x.geojson"
    assert dump_layer(fetcher(web), LAYER, out) == 3
    assert object_ids(out) == [1, 2, 3]
    assert all(f["type"] == "Feature" and "geometry" in f for f in read(out)["features"])


def test_a_service_that_answers_with_an_error_is_a_failure(tmp_path: Path) -> None:
    web = FakeWeb().on(SERVICE + "?f=json", body={"error": {"code": 499, "message": "Token Required"}})
    with pytest.raises(RuntimeError, match="Token Required"):
        dump_service(fetcher(web), SERVICE, tmp_path, ".*")


def test_a_service_filter_that_matches_no_layer_is_a_failure(tmp_path: Path) -> None:
    web = FakeWeb().on(SERVICE + "?f=json", body={"layers": [{"id": 0, "name": "Campamentos 2024"}]})
    with pytest.raises(RuntimeError, match="no layer"):
        dump_service(fetcher(web), SERVICE, tmp_path, "2026")


def test_a_wfs_workspace_with_no_matching_layer_is_a_failure(tmp_path: Path) -> None:
    web = FakeWeb().on("request=GetCapabilities", body="<ows:ExceptionReport>down</ows:ExceptionReport>")
    with pytest.raises(RuntimeError, match="no layer"):
        dump_workspace(fetcher(web), WFS, "snaspe", tmp_path)
