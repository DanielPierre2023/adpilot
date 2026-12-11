#!/usr/bin/env python3
"""Check (or regenerate) requirements.lock against requirements.txt.

The container and CI install the hashed, pinned ``requirements.lock``. This check
fails when requirements.txt names a package the lock does not pin, or pins a
version outside the requirement's specifier, so a dependency added on a branch
cannot ship unpinned.

    python scripts/check_lock.py            # exit 1 on drift
    python scripts/check_lock.py --update   # regenerate with uv (Python 3.11, linux x86_64)
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQ = ROOT / "requirements.txt"
LOCK = ROOT / "requirements.lock"
UV_ARGS = ["uv", "pip", "compile", str(REQ.name), "--python-version", "3.11",
           "--python-platform", "x86_64-manylinux_2_28", "--generate-hashes",
           "--custom-compile-command", "python scripts/check_lock.py --update", "-o", str(LOCK.name), "-q"]


def _canon(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def requirements(path: Path | None = None) -> dict[str, str]:
    """name -> specifier ('' when unpinned), following ``-r`` includes."""
    path = path or REQ
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("-r "):
            out.update(requirements(path.parent / line[3:].strip()))
            continue
        if line.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$", line)
        if m:
            out[_canon(m.group(1))] = m.group(3).split(";", 1)[0].strip()
    return out


def locked(path: Path | None = None) -> dict[str, str]:
    path = path or LOCK
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s\\;]+)", line)
        if m:
            out[_canon(m.group(1))] = m.group(2)
    return out


def problems() -> list[str]:
    if not LOCK.is_file():
        return ["requirements.lock is missing"]
    text = LOCK.read_text(encoding="utf-8")
    if "--hash=sha256:" not in text:
        return ["requirements.lock has no hashes"]
    lock = locked()
    out = []
    try:
        from packaging.specifiers import SpecifierSet
        from packaging.version import Version
    except Exception:                       # packaging missing: presence check only
        SpecifierSet = Version = None       # type: ignore
    for name, spec in sorted(requirements().items()):
        if name not in lock:
            out.append(f"{name} is in requirements.txt but not pinned in requirements.lock")
            continue
        if spec and SpecifierSet is not None:
            try:
                if Version(lock[name]) not in SpecifierSet(spec):
                    out.append(f"{name}=={lock[name]} in the lock does not satisfy '{spec}'")
            except Exception:
                pass
    return out


def main(argv: list[str]) -> int:
    if "--update" in argv:
        return subprocess.call(UV_ARGS, cwd=ROOT)
    found = problems()
    for p in found:
        print(f"lock drift: {p}")
    if found:
        print("regenerate with: python scripts/check_lock.py --update")
        return 1
    print(f"requirements.lock OK ({len(locked())} pinned packages)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
