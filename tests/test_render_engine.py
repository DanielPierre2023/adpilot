"""Creative renderer (adpilot/render/): scripts, auto-fit, placements, safe zones, logos.

Golden-ish checks: exact canvas sizes, no .notdef glyphs for el/ru/ar/he/zh/ja/ko/hi/th,
copy inside the placement's safe area and never overlapping the CTA, text shrinks to
fit and a last-resort ellipsis is reported, and a render stays within its time budget.
"""
from __future__ import annotations

import io
import time

import pytest
from PIL import Image, ImageDraw

SAMPLES = {
    "el": "Ζήστε την Κύπρο κάθε μέρα",
    "ru": "Живите на Кипре каждый день",
    "ar": "عش قبرص كل يوم",
    "he": "חיו את קפריסין כל יום",
    "zh": "每天都在塞浦路斯生活，享受阳光。",
    "ja": "毎日キプロスで暮らそう",
    "ko": "매일 키프로스에서 살아요",
    "hi": "हर दिन साइप्रस में जियो",
    "th": "ใช้ชีวิตในไซปรัสทุกวัน",
    "ro": "Trăiește Cipru în fiecare zi — ș ț ă î â",
    "de": "Größer, schöner: Zypern genießen",
    "pl": "Żyj na Cyprze każdego dnia: ąćęłńóśźż",
}


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    return tmp_path


def _png(im) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _photo(w=1024, h=1536, color=(40, 90, 120)):
    im = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(im)
    for i in range(0, w, 64):
        d.line([(i, 0), (w - i, h)], fill=(200, 160, 90), width=9)
    return _png(im)


# --------------------------------------------------------------------------- #
# fonts
# --------------------------------------------------------------------------- #
def test_cmap_parser_finds_real_glyphs():
    from adpilot.render import fonts

    cov = fonts.coverage(str(fonts.FONT_DIR / "NotoSans-Regular.ttf"))
    assert ord("A") in cov and ord("Ω") in cov and ord("Ж") in cov
    assert ord("你") not in cov
    assert ord("你") in fonts.coverage(str(fonts.FONT_DIR / "NotoSansCJKsc-Bold-subset.otf"))
    assert ord("ب") in fonts.coverage(str(fonts.FONT_DIR / "NotoSansArabic-Bold.ttf"))
    # Poppins has a lone Greek 'pi' (maths); a Greek word must not be split across fonts
    runs = fonts.runs("Κύπρος", "Poppins", True)
    assert len(runs) == 1 and runs[0].path.endswith("NotoSans-Bold.ttf")


def _glyph(font, ch: str) -> bytes:
    im = Image.new("L", (120, 120), 0)
    ImageDraw.Draw(im).text((20, 20), ch, font=font, fill=255)
    return im.tobytes()


@pytest.mark.parametrize("lang", sorted(SAMPLES))
def test_every_supported_script_has_real_glyphs(lang):
    """For each character, the chosen font's glyph differs from that font's .notdef box."""
    from adpilot.render import fonts

    text = SAMPLES[lang]
    assert fonts.covers(text, "Poppins", True) == []
    for bold in (True, False):
        for ch in set(text):
            if ch.isspace() or fonts.script_of(ch) == "common" and ch in ",.:;—":
                continue
            path = fonts.font_for_char(ch, "Poppins", bold)
            assert path, (lang, ch)
            f = fonts.pil_font(path, 48)
            assert _glyph(f, ch) != _glyph(f, "\U0010fffd"), (lang, ch, path)


def test_greek_uppercase_drops_tonos():
    from adpilot.render.text import apply_case

    assert apply_case("Κύπρος ζωή", "upper", "el") == "ΚΥΠΡΟΣ ΖΩΗ"


def test_brand_fonts_map_to_bundled_families():
    from adpilot.render.fonts import brand_families

    assert brand_families(["Playfair Display", "sans-serif"])[0] == "Noto Serif"
    assert brand_families(["Montserrat"]) == ("Poppins", "Inter")
    assert brand_families(["Inter"]) == ("Inter", "Inter")
    assert brand_families(["sans-serif"]) == ("Poppins", "Inter")       # generic: default
    assert brand_families([]) == ("Poppins", "Inter")


