"""Synthetic manifests in the private repo's format, shared by the replay tests."""

from pathlib import Path


def write_manifest(tmp_path: Path, name: str, lines: list[str]) -> Path:
    folder = tmp_path / "manifests"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def row(no: int, doc_type: str, date: str) -> str:
    return f"{no} ¦  ¦  ¦ {doc_type} ¦ Sender ¦  ¦ {date} ¦ documento:{1000 + no}"


DIA_HAPPY = [
    row(1, "Declaración de impacto ambiental (DIA)", "01/02/2024 10:00:00"),
    row(2, "Resolución de Admisibilidad", "05/02/2024 10:00:00"),
    row(3, "Oficio pronunciamiento con observaciones a la DIA", "01/03/2024 10:00:00"),
    row(
        4,
        "Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones a la DIA (ICSARA)",
        "10/03/2024 10:00:00",
    ),
    row(5, "Notificación de documento", "10/03/2024 11:00:00"),
    row(6, "Adenda", "10/05/2024 10:00:00"),
    row(7, "Oficio pronunciamiento conforme sobre adenda", "01/06/2024 10:00:00"),
    row(8, "Informe consolidado de la evaluación de impacto ambiental (ICE)", "01/07/2024 10:00:00"),
    row(9, "Resolución de Calificación Ambiental (RCA)", "01/08/2024 10:00:00"),
]


EIA_START = [
    row(1, "Estudio de impacto ambiental", "01/02/2024 10:00:00"),
    row(2, "Resolución de Admisibilidad", "05/02/2024 10:00:00"),
]
