"""Unpack an untrusted archive into content-addressed members (HIF-153, ADR-0032).

e-SEIA ships ZIP and RAR archives of hundreds of files, too many to parse in one call. ``unpack`` expands one
safely and returns a manifest: every entry with its normalized path, and the bytes of each member ``/parse``
supports, named by sha256. The storage worker keeps each member as its own blob and parses it on its own.

Safety:
- ZIP is read with ``zipfile``, which decodes the CP437 and UTF-8 names e-SEIA's archives use. RAR and 7z go
  through libarchive's ``bsdtar`` in its own process, killed when it passes a limit or the deadline.
- No entry escapes: absolute paths, ``..``, links and device files are listed and skipped, never written.
- The expanded total and the number of entries are bounded while expanding (413 ``too_large``); a member larger
  than ``max_member_bytes`` is listed and skipped. Archives inside archives are unpacked to ``max_depth``.
- An encrypted archive is 400 ``encrypted``; one that cannot be read at all is 400 ``unparseable``.
"""

import hashlib
import os
import re
import shutil
import stat
import subprocess
import time
import unicodedata
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

from hif_docparse import sniff
from hif_docparse.engine import EncryptedError, EngineError, UnparseableError

CHUNK = 1024 * 1024
_ENCRYPTED_HINTS = ("encrypt", "passphrase", "password")
_DRIVE = re.compile(r"[A-Za-z]:(/|$)")
_STDERR_TAIL = 64 * 1024


class TooLargeError(EngineError):
    kind = "too_large"


class UnpackTimeoutError(EngineError):
    kind = "timeout"


@dataclass(frozen=True)
class Limits:
    max_total_bytes: int = 2 * 1024**3
    max_entries: int = 5000
    max_member_bytes: int = 200 * 1024 * 1024
    max_depth: int = 3
    timeout_s: float = 600.0


@dataclass
class Member:
    """One entry of the archive. ``included``: its bytes are in ``members/<sha256>``."""

    path: str
    bytes: int
    sha256: str | None = None
    media_type: str | None = None
    parseable: bool = False
    included: bool = False
    skipped_reason: str | None = None


@dataclass
class Result:
    members: list[Member] = field(default_factory=list)
    complete: bool = True  # False when the archive was damaged part way and only some entries were read

    def manifest(self) -> list[dict[str, object]]:
        return [asdict(member) for member in self.members]


@dataclass
class _Budget:
    limits: Limits
    deadline: float
    total: int = 0
    entries: int = 0

    def entry(self) -> None:
        self.entries += 1
        if self.entries > self.limits.max_entries:
            raise TooLargeError(f"the archive has more than {self.limits.max_entries} entries")
        self.check_time()

    def add(self, size: int) -> None:
        self.total += size
        if self.total > self.limits.max_total_bytes:
            raise TooLargeError(f"the archive expands past {self.limits.max_total_bytes} bytes")

    def check_time(self) -> None:
        if time.monotonic() > self.deadline:
            raise UnpackTimeoutError("unpacking took too long")


def unpack(archive: Path, kind: sniff.Kind, out_dir: Path, limits: Limits) -> Result:
    """Expand ``archive`` (a ``sniff.ARCHIVES`` kind) into ``out_dir/members``; ``out_dir`` must be empty."""
    members_dir = out_dir / "members"
    members_dir.mkdir(parents=True)
    unpacker = _Unpacker(members_dir, _Budget(limits, deadline=time.monotonic() + limits.timeout_s), Result())
    unpacker.expand(archive, kind, prefix="", depth=1, staging=out_dir / "staging")
    return unpacker.result


