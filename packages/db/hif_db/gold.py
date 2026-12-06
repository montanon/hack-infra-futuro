"""Load the corpus gold sets into S6 (design §5.9): ``uv run python -m hif_db.gold``.

Reads the annotated ICSARA observations in ``.agents/skills/corpus/seia/gold/`` for ST5 and Kimal - Lo
Aguirre. Each row becomes a ``gold_item`` with its key, chapter, label, kind, evidence locators, confidence
and pass, plus the vocabulary columns of the first and blind passes in ``attributes``. Free text (the
annotators' notes, chapter titles, agency names as written) is never loaded: SEA's text stays in the
private submodule, and the notes stay in the corpus file. A round-2 row's parent becomes a ``gold_link``.

A file whose bytes are unchanged since its last load writes nothing; a changed file is a new version of
its gold set, and the old version stays for the scores that used it. The benchmark expedientes must be
imported first (``hif_db.importers``): their e-SEIA ids are below.
"""

import csv
import hashlib
import io
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import BenchmarkCase, DataSource, Expediente, GoldItem, GoldLink, GoldSet, Icsara, Observation
from hif_db.models.benchmark import CONFIDENCES, DETECTABLE, FINDING_KINDS, PASSES
from hif_db.service import get_database_service

ROOT: Final = Path(__file__).resolve().parents[3]
GOLD_DIR: Final = ROOT / ".agents" / "skills" / "corpus" / "seia" / "gold"
KEY_PARTS: Final = 3  # round, chapter, number: R1-C1-001
SOURCE_SLUG: Final = "hif-corpus-gold"


def _source() -> DataSource:
    return DataSource(
        slug=SOURCE_SLUG,
        title="Annotated ICSARA observations (corpus gold sets)",
        kind="gold",
        publisher="Hack Infra Futuro team",
        personal_data_note="None: keys, chapters, labels and locators only; no text, no names.",
    )


ATTRIBUTE_COLUMNS: Final = (
    "first_label",
    "first_kind",
    "blind_label",
    "blind_kind",
    "first_confidence",
    "blind_confidence",
    "round2_outcome",
    "thread",
    "final_status",
    "annex_check",
)
"""Vocabulary columns kept in ``gold_item.attributes``; every other column not mapped to a field is dropped,
the annotator included: only the pass it reached (``agreed``, ``adjudicated``) is kept, never who annotated."""


@dataclass(frozen=True)
class CaseSpec:
    slug: str
    seia_id: int
    title: str
    role: str


@dataclass(frozen=True)
class GoldSetSpec:
    slug: str
    file: str
    task: str
    case: str


BENCHMARK_CASES: Final = (
    CaseSpec("st5", 2161802015, "Datacenter ST5 (DIA)", "positive"),
    CaseSpec("kimal-lo-aguirre", 2160211381, "Línea de Transmisión HVDC Kimal - Lo Aguirre (EIA)", "process_path"),
)
GOLD_SETS: Final = (
    GoldSetSpec("st5-icsara1", "st5-icsara1.csv", "detectability", "st5"),
    GoldSetSpec("st5-icsara2", "st5-icsara2.csv", "round2_thread", "st5"),
    GoldSetSpec("kimal-icsara1", "kimal-icsara1.csv", "detectability", "kimal-lo-aguirre"),
)


class GoldLoadError(RuntimeError):
    """The gold cannot be loaded: an expediente is missing or a row breaks the format."""


@dataclass(frozen=True)
class LoadedGoldSet:
    slug: str
    version: int
    inserted: bool  # false: the file was unchanged and nothing was written
    items: int


def load_gold(session: Session, gold_dir: Path) -> list[LoadedGoldSet]:
    """Load every gold set in ``GOLD_SETS`` from ``gold_dir``; the caller commits."""
    source_id = _data_source(session)
    cases = {spec.slug: _case(session, spec) for spec in BENCHMARK_CASES}
    return [_load_set(session, spec, gold_dir / spec.file, cases[spec.case], source_id) for spec in GOLD_SETS]


def _data_source(session: Session) -> int:
    found = session.scalars(select(col(DataSource.id)).where(col(DataSource.slug) == SOURCE_SLUG)).first()
    if found is not None:
        return found
    row = _source()
    session.add(row)
    session.flush()
    return row.id


def _case(session: Session, spec: CaseSpec) -> BenchmarkCase:
    expediente_id = session.scalars(select(col(Expediente.id)).where(col(Expediente.seia_id) == spec.seia_id)).first()
    if expediente_id is None:
        raise GoldLoadError(f"expediente {spec.seia_id} ({spec.slug}) is not imported; import it before the gold")
    case = session.scalars(select(BenchmarkCase).where(col(BenchmarkCase.slug) == spec.slug)).first()
    if case is None:
        case = BenchmarkCase(slug=spec.slug, expediente_id=expediente_id, title=spec.title, role=spec.role)
        session.add(case)
        session.flush()
    return case


