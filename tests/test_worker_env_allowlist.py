"""The Cloudflare Worker copies only allow-listed names into the container
(deploy/cloudflare/worker/index.ts::CONTAINER_ENV_KEYS). A key the app reads but the
Worker never forwards is a silent outage (the engine "is not configured" on the live
app although the secret was set), so every provider key, token and secret the Python
code reads must be on the list."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "deploy" / "cloudflare" / "worker" / "index.ts"

# Outbound-only supervisors authenticate at the edge. Never pass these to FastAPI.
AGENT_ONLY = {"ADPILOT_STAGING_ACCESS", "ADPILOT_STAGING_ORIGIN"}

# names the app reads that are local-filesystem only and must NOT be set on Cloudflare
LOCAL_ONLY = {"ADPILOT_BRANDS_FILE", "ADPILOT_DATA_DIR", "ADPILOT_FONTS_DIR", "ADPILOT_FONT_CACHE",
              "ADPILOT_GALLERY_DIR", "ADPILOT_LOG_CONFIG", "ADPILOT_MUSIC_DIR", "ADPILOT_OUT_DIR",
              "ADPILOT_OPENROUTER_REFERER", "ADPILOT_OPENROUTER_TITLE",
              "HTTPS_PROXY"}      # the local Playwright render honours a dev proxy; production has none


def _allow_list() -> set:
    src = WORKER.read_text(encoding="utf-8")
    block = src[src.index("CONTAINER_ENV_KEYS"):]
    block = block[:block.index("];")]
    return set(re.findall(r'"([A-Z][A-Z0-9_]+)"', block))


def _names_the_app_reads() -> set:
    names = set()
    for p in (ROOT / "adpilot").rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        names |= set(re.findall(r'(?:environ\.get|getenv|_env)\(\s*"([A-Z][A-Z0-9_]+)"', src))
        names |= set(re.findall(r'environ\[\s*"([A-Z][A-Z0-9_]+)"\s*\]', src))
    return names


def test_every_name_the_app_reads_is_forwarded_by_the_worker():
    allow = _allow_list()
    missing = {n for n in _names_the_app_reads() if not n.endswith("_") and n not in LOCAL_ONLY | AGENT_ONLY} - allow
    assert not missing, f"add to CONTAINER_ENV_KEYS in {WORKER.relative_to(ROOT)}: {sorted(missing)}"


def test_the_house_video_and_radar_keys_are_forwarded():
    allow = _allow_list()
    for name in ("ADPILOT_TWIN_ANALYZER", "ADPILOT_TWIN_MOTION", "ADPILOT_TWIN_REQUIRE_VISUAL",
                 "WAVESPEED_API_KEY", "ADPILOT_WAVESPEED_MODEL_DRAFT", "ADPILOT_WAVESPEED_MODEL_STANDARD",
                 "ADPILOT_WAVESPEED_MODEL_PREMIUM", "ADPILOT_WAVESPEED_MODEL_4K", "ADPILOT_WAVESPEED_USD_DRAFT",
                 "ADPILOT_WAVESPEED_USD_STANDARD", "ADPILOT_WAVESPEED_USD_PREMIUM", "ADPILOT_WAVESPEED_USD_4K",
                 "ADPILOT_WAVESPEED_AVATAR_MODEL", "ADPILOT_WAVESPEED_AVATAR_USD",
                 "ADPILOT_WAVESPEED_AVATAR_FALLBACK", "ADPILOT_WAVESPEED_AVATAR_PREMIUM",
                 "ADPILOT_WAVESPEED_PORTRAIT_MODEL", "ADPILOT_WAVESPEED_PORTRAIT_USD",
                 "ADPILOT_META_AD_LIBRARY_TOKEN", "META_APP_ID", "META_APP_SECRET", "META_OAUTH_REDIRECT",
                 "ADPILOT_BACKEND_KEY", "ADPILOT_REQUIRE_ADMIN_MFA"):
        assert name in allow, name


def test_staging_gate_stays_outside_the_api_container():
    assert _allow_list().isdisjoint(AGENT_ONLY | {"STAGING_PASSWORD"})
    for path in (ROOT / "adpilot").rglob("*.py"):
        if path != ROOT / "adpilot/staging_access.py":
            assert not any(key in path.read_text(encoding="utf-8") for key in AGENT_ONLY)
