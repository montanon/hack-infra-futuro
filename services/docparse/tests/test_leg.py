"""The child process that holds the engine: a crash or a hang costs one request, never the service."""

from collections.abc import Callable
from pathlib import Path

import pytest

from hif_docparse.engine import EngineError
from hif_docparse.leg import Leg, LegDiedError, LegState, LegTimeoutError, LegUnavailableError
from tests.conftest import wait_until

Doc = Callable[[str], Path]


def test_parses_in_the_child(ready_leg: Leg, doc: Doc) -> None:
    out = ready_leg.parse(doc("ok"), max_pages=500, include_document=False)
    assert [p["page_no"] for p in out["pages"]] == [1, 2]
    assert ready_leg.fingerprint["engine"] == "scripted"
    assert int(ready_leg.fingerprint["pid"]) != 0


def test_a_document_error_keeps_the_child(ready_leg: Leg, doc: Doc) -> None:
    pid = ready_leg.fingerprint["pid"]
    with pytest.raises(EngineError) as info:
        ready_leg.parse(doc("unparseable"), max_pages=500, include_document=False)
    assert info.value.kind == "unparseable"
    assert ready_leg.state is LegState.READY
    assert ready_leg.fingerprint["pid"] == pid


def test_an_unexpected_error_reports_its_class_not_its_message(ready_leg: Leg, doc: Doc) -> None:
    with pytest.raises(EngineError) as info:
        ready_leg.parse(doc("boom"), max_pages=500, include_document=False)
    assert info.value.kind == "internal"
    assert str(info.value) == "ValueError"


def test_memory_error_is_its_own_kind(ready_leg: Leg, doc: Doc) -> None:
    with pytest.raises(EngineError) as info:
        ready_leg.parse(doc("memory"), max_pages=500, include_document=False)
    assert info.value.kind == "memory"


def test_a_crash_restarts_the_child(ready_leg: Leg, doc: Doc) -> None:
    pid = ready_leg.fingerprint["pid"]
    with pytest.raises(LegDiedError):
        ready_leg.parse(doc("crash"), max_pages=500, include_document=False)
    wait_until(lambda: ready_leg.state is LegState.READY)
    assert ready_leg.fingerprint["pid"] != pid
    assert ready_leg.parse(doc("ok"), max_pages=500, include_document=False)["status"] == "success"


def test_a_hang_is_killed_and_the_child_restarted(make_leg: Callable[..., Leg], doc: Doc) -> None:
    leg = make_leg(timeout_s=0.5)
    wait_until(lambda: leg.state is LegState.READY)
    pid = leg.fingerprint["pid"]
    with pytest.raises(LegTimeoutError):
        leg.parse(doc("hang"), max_pages=500, include_document=False)
    wait_until(lambda: leg.state is LegState.READY)
    assert leg.fingerprint["pid"] != pid


def test_not_ready_refuses(make_leg: Callable[..., Leg], doc: Doc) -> None:
    leg = make_leg(engine="tests.scripted_engine:build_failing", max_restarts=1)
    wait_until(lambda: leg.state is LegState.FAILED)
    with pytest.raises(LegUnavailableError):
        leg.parse(doc("ok"), max_pages=500, include_document=False)


def test_close_stops_the_child(make_leg: Callable[..., Leg]) -> None:
    leg = make_leg()
    wait_until(lambda: leg.state is LegState.READY)
    leg.close()
    assert leg.state is LegState.CLOSED
