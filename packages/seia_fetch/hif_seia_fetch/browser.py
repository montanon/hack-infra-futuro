"""Drive a real Firefox, as itself, one page at a time (corpus ``seia/expediente-anatomy.md``).

Policy: never set a user agent (e-SEIA answers honest browsers only), load only the main document
(every image, stylesheet, script, font, XHR... is aborted), wait at least 4 s between page loads.
"""

import time
from collections.abc import Callable
from typing import Any, Final, Protocol

from playwright.sync_api import sync_playwright

MIN_INTERVAL_SECONDS: Final = 4.0
HTTP_ERROR: Final = 400


class FetchError(Exception):
    """The page could not be loaded (HTTP error status, navigation failure)."""


class PageSource(Protocol):
    def get(self, url: str) -> str: ...


def _only_documents(route: Any) -> None:  # Any: Playwright's Route, kept loose so tests can fake it
    if route.request.resource_type == "document":
        route.continue_()
    else:
        route.abort()


class FirefoxPageSource:
    def __init__(
        self,
        playwright_factory: Callable[[], Any] = sync_playwright,
        min_interval: float = MIN_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._factory = playwright_factory
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._playwright: Any = None
        self._browser: Any = None
        self._page: Any = None
        self._last_load: float | None = None

    def _start(self) -> None:
        self._playwright = self._factory().start()
        self._browser = self._playwright.firefox.launch(headless=True)  # no user_agent: Firefox is itself
        context = self._browser.new_context()
        context.route("**/*", _only_documents)
        self._page = context.new_page()

    def get(self, url: str) -> str:
        if self._page is None:
            self._start()
        if self._last_load is not None:
            wait = self._min_interval - (self._clock() - self._last_load)
            if wait > 0:
                self._sleep(wait)
        try:
            response = self._page.goto(url, wait_until="domcontentloaded")
            if response is None or response.status >= HTTP_ERROR:
                raise FetchError(f"HTTP {None if response is None else response.status} for {url}")
            return str(self._page.content())
        except FetchError:
            raise
        except Exception as exc:  # Playwright raises its own Error types; the worker handles one domain error
            raise FetchError(f"{type(exc).__name__}: {exc}") from exc
        finally:
            self._last_load = self._clock()

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
        if self._playwright is not None:
            self._playwright.stop()
        self._browser = self._playwright = self._page = None
