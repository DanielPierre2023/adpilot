"""Clip text (captions, end card, wordmark) uses the stills' font engine: the brand's
font where it covers the text, the bundled Noto for every other script, right-to-left
shaped — never Inter-only, never an OS font, never a .notdef box."""
from __future__ import annotations

from types import SimpleNamespace as NS

import numpy as np
import pytest
from PIL import Image

from adpilot.video import assemble as A
from adpilot.video import captions as C


def _ink(img: Image.Image) -> int:
    """Opaque pixels of an RGBA frame."""
    return int((np.asarray(img)[:, :, 3] > 40).sum())


def _seg(text: str) -> C.Segment:
    return C.Segment(0.0, 1.0, text.split(), hi=0)


def test_face_resolves_the_brand_font_and_falls_back_per_script():
    f = A.font("Poppins", 40)
    assert f.family == "Poppins"
    latin = f.sh.runs("Buy today")
    assert latin[0].path and latin[0].path.endswith("Poppins-Bold.ttf")
    arabic = f.sh.runs("اشترِ اليوم")
    assert arabic[0].path and "NotoSansArabic" in arabic[0].path       # not Poppins, not Inter
    hebrew = A.font("Inter", 40).sh.runs("קנה היום")
    assert hebrew[0].path and "NotoSansHebrew" in hebrew[0].path
    cjk = A.font("Inter", 40).sh.runs("今日購入")
    assert cjk[0].path and "CJK" in cjk[0].path
    assert A.font("No Such Family", 30).family == "Inter"              # unknown family: the house default


@pytest.mark.parametrize("text", ["اشترِ اليوم فقط", "קנה היום", "今日だけ特別価格", "ซื้อวันนี้", "Κάντε το σήμερα"])
def test_captions_in_every_script_draw_real_glyphs(text):
    """A .notdef box is a hollow rectangle: far fewer opaque pixels than letters, and the
    same count for every character. Real glyphs differ between texts."""
    counts = set()
    for style in ("box", "highlight", "slam"):
        img = C.render(1080, 1920, _seg(text), {"style": style}, aspect="9:16", avoid=[])
        ink = _ink(img)
        assert ink > 2000, (style, text, ink)
        counts.add(ink)
    assert len(counts) == 3                                              # the styles really differ


def test_a_right_to_left_caption_lays_words_out_from_the_right():
    words = ["שלום", "עולם", "טוב"]
    seg = C.Segment(0.0, 1.0, words, hi=0)
    rep = C.Report()
    img = C.render(1080, 1920, seg, {"style": "highlight"}, aspect="9:16", avoid=[], report=rep)
    # the highlighted first word is the rightmost: its accent box sits right of the frame's middle
    a = np.asarray(img)
    W = img.size[0]
    accent = np.array(C.colours({"style": "highlight"})[2][:3])
    hit = (a[:, :, :3] == accent).all(axis=2) & (a[:, :, 3] > 200)
    xs = np.nonzero(hit)[1]
    assert len(xs) and xs.mean() > W / 2


def test_the_end_card_draws_the_brand_name_and_cta_in_the_brand_font():
    kit = A.BrandKit(name="Ωmega Café", font_family="Poppins", primary="#102030", accent="#f5b400")
    img = A.end_card_frame(1080, 1920, kit, headline="Το καλύτερο καφέ", cta="اطلب الآن", url="https://x.example")
    assert img.size == (1080, 1920)
    # three text bands with ink: name (28 %), headline (50 %), CTA pill (66 %), url (80 %)
    rgb = np.asarray(img.convert("RGB"))

    def band(y0, y1):
        box = rgb[int(1920 * y0):int(1920 * y1)]
        return int((box > 200).all(axis=2).sum())

    assert band(0.24, 0.32) > 500 and band(0.46, 0.54) > 500 and band(0.78, 0.83) > 200
    pill = rgb[int(1920 * 0.66):int(1920 * 0.72)]
    assert int(((pill[:, :, 2] < 90) & (pill[:, :, 0] > 200)).sum()) > 2000      # the accent pill
    assert int((pill == np.array([15, 23, 42])).all(axis=2).sum()) > 100          # dark CTA letters on it


def test_the_clip_kit_takes_the_brand_font_like_a_still(monkeypatch):
    from adpilot.video import pipeline as pl

    monkeypatch.setattr("adpilot.render.webfonts.ensure_families", lambda names, limit=3: [])
    assert pl.brand_font(NS(fonts=["Poppins", "Inter"])) == "Poppins"
    assert pl.brand_font(NS(fonts=["Playfair Display"])) == "Noto Serif"   # serif → the bundled serif
    assert pl.brand_font(NS(fonts=["sans-serif"])) == "Poppins"           # generic → house headline face
    assert pl.brand_font(NS(fonts=[])) == "Inter" and pl.brand_font(None) == "Inter"


def test_captions_default_to_the_kit_font_and_a_style_can_override(monkeypatch):
    seen = {}

    def fake_plan(caps, style, W, H, **kw):
        seen.update(style)
        return [], [], C.Report()

    monkeypatch.setattr(C, "plan", fake_plan)
    monkeypatch.setattr(A, "_run", lambda *a, **k: None)
    monkeypatch.setattr(A, "probe_duration", lambda p: 1.0)
    monkeypatch.setattr(A, "has_audio", lambda p: False)
    monkeypatch.setattr(A, "_still_segment", lambda *a, **k: None)
    import tempfile

    kit = A.BrandKit(name="Acme", font_family="Poppins")
    spot = A.SpotInput(scenes=[A.SceneInput(kind="color", color="#123456", duration=1.0)], kit=kit,
                       captions=[{"start": 0, "end": 0.9, "text": "Hello"}], caption_style={"style": "box"},
                       language="el")
    wd = tempfile.mkdtemp()
    try:
        A.assemble(spot, wd, wd + "/out.mp4")
    except Exception:
        pass                                           # ffmpeg is stubbed; the plan call is what matters
    assert seen.get("font_family") == "Poppins" and seen.get("language") == "el"
