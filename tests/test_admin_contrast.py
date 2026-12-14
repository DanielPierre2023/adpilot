"""Audit: small admin-console texts failed WCAG AA — the account status select's amber
text on white (3.69:1), the "you" / "owner" pills (4.15 / 4.24:1) and other pills. Every
pill and status-select colour in admin.html must reach 4.5:1 on its own fill."""
from __future__ import annotations

import re
from pathlib import Path

ADMIN = Path(__file__).resolve().parents[1] / "adpilot" / "api" / "admin.html"


def _lum(h: str) -> float:
    h = h.lstrip("#")

    def ch(v: int) -> float:
        x = v / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _ratio(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_every_pill_and_status_select_reaches_aa():
    css = ADMIN.read_text(encoding="utf-8")
    root = dict(re.findall(r"(--[\w-]+):(#[0-9A-Fa-f]{6})", css.split(":root{", 1)[1].split("}", 1)[0]))

    def colour(v: str) -> str:
        v = v.strip()
        m = re.fullmatch(r"var\((--[\w-]+)\)", v)
        return root[m.group(1)] if m else v

    pills = re.findall(r"\.pill\.([\w-]+)\{background:(#[0-9A-Fa-f]{6});color:([^;}]+)", css)
    assert len(pills) >= 11
    bad = [(name, round(_ratio(bg, colour(fg)), 2)) for name, bg, fg in pills if _ratio(bg, colour(fg)) < 4.5]
    assert not bad, bad
    sel_bg = re.search(r"select\.sel\{[^}]*background:(#[0-9A-Fa-f]{3,6})", css).group(1)
    sel_bg = "#ffffff" if sel_bg.lower() == "#fff" else sel_bg
    states = re.findall(r"\.st-sel\.st-([\w-]+)\{color:([^;}]+)\}", css)
    assert {s for s, _ in states} >= {"blocked", "canceled", "active", "trial"}
    bad = [(s, round(_ratio(sel_bg, colour(c)), 2)) for s, c in states if _ratio(sel_bg, colour(c)) < 4.5]
    assert not bad, bad
    assert 'class="pill owner" style="margin-left:4px">you<' in css      # the "you" pill uses .pill.owner
