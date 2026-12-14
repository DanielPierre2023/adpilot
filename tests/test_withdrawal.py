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

    made = []

    def _refund_rec(params=None, options=None):
        r = _refund(params, options)
        made.append({"id": r["id"], "payment_intent": (params or {}).get("payment_intent"), "status": "succeeded",
                     "metadata": dict((params or {}).get("metadata") or {})})
        return r

    def _refund_list(params=None, options=None):
        fake.calls.append(("refunds.list", params or {}, options or {}))
        return {"data": [m for m in made if m["payment_intent"] == (params or {}).get("payment_intent")]}

    fake.refunds_made = made
    fake.v1.refunds = SimpleNamespace(create=_refund_rec, list=_refund_list)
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


def _browser_origin(referrer_policy: str) -> str:
    """The Origin header a browser sends with a same-origin HTML form POST from a page
    served with ``referrer_policy`` (Fetch standard, "append a request Origin header":
    ``no-referrer`` serializes the origin as ``null`` for a non-CORS POST; checked in
    Chromium against the running app)."""
    return "null" if referrer_policy.strip().lower() == "no-referrer" else BASE.rstrip("/")


def test_withdrawal_forms_can_be_submitted_from_a_real_browser(monkeypatch, tmp_path, mails):
    """Regression (found in the browser end-to-end pass): the signed-in /withdraw page and
    the emailed /withdraw/verify page were served Referrer-Policy: no-referrer, so Chromium
    sent "Origin: null" with the form POST and the CSRF check answered 403: the withdrawal
    could not be made or confirmed in a browser. The POST is replayed with the Origin the
    browser derives from each page's policy."""
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=3)
    page = cust.get("/withdraw?lang=en")
    pol = page.headers["referrer-policy"]
    assert pol != "no-referrer" and page.headers["cache-control"] == "no-store"
    r = cust.post("/withdraw?lang=en", data={"mode": "account", "name": "Ana Pop", "lang": "en", "contract": "sub_w"},
                  headers={"origin": _browser_origin(pol)})
    assert r.status_code == 200, r.text[:300]
    assert len(fake.named("refunds.create")) == 1 and len(fake.named("subscriptions.cancel")) == 1
    # the emailed link: the confirmation page's form posts back the same way
    from adpilot.api.app import app
    from adpilot.users import get_user

    owner = get_user(cust.get("/auth/me").json()["email"])
    assert owner and owner.get("role") == "owner"
    _plan(cust, aid, sid="sub_v", days_ago=1, pi="pi_inv_v")
    anon = TestClient(app, base_url=BASE)
    sent = anon.post("/withdraw?lang=en", data={"mode": "email", "lang": "en", "name": "Ana Pop",
                                                "email": owner["email"], "reference": "sub_v"},
                     headers={"origin": BASE.rstrip("/")})
    assert sent.status_code == 200, sent.text[:300]
    url = re.search(r"/withdraw/verify\?r=([^&\s]+)&s=([0-9a-f]+)", mails[-2]["text"] + mails[-1]["text"])
    assert url, [m["text"][:200] for m in mails[-3:]]
    v = anon.get(f"/withdraw/verify?r={url.group(1)}&s={url.group(2)}&lang=en")
    pol = v.headers["referrer-policy"]
    assert pol != "no-referrer" and v.headers["cache-control"] == "no-store"
    done = anon.post("/withdraw/verify?lang=en", data={"r": url.group(1), "s": url.group(2), "lang": "en",
                                                       "contract": "sub_v"},
                     headers={"origin": _browser_origin(pol)})
    assert done.status_code == 200, done.text[:300]
    assert len(fake.named("subscriptions.cancel")) == 2
    # the CSRF check itself is unchanged: an opaque origin is still refused
    assert cust.post("/withdraw?lang=en", data={"mode": "account", "name": "x", "lang": "en", "contract": "sub_v"},
                     headers={"origin": "null"}).status_code == 403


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

    monkeypatch.setitem(entitlements.CREDIT_WEIGHTS["image"], "standard", 1)   # counts single credits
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
    assert page.headers["referrer-policy"] == "same-origin" and page.headers["cache-control"] == "no-store"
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


