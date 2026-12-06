"""Play a real expediente live: its record, document by document, onto a new simulation case (HIF-248).

    uv run python -m scripts.seia_replay.live [--data PATH] [--pace SECONDS] [--until YYYY-MM-DD]
                                               [--no-files] [--case ID] SLUG|EXPEDIENTE

The seed (``seed.py``) writes a real expediente's whole history at once, onto its read-only replay case. This
plays it as it happened, for an audience: a new ``simulation`` case on its own platform expediente under the
real project (the real expediente and its replay case never change) starts where the record starts, and each
document of the record, oldest first, is one beat:

1. its PDFs, from the private submodule (``docs/<expediente>/evaluacion/<NNN>_<type>/`` for the evaluation
   index, ``docs/<expediente>/recursos/<appeal>_<NNN>_<type>/`` for an appeal), go to the case through
   ``case_documents.upload``, the titular's upload path: object store, ``document``, parse queue. The Adenda's
   are marked ``adenda``. A document of a tab (PAC, PCPI) has no folder of its own, and gets none;
2. the kernel steps the offline replay (``replay.replay``) took for it are taken on the case with
   ``cases.apply_event``, each with the document's date as ``occurred_at``, and the clock steps that lapsed
   before it first;
3. the first time a citizen participation window of the record (``seed.WINDOWS``, copied onto the live
   expediente when it opens) is open on the document's date, one demo observation is sent to it
   (``participation.submit``, dated that day), so the vecino's side has something to show;
4. one commit, then ``--pace`` seconds, so the vecino, evaluador and titular screens show each step.

The steps and files are keyed by document and by content, so ``--case N`` on a case already played continues
where it stopped (after ``--until``, or an interrupted run) and repeats nothing.

Local only: the PDFs are SEA's documents from the private submodule, so the play refuses AWS S3 (a deployed
bucket). It prints dates, numbers and kernel events, never a document type: some name communities or people.
"""

import argparse
import hashlib
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, ParticipationProcess
from hif_db.repositories.participation import ParticipationRepository
from hif_db.service import DatabaseService
from hif_documents.settings import S3Settings, load_object_store_settings, make_object_store
from hif_documents.storage import ObjectStore
from platform_api.services import case_documents, cases, participation
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.demos import DEMOS
from scripts.seia_replay.manifest import SANTIAGO, Doc, read_case
from scripts.seia_replay.replay import CASES, AcceptedStep, CaseReport, replay
from scripts.seia_replay.seed import WINDOWS, SeedError, Window, _expediente, _window

ROOT = Path(__file__).resolve().parents[2]
MODE = "simulation"
REASON = "reproducción en vivo del expediente real, documento por documento"
BUF = 1024 * 1024
# One citizen observation per play, so the vecino's side of the record is not empty. Plainly a demo's:
# no real person's words, and it says who sent it.
DEMO_OBSERVER = "demo-observer"
"""The scripted citizen the live replay files as: no real account (HIF-214)."""
OBSERVATION = (
    "Observación de demostración, enviada por la reproducción en vivo: ¿qué medidas tomará el proyecto para el "
    "ruido, el polvo y el tránsito de camiones durante la construcción, y cómo se informará a los vecinos?"
)


@dataclass(frozen=True)
class Beat:
    """One document of the record: the kernel steps it takes (the clock's first) and its PDFs."""

    doc: Doc
    steps: tuple[AcceptedStep, ...]
    files: tuple[Path, ...]


@dataclass
class PlayReport:
    case_id: int
    final: fsm.State  # the case's state when the play stopped
    documents: int = 0
    steps: int = 0  # kernel steps taken by this run
    uploaded: int = 0  # files recorded on the case by this run (a file already there is not counted)
    not_pdf: int = 0  # files named .pdf whose bytes are not a PDF (an error page saved by the download)
    too_large: int = 0
    observations: int = 0  # citizen observations this run sent (0 or 1)
    without_files: list[int] = field(default_factory=list)  # the record numbers of documents with no PDF to upload