def _load_set(session: Session, spec: GoldSetSpec, path: Path, case: BenchmarkCase, source_id: int) -> LoadedGoldSet:
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    latest = session.scalars(
        select(GoldSet).where(col(GoldSet.slug) == spec.slug).order_by(col(GoldSet.version).desc())
    ).first()
    if latest is not None and latest.source_sha256 == sha:
        _link_observations(session, latest.id, case.expediente_id)
        return LoadedGoldSet(spec.slug, latest.version, inserted=False, items=0)

    gold_set = GoldSet(
        slug=spec.slug,
        version=1 if latest is None else latest.version + 1,
        benchmark_case_id=case.id,
        task=spec.task,
        source_path=_relative(path),
        source_sha256=sha,
        data_source_id=source_id,
    )
    session.add(gold_set)
    session.flush()

    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    observations = _observation_ids(session, case.expediente_id)
    items = [_item(gold_set.id, row, observations, path) for row in rows]
    session.add_all(items)
    session.flush()
    links = [
        GoldLink(
            gold_item_id=item.id,
            relation="parent_observation",
            target_type="observation",
            target_key=row["parent_obs_id"].strip(),
            strength="exact",
        )
        for item, row in zip(items, rows, strict=True)
        if (row.get("parent_obs_id") or "").strip()
    ]
    session.add_all(links)
    session.flush()
    return LoadedGoldSet(spec.slug, gold_set.version, inserted=True, items=len(items))


def _relative(path: Path) -> str:
    resolved = path.resolve()
    return str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else resolved.name


def _observation_ids(session: Session, expediente_id: int) -> dict[str, int]:
    """The imported observations of the expediente by key; empty until its ICSARAs are imported."""
    query = (
        select(col(Observation.obs_key), col(Observation.id))
        .join(Icsara, col(Icsara.id) == col(Observation.icsara_id))
        .where(col(Icsara.expediente_id) == expediente_id)
    )
    return {row[0]: row[1] for row in session.execute(query)}


def _link_observations(session: Session, gold_set_id: int, expediente_id: int) -> None:
    """Point unlinked items at observations imported since the set was loaded: a link, not a re-annotation."""
    for key, obs_id in _observation_ids(session, expediente_id).items():
        session.execute(
            update(GoldItem)
            .where(
                col(GoldItem.gold_set_id) == gold_set_id,
                col(GoldItem.item_key) == key,
                col(GoldItem.observation_id).is_(None),
            )
            .values(observation_id=obs_id)
        )


def _vocabulary(value: str, allowed: tuple[str, ...], what: str, key: str, path: Path) -> str:
    if value not in allowed:
        raise GoldLoadError(f"{path.name}: {key} has {what} {value!r}, not one of {', '.join(allowed)}")
    return value


def _item(gold_set_id: int, row: dict[str, str], observations: dict[str, int], path: Path) -> GoldItem:
    key = row["obs_id"].strip()
    label = row["label"].strip()
    kind = (
        _vocabulary(row["detect_kind"].strip(), FINDING_KINDS, "detect_kind", key, path)
        if label == DETECTABLE
        else None
    )
    return GoldItem(
        gold_set_id=gold_set_id,
        item_key=key,
        observation_id=observations.get(key),
        chapter_no=_chapter(key, row, path),
        label=label,
        kind=kind,
        evidence_refs=[ref.strip() for ref in (row.get("evidence_ref") or "").split(";") if ref.strip()],
        confidence=_vocabulary(row["confidence"].strip(), CONFIDENCES, "confidence", key, path),
        passes=_vocabulary(_passes(row, path), PASSES, "passes", key, path),
        attributes={c: row[c].strip() for c in ATTRIBUTE_COLUMNS if (row.get(c) or "").strip()},
    )


def _chapter(key: str, row: dict[str, str], path: Path) -> str:
    """The chapter in the key (``R1-C10-…`` gives ``10``, ``K1-XV-…`` gives ``XV``), checked against a
    ``chapter`` column when the file has one."""
    parts = key.split("-")
    if len(parts) < KEY_PARTS or not parts[1]:
        raise GoldLoadError(f"{path.name}: key {key!r} names no chapter")
    chapter = parts[1].removeprefix("C")
    stated = (row.get("chapter") or "").strip()
    if stated and stated != chapter:
        raise GoldLoadError(f"{path.name}: {key} is in chapter {chapter} by its key but {stated} by its row")
    return chapter


def _passes(row: dict[str, str], path: Path) -> str:
    """``agreed`` or ``adjudicated``: the ``passes`` column, or the annotator's ``(agreed)`` suffix."""
    stated = (row.get("passes") or "").strip()
    if stated:
        return stated
    for value in ("agreed", "adjudicated"):
        if f"({value})" in (row.get("annotator") or ""):
            return value
    raise GoldLoadError(f"{path.name}: {row['obs_id']} states no pass")


def main() -> int:
    db = get_database_service()
    try:
        with db.transaction() as session:
            loaded = load_gold(session, GOLD_DIR)
    except GoldLoadError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    for g in loaded:
        sys.stdout.write(f"{g.slug} v{g.version}: {f'{g.items} items' if g.inserted else 'unchanged'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
