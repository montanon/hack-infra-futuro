"""Read one expediente's documents from the private data repo's manifests, in filing order.

A manifest is `manifests/<expediente>[-suffix].txt`, one document per line:
`number ¦ oficio ¦ folio ¦ document type ¦ sender ¦ recipient ¦ date ¦ links`. A line
`## <group> <kind ...>` starts a group: a tab of the expediente (`pac`, `pcpi`, `ghppi`) or, in
`-recursos`, one appeal, whose kind ("Recurso de Reposición", "Solicitud de invalidación") the
mapping needs. Only the document type, the date and the group are read: never a sender.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DATE_FORMATS = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y")  # some tabs give the day only
SANTIAGO = ZoneInfo("America/Santiago")  # e-SEIA shows local time with no offset


@dataclass(frozen=True)
class Doc:
    """One document of the expediente's record."""

    part: str  # "evaluacion" or "recursos"
    group: str  # "" for the evaluation index, a tab name, or an appeal's expediente id
    group_kind: str  # the text after the group id on its `##` line
    no: int
    doc_type: str
    date: datetime


def _date(text: str) -> datetime:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=SANTIAGO)
        except ValueError:
            continue
    raise ValueError(f"unreadable date {text!r}")


def _docs(manifest: Path) -> list[Doc]:
    part = "recursos" if manifest.stem.endswith("-recursos") else "evaluacion"
    group = kind = ""
    docs = []
    for lineno, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("## "):
            group, _, kind = line[3:].partition(" ")
            continue
        if not line.strip():
            continue
        fields = [f.strip() for f in line.split("¦")]
        try:
            docs.append(Doc(part, group, kind, no=int(fields[0]), doc_type=fields[3], date=_date(fields[6])))
        except (IndexError, ValueError) as error:
            raise ValueError(f"{manifest.name}:{lineno}: not a document row ({error})") from error
    return docs


def read_case(data: Path, expediente: str) -> list[Doc]:
    """Every document of the expediente, its tabs and its appeals, oldest first.

    Ties keep manifest order (`sorted` is stable): the evaluation index, then the other manifests
    in name order. A date with no time reads as midnight, so it sorts first on its day.
    """
    manifests = sorted((data / "manifests").glob(f"{expediente}*.txt"))
    main = [m for m in manifests if m.stem == expediente]
    if not main:
        raise FileNotFoundError(f"no manifests for expediente {expediente} under {data / 'manifests'}")
    rest = [m for m in manifests if m.stem != expediente and m.stem.split("-")[0] == expediente]
    docs = [d for m in main + rest for d in _docs(m)]
    return sorted(docs, key=lambda d: d.date)
