"""The downloader's HTTP client: an honest User-Agent, retries, a cookie jar, ASCII-safe URLs."""

import http.cookiejar
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from scripts.geodata import SOURCE_ERRORS

logger = logging.getLogger(__name__)

VERSION = "0.2"
# Team rule: never disguise a script as a browser. Every host in the manifest answers this
# identity; the hosts that refused scripts refused only curl's or urllib's default one
# (checked 2026-12-05; corpus `geodata/README.md`).
USER_AGENT = f"hack-infra-futuro-geodata/{VERSION} (+https://github.com/montanon/hack-infra-futuro)"

# Characters that keep their meaning in a URL; everything else (accents, spaces) is escaped.
_SAFE = ":/?&=%,()*!$'+;@~#[]"

# Any: parsed JSON from government servers, whose shape varies by server and is checked by
# the code that reads it.
JSON = dict[str, Any]


def _permanent(error: BaseException) -> bool:
    """A 4xx other than 429 will not change on a retry (a moved file, a refused script)."""
    return isinstance(error, urllib.error.HTTPError) and 400 <= error.code < 500 and error.code != 429  # noqa: PLR2004 - the HTTP client-error range


def quote_url(url: str) -> str:
    """Percent-encode what HTTP cannot carry (`VOLCÁNICA` → `VOLC%C3%81NICA`), keep the rest."""
    return urllib.parse.quote(url, safe=_SAFE)


class Fetcher:
    """GET with retries. Keeps cookies across calls, which the e-SEIA export needs.

    `handlers` are extra urllib handlers; the tests pass a fake web through them.
    """

    def __init__(
        self,
        *handlers: urllib.request.BaseHandler,
        tries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), *handlers
        )
        self.opener.addheaders = []  # drop urllib's default "Python-urllib/3.x" identity
        self.tries = tries
        self.sleep = sleep

    def get(self, url: str, timeout: float = 600) -> bytes:
        if urllib.parse.urlsplit(url).scheme not in {"http", "https"}:
            raise ValueError(f"only http(s) URLs are fetched: {url}")
        request = urllib.request.Request(quote_url(url), headers={"User-Agent": USER_AGENT})  # noqa: S310 - scheme checked above
        for attempt in range(1, self.tries + 1):
            try:
                with self.opener.open(request, timeout=timeout) as response:
                    body: bytes = response.read()
                    return body
            except SOURCE_ERRORS as error:
                if attempt == self.tries or _permanent(error):
                    raise
                logger.info("  retry %d after %s: %s", attempt, type(error).__name__, error)
                self.sleep(3.0 * attempt)
        raise AssertionError("unreachable: the last attempt returns or raises")

    def get_json(self, url: str, params: Mapping[str, str | int] | None = None, timeout: float = 180) -> JSON:
        query = urllib.parse.urlencode(params) if params else ""
        data = json.loads(self.get(f"{url}?{query}" if query else url, timeout=timeout))
        if not isinstance(data, dict):
            raise ValueError(f"expected a JSON object from {url}")
        return data
