"""The object-store port and its adapters: S3 (AWS or S3-compatible) and in-memory (tests).

Files are full PDFs (the largest is 162 MB), so everything streams: `put` takes a file object and
`open` hands one back; nothing here reads a whole object into memory except `MemoryObjectStore`.
Keys are content addressed (`blob_key`), so writing the same key twice writes the same bytes.
"""

import base64
import hashlib
import io
import re
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, BinaryIO, Protocol, cast
from urllib.parse import quote

from boto3.s3.transfer import TransferConfig
from botocore.exceptions import ClientError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from mypy_boto3_s3.client import S3Client

MULTIPART_THRESHOLD = 64 * 1024 * 1024
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")
_NOT_FOUND_CODES = frozenset({"404", "NoSuchKey", "NotFound"})
_LOST_RACE_CODES = frozenset({"PreconditionFailed", "ConditionalRequestConflict"})


def blob_key(sha256: str) -> str:
    """The content-addressed key of a blob: `blobs/sha256/<h[0:2]>/<h[2:4]>/<h>`."""
    if not _SHA256_HEX.fullmatch(sha256):
        raise ValueError("sha256 must be 64 lower-case hex characters")
    return f"blobs/sha256/{sha256[0:2]}/{sha256[2:4]}/{sha256}"


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    bytes: int
    etag: str
    version_id: str  # "" when the bucket is unversioned


class ObjectNotFoundError(Exception):
    """No object exists under the key."""


class ObjectStore(Protocol):
    def put(self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str) -> StoredObject:
        """Store `data` under `key`; ValueError when the bytes do not match `size` and `sha256`."""
        ...

    def put_if_absent(
        self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str
    ) -> tuple[StoredObject, bool]:
        """Store only when the key is free; returns the object and whether this call created it."""
        ...

    def open(self, key: str) -> AbstractContextManager[BinaryIO]:
        """Stream the object's bytes; ObjectNotFoundError when absent."""
        ...

    def head(self, key: str) -> StoredObject:
        """The object's metadata; ObjectNotFoundError when absent."""
        ...

    def presign_get(self, key: str, *, expires: timedelta, download_name: str) -> str:
        """A time-limited download URL that names the file `download_name`."""
        ...


def _content_disposition(download_name: str) -> str:
    return f"attachment; filename*=UTF-8''{quote(download_name, safe='')}"


def _error_code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))


class S3ObjectStore:
    """S3 or an S3-compatible server, through a boto3 client."""

    def __init__(self, client: "S3Client", bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def put(self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str) -> StoredObject:
        _verify_stream(data, size, sha256)
        extra: dict[str, str] = {"ContentType": content_type}
        if size < MULTIPART_THRESHOLD:  # s3transfer goes multipart at size >= threshold
            # Single part: S3 itself rejects the upload when the bytes do not hash to `sha256`.
            extra["ChecksumSHA256"] = _b64_digest(sha256)
        self._client.upload_fileobj(
            data,
            self._bucket,
            key,
            ExtraArgs=extra,
            Config=TransferConfig(multipart_threshold=MULTIPART_THRESHOLD, multipart_chunksize=MULTIPART_THRESHOLD),
        )
        stored = self._verified(key, size)
        # Multipart: S3 takes no whole-object SHA-256, so the server cannot check the digest, and the file
        # could have changed between `_verify_stream` and the upload. Read the stored object back and hash it;
        # on a mismatch, remove it so the content address never holds other bytes.
        if size >= MULTIPART_THRESHOLD and self._stored_sha256(key) != sha256:
            self._client.delete_object(Bucket=self._bucket, Key=key)
            raise ValueError("the uploaded bytes do not match the declared sha256")
        return stored

    def put_if_absent(
        self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str
    ) -> tuple[StoredObject, bool]:
        try:
            return _same_size(self.head(key), size), False
        except ObjectNotFoundError:
            pass
        if size >= MULTIPART_THRESHOLD:
            # (`put` verifies the stream.) No conditional multipart upload: for a content-addressed key a lost race rewrites the same bytes.
            return self.put(key, data, size=size, sha256=sha256, content_type=content_type), True
        _verify_stream(data, size, sha256)
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentLength=size,
                ContentType=content_type,
                ChecksumSHA256=_b64_digest(sha256),
                IfNoneMatch="*",
            )
        except ClientError as error:
            if _error_code(error) in _LOST_RACE_CODES:
                return self._verified(key, size), False  # someone stored the same content first: fine
            if _error_code(error) in {"BadDigest", "XAmzContentSHA256Mismatch"}:
                raise ValueError("the bytes do not match the declared sha256 or size") from error
            raise
        return self._verified(key, size), True

    def open(self, key: str) -> AbstractContextManager[BinaryIO]:
        try:
            body = self._client.get_object(Bucket=self._bucket, Key=key)["Body"]
        except ClientError as error:
            if _error_code(error) in _NOT_FOUND_CODES:
                raise ObjectNotFoundError(key) from error
            raise

        @contextmanager
        def _stream() -> "Iterator[BinaryIO]":
            try:
                # StreamingBody has the read/close surface callers use; it is not a BinaryIO subclass.
                yield cast("BinaryIO", body)
            finally:
                body.close()

        return _stream()

    def head(self, key: str) -> StoredObject:
        try:
            response = self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as error:
            if _error_code(error) in _NOT_FOUND_CODES:
                raise ObjectNotFoundError(key) from error
            raise
        return StoredObject(
            key=key,
            bytes=response["ContentLength"],
            etag=response["ETag"].strip('"'),
            version_id=response.get("VersionId", ""),
        )

    def presign_get(self, key: str, *, expires: timedelta, download_name: str) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self._bucket,
                "Key": key,
                "ResponseContentDisposition": _content_disposition(download_name),
            },
            ExpiresIn=int(expires.total_seconds()),
        )

    def _verified(self, key: str, size: int) -> StoredObject:
        return _same_size(self.head(key), size)

    def _stored_sha256(self, key: str) -> str:
        digest = hashlib.sha256()
        with self.open(key) as body:
            while chunk := body.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()