def _files(data: Path, expediente: str, doc: Doc) -> tuple[Path, ...]:
    """The PDFs in the document's folder of the private submodule, by name; none for a tab's document (it has
    no folder of its own) or a document that was never downloaded."""
    if doc.part == "evaluacion" and not doc.group:
        parent, prefix = data / "docs" / expediente / "evaluacion", f"{doc.no:03d}_"
    elif doc.part == "recursos":
        parent, prefix = data / "docs" / expediente / "recursos", f"{doc.group}_{doc.no:03d}_"
    else:
        return ()
    folders = (
        [d for d in sorted(parent.iterdir()) if d.is_dir() and d.name.startswith(prefix)] if parent.is_dir() else []
    )
    pdfs = (p for folder in folders[:1] for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
    return tuple(sorted(pdfs, key=_by_name))


def _by_name(path: Path) -> tuple[str, str]:
    return path.name.lower(), str(path)


def beats(data: Path, expediente: str, docs: Sequence[Doc], report: CaseReport) -> list[Beat]:
    """Each document with the replay's steps for it. A clock step joins the next document's beat (it lapsed
    before that document); one that lapsed after the last document joins the last beat."""
    pending = list(report.steps)
    out: list[Beat] = []
    for doc in docs:
        taken: list[AcceptedStep] = []
        while pending and (pending[0].doc.part == "clock" or pending[0].doc is doc):
            step = pending.pop(0)
            taken.append(step)
            if step.doc is doc:
                break
        out.append(Beat(doc, tuple(taken), _files(data, expediente, doc)))
    if pending and out:
        last = out[-1]
        out[-1] = Beat(last.doc, (*last.steps, *pending), last.files)
    return out


def _key(expediente: str, doc: Doc, event: fsm.Event) -> str:
    """One step per document and event: a clock step's ``Doc`` is keyed by its event and day (replay.py)."""
    return f"live:{expediente}:{doc.part}:{doc.group or '-'}:{doc.no}:{event.value}"


def open_live(db: DatabaseService, expediente: str, windows: Mapping[str, Sequence[Window]] = WINDOWS) -> int:
    """A new simulation case at "to be filed", on a new platform expediente under the real project, with the
    real record's participation windows (their real dates)."""
    if expediente not in CASES:
        raise SeedError(f"unknown expediente {expediente}; known: {', '.join(CASES)}")
    with db.transaction() as session:
        real = _expediente(session, expediente)
        sim = Expediente(
            project_id=real.project_id,
            origin="platform",
            name=f"Reproducción en vivo: {CASES[expediente].name}",
            instrument=real.instrument,
        )
        session.add(sim)
        session.flush()
        for window in windows.get(expediente, ()):
            _window(session, sim.id, window)
        case = cases.open_case(
            session,
            mode=MODE,
            state=fsm.State.TO_BE_FILED,
            expediente_id=sim.id,
            assumption=cases.Assumption(REASON, f"live:{expediente}:{sim.id}"),
        )
        return case.id


def _received(path: Path) -> case_documents.Received:
    """The file as an upload; ``TooLargeError`` or ``NotAPdfError`` as the API would refuse it."""
    size = path.stat().st_size
    if size > case_documents.MAX_BYTES:
        raise case_documents.TooLargeError(path.name)
    handle = path.open("rb")
    if handle.read(len(case_documents.PDF_MAGIC)) != case_documents.PDF_MAGIC:
        handle.close()
        raise case_documents.NotAPdfError(path.name)
    handle.seek(0)
    digest = hashlib.sha256()
    while chunk := handle.read(BUF):
        digest.update(chunk)
    handle.seek(0)
    return case_documents.Received(handle, size, digest.hexdigest())


def _upload(db: DatabaseService, store: ObjectStore, case_id: int, beat: Beat, report: PlayReport) -> None:
    kind: case_documents.DocumentKind = (
        "adenda" if any(s.event is fsm.Event.FILE_ADENDA for s in beat.steps) else "other"
    )
    for path in beat.files:
        try:
            received = _received(path)
        except case_documents.NotAPdfError:
            report.not_pdf += 1
            continue
        except case_documents.TooLargeError:
            report.too_large += 1
            continue
        try:
            with db.read() as session:
                before = len(case_documents.list_for_case(session, case_id))
            case_documents.upload(db, store, case_id, received, name=path.name[:255], kind=kind)
            with db.read() as session:
                report.uploaded += len(case_documents.list_for_case(session, case_id)) - before
        finally:
            received.file.close()


def _step(db: DatabaseService, case_id: int, expediente: str, beat: Beat) -> int:
    """Take the beat's steps in one transaction; the number the case did not already have."""
    with db.transaction() as session:
        before = cases.get_case(session, case_id).version
        for step in beat.steps:
            cases.apply_event(
                session,
                case_id,
                step.event,
                step.actor,
                idempotency_key=_key(expediente, step.doc, step.event),
                facts=step.facts,
                system=step.actor in cases.SYSTEM_ACTORS,
                occurred_at=step.doc.date,
            )
        return cases.get_case(session, case_id).version - before


def _observation_key(expediente: str, case_id: int) -> str:
    return f"live:{expediente}:{case_id}:observation"


def _observed(db: DatabaseService, case_id: int, expediente: str) -> bool:
    """The case got the play's observation on an earlier run."""
    with db.read() as session:
        expediente_id = cases.get_case(session, case_id).expediente_id
        if expediente_id is None:
            return False
        found = ParticipationRepository(session).by_key(expediente_id, _observation_key(expediente, case_id))
        return found is not None


def _observe(db: DatabaseService, case_id: int, expediente: str, beat: Beat) -> bool:
    """Send the play's observation to the first citizen window open on the document's date; False if none is."""
    day = beat.doc.date.astimezone(SANTIAGO).date()
    with db.transaction() as session:
        expediente_id = cases.get_case(session, case_id).expediente_id
        windows = session.scalars(
            select(ParticipationProcess)
            .where(col(ParticipationProcess.expediente_id) == expediente_id)
            .order_by(col(ParticipationProcess.opens_on))
        ).all()
        for window in windows:
            if window.kind not in participation.CITIZEN_KINDS or participation.status_on(window, day) != "open":
                continue
            try:
                participation.submit(
                    session,
                    case_id,
                    window.id,
                    text=OBSERVATION,
                    idempotency_key=_observation_key(expediente, case_id),
                    now=beat.doc.date,
                    filer_sub=DEMO_OBSERVER,
                )
            except participation.WindowNotOpenError:
                continue  # the SEA closed it by then (the case's history says so)
            return True
    return False


def _check_owned(session: Session, case_id: int, expediente: str) -> None:
    """``case_id`` must be a case ``open_live`` opened for this expediente: its seq-1 row is that assumption.
    Checked before any upload, so a wrong ``--case`` attaches nothing to another case."""
    case = cases.get_case(session, case_id)
    rows = cases.history(session, case_id)
    if case.mode != MODE or not rows or not rows[0].idempotency_key.startswith(f"live:{expediente}:"):
        raise SeedError(f"case {case_id} is not a live play of {expediente}: open one with no --case")


def play(
    db: DatabaseService,
    store: ObjectStore,
    data: Path,
    expediente: str,
    case_id: int,
    *,
    pace: float,
    until: date = date.max,
    files: bool = True,
    say: Callable[[str], None] = lambda _: None,
) -> PlayReport:
    """Play the record onto the simulation ``case_id`` (``open_live``), up to and including the day ``until``."""
    if expediente not in CASES:
        raise SeedError(f"unknown expediente {expediente}; known: {', '.join(CASES)}")
    meta = CASES[expediente]
    docs = read_case(data, expediente)
    plan = beats(data, expediente, docs, replay(expediente, docs, meta.kind, meta.rca))
    with db.read() as session:
        _check_owned(session, case_id, expediente)
    report = PlayReport(case_id, fsm.State.TO_BE_FILED)
    say(f"case {case_id}: {meta.name}, {len(plan)} documents")
    observed = _observed(db, case_id, expediente)
    for n, beat in enumerate(plan, start=1):
        if beat.doc.date.astimezone(SANTIAGO).date() > until:
            break
        report.documents += 1
        if not beat.files:
            report.without_files.append(beat.doc.no)
        if files:
            _upload(db, store, case_id, beat, report)
        taken = _step(db, case_id, expediente, beat)
        report.steps += taken
        if not observed and _observe(db, case_id, expediente, beat):
            observed, report.observations = True, 1
            say(f"[{n}/{len(plan)}] {beat.doc.date:%Y-%m-%d}: a vecino sent an observation")
        if taken or (files and beat.files):
            events = ", ".join(s.event.value for s in beat.steps) or "no step"
            files_note = f"{len(beat.files)} files" if beat.files else "no file in data/seia"
            say(f"[{n}/{len(plan)}] {beat.doc.date:%Y-%m-%d} #{beat.doc.no}: {events}; {files_note}")
            time.sleep(pace)
    with db.read() as session:
        report.final = fsm.State(cases.get_case(session, case_id).state)
    return report


def local_store() -> ObjectStore:
    """The object store the environment describes; ``SeedError`` for none, or for AWS S3 (a deployed bucket)."""
    try:
        settings = load_object_store_settings()
    except ValidationError as error:
        raise SeedError("the object store is not configured (OBJECT_STORE_KIND): start compose's s3") from error
    if isinstance(settings, S3Settings):
        raise SeedError("refusing AWS S3: a live play uploads private SEA documents, so it runs on a local store only")
    return make_object_store(settings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Play a real expediente live onto a new simulation case.")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "seia")
    parser.add_argument("--pace", type=float, default=2.0, help="seconds after each document that does something")
    parser.add_argument("--until", type=date.fromisoformat, default=date.max, help="the last day to play")
    parser.add_argument("--no-files", dest="files", action="store_false", help="take the steps, upload nothing")
    parser.add_argument("--case", type=int, help="continue a case this command opened")
    parser.add_argument("case_name", metavar="SLUG|EXPEDIENTE", help=f"one of {', '.join(DEMOS)}, or an expediente id")
    args = parser.parse_args(argv)
    expediente = DEMOS.get(args.case_name, args.case_name)
    try:
        read_case(args.data, expediente)
    except FileNotFoundError as error:
        print(f"{error}: check out the private data/seia submodule", file=sys.stderr)
        return 2
    started = datetime.now(SANTIAGO)
    try:
        store = local_store()
        db = DatabaseService()
        case_id = args.case if args.case is not None else open_live(db, expediente)
        report = play(
            db, store, args.data, expediente, case_id, pace=args.pace, until=args.until, files=args.files, say=print
        )
    except (SeedError, cases.CaseNotFoundError) as error:
        print(error, file=sys.stderr)
        return 2
    except (cases.StepRejectedError, cases.IdempotencyKeyReusedError, cases.StaleCaseError) as error:
        print(f"the case cannot take this record: {error}", file=sys.stderr)
        return 2
    print(
        f"case {report.case_id} in {report.final.value}: {report.documents} documents, {report.steps} steps, "
        f"{report.uploaded} files uploaded ({report.not_pdf} not a PDF, {report.too_large} too large, "
        f"{len(report.without_files)} documents with no file), {report.observations} observation sent, "
        f"{(datetime.now(SANTIAGO) - started).seconds} s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
