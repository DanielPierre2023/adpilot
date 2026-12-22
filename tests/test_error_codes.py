"""API errors carry a stable machine code next to the English detail, and the studio
shows them in the UI language through its i18n table (err.code.<code>), falling back
to the English detail for codes it does not know."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "adpilot" / "api" / "studio.html"
node = shutil.which("node")


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_errors_return_a_top_level_code_and_keep_the_english_detail(client):
    r = client.post("/publish", json={"brand": "nope", "caption": "x"})
    assert r.status_code == 404
    assert r.json()["code"] == "unknown_brand" and "unknown brand" in r.json()["detail"]["detail"]
    assert r.headers["X-AdPilot-Code"] == "unknown_brand"
    r = client.post("/generate", json={"brand": "nope", "platforms": ["meta"]})
    assert r.status_code == 404 and r.json() == {"detail": "unknown brand 'nope'", "code": "unknown_brand"}
    # errors without a code keep FastAPI's shape
    r = client.get("/publish/posts/nope")
    assert r.status_code == 404 and r.json()["code"] == "unknown_post"
    assert client.get("/definitely-not-a-route").json() == {"detail": "Not Found"}


def _codes_raised() -> set:
    codes = set()
    for f in ("routes_publish.py", "routes_billing.py", "routes_agent.py"):
        src = (ROOT / "adpilot" / "api" / f).read_text(encoding="utf-8")
        codes |= set(re.findall(r'_bad\(\s*\d+,(?:[^()]|\([^()]*\))*?,\s*"([a-z_]+)"', src, re.S))
        codes |= set(re.findall(r'"X-AdPilot-Code":\s*"([a-z_]+)"', src))
        codes |= set(re.findall(r'"code":\s*"([a-z_]+)"', src))
    # the overage setting's refusals (OverageError(detail, status, "code"))
    src = (ROOT / "adpilot" / "billing_overage.py").read_text(encoding="utf-8")
    codes |= set(re.findall(r'OverageError\((?:[^()]|\([^()]*\))*?,\s*\d+,\s*"([a-z_]+)"\)', src, re.S))
    from adpilot import entitlements

    for cls in (entitlements.NotEntitled, entitlements.QuotaExceeded, entitlements.AccountNotActive,
                entitlements.StoreUnavailable, entitlements.OverageCapReached):
        codes.add(cls.code)
    return codes


def _i18n() -> dict:
    s = "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", STUDIO.read_text(encoding="utf-8"), re.S))
    start = s.index("const I18N={")
    end = s.index("\n};\n", start) + 3
    out = subprocess.run([node, "-"], input=s[start:end] + "\nconsole.log(JSON.stringify(I18N));",
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not node, reason="node not installed")
def test_every_user_facing_code_has_a_translation_in_all_five_languages():
    codes = _codes_raised()
    assert {"overage_cap_reached", "overage_cap_required", "overage_cap_invalid", "overage_plan_ineligible",
            "overage_unavailable", "overage_needs_subscription", "overage_bad_request"} <= codes
    assert {"agent_disabled", "agent_no_answer", "agent_tier_not_in_plan", "agent_skill_not_in_plan"} <= codes
    assert {"quota_exceeded", "unknown_brand", "invalid_post",
            "payments_not_configured", "no_destination_connected", "nothing_to_publish", "unknown_group"} <= codes
    i18n = _i18n()
    for lang in ("en", "ro", "el", "fr", "de"):
        missing = sorted(c for c in codes if f"err.code.{c}" not in i18n[lang])
        assert missing == [], (lang, missing)


@pytest.mark.skipif(not node, reason="node not installed")
def test_studio_translates_codes_and_falls_back_to_the_english_detail():
    s = "\n".join(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", STUDIO.read_text(encoding="utf-8"), re.S))
    start = s.index("const I18N={")
    end = s.index("\n};\n", start) + 3
    lines = s.split("\n")

    def pick(name):
        i = next(n for n, ln in enumerate(lines) if ln.startswith(f"function {name}("))
        if lines[i].count("{") == lines[i].count("}"):
            return lines[i]
        j = next(n for n in range(i + 1, len(lines)) if lines[n] == "}")
        return "\n".join(lines[i:j + 1])

    js = "let LOCALE='ro';\n" + s[start:end] + "\n" + "\n".join(pick(n) for n in ("t", "hasCodeMsg", "codeMsg")) + r"""
const out = {
  ro: codeMsg('quota_exceeded', 'Your plan\'s publishing limit is reached (0 left).'),
  unknown: codeMsg('some_new_code', 'English detail'),
  none: codeMsg('', 'English detail'),
  hostile: codeMsg('__proto__', 'English detail'),
  withDetail: codeMsg('invalid_post', 'Instagram: captions are limited to 2200 characters'),
  emptyDetail: codeMsg('invalid_post', ''),
};
LOCALE = 'de'; out.de = codeMsg('no_destination_connected', 'connect a social account');
console.log(JSON.stringify(out));
"""
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    o = json.loads(out.stdout)
    assert o["ro"].startswith("Ai folosit alocarea")
    assert o["unknown"] == o["none"] == o["hostile"] == "English detail"
    assert o["withDetail"].endswith("(Instagram: captions are limited to 2200 characters)")
    assert o["emptyDetail"] == "Această postare nu respectă regulile rețelei."
    assert o["de"].startswith("Verbinden Sie ein Social-Media-Konto")
