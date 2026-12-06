"""HIF-164: demo-up stops before building anything when the titular's uploads have nowhere to go."""

from contextlib import AbstractContextManager
from pathlib import Path
from typing import BinaryIO

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from hif_documents.settings import ObjectStoreSettings, S3CompatibleSettings
from hif_documents.storage import MemoryObjectStore, ObjectStore
from scripts.object_store_check import problems

S3_VARS = ("OBJECT_STORE_KIND", "S3_ENDPOINT_URL", "S3_BUCKET", "S3_REGION")


@pytest.fixture(autouse=True)
def no_store_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in S3_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # no .env to read


def _probe_raises(monkeypatch: pytest.MonkeyPatch, error: Exception) -> ObjectStore:
    store = MemoryObjectStore()

    def probe(key: str) -> AbstractContextManager[BinaryIO]:
        raise error

    monkeypatch.setattr(store, "open", probe)
    return store


def _compatible(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3-compatible")
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("S3_BUCKET", "hif-documents")
    monkeypatch.setenv("S3_REGION", "us-east-1")


def test_no_store_configured_fails_and_names_the_setting() -> None:
    assert problems() == ["no object store configured: OBJECT_STORE_KIND unset or invalid"]


def test_a_half_configured_store_names_what_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "s3-compatible")

    assert problems() == ["no object store configured: S3_BUCKET, S3_ENDPOINT_URL, S3_REGION unset or invalid"]


def test_the_in_memory_store_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORE_KIND", "memory")

    assert problems() == ["OBJECT_STORE_KIND=memory keeps uploads in the API process and loses them on restart"]


def test_a_store_that_does_not_answer_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _compatible(monkeypatch)

    def down(_: ObjectStoreSettings) -> ObjectStore:
        return _probe_raises(monkeypatch, EndpointConnectionError(endpoint_url="http://127.0.0.1:9"))

    assert problems(store_for=down) == ["the object store (s3-compatible) does not answer: EndpointConnectionError"]


def test_a_missing_bucket_fails_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    _compatible(monkeypatch)
    no_bucket = ClientError({"Error": {"Code": "NoSuchBucket", "Message": "x"}}, "GetObject")

    def bucketless(_: ObjectStoreSettings) -> ObjectStore:
        return _probe_raises(monkeypatch, no_bucket)

    assert problems(store_for=bucketless) == [
        "the bucket S3_BUCKET names does not exist: run compose's s3-init, or fix S3_BUCKET"
    ]


def test_a_malformed_endpoint_fails_without_a_traceback(monkeypatch: pytest.MonkeyPatch) -> None:
    _compatible(monkeypatch)
    monkeypatch.setenv("S3_ENDPOINT_URL", "not a url")

    assert problems() == ["the object store (s3-compatible) does not answer: ValueError"]


def test_a_configured_store_that_answers_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    _compatible(monkeypatch)

    def up(settings: ObjectStoreSettings) -> ObjectStore:
        assert isinstance(settings, S3CompatibleSettings)
        return MemoryObjectStore()  # answers a missing key with ObjectNotFoundError, as S3 does

    assert problems(store_for=up) == []