@dataclass
class _Unpacker:
    members_dir: Path
    budget: _Budget
    result: Result

    def expand(self, archive: Path, kind: sniff.Kind, *, prefix: str, depth: int, staging: Path) -> None:
        staging.mkdir(parents=True)
        try:
            if kind is sniff.ZIP:
                entries = _zip_entries(archive, staging, self.budget, self.result)
            else:
                entries = _bsdtar_entries(archive, staging, self.budget, self.result)
            for name, file, reason in entries:
                path = prefix + name
                if file is None:
                    self.result.members.append(Member(path=path, bytes=0, skipped_reason=reason))
                else:
                    self.place(file, path, depth=depth, staging=staging)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def place(self, file: Path, path: str, *, depth: int, staging: Path) -> None:
        member = Member(path=path, bytes=file.stat().st_size, sha256=_sha256(file))
        self.result.members.append(member)
        nested = sniff.archive_kind(file)
        if nested is not None:
            member.media_type = nested.media_type
            if depth >= self.budget.limits.max_depth:
                member.skipped_reason = "nested archive past the depth limit"
            else:
                member.skipped_reason = "archive: its entries follow"
                inner = staging / f"n{len(self.result.members)}"
                try:
                    self.expand(file, nested, prefix=path + "/", depth=depth + 1, staging=inner)
                except EncryptedError:
                    member.skipped_reason = "nested archive encrypted"
                except UnparseableError:  # one damaged inner archive (or a broken docx sniffed as one) is not fatal
                    member.skipped_reason = "nested archive damaged"
                    self.result.complete = False
            file.unlink(missing_ok=True)
            return
        try:
            member.media_type = sniff.sniff_file(file).media_type
            member.parseable = True
        except sniff.UnsupportedError:
            member.skipped_reason = "unsupported format"
            file.unlink(missing_ok=True)
            return
        target = self.members_dir / str(member.sha256)
        if target.exists():
            file.unlink()
        else:
            file.rename(target)
        member.included = True


Entry = tuple[str, Path | None, str | None]  # normalized name, the extracted file or None, why it was skipped


def _zip_entries(archive: Path, staging: Path, budget: _Budget, result: Result) -> Iterator[Entry]:
    try:
        opened = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        raise UnparseableError("the archive is damaged") from exc
    with opened:
        infos = opened.infolist()
        if any(info.flag_bits & 0x1 for info in infos):
            raise EncryptedError("the archive is encrypted")
        for index, info in enumerate(infos):
            if info.is_dir():
                continue
            budget.entry()
            name = normalize(info.filename)
            mode = info.external_attr >> 16
            if name is None:
                yield _printable(info.filename), None, "unsafe path"
            elif stat.S_IFMT(mode) not in {0, stat.S_IFREG}:  # zipfile writes bare permissions, with no type
                yield name, None, "not a regular file"
            elif info.file_size > budget.limits.max_member_bytes:
                yield name, None, "member too large"
            else:
                target = staging / f"z{index}"
                reason = _copy_member(opened, info, target, budget)
                if reason is not None:
                    result.complete = result.complete and reason != "damaged"
                yield (name, None, reason) if reason else (name, target, None)


def _copy_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo, target: Path, budget: _Budget) -> str | None:
    """Copy one member, counting the bytes actually inflated (a declared size can lie)."""
    written = 0
    try:
        with archive.open(info) as source, target.open("wb") as out:
            while chunk := source.read(CHUNK):
                if written + len(chunk) > budget.limits.max_member_bytes:
                    written = -1
                    break
                written += len(chunk)
                budget.add(len(chunk))
                out.write(chunk)
                budget.check_time()
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, NotImplementedError):
        budget.total -= max(written, 0)
        target.unlink(missing_ok=True)
        return "damaged"
    if written < 0:  # skipped: give back the bytes it had counted, so it does not use up the total
        budget.total -= target.stat().st_size
        target.unlink(missing_ok=True)
        return "member too large"
    return None


