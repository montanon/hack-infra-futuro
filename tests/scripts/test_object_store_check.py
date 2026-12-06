"""HIF-164: demo-up stops before building anything when the titular's uploads have nowhere to go."""

from pathlib import Path

import pytest
from botocore.exceptions import EndpointConnectionError

from hif_documents.settings import ObjectStoreSettings, S3CompatibleSettings
from hif_documents.storage import MemoryObjectStore, ObjectStore, StoredObject
from scripts.object_store_check import problems

S3_VARS = ("OBJECT_STORE_KIND", "S3_ENDPOINT_URL", "S3_BUCKET", "S3_REGION")


@pytest.fixture(autouse=True)
def no_store_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in S3_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # no .env to read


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

    def unreachable(key: str) -> StoredObject:
        raise EndpointConnectionError(endpoint_url=f"http://127.0.0.1:9/{key}")

    def down(_: ObjectStoreSettings) -> ObjectStore:
        store = MemoryObjectStore()
        monkeypatch.setattr(store, "head", unreachable)
        return store

    assert problems(store_for=down) == ["the object store (s3-compatible) does not answer: EndpointConnectionError"]


def test_a_configured_store_that_answers_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    _compatible(monkeypatch)

    def up(settings: ObjectStoreSettings) -> ObjectStore:
        assert isinstance(settings, S3CompatibleSettings)
        return MemoryObjectStore()  # answers a missing key with ObjectNotFoundError, as S3 does

    assert problems(store_for=up) == []
