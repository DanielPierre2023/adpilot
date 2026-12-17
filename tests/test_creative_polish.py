"""Creatives carry the brand logo, the link footer and a first comment; the video
title keeps off faces and the end card shows the link and button once.

Regressions for the round reported from the Mouflon brand: the kit logo upload was
rejected (422), so every picture fell back to the wordmark; the first comment did not
exist; the video title was drawn over the presenter's face; the end card repeated
"Learn more" and the domain inside the closing line."""
from __future__ import annotations

import base64
import io
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from graph_fake import FakeGraph

ORIGIN = "https://studio.example"


def _png(w=320, h=120, color=(200, 30, 30, 255)) -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(b, format="PNG")
    return b.getvalue()


def _data_url(raw: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(raw).decode()


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("ADPILOT_FB_NATIVE_SCHEDULE", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.publish.meta import INSTAGRAM

    monkeypatch.setattr(INSTAGRAM, "sleep", lambda s: None)
    fake = FakeGraph(monkeypatch)
    from adpilot.api.app import app

    # the public origin is https, so session cookies are Secure: talk to the app over https
    admin, cust, other = (TestClient(app, base_url="https://testserver") for _ in range(3))
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    oid = other.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).json()["accountId"]
    assert cust.post("/brands", json={"name": "Mouflon", "slug": "mouflon", "url": "https://mouflon.top",
                                      "languages": ["en"]}).status_code == 200
    return cust, other, aid, oid, fake


# --------------------------------------------------------------------------- #
# 1. the kit logo
# --------------------------------------------------------------------------- #
def test_kit_logo_upload_is_saved_as_a_gallery_ref_and_rendered_on_every_creative(env):
    cust, other, aid, oid, _ = env
    up = cust.post("/media/upload", json={"image": _data_url(_png())})
    assert up.status_code == 200, up.text
    logo_id = up.json()["id"]
    r = cust.put("/brands/mouflon", json={"logo_url": f"/gallery/{logo_id}"})
    assert r.status_code == 200, r.text                       # used to be 422 "must be an absolute http(s) URL"
    assert r.json()["logo_url"] == f"/gallery/{logo_id}"

    from adpilot.render.logo import logo_asset
    from adpilot.generate.compose import _load_logo

    assert logo_asset(f"/gallery/{logo_id}", aid) == logo_id
    assert logo_asset(f"/gallery/{logo_id}", oid) is None
    img = _load_logo(f"/gallery/{logo_id}", 200, aid)
    assert img is not None and max(img.size) <= 200
    assert _load_logo(f"/gallery/{logo_id}", 200, oid) is None

    gen = cust.post("/generate", json={"brand": "mouflon", "platforms": ["meta"], "n_variants": 1})
    assert gen.status_code == 200, gen.text
    extra = gen.json()["variants"][0]["ad_copy"]["extra"]
    for c in extra["creatives"]:
        doc = cust.get(f"/creatives/{c['creative_doc_id']}").json()
        roles = {la["role"] for la in doc["layers"]}
        assert "logo" in roles and "wordmark" not in roles, (c["placement"], roles)
        logo = next(la for la in doc["layers"] if la["role"] == "logo")
        assert logo["asset_id"] == logo_id


def test_kit_logo_from_another_workspace_is_refused(env):
    cust, other, aid, oid, _ = env
    foreign = other.post("/media/upload", json={"image": _data_url(_png())}).json()["id"]
    r = cust.put("/brands/mouflon", json={"logo_url": f"/gallery/{foreign}"})
    assert r.status_code == 400 and "not in this workspace" in r.text
    assert cust.put("/brands/mouflon", json={"logo_url": "ftp://x/logo.png"}).status_code == 422
    assert cust.put("/brands/mouflon", json={"logo_url": "/gallery/../etc/passwd"}).status_code == 422
    assert cust.get("/brands/mouflon").json()["logo_url"] in (None, "")


def test_gallery_ref_parser():
    from adpilot import gallery

    assert gallery.ref_id("/gallery/abcdefgh1234") == "abcdefgh1234"
    assert gallery.ref_id("/gallery/abcdefgh1234.png") == "abcdefgh1234"
    assert gallery.ref_id("/gallery/short") is None
    assert gallery.ref_id("https://x.test/gallery/abcdefgh1234") is None
    assert gallery.ref_id("/gallery/../abcdefgh1234") is None
    assert gallery.ref_id(None) is None


def test_website_logo_is_imported_into_the_kit_on_demand(env, monkeypatch):
    cust, other, aid, oid, _ = env
    from adpilot import gallery

    saved = gallery.save(_png(), aid)[0]
    seen = []

    def fake_logo_asset(url, account_id, **kw):
        seen.append((url, account_id))
        return saved if url.startswith("https://") else None

    appmod = sys.modules["adpilot.api.app"]          # the package attribute is the FastAPI object

    monkeypatch.setattr(appmod, "_rp_logo_asset", fake_logo_asset)
    # a brand added before the fix keeps its http logo in the kit (written straight to
    # the store, as the extractor did then)
    from adpilot import request_ctx
    from adpilot.api.app import load_brands, get_store

    def _store_logo(url):
        request_ctx.set_account(aid)
        try:
            b = load_brands()["mouflon"]
            b.logo_url = url
            get_store().save_brand(b)
        finally:
            request_ctx.set_account(None)

    _store_logo("https://mouflon.top/logo.svg")
    r = cust.post("/brands/mouflon/logo/import")
    assert r.status_code == 200, r.text
    assert r.json()["logo_url"] == f"/gallery/{saved}" and seen == [("https://mouflon.top/logo.svg", aid)]
    # idempotent: already a kit asset
    assert cust.post("/brands/mouflon/logo/import").json()["logo_url"] == f"/gallery/{saved}"
    assert cust.post("/brands/nope/logo/import").status_code == 404
    # a logo the site will not give up
    _store_logo("https://mouflon.top/missing.png")
    monkeypatch.setattr(appmod, "_rp_logo_asset", lambda u, a, **kw: None)
    r = cust.post("/brands/mouflon/logo/import")
    assert r.status_code == 422 and "upload a PNG" in r.text


def test_new_brand_gets_its_website_logo_in_the_kit(env, monkeypatch):
    cust, other, aid, oid, _ = env
    from adpilot import gallery

    saved = gallery.save(_png(), aid)[0]
    appmod = sys.modules["adpilot.api.app"]          # the package attribute is the FastAPI object

    monkeypatch.setattr(appmod, "_rp_logo_asset", lambda u, a, **kw: saved if u.startswith("http") else None)
    r = cust.post("/brands", json={"name": "Acme", "slug": "acme", "url": "https://acme.test",
                                   "logo_url": "https://acme.test/logo.png"})
    assert r.status_code == 200, r.text
    assert r.json()["logo_url"] == f"/gallery/{saved}"
    # a logo link pasted into the kit of an existing brand is imported the same way
    r = cust.put("/brands/mouflon", json={"logo_url": "https://mouflon.top/brand/logo.png"})
    assert r.status_code == 200 and r.json()["logo_url"] == f"/gallery/{saved}"
    # one the site will not give up stays a link (the kit then offers "Add this logo to the kit")
    monkeypatch.setattr(appmod, "_rp_logo_asset", lambda u, a, **kw: None)
    r = cust.put("/brands/mouflon", json={"logo_url": "https://mouflon.top/missing.png"})
    assert r.status_code == 200 and r.json()["logo_url"] == "https://mouflon.top/missing.png"


# --------------------------------------------------------------------------- #
# 2. the end card
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("headline,cta,dest,want", [
    ("Mouflon. Software your business runs on. Learn more: mouflon.top", "Learn more", "https://mouflon.top",
     "Mouflon. Software your business runs on."),
    ("Software your business runs on - Learn more", "Learn more", "https://mouflon.top",
     "Software your business runs on"),
    ("Visit www.mouflon.top/pricing today", "Learn more", "mouflon.top", "Visit today"),
    ("Try it at https://mouflon.top/start", "Start now", "https://mouflon.top", "Try it at"),
    ("Learn more", "Learn more", "https://mouflon.top", ""),
    ("mouflon.top", "Learn more", "https://mouflon.top", ""),
    ("Learn more about us", "Learn more", "https://mouflon.top", "about us"),
    ("", "Learn more", "https://mouflon.top", ""),
    ("Software your business runs on.", "", "", "Software your business runs on."),
])
def test_end_card_closing_line_drops_the_button_label_and_the_link(headline, cta, dest, want):
    from adpilot.video.build import clean_end_headline

    assert clean_end_headline(headline, cta, dest) == want


def test_storyboard_prompt_tells_the_director_the_end_card_shows_link_and_button_itself():
    import inspect

    from adpilot.generate import video_director

    src = inspect.getsource(video_director)
    assert "closing line" in src and "button" in src.lower()


# --------------------------------------------------------------------------- #
# 3. the title keeps off faces
# --------------------------------------------------------------------------- #
SKIN = (224, 172, 140)
WALL = (40, 60, 90)


def _frame(face: tuple[float, float] | None, W=540, H=960):
    img = Image.new("RGB", (W, H), WALL)
    if face:
        y0, y1 = int(face[0] * H), int(face[1] * H)
        img.paste(Image.new("RGB", (int(W * 0.5), y1 - y0), SKIN), (int(W * 0.25), y0))
    return img


def test_face_band_finds_the_face_and_ignores_small_skin_areas():
    from adpilot.video import assemble as A

    assert A.face_band(_frame(None)) is None
    fb = A.face_band(_frame((0.22, 0.46)))
    assert fb is not None and abs(fb[0] - 0.22) < 0.03 and abs(fb[1] - 0.46) < 0.03
    assert A.face_band(_frame((0.40, 0.44))) is None          # a hand, not a face
    assert A.skin_fraction(_frame((0.22, 0.46)), (0.0, 0.22, 1.0, 0.46)) > 0.4
    assert A.skin_fraction(_frame(None), (0.0, 0.0, 1.0, 1.0)) == 0.0


@pytest.mark.parametrize("face,W,H,where", [
    (None, 540, 960, "default"),
    ((0.22, 0.46), 540, 960, "above"),        # the common 9:16 presenter: title above the face
    ((0.11, 0.49), 540, 960, "below"),        # face fills the top: title under the chin
    ((0.35, 0.62), 540, 960, "above"),
    ((0.02, 0.75), 540, 960, "band"),         # no room: the band with the least skin
    ((0.30, 0.60), 960, 540, "above"),        # landscape
    ((0.05, 0.55), 960, 540, "below"),
])
def test_title_center_goes_above_or_below_the_face(face, W, H, where):
    from adpilot.video import assemble as A

    portrait = H > W
    frame = _frame(face, W, H)
    c = A.title_center(frame, W, H)
    need = A.TITLE_NEED[portrait]
    if where == "default":
        assert c == A.TITLE_BANDS[portrait][0]
        return
    fb = A.face_band(frame)
    assert fb is not None
    top, bottom = c - need / 2, c + need / 2
    if where == "above":
        assert bottom <= fb[0] + 0.001 and top >= A.TOP_LIMIT - 0.001, (c, fb)
    elif where == "below":
        assert top >= fb[1] - 0.001 and bottom <= A.BOTTOM_LIMIT[portrait] + 0.001, (c, fb)
    else:
        assert c in A.TITLE_BANDS[portrait]
        assert c == max(A.TITLE_BANDS[portrait], key=lambda b: abs(b - (fb[0] + fb[1]) / 2))
    # the title block never overlaps the face when there is room above or below
    if where in ("above", "below"):
        assert bottom <= fb[0] + 0.001 or top >= fb[1] - 0.001


def test_captions_avoid_the_measured_title_band_and_the_face_box():
    from adpilot.video import captions as C

    W, H = 1080, 1920
    default = C.avoid_boxes(W, H, headline=True, watermark=False)
    low = C.avoid_boxes(W, H, headline=True, watermark=False, bands=[0.60])
    assert default != low
    # the default band sits where the title is drawn without a face (0.30 of H, portrait)
    ys = [(b[1] / H, b[3] / H) for b in default]
    assert any(y0 <= 0.30 <= y1 for y0, y1 in ys)
    ys = [(b[1] / H, b[3] / H) for b in low]
    assert any(y0 <= 0.60 <= y1 for y0, y1 in ys) and not any(y0 <= 0.30 <= y1 for y0, y1 in ys)


# --------------------------------------------------------------------------- #
# 4. the first comment
# --------------------------------------------------------------------------- #
def test_first_comment_phrases_in_five_languages_and_by_objective():
    from adpilot.publish import first_comment as fc

    assert set(fc.PHRASES) == {"en", "ro", "el", "fr", "de"}
    for lang, table in fc.PHRASES.items():
        assert set(table) == {"signup", "buy", "lead", "default"}
        assert all(2 < len(v) < 40 for v in table.values())
    assert fc.text("https://mouflon.top", "ro", objective="subscriptions") == "Înscrie-te aici 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "en", objective="sales") == "Buy now 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "de", objective="leads") == "Kontakt aufnehmen 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "el", objective="awareness") == "Μάθετε περισσότερα 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "fr") == "En savoir plus 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "xx") == "Find out more 👉 https://mouflon.top"
    # the ad's own button label wins when it is a plain short phrase
    assert fc.text("https://mouflon.top", "ro", cta="Construiește acum", objective="sales") \
        == "Construiește acum 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "en", cta="mouflon.top", objective="sales") == "Buy now 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "en", cta="x" * 80) == "Find out more 👉 https://mouflon.top"
    assert fc.text("https://mouflon.top", "en", cta="Learn more:") == "Learn more 👉 https://mouflon.top"
    assert fc.text(None, "en") is None and fc.text("mouflon.top", "en") is None
    assert fc.text("javascript:alert(1)", "en") is None