# --------------------------------------------------------------------------- #
# review regressions
# --------------------------------------------------------------------------- #
def _anon():
    from adpilot.api.app import app

    return TestClient(app, base_url=BASE)


def test_statement_never_covers_a_contract_concluded_after_it(monkeypatch, tmp_path, mails):
    """A signed-out statement sent BEFORE subscribing must not refund the later plan."""
    from adpilot import withdrawal
    from adpilot.store import get_store

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    rec = withdrawal.start_request(name="A", email="c@x.com", reference="dummy", lang="en",
                                   origin="https://app.example.test")
    # the statement was made an hour ago; the subscription was concluded after it
    st = get_store().get_record(withdrawal.REQUESTS, rec["id"], withdrawal._platform())
    st["submittedEpoch"] = time.time() - 3600
    for k in ("id", "accountId", "updatedAt"):
        st.pop(k, None)
    get_store().put_record(withdrawal.REQUESTS, rec["id"], st, withdrawal._platform())
    _plan(cust, aid, days_ago=0.01)
    st = withdrawal.load_request(rec["id"], withdrawal.sign(rec["id"]))
    assert withdrawal.request_contracts(st) == []
    out = withdrawal.confirm_request(rec["id"], withdrawal.sign(rec["id"]), ["sub_w"])
    assert out["needs_review"] and out["results"] == []
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []
    # and the low-level check refuses it too
    with pytest.raises(withdrawal.WithdrawalError) as e:
        withdrawal.execute(aid, ["sub_w"], name="A", email="c@x.com", submitted_at=time.time() - 3600,
                           via="email_link")
    assert e.value.code == "not_eligible"
    assert withdrawal._unused_share(1000, 2000, 500) == 1.0


def test_stalled_processing_resumes_without_a_second_refund(monkeypatch, tmp_path, mails):
    """The process died after the refund but before saving its id and cancelling."""
    from adpilot import withdrawal
    from adpilot.store import get_store

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=3)
    s = get_store()
    at = time.time() - 2 * 3600
    plan = withdrawal.plan_subscription_refund(aid, "sub_w", at)
    # the refund went through in Stripe; the record still says processing, no refund id
    withdrawal._refund(aid, "sub_w", plan[0]["paymentIntent"], plan[0]["refund"], "k-old", invoice=plan[0]["invoice"])
    s.add_counter(withdrawal.CLAIMS, "sub_w", "n", 1, aid)
    withdrawal._save(aid, "sub_w", {"contract": "sub_w", "type": "subscription", "status": "processing",
                                    "submittedEpoch": at, "startedAt": at, "plan": plan, "name": "A",
                                    "email": "c@x.com"})
    c = {x["id"]: x for x in withdrawal.list_contracts(aid)}["sub_w"]
    assert c["withdrawn"] is False and c["eligible"] is True                # resumable, not "already withdrawn"
    out = withdrawal.execute(aid, ["sub_w"], name="A", email="c@x.com", submitted_at=time.time())
    assert out["errors"] == [] and len(out["results"]) == 1
    assert len(fake.named("refunds.create")) == 1                           # only the original one
    assert len(fake.named("subscriptions.cancel")) == 1
    rec = s.get_record("withdrawals", "sub_w", aid)
    assert rec["status"] == "done" and rec["submittedEpoch"] == at and rec["plan"][0]["refundId"] == "re_1"


