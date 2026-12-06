"""Stored objects, content-addressed: one ``blob`` row per distinct file content.

A blob is identified by the SHA-256 of its bytes. ``key`` is the object key, stored so the layout can
change without recomputing it; ``etag`` is opaque because a multipart ETag is not an MD5; ``version_id`` is
``''`` for an unversioned bucket. ``document_file.blob_id`` points here once a file is downloaded.
"""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, UniqueConstraint, func
from sqlmodel import Field

from hif_db.models._base import Timestamped, id_field, one_of

BLOB_CONTENT_TYPES = (
    "application/pdf",
    "application/zip",
    "application/vnd.rar",
    "application/xml",
    "text/html",
    "text/plain",
    "text/tab-separated-values",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "application/vnd.openxmlformats-officedocument",
    "application/vnd.oasis.opendocument",
    "application/vnd.google-earth.kmz",
    "application/octet-stream",
)
# The key is the content address of the blob's own hash (hif_documents.storage.blob_key), never another's.
BLOB_KEY_OF_SHA256 = "key = 'blobs/sha256/' || substr(sha256, 1, 2) || '/' || substr(sha256, 3, 2) || '/' || sha256"


class Blob(Timestamped, table=True):
    """One stored object, keyed by the SHA-256 of its content."""

    __tablename__ = "blob"
    __table_args__ = (
        UniqueConstraint("sha256"),
        UniqueConstraint("key"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_hex"),
        CheckConstraint("bytes >= 0", name="bytes_non_negative"),
        CheckConstraint(BLOB_KEY_OF_SHA256, name="key_is_content_address"),
        one_of("content_type", BLOB_CONTENT_TYPES, "content_type"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    sha256: str = Field(max_length=64)
    key: str
    bytes: int = Field(sa_type=BigInteger)
    content_type: str = Field(max_length=100)
    etag: str = Field(max_length=200)  # opaque: a multipart ETag is not an MD5
    version_id: str = Field(default="", max_length=200)  # '' when the bucket is unversioned
    verified_at: datetime = Field(
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
