"""A fake Meta Graph API for publishing tests (no network, no real posts).

    fake = FakeGraph(monkeypatch)
    fake.on("POST", "123/photos", {"id": "ph1", "post_id": "123_9"})
    fake.on("GET", "123_9", {"permalink_url": "https://www.facebook.com/123/posts/9"})
    ...
    fake.calls  -> [(method, path, params_or_form_dict)]

A handler is a dict (returned as JSON), a callable(method, path, data) -> dict or
(status, dict), or a list consumed in order. Unmatched calls fail the test loudly.
"""
from __future__ import annotations

import json
from urllib.parse import parse_qsl, urlparse

import httpx


class FakeGraph:
    def __init__(self, monkeypatch):
        from adpilot.publish import graph

        self.routes: dict = {}
        self.calls: list = []
        monkeypatch.setattr(graph, "_transport", httpx.MockTransport(self._handle))

    def on(self, method: str, path: str, reply) -> "FakeGraph":
        self.routes[(method.upper(), path.strip("/"))] = reply
        return self

    def _handle(self, request: httpx.Request) -> httpx.Response:
        u = urlparse(str(request.url))
        assert u.hostname == "graph.facebook.com", f"unexpected host {u.hostname}"
        parts = u.path.strip("/").split("/", 1)
        path = parts[1] if len(parts) > 1 else ""
        data = dict(parse_qsl(u.query))
        if request.content:
            data.update(dict(parse_qsl(request.content.decode())))
        self.calls.append((request.method, path, data))
        reply = self.routes.get((request.method, path))
        if reply is None:
            return httpx.Response(500, json={"error": {"message": f"no fake for {request.method} {path}",
                                                       "code": 1}})
        if isinstance(reply, list):
            reply = reply.pop(0) if len(reply) > 1 else reply[0]
        if callable(reply):
            reply = reply(request.method, path, data)
        status, body = (reply if isinstance(reply, tuple) else (200, reply))
        return httpx.Response(status, content=json.dumps(body).encode(),
                              headers={"content-type": "application/json"})

    def paths(self, method: str = None) -> list:
        return [p for (m, p, _d) in self.calls if method is None or m == method]

    def sent(self, method: str, path: str) -> list:
        return [d for (m, p, d) in self.calls if m == method and p == path]


def graph_error(code: int, message: str = "error", subcode: int = 0, status: int = 400):
    err = {"message": message, "type": "OAuthException", "code": code}
    if subcode:
        err["error_subcode"] = subcode
    return (status, {"error": err})