def test_fresh_processing_is_still_reported_as_in_progress(monkeypatch, tmp_path, mails):
    from adpilot import withdrawal

    _fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    withdrawal._save(aid, "sub_w", {"status": "processing", "submittedEpoch": time.time(),
                                    "startedAt": time.time()})
    withdrawal._store().add_counter(withdrawal.CLAIMS, "sub_w", "n", 1, aid)
    c = {x["id"]: x for x in withdrawal.list_contracts(aid)}["sub_w"]
    assert c["withdrawn"] is True and c["eligible"] is False
    with pytest.raises(withdrawal.WithdrawalError) as e:
        withdrawal.execute(aid, ["sub_w"], name="A", email="c@x.com", submitted_at=time.time())
    assert e.value.code == "already_withdrawn"


def test_unconfirmed_statement_reaches_the_operator(monkeypatch, tmp_path, mails):
    """Art. 11a(5): the statement counts when submitted, even if the link is never used."""
    from adpilot import withdrawal
    from adpilot.store import get_store

    _stripe(monkeypatch, tmp_path)
    r = _anon().post("/withdraw", data={"mode": "email", "name": "Ana", "email": "c@x.com", "reference": "plan"})
    assert r.status_code == 200
    op = [m for m in mails if m["to"] == "contact@add-individual-solutions.com"]
    assert len(op) == 1 and "received" in op[0]["subject"] and "c@x.com" in op[0]["text"]
    _url, q = _link_from(mails, "c@x.com")
    # the link expires unused: the scheduler sweep forwards the statement, once
    real = time.time
    monkeypatch.setattr(withdrawal, "time", SimpleNamespace(time=lambda: real() + 73 * 3600))
    assert withdrawal.sweep_expired_requests() == 1
    assert withdrawal.sweep_expired_requests() == 0
    rec = get_store().get_record(withdrawal.REQUESTS, q["r"], withdrawal._platform())
    assert rec["status"] == "needs_review"
    late = [m for m in mails if m["to"] == "contact@add-individual-solutions.com" and "not confirmed" in m["subject"]]
    assert len(late) == 1


def test_expired_link_opened_late_also_goes_to_the_operator(monkeypatch, tmp_path, mails):
    from adpilot import withdrawal

    _stripe(monkeypatch, tmp_path)
    rec = withdrawal.start_request(name="A", email="c@x.com", reference="plan", lang="en",
                                   origin="https://app.example.test")
    real = time.time
    monkeypatch.setattr(withdrawal, "time", SimpleNamespace(time=lambda: real() + 73 * 3600))
    with pytest.raises(withdrawal.WithdrawalError):
        withdrawal.load_request(rec["id"], withdrawal.sign(rec["id"]))
    assert any("not confirmed" in m["subject"] for m in mails if m["to"] == "contact@add-individual-solutions.com")


def test_failed_link_email_sends_the_statement_to_review(monkeypatch, tmp_path, mails):
    import adpilot.email
    from adpilot import withdrawal

    _stripe(monkeypatch, tmp_path)
    monkeypatch.setattr(adpilot.email, "send", lambda to, *a, **k: to == "contact@add-individual-solutions.com"
                        and not mails.append({"to": to, "subject": a[0], "text": a[1], "key": None}))
    rec = withdrawal.start_request(name="A", email="c@x.com", reference="plan", lang="en",
                                   origin="https://app.example.test")
    assert rec["status"] == "needs_review"
    assert any("by hand" in m["subject"] for m in mails)


def test_verify_page_ticks_only_the_named_contract_and_needs_one(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid)
    _pack(cust, aid)
    anon = _anon()
    anon.post("/withdraw", data={"mode": "email", "name": "Ana", "email": "c@x.com", "reference": "pi_pack"})
    _url, q = _link_from(mails, "c@x.com")
    page = _main(anon.get(f"/withdraw/verify?r={q['r']}&s={q['s']}").text)
    assert 'value="sub_w">' in page and 'value="pi_pack" checked>' in page and page.count(" checked") == 1
    # nothing ticked: asked again, nothing done, the link still works
    r = anon.post("/withdraw/verify", data={"r": q["r"], "s": q["s"]})
    assert r.status_code == 400 and "Select at least one contract." in r.text
    assert fake.named("refunds.create") == [] and fake.named("subscriptions.cancel") == []
    ok = anon.post("/withdraw/verify", data={"r": q["r"], "s": q["s"], "contract": "pi_pack"})
    assert ok.status_code == 200 and "Withdrawal received" in ok.text
    assert fake.named("subscriptions.cancel") == []                         # the plan was not touched


