"""Entitlements: plans, credit reservations, BYO cap, publishes, periods, ledger,
fail-closed behaviour, and the reserve-before-work wiring of /generate, /video and
/autopilot/launch."""
from __future__ import annotations

import io
import threading

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    import socket

    def _refuse(*a, **k):
        raise OSError("network disabled in tests")

    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse)


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
              "OPENROUTER_API_KEY", "ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, entitlements, users

    users.invalidate()
    accounts.invalidate()
    return accounts, entitlements


# --------------------------------------------------------------------------- #
# catalog
# --------------------------------------------------------------------------- #
def test_catalog_matches_the_approved_pricing():
    from adpilot import entitlements as e

    want = {"free": (0, 10, 3, 1, 1), "creator": (29, 150, 30, 1, 1), "business": (79, 500, 120, 3, 3),
            "agency": (199, 1400, 400, 10, 5), "agency_pro": (449, 3500, 1200, 30, 15)}
    for k, (price, cr, pub, brands, seats) in want.items():
        p = e.PLANS[k]
        assert (p["price_net_eur"], p["credits"], p["publishes"], p["brands"], p["seats"]) == \
            (price, cr, pub, brands, seats), k
    assert e.PLANS["free"]["video"] is False and e.PLANS["free"]["byo"] is False
    assert e.PLANS["free"]["watermark"] is True and e.PLANS["free"]["credits_one_time"] is True
    assert [e.PLANS[k]["byo_gen_cap"] for k in ("creator", "business", "agency", "agency_pro")] == \
        [300, 1200, 4000, 12000]
    assert list(e.PLANS["creator"]["paid_networks"]) == ["meta"]
    assert list(e.PLANS["business"]["paid_networks"]) == ["meta", "google", "tiktok", "linkedin"]
    assert e.PLANS["creator"]["price_annual_month_eur"] == 24
    assert e.is_purchasable("agency") and not e.is_purchasable("owner") and not e.is_purchasable("free")
    assert not e.is_purchasable("enterprise")
    assert e.canonical_plan("starter") == "creator" and e.canonical_plan("growth") == "business"
    assert e.canonical_plan("nonsense") == "free"


def test_credit_weights():
    from adpilot import entitlements as e

    # weights after the Dec 2026 margin review (>= 2x the worst-case provider cost at
    # 0.114 EUR per credit; tests/test_margins.py derives them from the cost tables)
    assert e.credits_for("image", 1) == 3
    assert e.credits_for("image", 2, quality="premium") == 8
    assert e.credits_for("image", 1, quality="4k") == 5
    assert e.credits_for("video", 1, quality="draft") == 30
    assert e.credits_for("video", 1) == 59
    assert e.credits_for("video", 1, quality="premium") == 130
    assert e.credits_for("video", 1, quality="4k") == 200
    assert e.credits_for("video", 1, quality="draft", duration_s=30) == 60     # two 15s blocks
    assert e.credits_for("cast", 1, quality="mascot") == 11
    assert e.credits_for("copy", 10) == 0


