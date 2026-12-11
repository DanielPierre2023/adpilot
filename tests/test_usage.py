"""Phase 3 — monthly spend tracking + cap governance."""
from adpilot import usage


class FakeStore:
    def __init__(self):
        self.d = {}

    def get_setting(self, k):
        return self.d.get(k)

    def set_setting(self, k, v):
        self.d[k] = v


def _patch(monkeypatch):
    fs = FakeStore()
    monkeypatch.setattr(usage, "_store", lambda: fs)
    return fs


def test_usage_roundtrip(monkeypatch):
    _patch(monkeypatch)
    m = usage.month_key()
    assert usage.get_usage(m) == {"month": m, "spend": 0.0, "images": 0}
    usage.add_usage(0.07, 1)
    usage.add_usage(0.14, 2)
    u = usage.get_usage(m)
    assert u["images"] == 3
    assert abs(u["spend"] - 0.21) < 1e-6


def test_cap_get_set(monkeypatch):
    _patch(monkeypatch)
    assert usage.get_cap() == usage.DEFAULT_CAP
    assert usage.set_cap(12.5) == 12.5
    assert usage.get_cap() == 12.5
    # never negative
    assert usage.set_cap(-5) == 0.0


def test_budget_images_respects_cap(monkeypatch):
    _patch(monkeypatch)
    usage.set_cap(1.0)
    # cap 1.0 at ~0.07/image -> plenty of room for 6
    assert usage.budget_images(6) == 6
    usage.add_usage(0.95, 13)              # ~0.05 left
    assert usage.budget_images(6) == 0     # nothing more fits
    assert usage.remaining() == round(1.0 - 0.95, 4)


def test_status_over_flag(monkeypatch):
    _patch(monkeypatch)
    usage.set_cap(0.10)
    usage.add_usage(0.14, 2)
    st = usage.status()
    assert st["over"] is True
    assert st["remaining"] == 0.0
    assert st["percent"] >= 100


def test_usage_counters_are_atomic_and_include_legacy_value(monkeypatch, tmp_path):
    """OPS-11: on a store with counters, concurrent add_usage calls never lose an update,
    and a month total written by the old settings path is still counted."""
    import json
    import threading

    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.store import get_store

    m = usage.month_key()
    get_store().set_setting(usage._usage_key(m), json.dumps({"spend": 1.0, "images": 10}))
    threads = [threading.Thread(target=usage.add_usage, args=(0.5, 1)) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    u = usage.get_usage(m)
    assert u["images"] == 30 and abs(u["spend"] - 11.0) < 1e-6
