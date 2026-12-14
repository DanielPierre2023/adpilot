"""/studio/* routes: one-click defaults, version restore, metered background
regeneration and saved copy edits — all scoped to the caller's account."""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from tests.test_studio_backend_fixes import _fresh, _signup


def _png(w=32, h=40):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20, 120, 150)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def two(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    _signup(app, "admin@x.com")
    acme, me = _signup(app, "a@acme.com")
    globex, _ = _signup(app, "b@globex.com")
    r = acme.post("/brands", json={"name": "Acme Shop", "url": "https://acme.example",
                                   "description": "Buy handmade mugs online with free shipping",
                                   "languages": ["ro", "en"]})
    assert r.status_code == 200, r.text
    return app, acme, globex, me


def test_defaults_infer_objective_language_and_fall_back_to_meta(two):
    _, acme, globex, _ = two
    d = acme.get("/studio/defaults", params={"brand": "acme-shop"}).json()
    assert d["objective"] == "sales" and d["objective_source"] == "site"
    assert d["language"] == "ro"
    assert d["platforms"] == ["meta"] and d["connected"] == []
    # Free starts with 10 credits and a standard picture costs 3, so the run is sized at
    # the 3 pictures the balance covers (not 3 per credit) and priced in credits
    assert d["credits_left"] == 10 and d["image_credits"] == 3
    assert d["n_variants"] == 3 and d["estimated_credits"] == 9
    assert d["video"] is False                      # Free has no video
    assert globex.get("/studio/defaults", params={"brand": "acme-shop"}).status_code == 404


def test_defaults_use_connected_networks(two, monkeypatch):
    _, acme, _, _ = two
    from adpilot.publish import connections

    monkeypatch.setattr(connections, "list_connections",
                        lambda aid=None: [{"platform": "instagram", "connected": True},
                                          {"platform": "linkedin", "connected": True},
                                          {"platform": "pinterest", "connected": True}])
    d = acme.get("/studio/defaults", params={"brand": "acme-shop"}).json()
    assert d["platforms"] == ["meta", "linkedin"]


def test_defaults_ignore_connections_that_cannot_publish(two, monkeypatch):
    """A connection still pending (started, no token) or needing a reconnect does not
    count as connected for the one-click platforms."""
    _, acme, _, _ = two
    from adpilot.publish import connections

    monkeypatch.setattr(connections, "list_connections",
                        lambda aid=None: [{"platform": "linkedin", "status": "pending"},
                                          {"platform": "tiktok", "status": "needs_reconnect"},
                                          {"platform": "x", "status": "connected"}])
    d = acme.get("/studio/defaults", params={"brand": "acme-shop"}).json()
    assert d["connected"] == ["x"] and d["platforms"] == ["x"]


def test_version_content_for_restore_is_tenant_scoped(two):
    _, acme, globex, _ = two
    doc = {"id": "doc1", "brand": "acme-shop", "width": 1080, "height": 1350,
           "layers": [{"type": "text", "id": "h", "text": "First"}]}
    assert acme.put("/creatives/doc1", json=doc).status_code == 200
    doc["layers"][0]["text"] = "Second"
    assert acme.put("/creatives/doc1", params={"expected_version": 1}, json=doc).status_code == 200
    v1 = acme.get("/creatives/doc1/versions/1")
    assert v1.status_code == 200 and v1.json()["layers"][0]["text"] == "First" and v1.json()["id"] == "doc1"
    assert "docId" not in v1.json()
    assert acme.get("/creatives/doc1/versions/9").status_code == 404
    assert globex.get("/creatives/doc1/versions/1").status_code == 404


class _Prov:
    name = "openai"

    def __init__(self, data=None, fail=False):
        self.data, self.fail, self.calls = data, fail, []

    def generate(self, prompt, w, h):
        self.calls.append((prompt, w, h))
        if self.fail:
            raise RuntimeError("boom")
        return self.data


def _credits(client):
    return client.get("/account").json()["credits"]["remaining"]


def test_background_is_metered_and_owned(two, monkeypatch):
    _, acme, globex, _ = two
    import adpilot.providers.images as images

    prov = _Prov(_png())
    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [prov])
    before = _credits(acme)
    r = acme.post("/studio/background", json={"brand": "acme-shop", "prompt": "a sunny cafe table",
                                               "width": 1080, "height": 1920})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["credits_used"] == 3 and body["url"].startswith("/gallery/")      # one standard picture
    assert _credits(acme) == before - 3
    prompt, w, h = prov.calls[0]
    assert "sunny cafe table" in prompt and "no text" in prompt and (w, h) == (1024, 1536)
    assert acme.get(body["url"]).status_code == 200
    assert globex.get(body["url"]).status_code == 404


