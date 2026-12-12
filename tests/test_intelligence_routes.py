"""Intelligence routes: score + fixes, brand memory, shield, radar, expansion.
All LLM and external HTTP is mocked; tenants are isolated."""
from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient


class FakeLLM:
    name = "fake"

    def __init__(self):
        self.calls = []

    def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
        self.calls.append({"system": system, "user": user})
        if "performance-creative reviewer" in system:
            return {"hook": 7, "offer": 4, "hook_note": "ok", "offer_note": "price missing",
                    "shorter_headline": "Glow in 7 days", "shorter_primary": "Short."}
        if "counter-concept" in system:
            return {"angle": "proof", "hook": "number", "concept": "Lead with 10,000 reviews",
                    "headline_idea": "10k fans", "why": "trust"}
        if "Transcreate" in system:
            return {"headline": "Weiter laufen", "primary_text": "Leichte Laufschuhe.", "description": "",
                    "cta": "Jetzt kaufen", "visual_prompt": "Läufer in Hamburg im Winter", "cultural_notes": "Sie"}
        if "competitors' ads" in system:
            return {"ads": [{"i": 0, "angle": "offer", "hook": "number", "offer": "discount", "summary": "sale"}],
                    "clusters": [{"label": "Sale", "angle": "offer", "ads": [0], "insight": "price"}]}
        raise RuntimeError("unexpected task")      # e.g. /generate's director: falls back offline


@pytest.fixture()
def app_env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.providers import llm as llm_mod

    users.invalidate()
    accounts.invalidate()
    fake = FakeLLM()
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: fake)
    import importlib

    app_mod = importlib.import_module("adpilot.api.app")
    monkeypatch.setattr(app_mod, "get_llm", lambda *a, **k: fake)     # /generate's router: never a real API
    app = app_mod.app

    admin, a, b = TestClient(app), TestClient(app), TestClient(app)
    assert admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    assert a.post("/auth/signup", json={"email": "a@x.com", "password": "password1"}).status_code == 200
    assert b.post("/auth/signup", json={"email": "b@x.com", "password": "password1"}).status_code == 200
    assert a.post("/brands", json={"slug": "acme", "name": "Acme"}).status_code == 200
    assert b.post("/brands", json={"slug": "globex", "name": "Globex"}).status_code == 200
    return app, a, b, fake


DOC = {"id": "c1", "brand": "acme", "placement": "story", "width": 540, "height": 960,
       "background": {"color": "#f0f0f0"},
       "layers": [{"type": "text", "id": "h", "text": "The best cream made for everyone who wants it", "x": 0.05,
                   "y": 0.02, "w": 0.9, "h": 0.2, "font_size": 45, "color": "#dddddd"},
                  {"type": "text", "id": "s", "text": "tiny", "x": 0.1, "y": 0.5, "w": 0.5, "h": 0.05,
                   "font_size": 10, "color": "#333333"}]}


def test_unauthenticated_and_cross_tenant(app_env):
    app, a, b, _ = app_env
    anon = TestClient(app)
    for method, path in (("get", "/memory/acme"), ("post", "/score/creatives/c1"), ("post", "/shield/check"),
                         ("get", "/radar/acme"), ("get", "/expand/markets")):
        assert getattr(anon, method)(path).status_code == 401, path
    assert a.put("/creatives/c1", json=DOC).status_code == 200
    assert b.post("/score/creatives/c1").status_code == 404
    assert b.get("/score/creatives/c1").status_code == 404
    assert b.get("/memory/acme").status_code == 404
    assert b.put("/memory/acme", json={"voice": "x"}).status_code == 404
    assert b.get("/radar/acme").status_code == 404
    assert b.post("/expand/acme", json={"markets": ["DE"], "base": {"headline": "x"}}).status_code == 404


