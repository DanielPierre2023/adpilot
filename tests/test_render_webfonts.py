"""Brand Google Fonts are downloaded once, validated and used by the renderer (ENG-20).
All HTTP is mocked; nothing leaves the machine."""
from __future__ import annotations

from pathlib import Path

import pytest

FONTS = Path(__file__).resolve().parent.parent / "adpilot" / "assets" / "fonts"
CSS = """@font-face {
  font-family: 'Brandface Display';
  font-style: normal;
  font-weight: 400;
  src: url(https://fonts.gstatic.com/s/brandface/v1/regular.ttf) format('truetype');
}
@font-face {
  font-family: 'Brandface Display';
  font-style: italic;
  font-weight: 400;
  src: url(https://fonts.gstatic.com/s/brandface/v1/italic.ttf) format('truetype');
}
@font-face {
  font-family: 'Brandface Display';
  font-style: normal;
  font-weight: 700;
  src: url(https://fonts.gstatic.com/s/brandface/v1/bold.ttf) format('truetype');
}
"""


class _Raw:
    def __init__(self, data: bytes):
        self.data = data

    def read(self, n, decode_content=True):
        return self.data[:n]


class _Resp:
    def __init__(self, status: int, data: bytes = b""):
        self.status_code, self.raw, self.headers = status, _Raw(data), {}

    def close(self):
        pass


@pytest.fixture()
def web(monkeypatch, tmp_path):
    from adpilot.render import fonts, webfonts

    monkeypatch.setenv("ADPILOT_WEBFONTS", "1")
    monkeypatch.setenv("ADPILOT_FONT_CACHE", str(tmp_path / "fonts"))
    webfonts.reset()
    calls: list[str] = []
    files = {"regular.ttf": (FONTS / "NotoSerif-Regular.ttf").read_bytes(),
             "bold.ttf": (FONTS / "NotoSerif-Bold.ttf").read_bytes()}

    def fake_get(url, **kw):
        calls.append(url)
        if url.startswith("https://fonts.googleapis.com/css2?family=Brandface+Display"):
            return _Resp(200, CSS.encode()) if ":wght@" in url else _Resp(200, CSS.encode())
        if url.startswith("https://fonts.googleapis.com/"):
            return _Resp(400, b"bad family")
        name = url.rsplit("/", 1)[-1]
        if url.startswith("https://fonts.gstatic.com/") and name in files:
            return _Resp(200, files[name])
        return _Resp(404)

    monkeypatch.setattr("adpilot.netguard.safe_get", fake_get)
    yield webfonts, fonts, calls
    fonts._RUNTIME.clear()
    fonts.reset_cache()
    webfonts.reset()


def test_parse_css_keeps_normal_faces_on_the_font_host():
    from adpilot.render.webfonts import parse_css

    css = CSS + "@font-face{font-style: normal; font-weight: 900; src: url(https://evil.example/x.ttf)}"
    assert parse_css(css) == {400: "https://fonts.gstatic.com/s/brandface/v1/regular.ttf",
                              700: "https://fonts.gstatic.com/s/brandface/v1/bold.ttf"}


def test_brand_font_is_downloaded_once_and_registered(web):
    webfonts, fonts, calls = web
    reg, bold = webfonts.ensure_family("Brandface Display")
    assert Path(reg).read_bytes()[:4] == b"\x00\x01\x00\x00" and reg != bold
    assert fonts.family_file("Brandface Display", True) == bold
    n = len(calls)
    assert webfonts.ensure_family("Brandface Display") == (reg, bold)
    assert len(calls) == n                                  # served from the cache
    assert not any("italic" in c for c in calls)
    assert fonts.brand_families(["Brandface Display", "sans-serif"]) == ("Brandface Display", "Brandface Display")
    # after a restart the cached files are registered again without a download
    fonts._RUNTIME.clear()
    fonts.reset_cache()
    assert webfonts.cached("Brandface Display") == (reg, bold)
    assert len(calls) == n


