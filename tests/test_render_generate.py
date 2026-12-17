"""/generate builds linked, editable creatives for every placement (ENG-05/07, UX-05/08),
and POST /creatives/{concept_id}/apply edits all placements at once."""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


class _FakeImages:
    name = "openai"

    def __init__(self):
        self.calls = []

    def candidate_sizes(self):
        return [(1024, 1024), (1024, 1536), (1536, 1024)]

    def generate(self, prompt, w, h, quality="medium"):
        self.calls.append({"prompt": prompt, "w": w, "h": h, "quality": quality})
        buf = io.BytesIO()
        Image.new("RGB", (w // 8, h // 8), (30, 110, 140)).save(buf, "PNG")
        return buf.getvalue()


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"}).status_code == 200
    other = TestClient(app)
    other.post("/auth/signup", json={"email": "o@x.com", "password": "password1"})
    return cust, other, aid


def test_generate_builds_every_preferred_placement(client):
    cust, other, aid = client
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta", "x"], "n_variants": 1})
    assert r.status_code == 200, r.text
    by = {v["platform"]: v["ad_copy"]["extra"] for v in r.json()["variants"]}
    meta = by["meta"]
    assert [(c["placement"], c["width"], c["height"]) for c in meta["creatives"]] == [
        ("square", 1080, 1080), ("portrait", 1080, 1350), ("story", 1080, 1920), ("landscape", 1200, 628)]
    # backwards compatible: one primary image + its ids, plus the new per-creative fields
    # (the studio track drops the inline base64 from responses once the stored copy exists)
    assert meta["image_url"] and meta.get("image", "data:image/png;base64,").startswith("data:image/png;base64,")
    assert meta["placement"] == "square" and meta["creative_doc_id"] == meta["creatives"][0]["creative_doc_id"]
    assert [c["placement"] for c in by["x"]["creatives"]] == ["wide"]
    for c in meta["creatives"]:
        img = cust.get(c["image_url"])
        assert img.status_code == 200
        assert Image.open(io.BytesIO(img.content)).size == (c["width"], c["height"])
        doc = cust.get(f"/creatives/{c['creative_doc_id']}").json()
        assert doc["concept_id"] == meta["concept_id"] and doc["placement"] == c["placement"]
        assert {la["role"] for la in doc["layers"]} >= {"headline", "cta"}
        assert other.get(f"/creatives/{c['creative_doc_id']}").status_code == 404
        assert other.get(c["image_url"]).status_code == 404
    concept = cust.get(f"/creatives/concepts/{meta['concept_id']}").json()
    assert [d["placement"] for d in concept["docs"]] == ["square", "portrait", "story", "landscape"]
    assert other.get(f"/creatives/concepts/{meta['concept_id']}").status_code == 404


def test_explicit_placements_and_one_background_per_concept(client, monkeypatch):
    cust, _, aid = client
    fake = _FakeImages()
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 2,
                                     "placements": ["story", "pin", "landscape"]})
    assert r.status_code == 200, r.text
    assert r.json()["meta"]["credits_used"] == 6                        # per concept (3 credits), not per placement
    assert len(fake.calls) == 2
    call = fake.calls[0]
    # tall + wide placements share one master: square has the smallest worst-case crop
    assert call["quality"] == "medium" and (call["w"], call["h"]) == (1024, 1024)
    assert "no text" in call["prompt"].lower()
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    assert [c["placement"] for c in ex["creatives"]] == ["story", "pin", "landscape"]
    bg = ex["background_id"]
    assert bg and bg != ex["image_id"]                                    # raw background kept apart
    raw = Image.open(io.BytesIO(cust.get(f"/gallery/{bg}").content))
    assert raw.size == (128, 128)                                          # untouched provider output
    doc = cust.get(f"/creatives/{ex['creative_doc_id']}").json()
    assert doc["background"]["asset_id"] == bg and "no text" in doc["background"]["prompt"].lower()


def test_unknown_placement_is_rejected(client):
    cust, _, _ = client
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "placements": ["billboard"]})
    assert r.status_code == 422


