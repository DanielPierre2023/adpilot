"""EU AI Act Art. 50(2): every output a generative model makes is marked machine-readably,
and Art. 50(4): the visible "AI-generated" caption label is the publisher's choice.

* the raw AI background of ``/studio/background`` and of ``/generate`` carries the IPTC
  digital source type in XMP (it is retrievable by URL on its own);
* generated video clips and every rendered spot with a generated element are marked in
  the MP4 (``video/pipeline.py``); a spot with nothing generated is not;
* generated copy has no file, so each variant carries a ``provenance`` record that the
  studio, ``/history``, the REST API, MCP and the exports pass on;
* the per-brand caption label (``shield/ai_label.py``) is off by default and never
  changes a caption while it is off.

No provider is called: image engines are fakes and video providers are mocked."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from tests.test_studio_routes import _Prov, _png, two  # noqa: F401  (fixture)
from tests.test_video_pipeline import _create, _drain, _job, env  # noqa: F401  (fixture)


# --------------------------------------------------------------------------- #
# provenance records
# --------------------------------------------------------------------------- #
def test_variant_record_describes_copy_and_picture_separately():
    from adpilot.shield import provenance as pv

    r = pv.variant_record(text_ai=True, image_ai=False, created="2026-12-12T10:00:00Z")
    assert r["ai_generated"] is True and r["digitalSourceType"] == "trainedAlgorithmicMedia"
    assert r["digitalSourceTypeUri"] == pv.IPTC_DST + "trainedAlgorithmicMedia"
    assert r["generator"] == "AdPilot" and r["created"] == "2026-12-12T10:00:00Z" and r["content"] == "creative"
    assert r["text"]["ai_generated"] is True and r["media"]["ai_generated"] is False
    assert r["media"]["digitalSourceType"] is None and "embedded" not in r["media"]
    pic = pv.variant_record(text_ai=False, image_ai=True)
    assert pic["ai_generated"] is True and pic["digitalSourceType"] == "compositeSynthetic"
    assert pic["media"]["embedded"] == "IPTC XMP"
    none = pv.variant_record(text_ai=False, image_ai=False)
    assert none["ai_generated"] is False and none["digitalSourceType"] is None
    with pytest.raises(ValueError):
        pv.record("text", source="madeUp")


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #
def test_studio_background_is_stored_marked_and_says_so(two, monkeypatch):
    """Regression: the raw AI background was saved to the gallery unmarked."""
    _, acme, _, _ = two
    import adpilot.providers.images as images
    from adpilot.shield.provenance import digital_source_type

    monkeypatch.setattr(images, "get_image_providers", lambda *a, **k: [_Prov(_png())])
    r = acme.post("/studio/background", json={"brand": "acme-shop", "prompt": "a beach"})
    assert r.status_code == 200, r.text
    body = r.json()
    raw = acme.get(body["url"]).content
    assert digital_source_type(raw) == "trainedAlgorithmicMedia"
    Image.open(io.BytesIO(raw)).verify()
    assert body["provenance"]["ai_generated"] is True and body["provenance"]["embedded"] == "IPTC XMP"


class _FakeImages:
    name = "openai"

    def candidate_sizes(self):
        return [(1024, 1024), (1024, 1536), (1536, 1024)]

    def generate(self, prompt, w, h, quality="medium"):
        buf = io.BytesIO()
        Image.new("RGB", (w // 8, h // 8), (30, 110, 140)).save(buf, "PNG")
        return buf.getvalue()


@pytest.fixture()
def gen(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from fastapi.testclient import TestClient

    from adpilot.api.app import app

    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"}).status_code == 200
    return cust


def test_generated_campaign_marks_the_background_and_records_provenance(gen, monkeypatch):
    from adpilot.shield.provenance import digital_source_type

    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [_FakeImages()])
    r = gen.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    assert r.status_code == 200, r.text
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    # the raw provider picture, re-encoded and stored on its own, is marked too
    assert digital_source_type(gen.get(f"/gallery/{ex['background_id']}").content) == "trainedAlgorithmicMedia"
    assert digital_source_type(gen.get(ex["image_url"]).content) == "compositeSynthetic"
    prov = ex["provenance"]
    assert prov["media"]["ai_generated"] is True
    assert prov["text"]["ai_generated"] is (ex["source"] == "llm")        # offline copy here: not generated
    assert prov["ai_generated"] is True
    # the saved campaign carries the summary record (REST/MCP list_creatives read /history)
    h = gen.get("/history", params={"brand": "demo"}).json()["campaigns"][0]
    assert h["provenance"]["ai_generated"] is True and h["provenance"]["media"]["ai_generated"] is True


def test_a_campaign_with_nothing_generated_is_not_claimed_as_ai(gen, monkeypatch):
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [])
    r = gen.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": 1})
    assert r.status_code == 200, r.text
    ex = r.json()["variants"][0]["ad_copy"]["extra"]
    assert ex["source"] == "offline" and ex["image_source"] == "branded"
    assert ex["provenance"]["ai_generated"] is False and ex["provenance"]["digitalSourceType"] is None


def test_history_reads_older_campaigns_without_a_record():
    from types import SimpleNamespace as NS

    from adpilot.api.app import _campaign_provenance

    old = NS(created_at=None, variants=[NS(ad_copy=NS(extra={"source": "llm", "image_source": "branded"}))])
    p = _campaign_provenance(old)
    assert p["text"]["ai_generated"] is True and p["media"]["ai_generated"] is False
    pic = NS(created_at=None, variants=[NS(ad_copy=NS(extra={"source": "offline", "image_source": "openai"}))])
    assert _campaign_provenance(pic)["media"]["ai_generated"] is True


# --------------------------------------------------------------------------- #
# video
# --------------------------------------------------------------------------- #
def test_mp4_marking_keeps_the_file_playable(tmp_path):
    from tests.test_video_pipeline import _clip

    from adpilot.shield.provenance import digital_source_type
    from adpilot.video import pipeline
    from adpilot.video.assemble import probe_duration

    marked = pipeline._mark(_clip())
    assert digital_source_type(marked) == "compositeSynthetic"
    f = tmp_path / "m.mp4"
    f.write_bytes(marked)
    assert probe_duration(str(f)) > 7                         # mdat never moved
    assert pipeline._mark(b"not media") == b"not media"        # unknown bytes are left alone


def test_provenance_record_lists_what_was_generated():
    from adpilot.video import pipeline

    rec = pipeline._provenance_record({"voice", "footage"})
    assert rec["ai_generated"] is True and rec["ai_elements"] == ["footage", "voice"]
    assert rec["embedded"] == "IPTC XMP" and rec["content"] == "video"
    assert pipeline._provenance_record(set())["ai_generated"] is False


def test_video_clips_and_the_finished_spot_are_marked(env):
    """Regression: nothing in adpilot/video called the MP4 marking."""
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    out = _create(env)
    _drain(env)
    job = _job(env, out["job_id"])
    assert job["status"] == "succeeded", job
    res = job["result"]
    spot = env["cust"].get(res["video_url"]).content
    assert digital_source_type(spot) == "compositeSynthetic"
    assert res["provenance"]["ai_generated"] is True and "footage" in res["provenance"]["ai_elements"]
    if res.get("poster_url"):
        assert digital_source_type(env["cust"].get(res["poster_url"]).content) == "compositeSynthetic"
    # each generated clip is reachable on its own, so it is marked as made by a model
    doc = env["cust"].get(f"/videos/{out['video_doc_id']}").json()["doc"]
    clip = gallery.load_video(doc["scenes"][0]["clip_id"])
    assert digital_source_type(clip) == "trainedAlgorithmicMedia"
    # the script record says whether the storyboard text came from a model
    assert out["provenance"]["content"] == "text"


def test_a_motion_graphic_with_nothing_generated_is_not_marked(env, monkeypatch):
    """No AI footage, no generated still, no synthetic voice and a template script: the
    file is not claimed as AI-generated (marking must be accurate, not blanket)."""
    from adpilot.shield.provenance import digital_source_type

    monkeypatch.setattr("adpilot.video.pipeline._tts_file", lambda *a, **k: None)
    out = _create(env, quality="motion", duration=15)
    assert out["source"] == "offline"                       # no LLM key in the test env
    _drain(env)
    res = _job(env, out["job_id"])["result"]
    assert digital_source_type(env["cust"].get(res["video_url"]).content) is None
    assert res["provenance"]["ai_generated"] is False


def test_video_document_records_whether_the_script_was_generated():
    from types import SimpleNamespace as NS

    from adpilot.video.build import doc_from_spec

    brand = NS(slug="demo", name="Demo", tagline="t", url="https://demo.example", default_cta="Shop",
               default_landing_url=None, primary_color="#111111", accent_color="#22aa88")
    spec = {"storyboard": {"beats": [{"t_start": 0, "t_end": 3, "on_screen_text": "Hi"},
                                     {"t_start": 3, "t_end": 5, "on_screen_text": "Shop"}]}, "duration_s": 6}
    assert doc_from_spec({**spec, "source": "llm"}, brand, doc_id="v0123456789").script_ai is True
    assert doc_from_spec({**spec, "source": "offline"}, brand, doc_id="v0123456789").script_ai is False


# --------------------------------------------------------------------------- #
# the opt-in visible caption label (Art. 50(4))
# --------------------------------------------------------------------------- #
def test_ai_label_is_off_by_default_and_never_doubled():
    from types import SimpleNamespace as NS

    from adpilot.models import BrandProfile
    from adpilot.shield import ai_label

    b = BrandProfile(slug="x", name="X", url="https://x.example")
    assert b.ai_label is False and ai_label.apply("Buy now", b) == "Buy now"
    assert ai_label.apply("Buy now", None) == "Buy now"
    on = NS(ai_label=True, ai_label_text=None, languages=["de", "en"])
    assert ai_label.apply("Jetzt kaufen", on) == "Jetzt kaufen\n\nKI-generiert"
    assert ai_label.apply(ai_label.apply("Jetzt kaufen", on), on) == "Jetzt kaufen\n\nKI-generiert"
    assert ai_label.apply("", on) == "KI-generiert"
    assert ai_label.text_for(NS(ai_label=True, ai_label_text=None, languages=["pt"])) == "AI-generated"
    custom = NS(ai_label=True, ai_label_text="  #AI\x00 made\nwith care  ", languages=["en"])
    assert ai_label.text_for(custom) == "#AI made with care"
    assert len(ai_label.clean_text("x" * 200)) == ai_label.MAX_TEXT
    for lang in ("en", "ro", "el", "fr", "de"):
        assert ai_label.DEFAULT_TEXT[lang]


def test_adset_creative_on_an_ai_hero_is_marked(tmp_path, monkeypatch):
    """generate_adset (autopilot, CLI): a PNG rendered on an AI hero image carries the XMP."""
    import adpilot.generate as g
    from adpilot.models import AdRequest, BrandProfile, Objective, Platform
    from adpilot.shield import provenance as pv

    png = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(png, "PNG")

    class _R:
        def render(self, brand, fmt, *, out_path, hero_uri=None, **kw):
            open(out_path, "wb").write(png.getvalue())

    monkeypatch.setattr(g, "maybe_hero", lambda *a, **k: "data:image/png;base64,AAAA")
    from adpilot.config import Settings

    st = Settings()
    st.out_dir = str(tmp_path)
    brand = BrandProfile(slug="acme", name="Acme", url="https://acme.example")
    adset = g.generate_adset(brand, AdRequest(brand="acme", platforms=[Platform.meta], objective=Objective.traffic,
                                              n_variants=1, want_images=True), renderer=_R(), settings=st, llm=None)
    v = adset.variants[0]
    data = open(v.creatives[0].image_path, "rb").read()
    assert pv.digital_source_type(data) == "compositeSynthetic"
    rec = v.ad_copy.extra["provenance"]
    assert rec["media"]["ai_generated"] is True and rec["text"]["ai_generated"] is False   # offline copy
    # no AI hero: the file is left unmarked
    monkeypatch.setattr(g, "maybe_hero", lambda *a, **k: None)
    adset = g.generate_adset(brand, AdRequest(brand="acme", platforms=[Platform.meta], objective=Objective.traffic,
                                              n_variants=1, want_images=True), renderer=_R(), settings=st, llm=None)
    assert pv.digital_source_type(open(adset.variants[0].creatives[0].image_path, "rb").read()) is None
