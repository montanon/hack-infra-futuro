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


# Maps each ``dia_chapter`` title of the gold CSVs to a Theme. Order matches the ICSARA
# chapters 1-11 (see .agents/skills/corpus/seia/gold-st5-icsara1.md).
THEME_BY_ICSARA_CHAPTER: dict[str, Theme] = {
    "Descripción de proyecto": Theme.DESCRIPCION_PROYECTO,
    "Normativa ambiental aplicable": Theme.NORMATIVA,
    "Permisos ambientales sectoriales": Theme.PAS,
    "Antecedentes art. 11 (inexistencia de ECC)": Theme.ART11,
    "Plan de contingencias y emergencias": Theme.CONTINGENCIAS,
    "Ficha resumen": Theme.FICHA_RESUMEN,
    "Relación con planes de desarrollo comunal": Theme.PLADECO,
    "Relación con PPP de desarrollo regional": Theme.PLANES_REGIONALES,
    "Compatibilidad territorial": Theme.COMPATIBILIDAD_TERRITORIAL,
    "Compromisos Voluntarios": Theme.COMPROMISOS_VOLUNTARIOS,
    "Otras consideraciones": Theme.OTRAS,
}

# The ICSARA chapter numbers (1-11), in order, for round-2 rows that cite a chapter by number
# only (``R2-C<n>-...``) and have no ``dia_chapter`` column of their own.
THEME_BY_ICSARA_CHAPTER_NUMBER: dict[int, Theme] = dict(enumerate(THEME_BY_ICSARA_CHAPTER.values(), start=1))
