"""Layout engine: poster / typographic compositions, badge pill, highlight phrase.

* every composition x ratio lays out, validates, renders without a truncation /
  overflow / missing-glyph warning, and keeps every drawn box inside the canvas and
  the placement's safe area, text clear of the CTA and the photo card;
* the badge is a pill under the kicker (trimmed to 24 chars, upper case), the CTA a
  solid accent button with auto-contrast text, the highlight phrase is painted in the
  accent colour (wrap-aware: it may span a line break) and nowhere else;
* edits round-trip: concept_from_doc / relayout keep badge, highlight, composition and
  the photo of a poster;
* a Concept with the new fields at their defaults produces exactly the document the
  engine produced before they existed (regression: snapshot hash + structure).
"""
from __future__ import annotations

import hashlib
import io

import pytest
from PIL import Image, ImageDraw

from adpilot.render.layout import BADGE_MAX, COMPOSITIONS, Concept, composition_of, concept_from_doc, layout, relayout
from adpilot.render.placements import PLACEMENTS

FIELDS = dict(concept_id="kc1", brand="acme", language="en", kicker="Summer in Cyprus",
              headline="Production-grade LLM systems shipped by a senior team in Cyprus",
              subhead="From prototype to production in six weeks, with evaluation built in.",
              cta="Book a call", domain="acme.example", brand_name="Acme")
# sha256 of layout(Concept(**FIELDS), portrait).model_dump_json() from the engine BEFORE badge /
# highlight / composition existed (verified byte-identical, JSON and PNG, for every placement
# with and without a photo). Bundled fonts + pinned Pillow make it deterministic; if the
# default photo_hero layout changes on purpose, update it here and say so in the commit.
LEGACY_PORTRAIT_SHA256 = "405eb0967561b9178193d9ed207082fd0e9c5819fb01073ad27e89ab0203d6b4"
LEGACY_IDS = ["bg_gradient", "glow", "wordmark", "cta", "domain", "subhead", "headline", "kicker"]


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


@pytest.fixture()
def photo_id(env):
    from adpilot import gallery

    im = Image.new("RGB", (1200, 1200), (236, 228, 214))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((260, 320, 940, 1040), radius=40, fill=(24, 28, 34))
    return gallery.save(_png(im), account_id="acme")[0]


def _concept(**kw) -> Concept:
    base = dict(FIELDS)
    base.update(kw)
    return Concept(**base)


def _render(doc):
    from adpilot import creative_doc as cd

    cd.parse_doc(doc.model_dump(mode="json"))           # a valid, storable document
    return cd.render(doc, "acme", watermark=False)


def _inside(b, box, tol=1) -> bool:
    return b[0] >= box[0] - tol and b[1] >= box[1] - tol and b[2] <= box[2] + tol and b[3] <= box[3] + tol


