"""Durable image storage (Convex file storage) — Python side.

Runs a tiny in-process HTTP server that emulates convex/http.ts (/storeImage, /getImage)
so the whole path is exercised over real HTTP: ConvexStore.save_image/get_image, the
gallery durable-first routing with disk fallback, and the /gallery/<id> serve endpoint.
"""
import base64
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

import pytest

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class _Store(BaseHTTPRequestHandler):
    files: dict = {}
    counter = [0]

    def log_message(self, *a):  # silence
        pass

    def do_POST(self):
        if urlparse(self.path).path != "/storeImage":
            self.send_response(404); self.end_headers(); return
        n = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(n)
        if not data:
            self.send_response(400); self.end_headers(); return
        _Store.counter[0] += 1
        sid = f"kg2storage{_Store.counter[0]}"
        _Store.files[sid] = data
        body = f'{{"id":"{sid}"}}'.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path != "/getImage":
            self.send_response(404); self.end_headers(); return
        sid = (parse_qs(u.query).get("id") or [""])[0]
        data = _Store.files.get(sid)
        if not data:
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def convex_site(monkeypatch):
    _Store.files = {}
    _Store.counter = [0]
    srv = HTTPServer(("127.0.0.1", 0), _Store)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    monkeypatch.setenv("CONVEX_SITE_URL", url)
    yield url
    srv.shutdown()


def _convex_store():
    from adpilot.store.convex_store import ConvexStore
    return ConvexStore(url="https://dummy.convex.cloud")


def test_store_save_and_get_roundtrip(convex_site):
    s = _convex_store()
    sid = s.save_image(PNG)
    assert sid and sid.startswith("kg2storage")
    assert s.get_image(sid) == PNG            # byte-for-byte


def test_store_get_unknown_returns_none(convex_site):
    s = _convex_store()
    assert s.get_image("does-not-exist") is None


def test_store_save_failure_returns_none(monkeypatch):
    # No CONVEX_SITE_URL reachable (point at a dead port) -> None, never raises.
    monkeypatch.setenv("CONVEX_SITE_URL", "http://127.0.0.1:1")
    s = _convex_store()
    assert s.save_image(PNG) is None


def test_gallery_routes_to_durable_then_serves(convex_site, monkeypatch):
    from adpilot import gallery
    monkeypatch.setattr("adpilot.store.get_store", lambda: _convex_store())

    saved = gallery.save(PNG)
    assert saved is not None
    image_id, url = saved
    assert url == f"/gallery/{image_id}"          # durable id, no .png suffix
    assert image_id.startswith("kg2storage")      # went to Convex, not disk
    assert gallery.load_durable(image_id) == PNG  # fetched back from durable store


def test_gallery_falls_back_to_disk_without_durable_store(monkeypatch, tmp_path):
    from adpilot import gallery
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path))
    # A store object WITHOUT save_image (e.g. JSON store)
    monkeypatch.setattr("adpilot.store.get_store", lambda: object())
    saved = gallery.save(PNG)
    assert saved is not None
    image_id, url = saved
    assert url == f"/gallery/{image_id}.png"       # disk path with .png
    assert (tmp_path / f"{image_id}.png").read_bytes() == PNG


def test_api_gallery_endpoint_serves_durable(convex_site, monkeypatch):
    # Call the route function directly (the auth middleware is exercised elsewhere and
    # would otherwise hit the real Convex deployment, which is offline in tests).
    monkeypatch.setattr("adpilot.store.get_store", lambda: _convex_store())
    from adpilot import gallery
    from adpilot.api.app import gallery_image

    image_id, url = gallery.save(PNG)
    assert url == f"/gallery/{image_id}"
    # this fake Convex has no records API, so the owner index is unreadable: fail closed
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        gallery_image(image_id)
    # ownership is covered in test_media_isolation.py; here: the durable bytes are served
    monkeypatch.setattr(gallery, "owner_lookup", lambda mid: (True, "default"))
    resp = gallery_image(image_id)          # the /gallery/<id> handler
    assert getattr(resp, "media_type", None) == "image/png"
    assert resp.body == PNG                   # served the durable bytes
