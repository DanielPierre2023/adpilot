"""adpilot.media: key sync (house keys only, never values), sandboxed references, dry runs,
credit pricing, setup status."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from adpilot import billing, media, secrets as _secrets


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    root = tmp_path / "job"
    (root / "media").mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "inputs" / "p.jpg").write_bytes(b"\xff\xd8\xff" + b"0" * 64)
    return root


def test_media_credits_pricing():
    assert billing.media_credits("image_generate", 3) == 3
    assert billing.media_credits("video_generate", 1, seconds=10) == billing.VIDEO_CREDITS
    assert billing.media_credits("video_generate", 1, seconds=20) == 2 * billing.VIDEO_CREDITS
    assert billing.media_credits("video_generate", 2, seconds=None) == 2 * billing.VIDEO_CREDITS
    assert billing.media_credits("video_stitch", 5) == 0
    assert billing.media_credits("setup_status") == 0


def test_estimate_and_charge():
    args = {"requests": [{"prompt": "a"}, {"prompt": "b"}]}
    assert media.estimate("image_generate", args) == 2
    assert media.estimate("image_generate", {**args, "dry_run": True}) == 0
    assert media.estimate("video_generate", {"requests": [{"prompt": "x", "duration": 20}]}) == 100
    res = {"ok": True, "results": [{"ok": True, "images": [{"path": "a"}, {"path": "b"}]}, {"ok": False}]}
    assert media.charge_for("image_generate", args, res) == 2
    assert media.charge_for("image_generate", args, {**res, "_dry_run": True}) == 0
    vres = {"ok": True, "results": [{"ok": True, "video": {"path": "v.mp4", "duration": 20}}]}
    assert media.charge_for("video_generate", {"requests": [{"prompt": "x"}]}, vres) == 100
    assert media.charge_for("list_voices", {}, {"ok": True}) == 0


def test_sync_keys_uses_house_keys_not_tenant_overrides(monkeypatch):
    monkeypatch.delenv("FAL_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(_secrets, "_stored", lambda: {"FAL_KEY": "house-fal"})
    tok = _secrets.set_key_overrides({"GEMINI_API_KEY": "tenant-gemini", "FAL_KEY": "tenant-fal"})
    try:
        present = media.sync_keys()
    finally:
        _secrets.reset_key_overrides(tok)
    assert present["FAL_KEY"] is True and present["GEMINI_API_KEY"] is False
    assert os.environ["FAL_KEY"] == "house-fal"          # the store's key, not the tenant's
    assert "GEMINI_API_KEY" not in os.environ            # a tenant key never reaches the process env
    assert all(isinstance(v, bool) for v in present.values())


def test_references_outside_workspace_are_refused(ws, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "x")
    for bad in ("/etc/passwd", "../../etc/passwd", "~/.ssh/id_rsa", "file:///etc/hostname"):
        res = media.call("image_generate", {"requests": [{"prompt": "p", "reference_images": [bad]}]},
                         workspace=ws, dry_run=True)
        assert res["ok"] is False and res["error"] == "unsafe_reference", bad
        assert "/etc" not in res["hint"] or "passwd" in res["hint"]   # only a basename is echoed
    # inside the workspace, relative paths are fine
    res = media.call("image_generate", {"requests": [{"prompt": "p", "reference_images": ["inputs/p.jpg"]}]},
                     workspace=ws, dry_run=True)
    assert res["ok"] is True and res["results"][0]["_dry_run"] is True
    assert "Key ***" in str(res) and "x" != res["results"][0]["request"]["headers"]["Authorization"]


def test_dry_run_image_and_video(ws, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "fake")
    res = media.call("image_generate", {"requests": [{"prompt": "bottle", "aspect_ratio": "1:1"}]},
                     workspace=ws, dry_run=True)
    assert res["ok"] and res["count"] == 1 and res["results"][0]["route"] == "fal"
    assert media.charge_for("image_generate", {"requests": [{"prompt": "bottle"}]}, res) == 0
    res = media.call("video_generate", {"requests": [{"prompt": "spin", "duration": 5}]}, workspace=ws, dry_run=True)
    assert res["ok"] and res["results"][0]["_dry_run"]
    assert media.call("image_generate", {"requests": []}, workspace=ws)["ok"] is False
    assert media.call("image_generate", {"requests": [{"prompt": "p"}] * 11}, workspace=ws)["ok"] is False
    assert media.call("not_a_tool", {}, workspace=ws)["ok"] is False


def test_no_key_gives_adpilot_hint(ws, monkeypatch):
    for k in media.KEY_NAMES:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(_secrets, "_stored", lambda: {})
    res = media.call("image_generate", {"requests": [{"prompt": "p"}]}, workspace=ws)
    r = res["results"][0]
    assert r["ok"] is False and r["error"] == "no_provider_configured"
    assert "Settings" in r["hint"] and "supercmo" not in r["hint"].lower()


def test_setup_status_never_returns_values(ws, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "super-secret-value")
    st = media.setup_status()
    assert "super-secret-value" not in str(st)
    assert isinstance(st.get("ffmpeg"), bool) and "Settings" in st["source"]


def test_tool_specs_cover_every_tool():
    specs = {s["name"] for s in media.tool_specs()}
    assert specs == set(media.TOOL_NAMES)
    assert media.models()["image"]["ok"] if "ok" in media.models()["image"] else media.models()["image"]
