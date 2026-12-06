from pathlib import Path

from scripts.map_dataset.geojson import ProjectPoint, load_project_points

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_load_project_points_reads_id_coordinates_and_estilo() -> None:
    points = load_project_points(FIXTURES / "sample_proyectos.geojson")

    assert points[0] == ProjectPoint(expediente_id=101, lon=-70.1, lat=-33.1, estilo="diaApDot")
    assert len(points) == 6


def test_load_project_points_keeps_an_empty_estilo_as_empty_not_missing() -> None:
    points = load_project_points(FIXTURES / "sample_proyectos.geojson")

    unknown = next(p for p in points if p.expediente_id == 106)

    assert unknown.estilo == ""