def test_apply_edits_every_linked_placement(client):
    cust, other, _ = client
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    cid = ex["concept_id"]
    before = {c["creative_doc_id"]: c for c in ex["creatives"]}
    body = {"layers": {"headline": {"text": "Ζήστε την Κύπρο κάθε μέρα", "color": "#ffcc00"},
                       "cta": {"text": "Book now", "background": "#0f766e"}},
            "copy": {"primary_text": "Updated post text", "hashtags": ["#cyprus"]}}
    r = cust.post(f"/creatives/{cid}/apply", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert {d["id"] for d in out["docs"]} == set(before)
    for d in out["docs"]:
        assert d["version"] == 2 and d["url"] and not [w for w in d["warnings"] if w["code"] == "text_truncated"]
        doc = cust.get(f"/creatives/{d['id']}").json()
        layers = {la["role"]: la for la in doc["layers"] if la.get("role")}
        assert layers["headline"]["text"] == "Ζήστε την Κύπρο κάθε μέρα"
        assert layers["headline"]["color"] == "#ffcc00"
        assert layers["cta"]["text"] == "Book now" and layers["cta"]["background"] == "#0f766e"
        assert d["url"] != before[d["id"]]["image_url"]
    assert out["copy"]["primary_text"] == "Updated post text" and out["copy"]["cta"] == "Book now"
    assert out["qa"] is not None and "verdict" in out["qa"]
    concept = cust.get(f"/creatives/concepts/{cid}").json()
    assert concept["copy"]["hashtags"] == ["#cyprus"] and concept["overlay"]["headline"].startswith("Ζήστε")
    # another account cannot apply edits; bad input is rejected and nothing is saved
    assert other.post(f"/creatives/{cid}/apply", json=body).status_code == 404
    assert cust.post(f"/creatives/{cid}/apply", json={"layers": {"evil": {"text": "x"}}}).status_code == 422
    assert cust.post(f"/creatives/{cid}/apply", json={"layers": {"headline": {"color": "red"}}}).status_code == 422
    assert cust.post(f"/creatives/{cid}/apply", json={"layers": {"headline": {"onclick": "x"}}}).status_code == 422
    first = next(iter(before))
    stale = cust.post(f"/creatives/{cid}/apply", json={"layers": {"headline": {"text": "x"}},
                                                       "expected_versions": {first: 1}})
    assert stale.status_code == 409
    assert cust.get(f"/creatives/{first}").json()["version"] == 2


def test_placements_catalogue(client):
    cust, _, _ = client
    r = cust.get("/render/placements").json()
    keys = {p["key"] for p in r["placements"]}
    assert keys == {"square", "portrait", "story", "reel", "landscape", "wide", "pin"}
    story = next(p for p in r["placements"] if p["key"] == "story")
    assert story["safe_zone"]["top"] > 0 and story["safe_zone"]["bottom"] > 0
    assert r["capabilities"]["engine"] == "pillow"


def test_story_concepts_lead_with_the_vertical_creative(client, monkeypatch):
    cust, _, _ = client
    import adpilot.generate.director as director

    real = director.direct_campaign

    def story_first(*a, **k):
        out = real(*a, **k)
        for c in out:
            c["format"] = "story"
        return out

    monkeypatch.setattr(director, "direct_campaign", story_first)
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    assert r.status_code == 200, r.text
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    assert ex["format"] == "story" and ex["placement"] == "story"
    assert [c["placement"] for c in ex["creatives"]] == ["story", "square", "portrait", "landscape"]
    # an explicit choice is honoured as given
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1,
                                     "placements": ["square"]})
    assert [c["placement"] for c in r.json()["variants"][0]["ad_copy"]["extra"]["creatives"]] == ["square"]


def test_diag_reports_renderer_capabilities(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    admin = TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    r = admin.get("/diag")
    assert r.status_code == 200, r.text
    caps = r.json()["renderer"]
    assert caps["engine"] == "pillow" and "Noto Sans" in caps["families"]
    assert {"complex_text_layout", "svg_logos", "html_templates"} <= set(caps)


def test_apply_is_rate_limited_per_account(client, monkeypatch):
    cust, _, _ = client
    monkeypatch.setenv("ADPILOT_RATE_APPLY_PER_MIN", "2")
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1,
                                     "placements": ["square"]})
    cid = r.json()["variants"][0]["ad_copy"]["extra"]["concept_id"]
    body = {"layers": {"headline": {"text": "One"}}, "render": False}
    assert cust.post(f"/creatives/{cid}/apply", json=body).status_code == 200
    assert cust.post(f"/creatives/{cid}/apply", json=body).status_code == 200
    assert cust.post(f"/creatives/{cid}/apply", json=body).status_code == 429


def test_reopened_campaign_shows_applied_edits(client):
    cust, other, _ = client
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    cid = ex["concept_id"]
    out = cust.post(f"/creatives/{cid}/apply", json={
        "layers": {"headline": {"text": "Fresh hook"}},
        "copy": {"primary_text": "Edited post text", "hashtags": ["#edited"],
                 "headline": "Edited post headline"}}).json()
    new_urls = {d["id"]: d["url"] for d in out["docs"]}
    h = cust.get("/history/creatives", params={"brand": "demo"}).json()
    v = next(v for v in h["variants"] if v["ad_copy"]["extra"].get("concept_id") == cid)
    x = v["ad_copy"]["extra"]
    assert v["ad_copy"]["primary_text"] == "Edited post text" and x["hashtags"] == ["#edited"]
    assert v["ad_copy"]["headline"] == "Edited post headline"
    assert x["overlay_lines"]["headline"] == "Fresh hook"
    assert {c["creative_doc_id"]: c["image_url"] for c in x["creatives"]} == new_urls
    assert x["image_url"] == new_urls[x["creative_doc_id"]] and "image" not in x
    assert cust.get(x["image_url"]).status_code == 200
    # a variant dict naming another account's concept is left untouched
    from adpilot.render.pipeline import refresh_variant

    stale = {"ad_copy": {"primary_text": "old", "extra": {"concept_id": cid}}}
    assert refresh_variant(stale, "someone-else")["ad_copy"]["primary_text"] == "old"


def test_max_placements_setting_is_parsed_safely(monkeypatch):
    from adpilot.render.placements import PLACEMENTS, max_per_concept

    for raw, want in (("", 4), ("2", 2), ("0", 1), ("99", len(PLACEMENTS)), ("lots", 4), (" 3 ", 3)):
        monkeypatch.setenv("ADPILOT_MAX_PLACEMENTS", raw)
        assert max_per_concept() == want, raw


def test_generate_survives_a_bad_max_placements_value(client, monkeypatch):
    cust, _, _ = client
    monkeypatch.setenv("ADPILOT_MAX_PLACEMENTS", "lots")
    r = cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    assert r.status_code == 200, r.text
    assert len(r.json()["variants"][0]["ad_copy"]["extra"]["creatives"]) == 4     # 3 feed sizes + the link card
