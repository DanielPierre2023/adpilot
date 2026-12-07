"""Dynamic brand store + API: create (manual, no website), list-merge, update, delete."""
import shutil

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    data = tmp_path / "data"
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(data))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_brand_crud_manual_no_website(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)

    # create a project with NO website (fully manual)
    r = c.post("/brands", json={
        "name": "Turda One",
        "description": "Real-estate listings in Turda",
        "value_props": ["Homes in the heart of Transylvania"],
        "languages": ["ro", "en"],
        "default_cta": "View listings",
    })
    assert r.status_code == 200
    slug = r.json()["slug"]
    assert slug == "turda-one"
    assert r.json()["url"] == ""  # no website — allowed

    # merged into the listing alongside the yaml seed brands
    slugs = [b["slug"] for b in c.get("/brands").json()]
    assert "turda-one" in slugs and "cyprus-lifestyle" in slugs

    # update
    r = c.put("/brands/turda-one", json={"tagline": "Live in Turda"})
    assert r.json()["tagline"] == "Live in Turda"
    assert r.json()["value_props"] == ["Homes in the heart of Transylvania"]  # preserved

    # copy generation works for the runtime brand
    r = c.post("/generate", json={"brand": "turda-one", "platforms": ["meta"],
                                  "objective": "leads", "want_images": False})
    assert len(r.json()["variants"]) >= 1

    # delete
    assert c.delete("/brands/turda-one").json()["deleted"] == "turda-one"
    assert "turda-one" not in [b["slug"] for b in c.get("/brands").json()]


def test_seed_brand_survives_store_delete(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    # deleting a seed brand only removes a store override; the yaml seed remains
    out = c.delete("/brands/cyprus-lifestyle").json()
    assert out["deleted"] == "cyprus-lifestyle"
    assert "cyprus-lifestyle" in [b["slug"] for b in c.get("/brands").json()]
