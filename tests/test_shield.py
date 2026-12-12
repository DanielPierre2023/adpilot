"""EU compliance shield: regulated-claims packs, AI provenance marking, platform AI flags."""
from __future__ import annotations

import io

import pytest

from adpilot.shield import flags, provenance, rules


# ----------------------------------------------------------------------------- rules
def test_market_aliases():
    assert rules.norm_market("el") == "GR" and rules.norm_market("uk") == "GB"
    assert rules.norm_market("de") == "DE" and rules.norm_market("zz") == ""


def test_detect_categories_no_false_positives():
    assert rules.detect_categories("A better vintage vinyl look for your living room") == []
    assert "alcohol" in rules.detect_categories("Our new craft beer")
    assert "finance" in rules.detect_categories("A personal loan in 24h")
    assert rules.detect_categories("plain", ["health"]) == ["health"]


def test_finance_pack_requires_apr_and_warning_in_german():
    r = rules.check("Kredit sofort! Personal loan at 7.9% interest", categories=["finance"], market="DE",
                    language="de")
    ids = {i["id"] for i in r["issues"]}
    assert "finance.rep_example" in ids and "finance.warning" in ids
    warn = next(d for d in r["disclaimers"] if d["id"] == "finance.warning")
    assert not warn["present"] and warn["text"]
    assert "finance.rep_example" not in {i["id"] for i in rules.check(
        "Personal loan with low rates", categories=["finance"], market="DE")["issues"]}   # no rate quoted
    fixed = rules.apply_disclaimers("Personal loan with low rates, APR 7.9% representative example",
                                    r["disclaimers"])
    again = rules.check(fixed, categories=["finance"], market="DE", language="de")
    assert "finance.warning" not in {i["id"] for i in again["issues"]}
    assert "finance.rep_example" not in {i["id"] for i in again["issues"]}


def test_alcohol_loi_evin_only_in_france():
    fr = rules.check("Notre nouveau vin rouge", categories=["alcohol"], market="FR", language="fr")
    assert any(d["id"] == "alcohol.fr_evin" for d in fr["disclaimers"])
    de = rules.check("Unser neuer Wein", categories=["alcohol"], market="DE", language="de")
    assert not any(d["id"] == "alcohol.fr_evin" for d in de["disclaimers"])


def test_gambling_blocked_in_italy_and_crypto_mica_statement():
    assert rules.check("Casino bonus", categories=["gambling"], market="IT")["blocked"] is True
    assert rules.check("Casino bonus", categories=["gambling"], market="MT")["blocked"] is False
    c = rules.check("Buy our token", categories=["crypto"], market="DE")
    assert any(d["id"] == "crypto.mica_statement" for d in c["disclaimers"])


def test_health_claims_flagged():
    r = rules.check("This tea cures anxiety and detoxes your body", categories=["health"], market="RO")
    ids = {i["id"] for i in r["issues"]}
    assert "health.cure" in ids


def test_apply_disclaimers_idempotent():
    d = [{"text": "Attention! Borrowing money costs money."}]
    once = rules.apply_disclaimers("Loan", d)
    assert rules.apply_disclaimers(once, d) == once


# ----------------------------------------------------------------------------- provenance
def _png():
    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 10, 10)).save(b, "PNG")
    return b.getvalue()


def _jpeg():
    from PIL import Image

    b = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 200, 10)).save(b, "JPEG")
    return b.getvalue()


@pytest.mark.parametrize("maker", [_png, _jpeg])
def test_mark_png_jpeg_roundtrip_and_replace(maker):
    from PIL import Image

    raw = maker()
    a = provenance.mark_bytes(raw, source="compositeSynthetic", sign=False)
    assert provenance.digital_source_type(a).endswith("compositeSynthetic")
    b = provenance.mark_bytes(a, source="trainedAlgorithmicMedia", sign=False)
    assert provenance.digital_source_type(b).endswith("trainedAlgorithmicMedia")
    assert b.count(b"DigitalSourceType") == a.count(b"DigitalSourceType")    # replaced, not stacked
    Image.open(io.BytesIO(b)).load()                                          # still a valid image


def test_mark_media_data_uri_and_unknown_bytes():
    import base64

    uri = "data:image/png;base64," + base64.b64encode(_png()).decode()
    out = provenance.mark_media(uri)
    assert isinstance(out, str) and out.startswith("data:image/png;base64,")
    assert provenance.digital_source_type(base64.b64decode(out.split(",", 1)[1]))
    assert provenance.mark_bytes(b"not an image", sign=False) == b"not an image"


def test_mark_mp4_box_appended_once():
    mp4 = (b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00\x00\x00\x08free")
    a = provenance.mark_bytes(mp4, sign=False)
    b = provenance.mark_bytes(a, sign=False)
    assert a.startswith(mp4) and b.count(b"DigitalSourceType") == 1
    assert provenance.digital_source_type(b)


def test_c2pa_status_reports_without_secrets(monkeypatch):
    monkeypatch.delenv("ADPILOT_C2PA_CERT_FILE", raising=False)
    st = provenance.c2pa_status()
    assert isinstance(st, dict) and "enabled" in st
    assert not st["enabled"]


# ----------------------------------------------------------------------------- flags
def test_platform_ai_flags():
    assert flags.ai_fields("tiktok") == {"post_info": {"is_aigc": True}}
    assert flags.ai_fields("youtube") == {"status": {"containsSyntheticMedia": True}}
    assert flags.ai_fields("instagram") == {"is_ai_generated": True}
    assert flags.ai_fields("tiktok", False) == {}
    assert flags.ai_fields("linkedin") == {}
    body = flags.merge({"post_info": {"title": "x"}}, flags.ai_fields("tiktok"))
    assert body == {"post_info": {"title": "x", "is_aigc": True}}


def test_post_payload_ai_flag_default_false():
    from adpilot.publish.base import PostPayload

    p = PostPayload(caption="hi")
    assert p.ai_generated is False
    p2 = PostPayload(caption="hi", ai_generated=True)
    out = flags.apply(p2, "tiktok")
    assert out == {"post_info": {"is_aigc": True}}
    assert p2.extra.get("ai_disclosure")


def test_german_compound_credit_words_detected():
    # regression: "Privatkredit" / "Ratenkredit" did not match \bkredit
    for word in ("Privatkredit", "Ratenkredit", "Autodarlehen"):
        assert "finance" in rules.detect_categories(f"Ihr {word} zu 7,9 %")
        r = rules.check(f"Ihr {word} heute", categories=["finance"], market="DE", language="de")
        assert any(d["id"] == "finance.warning" for d in r["disclaimers"])
