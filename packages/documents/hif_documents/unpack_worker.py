"""An archive's unpack run: docparse's /unpack → member blobs and member files (HIF-173, design D8).

An archive blob (ZIP or RAR) gets one ``parse_run`` per docparse unpack engine (``docparse_output`` and
config, with ``operation: unpack``). The worker claims it like a parse run and:

1. streams the archive to ``/unpack`` and writes docparse's answer to a temporary file;
2. checks the answer (``unpack.open_unpacked``: manifest first, every member's bytes hash to their name);
3. stores each distinct member's bytes once, as a blob keyed by its sha256 (put-if-absent, so a member
   shared by several archives is uploaded once);
4. in one fenced transaction: finishes the run (``partial`` when docparse lists ``complete: false``), keeps
   the manifest on it, and, under every file that holds the archive, upserts one ``document_file`` per
   member (``storage = 'archive'``, keyed on ``member_key``). A member a later unpack no longer lists is
   marked retired by that run, never deleted. Skipped members live in the manifest only.

An incomplete listing (``complete: false``) retires nothing: it cannot tell a removed member from an unreadable
one. A copy of the archive filed after the unpack gets its members from the stored manifest when the queue is
next filled (``file_new_copies``). docparse's errors end, retry or release the run exactly as for a parse.
"""

import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from sqlalchemy import select, update
from sqlalchemy.orm import Session, aliased
from sqlmodel import col

from hif_db.models import Blob, DocumentFile, ParseRun
from hif_db.repositories import BlobRepository, ParseRunRepository
from hif_db.service import DatabaseService
from hif_documents import sniff
from hif_documents.docparse import Engine, Unpacker
from hif_documents.runs import Claimed, InconsistentError, RunOutcome
from hif_documents.storage import ObjectStore, blob_key
from hif_documents.unpack import OPERATION, Member, Unpacked, engine_of, open_unpacked, read_manifest

ARCHIVES = (sniff.ZIP, sniff.RAR)
Member_ = aliased(DocumentFile)  # a member row, beside the archive file it belongs to
INCOMPLETE = "incomplete_archive"  # the run's error when docparse could read only part of the archive


def unpack_engine(version: Engine) -> Engine:
    """The engine an unpack run is queued under, from docparse's ``/version``."""
    return engine_of(str(version.engine["docparse_output"]), version.config_sha256)


def queue_archives(session: Session, version: Engine) -> int:
    """Queue an unpack for every archive blob without one under docparse's current unpack engine."""
    engine = unpack_engine(version)
    blob_ids = list(session.scalars(select(col(Blob.id)).where(col(Blob.content_type).in_(ARCHIVES))))
    file_new_copies(session)
    return ParseRunRepository(session).queue(
        blob_ids,
        engine=dict(engine.engine),
        engine_sha256=engine.engine_sha256,
        config_sha256=engine.config_sha256,
        schema_version=1,
    )


class ArchiveUnpack:
    def __init__(self, db: DatabaseService, store: ObjectStore, unpacker: Unpacker) -> None:
        self._db = db
        self._store = store
        self._unpacker = unpacker

    def run(self, claimed: Claimed) -> RunOutcome:
        """Unpack the claimed archive and store its members; docparse's errors are raised to the caller."""
        started = datetime.now(UTC)
        with tempfile.TemporaryDirectory(prefix="unpack-") as tmp:
            answer = Path(tmp) / "unpack.zip"
            with self._store.open(claimed.blob_key) as body:
                self._unpacker.unpack(body, size=claimed.blob_bytes, sha256=claimed.blob_sha256, into=answer)
            with open_unpacked(answer) as unpacked:
                engine = unpacked.manifest.engine
                if (engine.engine_sha256, engine.config_sha256) != (claimed.engine_sha256, claimed.config_sha256):
                    raise InconsistentError("engine_changed")  # docparse was upgraded after this run was queued
                blobs = self._store_members(unpacked, Path(tmp))
            duration_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)
            return self._record(claimed, unpacked, blobs, duration_ms)

    def _store_members(self, unpacked: Unpacked, tmp: Path) -> list[Blob]:
        """Each distinct included member's bytes, put once into the object store; their blob rows."""
        blobs = []
        for sha in dict.fromkeys(m.sha256 for m in unpacked.manifest.included):
            local = tmp / sha
            with unpacked.member(sha) as data, local.open("wb") as out:
                while block := data.read(1 << 20):
                    out.write(block)
            content_type = sniff.sniff(local)
            size = local.stat().st_size
            with local.open("rb") as data:
                stored, _ = self._store.put_if_absent(
                    blob_key(sha), data, size=size, sha256=sha, content_type=content_type
                )
            local.unlink()
            blobs.append(
                Blob(
                    sha256=sha,
                    key=stored.key,
                    bytes=stored.bytes,
                    content_type=content_type,
                    etag=stored.etag,
                    version_id=stored.version_id,
                )
            )
        return blobs

    def _record(self, claimed: Claimed, unpacked: Unpacked, blobs: Sequence[Blob], duration_ms: int) -> RunOutcome:
        manifest = unpacked.manifest
        status = "ok" if manifest.complete else "partial"
        with self._db.transaction() as session:
            written = ParseRunRepository(session).finish(
                claimed.run_id,
                claimed.attempts,
                status=status,
                pages=[],
                chunks=[],
                paginated=False,
                truncated=False,
                page_count=0,
                duration_ms=duration_ms,
                errors=[] if manifest.complete else [INCOMPLETE],
            )
            if not written:
                return RunOutcome(claimed.run_id, "fenced")
            session.execute(
                update(ParseRun).where(col(ParseRun.id) == claimed.run_id).values(manifest=dict(manifest.raw))
            )
            BlobRepository(session).upsert_many(list(blobs))
            parents = _files_holding(session, claimed.blob_id)
            members = _write_members(session, parents, claimed.run_id, manifest.included, complete=manifest.complete)
        return RunOutcome(claimed.run_id, status, members=members)


