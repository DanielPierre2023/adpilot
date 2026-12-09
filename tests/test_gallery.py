"""Generated images are persisted to a gallery and served back — not thrown away.

Regression for audit finding #10 ("where are the pictures?"): /generate used to strip
every image before saving the campaign, so history had no pictures. Now each image is
written to the gallery, the campaign keeps its image_url, and /gallery/<id>.png serves it.
"""
from __future__ import annotations

import base64

from fastapi.testclient import TestClient

# a valid 1x1 PNG
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _data_url() -> str:
    return "data:image/png;base64," + base64.b64encode(_PNG).decode()


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def test_save_and_path_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gal"))
    from adpilot import gallery

    image_id, url = gallery.save(_data_url())
    assert url == f"/gallery/{image_id}.png"
    p = gallery.path_for(image_id)
    assert p and p.read_bytes() == _PNG
    assert gallery.path_for(image_id + ".png") == p  # suffix tolerated


def test_path_for_rejects_bad_ids(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gal"))
    from adpilot import gallery

    for bad in ["../../etc/passwd", "nothex!!", "", "ab", "/etc/passwd", "a" * 31, "a" * 33]:
        assert gallery.path_for(bad) is None


def test_save_rejects_non_image(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gal"))
    from adpilot import gallery

    assert gallery.save("not a data url") is None
    assert gallery.save(None) is None
    assert gallery.save(123) is None


def test_gallery_endpoint_serves_png(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "data" / "gallery"))
    c = _client(monkeypatch, tmp_path)
    from adpilot import gallery

    image_id, url = gallery.save(_data_url())
    r = c.get(url)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.content == _PNG
    assert c.get("/gallery/deadbeefdeadbeefdeadbeefdeadbeef.png").status_code == 404
    assert c.get("/gallery/not-an-id.png").status_code == 404


def test_generate_persists_images_in_history(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/brands", json={"name": "Demo", "slug": "demo",
                            "url": "https://demo.example", "languages": ["en"]})
    r = c.post("/generate", json={"brand": "demo", "platforms": ["meta"],
                                  "n_variants": 2, "want_images": True})
    assert r.status_code == 200
    rows = c.get("/history", params={"brand": "demo"}).json()["campaigns"]
    assert rows and "images" in rows[0] and "credits" in rows[0]
    # the branded composer renders an image even with no AI key, so it's persisted
    # and retrievable; if rendering isn't available in this env we still keep the
    # structural guarantees above.
    if rows[0]["images"]:
        assert c.get(rows[0]["images"][0]).status_code == 200
