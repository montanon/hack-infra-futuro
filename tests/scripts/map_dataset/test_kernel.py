from pathlib import Path

from scripts.map_dataset.kernel import load_kernel_inventory

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_load_kernel_inventory_reads_the_snapshot_rows() -> None:
    inventory = load_kernel_inventory(FIXTURES / "sample_kernel_seia.csv")

    by_id = {project.expediente_id: project for project in inventory}
    # The coordinate-less row never enters the inventory: a map dataset cannot place it.
    assert set(by_id) == {105, 9001, 9002, 9003, 9005, 9006}
    one = by_id[9001]
    assert one.name == "Planta Kernel Uno"
    assert one.lon == -70.761573
    assert one.lat == -33.373135
    assert one.instrument == "DIA"
    assert one.status == "aprobado"
    assert one.year == 2014


def test_load_kernel_inventory_maps_the_listing_statuses_like_the_sea_map_legend() -> None:
    """The legend's `*Re*` bucket is rejected, revoked, not qualified, withdrawn or not
    admitted; statuses outside the legend (Caducado, Abandonado, Renuncia RCA) are unknown,
    never guessed."""
    inventory = load_kernel_inventory(FIXTURES / "sample_kernel_seia.csv")
    by_id = {project.expediente_id: project for project in inventory}

    assert by_id[9002].status == "en_calificacion"
    assert by_id[9005].status == "no_aprobado"  # Rechazado
    assert by_id[9006].status == "no_aprobado"  # Desistido
    assert by_id[9003].status is None  # Caducado: outside the legend's buckets


def test_load_kernel_inventory_carries_no_year_when_the_filing_date_is_missing() -> None:
    inventory = load_kernel_inventory(FIXTURES / "sample_kernel_seia.csv")
    by_id = {project.expediente_id: project for project in inventory}

    assert by_id[9005].year is None


def test_load_kernel_inventory_treats_an_unknown_instrument_as_data_not_a_defect() -> None:
    inventory = load_kernel_inventory(FIXTURES / "sample_kernel_seia.csv")
    by_id = {project.expediente_id: project for project in inventory}

    assert by_id[9006].instrument is None
