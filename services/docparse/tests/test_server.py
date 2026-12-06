"""The HTTP contract: what each failure returns, and that the service survives the document that broke it."""

import hashlib
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hif_docparse.contract import ParseResult
from hif_docparse.leg import Leg
from hif_docparse.server import build_app
from tests.conftest import scripted, settings, wait_until

Client = Callable[..., TestClient]


@pytest.fixture
def client() -> Iterator[Client]:
    clients: list[TestClient] = []

    def make(*, wait: bool = True, **overrides: object) -> TestClient:
        config = settings(**overrides)
        test_client = TestClient(build_app(config, Leg(config))).__enter__()
        clients.append(test_client)
        if wait:
            wait_until(lambda: test_client.get("/ready").status_code == 200)
        return test_client

    yield make
    for test_client in clients:
        test_client.__exit__(None, None, None)


def post(client: TestClient, body: bytes, **params: str | int) -> tuple[int, dict[str, Any], dict[str, str]]:
    response = client.post("/parse", content=body, params=params)
    return response.status_code, response.json(), dict(response.headers)


def test_parse_returns_pages_and_identity(client: Client) -> None:
    status, body, _ = post(client(), scripted("ok:3"))
    assert status == 200
    result = ParseResult.model_validate(body)
    assert result.source.media_type == "application/pdf"
    assert len(result.source.sha256) == 64
    assert result.source.bytes == len(scripted("ok:3"))
    assert [p.page_no for p in result.pages] == [1, 2, 3]
    assert result.pages[0].text == "página 1"
    assert result.engine["engine"] == "scripted"
    assert len(result.config_sha256) == 64
    assert result.document is None


def test_max_pages_truncates_and_cannot_exceed_the_setting(client: Client) -> None:
    c = client(max_pages=10)
    status, body, _ = post(c, scripted("ok:5"), max_pages=2)
    assert status == 200
    assert body["truncated"] is True
    assert body["page_count"] == 5
    assert len(body["pages"]) == 2
    assert post(c, scripted("ok"), max_pages=11)[0] == 422


def test_a_window_and_the_ocr_flags(client: Client) -> None:
    status, body, _ = post(client(), scripted("ok:6"), first_page=3, max_pages=2)
    assert status == 200
    pages = body["pages"]
    assert [p["page_no"] for p in pages] == [3, 4]
    assert [p["ocr"] for p in pages] == [False, True]
    assert [p["ocr_confidence"] for p in pages] == [None, 0.9]
    assert (body["page_count"], body["truncated"]) == (6, True)


def test_a_window_past_the_end_is_400(client: Client) -> None:
    status, body, _ = post(client(), scripted("ok:2"), first_page=3)
    assert (status, body["error"]) == (400, "page_out_of_range")


def test_the_declared_sha256_is_checked(client: Client) -> None:
    c = client()
    body = scripted("ok")
    good = c.post("/parse", content=body, headers={"x-content-sha256": hashlib.sha256(body).hexdigest().upper()})
    assert good.status_code == 200
    bad = c.post("/parse", content=body, headers={"x-content-sha256": "0" * 64})
    assert (bad.status_code, bad.json()["error"]) == (400, "sha256_mismatch")


def test_document_on_request(client: Client) -> None:
    _, body, _ = post(client(), scripted("ok"), include_document="true")
    assert body["document"] == {"schema_name": "scripted"}


def test_partial_is_a_200_with_its_errors(client: Client) -> None:
    status, body, _ = post(client(), scripted("partial"))
    assert (status, body["status"], body["errors"]) == (200, "partial", ["ocr"])


@pytest.mark.parametrize(
    ("body", "status", "error"),
    [
        (b"", 400, "empty"),
        (b"plain text", 415, "unsupported_format"),
        (b"Rar!\x1a\x07\x00", 415, "unsupported_format"),
        (scripted("unparseable"), 400, "unparseable"),
        (scripted("memory"), 507, "memory"),
        (scripted("boom"), 500, "internal"),
    ],
    ids=["empty", "text", "rar", "unparseable", "memory", "internal"],
)
def test_failures_are_never_an_empty_200(client: Client, body: bytes, status: int, error: str) -> None:
    got_status, got, _ = post(client(), body)
    assert (got_status, got["error"]) == (status, error)


