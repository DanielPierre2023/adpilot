"""Vendor names are operator vocabulary. A tenant never learns which model or vendor made a
picture, a clip or a line of text: the studio shows opaque engine ids (i1…, "Lettering
picture engine"), the API answers with ``engine`` aliases, and prices stay in the admin
console. The one tolerated name is "fal" (a brand customers may bring their own key for)
and the bring-your-own-key labels that name the vendor whose key the customer enters."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "adpilot" / "api" / "static" / "ext"
VENDORS = ("openai", "gemini", "anthropic", "claude", "wavespeed", "kling", "seedance", "seedream", "runway",
           "veo", "minimax", "heygen", "ideogram", "openrouter", "stability", "midjourney", "nano banana", "flux",
           "gpt-", "dall-e", "imagen")
WORD = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(v) for v in VENDORS) + r")(?![\w])", re.I)   # whole words: "fluxul" is Romanian, not Flux


def test_the_studio_extensions_never_name_a_vendor():
    hits = []
    for p in EXT.glob("*.js"):
        if p.name in ("90-ops.js", "95-help.js"):          # operator surfaces, gated to the platform admin
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if WORD.search(line):
                hits.append(f"{p.name}:{i}: {line.strip()[:120]}")
    assert not hits, "\n".join(hits)


def test_the_studio_shell_names_a_vendor_only_for_own_key_labels():
    src = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    key_words = ("key", "chei", "κλειδ", "clé", "schlüssel")        # "own key" in the five studio languages
    for i, line in enumerate(src.splitlines(), 1):
        if WORD.search(line) and not line.strip().startswith("//"):          # code comments are not rendered
            assert any(k in line.lower() for k in key_words), f"studio.html:{i}: {line.strip()[:120]}"


def test_tenant_routes_return_engine_aliases_not_providers():
    """A tenant-facing route module may build a ``provider`` field only on the way to
    ``alias_of`` (or into a stored record that ``_public_result`` later aliases)."""
    operator = {"routes_admin.py", "routes_ops.py", "routes_jobs.py", "routes_diag.py"}
    hits = []
    for p in (ROOT / "adpilot" / "api").glob("routes_*.py"):
        if p.name in operator:
            continue
        src = p.read_text(encoding="utf-8")
        for i, line in enumerate(src.splitlines(), 1):
            if re.search(r'return \{[^\n]*"provider":', line):
                hits.append(f"{p.name}:{i}: {line.strip()[:120]}")
    assert not hits, "\n".join(hits)


def test_product_lock_and_product_scenes_alias_the_engine(tenants=None):
    src = (ROOT / "adpilot" / "api" / "routes_intel.py").read_text(encoding="utf-8")
    assert 'meta.pop("provider", None)' in src and 'meta.pop("usd", None)' in src
    src = (ROOT / "adpilot" / "api" / "routes_product.py").read_text(encoding="utf-8")
    assert '"engine": R.alias_of(r.get("provider"))' in src


def test_llm_usage_hides_the_house_cost_from_tenants():
    src = (ROOT / "adpilot" / "api" / "routes_intel.py").read_text(encoding="utf-8")
    assert 'if k not in ("usd", "usd_byo")' in src