def _connect(account, page="111", ig="1784"):
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": f"PT-{page}", "target": page, "name": "Page One",
                                 "kind": "page"}, account)
    connections.save_connection({"platform": "instagram", "token": f"PT-{page}", "target": ig, "name": "@demo",
                                 "kind": "ig_business", "parent": f"meta:{page}"}, account)
    connections.invalidate()


def _image(aid, w=1080, h=1350) -> str:
    from adpilot import gallery

    return gallery.save(_png(w, h, (10, 120, 140, 255)), aid)[1]


def test_preview_plans_a_first_comment_for_media_posts_on_meta_networks(env):
    cust, other, aid, oid, fake = env
    _connect(aid)
    from adpilot.publish import connections

    connections.save_connection({"platform": "linkedin", "token": "LT", "target": "urn:li:org:1", "name": "Acme",
                                 "kind": "org"}, aid)
    connections.invalidate()
    img = _image(aid)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": "Software your business runs on",
                                            "media": [{"url": img}], "cta": "Construiește acum",
                                            "objective": "sales",
                                            "destinations": ["meta:111", "instagram:1784", "linkedin:urn:li:org:1"]})
    assert r.status_code == 200, r.text
    by = {d["network"]: d for d in r.json()["destinations"]}
    assert by["meta"]["first_comment"] == "Construiește acum 👉 https://mouflon.top"
    assert by["instagram"]["first_comment"] == "Construiește acum 👉 https://mouflon.top"
    assert by["linkedin"]["first_comment"] is None             # a link post carries its own card
    # a text-only post gets no comment; an explicit link wins over the brand site
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": "Hello", "destinations": ["meta:111"]})
    assert r.json()["destinations"][0]["first_comment"] is None
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": "Hello", "media": [{"url": img}],
                                            "link": "https://mouflon.top/pricing", "objective": "subscriptions",
                                            "destinations": ["meta:111"]})
    assert r.json()["destinations"][0]["first_comment"] == "Sign up here 👉 https://mouflon.top/pricing"