def test_internal_error_does_not_echo_the_message(client: Client) -> None:
    _, body, _ = post(client(), scripted("boom"))
    assert body["detail"] == "ValueError"


def test_too_large(client: Client) -> None:
    status, body, _ = post(client(max_bytes=100), scripted("ok"))
    assert (status, body["error"]) == (413, "too_large")


def test_a_crash_is_502_and_the_service_recovers(client: Client) -> None:
    c = client()
    status, body, _ = post(c, scripted("crash"))
    assert (status, body["error"]) == (502, "engine_died")
    wait_until(lambda: c.get("/ready").status_code == 200)
    assert post(c, scripted("ok"))[0] == 200


def test_a_hang_is_504_and_the_service_recovers(client: Client) -> None:
    c = client(timeout_s=0.5)
    status, body, _ = post(c, scripted("hang"))
    assert (status, body["error"]) == (504, "timeout")
    wait_until(lambda: c.get("/ready").status_code == 200)
    assert post(c, scripted("ok"))[0] == 200


def test_busy_is_503_with_retry_after(client: Client) -> None:
    c = client(max_waiting=0, retry_after_s=7)
    first: list[int] = []
    running = threading.Thread(target=lambda: first.append(post(c, scripted("sleep:2"))[0]))
    running.start()
    wait_until(lambda: c.get("/health").json()["engine"] == "ready" and _slot_taken(c))
    status, body, headers = post(c, scripted("ok"))
    running.join()
    assert first == [200]
    assert (status, body["error"], headers["retry-after"]) == (503, "busy", "7")


def test_one_may_wait_behind_the_running_parse(client: Client) -> None:
    c = client(max_waiting=1)
    statuses: list[int] = []
    threads = [threading.Thread(target=lambda: statuses.append(post(c, scripted("sleep:1"))[0])) for _ in range(2)]
    for thread in threads:
        thread.start()
        time.sleep(0.3)
    for thread in threads:
        thread.join()
    assert statuses == [200, 200]


def _slot_taken(c: TestClient) -> bool:
    service = c.app.state.service  # type: ignore[attr-defined]  # Starlette's app is typed as ASGIApp
    return bool(service.slot.locked())


def test_a_declared_oversize_body_is_refused_before_reading(client: Client) -> None:
    c = client(max_bytes=100)
    response = c.post("/parse", content=scripted("ok"), headers={"content-length": "10000"})
    assert (response.status_code, response.json()["error"]) == (413, "too_large")


def test_admitted_counts_uploads_and_returns_to_zero(client: Client) -> None:
    c = client()
    assert post(c, scripted("ok"))[0] == 200
    assert post(c, b"")[0] == 400
    assert c.get("/health").json()["admitted"] == 0


def test_starting_is_503_and_not_ready(client: Client) -> None:
    c = client(wait=False, engine="tests.scripted_engine:build_failing", max_restarts=0)
    wait_until(lambda: c.get("/health").status_code == 503)
    assert c.get("/ready").status_code == 503
    status, body, headers = post(c, scripted("ok"))
    assert (status, body["error"], "retry-after" in headers) == (503, "engine_failed", True)


def test_health_and_version(client: Client) -> None:
    c = client()
    assert c.get("/health").json()["engine"] == "ready"
    version = c.get("/version").json()
    assert version["engine"]["engine"] == "scripted"
    assert len(version["config_sha256"]) == 64


def test_logs_carry_the_hash_not_the_text(client: Client, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="hif_docparse")
    status, body, _ = post(client(), scripted("ok"))
    assert status == 200
    sha256 = body["source"]["sha256"]
    assert any(sha256 in r.getMessage() for r in caplog.records)
    assert not any("página" in r.getMessage() for r in caplog.records)


def test_config_hash_follows_output_settings_only() -> None:
    assert settings().config_sha256() == settings(timeout_s=1.0, max_waiting=9).config_sha256()
    assert settings().config_sha256() != settings(ocr_langs=("spa",)).config_sha256()
