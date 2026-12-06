"""Synthetic rows in the SEIA snapshot's CSV layout (``data/seed/seia/proyectos_seia.csv``)."""

import csv
from pathlib import Path
from typing import Any

HEADER = [
    "OBJECTID",
    "ID_EXPEDIENTE",
    "NOMBRE_PROYECTO",
    "FORMA_PRESENTACION",
    "LETRA_TIPOLOGIA",
    "REGION",
    "TITULAR",
    "ESTADO_EVALUACION",
    "FECHA_PRESENTACION",
    "X",
    "Y",
    "COMUNAS",
    "USUARIO",
    "MODIFICADO",
    "FECHA_MODIFICACION",
    "NUEVO_X",
    "NUEVO_Y",
    "FECHA_CALIFICACION",
    "INVERSION_US",
    "URL_EXPEDIENTE",
    "NOMBRE_TIPOLOGIA",
    "ID_DOC_EIA_DIA",
    "ID_ESTADO",
    "ID_LISTA_TIPOLOGIA",
    "ID_TIPOLOGIA",
    "WORK_ID",
    "VIA_EVALUACION",
    "LON",
    "LAT",
    "FECHA_PRESENTACION_ISO",
    "FECHA_CALIFICACION_ISO",
    "FECHA_MODIFICACION_ISO",
]


def row(seia_id: int, **fields: Any) -> dict[str, str]:
    values: dict[str, Any] = dict.fromkeys(HEADER, "")
    values.update(
        {
            "ID_EXPEDIENTE": seia_id,
            "NOMBRE_PROYECTO": f"Proyecto {seia_id}",
            "FORMA_PRESENTACION": "DIA",
            "VIA_EVALUACION": "DIA",
            "LETRA_TIPOLOGIA": "c.",
            "NOMBRE_TIPOLOGIA": "c.) Centrales generadoras",
            "REGION": "RM",
            "TITULAR": "Empresa de Prueba SpA",
            "ESTADO_EVALUACION": "Aprobado",
            "COMUNAS": "Santiago",
            "USUARIO": "someone.at.sea",
            "LON": "-70.651",
            "LAT": "-33.452",
            "FECHA_PRESENTACION_ISO": "2024-05-01",
            "FECHA_CALIFICACION_ISO": "2024-09-30",
            "FECHA_MODIFICACION_ISO": "2024-10-01",
            "INVERSION_US": "1500000.0",
            "URL_EXPEDIENTE": f"https://seia.sea.gob.cl/expediente/expediente.php?id_expediente={seia_id}",
            "ID_ESTADO": "4",
            "ID_TIPOLOGIA": "203",
        }
    )
    values.update(fields)
    return {k: str(v) for k, v in values.items()}


def write_csv(path: Path, *rows: dict[str, str]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return path
