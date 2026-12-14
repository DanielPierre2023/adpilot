"""Audit: the video API returns error_code (render_failed / render_timeout) but the
editor printed the English sentence in every language (the CEO works in Romanian).
The studio now translates the code, and matches a job's text when it has no code."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "adpilot/api/static/ext/30-video.js"


def _tables(src: str) -> dict:
    out = {}
    for lang in ("en", "ro", "el", "fr", "de"):
        m = re.search(r"\n    %s: \{(.*?)\n    \}" % lang, src, re.S)
        assert m, lang
        out[lang] = dict(re.findall(r"'(vx\.err\.[a-z_]+)': '([^']*)'", m.group(1)))
    return out


def test_every_language_translates_every_render_error_code():
    from adpilot.video import pipeline as pl

    t = _tables(JS.read_text(encoding="utf-8"))
    for code, sentence in pl.ERROR_MESSAGES.items():
        key = "vx.err." + code
        assert t["en"][key] == sentence                    # the EN copy is the server's sentence
        for lang in ("ro", "el", "fr", "de"):
            assert t[lang].get(key) and t[lang][key] != sentence, (lang, key)


def test_editor_uses_the_error_code_not_the_raw_text():
    from adpilot import jobs

    src = JS.read_text(encoding="utf-8")
    assert "failText(S.render.error_code, S.render.error)" in src
    assert "failText(j.error_code || j.errorCode, j.error)" in src
    assert "+ S.render.error }" not in src and "+ (j.error || '')" not in src
    for msg in (jobs.FAILED_MESSAGE, jobs.RETRY_MESSAGE):  # the job runner's text maps to render_failed
        assert "'" + msg + "'" in src


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_fail_text_translates_in_romanian(tmp_path):
    from adpilot import jobs
    from adpilot.video import pipeline as pl

    src = JS.read_text(encoding="utf-8")
    body = re.search(r"(  var ERR_CODES = .*?\n  }\n)", src, re.S).group(1)
    stub = (
        "const STR=" + json.dumps({"en": _tables(src)["en"]}) + ";\n"
        "const RO=" + json.dumps(_tables(src)["ro"]) + ";\n"
        "function T(k){return RO[k]||k;}\n" + body +
        "process.stdout.write(JSON.stringify([failText('render_failed','x'), failText('render_timeout',''),"
        "failText(null," + json.dumps(pl.ERROR_MESSAGES["render_failed"]) + "),"
        "failText(undefined," + json.dumps(jobs.FAILED_MESSAGE) + "),"
        "failText(null,'the presenter photo is gone'), failText(null,null)]));")
    f = tmp_path / "t.js"
    f.write_text(stub, encoding="utf-8")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    ro = _tables(src)["ro"]
    assert json.loads(out.stdout) == [ro["vx.err.render_failed"], ro["vx.err.render_timeout"],
                                      ro["vx.err.render_failed"], ro["vx.err.render_failed"],
                                      "the presenter photo is gone", ""]
