"""Decode the SEA map's ``estilo`` property into an instrument and a status.

The legend is the publisher's own, at ``https://seia.sea.gob.cl/mapa/`` (``div#simbologia``):
``dia*``/``eia*`` is the instrument, and ``*Ap*``/``*Ca*``/``*Re*`` is the status. ``*Re*`` is a
bucket for "Proyectos rechazados, revocados, no calificados, desistidos o no admitidos" — it must
never be shortened to "Rechazado" (AGENTS.md hard rule 10): that would misstate thousands of real
projects as rejected. A feature with an empty ``estilo`` has no icon in the source, so its status
is unknown, never guessed.
"""

from dataclasses import dataclass

#: Machine key -> the publisher's exact wording, kept verbatim for the manifest and the UI.
STATUS_LABELS: dict[str, str] = {
    "aprobado": "Proyectos aprobados",
    "en_calificacion": "Proyectos en calificación",
    "no_aprobado": "Proyectos rechazados, revocados, no calificados, desistidos o no admitidos",
}


@dataclass(frozen=True)
class Status:
    """The decoded instrument and status of one project."""

    instrument: str | None
    status: str | None


def parse_estilo(estilo: str) -> Status:
    """Decode one ``estilo`` value into an instrument (``DIA``/``EIA``) and a status key.

    Returns ``Status(None, None)`` for an empty or unrecognised value: the status is unknown,
    not guessed.
    """
    instrument: str | None = None
    if estilo.startswith("dia"):
        instrument = "DIA"
    elif estilo.startswith("eia"):
        instrument = "EIA"

    status: str | None = None
    if "Ap" in estilo:
        status = "aprobado"
    elif "Ca" in estilo:
        status = "en_calificacion"
    elif "Re" in estilo:
        status = "no_aprobado"

    return Status(instrument=instrument, status=status)