def test_score_and_fix_flow(app_env):
    _, a, b, fake = app_env
    assert a.put("/creatives/c1", json=DOC).status_code == 200
    assert a.get("/score/creatives/c1").status_code == 404
    assert a.post("/score/creatives/c1/fix", json={"fix_ids": ["x"]}).status_code == 409   # not scored
    r = a.post("/score/creatives/c1", json={"market": "DE", "language": "en"})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["judge"] == "llm" and res["breakdown"]["hook"]["score"] == 70 and res["version"] == 1
    assert "<<<BEGIN AD_COPY>>>" in fake.calls[-1]["user"]
    ids = [f["id"] for f in res["fixes"]]
    assert "contrast:h" in ids and "safe_zone:h" in ids and "cta:add" in ids
    assert a.get("/score/creatives/c1").json()["score"] == res["score"]
    assert a.post("/score/creatives/c1/fix", json={"fix_ids": ["nope"]}).status_code == 400
    assert a.post("/score/creatives/c1/fix", json={"fix_ids": ids, "expected_version": 0}).status_code == 409
    r = a.post("/score/creatives/c1/fix", json={"fix_ids": ids, "expected_version": 1})
    assert r.status_code == 200, r.text
    assert r.json()["doc"]["version"] == 2
    assert a.get("/creatives/c1").json()["version"] == 2
    # the cached score is for v1 now: applying again requires a new score
    assert a.post("/score/creatives/c1/fix", json={"fix_ids": ids}).status_code == 409
    again = a.post("/score/creatives/c1").json()
    assert again["score"] > res["score"]
    assert b.post("/score/creatives/c1/fix", json={"fix_ids": ids}).status_code == 404


def test_score_variant_copy_mode_owner_checked_image(app_env):
    _, a, b, _ = app_env
    from PIL import Image

    from adpilot import gallery
    from adpilot.store.records import norm_account

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 120, 200)).save(buf, "PNG")
    saved = gallery.save(buf.getvalue(), account_id=norm_account("another-account"))
    assert gallery.owner_of(saved[0]) == "another-account"
    v = {"ad_copy": {"headline": "Save 30% on running shoes today", "primary_text": "Free shipping over €50.",
                     "cta": "Shop now", "extra": {"image_id": saved[0]}}}
    r = a.post("/score/variant", json={"brand": "acme", "variant": v})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["mode"] == "copy" and "attention" not in out["breakdown"]       # another account's image ignored
    assert a.post("/score/variant", json={"brand": "globex", "variant": v}).status_code == 404


def test_memory_routes(app_env):
    _, a, b, fake = app_env
    assert a.get("/memory/acme").json()["version"] == 0
    r = a.put("/memory/acme?expected_version=0", json={"voice": "Warm.", "banned_words": ["cheap"],
                                                       "disclaimers": [{"text": "T&Cs apply.", "markets": ["DE"]}],
                                                       "version": 99, "accountId": "evil"})
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 1
    assert a.put("/memory/acme?expected_version=0", json={"voice": "x"}).status_code == 409
    assert a.put("/memory/acme", json={"voice": "x", "unknown": 1}).status_code == 422
    assert a.put("/memory/acme", json={"markets": ["ZZ"]}).status_code == 422
    assert "T&Cs apply." in a.get("/memory/acme/prompt?market=DE").json()["prompt"]
    assert "T&Cs apply." not in a.get("/memory/acme/prompt?market=FR").json()["prompt"]
    assert [v["version"] for v in a.get("/memory/acme/versions").json()["versions"]] == [1]
    assert a.post("/memory/acme/restore/9").status_code == 404
    v = {"ad_copy": {"headline": "Save 30%?", "extra": {"angle": "price"}}}
    for _ in range(2):
        r = a.post("/memory/acme/feedback", json={"variant": v, "verdict": "approved"})
        assert r.status_code == 200
    assert any(p["value"] == "price" for p in r.json()["winning_patterns"])
    assert a.post("/memory/acme/feedback", json={"variant": v, "verdict": "meh"}).status_code == 422
    r = a.post("/memory/acme/performance", json={"variant": v, "metrics": {"impressions": 100, "clicks": 5}})
    assert r.status_code == 200
    assert b.get("/memory/globex").json()["version"] == 0                       # untouched by acme's edits


