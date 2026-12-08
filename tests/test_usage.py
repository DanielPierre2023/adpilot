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
