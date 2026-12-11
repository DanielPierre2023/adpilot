"""The ops studio extension (adpilot/api/static/ext/90-ops.js): valid JS, the same
i18n keys in EN/RO/EL/FR/DE, and no HTML sinks, inline handlers or eval."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parents[1] / "adpilot" / "api" / "static" / "ext" / "90-ops.js"
SRC = EXT.read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_node_check():
    r = subprocess.run(["node", "--check", str(EXT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def _keys(lang: str) -> set:
    m = re.search(rf"\n    {lang}: \{{(.*?)\n    \}}", SRC, re.DOTALL)
    assert m, lang
    return set(re.findall(r"'(ops\.[A-Za-z]+)'\s*:", m.group(1)))


def test_i18n_tables_are_in_sync():
    en = _keys("en")
    assert len(en) > 30
    for lang in ("ro", "el", "fr", "de"):
        assert _keys(lang) == en, lang
    used = set(re.findall(r"t\('(ops\.[A-Za-z]+)'\)", SRC))
    assert used <= en, used - en


def test_no_html_sinks_inline_handlers_or_eval():
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                "setAttribute('on", 'setAttribute("on', "javascript:"):
        assert bad not in SRC, bad
    assert not re.search(r"\son[a-z]+\s*=\s*['\"]", SRC)
