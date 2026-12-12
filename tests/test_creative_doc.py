"""Creative documents: schema validation, versioned tenant storage, rendering and the
/creatives routes."""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, creative_doc, users

    users.invalidate()
    accounts.invalidate()
    return creative_doc


def _doc(cd, **kw):
    base = dict(id="c1", brand="acme", placement="meta_feed", width=400, height=500,
                layers=[cd.TextLayer(id="h", text="Hello", x=.1, y=.1, w=.8, h=.2, font_size=40),
                        cd.ShapeLayer(id="s", x=.5, y=.5, w=.7, h=.7, fill="#0f766e"),
                        cd.CtaLayer(id="c", text="Shop", x=.3, y=.8, w=.4, h=.1, font_size=24)])
    base.update(kw)
    return cd.CreativeDoc(**base)


def test_schema_validation(env):
    cd = env
    with pytest.raises(ValidationError):
        cd.TextLayer(id="t", x=1.5)                             # not normalised
    with pytest.raises(ValidationError):
        cd.Background(url="javascript:alert(1)")
    with pytest.raises(ValidationError):
        cd.Background(url="//evil.example/x.png")
    with pytest.raises(ValidationError):
        cd.TextLayer(id="t", color="red")
    with pytest.raises(ValidationError):
        _doc(cd, layers=[cd.TextLayer(id="a"), cd.TextLayer(id="a")])
    with pytest.raises(ValidationError):
        cd.parse_doc({"id": "x", "kind": "image", "evil": 1})   # unknown fields rejected
    with pytest.raises(ValidationError):
        cd.parse_doc({"id": "../x"})
    with pytest.raises(ValidationError):
        cd.VideoDoc(id="v", duration=5, scenes=[cd.Scene(duration=4), cd.Scene(duration=4)])
    with pytest.raises(ValidationError):
        cd.Caption(start=3, end=2, text="x")
    v = cd.parse_doc({"id": "v1", "kind": "video", "aspect": "9:16", "duration": 15,
                      "scenes": [{"url": "https://cdn.example/a.mp4", "duration": 5, "transition": "fade",
                                  "overlays": [{"type": "text", "id": "o", "text": "Hi"}]}],
                      "captions": [{"start": 0, "end": 2, "text": "Hi"}],
                      "audio": {"voiceover_text": "Hello"}, "end_card": {"headline": "Buy"}})
    assert isinstance(v, cd.VideoDoc) and v.scenes[0].overlays[0].type == "text"
    assert isinstance(cd.parse_doc(_doc(cd).model_dump(mode="json")), cd.CreativeDoc)


def test_versions_and_conflicts(env):
    cd = env
    a = cd.save_doc(_doc(cd), "acme")
    assert a["version"] == 1 and a["accountId"] == "acme"
    b = cd.save_doc(_doc(cd, placement="story"), "acme", expected_version=1)
    assert b["version"] == 2
    with pytest.raises(cd.VersionConflict) as ei:
        cd.save_doc(_doc(cd), "acme", expected_version=1)
    assert ei.value.current == 2
    assert [v["version"] for v in cd.list_versions("c1", "acme")] == [2, 1]
    assert cd.get_version("c1", 1, "acme")["placement"] == "meta_feed"
    assert cd.get_doc("c1", "globex") is None and cd.list_versions("c1", "globex") == []
    with pytest.raises(ValueError):
        cd.save_doc(cd.VideoDoc(id="c1"), "acme")               # kind can't change


def test_render_png_size_and_foreign_assets_are_not_drawn(env):
    cd = env
    from PIL import Image

    from adpilot import gallery

    buf = io.BytesIO()
    Image.new("RGB", (50, 50), (255, 0, 0)).save(buf, "PNG")
    foreign = gallery.save(buf.getvalue(), account_id="globex")[0]
    own = gallery.save(buf.getvalue(), account_id="acme")[0]
    doc = _doc(cd, layers=[cd.ImageLayer(id="i", asset_id=foreign, x=0, y=0, w=.5, h=.5)],
               background={"color": "#ffffff"})
    png = Image.open(io.BytesIO(cd.render_png(doc, "acme"))).convert("RGB")
    assert png.size == (400, 500) and png.getpixel((50, 50)) == (255, 255, 255)
    doc = _doc(cd, layers=[cd.ImageLayer(id="i", asset_id=own, x=0, y=0, w=.5, h=.5)],
               background={"color": "#ffffff"})
    png = Image.open(io.BytesIO(cd.render_png(doc, "acme"))).convert("RGB")
    assert png.getpixel((50, 50)) == (255, 0, 0)


def test_creatives_routes(env, monkeypatch):
    from adpilot.api.app import app

    admin, a, b = TestClient(app), TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"})
    b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"})
    body = _doc(env).model_dump(mode="json")
    body["accountId"] = "someone-else"                           # ignored: server decides
    r = a.put("/creatives/c1", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 1 and r.json()["accountId"] != "someone-else"
    assert a.put("/creatives/c1?expected_version=0", json=body).status_code == 409
    assert a.put("/creatives/c2", json=body).status_code == 400     # id mismatch
    assert a.put("/creatives/c1", json={**body, "width": 99999}).status_code == 422
    assert a.get("/creatives/c1").json()["brand"] == "acme"
    assert b.get("/creatives/c1").status_code == 404
    assert b.post("/creatives/c1/render").status_code == 404
    assert TestClient(app).get("/creatives/c1").status_code == 401
    assert [v["version"] for v in a.get("/creatives/c1/versions").json()["versions"]] == [1]
    r = a.post("/creatives/c1/render")
    assert r.status_code == 200 and r.json()["image_id"]
    img = a.get(r.json()["url"])
    assert img.status_code == 200 and img.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert b.get(r.json()["url"]).status_code == 404               # media stays with its account


def test_canvas_size_is_bounded_and_offcanvas_layers_clip(env):
    cd = env
    with pytest.raises(ValidationError):
        _doc(cd, width=4096, height=4096 + 1)
    with pytest.raises(ValidationError):
        _doc(cd, width=8192, height=100)
    from PIL import Image

    doc = _doc(cd, background={"color": "#ffffff"},
               layers=[cd.ShapeLayer(id="s", x=.9, y=.9, w=1, h=1, fill="#ff0000"),
                       cd.ShapeLayer(id="r", x=0, y=0, w=.05, h=.05, fill="#00ff00", rotation=30)])
    png = Image.open(io.BytesIO(cd.render_png(doc, "acme"))).convert("RGB")
    assert png.size == (400, 500) and png.getpixel((399, 499)) == (255, 0, 0)
    assert png.getpixel((200, 200)) == (255, 255, 255)        # rotated layer clipped at the edge