def test_rtl_runs_are_ordered_visually():
    from adpilot.render.text import Shaper

    sh = Shaper("Poppins", True, 40, "ar")
    vis = sh.visual("مرحبا بكم Cyprus", para_rtl=True)
    assert vis[0][0].text.strip() == "Cyprus" and vis[-1][1] is True    # Latin drawn leftmost
    vis = sh.visual("Hello שלום עולם", para_rtl=False)
    assert vis[0][0].text.startswith("Hello") and vis[-1][1] is True


def test_cjk_wraps_between_characters_without_leading_punctuation():
    from adpilot.render.text import Shaper, wrap

    sh = Shaper("Poppins", True, 40, "zh")
    lines, forced = wrap(sh, "每天都在塞浦路斯生活，享受阳光。", 200)
    assert len(lines) > 1 and not forced
    assert not any(ln.startswith(("，", "。")) for ln in lines)


# --------------------------------------------------------------------------- #
# auto-fit
# --------------------------------------------------------------------------- #
def test_autofit_shrinks_then_reports_truncation():
    from adpilot.render.text import fit

    short = fit("Hello world", family="Inter", bold=True, box_w=600, box_h=100, size=80, min_size=20)
    assert short.size == 80 and not short.truncated
    long = "Production-grade LLM systems shipped by a senior team in Cyprus"
    f = fit(long, family="Inter", bold=True, box_w=600, box_h=130, size=80, min_size=20, max_lines=3)
    assert 20 <= f.size < 80 and not f.truncated
    assert " ".join(f.lines) == long                                    # nothing lost
    f = fit(long * 4, family="Inter", bold=True, box_w=300, box_h=60, size=80, min_size=24)
    assert f.truncated and f.lines[-1].endswith("…")


def test_truncation_is_reported_by_the_renderer(env):
    from adpilot import creative_doc as cd

    doc = cd.CreativeDoc(id="t1", width=400, height=400, layers=[
        cd.TextLayer(id="h", text="word " * 200, x=.1, y=.1, w=.5, h=.1, font_size=40, min_font_size=30)])
    res = cd.render(doc, "acme", watermark=False)
    assert any(w["code"] == "text_truncated" and w["layer"] == "h" for w in res.warnings)


def test_emoji_without_a_font_is_removed_and_reported(env):
    from adpilot import creative_doc as cd

    doc = cd.CreativeDoc(id="t2", width=400, height=300, layers=[
        cd.TextLayer(id="h", text="Sunny days \U0001F600", x=.05, y=.1, w=.9, h=.3, font_size=40)])
    res = cd.render(doc, "acme", watermark=False)
    assert any(w["code"] == "emoji_removed" for w in res.warnings)


# --------------------------------------------------------------------------- #
# placements + layout
# --------------------------------------------------------------------------- #
def test_master_aspect_minimises_the_worst_crop():
    from adpilot.render.placements import best_master_aspect, crop_loss

    std = [(1024, 1024), (1024, 1536), (1536, 1024)]
    assert best_master_aspect([1.0], std) == (1024, 1024)
    assert best_master_aspect([1080 / 1920], std) == (1024, 1536)
    assert best_master_aspect([1200 / 628], std) == (1536, 1024)
    assert best_master_aspect([1.0, 0.8, 0.5625], std) == (1024, 1536)
    assert crop_loss(1.0, 1.0) == 0


def test_platform_placements_use_spec_sizes():
    from adpilot.models import CreativeFormat, Platform
    from adpilot.render import placements as P

    meta = P.for_request(Platform.meta)
    # Facebook's link card shows its picture at 1.91:1: every Meta creative gets that size too
    assert [(p.key, p.width, p.height) for p in meta] == [
        ("square", 1080, 1080), ("portrait", 1080, 1350), ("story", 1080, 1920), ("landscape", 1200, 628)]
    x = P.for_request(Platform.x, formats=[CreativeFormat.landscape])
    assert (x[0].key, x[0].width, x[0].height) == ("wide", 1600, 900)
    li = P.for_request(Platform.linkedin, placements=["landscape"])
    assert (li[0].width, li[0].height) == (1200, 627)
    tt = P.for_request(Platform.tiktok)
    assert tt[0].key == "reel" and tt[0].safe[2] >= 0.25                # TikTok UI at the bottom
    assert [p.key for p in P.for_request(Platform.meta, placements=["pin", "story"])] == ["pin", "story"]


