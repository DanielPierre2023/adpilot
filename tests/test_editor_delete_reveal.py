"""The creative editor's two blind spots a buyer hit first: an ad could not be deleted
from where it is looked at, and a picture chosen under Background changed nothing on
the canvas (poster/typographic layouts paint an opaque colour layer over it)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
LANGS = ("en", "ro", "el", "fr", "de")
KEYS = ("ed.deleteAd", "ed.bgRevealed", "ed.bgCovered", "ed.bgReveal", "ed.role.bg_gradient", "ed.role.glow",
        "ed.role.scrim", "ed.role.wash", "ed.role.card", "ed.role.card_shadow", "ed.role.rule",
        "card.delete", "card.deleteAria", "card.deleteConfirm", "card.deleted")


def test_every_new_string_exists_in_all_five_languages():
    for k in KEYS:
        n = len(re.findall(r"'" + re.escape(k) + r"':'", STUDIO))
        assert n == len(LANGS), (k, n)
    assert len(re.findall(r"'card\.deleteConfirm':'[^']*\{name\}", STUDIO)) == len(LANGS)


def test_delete_ad_is_offered_on_the_card_and_in_the_editor():
    assert 'data-act="edDelAd"' in STUDIO and "ACT.edDelAd=" in STUDIO
    assert 'data-act="delVar"' in STUDIO and "ACT.delVar=" in STUDIO
    assert "async function deleteVariant(" in STUDIO
    # confirmed, dangerous, and the server row goes with it
    body = STUDIO[STUDIO.index("async function deleteVariant("):][:1600]
    assert "confirmDlg(" in body and "'/history/variant?" in body and "'DELETE'" in body
    # the editor header's button is not hidden on phones (no hide-m) and reads as danger
    m = re.search(r'<button[^>]*data-act="edDelAd"[^>]*>', STUDIO)
    assert m and "danger" in m.group(0) and "hide-m" not in m.group(0)
    # the run each ad belongs to is kept beside the variant, never inside it
    assert "const VAT=new WeakMap()" in STUDIO
    assert STUDIO.count("tagRun(") >= 4


def test_background_change_reveals_the_picture():
    for fn in ("function edCoverLayers(", "function edRevealBg(", "function edBgChanged("):
        assert fn in STUDIO
    # every path that sets a picture goes through the reveal
    for path in ("ACT.edBgOriginal=", "ACT.edBgGen=", "if(purpose==='bg')"):
        seg = STUDIO[STUDIO.index(path):][:900]
        assert "edBgChanged()" in seg, path
    assert 'data-act="edBgReveal"' in STUDIO and "ACT.edBgReveal=" in STUDIO
    # only an opaque, full-canvas, unblurred shape counts as a cover
    cov = STUDIO[STUDIO.index("function edCoverLayers("):][:400]
    for cond in ("l.type==='shape'", "+l.w>=.98", "+l.h>=.98", "edOpaqueHex(l.fill)", "!(+l.blur)"):
        assert cond in cov, cond
    # layers are named by their role so "Colour canvas" can be found in the list
    assert "'ed.role.'+String(l.role||'')" in STUDIO
