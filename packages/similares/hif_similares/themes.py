"""Problem themes: the 11 ICSARA chapters, slugified (HIF-37 plan, decision 9)."""

from enum import StrEnum


class Theme(StrEnum):
    DESCRIPCION_PROYECTO = "descripcion_proyecto"
    NORMATIVA = "normativa"
    PAS = "pas"
    ART11 = "art11"
    CONTINGENCIAS = "contingencias"
    FICHA_RESUMEN = "ficha_resumen"
    PLADECO = "pladeco"
    PLANES_REGIONALES = "planes_regionales"
    COMPATIBILIDAD_TERRITORIAL = "compatibilidad_territorial"
    COMPROMISOS_VOLUNTARIOS = "compromisos_voluntarios"
    OTRAS = "otras"


# Maps each ``dia_chapter`` title of the gold CSVs to a Theme. Filled by the builder.
THEME_BY_ICSARA_CHAPTER: dict[str, Theme] = {}
