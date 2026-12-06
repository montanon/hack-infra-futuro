"""HIF-228: the Firefox page source never sets a user agent and loads only the main document."""

from typing import Any

import pytest

from hif_seia_fetch.browser import FetchError, FirefoxPageSource


class _Response:
    def __init__(self, status: int) -> None:
        self.status = status


class _Page:
    def __init__(self, status: int) -> None:
        self.status = status
        self.urls: list[str] = []

    def goto(self, url: str, **_: Any) -> _Response:
        self.urls.append(url)
        return _Response(self.status)

    def content(self) -> str:
        return "<html>ok</html>"


class _Context:
    def __init__(self, kwargs: dict[str, Any], status: int) -> None:
        self.kwargs = kwargs
        self.page = _Page(status)
        self.routes: list[Any] = []

    def route(self, pattern: str, handler: Any) -> None:
        self.routes.append((pattern, handler))

    def new_page(self) -> _Page:
        return self.page


class _Browser:
    def __init__(self, launch_kwargs: dict[str, Any], status: int) -> None:
        self.launch_kwargs = launch_kwargs
        self.status = status
        self.context_kwargs: dict[str, Any] | None = None
        self.context: _Context | None = None

    def new_context(self, **kwargs: Any) -> _Context:
        self.context_kwargs = kwargs
        self.context = _Context(kwargs, self.status)
        return self.context

    def close(self) -> None:
        pass


class _Firefox:
    def __init__(self, owner: "_FakePlaywright") -> None:
        self.owner = owner

    def launch(self, **kwargs: Any) -> _Browser:
        self.owner.browser = _Browser(kwargs, self.owner.status)
        return self.owner.browser


class _FakePlaywright:
    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.browser: _Browser | None = None
        self.firefox = _Firefox(self)

    def start(self) -> "_FakePlaywright":
        return self

    def stop(self) -> None:
        pass


class _Request:
    def __init__(self, resource_type: str) -> None:
        self.resource_type = resource_type


class _Route:
    def __init__(self, resource_type: str) -> None:
        self.request = _Request(resource_type)
        self.action = ""

    def abort(self) -> None:
        self.action = "abort"

    def continue_(self) -> None:
        self.action = "continue"


def _source(fake: _FakePlaywright, sleeps: list[float], now: list[float]) -> FirefoxPageSource:
    return FirefoxPageSource(lambda: fake, clock=lambda: now[0], sleep=sleeps.append)


def test_no_user_agent_is_set_anywhere() -> None:
    fake = _FakePlaywright()
    source = _source(fake, [], [0.0])

    assert source.get("https://seia.sea.gob.cl/x") == "<html>ok</html>"

    assert fake.browser is not None
    assert "user_agent" not in fake.browser.launch_kwargs
    assert fake.browser.context_kwargs is not None
    assert "user_agent" not in fake.browser.context_kwargs
    assert not any("agent" in k.lower() for k in {**fake.browser.launch_kwargs, **fake.browser.context_kwargs})
    assert fake.browser.launch_kwargs.get("headless") is True


def test_only_the_main_document_is_requested() -> None:
    fake = _FakePlaywright()
    _source(fake, [], [0.0]).get("https://seia.sea.gob.cl/x")
    assert fake.browser is not None
    assert fake.browser.context is not None
    ((_, handler),) = fake.browser.context.routes

    actions = {}
    for kind in ("document", "image", "stylesheet", "script", "font", "media", "xhr"):
        route = _Route(kind)
        handler(route)
        actions[kind] = route.action

    assert actions["document"] == "continue"
    assert {v for k, v in actions.items() if k != "document"} == {"abort"}


def test_waits_between_page_loads() -> None:
    fake = _FakePlaywright()
    sleeps: list[float] = []
    now = [100.0]
    source = _source(fake, sleeps, now)

    source.get("https://seia.sea.gob.cl/a")
    now[0] = 101.0
    source.get("https://seia.sea.gob.cl/b")

    assert sleeps == [pytest.approx(3.0)]


def test_an_http_error_is_a_fetch_error() -> None:
    source = _source(_FakePlaywright(status=500), [], [0.0])

    with pytest.raises(FetchError, match="HTTP 500"):
        source.get("https://seia.sea.gob.cl/x")
