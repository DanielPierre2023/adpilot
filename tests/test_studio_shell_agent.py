"""The studio shell's side-panel slot and the two shell events the Agent panel needs
(docs/superpowers/specs/2026-12-22-agent-panel-design.md): static checks on studio.html;
the browser checks are in tests/e2e/test_side_panel.py."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
LANGS = ("en", "ro", "el", "fr", "de")
PANEL_KEYS = ("top.panel", "top.panel.h", "panel.resize.h")


def _src() -> str:
    return STUDIO.read_text(encoding="utf-8")


def test_shell_declares_the_two_new_events():
    src = _src()
    m = re.search(r"EVENTS:\[([^\]]*)\]", src)
    assert m, "the extension event list is missing"
    events = re.findall(r"'([a-z:]+)'", m.group(1))
    assert "view:changed" in events and "selection:changed" in events
    # the old events stay: extensions already listen to them
    for ev in ("brand:changed", "adset:generated", "creative:updated", "locale:changed", "theme:changed",
               "calendar:goto"):
        assert ev in events, ev


def test_switch_view_emits_view_changed_after_the_view_is_shown():
    src = _src()
    body = re.search(r"function switchView\(v\)\{([\s\S]*?)\n\}", src)
    assert body, "switchView not found"
    assert "_extEmit('view:changed',{view:v})" in body.group(1)
    # emitted after the sections were toggled and the crumb set, so a listener sees the new view
    assert body.group(1).index("setCrumb(v)") < body.group(1).index("_extEmit('view:changed'")


def test_editor_open_and_close_announce_the_selection():
    src = _src()
    assert re.search(r"async function openEditor\(i\)\{[\s\S]*?_extSelect\('creative',", src)
    assert re.search(r"async function edClose\(\)\{[\s\S]*?_extSelect\(null,null\)", src)


def test_register_side_panel_is_part_of_the_frozen_api():
    src = _src()
    api = re.search(r"window\.AdPilot=Object\.freeze\(\{([\s\S]*?)\n\}\);", src)
    assert api, "the frozen API object was not found"
    for name in ("registerSidePanel:function", "sidePanel:Object.freeze({"):
        assert name in api.group(1), name
    for fn in ("open:", "close:", "toggle:", "isOpen:", "context:"):
        assert fn in api.group(1), fn


def test_the_slot_markup_and_the_toggle_exist():
    src = _src()
    assert re.search(r'<aside class="spanel" id="sidePanel"[^>]*hidden>', src)
    assert 'id="sidePanelBody"' in src and 'id="panelScrim"' in src and 'id="panelGrip"' in src
    assert re.search(r'<button[^>]*id="topPanel"[^>]*data-act="togglePanel"[^>]*aria-controls="sidePanel"', src)
    # three layouts: a docked column from 1280px, an overlay with a scrim below it, a full sheet on phones
    assert re.search(r"@media \(min-width:1280px\)\{[^}]*--panel-w", src)
    assert re.search(r"@media \(min-width:901px\) and \(max-width:1279px\)\{[\s\S]{0,600}body\.has-panel \.panelscrim", src)
    assert re.search(r"@media \(max-width:900px\)\{[\s\S]*?\.spanel\{[^}]*100dvh", src)
    # the panel stays under dialogs (modal 50, editor 80) and the hint popover (140)
    z = re.search(r"\.spanel\{[^}]*z-index:(\d+)", src)
    assert z and int(z.group(1)) < 50


def test_panel_strings_exist_in_five_languages():
    src = _src()
    for k in PANEL_KEYS:
        assert len(re.findall(rf"'{re.escape(k)}':'", src)) == len(LANGS), k


def test_panel_state_is_remembered_and_escape_is_wired():
    src = _src()
    assert "'adpilot.panel'" in src and "'adpilot.panelW'" in src
    assert "ev.key==='Escape'&&panelOpen()" in src
    assert "ev.code==='KeyA'" in src          # Alt+A toggles the panel
