"""Actor vocabulary (reuses the verified kernel's kinds, ADR-0018) and the sender classifier.

Personal data rule: ``classify_emisor`` returns an agency string only when the sender matches
one of the committed organisation tokens; anything else is ``UNKNOWN`` and the name is dropped.
"""

from enum import StrEnum


class EmisorKind(StrEnum):
    TITULAR = "titular"
    SEA = "sea"
    OAECA = "oaeca"
    CITIZEN = "citizen"
    COURT = "court"
    UNKNOWN = "unknown"


ORG_TOKENS: tuple[str, ...] = (
    "Servicio",
    "SEREMI",
    "Municipalidad",
    "Ilustre Municipalidad",
    "Gobierno Regional",
    "Dirección",
    "Superintendencia",
    "Subsecretaría",
    "Consejo de Monumentos",
    "Corporación",
    "Comisión",
    "Instituto",
    "Gobernación Marítima",
    "CONAF",
    "SAG",
    "DGA",
    "SEC",
    "CMN",
    "SERNAGEOMIN",
    "SERVIU",
    "DGAC",
    "CONADI",
    "DOH",
    "Vialidad",
)


def classify_emisor(name: str) -> tuple[EmisorKind, str | None]:
    """Classify a manifest sender. Stub until the expediente-pack task implements it."""
    del name
    return EmisorKind.UNKNOWN, None
