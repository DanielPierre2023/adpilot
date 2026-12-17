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
    card = dict(fb["link_card"])
    photo_caption = card.pop("photo_caption")
    assert card == {"link": "https://mouflon.top", "domain": "mouflon.top", "name": "Wake up wild",
                    "description": "A mountain story for city minds. Read it tonight.",
                    "cta_type": "LEARN_MORE", "verified": True, "reason": None, "format": "link", "fallback": "photo"}
    assert "https://mouflon.top" not in fb["caption"]            # the card carries the link, not the caption
    assert "https://mouflon.top" in photo_caption                # the photo post's caption, should Facebook refuse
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


def test_preview_plans_the_link_post_anyway_and_explains_when_the_domain_is_not_verified(env):
    cust, aid, fake = env
    fake.on("GET", "", NOT_OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    # Facebook, not the pre-check, decides: the link post with the creative is tried; the
    # fallback is a photo post whose caption carries the link line
    assert fb["format"] == "link" and fb["link_card"]["verified"] is False
    assert fb["link_card"]["fallback"] == "photo" and "https://mouflon.top" in fb["link_card"]["photo_caption"]
    assert "https://mouflon.top" not in fb["caption"]
    warn = [i for i in fb["issues"] if i["code"] == "domain_unverified"]
    assert len(warn) == 1 and warn[0]["level"] == "warning"
    msg = warn[0]["message"]
    assert "mouflon.top" in msg and "Business Manager" in msg and "Connect assets" in msg
    assert "still tries your creative" in msg and "photo post" in msg and "does not own the link's domain" in msg
    # "not verified" is never remembered: the user verifies the domain and the very next
    # preview shows the verified card (only a yes is cached)
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    assert r.json()["destinations"][0]["link_card"]["verified"] is True and len(fake.sent("GET", "")) == 2
    fake.on("GET", "", NOT_OWNED)
    from adpilot.publish import link_card

    link_card.forget()                                            # the yes is remembered; drop it for the rest
    # asked for explicitly, the fallback is the plain card with the site's own picture
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "format": "link", "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert fb["format"] == "link" and fb["link_card"]["fallback"] == "card"
    assert "photo_caption" not in fb["link_card"]
    assert "own preview picture" in [i for i in fb["issues"] if i["code"] == "domain_unverified"][0]["message"]
    # Facebook unreachable: nothing breaks, the link post is still planned
    fake.routes.clear()
    link_card.forget()
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    assert r.status_code == 200 and r.json()["destinations"][0]["format"] == "link"
    lc = r.json()["destinations"][0]["link_card"]
    assert lc["verified"] is None and "no fake for" in lc["reason"]
    assert "could not be asked" in [i for i in r.json()["destinations"][0]["issues"] if i["code"] == "domain_unverified"][0]["message"]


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
    assert post["result"]["raw"]["link_card"] == {"format": "link", "custom_picture": True, "verified": True,
                                                  "button": "SIGN_UP", "card_picture": "creative"}
    assert post["result"]["raw"]["first_comment"]["ok"] is True
    assert post["permalink"] == "https://www.facebook.com/111/posts/9"


REFUSED = "(#100) Only owners of the URL have the ability to specify the picture, name, thumbnail or description params."


def test_facebook_decides_the_pre_check_only_warns(env):
    """The pre-check says no (it lags behind Business Manager, or the Page was just
    connected) but Facebook accepts the custom card: the creative goes out ON the card."""
    cust, aid, fake = env
    fake.on("GET", "", NOT_OWNED)
    fake.on("POST", "", {"success": True})                        # the re-scrape of the link
    fake.on("POST", "111/feed", {"id": "111_12"})
    fake.on("GET", "111_12", {"permalink_url": "https://www.facebook.com/111/posts/12"})
    fake.on("POST", "111_12/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "link", post
    f = fake.sent("POST", "111/feed")[0]
    assert f["picture"].startswith(ORIGIN + "/m/image/") and f["name"] == "Wake up wild"
    assert fake.sent("POST", "111/photos") == []
    card = post["result"]["raw"]["link_card"]
    assert card["format"] == "link" and card["custom_picture"] is True and card["verified"] is False
    # the "no" made the connector re-scrape the link once and ask again (the reference's pre-scrape)
    scrapes = fake.sent("POST", "")
    assert len(scrapes) == 1 and scrapes[0]["id"] == "https://mouflon.top" and scrapes[0]["scrape"] == "true"
    assert len(fake.sent("GET", "")) == 3                         # plan pre-check, ask, ask again after the scrape


def test_unverified_domain_falls_back_to_a_photo_post_only_when_facebook_refuses(env):
    cust, aid, fake = env
    fake.on("GET", "", NOT_OWNED)
    fake.on("POST", "", {"success": True})
    fake.on("POST", "111/feed", graph_error(100, REFUSED))
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_7"})
    fake.on("GET", "111_7", {"permalink_url": "https://www.facebook.com/111/posts/7"})
    fake.on("POST", "111_7/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted", post
    feed = fake.sent("POST", "111/feed")
    assert len(feed) == 1 and "picture" in feed[0]                # the creative on the card was tried first
    photos = fake.sent("POST", "111/photos")
    assert len(photos) == 1 and "https://mouflon.top" in photos[0]["caption"]   # the photo post keeps the link
    assert post["permalink"] == "https://www.facebook.com/111/posts/7"
    card = post["result"]["raw"]["link_card"]
    assert card["format"] == "post" and card["custom_picture"] is False and card["verified"] is False
    assert card["refused"] == REFUSED and "refused the creative" in card["note"]
    assert card["reason"] == "Facebook says this Page does not own the link's domain"
    assert post["result"]["raw"]["first_comment"]["ok"] is True
    # explicit link post: the plain card (the site's own picture) and the button are kept
    fake.on("POST", "111/feed", [graph_error(100, REFUSED), {"id": "111_8"}])
    fake.on("GET", "111_8", {"permalink_url": "https://www.facebook.com/111/posts/8"})
    fake.on("POST", "111_8/comments", {"id": "c2"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "format": "link", "objective": "sales", "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "link", post
    feed = fake.sent("POST", "111/feed")
    assert len(feed) == 3 and "picture" in feed[1] and "picture" not in feed[2] and "name" not in feed[2]
    assert feed[2]["link"] == "https://mouflon.top" and json.loads(feed[2]["call_to_action"])["type"] == "SHOP_NOW"
    card = post["result"]["raw"]["link_card"]
    assert card["format"] == "link" and card["custom_picture"] is False and card["button"] == "SHOP_NOW"
    assert card["refused"] == REFUSED
    assert len(fake.sent("POST", "")) == 1                        # the re-scrape runs once per link, not per post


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
    assert card["verified"] is None and card["custom_picture"] is False and "refused the creative" in card["note"]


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
    lc = dict(fb["options"]["link_card"])
    assert "https://mouflon.top" in lc.pop("photo_caption")
    assert lc == {"name": "Sleep like a stone", "description": "Wool duvets, made in the Carpathians.",
                  "cta_type": "SHOP_NOW", "domain": "mouflon.top", "fallback": "photo"}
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


# --------------------------------------------------------------------------- #
# the card picture: Facebook shows it at 1.91:1, so the card gets the creative's
# card-size rendition (headline, button and logo inside), never a cropped feed picture
# --------------------------------------------------------------------------- #
def _generate(cust, monkeypatch, platform="meta"):
    import adpilot.api.app  # noqa: F401  (the module; adpilot.api.app the attribute is the FastAPI object)

    monkeypatch.setattr(sys.modules["adpilot.api.app"], "_rp_ensure_logo", lambda *a, **k: None)   # no website fetch
    r = cust.post("/generate", json={"brand": "mouflon", "platforms": [platform], "n_variants": 1})
    assert r.status_code == 200, r.text
    v = r.json()["variants"][0]
    return v, v["ad_copy"]["extra"]


def _gallery_id(url: str) -> str:
    from urllib.parse import urlparse

    from adpilot import gallery

    return gallery.ref_id(urlparse(url).path.replace("/m/image/", "/gallery/"))


def test_the_card_picture_is_the_creatives_card_size_rendition(env, monkeypatch):
    cust, aid, fake = env
    v, x = _generate(cust, monkeypatch)
    sizes = {c["placement"]: (c["width"], c["height"]) for c in x["creatives"]}
    assert sizes["landscape"] == (1200, 628)                      # rendered at generation for Facebook
    card_img = next(c for c in x["creatives"] if c["placement"] == "landscape")
    primary = x["image_url"]                                      # the 1:1 feed picture the studio publishes
    assert x["placement"] == "square" and _gallery_id(primary) != card_img["image_id"]
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": primary}],
                                            "concept_id": x["concept_id"], "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert fb["format"] == "link"
    assert fb["link_card"]["picture"] == card_img["image_url"] and fb["link_card"]["picture_size"] == [1200, 628]
    assert not [i for i in fb["issues"] if i["code"] == "card_crop"]
    # the post itself: the card picture is the card-size rendition, the message and card unchanged
    fake.on("POST", "111/feed", {"id": "111_21"})
    fake.on("GET", "111_21", {"permalink_url": "https://www.facebook.com/111/posts/21"})
    fake.on("POST", "111_21/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": primary}],
                                    "concept_id": x["concept_id"], "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["format"] == "link", post
    f = fake.sent("POST", "111/feed")[0]
    assert f["picture"].startswith(ORIGIN + "/m/image/") and _gallery_id(f["picture"]) == card_img["image_id"]
    assert f["name"] == "Wake up wild" and f["link"] == "https://mouflon.top"
    assert post["result"]["raw"]["link_card"]["card_picture"] == "wide"
    # the stored post remembers the card picture as an own-media path (never a signed URL)
    stored = cust.get(f"/publish/posts/{post['id']}").json()
    assert stored["options"]["link_card"]["picture"] == card_img["image_url"]


def test_the_photo_fallback_keeps_the_feed_creative_not_the_card_picture(env, monkeypatch):
    cust, aid, fake = env
    v, x = _generate(cust, monkeypatch)
    primary = x["image_url"]
    fake.on("GET", "", NOT_OWNED)
    fake.on("POST", "", {"success": True})
    fake.on("POST", "111/feed", graph_error(100, REFUSED))
    fake.on("POST", "111/photos", {"id": "ph9", "post_id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    fake.on("POST", "111_9/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": primary}],
                                    "destinations": ["meta:111"]})
    post = r.json()["posts"][0]
    assert post["status"] == "posted" and post["result"]["raw"]["link_card"]["format"] == "post", post
    card_id = next(c["image_id"] for c in x["creatives"] if c["placement"] == "landscape")
    assert _gallery_id(fake.sent("POST", "111/feed")[0]["picture"]) == card_id      # the card was tried wide
    photo = fake.sent("POST", "111/photos")[0]
    assert _gallery_id(photo["url"]) == _gallery_id(primary)                        # the photo post: full creative


def test_an_older_creative_gets_its_card_rendition_the_first_time_it_is_published(env, monkeypatch):
    """A concept rendered before the card size existed: the publish lays the card-size
    picture out from the creative's own document, stores it and adds it to the concept
    (so the next publish reuses it). The studio's concept hint is not needed."""
    from adpilot.render import pipeline as _rp
    from adpilot.store import get_store

    cust, aid, fake = env
    v, x = _generate(cust, monkeypatch)
    cid = x["concept_id"]
    rec = get_store().get_record(_rp.CONCEPTS, cid, aid)
    rec["docs"] = [d for d in rec["docs"] if d["placement"] != "landscape"]
    get_store().put_record(_rp.CONCEPTS, cid, {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}, aid)
    before = {d["image_id"] for d in rec["docs"]}
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": x["image_url"]}],
                                            "destinations": ["meta:111"]})
    lc = r.json()["destinations"][0]["link_card"]
    assert lc["picture"] and lc["picture_size"] == [1200, 628]
    new_id = _gallery_id(lc["picture"])
    assert new_id not in before
    img = cust.get(lc["picture"])
    assert img.status_code == 200 and Image.open(io.BytesIO(img.content)).size == (1200, 628)
    after = get_store().get_record(_rp.CONCEPTS, cid, aid)
    wide = [d for d in after["docs"] if d["placement"] == "landscape"]
    assert len(wide) == 1 and wide[0]["image_id"] == new_id and wide[0]["id"] == f"{cid}-landscape"
    doc = cust.get(f"/creatives/{cid}-landscape").json()
    assert (doc["width"], doc["height"]) == (1200, 628) and doc["concept_id"] == cid
    assert {la["role"] for la in doc["layers"]} >= {"headline", "cta"}
    # the second preview reuses it: no new picture
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": x["image_url"]}],
                                            "destinations": ["meta:111"]})
    assert _gallery_id(r.json()["destinations"][0]["link_card"]["picture"]) == new_id