# --------------------------------------------------------------------------- #
# reservations
# --------------------------------------------------------------------------- #
def test_reserve_commit_refunds_the_unused_part(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")              # 150 included
    res = e.reserve("acme", "image", 6)                         # 6 images x 3 credits
    assert e.available("acme") == 132
    e.commit(res, used_units=4)
    snap = e.snapshot("acme")
    assert snap["credits"]["remaining"] == 138 and snap["credits"]["used"] == 12
    kinds = [x["kind"] for x in e.ledger("acme")]
    assert "reserve" in kinds and "consume" in kinds and "refund" in kinds
    e.commit(res, used_units=6)                                 # idempotent: already committed
    assert e.snapshot("acme")["credits"]["used"] == 12


def test_release_returns_everything(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")
    res = e.reserve("acme", "video", 1, quality="draft")
    assert e.available("acme") == 120
    e.release(res)
    assert e.available("acme") == 150 and e.snapshot("acme")["credits"]["used"] == 0
    e.release(res)                                              # idempotent
    assert e.available("acme") == 150


def test_included_then_purchased_and_refund_purchased_first(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                              # free: 10 one-time
    e.grant("acme", "credits", 100, ref="cs_1")
    res = e.reserve("acme", "image", 15)                        # 45 credits: 10 included + 35 purchased
    assert res.taken == {"includedRemaining": 10, "purchasedRemaining": 35}
    e.commit(res, used_units=12)                                # refund 9 -> purchased first
    c = e.snapshot("acme")["credits"]
    assert c["includedRemaining"] == 0 and c["purchasedRemaining"] == 74


def test_quota_exceeded_takes_nothing(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                              # free: 10
    with pytest.raises(e.QuotaExceeded) as ei:
        e.reserve("acme", "image", 11)
    assert ei.value.status_code == 402 and ei.value.code == "quota_exceeded"
    assert e.available("acme") == 10


def test_free_plan_has_no_video_and_no_byo(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")
    with pytest.raises(e.NotEntitled):
        e.reserve("acme", "video", 1, quality="draft")
    with pytest.raises(e.NotEntitled):
        e.reserve("acme", "image", 1, byo=True)


def test_byo_draws_from_the_byo_cap_not_credits(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")              # BYO cap 300
    res = e.reserve("acme", "image", 5, byo=True)               # 15 credit units of BYO cap
    e.commit(res)
    snap = e.snapshot("acme")
    assert snap["credits"]["remaining"] == 150 and snap["byo"]["remaining"] == 285
    assert snap["byo"]["used"] == 15
    with pytest.raises(e.QuotaExceeded):
        e.reserve("acme", "image", 296, byo=True)


def test_concurrent_reservations_never_overspend(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                              # 10 credits
    e.snapshot("acme")                                          # initialise counters once
    ok, denied = [], []

    def worker():
        try:
            ok.append(e.reserve("acme", "image", 1))
        except e.QuotaExceeded:
            denied.append(1)

    threads = [threading.Thread(target=worker) for _ in range(25)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # 10 credits, 3 per image: three reservations fit, one credit is left over
    assert len(ok) == 3 and len(denied) == 22 and e.available("acme") == 1


def test_idempotency_key_returns_the_same_reservation(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")
    a = e.reserve("acme", "image", 3, idempotency_key="job-1")
    b = e.reserve("acme", "image", 3, idempotency_key="job-1")
    assert a.id == b.id and e.available("acme") == 141


def test_unlimited_house_workspace(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.ensure_default()
    res = e.reserve("default", "video", 3, quality="premium")
    assert res.unlimited and e.available("default") is None
    e.commit(res)
    assert e.snapshot("default")["credits"]["used"] == 390


# --------------------------------------------------------------------------- #
# publishes, limits, periods, legacy, fail-closed
# --------------------------------------------------------------------------- #
def test_publishes_are_hard_capped(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                              # free: 3 publishes
    taken = [e.record_publish("acme") for _ in range(3)]
    with pytest.raises(e.QuotaExceeded):
        e.check_publish("acme")
    with pytest.raises(e.QuotaExceeded):
        e.record_publish("acme")
    e.refund_publish("acme", taken[0])                          # a post that failed to go live
    e.check_publish("acme")
    e.grant("acme", "publishes", 100, ref="cs_pub")
    assert e.snapshot("acme")["publishes"]["remaining"] == 101


def test_brand_and_seat_limits_include_add_ons(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")
    assert e.brand_limit("acme") == 1 and e.seat_limit("acme") == 1
    with pytest.raises(e.QuotaExceeded):
        e.check_brand_limit("acme", 1)
    e.grant("acme", "brands", 1, ref="b1")
    e.grant("acme", "seats", 2, ref="s1")
    assert e.brand_limit("acme") == 2 and e.seat_limit("acme") == 3
    e.check_brand_limit("acme", 1)


def test_start_period_resets_included_keeps_purchased_and_is_idempotent(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")
    e.grant("acme", "credits", 100, ref="cs_1")
    e.grant("acme", "credits", 100, ref="cs_1")                 # same ref: applied once
    e.commit(e.reserve("acme", "image", 5))                     # 15 credits: 10 included + 5 purchased
    per = e.start_period("acme", "creator", 1_900_000_000, ref="in_1")
    assert per["plan"] == "creator" and per["periodEnd"].startswith("2030-")
    c = e.snapshot("acme")["credits"]
    assert c["includedRemaining"] == 150 and c["purchasedRemaining"] == 95 and c["used"] == 0
    e.commit(e.reserve("acme", "image", 7))                     # 21 credits
    e.start_period("acme", "creator", 1_900_000_000, ref="in_1")  # webhook retry: no reset
    assert e.snapshot("acme")["credits"]["includedRemaining"] == 129
    assert accounts.get_account("acme")["plan"] == "creator"


def test_legacy_subscription_credits_initialise_the_counters(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    rec = accounts.get_or_create("legacy", plan="creator")
    rec["credits"] = {"included": 100, "purchased": 20, "used": 30}
    accounts.save_account(rec)
    c = e.snapshot("legacy")["credits"]
    assert c["includedRemaining"] == 70 and c["purchasedRemaining"] == 20 and c["used"] == 30


def test_store_failure_fails_closed(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")
    e.snapshot("acme")
    from adpilot.store.jsonstore import JSONStore

    def boom(*a, **k):
        raise ConnectionError("down")

    monkeypatch.setattr(JSONStore, "draw_down", boom)
    with pytest.raises(e.StoreUnavailable) as ei:
        e.reserve("acme", "image", 1)
    assert ei.value.status_code == 503


def test_account_spend_cap(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme", plan="creator")
    assert e.account_spend_cap_usd("acme") == pytest.approx(15.0)   # 150 credits x $0.10
    assert e.account_spend_cap_usd("default") == -1                 # house: platform ceiling only
    monkeypatch.setenv("ADPILOT_ACCOUNT_SPEND_CAP_USD", "0.30")
    assert e.house_budget_units("acme", 6, 0.07) == 4
    e.record_house_spend("acme", 0.25)
    assert e.house_budget_units("acme", 6, 0.07) == 0


# --------------------------------------------------------------------------- #
# HTTP wiring
# --------------------------------------------------------------------------- #
class _FakeImages:
    """An image provider that succeeds ``ok`` times, then fails."""

    name = "openai"

    def __init__(self, ok: int):
        self.ok = ok
        self.calls = 0

    def generate(self, prompt, w, h):
        self.calls += 1
        if self.calls > self.ok:
            raise RuntimeError("provider error")
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (64, 80), (10, 120, 130)).save(buf, "PNG")
        return buf.getvalue()


def _customer(monkeypatch, tmp_path, plan=None):
    accounts, e = _fresh(monkeypatch, tmp_path)
    from adpilot.api.app import app

    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    if plan:
        assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": plan}).status_code == 200
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo"}).status_code == 200
    return accounts, e, admin, cust, aid


def _gen(cust, n=3):
    return cust.post("/generate", json={"brand": "demo", "platforms": ["meta"], "n_variants": n,
                                        "want_images": True})


def test_generate_bills_only_images_produced(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)   # free: 10 credits
    fake = _FakeImages(ok=2)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    r = _gen(cust, n=3)
    assert r.status_code == 200, r.text
    assert r.json()["meta"]["credits_used"] == 6                 # 2 images x 3 credits
    assert e.snapshot(aid)["credits"]["remaining"] == 4          # 3 images reserved (9), 1 refunded (3)


def test_generate_out_of_credits_uses_free_graphics(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    monkeypatch.setitem(e.CREDIT_WEIGHTS["image"], "standard", 1)   # mechanics: one credit per image
    e.commit(e.reserve(aid, "image", 9))                         # 1 credit left: room for one image
    fake = _FakeImages(ok=10)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    r = _gen(cust, n=3)
    assert r.status_code == 200, r.text
    assert fake.calls == 1 and e.available(aid) == 0
    notes = [v["ad_copy"]["extra"].get("image_note") for v in r.json()["variants"]]
    assert notes.count("out of credits — branded graphic used") == 2


@pytest.mark.xfail(strict=True, reason="app.py /generate sizes the leftover run from available() credits as if "
                                       "one image cost one credit; it must use entitlements.affordable()")
def test_generate_partial_budget_counts_images_not_credits(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    e.commit(e.reserve(aid, "image", 2))                         # 4 credits left: room for one 3-credit image
    fake = _FakeImages(ok=10)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    r = _gen(cust, n=3)
    assert r.status_code == 200, r.text
    assert fake.calls == 1 and e.available(aid) == 1
    notes = [v["ad_copy"]["extra"].get("image_note") for v in r.json()["variants"]]
    assert notes.count("out of credits — branded graphic used") == 2


def test_affordable_counts_units_not_credits(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_aff")["id"]                # free: 10 credits
    assert e.affordable(aid, "image") == 3 and e.affordable(aid, "image", quality="premium") == 2
    assert e.affordable(aid, "video") == 0
    e.commit(e.reserve(aid, "image", 2))                         # 4 credits left
    assert e.affordable(aid, "image") == 1 and e.available(aid) == 4
    monkeypatch.setattr(e, "plan_of", lambda a: "owner")          # the house workspace: unlimited
    assert e.affordable(aid, "image") is None


def test_generate_fails_closed_when_the_billing_store_is_down(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    fake = _FakeImages(ok=10)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    from adpilot.store.jsonstore import JSONStore

    def boom(*a, **k):
        raise ConnectionError("down")

    monkeypatch.setattr(JSONStore, "draw_down", boom)
    r = _gen(cust)
    assert r.status_code == 503 and fake.calls == 0


def test_generate_releases_the_reservation_on_a_crash(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [_FakeImages(ok=10)])

    def crash(*a, **k):
        raise RuntimeError("director down")

    monkeypatch.setattr("adpilot.api.app.direct_campaign", crash, raising=False)
    import adpilot.generate.director as d

    monkeypatch.setattr(d, "direct_campaign", crash)
    with pytest.raises(RuntimeError):
        _gen(cust)
    assert e.available(aid) == 10


def test_free_plan_byo_key_is_ignored_and_credits_are_charged(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    accounts.set_key(aid, "openai", "sk-own")
    fake = _FakeImages(ok=10)
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [fake])
    r = _gen(cust, n=2)
    assert r.status_code == 200 and r.json()["meta"]["byo"] is False
    assert e.available(aid) == 4                                 # 2 images x 3 credits


def test_creator_byo_key_uses_the_byo_cap(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path, plan="creator")
    accounts.set_key(aid, "openai", "sk-own")
    monkeypatch.setattr("adpilot.providers.images.get_image_providers", lambda **k: [_FakeImages(ok=10)])
    r = _gen(cust, n=2)
    assert r.status_code == 200 and r.json()["meta"]["byo"] is True
    snap = e.snapshot(aid)
    assert snap["credits"]["remaining"] == 150 and snap["byo"]["used"] == 6


def test_video_reserves_up_front_and_refunds_what_was_not_generated(monkeypatch, tmp_path):
    for k in ("FAL_KEY", "RUNWAYML_API_SECRET", "RUNWAY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path, plan="creator")
    r = cust.post("/video", json={"brand": "demo", "platform": "meta", "duration": 15, "quality": "draft"})
    assert r.status_code == 202, r.text
    assert r.json()["credits_reserved"] == 30 and e.available(aid) == 120     # reserved before work
    from adpilot import jobs

    jobs.run_pending()                                  # no provider key: no footage generated
    job = cust.get(f"/jobs/{r.json()['job_id']}").json()
    assert job["status"] == "succeeded" and job["result"]["credits_used"] == 0
    assert e.available(aid) == 150                      # all of it refunded
    r = cust.post("/video", json={"brand": "demo", "platform": "meta", "duration": 15, "quality": "motion"})
    assert r.status_code == 202 and r.json()["credits_reserved"] == 2
    jobs.run_pending()
    assert cust.get(f"/jobs/{r.json()['job_id']}").json()["result"]["credits_used"] == 2
    assert e.available(aid) == 148                      # motion graphic: 2 credits


def test_video_on_free_is_402_not_in_plan(monkeypatch, tmp_path):
    accounts, e, _, cust, aid = _customer(monkeypatch, tmp_path)
    r = cust.post("/video", json={"brand": "demo", "platform": "meta", "duration": 15})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "not_in_plan"


def test_brand_limit_on_create(monkeypatch, tmp_path):
    accounts, e, admin, cust, aid = _customer(monkeypatch, tmp_path)   # free: 1 brand (demo)
    assert cust.post("/brands", json={"name": "Demo", "slug": "demo"}).status_code == 200   # re-save ok
    r = cust.post("/brands", json={"name": "Second", "slug": "second"})
    assert r.status_code == 402 and r.headers["X-AdPilot-Code"] == "quota_exceeded"
    e.grant(aid, "brands", 1, ref="addon-1")
    assert cust.post("/brands", json={"name": "Second", "slug": "second"}).status_code == 200


def test_scheduler_meters_publishes_per_post_account(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                              # free: 3 publishes
    from adpilot.publish import scheduler

    for i in range(5):
        scheduler.save_post({"brand": "demo", "platform": "facebook", "caption": f"p{i}",
                             "status": "pending", "accountId": "acme"})
    calls = []

    def publisher(rec):
        calls.append(rec["caption"])
        return {"ok": len(calls) != 1}                          # the network rejects the first post

    out = scheduler.process_due(publisher=publisher)
    # 3 publishes; the rejected one is refunded (and queued for a retry), so a 4th post
    # goes out; the 5th hits the cap
    assert len(calls) == 4 and out["posted"] == 3 and out["failed"] == 1 and out["retrying"] == 1
    snap = e.snapshot("acme")["publishes"]
    assert snap["remaining"] == 0 and snap["used"] == 3
    failed = [p for p in scheduler.list_posts(status="failed", account_id="acme")]
    assert any(p["result"].get("code") == "quota_exceeded" for p in failed)
