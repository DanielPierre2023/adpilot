"""Studio strings of the features main added after the AI marking (product photo studio,
Animate, presenter spots, the own-key cost comparison, the Settings usage panel and
the four own-key vendors) exist in all five languages with the same placeholders; the
presenter spot shows the Art. 50(4) deep-fake disclosure and the brand's caption-label
state; values reach the DOM through textContent / esc() only."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- #
# studio strings
# --------------------------------------------------------------------------- #
NEW_KEYS = {
    # presenter disclosure (Art. 50(4)) and the brand's caption-label state
    "vx.pr.ai", "vx.pr.labelOn", "vx.pr.labelOff",
    # Animate, presenter spots and the own-key cost comparison (30-video.js)
    "vx.animate", "vx.animate.noImage", "vx.animate.started", "vx.pr", "vx.pr.title", "vx.pr.sub",
    "vx.pr.photo", "vx.pr.pick", "vx.pr.replace", "vx.pr.script", "vx.pr.scriptPh", "vx.pr.voice",
    "vx.pr.direction", "vx.pr.directionPh", "vx.pr.headline", "vx.pr.est", "vx.pr.make", "vx.pr.needPhoto",
    "vx.pr.needScript", "vx.pr.badFile", "vx.pr.tooBig", "vx.pr.unavailable", "vx.pr.house", "vx.pr.started",
    "vx.cmp.title", "vx.cmp.quality", "vx.cmp.house", "vx.cmp.own", "vx.cmp.credits", "vx.cmp.usd",
    "vx.cmp.na", "vx.cmp.runsOwn", "vx.cmp.runsOwnUnlimited", "vx.cmp.runsHouse", "vx.cmp.note",
    # product photo studio (35-product.js)
    "px.nav", "px.title", "px.sub", "px.photo", "px.pick", "px.replace", "px.scenes", "px.custom",
    "px.customPh", "px.mode", "px.modeComposite", "px.modeEdit", "px.quality", "px.qLow", "px.qMed",
    "px.qHigh", "px.aspect", "px.brand", "px.make", "px.making", "px.cost", "px.results", "px.recent",
    "px.empty", "px.download",
    # Settings: usage panel, own keys limited to four vendors, the new engine
    "usage.credits", "usage.left", "usage.unlimited", "usage.own", "usage.ownOff", "usage.saved",
    "usage.savedSub", "usage.publishes", "usage.until", "set.key.i1", "set.key.i2", "set.key.fal",
    "set.key.elevenlabs", "set.enginesSub", "eng.v5", "err.code.byo_provider_not_allowed",
}


@pytest.fixture(scope="module")
def tables():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    from tests.test_i18n_register import _dump

    return _dump(ROOT)


def test_new_feature_strings_exist_in_all_five_languages(tables):
    missing = [(L, k) for L in ("en", "ro", "el", "fr", "de") for k in sorted(NEW_KEYS)
               if not str((tables.get(L, {}).get(k) or {}).get("v") or "").strip()]
    assert not missing, missing
    for k in NEW_KEYS:                                        # placeholders agree with English
        want = sorted(re.findall(r"\{\w+\}", tables["en"][k]["v"]))
        for L in ("ro", "el", "fr", "de"):
            assert sorted(re.findall(r"\{\w+\}", tables[L][k]["v"])) == want, (L, k)


def test_presenter_disclosure_is_translated_and_names_art_50_4(tables):
    """The disclosure note follows the brand-kit hint: it names the Article in every
    language and points at the existing caption label, in the language's own words."""
    words = {"en": ("Art. 50(4)", "deep fake"), "ro": ("art. 50 alin. (4)", "deepfake"),
             "el": ("άρθρο 50 παρ. 4", "deepfake"), "fr": ("art. 50, par. 4", "hypertrucage"),
             "de": ("Art. 50 Abs. 4", "Deepfake")}
    for L, (art, fake) in words.items():
        v = tables[L]["vx.pr.ai"]["v"]
        assert art in v and fake in v, (L, v)
        assert v != tables["en"]["vx.pr.ai"]["v"] or L == "en"
    # the label it points at is the brand kit's own
    for L in words:
        assert tables[L]["kit.aiLabel"]["v"]


def test_video_editor_wires_the_presenter_disclosure_safely():
    src = (ROOT / "adpilot/api/static/ext/30-video.js").read_text(encoding="utf-8")
    assert "T('vx.pr.ai')" in src and "'vx.pr.labelOn'" in src and "'vx.pr.labelOff'" in src
    assert "/brands/' + encodeURIComponent(slug)" in src                   # the brand's own label state
    assert "deep_fake" in src                                              # shown next to the preview too
    assert ".innerHTML" not in src and "eval(" not in src
    css = (ROOT / "adpilot/api/static/video-editor.css").read_text(encoding="utf-8")
    assert ".vx-ai{" in css and "overflow-wrap:anywhere" in css           # long notes wrap at 390px


def test_studio_usage_panel_escapes_every_value():
    html = (ROOT / "adpilot/api/studio.html").read_text(encoding="utf-8")
    m = re.search(r"function renderUsage\(a\)\{(.*?)\n\}", html, re.S)
    assert m, "renderUsage not found"
    body = m.group(1)
    assert "esc(k)" in body and "esc(v)" in body and "esc(s)" in body and "esc(until)" in body
    assert not re.search(r"\son\w+=", body)                               # no inline handlers
    assert 'id="usagePanel"' in html