def test_an_uploaded_picture_warns_that_facebook_crops_it_and_a_wide_one_does_not(env):
    cust, aid, fake = env
    fake.on("GET", "", OWNED)
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                            "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert fb["format"] == "link" and "picture" not in fb["link_card"]
    warn = [i for i in fb["issues"] if i["code"] == "card_crop"]
    assert len(warn) == 1 and warn[0]["level"] == "warning" and "1080x1350" in warn[0]["message"]
    assert "1.91:1" in warn[0]["message"] and "photo post" in warn[0]["message"]
    r = cust.post("/publish/preview", json={"brand": "mouflon", "caption": CAPTION,
                                            "media": [{"url": _image(aid, 1200, 628)}], "destinations": ["meta:111"]})
    fb = r.json()["destinations"][0]
    assert "picture" not in fb["link_card"] and not [i for i in fb["issues"] if i["code"] == "card_crop"]
    # a warning never blocks the post
    fake.on("POST", "111/feed", {"id": "111_31"})
    fake.on("GET", "111_31", {"permalink_url": "https://www.facebook.com/111/posts/31"})
    fake.on("POST", "111_31/comments", {"id": "c"})
    r = cust.post("/publish", json={"brand": "mouflon", "caption": CAPTION, "media": [{"url": _image(aid)}],
                                    "destinations": ["meta:111"]})
    assert r.status_code == 200 and r.json()["posts"][0]["status"] == "posted"


def test_a_card_picture_of_another_workspace_is_never_sent(env):
    """Defence in depth: the stored card picture goes through the same ownership check
    as every other media reference when the post is sent."""
    from adpilot import gallery
    from adpilot.publish.publishers import _payload

    cust, aid, fake = env
    mine = gallery.save(_png(1200, 628), aid)
    theirs = gallery.save(_png(1200, 628), "someone-else")
    rec = {"platform": "meta", "accountId": aid, "caption": "x", "link": "https://mouflon.top",
           "image": f"/gallery/{mine[0]}.png", "format": "link",
           "options": {"link_card": {"name": "n", "picture": f"/gallery/{theirs[0]}.png", "picture_size": [1200, 628]}}}
    card = _payload(rec, "meta").extra["link_card"]
    assert "picture" not in card and "picture_size" not in card and card["name"] == "n"
    rec["options"]["link_card"]["picture"] = f"/gallery/{mine[0]}.png"
    card = _payload(rec, "meta").extra["link_card"]
    assert card["picture"].startswith(ORIGIN + "/m/image/") and card["picture_size"] == [1200, 628]
    assert rec["options"]["link_card"]["picture"] == f"/gallery/{mine[0]}.png"     # the stored post is untouched
