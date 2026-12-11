"""OPS-15: the container and CI install requirements.lock; it must pin every
requirement with hashes, and the check must catch a dependency added unpinned."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("check_lock", ROOT / "scripts" / "check_lock.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_lock_pins_every_requirement_with_hashes():
    assert _mod().problems() == []


def test_drift_is_detected(tmp_path, monkeypatch):
    m = _mod()
    req = tmp_path / "requirements.txt"
    req.write_text("fastapi>=0.110\nbrand-new-package>=1.0  # added on a branch\n")
    lock = tmp_path / "requirements.lock"
    lock.write_text("fastapi==0.1.0 \\\n    --hash=sha256:00\n")
    monkeypatch.setattr(m, "REQ", req)
    monkeypatch.setattr(m, "LOCK", lock)
    out = m.problems()
    assert any("brand-new-package" in p for p in out)
    assert any("fastapi==0.1.0" in p for p in out)


def test_dockerfile_installs_the_lock_and_runs_unprivileged():
    d = (ROOT / "Dockerfile").read_text()
    assert "--require-hashes -r requirements.lock" in d
    assert "\nUSER " in d and 'CMD ["' in d
    assert "pip install --no-cache-dir convex" not in d
