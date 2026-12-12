"""Brand-map + video API wiring (Phase 3-5)."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


_MAP = [
    {"key": "brand", "label": "Brand overview",
     "destination_url": "https://transilvaniatimes.com", "objective": "awareness",
     "cta": "Learn more", "languages": ["ro"]},
    {"key": "newsletter", "label": "Buletin informativ",
     "destination_url": "https://transilvaniatimes.com/newsletter",
     "objective": "subscriptions", "cta": "Subscribe", "languages": ["ro"],
     "voice": {"adjectives": ["trusted", "local"]},
     "proof_points": ["Ediție zilnică", "Gratuit"]},
]


def _make_brand(c):
    c.post("/brands", json={
        "name": "Transilvania Times", "slug": "tt",
        "url": "https://transilvaniatimes.com", "languages": ["ro"],
        "tone": ["trusted", "local"], "tagline": "Ziarul tău local",
        "colors": [{"hex": "#0e7490", "role": "primary"}, {"hex": "#f59e0b", "role": "accent"}],
    })
    assert c.put("/brands/tt/map", json={"targets": _MAP}).status_code == 200


def test_save_and_get_map(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _make_brand(c)
    m = c.get("/brands/tt/map").json()
    assert len(m["targets"]) == 2
    assert {t["key"] for t in m["targets"]} == {"brand", "newsletter"}
    # saved targets are marked reviewed
    assert all(t.get("status") == "reviewed" for t in m["targets"])


def test_generate_uses_target_destination_and_language(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _make_brand(c)
    r = c.post("/generate", json={"brand": "tt", "platforms": ["meta"],
                                  "focus": "Buletin informativ", "n_variants": 2,
                                  "want_images": False})
    assert r.status_code == 200
    js = r.json()
    assert js["objective"] == "subscriptions"          # target objective wins
    for v in js["variants"]:
        x = v["ad_copy"]["extra"]
        assert x["link"].endswith("/newsletter")       # the real destination
        assert v["ad_copy"]["language"] == "ro"        # native language
        assert "qa" in x                               # the gate ran


def test_video_endpoint(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _make_brand(c)
    r = c.post("/video", json={"brand": "tt", "focus": "Buletin informativ",
                               "platform": "meta", "language": "ro", "duration": 15,
                               "user_brief": {"message": "Ediția de weekend"}})
    assert r.status_code == 202                         # rendering is an async job
    spec = r.json()
    assert spec["brief"]["end_card"]["destination_url"].endswith("/newsletter")
    assert spec["storyboard"]["beats"]
    assert spec["master_prompt"]["shots"]
    assert spec["qa"]["verdict"] in ("pass", "block", "revise")
    assert spec["job_id"] and spec["status_url"] == f"/jobs/{spec['job_id']}"
    # the editable video follows the storyboard: on-screen text, language, end card
    doc = c.get(f"/videos/{spec['video_doc_id']}").json()["doc"]
    beats = spec["storyboard"]["beats"]
    assert [s["text"] for s in doc["scenes"]] == [b["on_screen_text"][:300] for b in beats[:-1]]
    assert doc["language"] == "ro"
    assert doc["end_card"]["url"].endswith("/newsletter")
    assert doc["end_card"]["cta"] == spec["brief"]["end_card"]["cta_label"]


def test_generate_without_map_still_works(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.post("/brands", json={"name": "No Map Co", "slug": "nm", "languages": ["en"]})
    r = c.post("/generate", json={"brand": "nm", "platforms": ["meta"],
                                  "n_variants": 1, "want_images": False})
    assert r.status_code == 200
