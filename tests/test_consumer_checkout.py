"""Checkout consumer-law texts and the order confirmation email.

* the submit-button text asks to start at once and says that withdrawing within 14 days
  costs only the period used / credits consumed (never "you lose your right of
  withdrawal"), with the VAT sentence, in the studio's language (else English);
* the terms box is on by default (STRIPE_REQUIRE_TOS=0 turns it off) and links /terms;
* the order confirmation (Consumer Rights Directive Art. 8(7)) is emailed once per
  Checkout Session, in the account's billing language, with the withdrawal function,
  the model form and the versioned terms.

Stripe is the recording fake from test_stripe_billing (no network)."""
from __future__ import annotations

import pytest

from test_stripe_billing import _customer, _event, _link, _no_network, _post  # noqa: F401


@pytest.fixture()
def mails(monkeypatch):
    sent = []

    def fake_send(to, subject, text, *, html=None, idempotency_key=None):
        sent.append({"to": to, "subject": subject, "text": text, "key": idempotency_key})
        return True

    import adpilot.email as em

    monkeypatch.setattr(em, "send", fake_send)
    return sent


def test_submit_text_keeps_the_right_of_withdrawal_in_every_language():
    from adpilot import legal_texts
    from adpilot.payments import stripe_billing as sb

    en = sb._withdrawal_text()
    assert "lose your right of withdrawal" not in en
    assert "expressly ask" in en and "start providing AdPilot immediately" in en
    assert "period used" in en and "credits consumed" in en
    assert en.endswith("VAT is calculated at checkout for your country; businesses with a valid EU VAT ID "
                       "are reverse-charged.")
    marks = {"ro": "14 zile", "el": "14 ημερών", "fr": "14 jours", "de": "14-tägiges"}
    for lang, mark in marks.items():
        txt = sb._withdrawal_text(lang)
        assert mark in txt and "ADD Individual Solutions Ltd" in txt and len(txt) <= 1200, lang
        assert txt != en
    assert sb._withdrawal_text("xx") == en and sb._withdrawal_text("de-AT") == legal_texts.checkout_submit("de")


def test_checkout_uses_the_studio_language_and_requires_the_terms(monkeypatch, tmp_path):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    assert cust.post("/billing/checkout", json={"plan": "creator", "locale": "el"}).status_code == 200
    p = fake.named("checkout.create")[-1][1]
    assert p["locale"] == "el"
    assert "υπαναχώρησης 14 ημερών" in p["custom_text"]["submit"]["message"]
    assert p["consent_collection"] == {"terms_of_service": "required"}
    tos = p["custom_text"]["terms_of_service_acceptance"]["message"]
    assert "(https://app.example.test/terms?lang=el)" in tos and "/privacy?lang=el" in tos
    from adpilot.payments import stripe_billing as sb

    assert sb.billing_record(aid)["locale"] == "el"
    # no / unknown language: Stripe picks, our text is English
    assert cust.post("/billing/checkout", json={"pack": 100, "locale": "<script>"}).status_code == 200
    p = fake.named("checkout.create")[-1][1]
    assert p["locale"] == "auto" and "expressly ask" in p["custom_text"]["submit"]["message"]


def test_terms_box_can_be_turned_off(monkeypatch, tmp_path):
    fake, _admin, cust, _aid = _customer(monkeypatch, tmp_path)
    monkeypatch.setenv("STRIPE_REQUIRE_TOS", "0")
    assert cust.post("/billing/checkout", json={"plan": "creator"}).status_code == 200
    p = fake.named("checkout.create")[-1][1]
    assert "consent_collection" not in p and "terms_of_service_acceptance" not in p["custom_text"]


def test_cancel_subscription_opens_the_portal_cancel_flow(monkeypatch, tmp_path):
    from test_stripe_billing import _sub

    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    assert cust.post("/billing/portal", json={"flow": "cancel"}).status_code == 404     # no customer yet
    _link(aid)
    assert cust.post("/billing/portal", json={"flow": "cancel"}).status_code == 404     # no subscription
    _post(cust, _event("customer.subscription.created",
                       _sub("sub_c1", "active", "price_creator_m", None, 2900, aid=aid)))
    r = cust.post("/billing/portal", json={"flow": "cancel"})
    assert r.status_code == 200 and r.json()["url"].startswith("https://billing.stripe.com/")
    flow = fake.named("portal.create")[-1][1]["flow_data"]
    assert flow["type"] == "subscription_cancel" and flow["subscription_cancel"] == {"subscription": "sub_c1"}


def _pack_session(aid, sid="cs_pack_1", amount=1785, tax=285):
    return {"id": sid, "object": "checkout.session", "mode": "payment", "payment_status": "paid",
            "customer": "cus_test1", "client_reference_id": aid, "payment_intent": "pi_pack_1",
            "amount_total": amount, "total_details": {"amount_tax": tax}, "currency": "eur",
            "customer_details": {"email": "buyer@x.com"}, "created": 1_800_000_000,
            "metadata": {"accountId": aid, "kind": "addon", "addon": "credits_100", "quantity": "1"}}


