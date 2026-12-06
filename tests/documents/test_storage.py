"""The object-store contract, run against the in-memory store and the S3 adapter (on moto), and the settings."""

import hashlib
import io
from collections.abc import Iterator
from datetime import timedelta

import boto3
import pytest
from moto import mock_aws
from pydantic import ValidationError

from hif_documents.settings import (
    MemorySettings,
    S3CompatibleSettings,
    S3Settings,
    load_object_store_settings,
    make_object_store,
    object_store_from_settings,
)
from hif_documents.storage import (
    MULTIPART_THRESHOLD,
    MemoryObjectStore,
    ObjectNotFoundError,
    ObjectStore,
    S3ObjectStore,
    blob_key,
)

BUCKET = "test-documents"
PDF = "application/pdf"


@pytest.fixture(params=["memory", "s3"])
def store(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[ObjectStore]:
    if request.param == "memory":
        yield MemoryObjectStore()
        return
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")  # moto's fake credentials
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield S3ObjectStore(client, BUCKET)


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _put(store: ObjectStore, content: bytes, key: str = "k/one") -> object:
    return store.put(key, io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF)


def test_blob_key_shards_by_hash_prefix() -> None:
    h = "ab" + "cd" + "0" * 60
    assert blob_key(h) == f"blobs/sha256/ab/cd/{h}"


@pytest.mark.parametrize("bad", ["", "AB" * 32, "a" * 63, "g" * 64, "a" * 65])
def test_blob_key_rejects_anything_but_lowercase_hex_sha256(bad: str) -> None:
    with pytest.raises(ValueError, match="sha256"):
        blob_key(bad)


def test_put_then_head_then_open_round_trips(store: ObjectStore) -> None:
    content = b"%PDF-1.7 synthetic body"
    stored = store.put("k/one", io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF)
    assert stored.key == "k/one"
    assert stored.bytes == len(content)
    assert stored.version_id == ""
    assert store.head("k/one") == stored
    with store.open("k/one") as handle:
        assert handle.read() == content


def test_put_if_absent_second_call_is_not_created(store: ObjectStore) -> None:
    content = b"same bytes"
    first, created_first = store.put_if_absent(
        "k/two", io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF
    )
    second, created_second = store.put_if_absent(
        "k/two", io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF
    )
    assert (created_first, created_second) == (True, False)
    assert first == second


def test_put_if_absent_refuses_a_foreign_object_under_the_key(store: ObjectStore) -> None:
    content, truncated = b"the whole file", b"the whole"
    _put(store, truncated, "k/same")  # something else already sits at this address
    with pytest.raises(ValueError, match="holds"):
        store.put_if_absent("k/same", io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF)


def test_wrong_sha256_is_refused(store: ObjectStore) -> None:
    content = b"some bytes"
    with pytest.raises(ValueError, match=r"sha256|match"):
        store.put("k/bad", io.BytesIO(content), size=len(content), sha256=_digest(b"other"), content_type=PDF)


def test_wrong_size_is_refused(store: ObjectStore) -> None:
    content = b"some bytes"
    with pytest.raises(ValueError, match="bytes"):
        store.put("k/bad", io.BytesIO(content), size=len(content) + 1, sha256=_digest(content), content_type=PDF)


def test_head_of_missing_key_raises_object_not_found(store: ObjectStore) -> None:
    with pytest.raises(ObjectNotFoundError):
        store.head("nope")


def test_open_of_missing_key_raises_object_not_found(store: ObjectStore) -> None:
    with pytest.raises(ObjectNotFoundError):
        store.open("nope")


def test_presigned_url_carries_the_encoded_download_name(store: ObjectStore) -> None:
    _put(store, b"x")
    url = store.presign_get("k/one", expires=timedelta(minutes=5), download_name="informe año.pdf")
    assert "informe%20a%C3%B1o.pdf" in url or "informe%2520a%25C3%25B1o.pdf" in url


def test_payload_above_the_multipart_threshold_round_trips(store: ObjectStore) -> None:
    content = b"\x00" * (MULTIPART_THRESHOLD + 6 * 1024 * 1024)
    stored = store.put("k/big", io.BytesIO(content), size=len(content), sha256=_digest(content), content_type=PDF)
    assert stored.bytes == len(content)
    with store.open("k/big") as handle:
        assert hashlib.sha256(handle.read()).hexdigest() == _digest(content)


def test_a_payload_of_exactly_the_threshold_round_trips(store: ObjectStore) -> None:
    content = b"\x02" * MULTIPART_THRESHOLD  # the boundary: multipart, so no whole-object checksum is sent
    _put(store, content, "k/edge")
    with store.open("k/edge") as f:
        assert hashlib.sha256(f.read()).hexdigest() == _digest(content)


def test_s3_big_payload_took_the_multipart_path() -> None:
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        s3 = S3ObjectStore(client, BUCKET)
        content = b"\x01" * (MULTIPART_THRESHOLD + 1024)
        stored = _put(s3, content, "k/big")
        assert getattr(stored, "etag", "").endswith("-2")  # S3's multipart ETag is "<md5>-<parts>"


def test_settings_without_a_kind_fail_instead_of_reaching_a_dev_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("OBJECT_STORE_KIND", "S3_ENDPOINT_URL", "S3_BUCKET", "S3_REGION"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir("/")
    with pytest.raises(ValidationError):
        load_object_store_settings()
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3-compatible")
    with pytest.raises(ValidationError):  # nor does a kind without its endpoint, bucket and region
        load_object_store_settings()


def test_settings_s3_compatible_reads_the_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3-compatible")
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://s3:9000")
    monkeypatch.setenv("S3_BUCKET", "dev-docs")
    monkeypatch.setenv("S3_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")  # never the host's ~/.aws profile
    settings = load_object_store_settings()
    assert isinstance(settings, S3CompatibleSettings)
    assert settings.s3_endpoint_url == "http://s3:9000"
    assert isinstance(make_object_store(settings), S3ObjectStore)


def test_settings_s3_needs_bucket_and_region(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir("/")
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3")
    monkeypatch.delenv("S3_BUCKET", raising=False)
    monkeypatch.delenv("S3_REGION", raising=False)
    with pytest.raises(ValidationError):
        load_object_store_settings()
    monkeypatch.setenv("S3_BUCKET", "prod-docs")
    monkeypatch.setenv("S3_REGION", "sa-east-1")
    settings = load_object_store_settings()
    assert isinstance(settings, S3Settings)
    assert isinstance(make_object_store(settings), S3ObjectStore)


def test_settings_memory_builds_the_memory_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "memory")
    assert isinstance(load_object_store_settings(), MemorySettings)
    assert isinstance(object_store_from_settings(), MemoryObjectStore)


def test_settings_unknown_kind_fails_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "gcs")
    with pytest.raises(ValidationError):
        load_object_store_settings()
