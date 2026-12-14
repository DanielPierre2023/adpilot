"""Trial cap: while the Stripe plan subscription is "trialing" the included allowance is
capped (150 credits / 30 publishes, no 4K tier) whatever the plan; the first paid
invoice lifts the cap and tops the counters up to the plan's full allowance."""
from __future__ import annotations

import pytest


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, entitlements, users
    from adpilot.payments import stripe_billing as sb

    users.invalidate()
    accounts.invalidate()
    return accounts, entitlements, sb


def _trialing(sb, aid, ends="2027-01-15T00:00:00+00:00"):
    sb._save_billing(aid, subscriptionStatus="trialing", trialEnd=ends)


def test_start_period_caps_a_trialing_subscription_and_snapshot_says_so(monkeypatch, tmp_path):
    accounts, e, sb = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_trial_1")["id"]
    _trialing(sb, aid)
    e.start_period(aid, "agency", None, ref="in_trial")
    snap = e.snapshot(aid)
    assert snap["plan"] == "agency"
    assert snap["credits"]["includedRemaining"] == 150 and snap["credits"]["allowance"] == 150
    assert snap["publishes"]["includedRemaining"] == 30 and snap["publishes"]["allowance"] == 30
    assert snap["trial"] == {"capped": True, "credits_cap": 150, "publishes_cap": 30,
                             "ends_at": "2027-01-15T00:00:00+00:00"}
    kinds = [x["kind"] for x in e.ledger(aid)]
    assert kinds.count("trial_cap") == 1
    # re-applying is idempotent (no second ledger line, counters unchanged)
    e.apply_trial_cap(aid)
    assert [x["kind"] for x in e.ledger(aid)].count("trial_cap") == 1
    assert e.snapshot(aid)["credits"]["includedRemaining"] == 150


def test_4k_is_refused_during_the_trial_with_a_neutral_message(monkeypatch, tmp_path):
    accounts, e, sb = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_trial_2")["id"]
    _trialing(sb, aid)
    e.start_period(aid, "agency_pro", None, ref="in_trial")
    for kind in ("image", "video"):
        with pytest.raises(e.NotEntitled) as ex:
            e.reserve(aid, kind, 1, quality="4k")
        assert ex.value.code == "trial_cap"
        msg = str(ex.value).lower()
        assert "4k" in msg and "first payment" in msg
        for vendor in ("openai", "google", "gemini", "anthropic", "wavespeed", "kling", "seedance", "runway", "veo",
                       "minimax", "heygen", "flux"):
            assert vendor not in msg
    # standard and premium work and draw from the capped allowance
    e.commit(e.reserve(aid, "image", 2, quality="premium"))        # 8 credits
    e.commit(e.reserve(aid, "video", 1, quality="standard"))       # 59 credits
    assert e.snapshot(aid)["credits"]["includedRemaining"] == 150 - 8 - 59
    assert e.affordable(aid, "image") == (150 - 67) // 3


def test_lifting_the_cap_tops_up_to_the_full_allowance_minus_what_was_used(monkeypatch, tmp_path):
    accounts, e, sb = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_trial_3")["id"]
    _trialing(sb, aid)
    e.start_period(aid, "business", None, ref="in_trial")
    e.commit(e.reserve(aid, "image", 10))                          # 30 credits used
    e.record_publish(aid, 4, ref="post:a:1")
    assert e.snapshot(aid)["credits"]["includedRemaining"] == 120
    assert e.snapshot(aid)["publishes"]["includedRemaining"] == 26
    sb._save_billing(aid, subscriptionStatus="active")
    e.lift_trial_cap(aid)
    snap = e.snapshot(aid)
    assert snap["trial"] == {"capped": False}
    assert snap["credits"]["includedRemaining"] == 500 - 30 and snap["credits"]["allowance"] == 500
    assert snap["publishes"]["includedRemaining"] == 120 - 4 and snap["publishes"]["allowance"] == 120
    assert [x["kind"] for x in e.ledger(aid)].count("trial_lift") == 1
    e.lift_trial_cap(aid)                                          # no-op when not capped
    assert [x["kind"] for x in e.ledger(aid)].count("trial_lift") == 1
    assert e.snapshot(aid)["credits"]["includedRemaining"] == 470
    e.commit(e.reserve(aid, "image", 1, quality="4k"))             # 4K opens with the first payment


def test_the_cap_never_raises_a_balance_and_purchased_credits_stay_untouched(monkeypatch, tmp_path):
    accounts, e, sb = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_trial_4")["id"]
    _trialing(sb, aid)
    e.start_period(aid, "creator", None, ref="in_trial")           # creator: 150 = the cap
    e.grant(aid, "credits", 100, ref="pack_1")
    e.commit(e.reserve(aid, "image", 40))                          # 120 of the 150 included
    e.apply_trial_cap(aid)
    c = e._counters(aid)
    assert c["includedRemaining"] == 30 and c["purchasedRemaining"] == 100
    # a plan switch mid-trial keeps the cap (business 500 -> still 150 - used)
    e.switch_plan(aid, "business", ref="sub_1")
    snap = e.snapshot(aid)
    assert snap["trial"]["capped"] is True and snap["credits"]["includedRemaining"] == 30
    assert snap["credits"]["purchasedRemaining"] == 100 and snap["credits"]["allowance"] == 150


def test_a_non_trialing_subscription_is_never_capped(monkeypatch, tmp_path):
    accounts, e, sb = _fresh(monkeypatch, tmp_path)
    aid = accounts.get_or_create("acc_trial_5")["id"]
    sb._save_billing(aid, subscriptionStatus="active")
    e.start_period(aid, "agency", None, ref="in_1")
    snap = e.snapshot(aid)
    assert snap["trial"] == {"capped": False} and snap["credits"]["includedRemaining"] == 1400
    e.commit(e.reserve(aid, "image", 1, quality="4k"))
