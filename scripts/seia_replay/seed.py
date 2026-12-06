"""Seed a real benchmark case into the database by replaying its record through the case service.

    uv run python -m scripts.seia_replay.seed [--data PATH] [expediente]

The default is Línea HVDC Kimal - Lo Aguirre (2160211381). Its expediente must already be loaded
from the public SEIA snapshot (`make import-seed`). The replay (HIF-103) decides which documents are kernel
steps; each step is then taken on a stored ``replay`` case with ``cases.apply_event``, never written
directly, under an idempotency key derived from the document, so a second run takes no new step.

It also records the case's ICSARA rounds (from the dated record) and, where the corpus gold covers a
round, its observations by key, chapter and number. The SEA's observation text stays in the private
submodule and is not loaded. The gold names no source organisations for Kimal, so no attributions.

Kimal's two citizen-participation (PAC) windows come from the corpus
(``.agents/skills/corpus/seia/benchmark-kimal-lo-aguirre.md``, second-hand): sent to PAC on
2023-11-13, with no closing date in the corpus (left null: "unscheduled"); reopened on 2024-11-27
after the Adenda, ending 2025-01-17 (the Plazos view). Both are closed.

For the live demo, Kimal also gets a simulation: its own expediente (origin ``platform``, no e-SEIA
id, under Kimal's project, so the real expediente never holds demo data), a ``simulation`` case
opened at ``admitted`` (an EIA with its PAC open) behind an assumption row, and a PAC window open
for 30 days from the first seeding.
"""

import argparse
import csv
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Expediente, Icsara, Observation, ParticipationProcess
from hif_db.service import DatabaseService
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.manifest import SANTIAGO, Doc, read_case
from scripts.seia_replay.replay import CASES, replay

ROOT = Path(__file__).resolve().parents[2]
KIMAL = "2160211381"
GOLD_DIR = ROOT / ".agents" / "skills" / "corpus" / "seia" / "gold"
# The corpus gold for each round we have one for: (expediente, ICSARA sequence) -> CSV.
GOLD: Mapping[tuple[str, int], Path] = {(KIMAL, 1): GOLD_DIR / "kimal-icsara1.csv"}
ICSARA_MARK = "(ICSARA)"
MODE = "replay"
SIMULATION_REASON = "simulación de demostración a partir del caso real"
SIMULATION_DAYS = 30


@dataclass(frozen=True)
class Window:
    """A participation window as the corpus gives it; a date it does not give stays None."""

    kind: str
    round: int | None
    opens_on: date | None
    closes_on: date | None


WINDOWS: Mapping[str, Sequence[Window]] = {
    KIMAL: (
        Window("pac", None, date(2023, 11, 13), None),
        Window("pac_new_round", 1, date(2024, 11, 27), date(2025, 1, 17)),
    )
}


@dataclass(frozen=True)
class Simulation:
    """A demo run beside a real case: its own platform expediente, named ``name``, opened at ``state``
    with an open PAC window. ``facts`` are the case's standing guard facts (the instrument's)."""

    name: str
    state: fsm.State
    facts: frozenset[str]


SIMULATIONS: Mapping[str, Simulation] = {
    # An en dash, as the project names it. admitted: an EIA with its PAC open, before any ICSARA.
    KIMAL: Simulation("Kimal \u2013 Lo Aguirre (simulación)", fsm.State.ADMITTED, frozenset({"is_eia"})),
}


class SeedError(RuntimeError):
    """The seed cannot run: its expediente or its record is missing."""


@dataclass
class SeedReport:
    expediente: str
    case_id: int
    state: fsm.State
    steps_taken: int  # steps this run recorded; 0 on a re-run
    steps_total: int
    rejected: int  # documents the kernel refused in the replay: left out, as the replay reports
    icsara_rounds: int
    observations: int
    windows: int
    simulation_case_id: int | None  # the demo case, for an expediente that has one


def _key(expediente: str, doc: Doc) -> str:
    return f"seed:{expediente}:{doc.part}:{doc.group or '-'}:{doc.no}"