def test_facebook_publish_posts_the_first_comment_under_the_live_post(env):
    cust, other, aid, oid, fake = env
    _connect(aid)
    from graph_fake import graph_error

    fake.on("POST", "111/feed", graph_error(100, "(#100) Only owners of the URL have the ability to specify the picture, name, thumbnail or description params."))
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    fake.on("POST", "111_9/comments", {"id": "111_9_c1"})
    img = _image(aid)
    r = cust.post("/publish", json={"brand": "mouflon", "caption": "Hi", "media": [{"url": img}],
                                    "cta": "Learn more", "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    post = r.json()["posts"][0]
    assert post["status"] == "posted"
    sent = fake.sent("POST", "111_9/comments")
    assert len(sent) == 1 and sent[0]["message"] == "Learn more 👉 https://mouflon.top"
    assert post["result"]["raw"]["first_comment"] == {"ok": True, "id": "111_9_c1",
                                                      "text": "Learn more 👉 https://mouflon.top"}


def test_missing_comment_permission_never_fails_the_publish(env):
    cust, other, aid, oid, fake = env
    from graph_fake import graph_error

    _connect(aid)
    fake.on("POST", "111/feed", graph_error(100, "(#100) Only owners of the URL have the ability to specify the picture, name, thumbnail or description params."))
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    fake.on("POST", "111_9/comments", graph_error(200, "(#200) Requires pages_manage_engagement permission"))
    img = _image(aid)
    r = cust.post("/publish", json={"brand": "mouflon", "caption": "Hi", "media": [{"url": img}],
                                    "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["remote_id"] == "111_9"
    fc = post["result"]["raw"]["first_comment"]
    assert fc["ok"] is False and fc["needs_scope"] is True and "pages_manage_engagement" in fc["error"]


def test_instagram_publish_comments_after_media_publish(env):
    cust, other, aid, oid, fake = env
    _connect(aid)
    ig = "1784"
    fake.on("GET", f"{ig}/content_publishing_limit", {"data": [{"quota_usage": 2, "config": {"quota_total": 100}}]})
    fake.on("POST", f"{ig}/media", {"id": "C1"})
    fake.on("GET", "C1", {"status_code": "FINISHED"})
    fake.on("POST", f"{ig}/media_publish", {"id": "M1"})
    fake.on("GET", "M1", {"permalink": "https://www.instagram.com/p/M1/"})
    fake.on("POST", "M1/comments", {"id": "M1_c1"})
    img = _image(aid, 1080, 1350)
    r = cust.post("/publish", json={"brand": "mouflon", "caption": "Hi", "media": [{"url": img}],
                                    "objective": "sales", "destinations": [f"instagram:{ig}"]})
    assert r.status_code == 200, r.text
    post = r.json()["posts"][0]
    assert post["status"] == "posted", post
    sent = fake.sent("POST", "M1/comments")
    assert len(sent) == 1 and sent[0]["message"] == "Buy now 👉 https://mouflon.top"


def test_meta_login_asks_for_the_comment_permissions_only_when_the_app_has_them(env, monkeypatch):
    """Facebook refuses the WHOLE login ("Invalid Scopes") when an app asks for a
    permission it was not granted, so the comment scopes stay out of the request until
    the operator turns them on; the publish scopes are unchanged either way."""
    from adpilot.publish import base, meta

    monkeypatch.setenv("META_APP_ID", "123")
    monkeypatch.setenv("META_APP_SECRET", "s3cret")
    monkeypatch.delenv("META_LOGIN_CONFIG_ID", raising=False)
    monkeypatch.delenv("META_COMMENT_SCOPES", raising=False)
    c = base.get("meta")
    url = c.auth_url("st", "https://studio.example/connect/meta/callback")
    assert "pages_manage_engagement" not in url and "instagram_manage_comments" not in url
    for s in meta.REQUIRED_SCOPES:
        assert s in url
    monkeypatch.setenv("META_COMMENT_SCOPES", "1")
    url = c.auth_url("st", "https://studio.example/connect/meta/callback")
    assert "pages_manage_engagement" in url and "instagram_manage_comments" in url
    assert not set(meta.COMMENT_SCOPES) & set(meta.REQUIRED_SCOPES)   # never required to publish