def test_order_confirmation_is_sent_once_with_the_legal_information(monkeypatch, tmp_path, mails):
    monkeypatch.setenv("ADPILOT_TERMS_VERSION", "2026-12-12")
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot.payments import stripe_billing as sb

    sb._save_billing(aid, locale="de")
    ev = _event("checkout.session.completed", _pack_session(aid))
    assert _post(cust, ev).status_code == 200
    (m,) = mails
    assert m["to"] == "buyer@x.com" and m["subject"] == "Ihre AdPilot-Bestellbestätigung"
    assert m["key"] == "adpilot-order-cs_pack_1"
    t = m["text"]
    assert "100 AdPilot-Credits (Einmalkauf)" in t
    assert "17,85 €" in t and "2,85 €" in t                         # as charged, incl. VAT
    assert "Einmalkauf: Er verlängert sich nicht" in t
    assert "https://app.example.test/withdraw?lang=de" in t and "Muster-Widerrufsformular" in t
    assert "Widerrufsrecht" in t and "HE 439793" in t and "CY10439793M" in t
    assert "AGB (Fassung 2026-12-12): https://app.example.test/terms?lang=de&v=2026-12-12" in t
    # the same session again (async_payment_succeeded / a replay with a new event id): no second email
    assert _post(cust, _event("checkout.session.async_payment_succeeded", _pack_session(aid))).status_code == 200
    assert len(mails) == 1


def test_order_confirmation_carries_the_terms_and_the_express_request(monkeypatch, tmp_path, mails):
    """Art. 8(7): the terms on a durable medium (not only a link) and the express request."""
    monkeypatch.setenv("ADPILOT_TERMS_VERSION", "2026-12-12")
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    assert _post(cust, _event("checkout.session.completed", _pack_session(aid))).status_code == 200
    (m,) = mails
    t = m["text"]
    assert "You expressly asked us to start providing AdPilot immediately" in t
    assert "The terms of service you accepted (version 2026-12-12), for your records:" in t
    from adpilot import legal_pages

    terms = legal_pages.plain_text("/terms", "en")
    assert terms in t and "Right of withdrawal for consumers" in terms and "<" not in terms


def test_failed_order_confirmation_is_retried_by_the_scheduler(monkeypatch, tmp_path, mails):
    import adpilot.email as em

    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    from adpilot.payments import stripe_billing as sb
    from adpilot.store import get_store

    monkeypatch.setattr(em, "send", lambda *a, **k: False)           # provider outage
    assert _post(cust, _event("checkout.session.completed", _pack_session(aid))).status_code == 200
    assert mails == []
    assert int(get_store().get_counters(sb.ORDER_MAILS, "cs_pack_1", aid).get("n", 0)) == 0   # claim given back
    sent = []
    monkeypatch.setattr(em, "send", lambda to, subj, text, **k: sent.append((to, subj)) or True)
    assert sb.retry_order_confirmations() == 1
    assert sent == [("buyer@x.com", "Your AdPilot order confirmation")]
    assert sb.retry_order_confirmations() == 0                       # once only
    assert _post(cust, _event("checkout.session.async_payment_succeeded", _pack_session(aid))).status_code == 200
    assert len(sent) == 1


def test_trial_confirmation_states_the_price_after_the_trial(monkeypatch, tmp_path, mails):
    fake, _admin, cust, aid = _customer(monkeypatch, tmp_path)
    _link(aid)
    sess = {"id": "cs_sub_1", "object": "checkout.session", "mode": "subscription", "customer": "cus_test1",
            "client_reference_id": aid, "amount_total": 0, "total_details": {"amount_tax": 0}, "currency": "eur",
            "customer_details": {"email": "c@x.com"},
            "metadata": {"accountId": aid, "kind": "plan", "plan": "business", "interval": "month"}}
    assert _post(cust, _event("checkout.session.completed", sess)).status_code == 200
    (m,) = mails
    t = m["text"]
    assert m["subject"] == "Your AdPilot order confirmation"
    assert "AdPilot Business, monthly subscription" in t
    assert "Free trial: 14 days" in t and "€79.00 per month excl. VAT" in t
    assert "renews automatically every month" in t and "Cancel subscription" in t
    assert "/withdraw?lang=en" in t and "Model withdrawal form" in t


def test_annual_plan_charge_is_shown_as_charged(monkeypatch, tmp_path, mails):
    from adpilot import legal_mail

    subj, text = legal_mail.order_confirmation(
        "fr", item=legal_mail.item_label("fr", kind="plan", plan_name="Agency", interval="year"),
        recurring=True, interval="year", amount_total=235620, amount_tax=37620, origin="https://o.test",
        terms_version="v1")
    assert subj == "Confirmation de votre commande AdPilot"
    assert "AdPilot Agency, abonnement annuel" in text and "2 356,20 €" in text
    assert "chaque année" in text and "Modèle de formulaire de rétractation" in text


def test_model_texts_exist_in_every_language():
    from adpilot import company, legal_texts

    for lang in company.LOCALES:
        w = legal_texts.withdrawal_instructions(lang, url="https://o.test/withdraw")
        assert len(w["body"]) == 5 and len(w["effects"]) == 2
        assert "https://o.test/withdraw" in w["body"][3] and company.WITHDRAW_LABEL[lang] in w["body"][3]
        assert company.EMAIL in w["body"][2] and "{" not in " ".join(w["body"] + w["effects"])
        f = legal_texts.model_form(lang)
        assert len(f["lines"]) == 7 and company.NAME in f["lines"][0]
        # the registered office is never invented: the localized "to be published" until set
        if company.REGISTERED_OFFICE is None:
            assert company.LABELS[lang]["office_pending"] in f["lines"][0]
        else:
            assert company.REGISTERED_OFFICE in f["lines"][0]
