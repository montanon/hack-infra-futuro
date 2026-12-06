from scripts.map_dataset.geojson import ProjectPoint
from scripts.map_dataset.kernel import KernelProject
from scripts.map_dataset.pack import COLUMNS, build_dataset
from scripts.map_dataset.snifa import Enrichment


def _everywhere_valid(lon: float, lat: float) -> bool:
    """A test double standing in for the territorial check, not real validation."""
    return True


def test_build_dataset_joins_points_names_and_enrichment() -> None:
    points = [
        ProjectPoint(expediente_id=1, lon=-70.0, lat=-33.0, estilo="diaApDot"),
        ProjectPoint(expediente_id=2, lon=-71.0, lat=-34.0, estilo=""),
    ]
    names = {1: "Proyecto Uno", 2: "Proyecto Dos"}
    enrichment = {1: Enrichment(comuna="Santiago", sector="Energía", year=2010)}

    dataset = build_dataset(points, names, enrichment, _everywhere_valid)

    assert dataset.total == 2
    assert dataset.with_comuna == 1
    assert dataset.with_sector == 1
    assert dataset.with_year == 1
    assert dataset.unknown_status == 1
    assert dataset.location_suspect == 0
    assert dataset.comunas == ["Santiago"]
    assert dataset.sectors == ["Energía"]

    row_by_id = {row[COLUMNS.index("id")]: row for row in dataset.rows}
    assert row_by_id[1] == [1, "Proyecto Uno", -70.0, -33.0, "DIA", "aprobado", 0, 0, 2010, False, False]
    assert row_by_id[2] == [2, "Proyecto Dos", -71.0, -34.0, None, None, None, None, None, False, False]
    assert dataset.location_unvalidated == 0


def test_build_dataset_never_uses_zero_to_mean_unknown() -> None:
    """A comuna/sector index of 0 is a real string-table entry; unknown must be None, not 0."""
    points = [ProjectPoint(expediente_id=1, lon=0.0, lat=0.0, estilo="diaApDot")]
    enrichment = {1: Enrichment(comuna="First Comuna", sector="First Sector", year=1999)}

    dataset = build_dataset(points, {}, enrichment, _everywhere_valid)

    comuna_idx = dataset.rows[0][COLUMNS.index("comuna")]
    assert comuna_idx == 0  # a real, present value

    points_without_match = [ProjectPoint(expediente_id=2, lon=0.0, lat=0.0, estilo="diaApDot")]
    dataset_without_match = build_dataset(points_without_match, {}, {}, _everywhere_valid)
    assert dataset_without_match.rows[0][COLUMNS.index("comuna")] is None


def _west_of_longitude_72_is_suspect(lon: float, lat: float) -> bool:
    """A stand-in territorial check: everything west of lon -72 is "offshore"."""
    return lon > -72.0


def test_build_dataset_flags_rows_outside_the_territory_but_keeps_them() -> None:
    """HIF-70: suspect rows stay in the dataset, flagged — the coordinates are never corrected."""
    points = [
        ProjectPoint(expediente_id=1, lon=-70.5, lat=-33.5, estilo="diaApDot"),
        # The real Mirador Santa Sofía coordinates: continental land use in the open Pacific.
        ProjectPoint(expediente_id=2, lon=-76.547776, lat=-33.361024, estilo="diaApDot"),
    ]

    dataset = build_dataset(points, {}, {}, in_territory=_west_of_longitude_72_is_suspect)

    row_by_id = {row[COLUMNS.index("id")]: row for row in dataset.rows}
    assert row_by_id[1][COLUMNS.index("location_suspect")] is False
    assert row_by_id[2][COLUMNS.index("location_suspect")] is True
    # The row stays, with its published coordinates untouched.
    assert row_by_id[2][COLUMNS.index("lon")] == -76.547776
    assert dataset.location_suspect == 1
    assert dataset.total == 2


def _kernel_project(
    expediente_id: int,
    *,
    name: str | None = None,
    lon: float = -70.0,
    lat: float = -33.0,
    instrument: str | None = "DIA",
    status: str | None = "aprobado",
    year: int | None = 2014,
) -> KernelProject:
    return KernelProject(
        expediente_id=expediente_id,
        name=name or f"Kernel {expediente_id}",
        lon=lon,
        lat=lat,
        instrument=instrument,
        status=status,
        year=year,
    )


def test_build_dataset_appends_kernel_only_projects_flagged_unvalidated() -> None:
    """HIF-167: a kernel project the validated export lacks joins the map dataset flagged
    `location_unvalidated` — drawn muted, never with a validated project's visual weight."""
    points = [ProjectPoint(expediente_id=1, lon=-70.0, lat=-33.0, estilo="diaApDot")]
    kernel = [_kernel_project(2, name="Solo Kernel", lon=-71.5, lat=-30.2, year=2016)]

    dataset = build_dataset(points, {1: "Proyecto Uno"}, {}, _everywhere_valid, kernel)

    assert dataset.total == 2
    assert dataset.location_unvalidated == 1
    row_by_id = {row[COLUMNS.index("id")]: row for row in dataset.rows}
    assert row_by_id[2] == [2, "Solo Kernel", -71.5, -30.2, "DIA", "aprobado", None, None, 2016, False, True]
    # Kernel rows carry no SNIFA comuna/sector and were not territorially re-checked.
    assert row_by_id[2][COLUMNS.index("comuna")] is None
    assert row_by_id[2][COLUMNS.index("location_suspect")] is False
    # A validated export row is never re-flagged.
    assert row_by_id[1][COLUMNS.index("location_unvalidated")] is False


def test_build_dataset_never_duplicates_a_kernel_project_the_export_already_has() -> None:
    points = [ProjectPoint(expediente_id=1, lon=-70.0, lat=-33.0, estilo="diaApDot")]
    kernel = [_kernel_project(1), _kernel_project(2)]

    dataset = build_dataset(points, {}, {}, _everywhere_valid, kernel)

    assert dataset.total == 2
    assert dataset.location_unvalidated == 1
    ids = [row[COLUMNS.index("id")] for row in dataset.rows]
    assert ids.count(1) == 1


def test_build_dataset_counts_kernel_rows_in_year_and_unknown_status() -> None:
    kernel = [_kernel_project(1, status=None, year=None), _kernel_project(2, year=2001)]

    dataset = build_dataset([], {}, {}, _everywhere_valid, kernel)

    assert dataset.with_year == 1
    assert dataset.unknown_status == 1
    assert dataset.location_unvalidated == 2
