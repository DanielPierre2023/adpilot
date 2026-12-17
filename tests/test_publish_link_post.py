"""The Facebook LINK POST (publish/link_card.py): the picture with the link card
(domain, headline, description) and a button under it, the unit the user wants to see
under every creative; and the SVG brand logo on pictures.

Every Graph call goes to tests/graph_fake.py: nothing reaches Meta.
"""
from __future__ import annotations

import io
import json
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from graph_fake import FakeGraph, graph_error

ORIGIN = "https://studio.example"
OWNED = {"id": "https://mouflon.top", "ownership_permissions": {"can_customize_link_posts": True}}
NOT_OWNED = {"id": "https://mouflon.top", "ownership_permissions": {"can_customize_link_posts": False}}
SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect x="4" y="4" width="56" height="56" '
       b'rx="12" fill="#0504AA"/><circle cx="32" cy="32" r="14" fill="#ffffff"/></svg>')


def _png(w=320, h=120, color=(200, 30, 30, 255)) -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("ADPILOT_FB_NATIVE_SCHEDULE", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import link_card

    users.invalidate()
    accounts.invalidate()
    link_card.forget()
    fake = FakeGraph(monkeypatch)
    from adpilot.api.app import app

    cust = TestClient(app, base_url="https://testserver")
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert cust.post("/brands", json={"name": "Mouflon", "slug": "mouflon", "url": "https://mouflon.top",
                                      "tagline": "Stories from the mountain", "languages": ["en"]}).status_code == 200
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": "PT-111", "target": "111", "name": "Page One",
                                 "kind": "page"}, aid)
    connections.save_connection({"platform": "instagram", "token": "PT-111", "target": "1784", "name": "@demo",
                                 "kind": "ig_business", "parent": "meta:111"}, aid)
    connections.invalidate()
    return cust, aid, fake


def _image(aid, w=1080, h=1350) -> str:
    from adpilot import gallery

    return gallery.save(_png(w, h, (10, 120, 140, 255)), aid)[1]


CAPTION = "Wake up wild\n\nA mountain story for city minds. Read it tonight.\n\n#mouflon #story"


# --------------------------------------------------------------------------- #
# the plan: when the domain is verified the picture goes out as a link post
# --------------------------------------------------------------------------- #
def test_preview_makes_a_link_post_when_the_page_owns_the_domain(env):
    cust, aid, fake = env
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "cta": "Read the story", "destinations": ["meta:111", "instagram:1784"]})
    assert r.status_code == 200, r.text
    by = {d["network"]: d for d in r.json()["destinations"]}
    fb = by["meta"]
    assert fb["format"] == "link"
    assert fb["link_card"] == {"link": "https://mouflon.top", "domain": "mouflon.top", "name": "Wake up wild",
                               "description": "A mountain story for city minds. Read it tonight.",
                               "cta_type": "LEARN_MORE", "verified": True, "reason": None, "format": "link"}
    assert "https://mouflon.top" not in fb["caption"]            # the card carries the link, not the caption
    assert fb["first_comment"] == "Read the story 👉 https://mouflon.top"
    assert not [i for i in fb["issues"] if i["code"] == "domain_unverified"]
    # Instagram has no link posts: picture post, link line in the caption, first comment
    assert by["instagram"]["format"] == "post" and by["instagram"]["link_card"] is None
    assert "https://mouflon.top" in by["instagram"]["caption"]
    # the ownership answer is remembered for the preview: one Graph call for two previews
    sent = fake.sent("GET", "")
    assert len(sent) == 1 and sent[0]["id"] == "https://mouflon.top"
    assert sent[0]["fields"] == "ownership_permissions{can_customize_link_posts}"
    cust.post("/publish/preview", json={"brand": "mouflon", "caption": "Again", "media": [{"url": _image(aid)}],
                                        "destinations": ["meta:111"]})
    assert len(fake.sent("GET", "")) == 1