def test_the_link_card_size_survives_a_tight_placement_limit():
    """ADPILOT_MAX_PLACEMENTS=2 still renders the card size for Facebook (in place of the
    last feed size); explicit choices are never overridden; other networks are untouched."""
    from adpilot.models import Platform
    from adpilot.render import placements as P

    two = P.for_request(Platform.meta, limit=2)
    assert [p.key for p in two] == ["square", "landscape"]
    one = P.for_request(Platform.meta, limit=1)
    assert [p.key for p in one] == ["square", "landscape"]       # the card size is never the only size dropped
    assert [p.key for p in P.for_request(Platform.meta, placements=["portrait"])] == ["portrait"]
    assert "landscape" not in [p.key for p in P.for_request(Platform.tiktok)]
    card = P.link_card_placement(Platform.meta)
    assert (card.key, card.ratio, card.width, card.height) == ("landscape", "1.91:1", 1200, 628)
    assert P.link_card_placement(Platform.linkedin) is None



def test_director_story_format_leads_with_the_vertical_placement():
    from adpilot.models import Platform
    from adpilot.render import placements as P

    meta = P.for_request(Platform.meta)
    assert [p.key for p in P.for_concept(meta, Platform.meta, "story")] == ["story", "square", "portrait", "landscape"]
    reel = P.for_concept(meta, Platform.meta, "short_video")
    assert reel[0].key == "reel" and [p.key for p in reel].count("story") == 0
    assert P.for_concept(meta, Platform.meta, "single_image") == meta
    # the user's explicit choice wins; networks without a vertical size are unchanged
    assert P.for_concept(meta, Platform.meta, "story", explicit=True) == meta
    x = P.for_request(Platform.x)
    assert P.for_concept(x, Platform.x, "story") == x
    assert len(P.for_concept(meta, Platform.meta, "story", limit=2)) == 2

