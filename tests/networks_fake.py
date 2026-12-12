"""A scripted fake for the network connectors' HTTP (``httpx.MockTransport``).

    fake = FakeNet()
    fake.on("POST", "https://api.x.com/2/tweets", json={"data": {"id": "1"}}, status=201)
    fake.on("GET", "https://api.x.com/2/users/me", handler=lambda req: (200, {...}))
    _common.set_transport(fake.transport())

A route matches when the method is equal and the request URL WITHOUT its query string
equals the route URL (or starts with it when the route ends with ``*``). Routes are
consumed in FIFO order per (method, url) when ``once=True``; otherwise they repeat.
Every request is recorded in ``fake.calls`` as ``Call(method, url, headers, body)``.
An unmatched request fails the test (no real network is ever reached).
"""
from __future__ import annotations

import json as _json
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import httpx


@dataclass
class Call:
    method: str
    url: str
    headers: dict
    body: bytes

    @property
    def json(self) -> Any:
        return _json.loads(self.body or b"null")

    @property
    def form(self) -> dict:
        from urllib.parse import parse_qs

        return {k: v[0] for k, v in parse_qs(self.body.decode("utf-8", "replace")).items()}

    @property
    def params(self) -> dict:
        from urllib.parse import parse_qs, urlparse

        return {k: v[0] for k, v in parse_qs(urlparse(self.url).query).items()}


@dataclass
class Route:
    method: str
    url: str
    status: int = 200
    json: Any = None
    headers: dict = field(default_factory=dict)
    handler: Optional[Callable] = None
    once: bool = False
    used: int = 0


class FakeNet:
    def __init__(self):
        self.routes: list[Route] = []
        self.calls: list[Call] = []

    def on(self, method: str, url: str, *, status: int = 200, json: Any = None, headers: Optional[dict] = None,
           handler: Optional[Callable] = None, once: bool = False) -> "FakeNet":
        self.routes.append(Route(method.upper(), url, status, json, headers or {}, handler, once))
        return self

    def _match(self, method: str, url: str) -> Optional[Route]:
        bare = url.split("?", 1)[0]
        for r in self.routes:
            if r.method != method or (r.once and r.used):
                continue
            if r.url.endswith("*") and bare.startswith(r.url[:-1]) or bare == r.url:
                return r
        return None

    def _handle(self, request: httpx.Request) -> httpx.Response:
        body = request.read()
        call = Call(request.method, str(request.url), {k.lower(): v for k, v in request.headers.items()}, body)
        self.calls.append(call)
        r = self._match(request.method, str(request.url))
        if r is None:
            raise AssertionError(f"unexpected request {request.method} {request.url}")
        r.used += 1
        status, payload, headers = r.status, r.json, dict(r.headers)
        if r.handler:
            out = r.handler(call)
            if isinstance(out, tuple):
                status, payload = out[0], out[1]
                if len(out) > 2:
                    headers.update(out[2])
            else:
                payload = out
        if isinstance(payload, (bytes, str)):
            return httpx.Response(status, content=payload if isinstance(payload, bytes) else payload.encode(),
                                  headers=headers)
        return httpx.Response(status, json=payload if payload is not None else {}, headers=headers)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def find(self, method: str, url_prefix: str) -> list[Call]:
        return [c for c in self.calls if c.method == method and c.url.startswith(url_prefix)]


PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
MP4 = (b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200)