def test_preview_keeps_a_photo_post_and_explains_when_the_domain_is_not_verified(env):
    cust, aid, fake = env
    fake.on("GET", "", NOT_OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert fb["format"] == "post" and fb["link_card"]["verified"] is False and fb["link_card"]["format"] == "post"
    assert "https://mouflon.top" in fb["caption"]                 # photo post: the link line stays
    # "not verified" is never remembered: the user verifies the domain and the very next
    # preview shows the link post (only a yes is cached)
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    assert r.json()["destinations"][0]["format"] == "link" and len(fake.sent("GET", "")) == 2
    fake.on("GET", "", NOT_OWNED)
    from adpilot.publish import link_card

    link_card.forget()                                            # the yes is remembered; drop it for the rest
    warn = [i for i in fb["issues"] if i["code"] == "domain_unverified"]
    assert len(warn) == 1 and warn[0]["level"] == "warning"
    assert "mouflon.top" in warn[0]["message"] and "Business Manager" in warn[0]["message"]
    # asked for explicitly, the link post is kept and the warning says the card shows the site's picture
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "format": "link", "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert fb["format"] == "link"
    assert "own preview picture" in [i for i in fb["issues"] if i["code"] == "domain_unverified"][0]["message"]
    # Facebook unreachable: nothing breaks, the post stays a photo post
    fake.routes.clear()
    link_card.forget()
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    assert r.status_code == 200 and r.json()["destinations"][0]["format"] == "post"
    lc = r.json()["destinations"][0]["link_card"]
    assert lc["verified"] is None and "no fake for" in lc["reason"]
    assert "could not be asked" in [i for i in r.json()["destinations"][0]["issues"] if i["code"] == "domain_unverified"][0]["message"]
    # a no carries Facebook's reason and the Connect-assets hint
    fake.on("GET", "", NOT_OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    lc = r.json()["destinations"][0]["link_card"]
    assert lc["verified"] is False and "does not own" in lc["reason"]
    assert "Connect assets" in [i for i in r.json()["destinations"][0]["issues"] if i["code"] == "domain_unverified"][0]["message"]


def test_link_post_needs_one_picture_and_a_link():
    from adpilot.publish import specs
    from adpilot.publish.media import MediaRef

    img = MediaRef(type="image", url="https://x/a.png")
    vid = MediaRef(type="video", url="https://x/a.mp4")
    assert specs.resolve_format("meta", "link", [img]) == "link"
    assert specs.resolve_format("meta", "link", [vid]) == "post"
    assert specs.resolve_format("meta", "link", [img, img]) == "carousel"
    assert specs.resolve_format("meta", "link", []) == "post"
    codes = [i["code"] for i in specs.validate("meta", "link", "Hi", [img])]
    assert codes == ["link_required"]
    assert specs.validate("meta", "link", "Hi", [img], link="https://mouflon.top") == []
    assert "link" in specs.spec("meta")["formats"] and "link" not in specs.spec("instagram")["formats"]
    assert [i["code"] for i in specs.validate("instagram", "link", "Hi", [img], link="https://x")] == ["format"]


# --------------------------------------------------------------------------- #
# the publish: POST /{page}/feed with link, picture, name, description, button
# --------------------------------------------------------------------------- #
def test_facebook_publishes_the_creative_as_a_link_post_with_card_and_button(env):
    cust, aid, fake = env
    fake.on("GET", "", OWNED)
    fake.on("POST", "111/feed", {"id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    fake.on("POST", "111_9/comments", {"id": "111_9_c1"})
    img = _image(aid)
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": img}],
                                    "cta": "Înscrie-te acum", "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "link", post
    assert post["link"] == "https://mouflon.top"
    assert fake.sent("POST", "111/photos") == []                 # never a photo post
    feed = fake.sent("POST", "111/feed")
    assert len(feed) == 1
    f = feed[0]
    assert f["link"] == "https://mouflon.top"
    assert f["picture"].startswith(ORIGIN + "/m/image/")         # the creative is the card picture
    assert f["name"] == "Wake up wild"
    assert f["description"] == "A mountain story for city minds. Read it tonight."
    assert json.loads(f["call_to_action"]) == {"type": "SIGN_UP", "value": {"link": "https://mouflon.top"}}
    assert "https://mouflon.top" not in f["message"] and "Wake up wild" in f["message"]
    # the ownership pre-check ran before the post (the reference requires it for new links)
    kinds = [(m, p) for (m, p, _d) in fake.calls]
    assert kinds.index(("GET", "")) < kinds.index(("POST", "111/feed"))
    assert post["result"]["raw"]["link_card"] == {"custom_picture": True, "verified": True, "button": "SIGN_UP"}
    assert post["result"]["raw"]["first_comment"]["ok"] is True
    assert post["permalink"] == "https://www.facebook.com/111/posts/9"


def test_unverified_domain_posts_the_picture_as_a_photo_post_unless_a_link_post_is_asked_for(env):
    cust, aid, fake = env
    fake.on("GET", "", NOT_OWNED)
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_7"})
    fake.on("GET", "111_7", {"permalink_url": "https://www.facebook.com/111/posts/7"})
    fake.on("POST", "111_7/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "post"
    assert len(fake.sent("POST", "111/photos")) == 1 and fake.sent("POST", "111/feed") == []
    # explicit link post: no custom picture/name (Facebook would refuse them), but the button
    fake.on("POST", "111/feed", {"id": "111_8"})
    fake.on("GET", "111_8", {"permalink_url": "https://www.facebook.com/111/posts/8"})
    fake.on("POST", "111_8/comments", {"id": "c2"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "format": "link", "objective": "sales", "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "link", post
    f = fake.sent("POST", "111/feed")[0]
    assert "picture" not in f and "name" not in f and f["link"] == "https://mouflon.top"
    assert json.loads(f["call_to_action"])["type"] == "SHOP_NOW"
    assert post["result"]["raw"]["link_card"] == {"custom_picture": False, "verified": False, "button": "SHOP_NOW",
                                                  "reason": "Facebook says this Page does not own the link's domain"}


def test_a_refused_button_never_loses_the_post(env):
    cust, aid, fake = env
    fake.on("GET", "", OWNED)
    fake.on("POST", "111/feed", [graph_error(100, "(#100) Invalid parameter call_to_action"), {"id": "111_5"}])
    fake.on("GET", "111_5", {"permalink_url": "https://www.facebook.com/111/posts/5"})
    fake.on("POST", "111_5/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted", post
    feed = fake.sent("POST", "111/feed")
    assert len(feed) == 2 and "call_to_action" in feed[0] and "call_to_action" not in feed[1]
    assert feed[1]["picture"] == feed[0]["picture"]
    card = post["result"]["raw"]["link_card"]
    assert card["button"] is None and "refused the button" in card["note"]


def test_when_facebook_cannot_be_asked_the_custom_card_is_tried_and_dropped_if_refused(env):
    cust, aid, fake = env
    # no fake for the URL node: the ownership question fails (network / token) -> None
    fake.on("POST", "111/feed", [graph_error(100, "(#100) Param picture: link ownership required"),
                                 {"id": "111_6"}])
    fake.on("GET", "111_6", {"permalink_url": "https://www.facebook.com/111/posts/6"})
    fake.on("POST", "111_6/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "format": "link", "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted", post
    feed = fake.sent("POST", "111/feed")
    assert len(feed) == 2 and "picture" in feed[0] and "picture" not in feed[1]
    assert "call_to_action" in feed[1]                             # the button is kept
    card = post["result"]["raw"]["link_card"]
    assert card["verified"] is None and card["custom_picture"] is False and "custom card" in card["note"]


def test_publish_all_carries_the_variant_headline_and_description_to_the_card(env):
    cust, aid, fake = env
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/all", json={"brand": "mouflon", "variants": [
        {"platform": "meta", "caption": "Body text", "media": [{"url": _image(aid)}], "headline": "Sleep like a stone",
         "description": "Wool duvets, made in the Carpathians.", "cta": "Cumpără acum"}]})
    assert r.status_code == 200, r.text
    posts = r.json()["posts"]
    fb = [p for p in posts if p["platform"] == "meta"][0]
    assert fb["format"] == "link"
    assert fb["options"]["link_card"] == {"name": "Sleep like a stone", "description": "Wool duvets, made in the Carpathians.",
                                          "cta_type": "SHOP_NOW", "domain": "mouflon.top"}
    assert "https://mouflon.top" not in fb["caption"]
    ig = [p for p in posts if p["platform"] == "instagram"][0]
    assert ig["format"] == "post" and "link_card" not in (ig.get("options") or {})


def test_button_type_from_the_label_in_five_languages_and_from_the_objective():
    from adpilot.publish.link_card import build, cta_type

    assert cta_type("Sign up") == cta_type("Înscrie-te") == cta_type("Εγγραφείτε εδώ") == cta_type("Inscrivez-vous") \
        == cta_type("Jetzt anmelden") == "SIGN_UP"
    assert cta_type("Buy now") == cta_type("Cumpără acum") == cta_type("Αγοράστε τώρα") == cta_type("Achetez") \
        == cta_type("Jetzt kaufen") == "SHOP_NOW"
    assert cta_type("Subscribe") == cta_type("Abonează-te") == cta_type("Abonnez-vous") == cta_type("Abonnieren") \
        == "SUBSCRIBE"
    assert cta_type("Download the app") == cta_type("Descarcă") == cta_type("Télécharger") == "DOWNLOAD"
    assert cta_type("Book a table") == cta_type("Rezervă") == cta_type("Réservez") == "BOOK_TRAVEL"
    assert cta_type("Get a quote") == cta_type("Cere ofertă") == cta_type("Angebot anfordern") == "GET_QUOTE"
    assert cta_type("Watch the film") == cta_type("Urmărește") == "WATCH_MORE"
    assert cta_type("Construiește acum") == cta_type("Learn more") == cta_type("") == "LEARN_MORE"
    assert cta_type("Reorder") == "LEARN_MORE"                    # "order" matches whole words only
    assert cta_type(None, "sales") == "SHOP_NOW" and cta_type(None, "subscriptions") == "SUBSCRIBE"
    assert cta_type(None, "leads") == "SIGN_UP" and cta_type(None, "awareness") == "LEARN_MORE"
    assert cta_type("Hello", "sales") == "SHOP_NOW"               # an unknown label: the objective decides

    class B:
        name, tagline = "Mouflon", "Stories from the mountain"

    assert build(None, B()) is None and build("mouflon.top", B()) is None
    c = build("https://mouflon.top/x", B(), caption="#tag only")
    assert c["name"] == "Mouflon" and c["description"] == "Stories from the mountain"
    long = build("https://mouflon.top", B(), headline="w" * 150, description="d " * 200)
    assert len(long["name"]) <= 100 and long["name"].endswith("…") and len(long["description"]) <= 200


# --------------------------------------------------------------------------- #
# the brand logo on pictures when the website only has an SVG badge
# --------------------------------------------------------------------------- #
def test_composer_renders_an_svg_website_logo(monkeypatch):
    from adpilot.generate import compose
    from adpilot.render import logo as _logo

    if not _logo.svg_available():
        pytest.skip("resvg not installed")

    class R:
        content = SVG
        headers = {"content-type": "image/svg+xml"}

        def raise_for_status(self):
            pass

    monkeypatch.setattr("adpilot.netguard.safe_get", lambda *a, **k: R())
    compose._logo_cache.clear()
    img = compose._load_logo("https://mouflon.top/media/mouflon-badge.svg", 300)
    assert img is not None and img.mode == "RGBA"
    assert max(img.size) <= 300 and min(img.size) >= 100
    assert img.getpixel((img.width // 2, img.height // 2))[:3] == (255, 255, 255)      # the white circle


def test_logo_import_reads_the_svg_badge_and_retries_a_remembered_failure(env, monkeypatch):
    from adpilot import gallery
    from adpilot.render import logo as _logo

    if not _logo.svg_available():
        pytest.skip("resvg not installed")
    cust, aid, fake = env
    from adpilot import request_ctx
    from adpilot.store import get_store

    # the brand as the extractor left it: the site's SVG badge icon as the logo
    request_ctx.set_account(aid)
    from adpilot.api.app import load_brands

    b = load_brands()["mouflon"]
    b.logo_url = "https://mouflon.top/media/mouflon-badge.svg"
    b.logo_source = "icon"
    get_store().save_brand(b)
    # an earlier fetch failed (the site was down): the failure is remembered for a day
    calls = []

    def fetch(url):
        calls.append(url)
        return (b"", "") if len(calls) == 1 else (SVG, "image/svg+xml")

    monkeypatch.setattr(_logo, "fetch", fetch)
    assert _logo.logo_asset(b.logo_url, aid) is None
    assert _logo.logo_asset(b.logo_url, aid) is None and len(calls) == 1     # remembered, not fetched again
    r = cust.post("/brands/mouflon/logo/import")                             # the user pressed import: retried
    assert r.status_code == 200, r.text
    assert gallery.ref_id(r.json()["logo_url"]) and len(calls) == 2
    png = gallery.load_image(gallery.ref_id(r.json()["logo_url"]))
    im = Image.open(io.BytesIO(png))
    assert im.format == "PNG" and min(im.size) >= 300