def test_generate_injects_memory_and_brief(app_env, monkeypatch):
    """/generate wraps the run's LLM router with the brand memory and the brief."""
    _, a, _, _ = app_env
    from adpilot import brand_memory as bm

    seen = {}
    real = bm.wrap_router

    def spy(router, brand, account_id, **kw):
        out = real(router, brand, account_id, **kw)
        seen.update(brand=brand, kw=kw, prefix=getattr(out, "prefix", ""))
        return out

    monkeypatch.setattr(bm, "wrap_router", spy)
    a.put("/memory/acme", json={"voice": "Warm and direct."})
    r = a.post("/generate", json={"brand": "acme", "n_variants": 1, "want_images": False,
                                  "brief_id": "br_0123456789abcdef", "market": "DE"})
    assert seen.get("brand") == "acme", r.text
    assert seen["kw"]["brief_id"] == "br_0123456789abcdef" and seen["kw"]["market"] == "DE"
    assert "Warm and direct." in seen["prefix"]
    bad = a.post("/generate", json={"brand": "acme", "brief_id": "../../x"})
    assert bad.status_code == 422


def test_shield_routes(app_env):
    _, a, b, _ = app_env
    a.put("/memory/acme", json={"banned_words": ["cheap"], "disclaimers": [{"text": "T&Cs apply."}]})
    r = a.post("/shield/check", json={"text": "Cheap personal loan at 7.9% interest", "market": "DE",
                                      "language": "de", "brand": "acme"})
    assert r.status_code == 200, r.text
    out = r.json()
    ids = {i["id"] for i in out["issues"]}
    assert {"brand.banned_words", "finance.rep_example"} <= ids
    assert "Geld" in out["fixed_text"] and "T&Cs apply." in out["fixed_text"] and "Cheap" not in out["fixed_text"]
    assert a.post("/shield/check", json={"text": "x", "categories": ["weapons"]}).status_code == 422
    assert {n["network"] for n in a.get("/shield/flags").json()["networks"]} >= {"tiktok", "youtube", "instagram"}
    assert "c2pa" in a.get("/shield/status").json()

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (16, 16), (200, 50, 50)).save(buf, "PNG")
    from adpilot import gallery

    me = a.get("/account").json() if a.get("/account").status_code == 200 else {}
    aid = (me.get("account") or me).get("id") if isinstance(me, dict) else None
    assert aid, me
    mid = gallery.save(buf.getvalue(), account_id=aid)[0]
    p = a.get(f"/shield/provenance/{mid}").json()
    assert p["ai_marked"] is False
    m = a.post(f"/shield/mark/{mid}?source=compositeSynthetic")
    assert m.status_code == 200, m.text
    assert m.json()["digital_source_type"].endswith("compositeSynthetic")
    assert a.get(f"/shield/provenance/{m.json()['image_id']}").json()["ai_marked"] is True
    assert b.get(f"/shield/provenance/{mid}").status_code == 404
    assert b.post(f"/shield/mark/{mid}").status_code == 404
    assert a.get("/shield/provenance/..%2F..%2Fetc").status_code == 404


