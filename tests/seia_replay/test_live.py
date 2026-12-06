"""HIF-248: playing a real expediente live, step by step, with its documents' PDFs.

Synthetic manifests and synthetic PDFs in the private repo's layout, so these run in CI. The play
commits one transaction per document (the role screens see each step), so the database tests use a
committed service and remove what they wrote.
"""

import uuid
from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import Engine
from sqlmodel import col

from hif_db.models import (
    Blob,
    CaseEvent,
    CitizenObservation,
    Document,
    DocumentFile,
    Expediente,
    Icsara,
    ParseRun,
    ParticipationProcess,
    Party,
    Project,
    SeiaCase,
)
from hif_db.service import DatabaseService
from hif_documents.storage import MemoryObjectStore
from platform_api.services import case_documents, cases, participation
from platform_api.services.seia_fsm_gen import Event, State
from scripts.seia_replay import live
from scripts.seia_replay.manifest import read_case
from scripts.seia_replay.replay import CASES, Case, CaseReport, Outcome, replay
from scripts.seia_replay.seed import SeedError, Window
from tests.seia_replay.manifests import DIA_HAPPY, write_manifest

SEIA_ID = "100"
ADENDA_NO = 6


def _pdf(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"%PDF-1.4\n" + uuid.uuid4().bytes + b"\n%%EOF\n")
    return path


@pytest.fixture
def data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A DIA's record, with files for the DIA (two PDFs and a zip), the Adenda, and nothing else."""
    monkeypatch.setitem(CASES, SEIA_ID, Case("Synthetic DIA", "dia", Outcome.FAVOURABLE, "synthetic"))
    root = write_manifest(tmp_path, f"{SEIA_ID}.txt", DIA_HAPPY)
    folder = root / "docs" / SEIA_ID / "evaluacion"
    _pdf(folder / "001_Declaración_de_impacto_ambiental" / "documento.pdf")
    _pdf(folder / "001_Declaración_de_impacto_ambiental" / "adjuntos" / "Anexo_1.pdf")
    (folder / "001_Declaración_de_impacto_ambiental" / "adjuntos" / "Anexo_2.zip").write_bytes(b"PK")
    (folder / "002_Resolución_de_Admisibilidad").mkdir(parents=True)
    (folder / "002_Resolución_de_Admisibilidad" / "error.pdf").write_bytes(b"<html>not a pdf</html>")
    _pdf(folder / f"{ADENDA_NO:03d}_Adenda" / "Adenda.pdf")
    return root


def test_each_document_gets_its_own_kernel_steps_and_its_pdfs(data: Path) -> None:
    docs = read_case(data, SEIA_ID)
    beats = live.beats(data, SEIA_ID, docs, replay(SEIA_ID, docs, "dia", Outcome.FAVOURABLE))

    assert [b.doc.no for b in beats] == list(range(1, 10))
    assert [len(b.steps) for b in beats] == [1, 1, 1, 1, 0, 1, 1, 1, 1]
    assert beats[0].steps[0].event is Event.FILE_DIA
    assert [p.name for p in beats[0].files] == ["Anexo_1.pdf", "documento.pdf"]  # PDFs only, sorted
    assert [p.name for p in beats[1].files] == ["error.pdf"]  # checked when uploaded, not here
    assert [b.doc.no for b in beats if b.files] == [1, 2, ADENDA_NO]


