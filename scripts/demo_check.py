"""The demo database's check: the last step of ``make demo-up`` (HIF-164).

    uv run python -m scripts.demo_check [--public]

Prints one line per count and exits 1 if any count is wrong. Each line says which target to re-run.
It reads the database and changes nothing.

- **The map:** the projects it draws (groups with a surveyed point) and the points it leaves out as
  offshore. Zero offshore means the snapshot was imported before the territory, so the map is drawing points
  that lie at sea (HIF-144).
- **Imported cases:** replay cases opened from the snapshot's status, with no kernel step, outside the
  benchmark expedientes, and none missing: every expediente in a kernel end state has a case (``make import-cases``).
- **Each demo:** its replay case, its current simulation, and an open PAC window on that simulation today
  (``make seed-demos``; ``make demo-reset`` when a simulation has moved on). Open as the app reads it
  (``participation.for_case``): by its dates and not closed by the case's own steps (J-03).

``--public`` (J-03) checks a database built from a public clone (``make demo-up`` without data/seia): no
territory was loaded, so no point is offshore; only ``PUBLIC_DEMOS`` are seeded, with no replay case.
"""

import argparse
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import distinct, exists, func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from hif_db.repositories.project import SURVEYED
from hif_db.service import DatabaseService
from platform_api.services import cases, participation
from scripts.seia_replay.demos import DEMOS, PUBLIC_DEMOS, current_simulation
from scripts.seia_replay.import_cases import END_STATES, RESERVED
from scripts.seia_replay.seed import MODE

SANTIAGO = ZoneInfo("America/Santiago")


@dataclass(frozen=True)
class Count:
    what: str
    value: int
    ok: bool
    fix: str  # what to run when it is wrong

    def line(self) -> str:
        return f"{'ok  ' if self.ok else 'FAIL'} {self.what}: {self.value}" + ("" if self.ok else f"  -> {self.fix}")


def counts(session: Session, today: date, *, public: bool = False) -> list[Count]:
    """Every count the demo needs, in the order ``demo-up`` builds them; ``public``: a public clone's demo."""
    demos = PUBLIC_DEMOS if public else DEMOS
    return [
        *_map(session, public=public),
        *_imported(session),
        *(c for slug in demos for c in _demo(session, slug, today, replay=not public)),
    ]


def _map(session: Session, *, public: bool) -> Iterator[Count]:
    group = func.coalesce(col(Project.merged_into_id), col(Project.id))
    drawn = session.scalar(
        select(func.count(distinct(group)))
        .select_from(Expediente)
        .join(Project, col(Project.id) == col(Expediente.project_id))
        .where(SURVEYED)
    )
    yield Count("projects on the map", drawn or 0, bool(drawn), "make import-seed")
    offshore = session.scalar(
        select(func.count()).select_from(Expediente).where(col(Expediente.location_quality) == "offshore")
    )
    if public:
        # A public clone has no territory (private data/seia): nothing can be judged offshore.
        yield Count("points left off the map as offshore (no territory: public)", offshore or 0, True, "")
        return
    yield Count(
        "points left off the map as offshore",
        offshore or 0,
        bool(offshore),
        "make import-seed (the territory must load before the snapshot)",
    )


def _imported(session: Session) -> Iterator[Count]:
    stepped = exists().where(col(CaseEvent.case_id) == col(SeiaCase.id), col(CaseEvent.kind) == "step")
    found = session.scalar(
        select(func.count())
        .select_from(SeiaCase)
        .join(Expediente, col(Expediente.id) == col(SeiaCase.expediente_id))
        .where(col(SeiaCase.mode) == MODE, ~stepped, col(Expediente.seia_id).not_in(RESERVED))
    )
    yield Count("imported cases", found or 0, bool(found), "make import-cases")
    # Exact, not a floor: a run cut short after some batches leaves expedientes in an end state with no case.
    missing = session.scalar(
        select(func.count())
        .select_from(Expediente)
        .where(
            col(Expediente.origin) == "seia",
            col(Expediente.listing_status).in_(list(END_STATES)),
            col(Expediente.seia_id).not_in(RESERVED),
            ~exists().where(col(SeiaCase.expediente_id) == col(Expediente.id)),
        )
    )
    yield Count("expedientes in an end state with no case", missing or 0, not missing, "make import-cases")


def _demo(session: Session, slug: str, today: date, *, replay: bool = True) -> Iterator[Count]:
    real = session.scalars(select(Expediente).where(col(Expediente.seia_id) == int(DEMOS[slug]))).first()
    if replay:
        case = None if real is None else cases.find_case(session, expediente_id=real.id, mode=MODE)
        yield Count(f"{slug}: replay case", 0 if case is None else case.id, case is not None, "make seed-demos")
    simulation = None if real is None else current_simulation(session, slug)
    yield Count(f"{slug}: simulation case", simulation or 0, simulation is not None, "make seed-demos")
    windows = 0
    if simulation is not None:
        # The app's own reading (dates, then the case's steps), so this never says ok on a PAC the app shows closed.
        found = participation.for_case(session, simulation, today).windows
        windows = sum(1 for w in found if w.process.kind == "pac" and w.status == "open")
    yield Count(
        f"{slug}: open PAC windows on the simulation",
        windows,
        windows > 0,
        "make demo-reset (make seed-demos if there is no simulation)",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the demo database's counts.")
    parser.add_argument("--public", action="store_true", help="a demo built from a public clone, without data/seia")
    args = parser.parse_args(argv)
    with DatabaseService().read() as session:
        found = counts(session, datetime.now(SANTIAGO).date(), public=args.public)
    for count in found:
        print(count.line())
    wrong = [c for c in found if not c.ok]
    if wrong:
        print(f"demo-check: {len(wrong)} of {len(found)} counts are wrong; the demo is not ready", file=sys.stderr)
        return 1
    print(f"demo-check: all {len(found)} counts are right")
    return 0


if __name__ == "__main__":
    sys.exit(main())