def test_background_failure_is_not_billed(two, monkeypatch):
    _, acme, _, _ = two
    import adpilot.providers.images as images

    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [_Prov(fail=True)])
    before = _credits(acme)
    r = acme.post("/studio/background", json={"brand": "acme-shop"})
    assert r.status_code == 502
    assert _credits(acme) == before


def test_background_without_an_engine_or_credits(two, monkeypatch):
    _, acme, _, me = two
    import adpilot.providers.images as images

    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [])
    assert acme.post("/studio/background", json={"brand": "acme-shop"}).status_code == 503
    from adpilot import entitlements

    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [_Prov(_png())])
    left = entitlements.available(me["accountId"])
    entitlements.consume_unchecked(me["accountId"], left, note="test")
    r = acme.post("/studio/background", json={"brand": "acme-shop"})
    assert r.status_code == 402 and r.json()["code"] == "quota_exceeded"


def test_write_routes_need_the_editor_role():
    from adpilot.api.routes_studio import router

    def guards(path, method):
        r = next(r for r in router.routes if r.path == path and method in r.methods)
        return {getattr(d.call, "__name__", "") for d in r.dependant.dependencies}

    assert "require_role_editor" in guards("/studio/background", "POST")
    assert "require_role_editor" in guards("/studio/copy/{key}", "PUT")
    assert "require_role_viewer" in guards("/studio/defaults", "GET")
    assert "require_role_viewer" in guards("/creatives/{doc_id}/versions/{version}", "GET")


def test_copy_edits_round_trip_and_are_checked(two):
    _, acme, globex, _ = two
    key = "abc12345xyz"
    r = acme.put(f"/studio/copy/{key}", json={"brand": "acme-shop", "platform": "meta",
                                              "headline": "Mugs that make mornings",
                                              "primary_text": "Handmade in Cluj.", "cta": "Shop now",
                                              "hashtags": ["mugs", "#handmade", "two words"],
                                              "language": "en", "link": "https://acme.example"})
    assert r.status_code == 200, r.text
    assert r.json()["copy"]["hashtags"] == ["#mugs", "#handmade", "#twowords"]
    assert r.json()["qa"]["verdict"] in ("pass", "revise", "block")
    got = acme.get("/studio/copy", params={"keys": f"{key},bad key,missing123"}).json()["copy"]
    assert list(got) == [key] and got[key]["headline"] == "Mugs that make mornings"
    assert globex.get("/studio/copy", params={"keys": key}).json()["copy"] == {}
    assert acme.put("/studio/copy/..%2Fx", json={"headline": "x"}).status_code in (400, 404)
    assert acme.put("/studio/copy/short", json={"headline": "x"}).status_code == 400


def test_copy_edits_merge_and_carry_the_edited_picture(two):
    _, acme, globex, me = two
    from adpilot import gallery

    img_id, url = gallery.save(_png(), account_id=me["accountId"])
    key = img_id
    assert acme.put(f"/studio/copy/{key}", json={"headline": "One", "cta": "Shop now"}).status_code == 200
    r = acme.put(f"/studio/copy/{key}", json={"image_url": url, "doc_id": "ed-" + img_id[:20]})
    assert r.status_code == 200, r.text
    got = acme.get("/studio/copy", params={"keys": key}).json()["copy"][key]
    assert got["headline"] == "One" and got["cta"] == "Shop now" and got["image_url"] == url
    # only the caller's own gallery images, only /gallery paths
    other_id, other_url = gallery.save(_png(), account_id="someone-else")
    assert acme.put(f"/studio/copy/{key}", json={"image_url": other_url}).status_code == 404
    assert acme.put(f"/studio/copy/{key}", json={"image_url": "https://evil.example/x.png"}).status_code == 422
    assert acme.put(f"/studio/copy/{key}", json={"doc_id": "../x"}).status_code == 422


