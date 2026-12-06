"""The public demo (J-03): what a clone without the private data/seia submodule seeds, from the corpus alone.

The same code paths as ``seed.seed_case``, minus the replay: the record's documents are private, so there is no
replay case. Each demo gets the ICSARA rounds the corpus locates in its index, their gold keys (no SEA text), its
real participation windows and its simulation.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.orm import Session

from scripts.seia_replay.chapters import CHAPTER_TITLES
from scripts.seia_replay.manifest import SANTIAGO, Doc
from scripts.seia_replay.seed import (
    GOLD,
    KIMAL,
    SIMULATIONS,
    ST5,
    WINDOWS,
    SeedError,
    _expediente,
    _icsara,
    _observations,
    _simulation,
    _window,
)

# Every fact from the corpus. Kimal's round-1 ICSARA is its index row 219, 2024-01-29
# (benchmark-kimal-lo-aguirre.md, timeline, read from e-SEIA 2026-12-05); its document type is the ICSARA
# template's title (expediente-anatomy.md). The observations are the gold's keys, chapters and numbers only, as
# in the full seed: no SEA text. ST5's ICSARA index rows are not in the corpus: ST5 gets its windows, no round.
PUBLIC_ICSARAS: Mapping[str, Sequence[Doc]] = {
    KIMAL: (
        Doc(
            part="evaluacion",
            group="",
            group_kind="",
            no=219,
            doc_type="Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones (ICSARA)",
            date=datetime(2024, 1, 29, tzinfo=SANTIAGO),
        ),
    ),
    ST5: (),
}


@dataclass(frozen=True)
class PublicSeedReport:
    """What the public seed wrote for one demo: no replay case, as the record's steps are private."""

    expediente: str
    icsara_rounds: int
    observations: int
    windows: int
    simulation_case_id: int


def seed_public(
    session: Session,
    expediente: str,
    *,
    today: date | None = None,
    fresh_simulation: bool = False,
) -> PublicSeedReport:
    """Seed ``expediente`` from the corpus alone (``PUBLIC_ICSARAS``, ``WINDOWS``, ``GOLD``), inside the
    caller's transaction: its ICSARA rounds and their gold keys and its real windows on the snapshot's
    expediente, and its simulation, by the same code paths as ``seed_case``."""
    if expediente not in PUBLIC_ICSARAS:
        raise SeedError(f"expediente {expediente} has no public demo; public: {', '.join(PUBLIC_ICSARAS)}")
    stored = _expediente(session, expediente)
    observations = 0
    for sequence, doc in enumerate(PUBLIC_ICSARAS[expediente], start=1):
        icsara = _icsara(session, stored.id, sequence, doc)
        if (path := GOLD.get((expediente, sequence))) is not None:
            observations += _observations(session, icsara, path, CHAPTER_TITLES.get((expediente, sequence), {}))
    for window in WINDOWS.get(expediente, ()):
        _window(session, stored.id, window)
    simulation = _simulation(
        session,
        stored,
        SIMULATIONS[expediente],
        today or datetime.now(SANTIAGO).date(),
        fresh=fresh_simulation,
    )
    return PublicSeedReport(
        expediente=expediente,
        icsara_rounds=len(PUBLIC_ICSARAS[expediente]),
        observations=observations,
        windows=len(WINDOWS.get(expediente, ())),
        simulation_case_id=simulation,
    )
