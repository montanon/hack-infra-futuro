"""The list of sources to download, kept as data in `manifest.json` next to this file."""

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MANIFEST = Path(__file__).with_name("manifest.json")

# file: one file as published, saved under raw/<dest>.
# arcgis: one ArcGIS REST layer, or with `layers` every matching layer of a service, under layers/<dest>/.
# wfs: every matching layer of a GeoServer WFS workspace, under layers/<dest>/.
# seia: the e-SEIA KMZ export as points (url is the site root); dest is unused.
# portal-ipt: the Portal IPT index of instruments in force, saved as raw/<dest>.
KINDS = frozenset({"file", "arcgis", "wfs", "seia", "portal-ipt"})


@dataclass(frozen=True)
class Source:
    id: str
    kind: str
    url: str
    dest: str
    layers: str | None = None  # a regex over layer names (arcgis services, wfs)
    extract: bool = False  # unpack the archive next to it with bsdtar (the MINEDUC RAR)


def load_manifest(path: Path = DEFAULT_MANIFEST) -> list[Source]:
    entries = json.loads(path.read_text())["sources"]
    sources = [Source(**entry) for entry in entries]
    for source in sources:
        if source.kind not in KINDS:
            raise ValueError(f"{source.id}: unknown kind {source.kind!r}, expected one of {sorted(KINDS)}")
        if source.kind == "wfs" and source.layers is None:
            raise ValueError(f"{source.id}: a wfs source needs a `layers` pattern")
    return sources
