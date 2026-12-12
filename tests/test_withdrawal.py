"""The withdrawal function (/withdraw, Consumer Rights Directive Art. 11a): contracts of
the signed-in account, pro-rata refunds through (fake) Stripe with idempotency keys,
immediate cancellation, pack claw-back consistent with the refund webhook, the emailed
confirmation flow for statements made without signing in, and the refusals (another
account's contract, period over, double submit, unconfirmed link, forged link, rate
limit). No request leaves the process: the Stripe client is a recording fake and
sockets are disabled."""
from __future__ import annotations

import math
import re
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from test_stripe_billing import BASE, _customer, _event, _link, _no_network, _post, _sub  # noqa: F401

DAY = 86400


@pytest.fixture()
def mails(monkeypatch):
    sent = []

    def _send(to, subject, text, *, html=None, idempotency_key=None):
        sent.append({"to": to, "subject": subject, "text": text, "key": idempotency_key})
        return True

    import adpilot.email

    monkeypatch.setattr(adpilot.email, "send", _send)
    from adpilot import ratelimit

    ratelimit.reset()
    yield sent
    ratelimit.reset()


def _stripe(monkeypatch, tmp_path, *, refund_fails=False):
    fake, admin, cust, aid = _customer(monkeypatch, tmp_path)
    n = {"re": 0}

    def _refund(params=None, options=None):
        fake.calls.append(("refunds.create", params or {}, options or {}))
        if refund_fails and not fake.__dict__.get("recovered"):
            raise RuntimeError("card_declined")
        n["re"] += 1
        return {"id": f"re_{n['re']}", "amount": (params or {}).get("amount")}

    def _inv_payments(params=None, options=None):
        fake.calls.append(("invoice_payments.list", params or {}, options or {}))
        return {"data": [{"status": "paid", "payment": {"type": "payment_intent",
                                                        "payment_intent": "pi_from_" + params["invoice"]}}]}

    fake.v1.refunds = SimpleNamespace(create=_refund)
    fake.v1.invoice_payments = SimpleNamespace(list=_inv_payments)
    _link(aid)
    return fake, admin, cust, aid


def _plan(cust, aid, *, sid="sub_w", days_ago=2.0, total=7900, pi="pi_inv_w", period_days=30):
    """A Creator subscription concluded ``days_ago`` and its first paid invoice."""
    now = time.time()
    created = int(now - days_ago * DAY)
    sub = _sub(sid, "active", "price_creator_m", "adpilot_plan_creator_monthly", 2900, start=created,
               end=created + period_days * DAY, aid=aid)
    sub["created"] = created
    assert _post(cust, _event("customer.subscription.created", sub)).status_code == 200
    inv = {"id": f"in_{sid}", "object": "invoice", "customer": "cus_test1", "billing_reason": "subscription_create",
           "total": total, "amount_paid": total, "currency": "eur", "created": created,
           "parent": {"type": "subscription_details", "subscription_details": {"subscription": sid, "metadata": {}}},
           "lines": {"object": "list", "data": [{"id": f"il_{sid}", "period": {"start": created,
                                                                               "end": created + period_days * DAY},
                                                 "pricing": {"type": "price_details",
                                                             "price_details": {"price": "price_creator_m"}},
                                                 "parent": {"type": "subscription_item_details",
                                                            "subscription_item_details": {"proration": False,
                                                                                          "subscription": sid}}}]}}
    if pi:
        inv["payments"] = {"data": [{"status": "paid", "payment": {"type": "payment_intent", "payment_intent": pi}}]}
    assert _post(cust, _event("invoice.paid", inv)).status_code == 200
    return created