def _intersects(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# --------------------------------------------------------------------------- #
# default output regression
# --------------------------------------------------------------------------- #
def test_defaults_keep_the_legacy_photo_hero_document(env):
    doc = layout(_concept(), PLACEMENTS["portrait"], "d-regress")
    assert [la.id for la in doc.layers] == LEGACY_IDS
    assert hashlib.sha256(doc.model_dump_json().encode()).hexdigest() == LEGACY_PORTRAIT_SHA256
    explicit = layout(_concept(badge="", highlight="", composition="photo_hero"), PLACEMENTS["portrait"], "d-regress")
    assert explicit.model_dump_json() == doc.model_dump_json()
    assert composition_of("", True) == "photo_hero" and composition_of("weird", True) == "photo_hero"
    assert composition_of("poster", False) == "typographic"          # no photo: nothing to frame


# --------------------------------------------------------------------------- #
# every composition x ratio: fits, inside the canvas and the safe area
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("comp", COMPOSITIONS)
@pytest.mark.parametrize("key", ["square", "portrait", "story", "reel", "wide", "landscape", "pin"])
def test_every_composition_fits_every_ratio(env, photo_id, comp, key):
    c = _concept(composition=comp, background_asset_id=photo_id, badge="FREE · 29 PAGES", highlight="senior team")
    p = PLACEMENTS[key]
    doc = layout(c, p, f"d-{comp}-{key}")
    res = _render(doc)
    assert (res.width, res.height) == (p.width, p.height)
    assert not [w for w in res.warnings if w["code"] in ("text_truncated", "text_overflow", "missing_glyphs",
                                                          "asset_missing")], res.warnings
    st, sr, sb, sl = p.safe
    safe = (sl * p.width, st * p.height, p.width - sr * p.width, p.height - sb * p.height)
    content = ("kicker", "badge", "headline", "subhead", "cta", "domain", "wordmark", "logo", "photo", "card", "rule")
    for lid, b in res.boxes.items():
        if lid in content:                                    # glows / scrims may bleed off the canvas by design
            assert _inside(b, (0, 0, p.width, p.height)), (comp, key, lid, b)
            assert _inside(b, safe), (comp, key, lid, b, safe)
    cta = res.boxes["cta"]
    text_ids = [i for i in ("kicker", "badge", "headline", "subhead", "wordmark", "domain") if i in res.boxes]
    for i in text_ids:
        if i != "domain" or comp != "photo_hero":
            assert not _intersects(res.boxes[i], cta), (comp, key, i)
    for a in range(len(text_ids)):                           # the type stack never overlaps itself
        for b in range(a + 1, len(text_ids)):
            assert not _intersects(res.boxes[text_ids[a]], res.boxes[text_ids[b]]), (comp, key, text_ids[a], text_ids[b])
    if comp == "poster":
        assert "photo" in res.boxes and "card" in res.boxes
        for i in text_ids + ["cta"]:
            assert not _intersects(res.boxes[i], res.boxes["photo"]), (key, i)
        assert doc.background.asset_id == photo_id                # provenance / round-trip keep the asset
    if comp == "typographic":
        assert "photo" not in res.boxes and doc.background.asset_id is None
    if comp != "photo_hero":
        assert "rule" in res.boxes and res.boxes["headline"][1] > res.boxes["badge"][3] > res.boxes["kicker"][3]
    assert "badge" in res.boxes


def test_badge_is_a_pill_under_the_kicker_trimmed_and_upper(env):
    long = "free guide with twenty nine pages inside"
    doc = layout(_concept(composition="typographic", badge=long), PLACEMENTS["square"], "d-badge")
    by = {la.id: la for la in doc.layers}
    badge = by["badge"]
    assert badge.type == "cta" and badge.role == "badge" and badge.radius == 0.5
    assert badge.text == long[:BADGE_MAX].upper() and len(badge.text) <= BADGE_MAX
    assert badge.background == by["cta"].background                          # the accent pill
    assert badge.color != badge.background
    assert by["kicker"].y < badge.y < by["headline"].y
    # the pill is as wide as its label, not the column
    assert badge.w < by["headline"].w * 0.8
    res = _render(doc)
    b = res.boxes["badge"]
    img = Image.open(io.BytesIO(res.png)).convert("RGB")
    assert img.getpixel((b[0] + 6, (b[1] + b[3]) // 2)) == tuple(int(badge.background[i:i + 2], 16) for i in (1, 3, 5))


def test_badge_on_a_photo_hero_sits_between_kicker_and_headline(env, photo_id):
    doc = layout(_concept(background_asset_id=photo_id, badge="NEW"), PLACEMENTS["portrait"], "d-hero-badge")
    by = {la.id: la for la in doc.layers}
    assert by["kicker"].y + by["kicker"].h <= by["badge"].y + 1e-6
    assert by["badge"].y + by["badge"].h <= by["headline"].y + 1e-6
    res = _render(doc)
    assert not _intersects(res.boxes["badge"], res.boxes["headline"])
    assert not _intersects(res.boxes["badge"], res.boxes["kicker"])


def test_cta_is_a_solid_accent_button_with_readable_text(env):
    from adpilot.render.engine import contrast_ratio, rel_luminance

    for accent in ("#19c6a6", "#1d4ed8", "#ffd60a"):
        doc = layout(_concept(composition="typographic", accent=accent), PLACEMENTS["square"], "d-cta")
        cta = next(la for la in doc.layers if la.id == "cta")
        assert cta.background == accent and cta.radius < 0.5
        fg = tuple(int(cta.color[i:i + 2], 16) for i in (1, 3, 5))
        bg = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
        assert contrast_ratio(rel_luminance(fg), rel_luminance(bg)) >= 4.5


# --------------------------------------------------------------------------- #
# highlight phrase
# --------------------------------------------------------------------------- #
def _accent_pixels(img, box, accent):
    a = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
    n = 0
    for x in range(box[0], box[2], 2):
        for y in range(box[1], box[3], 2):
            px = img.getpixel((x, y))
            if all(abs(px[i] - a[i]) < 40 for i in range(3)):
                n += 1
    return n


def test_highlight_phrase_is_painted_in_the_accent_colour(env):
    accent = "#19c6a6"
    c = _concept(composition="typographic", headline="Stop guessing. Start compounding.", highlight="compounding.",
                 subhead="", accent=accent, base="#0b1620", base2="#061018")
    doc = layout(c, PLACEMENTS["square"], "d-hl")
    by = {la.id: la for la in doc.layers}
    hl = by["headline_hl"]
    assert hl.role == "highlight" and hl.text == "compounding." and hl.color != by["headline"].color
    assert hl.y >= by["headline"].y and hl.x >= by["headline"].x
    res = _render(doc)
    img = Image.open(io.BytesIO(res.png)).convert("RGB")
    hb = res.boxes["headline"]
    assert "headline_hl" not in res.boxes                     # painted inside the headline, not on top of it
    lit = _accent_pixels(img, hb, accent)
    assert lit > 200
    # the same headline without a highlight has (almost) no accent in it
    plain = _render(layout(Concept(**{**c.__dict__, "highlight": ""}), PLACEMENTS["square"], "d-plain"))
    assert _accent_pixels(Image.open(io.BytesIO(plain.png)).convert("RGB"), plain.boxes["headline"], accent) < lit * 0.05


def test_highlight_spanning_a_line_break_and_the_wrap_aware_locator(env):
    from adpilot.render import text as T

    assert T.locate(["Stop guessing.", "Start compounding."], "Stop guessing. Start compounding.",
                    "guessing. Start") == {0: (5, 14), 1: (0, 5)}
    assert T.locate(["ab", "cd"], "ab cd", "zz") == {}
    accent = "#19c6a6"
    c = _concept(composition="typographic", headline="Stop guessing. Start compounding.",
                 highlight="guessing. Start compounding.", subhead="", accent=accent, base="#0b1620")
    doc = layout(c, PLACEMENTS["square"], "d-span")
    res = _render(doc)
    img = Image.open(io.BytesIO(res.png)).convert("RGB")
    hb = res.boxes["headline"]
    mid = (hb[1] + hb[3]) // 2
    # accent ink on both halves of the headline block (the phrase crosses the line break)
    assert _accent_pixels(img, (hb[0], hb[1], hb[2], mid), accent) > 50
    assert _accent_pixels(img, (hb[0], mid, hb[2], hb[3]), accent) > 50


def test_highlight_that_is_not_in_the_headline_is_ignored(env):
    doc = layout(_concept(composition="typographic", highlight="not there"), PLACEMENTS["square"], "d-nohl")
    assert not [la for la in doc.layers if la.role == "highlight"]
    # right-to-left copy: no companion (the renderer keeps the headline one colour)
    doc = layout(_concept(language="ar", headline="عش قبرص كل يوم مع الشمس", subhead="عش قبرص", highlight="قبرص",
                          composition="typographic"), PLACEMENTS["square"], "d-rtl")
    assert not [la for la in doc.layers if la.role == "highlight"]
    _render(doc)


# --------------------------------------------------------------------------- #
# fitting: shrink the headline to a floor, then the subhead goes — never an ellipsis
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("key", ["wide", "landscape", "square", "story"])
def test_long_copy_shrinks_then_drops_the_subhead_without_truncation(env, photo_id, key):
    c = _concept(composition="poster", background_asset_id=photo_id, badge="-30% THIS WEEK", highlight="shipped",
                 headline="Production-grade LLM systems shipped by a senior team in Cyprus, faster than you think",
                 subhead="A long supporting line that goes on and on about the offer " * 6)
    doc = layout(c, PLACEMENTS[key], f"d-long-{key}")
    by = {la.id: la for la in doc.layers}
    assert by["headline"].font_size >= by["headline"].min_font_size
    res = _render(doc)
    assert not [w for w in res.warnings if w["code"] in ("text_truncated", "text_overflow")], res.warnings
    for lid in ("kicker", "badge", "headline", "subhead", "cta", "domain", "wordmark", "photo", "card"):
        if lid in res.boxes:
            assert _inside(res.boxes[lid], (0, 0, doc.width, doc.height)), (key, lid, res.boxes[lid])
    assert "badge" in res.boxes and "cta" in res.boxes


# --------------------------------------------------------------------------- #
# edits round-trip
# --------------------------------------------------------------------------- #
def test_poster_round_trips_through_concept_from_doc_and_relayout(env, photo_id):
    from adpilot import creative_doc as cd

    c = _concept(composition="poster", background_asset_id=photo_id, badge="FREE · 29 PAGES", highlight="senior team",
                 logo_asset_id=None)
    doc = layout(c, PLACEMENTS["square"], "d-rt")
    back = concept_from_doc(doc)
    assert back.composition == "poster" and back.background_asset_id == photo_id
    assert back.badge == "FREE · 29 PAGES" and back.highlight == "senior team"
    new = relayout(doc, {"headline": {"text": "A senior team ships it"}, "badge": {"text": "new badge"},
                         "highlight": {"text": "ships it"}})
    by = {la.id: la for la in new.layers}
    assert by["badge"].text == "NEW BADGE" and by["headline_hl"].text == "ships it" and "photo" in by
    cd.parse_doc(new.model_dump(mode="json"))
    typo = concept_from_doc(layout(_concept(composition="typographic"), PLACEMENTS["square"], "d-t"))
    assert typo.composition == "typographic"
    hero = concept_from_doc(layout(_concept(background_asset_id=photo_id), PLACEMENTS["square"], "d-h"))
    assert hero.composition == "photo_hero" and hero.background_asset_id == photo_id


def test_poster_keeps_body_text_contrast_and_logo_top_left(env, photo_id):
    from adpilot import gallery
    from adpilot.render.engine import contrast_ratio, rel_luminance
    from adpilot.render.layout import legible

    logo = Image.new("RGBA", (300, 90), (0, 0, 0, 0))
    ImageDraw.Draw(logo).rounded_rectangle((0, 0, 299, 89), radius=20, fill=(255, 255, 255, 255))
    logo_id = gallery.save(_png(logo), account_id="acme")[0]
    # a brand whose muted colour barely reads on its base: the layout lifts it to 4.5:1
    c = _concept(composition="poster", background_asset_id=photo_id, logo_asset_id=logo_id,
                 base="#1b2430", base2="#101820", mute="#3a4656", accent="#2a3340")
    doc = layout(c, PLACEMENTS["portrait"], "d-contrast")
    by = {la.id: la for la in doc.layers}
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    for role in ("subhead", "domain", "kicker"):
        assert contrast_ratio(rel_luminance(rgb(by[role].color)), rel_luminance(rgb("#1b2430"))) >= 4.5, role
    assert legible("#3a4656", "#1b2430") != "#3a4656"
    assert by["logo"].x <= 0.1 and by["logo"].y <= 0.1 and by["logo"].align == "left"
    assert by["domain"].x == by["logo"].x and by["domain"].y > 0.85
    res = _render(doc)
    assert _inside(res.boxes["logo"], (0, 0, doc.width, doc.height))
