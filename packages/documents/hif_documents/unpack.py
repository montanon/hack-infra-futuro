"""What docparse's ``POST /unpack`` returns (HIF-153, #158), read and checked (HIF-173).

The answer is a stored ZIP: ``manifest.json`` first, then one entry ``members/<sha256>`` per distinct
included member, named by the hash of its bytes. The manifest (schema version 1) lists every member,
skipped ones included, each with its ``path`` (NFC, ``/`` separators; a nested archive's entries carry
``outer.zip/inner.zip/x.pdf``). One archive can list a path twice, so a member is told apart by path and
bytes together. ``complete: false`` means the archive was damaged part way and only what could be read is listed.

Nothing here is trusted: every included member must be in the ZIP, and its bytes must hash to its name.
Errors are docparse's, mapped by ``docparse.DocparseError`` like ``/parse``'s (413 too_large, 415 not an
archive, 400 encrypted or unparseable, 504 retry, 503 busy).
"""

import hashlib
import json
import re
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from hif_documents.docparse import Engine

MANIFEST_SCHEMA = 1
MANIFEST_NAME = "manifest.json"
MEMBER_NAME = re.compile(r"^members/[0-9a-f]{64}$")
OPERATION = "unpack"  # part of the unpack's engine, so an unpack never shares a run key with a parse


class UnpackError(ValueError):
    """docparse's answer breaks the contract: an unknown schema, a missing member, bytes that do not hash to
    their name. The worker treats it like an unreadable body: retried, then failed."""


@dataclass(frozen=True, slots=True)
class Member:
    path: str
    bytes: int
    sha256: str
    media_type: str | None
    parseable: bool
    included: bool
    skipped_reason: str | None

    @property
    def key(self) -> str:
        """The member's key in its archive: its path and its bytes, so a path listed twice stays two members."""
        return hashlib.sha256(f"{self.path}\x00{self.sha256}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Manifest:
    engine: Engine
    complete: bool
    members: Sequence[Member]
    raw: Mapping[str, Any]  # as docparse sent it, kept on the run

    @property
    def included(self) -> list[Member]:
        return [m for m in self.members if m.included]


def engine_of(docparse_output: str, config_sha256: str) -> Engine:
    return Engine(engine={"docparse_output": docparse_output, "operation": OPERATION}, config_sha256=config_sha256)


def read_manifest(body: Mapping[str, Any]) -> Manifest:
    if body.get("schema_version") != MANIFEST_SCHEMA:
        raise UnpackError(f"manifest schema_version {body.get('schema_version')!r}, expected {MANIFEST_SCHEMA}")
    try:
        members = [
            Member(
                path=str(m["path"]),
                bytes=int(m["bytes"]),
                sha256=str(m["sha256"]),
                media_type=m.get("media_type"),
                parseable=bool(m.get("parseable", False)),
                included=bool(m["included"]),
                skipped_reason=m.get("skipped_reason"),
            )
            for m in body["members"]
        ]
        engine = engine_of(str(body["docparse_output"]), str(body["config_sha256"]))
        complete = bool(body["complete"])
    except (KeyError, TypeError, ValueError) as error:
        raise UnpackError(f"manifest is missing or mistypes {error}") from None
    for m in members:
        if m.included and not re.fullmatch(r"[0-9a-f]{64}", m.sha256):
            raise UnpackError(f"member {m.path!r} has no sha256")
    return Manifest(engine=engine, complete=complete, members=members, raw=dict(body))


class Unpacked:
    """An unpack's answer on disk: its manifest, and each included member's bytes by hash."""

    def __init__(self, archive: zipfile.ZipFile, manifest: Manifest) -> None:
        self._zip = archive
        self.manifest = manifest

    @contextmanager
    def member(self, sha256: str) -> Iterator[IO[bytes]]:
        with self._zip.open(f"members/{sha256}") as data:
            yield data


@contextmanager
def open_unpacked(path: Path) -> Iterator[Unpacked]:
    """Read and check docparse's ZIP; every member's bytes are hashed once here, before anything is stored."""
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as error:
        raise UnpackError(f"the unpack answer is not a ZIP: {error}") from None
    with archive:
        names = archive.namelist()
        if not names or names[0] != MANIFEST_NAME:
            raise UnpackError("the unpack answer does not start with manifest.json")
        unexpected = [n for n in names[1:] if not MEMBER_NAME.match(n)]
        if unexpected:
            raise UnpackError(f"unexpected entries in the unpack answer: {unexpected[:3]}")
        try:
            manifest = read_manifest(json.loads(archive.read(MANIFEST_NAME)))
        except json.JSONDecodeError as error:
            raise UnpackError(f"manifest.json is not JSON: {error}") from None
        present = {n.removeprefix("members/") for n in names[1:]}
        for sha in {m.sha256 for m in manifest.included}:
            if sha not in present:
                raise UnpackError(f"member {sha} is listed as included but not sent")
            if _sha256(archive, sha) != sha:
                raise UnpackError(f"member {sha} does not hash to its name")
        yield Unpacked(archive, manifest)


def _sha256(archive: zipfile.ZipFile, sha: str) -> str:
    digest = hashlib.sha256()
    with archive.open(f"members/{sha}") as data:
        for block in iter(lambda: data.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
