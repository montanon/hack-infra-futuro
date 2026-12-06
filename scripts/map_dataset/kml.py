"""Read project names out of the SEA's raw KMZ export.

Source: ``geodata/raw/sea/seia_proyectos.kmz``, a zip holding one KML. The KML is **ISO-8859-1**,
not UTF-8 — decoding it as UTF-8 corrupts every accented name. Each ``Placemark``'s ``<name>`` is
always empty; the real project name is the bold text inside ``<description>``, and the matching
``id_expediente`` is the ``id=`` query parameter of the iframe URL in the same description.
"""

import re
import zipfile
from pathlib import Path

_PLACEMARK = re.compile(r"<Placemark>.*?</Placemark>", re.DOTALL)
_NAME_AND_ID = re.compile(r"<b>(.*?)</b>.*?[?&]id=(\d+)", re.DOTALL)


def parse_kml_text(text: str) -> dict[int, str]:
    """Return ``{id_expediente: name}`` parsed out of already-decoded KML text.

    A placemark without a recognisable ``<b>name</b>`` and ``id=`` pair is skipped: callers treat
    a missing id the same as an unknown name, never an empty string.
    """
    names: dict[int, str] = {}
    for placemark in _PLACEMARK.findall(text):
        match = _NAME_AND_ID.search(placemark)
        if match is None:
            continue
        name, id_text = match.group(1).strip(), match.group(2)
        names[int(id_text)] = name
    return names


def extract_names(kmz_path: Path) -> dict[int, str]:
    """Return ``{id_expediente: name}`` decoded from the KMZ's single KML member."""
    with zipfile.ZipFile(kmz_path) as archive:
        kml_names = [name for name in archive.namelist() if name.endswith(".kml")]
        if not kml_names:
            msg = f"{kmz_path}: no .kml member found in the archive"
            raise ValueError(msg)
        text = archive.read(kml_names[0]).decode("iso-8859-1")
    return parse_kml_text(text)
