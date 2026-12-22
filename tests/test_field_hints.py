"""Every form field explains itself: a label key K that has a string K+'.h' gets a "?"
button (studio hints), the explanation exists in all five languages with the same
placeholders, and every label the extensions build with lbl()/field() has one."""
from __future__ import annotations

import re
from pathlib import Path

from tests.test_i18n_register import _dump

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "adpilot" / "api" / "static" / "ext"
LANGS = ("en", "ro", "el", "fr", "de")

# extension forms whose labels must carry a hint: file → regex that captures the label key
FORMS = {
    "30-video.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "35-product.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "36-remix.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "37-cartoon.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "45-planner.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "46-team.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "47-twin.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "48-engage.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "49-agent.js": r"lbl\('([a-zA-Z0-9_.]+)'",
    "40-intel.js": r"field\('([a-zA-Z0-9_.]+)'",
    "60-intelligence.js": r"fieldK\('([a-zA-Z0-9_.]+)'",
}
# studio-owned forms (Create, Brand kit)
STUDIO_KEYS = {
    "ctrl.objective", "ctrl.platforms", "ctrl.variants", "ctrl.language",
    "kit.name", "kit.tagline", "kit.description", "kit.audience", "kit.tone", "kit.valueProps",
    "kit.products", "kit.banned", "kit.notes", "kit.fontHead", "kit.fontBody", "kit.logo",
    "kit.defaultCta", "kit.landing", "kit.languages", "kit.currency", "kit.aiLabelText",
}


def _tables():
    return _dump(ROOT)


def _text(tables, lang, key):
    e = tables[lang].get(key)
    return e["v"] if e else None


def test_every_extension_field_has_an_explanation_in_five_languages():
    tables = _tables()
    missing = []
    for fn, rx in FORMS.items():
        keys = sorted(set(re.findall(rx, (EXT / fn).read_text(encoding="utf-8"))))
        assert keys, fn
        for k in keys:
            for lang in LANGS:
                if not _text(tables, lang, k + ".h"):
                    missing.append(f"{fn} {lang} {k}.h")
    assert not missing, missing


def test_studio_fields_have_explanations_and_the_hint_strings_match():
    tables = _tables()
    for k in STUDIO_KEYS | {"hint.open", "hint.more"}:
        key = k if k.startswith("hint.") else k + ".h"
        for lang in LANGS:
            assert _text(tables, lang, key), f"{lang} {key}"
    # same placeholders in every language, no raw HTML, and a real explanation (not a label)
    hint_keys = {"hint.open", "hint.more"} | {k + ".h" for k in STUDIO_KEYS}
    for fn, rx in FORMS.items():
        hint_keys |= {k + ".h" for k in re.findall(rx, (EXT / fn).read_text(encoding="utf-8"))}
    for key in sorted(hint_keys):
        ph = set(re.findall(r"\{(\w+)\}", tables["en"][key]["v"]))
        for lang in LANGS:
            v = _text(tables, lang, key)
            assert v, f"{lang} {key}"
            assert set(re.findall(r"\{(\w+)\}", v)) == ph, f"{lang} {key}"
            assert "<" not in v, f"{lang} {key}"
            assert 40 <= len(v) <= 520 or key.startswith("hint."), f"{lang} {key}: {len(v)} chars"


def test_studio_wires_the_hint_button_and_popover():
    html = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    assert "hint:(key,label)=>hintBtn(" in html                      # AdPilot.hint export
    assert "ACT.hint=" in html and "ACT.hintMore=" in html
    assert "mountHints(document)" in html                            # static Create labels
    assert "const kl=(id,label)=>" in html and "hintHTML(label+'.h'" in html   # Brand kit rows
    assert ".hq-pop{position:fixed" in html and 'role\',\'tooltip\'' in html.replace('"', "'")
    # the popover text is set with textContent, never innerHTML
    pop = html[html.index("ACT.hint="):html.index("ACT.hintMore=")]
    assert "innerHTML" not in pop and "textContent=txt" in pop
    for fn in FORMS:
        js = (EXT / fn).read_text(encoding="utf-8")
        assert "AP.hint(" in js, fn
        assert "typeof AP.hint === 'function'" in js, fn


# --------------------------------------------------------------------------- #
# example templates: chips under free-text fields
# --------------------------------------------------------------------------- #
def test_example_templates_exist_in_five_languages_and_are_wired():
    tables = _tables()
    en = tables["en"]
    stems = sorted({re.sub(r"\.ex\.\d\.[tb]$", "", k) for k in en if re.search(r"\.ex\.\d\.[tb]$", k)})
    assert len(stems) >= 20, stems
    form_keys = set(STUDIO_KEYS)
    for fn, rx in FORMS.items():
        form_keys |= set(re.findall(rx, (EXT / fn).read_text(encoding="utf-8")))
    form_keys.add("tw.scene")  # the twin scene textarea is wired by hand
    for stem in stems:
        assert stem in form_keys, f"{stem} has examples but no form field"
        n = 0
        while f"{stem}.ex.{n + 1}.b" in en:
            n += 1
        assert n >= 2, stem
        for i in range(1, n + 1):
            for lang in LANGS:
                title, body = _text(tables, lang, f"{stem}.ex.{i}.t"), _text(tables, lang, f"{stem}.ex.{i}.b")
                assert title and body, f"{lang} {stem}.ex.{i}"
                assert len(title) <= 40 and "<" not in body, f"{lang} {stem}.ex.{i}"
            assert f"{stem}.ex.{n + 1}.t" not in tables[lang], f"{lang} {stem}: title without body"
    for key in ("hint.ex", "hint.exInsert", "hint.exReplace"):
        for lang in LANGS:
            assert _text(tables, lang, key), f"{lang} {key}"
    html = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    assert "examples:(key,input)=>exRow(" in html and "mountExamples(host)" in html
    assert "input.value=it.b" in html and ".innerHTML" not in html[html.index("function exRow("):html.index("function mountExamples(")]
    for fn in FORMS:
        assert "AP.examples(" in (EXT / fn).read_text(encoding="utf-8"), fn
