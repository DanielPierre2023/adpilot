"""Generating a campaign must persist a first-class Campaign record (adCampaigns table),
not only an ad-set history row. Reproduces the exact /generate → store path."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts
    from adpilot.publish import connections

    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    return TestClient(app)


def _brand(c):
    c.post("/brands", json={"name": "Demo", "slug": "demo",
                            "url": "https://demo.example", "languages": ["en"]})


def test_generate_persists_campaign(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    assert c.get("/campaigns").json() == []                      # empty to start

    r = c.post("/generate", json={"brand": "demo", "platforms": ["meta"],
                                  "n_variants": 2, "want_images": False})
    assert r.status_code == 200

    camps = c.get("/campaigns").json()
    assert len(camps) == 1, "a Campaign must be saved to the adCampaigns table"
    cc = camps[0]
    assert cc["brand"] == "demo"
    assert cc["platform"] == "meta"
    assert cc["objective"]  # carried through
    assert len(cc["variant_ids"]) >= 1

    # and it still appears in the dashboard history (ad-set rows)
    hist = c.get("/history").json()["campaigns"]
    assert len(hist) >= 1 and hist[0]["brand"] == "demo"


def test_second_generate_adds_another_campaign(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _brand(c)
    c.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1, "want_images": False})
    c.post("/generate", json={"brand": "demo", "platforms": ["tiktok"], "n_variants": 1, "want_images": False})
    camps = c.get("/campaigns").json()
    assert len(camps) == 2                                       # each run saved distinctly
