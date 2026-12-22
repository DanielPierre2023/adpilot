"""Agent exchanges metered in credits: Standard = 1 credit per block of 5 exchanges,
Maxim = 1 credit per exchange (Business and up); each plan brings a house allowance
of Agent credits per period (3 / 3 / 9 / 27 / 81) that is used before paid credits,
is not carried over and comes back with the next period. A failed exchange is refunded."""
from __future__ import annotations

import threading

import pytest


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
    for k in ("ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, entitlements, users

    users.invalidate()
    accounts.invalidate()
    return accounts, entitlements


def _acct(accounts, name, plan):
    return accounts.get_or_create(name, plan=plan)["id"]


def test_house_allowance_follows_the_triple_ladder():
    from adpilot import entitlements as e

    want = {"free": 3, "creator": 3, "business": 9, "agency": 27, "agency_pro": 81, "enterprise": 81, "owner": -1}
    assert {k: e.PLAN_FEATURES[k]["agent_credits"] for k in want} == want
    assert e.AGENT_CREDITS == want
    assert {k: e.PLAN_FEATURES[k]["agent_maxim"] for k in e.PLANS} == {
        "free": False, "creator": False, "business": True, "agency": True, "agency_pro": True,
        "enterprise": True, "owner": True}
    assert e.EXCHANGES_PER_CREDIT == {"standard": 5, "maxim": 1}
    assert e.credits_for("chat", 1) == 1 and e.credits_for("chat", 1, quality="maxim") == 1


def test_first_standard_exchange_takes_one_house_credit_and_the_next_four_are_free(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_biz", "business")
    r = e.take_exchange(aid, "standard")
    assert r["charged"] is True and r["source"] == "house" and r["in_block"] == 1 and r["block_size"] == 5
    assert r["house_remaining"] == 8
    for n in range(2, 6):
        r = e.take_exchange(aid, "standard")
        assert (r["charged"], r["source"], r["in_block"], r["house_remaining"]) == (False, None, n, 8), n
    r = e.take_exchange(aid, "standard")
    assert r["charged"] is True and r["source"] == "house" and r["in_block"] == 1 and r["house_remaining"] == 7
    assert e.available(aid) == 500                      # the plan's credits are untouched


def test_house_credits_run_out_then_paid_credits_are_used(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_cre", "creator")      # 3 house credits, 150 included
    for _ in range(3 * 5):
        e.take_exchange(aid, "standard")
    assert e.snapshot(aid)["agent"]["house_remaining"] == 0
    r = e.take_exchange(aid, "standard")
    assert r["charged"] and r["source"] == "included" and r["house_remaining"] == 0
    assert e.available(aid) == 149
    kinds = [x["kind"] for x in e.ledger(aid)]
    assert "agent" in kinds


def test_free_plan_without_house_credits_left_raises_quota_exceeded(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_free", "free")        # 3 house credits, 10 one-time credits
    for _ in range(15):
        e.take_exchange(aid, "standard")
    r = e.take_exchange(aid, "standard")                # Free may spend its 10 credits too
    assert r["charged"] and r["source"] == "included"
    accounts2, e2 = accounts, e
    aid2 = _acct(accounts2, "acc_ag_free2", "free")
    e2.change_plan(aid2, "free")                        # nothing left: spend everything first
    for _ in range(15):
        e2.take_exchange(aid2, "standard")
    for _ in range(10):
        e2.take_exchange(aid2, "standard")              # 10 credits -> 2 blocks; 8 more free exchanges follow
    with pytest.raises(e2.QuotaExceeded):
        for _ in range(60):
            e2.take_exchange(aid2, "standard")
    snap = e2.snapshot(aid2)["agent"]
    assert snap["house_remaining"] == 0 and e2.available(aid2) == 0


def test_maxim_is_one_credit_each_and_needs_business(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    cre = _acct(accounts, "acc_ag_cre2", "creator")
    with pytest.raises(e.NotEntitled) as ei:
        e.take_exchange(cre, "maxim")
    assert ei.value.code == "agent_tier_not_in_plan"
    biz = _acct(accounts, "acc_ag_biz2", "business")
    r1 = e.take_exchange(biz, "maxim")
    r2 = e.take_exchange(biz, "maxim")
    assert r1["charged"] and r2["charged"] and r1["in_block"] == r2["in_block"] == 1 and r1["block_size"] == 1
    assert r2["house_remaining"] == 7
    # a Maxim exchange does not move the Standard block
    r = e.take_exchange(biz, "standard")
    assert r["charged"] and r["in_block"] == 1 and r["house_remaining"] == 6
    with pytest.raises(ValueError):
        e.take_exchange(biz, "turbo")


def test_byo_exchanges_cost_nothing_but_are_counted(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_byo", "creator")
    r = e.take_exchange(aid, "standard", byo=True)
    assert r == {"charged": False, "source": "byo", "in_block": 0, "block_size": 5, "house_remaining": 3,
                 "counted": True, "tier": "standard", "fields": {}}
    assert e.snapshot(aid)["agent"]["exchanges"] == 1 and e.snapshot(aid)["agent"]["credits"] == 0


def test_refund_exchange_undoes_the_charge_and_the_block_step(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_ref", "business")
    r = e.take_exchange(aid, "standard")
    e.refund_exchange(aid, r)
    a = e.snapshot(aid)["agent"]
    assert a["house_remaining"] == 9 and a["exchanges"] == 0 and a["credits"] == 0 and a["in_block"] == 0
    r = e.take_exchange(aid, "standard")                # charges again: the block starts afresh
    assert r["charged"] and r["in_block"] == 1
    r2 = e.take_exchange(aid, "standard")
    e.refund_exchange(aid, r2)                          # a free exchange: only the step goes back
    assert e.snapshot(aid)["agent"] == {**e.snapshot(aid)["agent"], "in_block": 1, "exchanges": 1, "credits": 1}
    # paid refunds give the credit back to the plan
    for _ in range(8 * 5 + 4):                          # blocks 2..9 use the 8 house credits left
        e.take_exchange(aid, "standard")
    paid = e.take_exchange(aid, "standard")             # block 10 opens on the plan's credits
    assert paid["source"] == "included" and e.available(aid) == 499
    e.refund_exchange(aid, paid)
    assert e.available(aid) == 500 and e.snapshot(aid)["credits"]["used"] == 0
    e.refund_exchange(aid, paid)                        # idempotent: a second refund is a no-op
    assert e.available(aid) == 500


def test_concurrent_exchanges_take_one_credit_per_block(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_race", "business")
    e.snapshot(aid)
    out = []

    def worker():
        out.append(e.take_exchange(aid, "standard"))

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(1 for r in out if r["charged"]) == 2
    assert sorted(r["in_block"] for r in out) == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    assert e.snapshot(aid)["agent"]["house_remaining"] == 7


def test_period_reset_restores_the_house_allowance_and_clears_the_block(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_per", "business")
    for _ in range(7):
        e.take_exchange(aid, "standard")
    assert e.snapshot(aid)["agent"]["house_remaining"] == 7
    e.start_period(aid, "business", None, ref="in_agent_1")
    a = e.snapshot(aid)["agent"]
    assert a == {"exchanges": 0, "credits": 0, "house_allowance": 9, "house_remaining": 9, "in_block": 0,
                 "block_size": 5, "tier_max": True}
    e.start_period(aid, "agency", None, ref="in_agent_2")            # an upgrade: the ladder follows
    assert e.snapshot(aid)["agent"]["house_remaining"] == 27
    for _ in range(6):
        e.take_exchange(aid, "standard")
    e.change_plan(aid, "free")                                        # down to Free keeps at most Free's allowance
    a = e.snapshot(aid)["agent"]
    assert a["house_allowance"] == 3 and a["house_remaining"] == 3 and a["tier_max"] is False


def test_owner_workspace_is_unlimited(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_owner", "owner")
    for _ in range(12):
        r = e.take_exchange(aid, "maxim")
    assert r["charged"] is False and r["source"] is None and r["house_remaining"] is None
    a = e.snapshot(aid)["agent"]
    assert a["house_allowance"] is None and a["exchanges"] == 12 and a["credits"] == 0


def test_usage_reports_the_agent_block(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_use", "creator")
    for _ in range(3):
        e.take_exchange(aid, "standard")
    a = e.snapshot(aid)["agent"]
    assert a == {"exchanges": 3, "credits": 1, "house_allowance": 3, "house_remaining": 2, "in_block": 3,
                 "block_size": 5, "tier_max": False}


def test_store_failure_fails_closed(monkeypatch, tmp_path):
    accounts, e = _fresh(monkeypatch, tmp_path)
    aid = _acct(accounts, "acc_ag_down", "business")
    e.snapshot(aid)

    class Down:
        def __getattr__(self, name):
            raise RuntimeError("store down")

    monkeypatch.setattr(e, "_store", lambda: Down())
    with pytest.raises(e.StoreUnavailable):
        e.take_exchange(aid, "standard")
