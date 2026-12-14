#!/usr/bin/env python3
"""Syntax-check every piece of browser JavaScript with ``node --check``: the inline
<script> blocks of the page sources (extracted to temp files), every file under
adpilot/api/static, and what the browser actually receives for the studio — the
served ``/app/studio.js`` (split out of studio.html at serve time,
adpilot/api/studio_page.py), the served ``/app/extensions.js`` bundle, the inline
scripts left in the served ``/app`` page, and its JSON data blocks (``#apAssets``
must parse). ``application/json`` / ``ld+json`` blocks are data, not script: they are
parsed as JSON instead of run through node. Exit 1 on any error. Used by CI."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted((ROOT / "adpilot" / "api").glob("*.html"))
STATIC = sorted((ROOT / "adpilot" / "api" / "static").rglob("*.js"))
_INLINE = re.compile(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_DATA = re.compile(r"""type\s*=\s*["']application/(?:ld\+)?json["']""", re.IGNORECASE)


def _served() -> list[tuple[str, str, bool]]:
    """(label, source, is_json) for what /app serves, built exactly as the server does."""
    sys.path.insert(0, str(ROOT))
    from adpilot.api import routes_static, studio_page

    b = studio_page.build()
    out = [("served /app/studio.js", b["js"].decode("utf-8"), False),
           ("served /app/extensions.js", routes_static.extensions_bundle()[0].decode("utf-8"), False)]
    page = b["html"].replace("@@STUDIO_CSS@@", "").replace("@@STUDIO_JS@@", "")
    page = page.replace("</head>", studio_page._head_extra(b) + "</head>", 1)
    for i, (attrs, body) in enumerate(_INLINE.findall(page)):
        out.append((f"served /app <script #{i}>", body, bool(_DATA.search(attrs))))
    return out


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        targets = []
        n = 0

        def add(label: str, body: str, is_json: bool) -> None:
            nonlocal n, bad
            if is_json:
                try:
                    json.loads(body)
                    print(f"ok   {label} (json)")
                except ValueError as e:
                    bad += 1
                    print(f"FAIL {label} (json)\n{e}")
                return
            n += 1
            f = Path(d) / f"t{n}.js"
            f.write_text(body, encoding="utf-8")
            targets.append((label, f))

        for page in PAGES:
            for i, (attrs, body) in enumerate(_INLINE.findall(page.read_text(encoding="utf-8"))):
                add(f"{page.name} <script #{i}>", body, bool(_DATA.search(attrs)))
        targets += [(str(p.relative_to(ROOT)), p) for p in STATIC]
        for label, body, is_json in _served():
            add(label, body, is_json)
        for label, path in targets:
            r = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
            if r.returncode:
                bad += 1
                print(f"FAIL {label}\n{r.stderr.strip()}")
            else:
                print(f"ok   {label}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