def _intersects(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _concept(**kw):
    from adpilot.render.layout import Concept

    base = dict(concept_id="kc1", brand="acme", language="en", kicker="Summer in Cyprus",
                headline="Production-grade LLM systems shipped by a senior team in Cyprus",
                subhead="From prototype to production in six weeks, with evaluation built in.",
                cta="Book a call", domain="acme.example", brand_name="Acme")
    base.update(kw)
    return Concept(**base)


@pytest.mark.parametrize("key", ["square", "portrait", "story", "reel", "landscape", "wide", "pin"])
@pytest.mark.parametrize("lang", ["en", "el", "ar", "zh"])
def test_layout_keeps_copy_in_the_safe_area_and_off_the_cta(env, key, lang):
    from adpilot import creative_doc as cd
    from adpilot.render.layout import layout
    from adpilot.render.placements import PLACEMENTS

    texts = {"en": None, "el": "Ζήστε την Κύπρο κάθε μέρα με τον ήλιο και τη θάλασσα",
             "ar": "عش قبرص كل يوم مع الشمس والبحر", "zh": "每天都在塞浦路斯生活，享受阳光和大海。"}
    c = _concept(language=lang, **({"headline": texts[lang], "subhead": texts[lang]} if texts[lang] else {}))
    p = PLACEMENTS[key]
    doc = layout(c, p, f"d-{key}")
    cd.parse_doc(doc.model_dump(mode="json"))                 # a valid, storable document
    res = cd.render(doc, "acme", watermark=False)
    img = Image.open(io.BytesIO(res.png))
    assert img.size == (p.width, p.height)
    assert not [w for w in res.warnings if w["code"] in ("text_truncated", "missing_glyphs", "text_overflow")]
    st, sr, sb, sl = p.safe
    safe = (sl * p.width, st * p.height, p.width - sr * p.width, p.height - sb * p.height)
    cta = res.boxes["cta"]
    for role in ("kicker", "headline", "subhead", "cta", "domain", "wordmark"):
        if role not in res.boxes:
            continue
        b = res.boxes[role]
        assert b[0] >= safe[0] - 1 and b[1] >= safe[1] - 1 and b[2] <= safe[2] + 1 and b[3] <= safe[3] + 1, \
            (key, lang, role, b, safe)
        if role not in ("cta", "domain"):
            assert not _intersects(b, cta), (key, role, b, cta)
    for a, b in (("kicker", "headline"), ("headline", "subhead"), ("wordmark", "kicker"), ("wordmark", "headline")):
        if a in res.boxes and b in res.boxes:
            assert not _intersects(res.boxes[a], res.boxes[b]), (key, a, b)
    if lang == "ar":
        assert next(la for la in doc.layers if la.role == "headline").align == "right"


def test_layout_drops_extras_before_shrinking_the_headline(env):
    from adpilot.render.layout import layout
    from adpilot.render.placements import PLACEMENTS

    c = _concept(subhead="A long supporting line " * 12)
    doc = layout(c, PLACEMENTS["landscape"], "dl")
    roles = {la.role: la for la in doc.layers}
    assert "headline" in roles and roles["headline"].font_size >= 30
    sub = roles.get("subhead")
    assert sub is None or sub.max_lines <= 2


def test_relayout_applies_text_and_keeps_hand_placed_layers(env):
    from adpilot import creative_doc as cd
    from adpilot.render.layout import layout, relayout
    from adpilot.render.placements import PLACEMENTS

    doc = layout(_concept(), PLACEMENTS["portrait"], "dp")
    moved = [la.model_copy(update={"x": 0.5, "y": 0.05, "auto_layout": False}) if la.role == "kicker" else la
             for la in doc.layers]
    moved.append(cd.TextLayer(id="sticker", text="-20%", x=.7, y=.4, w=.2, h=.1))
    doc = doc.model_copy(update={"layers": moved})
    new = relayout(doc, {"headline": {"text": "Short hook", "color": "#ffcc00"}, "kicker": {"text": "NEW"}})
    by = {la.id: la for la in new.layers}
    assert by["headline"].text == "Short hook" and by["headline"].color == "#ffcc00"
    assert by["kicker"].x == 0.5 and by["kicker"].text == "NEW"            # hand-placed kept, text applied
    assert by["sticker"].text == "-20%"                                      # user layer kept
    assert by["headline"].font_size >= next(la for la in doc.layers if la.role == "headline").font_size
    cd.parse_doc(new.model_dump(mode="json"))


# --------------------------------------------------------------------------- #
# shapes, logos, watermark, performance
# --------------------------------------------------------------------------- #
def test_gradient_and_blur_shapes(env):
    from adpilot import creative_doc as cd

    doc = cd.CreativeDoc(id="g1", width=200, height=200, background={"color": "#ffffff"}, layers=[
        cd.ShapeLayer(id="g", x=0, y=0, w=1, h=1, fill="#00000000", fill_end="#000000ff", gradient="vertical"),
        cd.ShapeLayer(id="b", shape="ellipse", x=.3, y=.3, w=.4, h=.4, fill="#ff0000", blur=.2)])
    img = Image.open(io.BytesIO(cd.render_png(doc, "acme", watermark=False))).convert("RGB")
    top, bottom = img.getpixel((5, 2)), img.getpixel((5, 197))
    assert top[0] > 240 and bottom[0] < 20


def _logo_doc(cd, asset, bg):
    return cd.CreativeDoc(id="lg", width=400, height=200, background={"color": bg},
                          layers=[cd.LogoLayer(id="logo", asset_id=asset, x=.1, y=.1, w=.5, h=.4)])


def test_logo_contrast_recolours_or_plates(env):
    from adpilot import creative_doc as cd
    from adpilot import gallery

    mono = Image.new("RGBA", (200, 60), (0, 0, 0, 0))
    ImageDraw.Draw(mono).rectangle((10, 10, 190, 50), fill=(20, 20, 20, 255))
    mono_id = gallery.save(_png(mono), account_id="acme")[0]
    res = cd.render(_logo_doc(cd, mono_id, "#111111"), "acme", watermark=False)
    assert any(w["code"] == "logo_recoloured" for w in res.warnings)
    img = Image.open(io.BytesIO(res.png)).convert("RGB")
    b = res.boxes["logo"]
    assert img.getpixel(((b[0] + b[2]) // 2, (b[1] + b[3]) // 2))[0] > 200     # now light on dark

    colour = Image.new("RGBA", (200, 60), (0, 0, 0, 0))
    ImageDraw.Draw(colour).rectangle((10, 10, 190, 50), fill=(120, 10, 20, 255))
    colour_id = gallery.save(_png(colour), account_id="acme")[0]
    res = cd.render(_logo_doc(cd, colour_id, "#100808"), "acme", watermark=False)
    assert any(w["code"].startswith("logo_plate") for w in res.warnings)
    # legible already: untouched
    res = cd.render(_logo_doc(cd, mono_id, "#ffffff"), "acme", watermark=False)
    assert not [w for w in res.warnings if w["code"].startswith("logo_")]


def test_free_plan_renders_carry_a_watermark(env):
    from adpilot import accounts, creative_doc as cd

    accounts.get_or_create("freebie", plan="free")
    accounts.get_or_create("payer", plan="business")
    doc = cd.CreativeDoc(id="w1", width=600, height=600, background={"color": "#336699"})
    free = Image.open(io.BytesIO(cd.render_png(doc, "freebie"))).convert("RGB")
    paid = Image.open(io.BytesIO(cd.render_png(doc, "payer"))).convert("RGB")
    plain = Image.new("RGB", (600, 600), (0x33, 0x66, 0x99))
    from PIL import ImageChops

    assert ImageChops.difference(paid, plain).getbbox() is None
    assert ImageChops.difference(free, plain).getbbox() is not None


def test_render_performance_budget(env):
    """A full photo creative renders well inside a second on a dev machine; the budget
    here is generous (2.5 s each) so it only catches pathological regressions."""
    from adpilot import creative_doc as cd
    from adpilot import gallery
    from adpilot.render.layout import layout
    from adpilot.render.placements import PLACEMENTS

    bg = gallery.save(_photo(), account_id="acme")[0]
    c = _concept(background_asset_id=bg)
    for key in ("portrait", "story", "landscape"):
        doc = layout(c, PLACEMENTS[key], f"perf-{key}")
        t0 = time.perf_counter()
        cd.render(doc, "acme", watermark=False)
        assert time.perf_counter() - t0 < 2.5, key


# --------------------------------------------------------------------------- #
# logo ingestion (SSRF + SVG)
# --------------------------------------------------------------------------- #
def test_svg_is_sanitised_before_rasterising():
    from adpilot.render.logo import sanitize_svg

    svg = ('<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
           '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
           '<image href="/etc/hosts"/><image xlink:href="file:///x.png"/>'
           '<use href="https://evil.example/a.svg#x"/><rect style="fill:url(https://e.x/p)"/>'
           '<text>&x;&amp;</text></svg>')
    out = sanitize_svg(svg)
    for bad in ("ENTITY", "/etc/hosts", "file://", "evil.example", "e.x/p", "&x;"):
        assert bad not in out
    assert "&amp;" in out


def test_svg_logo_rasterises():
    from adpilot.render import logo

    if not logo.svg_available():
        pytest.skip("resvg-py not installed")
    png = logo.normalize(b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40">'
                         b'<rect width="120" height="40" fill="#0a7"/></svg>', "image/svg+xml")
    im = Image.open(io.BytesIO(png))
    assert max(im.size) >= 320



def test_svg_declared_size_cannot_force_a_huge_canvas():
    from adpilot.render import logo

    assert logo.svg_intrinsic_size('<svg width="120" height="40">') == (120, 40)
    assert logo.svg_intrinsic_size('<svg viewBox="0 0 600 200">') == (600, 200)
    assert logo.svg_intrinsic_size('<svg width="50%" viewBox="0 0 10 5">') == (10, 5)
    assert logo.svg_intrinsic_size('<svg width="300" viewBox="0 0 30 10">') == (300, 100)
    assert logo.svg_intrinsic_size('<svg width="1in" height="2in">') == (96, 192)
    assert logo.svg_intrinsic_size("<svg>") == (300, 150)
    if not logo.svg_available():
        pytest.skip("resvg-py not installed")
    bomb = (b'<svg xmlns="http://www.w3.org/2000/svg" width="200000" height="100000">'
            b'<rect width="200000" height="100000" fill="#0a7"/></svg>')
    t0 = time.perf_counter()
    png = logo.rasterize_svg(bomb)
    im = Image.open(io.BytesIO(png))
    assert max(im.size) <= logo.TARGET_LONG + 1 and time.perf_counter() - t0 < 2


@pytest.mark.parametrize("text", ["x" * 1000, "长" * 1000, "word " * 199, "ا ب " * 250],
                         ids=["one-long-word", "cjk", "many-words", "arabic"])
def test_fitting_long_user_text_stays_cheap(text):
    """Edits accept up to 1000 characters per layer. Fitting them (binary search over
    sizes, forced word breaks, ellipsis) must stay cheap: font-chain lookups are
    memoised instead of touching the file system for every character measured."""
    from adpilot.render import text as T

    T.fit("warm up", family="Poppins", bold=True, box_w=900, box_h=300, size=96)
    t0 = time.perf_counter()
    f = T.fit(text, family="Poppins", bold=True, box_w=900, box_h=300, size=96, min_size=28, max_lines=3)
    assert f.truncated and time.perf_counter() - t0 < 0.6


def test_font_chain_memo_follows_registry_changes(tmp_path):
    from adpilot.render import fonts

    before = fonts.chain("Brandface Memo", True, "latin")
    from adpilot.render.fonts import FONT_DIR as FONTS_DIR

    reg = str(FONTS_DIR / "NotoSerif-Regular.ttf")
    bold = str(FONTS_DIR / "NotoSerif-Bold.ttf")
    try:
        fonts.register_family("Brandface Memo", reg, bold)
        after = fonts.chain("Brandface Memo", True, "latin")
        assert after[0] == bold and after != before
    finally:
        fonts._RUNTIME.pop("brandface memo", None)
        fonts.reset_cache()
    assert fonts.chain("Brandface Memo", True, "latin") == before


@pytest.mark.parametrize("svg", [
    # a decoy root in a comment used to fool the size reader into a huge zoom
    '<!-- <svg width="1" height="1"> --><svg xmlns="http://www.w3.org/2000/svg" '
    'width="20000" height="20000"><rect width="100" height="100" fill="#0a7"/></svg>',
    # extreme aspect ratio: fitting the width alone would still be enormous
    '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="100000">'
    '<rect width="1" height="100" fill="#0a7"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1e9 1e9"><rect width="9" height="9"/></svg>',
])
def test_svg_render_is_bounded_whatever_the_markup_declares(svg):
    """resvg aborts the PROCESS when an allocation fails, so this runs in a child
    process with a memory limit: a regression shows up as a failed child, not a dead
    test run."""
    import subprocess
    import sys

    from adpilot.render import logo

    if not logo.svg_available():
        pytest.skip("resvg-py not installed")
    code = (
        "import io, resource, sys\n"
        "resource.setrlimit(resource.RLIMIT_AS, (3 * 1024 ** 3, 3 * 1024 ** 3))\n"
        "from PIL import Image\n"
        "from adpilot.render import logo\n"
        "png = logo.rasterize_svg(sys.stdin.buffer.read())\n"
        "print('none' if png is None else '%dx%d' % Image.open(io.BytesIO(png)).size)\n"
    )
    r = subprocess.run([sys.executable, "-c", code], input=svg.encode(), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode(errors="replace")[-400:]
    out = r.stdout.decode().strip()
    if out != "none":
        w, h = (int(v) for v in out.split("x"))
        assert max(w, h) <= logo.TARGET_LONG

def test_logo_fetch_uses_netguard_and_caches(env, monkeypatch):
    from adpilot import netguard
    from adpilot.render import logo

    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        netguard.assert_safe_url(url) if "127.0.0.1" in url else None
        # what safe_get really returns: the whole bounded body, no stream
        return netguard.SafeResponse(200, {"content-type": "image/png"},
                                     _png(Image.new("RGBA", (300, 100), (200, 30, 30, 255))), url)

    monkeypatch.setattr(netguard, "safe_get", fake_get)
    a = logo.logo_asset("https://brand.example/logo.png", "acme")
    b = logo.logo_asset("https://brand.example/logo.png", "acme")
    assert a and a == b and calls == ["https://brand.example/logo.png"]   # fetched once
    assert logo.logo_asset("http://127.0.0.1/logo.png", "acme") is None
    assert logo.logo_asset("file:///etc/passwd", "acme") is None
    from adpilot import gallery

    assert gallery.can_access(a, "acme") and not gallery.can_access(a, "globex")
