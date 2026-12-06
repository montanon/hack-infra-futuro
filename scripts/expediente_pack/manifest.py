"""Parsing of the private-corpus manifest files (``manifests/<id>.txt``, ADR-0014).

Shared by the committed-artifact builder (``build.py``) and the offline ICSARA miner
(``scripts/icsara_miner``): both read the same ``¦``-separated document tables.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

_MIN_MANIFEST_FIELDS = 7


@dataclass(frozen=True)
class RawRow:
    row: int
    numero_oficial: str | None
    folio: str | None
    doc_type: str
    sender: str | None
    dt: datetime | None


def _clean(value: str) -> str | None:
    value = value.strip()
    return value or None


def parse_manifest_line(line: str) -> RawRow | None:
    """Parse one ``¦``-separated manifest row; ``None`` for section headers and blank lines."""
    line = line.rstrip("\n")
    if not line.strip() or line.lstrip().startswith("#"):
        return None
    fields = line.split("¦")
    if len(fields) < _MIN_MANIFEST_FIELDS:
        return None
    row = int(fields[0].strip())
    numero_oficial = _clean(fields[1])
    folio = _clean(fields[2])
    doc_type = fields[3].strip()
    sender = _clean(fields[4])
    dt_text = fields[6].strip()
    dt = datetime.strptime(dt_text, "%d/%m/%Y %H:%M:%S").replace(tzinfo=UTC) if dt_text else None
    return RawRow(row=row, numero_oficial=numero_oficial, folio=folio, doc_type=doc_type, sender=sender, dt=dt)


def load_manifest(path: Path) -> list[RawRow]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parsed = parse_manifest_line(line)
        if parsed is not None:
            rows.append(parsed)
    return rows


def load_actuaciones(data_dir: Path, main_stem: str, recursos_stem: str | None) -> list[RawRow]:
    """Load one expediente's rows, merging a recursos manifest and renumbering by date.

    The main manifest's own row numbers are a chronological, per-document sequence already
    (ADR-0014's source data), so they are kept as-is when there is no recursos file. A recursos
    manifest restarts its row numbers at 1 for every appeal it lists, so rows are merged with the
    main manifest and renumbered 1..N in date order instead.
    """
    main_rows = load_manifest(data_dir / "manifests" / f"{main_stem}.txt")
    if recursos_stem is None:
        return main_rows
    recurso_rows = load_manifest(data_dir / "manifests" / f"{recursos_stem}.txt")
    merged = sorted(main_rows + recurso_rows, key=lambda r: (r.dt or datetime.min.replace(tzinfo=UTC), r.row))
    return [
        RawRow(row=index, numero_oficial=r.numero_oficial, folio=r.folio, doc_type=r.doc_type, sender=r.sender, dt=r.dt)
        for index, r in enumerate(merged, start=1)
    ]
