"""Load every demo, one demo, or start one over (HIF-155).

    uv run python -m scripts.seia_replay.demos [--data PATH] [--reset] [--public] [SLUG ...]

``--public`` (J-03) seeds a clone without the private submodule: ``PUBLIC_DEMOS`` only, from the corpus
alone (``public.seed_public``): no replay case, the ICSARA rounds the corpus locates, their gold keys, the real
windows and the simulation.

A demo is one benchmark case with its record in ``data/seia`` (``benchmark-cases.md``), seeded by
``seed.seed_case`` from the tables in ``seed.py``: the real expediente replayed through the kernel (steps the
kernel refuses are left out, as the replay reports), its ICSARA rounds and gold observations, its real
participation windows, and a simulation on its own platform expediente. No slug means every demo; one
transaction per demo, so a demo that fails (a missing record) leaves the others seeded, and the exit status says so.

**Which simulation is current.** The demo's simulation case with the highest id: the newest opened.
``--reset`` (``make demo-reset``) changes nothing that exists, because ``case_event`` is append-only (#105) and
a rehearsal's steps stay in the old case's history. It opens a fresh simulation expediente and case instead,
which gets the highest id. In ``GET /api/cases?mode=simulation`` that is the row with the highest ``id`` per
project. The list's order is newest step first, so a step on an old case (a stale tab) moves it up; do not
take its first row.
"""

import argparse
import sys
from collections.abc import Mapping
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import SeiaCase
from hif_db.service import DatabaseService
from platform_api.services import cases
from scripts.seia_replay.public import PUBLIC_ICSARAS, PublicSeedReport, seed_public
from scripts.seia_replay.replay import CASES
from scripts.seia_replay.seed import (
    CERRILLOS,
    EDCSCL11,
    KIMAL,
    ROOT,
    SIMULATIONS,
    ST5,
    SeedError,
    SeedReport,
    _expediente,
    seed_case,
    simulation_expedientes,
)

DEMOS: Mapping[str, str] = {"kimal": KIMAL, "cerrillos": CERRILLOS, "st5": ST5, "edcscl11": EDCSCL11}
# The demos a public clone seeds: those whose seed the corpus covers.
PUBLIC_DEMOS: Mapping[str, str] = {slug: seia_id for slug, seia_id in DEMOS.items() if seia_id in PUBLIC_ICSARAS}


def seed_demo(session: Session, data: Path, slug: str, *, reset: bool = False, today: date | None = None) -> SeedReport:
    """Seed one demo. ``reset`` opens a fresh simulation and leaves the old one as it is."""
    if slug not in DEMOS:
        raise SeedError(f"unknown demo {slug}; known: {', '.join(DEMOS)}")
    return seed_case(session, data, DEMOS[slug], today=today, fresh_simulation=reset)


def seed_public_demo(
    session: Session, slug: str, *, reset: bool = False, today: date | None = None
) -> PublicSeedReport:
    """Seed one demo from the corpus alone, for a clone without data/seia."""
    if slug not in PUBLIC_DEMOS:
        raise SeedError(f"{slug} has no public demo; public: {', '.join(PUBLIC_DEMOS)}")
    return seed_public(session, PUBLIC_DEMOS[slug], today=today, fresh_simulation=reset)


def current_simulation(session: Session, slug: str) -> int | None:
    """The demo's current simulation case: the newest one on any of its simulation expedientes."""
    expediente = DEMOS[slug]
    real = _expediente(session, expediente)
    ids = [e.id for e in simulation_expedientes(session, real, SIMULATIONS[expediente].name)]
    if not ids:
        return None
    return session.scalar(
        select(col(SeiaCase.id))
        .where(col(SeiaCase.expediente_id).in_(ids), col(SeiaCase.mode) == "simulation")
        .order_by(col(SeiaCase.id).desc())
        .limit(1)
    )


def _summary(slug: str, report: SeedReport) -> str:
    return (
        f"{slug}: {CASES[report.expediente].name} ({report.expediente}): replay case {report.case_id} in "
        f"{report.state.value}, {report.steps_taken} new of {report.steps_total} steps, {report.rejected} documents "
        f"refused by the kernel, {report.icsara_rounds} ICSARA rounds, {report.observations} gold observations, "
        f"{report.windows} participation windows; simulation case {report.simulation_case_id}"
    )


def _public_summary(slug: str, report: PublicSeedReport) -> str:
    return (
        f"{slug} (public): {CASES[report.expediente].name} ({report.expediente}): no replay case (its record is "
        f"private), {report.icsara_rounds} ICSARA rounds, {report.observations} gold observations (keys only), "
        f"{report.windows} participation windows; simulation case {report.simulation_case_id}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the demos: each benchmark case replayed and simulated.")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "seia")
    parser.add_argument("--reset", action="store_true", help="open a fresh simulation for each demo")
    parser.add_argument("--public", action="store_true", help="seed from the corpus alone, without data/seia")
    parser.add_argument("slugs", nargs="*", metavar="SLUG", help=f"one or more of {', '.join(DEMOS)}; none: all")
    args = parser.parse_args(argv)
    db = DatabaseService()
    failed = 0
    for slug in args.slugs or list(PUBLIC_DEMOS if args.public else DEMOS):
        try:
            with db.transaction() as session:
                if args.public:
                    print(_public_summary(slug, seed_public_demo(session, slug, reset=args.reset)))
                else:
                    print(_summary(slug, seed_demo(session, args.data, slug, reset=args.reset)))
        except SeedError as error:
            print(f"{slug}: {error}", file=sys.stderr)
            failed += 1
        except (cases.StepRejectedError, cases.IdempotencyKeyReusedError, cases.StaleCaseError) as error:
            # As in seed.main: the stored replay case is not the one this record replays onto; nothing kept.
            print(f"{slug}: the stored replay case cannot take this record: {error}", file=sys.stderr)
            failed += 1
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
