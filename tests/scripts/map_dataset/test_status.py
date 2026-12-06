import pytest

from scripts.map_dataset.status import Status, parse_estilo


@pytest.mark.parametrize(
    ("estilo", "expected"),
    [
        ("diaApDot", Status(instrument="DIA", status="aprobado")),
        ("eiaApDot", Status(instrument="EIA", status="aprobado")),
        ("diaCaDot", Status(instrument="DIA", status="en_calificacion")),
        ("eiaCaDot", Status(instrument="EIA", status="en_calificacion")),
        ("diaReDot", Status(instrument="DIA", status="no_aprobado")),
        ("eiaReDot", Status(instrument="EIA", status="no_aprobado")),
        ("", Status(instrument=None, status=None)),
    ],
)
def test_parse_estilo_decodes_instrument_and_status(estilo: str, expected: Status) -> None:
    assert parse_estilo(estilo) == expected


def test_the_rejected_bucket_never_claims_a_single_rejection() -> None:
    """ADR hard rule 10: *Re* buckets several outcomes, so its label must not say "Rechazado"."""
    from scripts.map_dataset.status import STATUS_LABELS

    label = STATUS_LABELS["no_aprobado"]

    assert label != "Rechazado"
    assert "rechazados" in label.lower()