def test_editor_fonts_are_the_renderer_files_and_whitelisted(two):
    """The editor previews text in the exact fonts the renderer draws with."""
    app, acme, _, _ = two
    from adpilot.creative_doc import _FONT_FILES

    for name in set(_FONT_FILES.values()):
        r = acme.get(f"/studio/fonts/{name}")
        assert r.status_code == 200, name
        assert r.headers["content-type"].startswith("font/")
        assert "max-age" in r.headers.get("cache-control", "")
        assert len(r.content) > 10_000
    for bad in ["..%2F..%2Fconfig.py", "Inter-Regular.ttf", "fonts.css", "%2Fetc%2Fpasswd"]:
        assert acme.get(f"/studio/fonts/{bad}").status_code == 404, bad
    anon = TestClient(app)
    assert anon.get("/studio/fonts/Inter-Regular.otf").status_code == 401


def test_background_on_byo_keys_builds_the_engine_with_the_accounts_key(two, monkeypatch):
    """A BYO account's background must run on its OWN key (billed to the BYO allowance),
    never on the house key: the image engine is built after the account's keys are in place."""
    _, acme, _, me = two
    import adpilot.providers.images as images
    from adpilot import accounts, entitlements
    from adpilot import secrets as _secrets

    aid = me["accountId"]
    entitlements.change_plan(aid, "creator")
    accounts.set_key(aid, "openai", "sk-own-key-123")
    accounts.invalidate()
    seen = []

    def providers(*a, **k):
        seen.append(_secrets.get_secret("OPENAI_API_KEY"))
        return [_Prov(_png())]

    monkeypatch.setattr(images, "get_image_providers", providers)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-house-key")
    credits = _credits(acme)
    byo_left = entitlements.available(aid, byo=True)
    r = acme.post("/studio/background", json={"brand": "acme-shop", "prompt": "a cafe"})
    assert r.status_code == 200, r.text
    assert r.json()["byo"] is True and r.json()["credits_used"] == 0
    assert seen == ["sk-own-key-123"]
    assert _credits(acme) == credits
    assert entitlements.available(aid, byo=True) == byo_left - 3


def test_defaults_for_a_byo_account_count_the_byo_allowance_not_credits(two):
    """A BYO account out of house credits still gets AI pictures on its own key: the
    defaults must not plan as if it were out of credits, nor estimate a credit cost."""
    _, acme, _, me = two
    from adpilot import accounts, entitlements

    aid = me["accountId"]
    entitlements.change_plan(aid, "creator")
    accounts.set_key(aid, "openai", "sk-own-key-123")
    accounts.invalidate()
    entitlements.consume_unchecked(aid, entitlements.available(aid), note="test")
    d = acme.get("/studio/defaults", params={"brand": "acme-shop"}).json()
    assert d["credits_left"] == 0
    assert d["byo"] is True and d["byo_left"] == entitlements.available(aid, byo=True) > 0
    assert d["n_variants"] == 3 and d["estimated_credits"] == 0


def test_copy_edits_flag_the_brand_kits_banned_words(two):
    """Words the brand kit bans are flagged when someone types them into an ad."""
    _, acme, _, _ = two
    r = acme.put("/brands/acme-shop", json={"notes": "Ships from Cluj.\nBanned words: cheap, best ever"})
    assert r.status_code == 200, r.text
    r = acme.put("/studio/copy/abc12345xyz", json={"brand": "acme-shop", "headline": "Cheap mugs",
                                                   "primary_text": "The best ever mug. Not cheaply made.",
                                                   "language": "en"})
    qa = r.json()["qa"]
    assert qa["verdict"] in ("revise", "block")
    assert "Uses a banned word: cheap" in qa["issues"] and "Uses a banned word: best ever" in qa["issues"]
    r = acme.put("/studio/copy/abc12345xyz", json={"brand": "acme-shop", "headline": "Handmade mugs",
                                                   "primary_text": "Made slowly, in Cluj.", "language": "en"})
    assert not [i for i in r.json()["qa"]["issues"] if "banned word" in i]