def test_a_document_of_a_tab_has_no_files_though_its_number_has_a_folder(data: Path) -> None:
    [dia] = [d for d in read_case(data, SEIA_ID) if d.no == 1]
    tab = replace(dia, group="pac", group_kind="Participación")

    [beat] = live.beats(data, SEIA_ID, [tab], CaseReport(SEIA_ID))

    assert (beat.steps, beat.files) == ((), ())  # a tab's row 1 is not the index's 001 folder


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    service = DatabaseService(engine=engine)
    with service.transaction() as s:
        project = Project(key=f"seia:{SEIA_ID}", name="Synthetic")
        s.add(project)
        s.flush()
        s.add(Expediente(project_id=project.id, seia_id=int(SEIA_ID), name="Synthetic DIA"))
        project_id = project.id
    try:
        yield service
    finally:
        expedientes = select(col(Expediente.id)).where(col(Expediente.project_id) == project_id)
        case_ids = select(col(SeiaCase.id)).where(col(SeiaCase.expediente_id).in_(expedientes))
        with service.transaction() as s:
            # The log is append-only (HIF-106): removing this test's history skips triggers for this delete only.
            s.connection().exec_driver_sql("SET LOCAL session_replication_role = replica")
            s.execute(delete(CaseEvent).where(col(CaseEvent.case_id).in_(case_ids)))
        with service.transaction() as s:
            documents = select(col(Document.id)).where(col(Document.expediente_id).in_(expedientes))
            blob_ids = list(
                s.scalars(select(col(DocumentFile.blob_id)).where(col(DocumentFile.document_id).in_(documents)))
            )
            s.execute(delete(Icsara).where(col(Icsara.expediente_id).in_(expedientes)))
            windows = select(col(ParticipationProcess.id)).where(
                col(ParticipationProcess.expediente_id).in_(expedientes)
            )
            s.execute(delete(CitizenObservation).where(col(CitizenObservation.participation_process_id).in_(windows)))
            s.execute(delete(ParticipationProcess).where(col(ParticipationProcess.expediente_id).in_(expedientes)))
            s.execute(delete(ParseRun).where(col(ParseRun.blob_id).in_(blob_ids)))
            s.execute(delete(DocumentFile).where(col(DocumentFile.document_id).in_(documents)))
            s.execute(delete(Blob).where(col(Blob.id).in_(blob_ids)))
            s.execute(delete(Document).where(col(Document.expediente_id).in_(expedientes)))
            s.execute(delete(SeiaCase).where(col(SeiaCase.expediente_id).in_(expedientes)))
            s.execute(delete(Party).where(col(Party.expediente_id).in_(expedientes)))
            s.execute(delete(Expediente).where(col(Expediente.project_id) == project_id))
            s.execute(delete(Project).where(col(Project.id) == project_id))


def test_the_play_takes_every_replayed_step_on_a_new_simulation_with_the_acts_dates(
    db: DatabaseService, data: Path
) -> None:
    report = live.play(db, MemoryObjectStore(), data, SEIA_ID, live.open_live(db, SEIA_ID), pace=0)

    with db.read() as s:
        case = cases.get_case(s, report.case_id)
        assert (case.mode, case.state) == ("simulation", State.RCA_FAVOURABLE.value)
        simulation = s.get(Expediente, case.expediente_id)
        real = s.scalars(select(Expediente).where(col(Expediente.seia_id) == int(SEIA_ID))).one()
        assert simulation is not None
        assert (simulation.origin, simulation.project_id, simulation.seia_id) == ("platform", real.project_id, None)
        assert cases.find_case(s, expediente_id=real.id, mode="replay") is None  # the real one is untouched
        rows = cases.history(s, case.id)
    assert rows[0].kind == "assumption"
    steps = rows[1:]
    assert len(steps) == report.steps == 8
    assert all(r.kind == "step" and r.legal_source for r in steps)
    assert steps[0].occurred_at is not None
    assert steps[0].occurred_at.date() == date(2024, 2, 1)  # the DIA's filing date, not today


def test_the_play_uploads_each_documents_pdfs_and_marks_the_adenda(db: DatabaseService, data: Path) -> None:
    report = live.play(db, MemoryObjectStore(), data, SEIA_ID, live.open_live(db, SEIA_ID), pace=0)

    assert (report.uploaded, report.not_pdf) == (3, 1)
    with db.read() as s:
        listed = case_documents.list_for_case(s, report.case_id)
    kinds = {item.upload.file.original_name: item.upload.document.attributes["kind"] for item in listed}
    assert kinds == {"documento.pdf": "other", "Anexo_1.pdf": "other", "Adenda.pdf": "adenda"}


def test_a_second_play_on_the_same_case_adds_nothing(db: DatabaseService, data: Path) -> None:
    store = MemoryObjectStore()
    first = live.play(db, store, data, SEIA_ID, live.open_live(db, SEIA_ID), pace=0)

    again = live.play(db, store, data, SEIA_ID, first.case_id, pace=0)

    assert again.case_id == first.case_id
    with db.read() as s:
        assert len(cases.history(s, first.case_id)) == 9
        assert len(case_documents.list_for_case(s, first.case_id)) == 3