def _same_size(stored: StoredObject, size: int) -> StoredObject:
    """An object already under a content-addressed key must be the declared content: a different size means
    a truncated or foreign object, never something to record as this blob."""
    if stored.bytes != size:
        raise ValueError(f"{stored.key} holds {stored.bytes} bytes but {size} were declared")
    return stored


def _verify_stream(data: BinaryIO, size: int, sha256: str) -> None:
    """Hash the stream in chunks, then rewind it: a wrong size or digest is refused before any upload.

    Needs a seekable stream (a file or BytesIO); it costs one extra local read, never a whole-file buffer.
    """
    digest = hashlib.sha256()
    count = 0
    while chunk := data.read(1024 * 1024):
        digest.update(chunk)
        count += len(chunk)
    data.seek(0)
    if count != size:
        raise ValueError(f"got {count} bytes but {size} were declared")
    if digest.hexdigest() != sha256:
        raise ValueError("the bytes do not match the declared sha256")


def _b64_digest(sha256: str) -> str:
    return base64.b64encode(bytes.fromhex(sha256)).decode("ascii")


class MemoryObjectStore:
    """In-process store for tests; verifies size and sha256 like the real one."""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str) -> StoredObject:
        content = data.read()
        if len(content) != size:
            raise ValueError(f"got {len(content)} bytes but {size} were declared")
        if hashlib.sha256(content).hexdigest() != sha256:
            raise ValueError("the bytes do not match the declared sha256")
        self._objects[key] = (content, content_type)
        return self.head(key)

    def put_if_absent(
        self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str
    ) -> tuple[StoredObject, bool]:
        if key in self._objects:
            return _same_size(self.head(key), size), False
        return self.put(key, data, size=size, sha256=sha256, content_type=content_type), True

    def open(self, key: str) -> AbstractContextManager[BinaryIO]:
        if key not in self._objects:
            raise ObjectNotFoundError(key)

        @contextmanager
        def _stream() -> "Iterator[BinaryIO]":
            with io.BytesIO(self._objects[key][0]) as buffer:
                yield buffer

        return _stream()

    def head(self, key: str) -> StoredObject:
        if key not in self._objects:
            raise ObjectNotFoundError(key)
        content = self._objects[key][0]
        return StoredObject(
            key=key, bytes=len(content), etag=hashlib.md5(content, usedforsecurity=False).hexdigest(), version_id=""
        )

    def presign_get(self, key: str, *, expires: timedelta, download_name: str) -> str:  # noqa: ARG002  # memory URLs never expire
        return f"memory://{key}?name={quote(download_name, safe='')}"