def _pack(cust, aid, *, pi="pi_pack", days_ago=1.0, amount=7500, addon="credits_500"):
    sess = {"id": f"cs_{pi}", "mode": "payment", "payment_status": "paid", "customer": "cus_test1",
            "payment_intent": pi, "amount_total": amount, "created": int(time.time() - days_ago * DAY),
            "metadata": {"accountId": aid, "addon": addon, "quantity": "1"}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200


def _main(html: str) -> str:
    m = re.search(r"<main.*?</main>", html, re.S)
    return m.group(0) if m else html


def _withdraw(cust, contracts, name="Ana Pop", lang="en"):
    return cust.post(f"/withdraw?lang={lang}", data={"mode": "account", "name": name, "lang": lang,
                                                     "contract": contracts})


# --------------------------------------------------------------------------- #
# signed in
# --------------------------------------------------------------------------- #
def test_withdraw_page_lists_the_accounts_contracts_and_the_label(monkeypatch, tmp_path, mails):
    _fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    _pack(cust, aid)
    r = cust.get("/withdraw?lang=de")
    assert r.status_code == 200
    body = _main(r.text)
    assert 'value="sub_w"' in body and 'value="pi_pack"' in body          # pre-filled, pre-selected
    assert body.count(" checked") == 2
    assert ">Widerruf bestätigen</button>" in body                         # the only label of the button
    assert "Vertrag widerrufen" in r.text                                  # footer label of the function
    assert "Creator" in body and "500" in body
    assert r.headers["cache-control"] == "no-store"                        # account data: not cached


def test_logged_in_withdrawal_refunds_pro_rata_and_cancels_once(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    created = _plan(cust, aid, days_ago=3)
    r = _withdraw(cust, ["sub_w"])
    assert r.status_code == 200, _main(r.text)
    assert "Withdrawal received" in r.text
    refunds = fake.named("refunds.create")
    assert len(refunds) == 1
    _, params, options = refunds[0]
    from adpilot.store import get_store

    rec = get_store().get_record("withdrawals", "sub_w", aid)
    at = rec["submittedEpoch"]
    expected = math.floor(7900 * (created + 30 * DAY - at) / (30 * DAY))
    assert params["amount"] == expected and 7000 < expected < 7900                 # 3 of 30 days used
    assert params["payment_intent"] == "pi_inv_w" and params["reason"] == "requested_by_customer"
    assert options["idempotency_key"] == "adpilot-withdraw-sub_w-in_sub_w"
    cancels = fake.named("subscriptions.cancel")
    assert len(cancels) == 1 and cancels[0][1] == {"prorate": False}
    assert cancels[0][2]["idempotency_key"] == "adpilot-withdraw-cancel-sub_w"
    assert rec["status"] == "done" and rec["refundCents"] == expected and rec["via"] == "account"
    # acknowledgement (content, date and time) and result, both to the account email
    to_c = [m for m in mails if m["to"] == "c@x.com"]
    ack = next(m for m in to_c if "received" in m["subject"].lower() and "withdraw" in m["subject"].lower())
    assert "Ana Pop" in ack["text"] and rec["submittedAt"] in ack["text"] and "Creator" in ack["text"]
    assert len(to_c) == 2
    # a second statement for the same contract: refused, nothing refunded again
    r2 = _withdraw(cust, ["sub_w"])
    assert r2.status_code in (409, 410) and len(fake.named("refunds.create")) == 1
    assert len(fake.named("subscriptions.cancel")) == 1
    # Stripe then reports the subscription deleted: the account is back on Free
    from adpilot import entitlements

    gone = _sub("sub_w", "canceled", "price_creator_m", "adpilot_plan_creator_monthly", 2900, start=created, aid=aid)
    assert _post(cust, _event("customer.subscription.deleted", gone)).status_code == 200
    assert entitlements.snapshot(aid)["plan"] == "free"
    assert "sub_w" not in _main(cust.get("/withdraw").text)


def test_concurrent_claim_never_refunds_twice(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot import withdrawal
    from adpilot.store import get_store

    get_store().add_counter(withdrawal.CLAIMS, "sub_w", "n", 1, aid)       # another request holds the claim
    get_store().put_record(withdrawal.WITHDRAWALS, "sub_w", {"status": "processing"}, aid)
    with pytest.raises(withdrawal.WithdrawalError) as e:
        withdrawal.execute(aid, ["sub_w"], name="A", email="c@x.com", submitted_at=time.time())
    assert e.value.code == "already_withdrawn"
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []


def test_payment_intent_is_looked_up_when_the_invoice_lacked_it(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, pi=None)
    assert _withdraw(cust, ["sub_w"]).status_code == 200
    assert fake.named("invoice_payments.list")[0][1]["invoice"] == "in_sub_w"
    assert fake.named("refunds.create")[0][1]["payment_intent"] == "pi_from_in_sub_w"


def test_trial_subscription_is_cancelled_without_a_refund(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, total=0)
    r = _withdraw(cust, ["sub_w"])
    assert r.status_code == 200 and "Refund" not in _main(r.text)
    assert fake.named("refunds.create") == [] and len(fake.named("subscriptions.cancel")) == 1


def test_another_accounts_contract_is_refused(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot.api.app import app

    other = TestClient(app, base_url=BASE)
    assert other.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).status_code == 200
    r = _withdraw(other, ["sub_w"])
    assert r.status_code in (403, 404)
    assert "does not belong to your account" in r.text or r.status_code == 403
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []
    assert 'value="sub_w"' not in other.get("/withdraw").text


def test_after_14_days_the_contract_is_not_offered_and_refused(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=14.2)
    assert 'value="sub_w"' not in cust.get("/withdraw").text
    r = _withdraw(cust, ["sub_w"])
    assert r.status_code == 410 and "14-day withdrawal period" in r.text
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []


def test_member_without_billing_rights_cannot_withdraw_for_the_account(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot import users

    u = users.get_user("c@x.com")
    users.save_user({**u, "role": "member", "permissions": []})
    users.invalidate()
    r = cust.get("/withdraw")
    assert 'value="sub_w"' not in r.text and "billing" in _main(r.text).lower()
    assert _withdraw(cust, ["sub_w"]).status_code == 403
    assert fake.named("refunds.create") == []


def test_pack_withdrawal_claws_back_unused_credits_consistently(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _pack(cust, aid)
    from adpilot import entitlements

    entitlements.commit(entitlements.reserve(aid, "image", 10 + 100))      # free 10 + 100 purchased used
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 400
    r = _withdraw(cust, ["pi_pack"])
    assert r.status_code == 200, _main(r.text)
    (_, params, options), = fake.named("refunds.create")
    assert params == {"payment_intent": "pi_pack", "amount": 6000, "reason": "requested_by_customer",
                      "metadata": {"accountId": aid, "withdrawal": "pi_pack"}}
    assert options["idempotency_key"] == "adpilot-withdraw-pi_pack"
    assert entitlements.snapshot(aid)["credits"]["purchasedRemaining"] == 0
    # Stripe's refund webhook for that amount claws back nothing more
    ch = {"id": "ch_p", "object": "charge", "customer": "cus_test1", "payment_intent": "pi_pack",
          "amount": 7500, "amount_refunded": 6000}
    assert _post(cust, _event("charge.refunded", ch)).status_code == 200
    led = [e for e in entitlements.ledger(aid) if e.get("kind") == "chargeback"]
    assert sum(e["delta"] for e in led) == -400
    assert fake.named("subscriptions.cancel") == []
    assert "€60.00" in _main(r.text)


def test_failed_refund_is_recorded_reported_and_resumable(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path, refund_fails=True)
    _plan(cust, aid)
    r = _withdraw(cust, ["sub_w"])
    assert r.status_code == 200 and "could not complete the refund automatically" in r.text
    from adpilot import withdrawal
    from adpilot.store import get_store

    rec = get_store().get_record("withdrawals", "sub_w", aid)
    assert rec["status"] == "failed" and rec["plan"][0]["refund"] > 0
    assert any(m["to"] == "contact@add-individual-solutions.com" for m in mails)
    assert fake.named("subscriptions.cancel") == []                        # stopped before cancelling
    # later (even after day 14) the same statement is carried out with the same amounts and keys
    fake.recovered = True
    first_at = rec["submittedEpoch"]
    out = withdrawal.execute(aid, ["sub_w"], name="Ana", email="c@x.com", submitted_at=first_at + 20 * DAY)
    assert out["errors"] == [] and len(out["results"]) == 1
    keys = {c[2]["idempotency_key"] for c in fake.named("refunds.create")}
    amounts = {c[1]["amount"] for c in fake.named("refunds.create")}
    assert keys == {"adpilot-withdraw-sub_w-in_sub_w"} and len(amounts) == 1
    rec = get_store().get_record("withdrawals", "sub_w", aid)
    assert rec["status"] == "done" and rec["submittedEpoch"] == first_at


# --------------------------------------------------------------------------- #
# without signing in: emailed confirmation link
# --------------------------------------------------------------------------- #
def _link_from(mails, to):
    m = [x for x in mails if x["to"] == to and "/withdraw/verify?" in x["text"]]
    assert m, mails
    url = re.search(r"https?://\S+/withdraw/verify\?\S+", m[-1]["text"]).group(0)
    q = dict(p.split("=", 1) for p in url.split("?", 1)[1].split("&"))
    return url, q


def test_logged_out_statement_needs_the_emailed_confirmation(monkeypatch, tmp_path, mails):
    fake, _admin, _cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(_cust, aid, days_ago=13.9)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)
    r = anon.post("/withdraw?lang=fr", data={"mode": "email", "name": "Ana Pop", "email": "C@x.com",
                                              "reference": "Creator, décembre", "lang": "fr"})
    assert r.status_code == 200 and "Veuillez consulter vos e-mails" in r.text
    # nothing happens without the confirmation
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []
    url, q = _link_from(mails, "c@x.com")
    assert url.startswith("https://app.example.test/withdraw/verify?")
    ack = [m for m in mails if m["to"] == "c@x.com"][-1]
    assert "Ana Pop" in ack["text"] and "Creator, décembre" in ack["text"] and "UTC" in ack["text"]
    # a forged or truncated link is refused
    assert anon.get(f"/withdraw/verify?r={q['r']}&s={'0' * 40}").status_code == 404
    assert anon.post("/withdraw/verify", data={"r": q["r"], "s": "x" * 40, "contract": "sub_w"}).status_code == 404
    assert fake.named("refunds.create") == []
    # the statement was made at form submission: still timely when confirmed after day 14
    from adpilot import withdrawal

    real = time.time
    monkeypatch.setattr(withdrawal, "time", SimpleNamespace(time=lambda: real() + 3 * 3600))
    page = anon.get(f"/withdraw/verify?r={q['r']}&s={q['s']}&lang=fr")
    assert page.status_code == 200 and 'value="sub_w"' in page.text
    assert ">Confirmer la rétractation</button>" in page.text
    assert page.headers["referrer-policy"] == "no-referrer" and page.headers["cache-control"] == "no-store"
    done = anon.post("/withdraw/verify?lang=fr", data={"r": q["r"], "s": q["s"], "lang": "fr", "contract": "sub_w"})
    assert done.status_code == 200 and "Rétractation reçue" in done.text
    assert len(fake.named("refunds.create")) == 1 and len(fake.named("subscriptions.cancel")) == 1
    from adpilot.store import get_store

    rec = get_store().get_record("withdrawals", "sub_w", aid)
    assert rec["via"] == "email_link" and rec["submittedEpoch"] < real() + 60
    # the link works once
    again = anon.post("/withdraw/verify", data={"r": q["r"], "s": q["s"], "contract": "sub_w"})
    assert again.status_code == 410 and len(fake.named("refunds.create")) == 1


def test_unknown_email_gets_the_same_answer_and_goes_to_review(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)
    a = anon.post("/withdraw", data={"mode": "email", "name": "X", "email": "c@x.com", "reference": "plan"})
    b = anon.post("/withdraw", data={"mode": "email", "name": "X", "email": "nobody@x.com", "reference": "plan"})
    assert a.status_code == b.status_code == 200
    strip = lambda h: re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC|\S+@x\.com", "", _main(h))  # noqa: E731
    assert strip(a.text) == strip(b.text)                                  # no account enumeration
    _url, q = _link_from(mails, "nobody@x.com")
    page = anon.get(f"/withdraw/verify?r={q['r']}&s={q['s']}")
    assert page.status_code == 200 and "value=\"sub_w\"" not in page.text
    r = anon.post("/withdraw/verify", data={"r": q["r"], "s": q["s"], "contract": "sub_w"})
    assert r.status_code == 200 and "forwarded" in r.text.lower()
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []
    assert any(m["to"] == "contact@add-individual-solutions.com" and "by hand" in m["subject"] for m in mails)


def test_member_email_cannot_withdraw_the_owners_contract(monkeypatch, tmp_path, mails):
    from adpilot import withdrawal

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot import users

    users.save_user({"email": "m@x.com", "accountId": aid, "role": "member", "permissions": ["billing.plan"],
                     "password_hash": "x"})
    users.invalidate()
    assert withdrawal.account_for_email("m@x.com") is None
    assert withdrawal.account_for_email("c@x.com") == aid


def test_expired_link_is_refused(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    from adpilot import withdrawal

    rec = withdrawal.start_request(name="A", email="c@x.com", reference="plan", lang="en",
                                   origin="https://app.example.test")
    real = time.time
    monkeypatch.setattr(withdrawal, "time", SimpleNamespace(time=lambda: real() + 73 * 3600))
    with pytest.raises(withdrawal.WithdrawalError) as e:
        withdrawal.confirm_request(rec["id"], withdrawal.sign(rec["id"]), ["sub_w"])
    assert e.value.code == "link_expired"
    assert fake.named("refunds.create") == []


def test_incomplete_statement_and_rate_limit(monkeypatch, tmp_path, mails):
    _fake, _admin, _cust, _aid = _stripe(monkeypatch, tmp_path)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)
    r = anon.post("/withdraw", data={"mode": "email", "name": "", "email": "bad", "reference": ""})
    assert r.status_code == 400 and 'role="alert"' in r.text
    codes = [anon.post("/withdraw", data={"mode": "email", "name": "A", "email": f"u{i}@x.com",
                                          "reference": "r"}).status_code for i in range(12)]
    assert codes[-1] == 429 and 429 not in codes[:9]
    # per email address too
    from adpilot import ratelimit

    ratelimit.reset()
    codes = [anon.post("/withdraw", data={"mode": "email", "name": "A", "email": "same@x.com",
                                          "reference": "r"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_cross_site_post_is_blocked(monkeypatch, tmp_path, mails):
    _fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    r = cust.post("/withdraw", data={"mode": "account", "name": "A", "contract": "sub_w"},
                  headers={"origin": "https://evil.example"})
    assert r.status_code == 403
    assert _fake.named("refunds.create") == []


def test_user_input_is_escaped_on_the_pages(monkeypatch, tmp_path, mails):
    _stripe(monkeypatch, tmp_path)
    from adpilot.api.app import app

    anon = TestClient(app, base_url=BASE)
    r = anon.post("/withdraw", data={"mode": "email", "name": "<script>alert(1)</script>", "email": "bad",
                                     "reference": "\"><img src=x onerror=alert(1)>"})
    assert r.status_code == 400
    assert "<script>alert(1)" not in r.text and "<img src=x" not in r.text
    assert "&lt;script&gt;" in r.text