def test_vague_reference_ticks_nothing(monkeypatch, tmp_path, mails):
    from adpilot import withdrawal

    cs = [{"id": "sub_1", "label": "Creator plan (monthly)"}, {"id": "pi_2", "label": "500 credits"}]
    assert withdrawal.preselected("my subscription", cs) == []
    assert withdrawal.preselected("Creator plan (monthly)", cs) == ["sub_1"]
    assert withdrawal.preselected("", cs) == []


def _use_credits(aid, n):
    from adpilot import entitlements as ent
    from adpilot.store import get_store

    ent.snapshot(aid)
    c = get_store().get_counters(ent.BAL, ent.BAL_RID, aid)
    get_store().set_counter(ent.BAL, ent.BAL_RID, "includedRemaining", int(c["includedRemaining"]) - n, aid)
    return int(c["includedRemaining"])


def test_subscription_refund_counts_the_credits_consumed(monkeypatch, tmp_path, mails):
    """Consent text: 'you pay only for the period used and the credits consumed'."""
    from adpilot import entitlements as ent

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=1, total=2900)
    assert ent.plan_of(aid) == "creator"
    allowance = ent.PLANS["creator"]["credits"]
    assert _use_credits(aid, allowance // 2) == allowance          # half the month's credits used on day 1
    r = _withdraw(cust, ["sub_w"])
    assert r.status_code == 200
    (_, params, _o), = fake.named("refunds.create")
    assert params["amount"] == math.floor(2900 * 0.5)               # credits share (50 %) beats time (1/30)
    from adpilot.store import get_store

    rec = get_store().get_record("withdrawals", "sub_w", aid)
    assert rec["creditsAtStatement"] == {"used": allowance // 2, "allowance": allowance}


def test_whole_allowance_used_means_no_refund_but_still_cancelled(monkeypatch, tmp_path, mails):
    from adpilot import entitlements as ent

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=1)
    _use_credits(aid, ent.PLANS["creator"]["credits"])
    assert _withdraw(cust, ["sub_w"]).status_code == 200
    assert fake.named("refunds.create") == [] and len(fake.named("subscriptions.cancel")) == 1


def test_annual_period_counts_twelve_monthly_allowances(monkeypatch, tmp_path, mails):
    from adpilot import withdrawal

    _fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    created = _plan(cust, aid, days_ago=1, total=29000, period_days=365)
    plan = withdrawal.plan_subscription_refund(aid, "sub_w", created + 86400,
                                               credits={"used": 600, "allowance": 600})
    assert plan[0]["refund"] == math.floor(29000 * (11 / 12))        # one of twelve months' credits used


def test_emailed_statement_uses_the_credit_usage_at_submission(monkeypatch, tmp_path, mails):
    """Credits used after the statement do not reduce the refund (Art. 14(3): until informed)."""
    from adpilot import entitlements as ent

    fake, _admin, cust, aid = _stripe(monkeypatch, tmp_path)
    _plan(cust, aid, days_ago=1, total=2900)
    allowance = ent.PLANS["creator"]["credits"]
    anon = _anon()
    anon.post("/withdraw", data={"mode": "email", "name": "Ana", "email": "c@x.com", "reference": "sub_w"})
    _use_credits(aid, allowance)                                    # everything used after the statement
    _url, q = _link_from(mails, "c@x.com")
    assert anon.post("/withdraw/verify", data={"r": q["r"], "s": q["s"], "contract": "sub_w"}).status_code == 200
    (_, params, _o), = fake.named("refunds.create")
    assert params["amount"] > 2900 * 0.9
