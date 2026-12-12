"""deploy/cloudflare/wrangler.jsonc: plain config that checkout and OAuth need lives in
"vars" (dashboard text variables are replaced on every deploy, there is no keep_vars),
and every var reaches the container through CONTAINER_ENV_KEYS."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRANGLER = ROOT / "deploy" / "cloudflare" / "wrangler.jsonc"
WORKER = ROOT / "deploy" / "cloudflare" / "worker" / "index.ts"
ORIGIN = "https://adpilot.daniel-dobos.workers.dev"


def _strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments outside strings (URLs contain "//")."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\":
                out.append(text[i + 1]); i += 2; continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True; out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            i = text.index("*/", i) + 2; continue
        else:
            out.append(c)
        i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))       # trailing commas


def _config() -> dict:
    return json.loads(_strip_jsonc(WRANGLER.read_text(encoding="utf-8")))


def _allowed() -> set[str]:
    src = WORKER.read_text(encoding="utf-8")
    block = src[src.index("CONTAINER_ENV_KEYS"):src.index("];", src.index("CONTAINER_ENV_KEYS"))]
    return set(re.findall(r'"([A-Z0-9_]+)"', block))


def test_production_vars_carry_the_public_origin():
    v = _config()["vars"]
    assert v["ADPILOT_PUBLIC_ORIGIN"] == ORIGIN
    assert v["ADPILOT_ALLOWED_ORIGINS"] == ORIGIN


def test_staging_vars_carry_the_staging_origin():
    st = _config()["env"]["staging"]
    assert st["name"] == "adpilot-staging"
    assert st["vars"]["ADPILOT_PUBLIC_ORIGIN"] == "https://adpilot-staging.daniel-dobos.workers.dev"
    assert st["vars"]["ADPILOT_ALLOWED_ORIGINS"] == st["vars"]["ADPILOT_PUBLIC_ORIGIN"]


def test_origins_are_https_without_a_path():
    cfg = _config()
    for vars_ in (cfg["vars"], cfg["env"]["staging"]["vars"]):
        for k in ("ADPILOT_PUBLIC_ORIGIN", "ADPILOT_ALLOWED_ORIGINS"):
            assert re.fullmatch(r"https://[a-z0-9.-]+", vars_[k]), k


def test_every_container_var_is_allow_listed():
    allowed = _allowed()
    cfg = _config()
    for vars_ in (cfg["vars"], cfg["env"]["staging"]["vars"]):
        for k in vars_:
            if k == "ADPILOT_API_INSTANCES":          # read by the Worker itself, not the app
                continue
            assert k in allowed, k


def test_provider_keys_read_by_the_app_are_allow_listed():
    # read in adpilot/providers/router.py, providers/llm.py and observability.py
    for k in ("IDEOGRAM_API_KEY", "RECRAFT_API_KEY", "FAL_API_KEY", "ADPILOT_OPENROUTER_REFERER",
              "ADPILOT_OPENROUTER_TITLE", "ADPILOT_LOG_CONFIG"):
        assert k in _allowed(), k
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "adpilot").rglob("*.py"))
    for k in ("IDEOGRAM_API_KEY", "RECRAFT_API_KEY", "FAL_API_KEY", "ADPILOT_OPENROUTER_REFERER",
              "ADPILOT_OPENROUTER_TITLE", "ADPILOT_LOG_CONFIG"):
        assert k in code, k
