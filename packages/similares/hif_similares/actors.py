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


_COMPANY_SUFFIXES: tuple[str, ...] = ("SpA", "S.A.", "S.A", "LTDA", "Ltda", "EIRL", "E.I.R.L.", "Limitada")
_MAX_PERSON_NAME_WORDS = 5

# A sender string can append a person or a title after the agency ("SEREMI de Salud - Juan
# Pérez, Director"). The agency field is cut at the first separator so only the public body's
# name is ever committed (review-diff, HIF-37 layer 1).
_AGENCY_SEPARATORS: tuple[str, ...] = (",", " - ", "\u2013", "|", ";")


def _canonical_agency(name: str) -> str:
    for sep in _AGENCY_SEPARATORS:
        if sep in name:
            name = name.split(sep, 1)[0]
    return " ".join(name.split())


def classify_emisor(name: str) -> tuple[EmisorKind, str | None]:
    """Classify a manifest sender.

    Returns ``(SEA, name)`` or ``(OAECA, name)`` only when ``name`` contains one of the
    committed :data:`ORG_TOKENS`; the agency name is kept in that case because it is a public
    body, not a person. A titular company name (recognised by a common legal-entity suffix) is
    classified as ``TITULAR`` with no agency. Anything shaped like a person's name is
    ``CITIZEN``; everything else, including empty input, is ``UNKNOWN``. In no case other than
    the organisation-token match is the raw sender text returned, so no person's name leaves
    this function.
    """
    name = name.strip()
    if not name:
        return EmisorKind.UNKNOWN, None
    for token in ORG_TOKENS:
        if token in name:
            agency = _canonical_agency(name)
            if "Servicio Evaluación Ambiental" in agency:
                return EmisorKind.SEA, agency
            return EmisorKind.OAECA, agency
    if any(suffix in name for suffix in _COMPANY_SUFFIXES):
        return EmisorKind.TITULAR, None
    words = name.split()
    if 1 < len(words) <= _MAX_PERSON_NAME_WORDS and all(word[:1].isupper() for word in words):
        return EmisorKind.CITIZEN, None
    return EmisorKind.UNKNOWN, None
