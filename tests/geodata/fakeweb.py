"""A fake web for the geodata downloader tests: a urllib handler that answers from a route
table and records every request it sees, so tests run with no network."""

import email.message
import io
import json
import urllib.parse
import urllib.request
import urllib.response
from collections.abc import Callable

Body = bytes | str | dict[str, object] | list[object]


def _encode(body: Body) -> bytes:
    if isinstance(body, bytes):
        return body
    if isinstance(body, str):
        return body.encode()
    return json.dumps(body).encode()


class _Response(urllib.response.addinfourl):
    msg = "fake"  # urllib's HTTP error processor reads it


class FakeWeb(urllib.request.BaseHandler):
    """Routes are checked in the order added; the first whose test accepts the URL answers.
    An unmatched URL gets a 404."""

    handler_order = 100  # before urllib's real HTTP(S) handlers

    def __init__(self) -> None:
        self.routes: list[tuple[Callable[[str], bool], int, bytes]] = []
        self.requests: list[urllib.request.Request] = []

    def on(self, *parts: str, body: Body = b"", status: int = 200) -> "FakeWeb":
        """Answer URLs that contain every one of `parts` (compared after unquoting)."""
        self.routes.append((lambda url: all(p in url for p in parts), status, _encode(body)))
        return self

    def urls(self) -> list[str]:
        return [urllib.parse.unquote(r.full_url) for r in self.requests]

    def https_open(self, req: urllib.request.Request) -> urllib.response.addinfourl:
        self.requests.append(req)
        url = urllib.parse.unquote(req.full_url)
        status, body = next(((s, b) for test, s, b in self.routes if test(url)), (404, b"not found"))
        return _Response(io.BytesIO(body), email.message.Message(), req.full_url, status)

    http_open = https_open
