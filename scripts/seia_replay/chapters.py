"""ICSARA chapter titles, one table per (expediente seia_id, ICSARA sequence), each from the corpus
file that documents that ICSARA. The seed gives an observation the title of its chapter number as the
ICSARA prints it ("I", "10"); a round with no table here keeps the number only. Another expediente's
round is one more table, from its corpus file; titles only, never gold notes or observation text."""

from collections.abc import Mapping

CHAPTER_TITLES: Mapping[tuple[str, int], Mapping[str, str]] = {
    # Línea HVDC Kimal - Lo Aguirre, ICSARA 1: .agents/skills/corpus/seia/gold-kimal-icsara1.md,
    # table "ICSARA chapter | Numbers".
    ("2160211381", 1): {
        "I": "Descripción del proyecto",
        "II": "Área de influencia",
        "III": "Línea de base",
        "IV": "Normativa ambiental aplicable",
        "V": "Permisos ambientales sectoriales",
        "VI": "Predicción y evaluación de impactos",
        "VII": "Efectos del artículo 11",
        "VIII": "Medidas de mitigación, reparación y compensación",
        "IX": "Contingencias y emergencias",
        "X": "Plan de seguimiento",
        "XI": "Políticas y planes evaluados estratégicamente",
        "XII": "Planes de desarrollo comunal",
        "XIII": "Planes regionales",
        "XIV": "Compatibilidad territorial",
        "XV": "Compromisos ambientales voluntarios",
        "XVI": "Otras consideraciones",
        "XVII": "Ficha resumen",
    },
    # Datacenter ST5, ICSARA 1: .agents/skills/corpus/seia/gold-st5-icsara1.md, table
    # "ICSARA chapter | Observations". Its ICSARA complementario (sequence 2) has no chapter table in
    # the corpus, so it keeps the numbers only.
    ("2161802015", 1): {
        "1": "Descripción de proyecto",
        "2": "Normativa ambiental aplicable",
        "3": "PAS",
        "4": "Efectos del art. 11 (inexistencia)",
        "5": "Plan de contingencias y emergencias",
        "6": "Ficha resumen",
        "7": "Planes de desarrollo comunal",
        "8": "Políticas y planes regionales",
        "9": "Compatibilidad territorial",
        "10": "Compromisos voluntarios",
        "11": "Otras consideraciones",
    },
}
