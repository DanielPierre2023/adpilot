#!/usr/bin/env python3
"""Syntax-check every piece of browser JavaScript with ``node --check``: the inline
<script> blocks of the served pages (extracted to temp files) and every file under
adpilot/api/static. Exit 1 on the first syntax error list. Used by CI."""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted((ROOT / "adpilot" / "api").glob("*.html"))
STATIC = sorted((ROOT / "adpilot" / "api" / "static").rglob("*.js"))
_INLINE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        targets = []
        for page in PAGES:
            for i, body in enumerate(_INLINE.findall(page.read_text(encoding="utf-8"))):
                f = Path(d) / f"{page.stem}.{i}.js"
                f.write_text(body, encoding="utf-8")
                targets.append((f"{page.name} <script #{i}>", f))
        targets += [(str(p.relative_to(ROOT)), p) for p in STATIC]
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