def test_until_stops_before_the_first_document_after_that_day_and_a_rerun_continues(
    db: DatabaseService, data: Path
) -> None:
    store = MemoryObjectStore()
    case_id = live.open_live(db, SEIA_ID)
    first = live.play(db, store, data, SEIA_ID, case_id, pace=0, until=date(2024, 3, 10), files=False)

    with db.read() as s:
        assert cases.get_case(s, first.case_id).state == State.AWAITING_ADENDA.value
        assert case_documents.list_for_case(s, first.case_id) == []  # no files asked for
    rest = live.play(db, store, data, SEIA_ID, case_id, pace=0)
    with db.read() as s:
        assert cases.get_case(s, rest.case_id).state == State.RCA_FAVOURABLE.value


def test_the_play_refuses_aws_s3(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], data: Path
) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3")
    monkeypatch.setenv("S3_BUCKET", "a-deployed-bucket")
    monkeypatch.setenv("S3_REGION", "us-east-1")

    assert live.main(["--data", str(data), SEIA_ID]) == 2
    assert "AWS" in capsys.readouterr().err


def test_the_play_refuses_a_checkout_without_the_record(tmp_path: Path) -> None:
    assert live.main(["--data", str(tmp_path), "kimal"]) == 2


def test_documents_with_no_file_are_listed_and_each_beat_that_acts_waits_the_pace(
    monkeypatch: pytest.MonkeyPatch, db: DatabaseService, data: Path
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("time.sleep", waits.append)
    said: list[str] = []

    report = live.play(db, MemoryObjectStore(), data, SEIA_ID, live.open_live(db, SEIA_ID), pace=1.5, say=said.append)

    assert report.without_files == [3, 4, 5, 7, 8, 9]
    assert waits == [1.5] * 8  # every document but #5, a notice with no step and no file
    assert any("#3: " in line and "no file in data/seia" in line for line in said)


def test_a_case_not_opened_for_this_play_gets_nothing(db: DatabaseService, data: Path) -> None:
    with db.transaction() as s:
        real = s.scalars(select(Expediente).where(col(Expediente.seia_id) == int(SEIA_ID))).one()
        other = cases.open_case(s, mode="simulation", state=State.TO_BE_FILED, expediente_id=real.id).id

    with pytest.raises(SeedError, match="not a live play"):
        live.play(db, MemoryObjectStore(), data, SEIA_ID, other, pace=0)

    with db.read() as s:
        assert case_documents.list_for_case(s, other) == []
        assert cases.history(s, other) == []


def test_the_command_line_plays_steps_only_up_to_the_day_given(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], db: DatabaseService, data: Path
) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "memory")
    monkeypatch.setattr(live, "DatabaseService", lambda: db)

    status = live.main(["--data", str(data), "--no-files", "--pace", "0", "--until", "2024-03-10", SEIA_ID])

    out = capsys.readouterr().out
    assert status == 0
    assert "in awaiting_adenda" in out
    assert "0 files uploaded" in out


PAC = {SEIA_ID: (Window("pac", None, date(2024, 2, 5), date(2024, 3, 1)),)}


def test_a_vecino_sends_one_observation_while_the_records_pac_is_open(db: DatabaseService, data: Path) -> None:
    case_id = live.open_live(db, SEIA_ID, windows=PAC)
    said: list[str] = []

    report = live.play(db, MemoryObjectStore(), data, SEIA_ID, case_id, pace=0, files=False, say=said.append)
    again = live.play(db, MemoryObjectStore(), data, SEIA_ID, case_id, pace=0, files=False)

    assert (report.observations, again.observations) == (1, 0)
    assert any("2024-02-05: a vecino sent an observation" in line for line in said)  # the admission's day
    with db.read() as s:
        [window] = participation.for_case(s, case_id, date(2024, 2, 20)).windows
        sent = s.scalars(
            select(CitizenObservation).where(col(CitizenObservation.participation_process_id) == window.process.id)
        ).all()
    assert (window.process.kind, window.observations, len(sent)) == ("pac", 1, 1)


def test_no_observation_when_the_record_has_no_citizen_window(db: DatabaseService, data: Path) -> None:
    report = live.play(db, MemoryObjectStore(), data, SEIA_ID, live.open_live(db, SEIA_ID, windows={}), pace=0)

    assert report.observations == 0
