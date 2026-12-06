"""Upload the files of ``data/seia`` to the object store and record each distinct content as a ``blob``.

``index.csv`` lists every file with its size and SHA-256. Each file is hashed while streaming, so a damaged or
replaced file is reported, never stored. A content already in the bucket is not uploaded again, and a
second run uploads nothing and inserts nothing. Linking ``document_file.blob_id`` is the document
importer's job (HIF-98): it looks the blob up by the same SHA-256.
"""

import csv
import hashlib
from collections.abc import Collection, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from hif_db.models import Blob
from hif_db.repositories import BlobRepository
from hif_db.service import DatabaseService
from hif_documents.sniff import sniff
from hif_documents.storage import ObjectStore, blob_key

_CHUNK = 1024 * 1024
_BATCH = 500
_LFS_POINTER_HEAD = b"version https://git-lfs.github.com/spec/v1\n"


@dataclass(frozen=True, slots=True)
class IndexedFile:
    expediente: str
    path: Path  # relative to the data root
    bytes: int
    sha256: str


@dataclass(slots=True)
class SeiaImportReport:
    uploaded: int = 0
    already_stored: int = 0
    blobs_inserted: int = 0
    blobs_updated: int = 0
    blobs_unchanged: int = 0
    missing: list[str] = field(default_factory=list)  # listed in the index, not on disk
    mismatched: list[str] = field(default_factory=list)  # on disk, but not the size or hash the index lists
    # The index row hashed the file's Git LFS pointer, not the file; the file matches the pointer exactly.
    indexed_as_lfs_pointer: list[str] = field(default_factory=list)
    # The file on disk is still a Git LFS pointer (`git lfs pull` not run): never uploaded as if it were the file.
    unfetched_lfs: list[str] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"uploaded {self.uploaded}, already stored {self.already_stored}; blobs inserted {self.blobs_inserted}, "
            f"updated {self.blobs_updated}, unchanged {self.blobs_unchanged}; "
            f"missing {len(self.missing)}, mismatched {len(self.mismatched)}, "
            f"indexed as an LFS pointer {len(self.indexed_as_lfs_pointer)}, not fetched from LFS {len(self.unfetched_lfs)}"
        )


def read_index(root: Path, expedientes: Collection[str] = ()) -> Iterator[IndexedFile]:
    """The index's rows, each distinct content once (the first row that lists it), optionally for some
    expedientes only. Later rows with the same hash are not read again: their bytes are the same blob."""
    seen: set[str] = set()
    with (root / "index.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if expedientes and row["expediente"] not in expedientes:
                continue
            sha = row["sha256"].strip().lower()
            if sha in seen:
                continue
            seen.add(sha)
            yield IndexedFile(row["expediente"], Path(row["path"]), int(row["bytes"]), sha)


def import_seia(
    root: Path,
    store: ObjectStore,
    db: DatabaseService,
    expedientes: Collection[str] = (),
) -> SeiaImportReport:
    report = SeiaImportReport()
    pending: list[Blob] = []
    for item in read_index(root, expedientes):
        blob = _store(root, item, store, report)
        if blob is not None:
            pending.append(blob)
        if len(pending) >= _BATCH:
            _record(db, pending, report)
            pending = []
    if pending:
        _record(db, pending, report)
    return report


def _store(root: Path, item: IndexedFile, store: ObjectStore, report: SeiaImportReport) -> Blob | None:
    path = root / item.path
    if not path.is_file():
        report.missing.append(str(item.path))
        return None
    if _is_lfs_pointer(path):
        report.unfetched_lfs.append(str(item.path))
        return None
    size, sha = _hash(path)
    if (size, sha) != (item.bytes, item.sha256):
        if _lfs_pointer_digest(sha, size) != (item.bytes, item.sha256):
            report.mismatched.append(str(item.path))
            return None
        report.indexed_as_lfs_pointer.append(str(item.path))
    content_type = sniff(path)
    key = blob_key(sha)
    with path.open("rb") as data:
        stored, created = store.put_if_absent(key, data, size=size, sha256=sha, content_type=content_type)
    if created:
        report.uploaded += 1
    else:
        report.already_stored += 1
    return Blob(
        sha256=sha,
        key=stored.key,
        bytes=stored.bytes,
        content_type=content_type,
        etag=stored.etag,
        version_id=stored.version_id,
    )


def _hash(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def lfs_pointer(sha256: str, size: int) -> bytes:
    """The Git LFS pointer file for content with this hash and size (git-lfs spec v1)."""
    return f"version https://git-lfs.github.com/spec/v1\noid sha256:{sha256}\nsize {size}\n".encode()


def _is_lfs_pointer(path: Path) -> bool:
    with path.open("rb") as f:
        return f.read(len(_LFS_POINTER_HEAD)) == _LFS_POINTER_HEAD


def _lfs_pointer_digest(sha256: str, size: int) -> tuple[int, str]:
    """The (size, sha256) an index lists when it hashed the LFS pointer instead of the file: still an exact
    check, since the pointer names the file's own hash and size."""
    pointer = lfs_pointer(sha256, size)
    return len(pointer), hashlib.sha256(pointer).hexdigest()


def _record(db: DatabaseService, blobs: list[Blob], report: SeiaImportReport) -> None:
    with db.transaction() as session:
        result = BlobRepository(session).upsert_many(blobs)
    report.blobs_inserted += result.inserted
    report.blobs_updated += result.updated
    report.blobs_unchanged += result.unchanged