def test_unknown_or_unsafe_names_are_not_fetched_twice(web):
    webfonts, fonts, calls = web
    assert webfonts.ensure_family("Not A Google Font") is None
    n = len(calls)
    assert n >= 1 and all(c.startswith("https://fonts.googleapis.com/css2?family=") for c in calls)
    assert webfonts.ensure_family("Not A Google Font") is None
    assert len(calls) == n                                  # the miss is remembered
    for bad in ("../../etc/passwd", "x" * 80, "a&b=c", "http://evil"):
        assert webfonts.ensure_family(bad) is None
    assert len(calls) == n
    assert fonts.brand_families(["Not A Google Font"]) == ("Poppins", "Inter")


def test_hourly_budget_caps_attempts(web, monkeypatch):
    webfonts, _, calls = web
    monkeypatch.setattr(webfonts, "HOURLY_ATTEMPTS", 2)
    for i in range(5):
        webfonts.ensure_family(f"Missing Face {i}")
    fetched = {c.split("family=")[1].split(":")[0].split("&")[0] for c in calls}
    assert len(fetched) == 2


def test_rejects_files_that_are_not_fonts(web, monkeypatch):
    webfonts, _, _ = web

    def html(url, **kw):
        if "googleapis" in url:
            return _Resp(200, CSS.encode())
        return _Resp(200, b"<html>not a font</html>")

    monkeypatch.setattr("adpilot.netguard.safe_get", html)
    assert webfonts.ensure_family("Brandface Display") is None


def test_downloads_are_off_by_default_under_tests(monkeypatch, tmp_path):
    from adpilot.render import webfonts

    monkeypatch.delenv("ADPILOT_WEBFONTS", raising=False)
    monkeypatch.setenv("ADPILOT_FONT_CACHE", str(tmp_path))
    webfonts.reset()

    def boom(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr("adpilot.netguard.safe_get", boom)
    assert webfonts.enabled() is False
    assert webfonts.ensure_family("Playfair Display") is None


def test_rendered_creative_uses_the_brand_font(web, tmp_path, monkeypatch):
    webfonts, fonts, _ = web
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.models import AdCopy, BrandProfile, Platform
    from adpilot.render import pipeline

    brand = BrandProfile(slug="acme", name="Acme", url="https://acme.example",
                         fonts=["Brandface Display", "system-ui"])
    copy = AdCopy(platform=Platform.meta, headline="Stay in Cyprus", primary_text="Sea views",
                  cta="Book now")
    c = pipeline.build_concept(brand, copy, concept_id="kfont1", language="en", link=None,
                               background_id=None, logo_id=None)
    assert c.head_family == "Brandface Display"
    from adpilot.render import placements
    from adpilot.render.layout import layout

    doc = layout(c, placements.PLACEMENTS["square"], "kfont1-square")
    head = next(la for la in doc.layers if getattr(la, "role", None) == "headline")
    assert head.font_family == "Brandface Display"
    # Greek still renders: characters the brand font lacks fall back to Noto
    assert fonts.covers("Ζήστε την Κύπρο", "Brandface Display", True) == []
    from adpilot import creative_doc as cd

    res = cd.render(cd.parse_doc(doc.model_dump(mode="json")), "acme-acct")
    assert (res.width, res.height) == (1080, 1080)
    assert not [w for w in res.warnings if w.get("code") in ("missing_glyphs", "text_truncated")]


def test_rendering_never_downloads_a_font(web):
    """A font name typed into the editor is rendered with the fallback chain; only
    concept building (brand-declared fonts) may download. Rendering stays offline."""
    webfonts, fonts, calls = web
    from adpilot import creative_doc as cd

    doc = cd.CreativeDoc(id="kfont2-square", width=400, height=400, layers=[
        cd.TextLayer(id="h", text="Hello Κύπρος", x=.1, y=.1, w=.8, h=.3, font_family="Brandface Display")])
    res = cd.render(doc, "acme-acct", watermark=False)
    assert (res.width, res.height) == (400, 400) and calls == []
    # once downloaded (by concept building), the cached family is picked up from disk
    webfonts.ensure_family("Brandface Display")
    n = len(calls)
    fonts._RUNTIME.clear()
    fonts.reset_cache()
    cd.render(doc, "acme-acct", watermark=False)
    assert len(calls) == n and fonts.family_file("Brandface Display", False)