def _source_ref(doc: Doc) -> str:
    return f"{doc.part}/{doc.group}/{doc.no}" if doc.group else f"{doc.part}/{doc.no}"


def _expediente(session: Session, seia_id: str) -> Expediente:
    found = session.scalars(select(Expediente).where(col(Expediente.seia_id) == int(seia_id))).first()
    if found is None:
        raise SeedError(f"expediente {seia_id} is not loaded: load the SEIA snapshot first (make import-seed)")
    return found


def _document(session: Session, expediente_id: int, doc: Doc) -> Document:
    ref = _source_ref(doc)
    found = session.scalars(
        select(Document).where(col(Document.expediente_id) == expediente_id, col(Document.source_ref) == ref)
    ).first()
    if found is not None:
        return found
    document = Document(
        expediente_id=expediente_id,
        source_ref=ref,
        part=doc.part,
        row_no=doc.no,
        generated_at=doc.date,
        attributes={"doc_type": doc.doc_type},
    )
    session.add(document)
    session.flush()
    return document


def _icsara(session: Session, expediente_id: int, sequence: int, doc: Doc) -> Icsara:
    found = session.scalars(
        select(Icsara).where(col(Icsara.expediente_id) == expediente_id, col(Icsara.sequence) == sequence)
    ).first()
    if found is not None:
        return found
    kind = "complementario" if "complementari" in doc.doc_type.lower() else "icsara"
    icsara = Icsara(
        expediente_id=expediente_id,
        document_id=_document(session, expediente_id, doc).id,
        sequence=sequence,
        kind=kind,
    )
    session.add(icsara)
    session.flush()
    return icsara


def _gold_rows(path: Path) -> list[tuple[str, str, str]]:
    """(obs_key, chapter, number) per gold row; the number is the key's last part, as printed."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [(r["obs_id"], r["chapter"], str(int(r["obs_id"].rsplit("-", 1)[1]))) for r in rows]


def _observations(session: Session, icsara: Icsara, gold: Path) -> int:
    """Add the gold's observations the round lacks; the number of distinct gold observations."""
    known = set(session.scalars(select(col(Observation.obs_key)).where(col(Observation.icsara_id) == icsara.id)))
    rows = _gold_rows(gold)
    for key, chapter, number in rows:
        if key not in known:
            known.add(key)  # a key repeated in the gold is added once
            session.add(Observation(icsara_id=icsara.id, obs_key=key, chapter_no=chapter, number=number))
    session.flush()
    return len({key for key, _, _ in rows})


def _window(session: Session, expediente_id: int, window: Window) -> ParticipationProcess:
    same_round = (
        col(ParticipationProcess.round).is_(None)
        if window.round is None
        else col(ParticipationProcess.round) == window.round
    )
    found = session.scalars(
        select(ParticipationProcess).where(
            col(ParticipationProcess.expediente_id) == expediente_id,
            col(ParticipationProcess.kind) == window.kind,
            same_round,
        )
    ).first()
    if found is not None:
        return found
    process = ParticipationProcess(
        expediente_id=expediente_id,
        kind=window.kind,
        round=window.round,
        opens_on=window.opens_on,
        closes_on=window.closes_on,
    )
    session.add(process)
    session.flush()
    return process


def _simulation(session: Session, real: Expediente, demo: Simulation, today: date) -> int:
    """The demo expediente, its case at an open PAC and the open window; the existing ones on a re-run."""
    sim = session.scalars(
        select(Expediente).where(
            col(Expediente.project_id) == real.project_id,
            col(Expediente.origin) == "platform",
            col(Expediente.name) == demo.name,
        )
    ).first()
    if sim is None:
        sim = Expediente(project_id=real.project_id, origin="platform", name=demo.name, instrument=real.instrument)
        session.add(sim)
        session.flush()
    window = _window(session, sim.id, Window("pac", None, today, today + timedelta(days=SIMULATION_DAYS)))
    if window.closes_on is not None and window.closes_on < today:
        # The demo window closed since the last seeding: reopen it from today. Demo data only;
        # the real expediente's windows are never moved.
        window.opens_on, window.closes_on = today, today + timedelta(days=SIMULATION_DAYS)
        session.flush()
    case = cases.find_case(session, expediente_id=sim.id, mode="simulation") or cases.open_case(
        session,
        mode="simulation",
        state=demo.state,
        expediente_id=sim.id,
        facts=demo.facts,
        assumption=cases.Assumption(SIMULATION_REASON, f"seed:simulation:{real.seia_id}"),
    )
    return case.id


