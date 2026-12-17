"""A published post that carries media gets the website link in its caption, behind a
short call to action in the brand's language (Facebook's /photos endpoint has no link
field, so without this the post never led anywhere)."""
import io

import pytest
from fastapi.testclient import TestClient

from adpilot.publish import link_line as ll
from graph_fake import graph_error
from tests.test_publish_meta import FakeGraph, ORIGIN  # noqa: F401  (fixture plumbing)

REFUSED = "(#100) Only owners of the URL have the ability to specify the picture, name, thumbnail or description params."


class _Brand:
    def __init__(self, languages=None, url="https://brand.example", landing=None):
        self.languages = languages or ["en"]
        self.url = url
        self.default_landing_url = landing


def test_every_language_has_lines_with_the_url_slot():
    assert set(ll.LINES) == {"en", "ro", "el", "fr", "de"}
    for lang, opts in ll.LINES.items():
        assert opts and all("{url}" in o for o in opts), lang


def test_the_line_is_in_the_brands_language_and_stable_per_link():
    ro = ll.apply("Titlu\n\nText.", "https://transilvaniatimes.com/", "ro")
    assert ro.startswith("Titlu\n\nText.\n\n👉 ") and "https://transilvaniatimes.com/" in ro
    assert ro.split("\n\n")[-1] in [o.format(url="https://transilvaniatimes.com/") for o in ll.LINES["ro"]]
    assert ll.apply("x", "https://transilvaniatimes.com/", "ro") == ll.apply("x", "https://transilvaniatimes.com/", "ro")
    assert ll.apply("x", "https://a.example", "xx").endswith(ll.line("https://a.example", "en"))  # unknown → EN
    assert ll.language_of(_Brand(["ro-RO"])) == "ro" and ll.language_of(_Brand(["ja"])) == "en"
    assert ll.language_of(_Brand([])) == "en"


def test_never_twice_never_over_the_limit_never_without_a_real_link():
    cap = "Read it on www.Brand.example today"
    assert ll.apply(cap, "https://brand.example/news", "en") == cap           # host already named
    once = ll.apply("Hi", "https://brand.example", "en")
    assert ll.apply(once, "https://brand.example", "en") == once
    assert ll.apply("Hi", "https://brand.example", "en", caption_max=20) == "Hi"
    assert ll.apply("Hi", "javascript:alert(1)", "en") == "Hi"
    assert ll.apply("Hi", "https://u:p@brand.example", "en") == "Hi"
    assert ll.apply("", "https://brand.example", "en") == ll.line("https://brand.example", "en")


def test_the_link_falls_back_to_the_brands_landing_page_then_its_site():
    b = _Brand(url="https://brand.example", landing="https://brand.example/offer")
    assert ll.link_for("https://x.example/p", b) == "https://x.example/p"
    assert ll.link_for(None, b) == "https://brand.example/offer"
    assert ll.link_for(None, _Brand(url="https://brand.example")) == "https://brand.example"
    assert ll.link_for(None, _Brand(url="not a url")) is None


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    fake = FakeGraph(monkeypatch)
    from adpilot.api.app import app

    c = TestClient(app)
    c.post("/brands", json={"name": "Ziar", "slug": "ziar", "url": "https://ziar.example", "languages": ["ro"]})
    return c, fake


def _png() -> bytes:
    from PIL import Image

    b = io.BytesIO()
    Image.new("RGBA", (1080, 1350), (10, 120, 140, 255)).save(b, format="PNG")
    return b.getvalue()


def _connect(page="111"):
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": f"PT-{page}", "target": page, "name": "Page",
                                 "kind": "page"}, "default")
    connections.invalidate()


def test_a_facebook_photo_post_carries_the_website_link_line(env):
    c, fake = env
    _connect()
    from adpilot import gallery

    img = gallery.save(_png(), None)[1]
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_9"})
    fake.on("GET", "111_9", {"permalink_url": "https://www.facebook.com/111/posts/9"})
    fake.on("POST", "111/feed", graph_error(100, REFUSED))   # the creative on the link card is refused
    body = {"brand": "ziar", "caption": "Transilvania, văzută de aproape", "media": [{"url": img}],
            "link": "https://transilvaniatimes.com/", "destinations": ["meta:111"]}
    pv = c.post("/publish/preview", json=body)
    assert pv.status_code == 200, pv.text
    dest = pv.json()["destinations"][0]
    assert dest["format"] == "link" and dest["caption"] == "Transilvania, văzută de aproape"   # the card carries the link
    shown = dest["link_card"]["photo_caption"]                 # the photo post's caption, should Facebook refuse
    assert shown.startswith("Transilvania, văzută de aproape\n\n👉 ") and "https://transilvaniatimes.com/" in shown
    r = c.post("/publish", json=body)
    assert r.status_code == 200, r.text
    sent = fake.sent("POST", "111/photos")[0]
    assert sent["caption"] == shown                         # what was previewed is what went out
    assert "Află mai multe" in shown or "Povestea completă" in shown or "Citește mai departe" in shown


def test_without_a_variant_link_the_brand_site_is_used_and_text_posts_keep_their_card(env):
    c, fake = env
    _connect()
    from adpilot import gallery

    img = gallery.save(_png(), None)[1]
    fake.on("POST", "111/photos", {"id": "ph1", "post_id": "111_9"})
    # the picture is tried on the link card first; Facebook refuses it (the Page does not own
    # the domain), so the photo post follows, with the link line in its caption
    fake.on("POST", "111/feed", [graph_error(100, REFUSED), {"id": "111_10"}])
    r = c.post("/publish", json={"brand": "ziar", "caption": "Salut", "media": [{"url": img}], "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    assert "https://ziar.example" in fake.sent("POST", "111/photos")[0]["caption"]
    r = c.post("/publish", json={"brand": "ziar", "caption": "Salut", "link": "https://ziar.example/a",
                                 "destinations": ["meta:111"]})
    assert r.status_code == 200, r.text
    feed = fake.sent("POST", "111/feed")[-1]
    assert feed["message"] == "Salut" and feed["link"] == "https://ziar.example/a"   # link card, no line