def _bsdtar_entries(archive: Path, staging: Path, budget: _Budget, result: Result) -> Iterator[Entry]:
    binary = shutil.which("bsdtar")
    if binary is None:
        raise UnparseableError("RAR and 7z need bsdtar (libarchive), which is not installed")
    out = staging / "x"
    out.mkdir()
    env = {"PATH": os.environ.get("PATH", ""), "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"}
    log = staging / "bsdtar.log"  # a file, not a pipe: thousands of warnings would fill a pipe and hang bsdtar
    with (
        log.open("wb") as stderr,
        subprocess.Popen(  # noqa: S603  a fixed argv on the resolved binary
            [binary, "-x", "--no-same-owner", "--no-same-permissions", "-f", str(archive), "-C", str(out)],
            stdout=subprocess.DEVNULL,
            stderr=stderr,
            env=env,
        ) as process,
    ):
        try:
            _watch(process, out, budget)
        except BaseException:
            process.kill()
            raise
    with log.open("rb") as handle:
        handle.seek(max(log.stat().st_size - _STDERR_TAIL, 0))
        tail = handle.read().decode("utf-8", "replace").lower()
    _own(out)
    files = sorted(p for p in out.rglob("*") if not p.is_dir() or p.is_symlink())
    if process.returncode != 0:
        if any(hint in tail for hint in _ENCRYPTED_HINTS):
            raise EncryptedError("the archive is encrypted")
        if not files:
            raise UnparseableError("the archive is damaged")
        result.complete = False  # bsdtar refused some entries (a "..", a write through a link): not listed
    sizes = {file: file.lstat().st_size for file in files}
    budget.add(sum(sizes.values()))  # all of it is on disk now, before any nested archive expands
    for file in files:
        budget.entry()
        raw = os.fsdecode(file.relative_to(out))
        name = normalize(raw)
        if name is None:
            yield _printable(raw), None, "unsafe path"
        elif file.is_symlink() or not file.is_file():
            yield name, None, "not a regular file"
        elif sizes[file] > budget.limits.max_member_bytes:
            yield name, None, "member too large"
        else:
            yield name, file, None


def _own(out: Path) -> None:
    """Make every extracted file readable and every directory removable: archives can carry mode 000."""
    for root, dirs, names in os.walk(out):
        for name in dirs:
            path = Path(root) / name
            if not path.is_symlink():
                path.chmod(0o700)
        for name in names:
            path = Path(root) / name
            if not path.is_symlink():
                path.chmod(0o600)


def _watch(process: subprocess.Popen[bytes], out: Path, budget: _Budget) -> None:
    """Wait for bsdtar, killing it when the expanded size or entry count passes its limit, or time runs out."""
    while process.poll() is None:
        total, count = 0, 0
        for root, dirs, names in os.walk(out):
            count += len(dirs) + len(names)  # directories count too: a million empty ones is a bomb
            for name in names:
                try:
                    total += os.lstat(os.path.join(root, name)).st_size  # noqa: PTH118  os.walk gives strings
                except FileNotFoundError:  # bsdtar replaced it as we looked
                    continue
        if budget.total + total > budget.limits.max_total_bytes:
            raise TooLargeError(f"the archive expands past {budget.limits.max_total_bytes} bytes")
        if budget.entries + count > budget.limits.max_entries:
            raise TooLargeError(f"the archive has more than {budget.limits.max_entries} entries")
        budget.check_time()
        time.sleep(0.05)


def normalize(name: str) -> str | None:
    """An entry's path as the manifest gives it: NFC, ``/`` separators, no leading ``./``. None when it could
    escape (absolute, ``..``, a drive letter) or is empty. Part of ``docparse_output``: changing it re-keys members."""
    text = unicodedata.normalize("NFC", name.replace("\\", "/"))
    if text.startswith("/") or _DRIVE.match(text) or _printable(text) != text:  # undecodable bytes: unsafe
        return None
    parts = [part for part in PurePosixPath(text).parts if part not in {"", "."}]
    if not parts or ".." in parts:
        return None
    return "/".join(parts)


def _printable(name: str) -> str:
    """A name that JSON can carry: bytes that were not valid UTF-8 become U+FFFD."""
    return name.encode("utf-8", "replace").decode("utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