def seed_case(
    session: Session,
    data: Path,
    expediente: str,
    gold: Mapping[tuple[str, int], Path] = GOLD,
    *,
    windows: Mapping[str, Sequence[Window]] = WINDOWS,
    simulations: Mapping[str, Simulation] = SIMULATIONS,
    today: date | None = None,
) -> SeedReport:
    """Replay ``expediente`` onto its stored replay case, inside the caller's transaction."""
    if expediente not in CASES:
        raise SeedError(f"unknown expediente {expediente}; known: {', '.join(CASES)}")
    meta = CASES[expediente]
    try:
        docs = read_case(data, expediente)
    except FileNotFoundError as error:
        raise SeedError(f"{error}: check out the private data/seia submodule") from error
    report = replay(expediente, docs, meta.kind, meta.rca)
    stored = _expediente(session, expediente)
    case = cases.find_case(session, expediente_id=stored.id, mode=MODE) or cases.open_case(
        session, mode=MODE, state=fsm.State.TO_BE_FILED, expediente_id=stored.id
    )
    before = case.version
    for step in report.steps:
        case = cases.apply_event(
            session,
            case.id,
            step.event,
            step.actor,
            idempotency_key=_key(expediente, step.doc),
            facts=step.facts,
            system=step.actor in cases.SYSTEM_ACTORS,
            occurred_at=step.doc.date,
        )
    rounds = [d for d in docs if d.part == "evaluacion" and ICSARA_MARK in d.doc_type]
    observations = 0
    for sequence, doc in enumerate(rounds, start=1):
        icsara = _icsara(session, stored.id, sequence, doc)
        if (path := gold.get((expediente, sequence))) is not None:
            observations += _observations(session, icsara, path)
    for window in windows.get(expediente, ()):
        _window(session, stored.id, window)
    demo = simulations.get(expediente)
    simulation = None if demo is None else _simulation(session, stored, demo, today or datetime.now(SANTIAGO).date())
    return SeedReport(
        expediente=expediente,
        case_id=case.id,
        state=fsm.State(case.state),
        steps_taken=case.version - before,
        steps_total=case.version,
        rejected=len(report.rejections),
        icsara_rounds=len(rounds),
        observations=observations,
        windows=len(windows.get(expediente, ())),
        simulation_case_id=simulation,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed a real benchmark case by replaying it through the kernel.")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "seia")
    parser.add_argument("expediente", nargs="?", default=KIMAL)
    args = parser.parse_args(argv)
    db = DatabaseService()
    try:
        with db.transaction() as session:
            report = seed_case(session, args.data, args.expediente)
    except SeedError as error:
        print(error, file=sys.stderr)
        return 2
    except (cases.StepRejectedError, cases.IdempotencyKeyReusedError, cases.StaleCaseError) as error:
        # The stored replay case is not the one this record replays onto (opened elsewhere, at
        # another state): nothing was kept.
        print(f"the stored replay case cannot take this record: {error}", file=sys.stderr)
        return 2
    print(
        f"{CASES[report.expediente].name} ({report.expediente}): case {report.case_id} in {report.state.value}, "
        f"{report.steps_taken} new of {report.steps_total} steps, {report.rejected} documents refused by the kernel, "
        f"{report.icsara_rounds} ICSARA rounds, {report.observations} gold observations, "
        f"{report.windows} participation windows, simulation case {report.simulation_case_id}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