def test_radar_scan_without_the_platform_token_never_tells_owners_to_set_it(app_env, monkeypatch):
    """The Ad Library token is the operator's. An owner who scans without it gets the
    ``ad_library: false`` flag (the studio's banner), no error line and no variable name."""
    _, a, _b, _ = app_env
    from adpilot.radar import ad_library as al, sites

    monkeypatch.delenv(al.TOKEN_ENV, raising=False)
    monkeypatch.setattr(sites, "safe_scan", lambda domain, name="": None)
    a.put("/memory/acme", json={"competitors": [{"name": "Rival", "page_id": "42", "domain": "rival.example"}]})
    r = a.post("/radar/acme/scan", json={"countries": ["DE"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ad_library"] is False and body["scan"]["errors"] == []
    assert "ADPILOT_" not in r.text and "not configured" not in r.text
    got = a.get("/radar/acme")
    assert got.json()["ad_library"] is False and "ADPILOT_" not in got.text


def test_radar_routes(app_env, monkeypatch):
    _, a, b, _ = app_env
    from adpilot.radar import ad_library as al

    assert a.post("/radar/acme/scan", json={"countries": ["DE"]}).status_code == 400    # no competitors yet
    a.put("/memory/acme", json={"competitors": [{"name": "Rival", "page_id": "42", "domain": "rival.example"}]})
    monkeypatch.setattr(al, "configured", lambda: True)
    monkeypatch.setattr(al, "search", lambda **kw: {"after": None, "ads": [al._norm({
        "id": "777", "page_id": "42", "page_name": "Rival", "ad_creative_link_titles": ["Save 30% today"],
        "ad_creative_bodies": ["Big sale"]})]})
    assert a.post("/radar/acme/scan", json={"countries": ["XX"]}).status_code == 422
    r = a.post("/radar/acme/scan", json={"countries": ["DE", "el"], "include_sites": False})
    assert r.status_code == 200, r.text
    assert r.json()["scan"]["source"] == "llm" and r.json()["gaps"]["summary"]["competitor_ads"] == 1
    got = a.get("/radar/acme").json()
    assert got["scan"]["ads"][0]["id"] == "777" and got["ad_library"] is True
    beat = a.post("/radar/acme/beat", json={"ad_id": "777"})
    assert beat.status_code == 200, beat.text
    assert beat.json()["brief_id"].startswith("br_") and "10,000 reviews" in beat.json()["brief"]
    assert a.post("/radar/acme/beat", json={"ad_id": "nope"}).status_code == 404
    assert b.post("/radar/globex/beat", json={"ad_id": "777"}).status_code == 404
    from adpilot import brand_memory as bm

    assert bm.get_brief(beat.json()["brief_id"], "someone-else") is None


def test_expand_routes(app_env):
    _, a, _, fake = app_env
    assert any(m["market"] == "RO" for m in a.get("/expand/markets").json()["markets"])
    assert a.get("/expand/holidays/GR").json()["market"] == "GR"
    assert a.get("/expand/holidays/ZZ").status_code == 404
    r = a.post("/expand/acme", json={"markets": ["de", "DE", "IE"], "price": 19.99,
                                     "base": {"headline": "Run further", "primary_text": "Light shoes.",
                                              "visual_prompt": "runner"}})
    assert r.status_code == 200, r.text
    vs = r.json()["variants"]
    assert [v["market"] for v in vs] == ["DE", "IE"]
    assert vs[0]["copy"]["headline"] == "Weiter laufen" and vs[0]["price_text"] == "19,99 €"
    assert vs[1]["price_text"] == "€19.99" and all(v["brief_id"].startswith("br_") for v in vs)
    assert a.post("/expand/acme", json={"markets": ["ZZ"], "base": {"headline": "x"}}).status_code == 422
    assert a.post("/expand/acme", json={"markets": ["DE"] * 11, "base": {"headline": "x"}}).status_code == 422


def test_rate_limit(app_env, monkeypatch):
    _, a, _, _ = app_env
    monkeypatch.setenv("ADPILOT_RATE_EXPAND_PER_MIN", "1")
    body = {"markets": ["IE"], "base": {"headline": "x"}}
    assert a.post("/expand/acme", json=body).status_code == 200
    assert a.post("/expand/acme", json=body).status_code == 429


def test_generate_marks_ai_images(app_env, monkeypatch):
    """AI-photo creatives carry the IPTC DigitalSourceType (EU AI Act Art. 50 marking)."""
    _, a, _, _ = app_env
    from PIL import Image

    from adpilot import gallery
    from adpilot.providers import images
    from adpilot.shield import provenance

    class FakeImages:
        name = "openai"

        def generate(self, prompt, w, h):
            buf = io.BytesIO()
            Image.new("RGB", (96, 144), (30, 160, 90)).save(buf, "PNG")
            return buf.getvalue()

    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [FakeImages()])
    r = a.post("/generate", json={"brand": "acme", "n_variants": 1, "platforms": ["meta"], "want_images": True})
    assert r.status_code == 200, r.text
    v = r.json()["variants"][0]["ad_copy"]["extra"]
    assert v.get("image_source") == "i1", v.get("image_error")          # the public alias of openai
    assert v["ai_generated"] is True
    data = gallery.load_image(v["image_id"])
    assert provenance.digital_source_type(data).endswith("compositeSynthetic")


# ----------------------------------------------------------------------------- review regressions
def test_radar_never_exposes_the_ad_library_token(app_env, monkeypatch):
    """Meta returns ad_snapshot_url with the caller's access_token in the query string;
    the token must never be stored or sent to the studio."""
    import httpx

    _, a, _, _ = app_env
    secret = "EAAB-secret-token-123"
    monkeypatch.setenv("ADPILOT_META_AD_LIBRARY_TOKEN", secret)
    seen = {}

    class R:
        status_code = 200

        def json(self):
            return {"data": [{"id": "123456", "page_id": "42", "page_name": "Rival",
                              "ad_creative_link_titles": ["Save 30% today"], "ad_creative_bodies": ["Big sale"],
                              "ad_snapshot_url": "https://www.facebook.com/ads/archive/render_ad/"
                                                 f"?id=123456&access_token={secret}"}]}

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.update(url=url, params=params, headers=headers)
        return R()

    monkeypatch.setattr(httpx, "get", fake_get)
    a.put("/memory/acme", json={"competitors": [{"name": "Rival", "page_id": "42"}]})
    r = a.post("/radar/acme/scan", json={"countries": ["DE"], "include_sites": False})
    assert r.status_code == 200, r.text
    assert secret not in r.text and secret not in str(seen["params"]) and secret in seen["headers"]["Authorization"]
    got = a.get("/radar/acme")
    assert secret not in got.text
    ad = got.json()["scan"]["ads"][0]
    assert ad["snapshot_url"] == "https://www.facebook.com/ads/library/?id=123456"
    from adpilot.radar import service

    assert secret not in str(service.last_scan(_account_of(a), "acme"))


def test_radar_redacts_tokens_in_previously_stored_scans(app_env):
    _, a, _, _ = app_env
    from adpilot.radar import service
    from adpilot.store import get_store

    aid = _account_of(a)
    get_store().put_record(service.SCANS, "acme", {"brand": "acme", "clusters": [], "ads": [
        {"id": "9", "snapshot_url": "https://www.facebook.com/ads/archive/render_ad/?id=9&access_token=OLDTOKEN"}]},
        aid)
    got = a.get("/radar/acme")
    assert got.status_code == 200 and "OLDTOKEN" not in got.text


def test_expand_does_not_relabel_the_price_currency(app_env):
    """A EUR price must not be shown as 19,99 lei / zł / Kč: no FX conversion is done."""
    _, a, _, _ = app_env
    r = a.post("/expand/acme", json={"markets": ["RO", "DE"], "price": 19.99,
                                     "base": {"headline": "Run further", "primary_text": "Light shoes."}})
    assert r.status_code == 200, r.text
    ro, de = r.json()["variants"]
    assert ro["price_text"].replace("\xa0", " ") == "19,99 €" and ro["price_currency"] == "EUR"
    assert any(i["id"] == "expand.price_currency" for i in ro["issues"])
    assert de["price_text"].replace("\xa0", " ") == "19,99 €"
    assert not any(i["id"] == "expand.price_currency" for i in de["issues"])
    r = a.post("/expand/acme", json={"markets": ["RO"], "price": 99, "price_currency": "RON",
                                     "base": {"headline": "x"}})
    assert r.status_code == 200 and r.json()["variants"][0]["price_text"].replace("\xa0", " ") == "99,00 lei"
    assert a.post("/expand/acme", json={"markets": ["RO"], "price": 1, "price_currency": "XYZ",
                                        "base": {"headline": "x"}}).status_code == 422


def _account_of(client) -> str:
    """The account id behind ``client`` (read back from its stored brand memory)."""
    from adpilot import brand_memory as bm
    from adpilot.store import get_store

    assert client.put("/memory/acme", json={"voice": "x"}).status_code == 200
    return next(r["accountId"] for r in get_store().list_all_records(bm.COLL) if r.get("brand") == "acme")


def test_memory_rejects_non_finite_pattern_lift(app_env):
    """NaN/Infinity parse as JSON in Python; stored, they made every later read a 500."""
    _, a, _, _ = app_env
    for bad in ("NaN", "Infinity", "-1"):
        r = a.put("/memory/acme", content='{"winning_patterns": [{"value": "x", "lift": %s}]}' % bad,
                  headers={"content-type": "application/json"})
        assert r.status_code == 422, (bad, r.status_code)
    assert a.get("/memory/acme").status_code == 200


def test_performance_learning_survives_extreme_metrics(app_env):
    _, a, _, _ = app_env
    v_low = {"ad_copy": {"headline": "Plain words here", "extra": {"angle": "story"}}}
    v_hi = {"ad_copy": {"headline": "Save 30%?", "extra": {"angle": "offer"}}}
    r = a.post("/memory/acme/performance", json={"variant": v_low, "metrics": {"impressions": 10 ** 30, "clicks": 1}})
    assert r.status_code == 200, r.text
    r = a.post("/memory/acme/performance", json={"variant": v_hi, "metrics": {"impressions": 1000, "clicks": 900}})
    assert r.status_code == 200, r.text
    assert any(p["value"] == "offer" for p in r.json()["winning_patterns"])
    assert a.get("/memory/acme").status_code == 200


def test_brand_memory_reaches_the_llm_in_generate_and_autopilot(app_env):
    """Not just wrapped: the memory text is in the system prompt the LLM receives."""
    _, a, _, fake = app_env
    assert a.put("/memory/acme", json={"voice": "Warm and direct.", "banned_words": ["cheap"]}).status_code == 200
    fake.calls.clear()
    a.post("/generate", json={"brand": "acme", "n_variants": 1, "want_images": False})
    assert fake.calls and all(c["system"].startswith("BRAND MEMORY") for c in fake.calls)
    fake.calls.clear()
    r = a.post("/autopilot/launch", json={"brand": "acme", "platforms": ["meta"], "n_variants": 1,
                                          "want_images": False})
    assert r.status_code == 200, r.text
    assert fake.calls and all("Warm and direct." in c["system"] for c in fake.calls)


def test_expand_beat_and_autopilot_outputs_carry_ai_provenance(app_env, monkeypatch):
    """EU AI Act Art. 50(2): every generated text the API returns has a machine-readable record."""
    _, a, _, _ = app_env
    r = a.post("/expand/acme", json={"markets": ["DE"], "base": {"headline": "Run further"}})
    v = r.json()["variants"][0]
    assert v["source"] == "llm" and v["provenance"]["ai_generated"] is True
    assert v["provenance"]["digitalSourceType"] == "trainedAlgorithmicMedia" and v["provenance"]["content"] == "text"
    from adpilot.radar import ad_library as al

    a.put("/memory/acme", json={"competitors": [{"name": "Rival", "page_id": "42"}]})
    monkeypatch.setattr(al, "configured", lambda: True)
    monkeypatch.setattr(al, "search", lambda **kw: {"after": None, "ads": [al._norm({
        "id": "777", "page_id": "42", "page_name": "Rival", "ad_creative_link_titles": ["Save 30%"]})]})
    assert a.post("/radar/acme/scan", json={"countries": ["DE"], "include_sites": False}).status_code == 200
    beat = a.post("/radar/acme/beat", json={"ad_id": "777"}).json()
    assert beat["provenance"]["ai_generated"] is True and beat["counter"]["provenance"] == beat["provenance"]
    launch = a.post("/autopilot/launch", json={"brand": "acme", "platforms": ["meta"], "n_variants": 1,
                                               "want_images": False})
    assert launch.status_code == 200, launch.text
    for c in launch.json()["campaigns"]:
        # the fake LLM refuses the copy task, so the copy is the offline template: recorded, not claimed as AI
        assert c["provenance"]["generator"] == "AdPilot" and c["provenance"]["text"]["ai_generated"] is False
        assert c["provenance"]["media"]["ai_generated"] is False


def test_heuristic_counter_concept_is_not_claimed_as_ai(app_env, monkeypatch):
    from adpilot.radar import angles
    from adpilot.shield import provenance

    c = angles.counter_concept({"angle": "offer"}, brand_name="Acme", router=None)
    assert c["source"] == "heuristic"
    assert provenance.record("text", ai_generated=c["source"] == "llm")["ai_generated"] is False