def file_new_copies(session: Session) -> int:
    """Members for archive files filed after their blob was unpacked, from the blob's latest stored manifest.

    The unpack run is per blob, so a copy of an archive imported later never gets a run of its own."""
    bare = (
        select(DocumentFile)
        .join(Blob, col(Blob.id) == col(DocumentFile.blob_id))
        .where(col(Blob.content_type).in_(ARCHIVES), col(DocumentFile.parent_file_id).is_(None))
        .where(~select(col(Member_.id)).where(col(Member_.parent_file_id) == col(DocumentFile.id)).exists())
    )
    written = 0
    for parent in list(session.scalars(bare)):
        run = session.scalars(
            select(ParseRun)
            .where(col(ParseRun.blob_id) == parent.blob_id, col(ParseRun.status).in_(("ok", "partial")))
            .where(col(ParseRun.manifest).is_not(None), col(ParseRun.engine)["operation"].astext == OPERATION)
            .order_by(col(ParseRun.id).desc())
            .limit(1)
        ).first()
        if run is not None and run.manifest is not None:
            included = read_manifest(run.manifest).included
            written += _write_members(session, [parent], run.id, included, complete=True)
    return written


def _files_holding(session: Session, blob_id: int) -> list[DocumentFile]:
    return list(session.scalars(select(DocumentFile).where(col(DocumentFile.blob_id) == blob_id)))


def _write_members(
    session: Session, parents: Sequence[DocumentFile], run_id: int, included: Sequence[Member], *, complete: bool
) -> int:
    """Under each parent: one member file per listed member. A complete listing retires the members it no longer
    lists; an incomplete one cannot tell a removed member from an unreadable one, so it retires nothing."""
    blob_ids = dict(
        session.execute(
            select(col(Blob.sha256), col(Blob.id)).where(col(Blob.sha256).in_({m.sha256 for m in included}))
        ).all()
    )
    listed = {m.key: m for m in included}  # a path listed twice with the same bytes is one member
    written = 0
    for parent in parents:
        existing: dict[str, DocumentFile] = {}
        for f in session.scalars(select(DocumentFile).where(col(DocumentFile.parent_file_id) == parent.id)):
            if f.member_key is not None:  # always set on a member (CHECK member_key_iff_member)
                existing[f.member_key] = f
        for key, member in listed.items():
            row = existing.get(key) or DocumentFile(
                document_id=parent.document_id,
                storage="archive",
                path=f"file:{parent.id}!{key}",
                parent_file_id=parent.id,
                member_key=key,
            )
            row.member_name = member.path
            row.original_name = PurePosixPath(member.path).name
            row.sha256, row.bytes, row.blob_id = member.sha256, member.bytes, blob_ids[member.sha256]
            row.media_type = member.media_type
            row.extracted_by_parse_run_id, row.retired_by_parse_run_id = run_id, None
            session.add(row)
            written += 1
        for key, row in existing.items():
            if complete and key not in listed and row.retired_by_parse_run_id is None:
                row.retired_by_parse_run_id = run_id  # no longer listed: kept, never deleted
    session.flush()
    return written
