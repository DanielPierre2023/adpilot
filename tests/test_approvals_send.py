"""POST /approvals/{id}/send — the client gets the review link by email, in its language,
from the agency's name; rate-limited, idempotent, gated to Agency plans; the token never
reaches a log line, the subject, the idempotency key or the response."""
from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from adpilot import approvals, ratelimit
from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)


@pytest.fixture()
def mailbox(monkeypatch):
    """A fake Resend: the real adpilot.email.send() runs, nothing leaves the process."""
    sent: list = []
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key_not_real")
    monkeypatch.delenv("SMTP_HOST", raising=False)

    def fake(sender, to, subject, text, body_html, idem):
        sent.append({"from": sender, "to": to, "subject": subject, "text": text, "html": body_html, "idem": idem})
        return True

    import adpilot.email as mail

    monkeypatch.setattr(mail, "_send_resend", fake)
    ratelimit.reset()
    return sent


def _client_and_approval(owner, slug="acme-shoes", email="jane@acme.com", lang="ro", name="Jane"):
    _brand(owner, slug)
    c = owner.post("/agency/clients", json={"name": "Acme", "brands": [slug], "requireApproval": True,
                                            "contactName": name, "contactEmail": email, "contactLang": lang}).json()
    r = owner.post("/approvals", json={"brand": slug, "title": "Spring drafts",
                                       "items": [{"kind": "variant", "headline": "H1", "primary_text": "P1"},
                                                 {"kind": "variant", "headline": "H2", "primary_text": "P2"}]})
    assert r.status_code == 200, r.text
    return c, r.json()["id"]


def test_send_emails_the_client_in_its_language_from_the_agency_name(env, mailbox, caplog):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    assert owner.put("/agency/whitelabel", json={"name": "Studio One"}).status_code == 200
    _, apid = _client_and_approval(owner)
    with caplog.at_level(logging.DEBUG):
        r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["sent"] is True and body["sentTo"] == "jane@acme.com" and body["sentAt"]
    assert len(mailbox) == 1
    m = mailbox[0]
    assert m["to"] == "jane@acme.com"
    assert "de verificat" in m["subject"] and "Acme-Shoes" in m["subject"] and "2" in m["subject"]   # Romanian
    assert "Studio One" in m["text"] and "dumneavoastră" in m["text"]
    token = m["text"].split("/review#", 1)[1].split()[0]
    assert token.startswith("rv1.")
    # the token travels in the body only
    assert token not in m["subject"] and token not in (m["idem"] or "") and m["idem"].startswith("adpilot-review-")
    assert token not in r.text and "rv1." not in r.text
    assert token not in caplog.text and "/review#" not in caplog.text
    # the link works for the client, and the first visit marks the request as viewed
    anon = TestClient(app)
    assert anon.get("/review/api/session", headers={"X-Review-Token": token}).status_code == 200
    full = owner.get(f"/approvals/{apid}").json()
    assert full["sentTo"] == "jane@acme.com" and full["sentAt"] and full["viewedAt"]
    assert "sent" in [e["action"] for e in full["events"]]
    assert all("rv1." not in str(e) for e in full["events"])
    row = owner.get("/approvals").json()["approvals"][0]
    assert row["sentAt"] and row["viewedAt"] and row["remindedAt"] is None and row["publishState"] is None
    # the review link was labelled with the contact's name, never the token
    assert full["links"][0]["label"] == "Jane"


def test_send_is_idempotent_for_ten_minutes(env, mailbox):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _, apid = _client_and_approval(owner)
    assert owner.post(f"/approvals/{apid}/send").json()["sent"] is True
    r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 200 and r.json()["sent"] is False
    assert len(mailbox) == 1
    # after the window (or a new version) it sends again
    rec = dict(approvals.must_get(aid, apid))
    rec["sentAtEpoch"] -= approvals.SEND_IDEMPOTENT_S + 1
    from adpilot.store import get_store

    get_store().put_record(approvals.APPROVALS, apid, rec, aid)
    assert owner.post(f"/approvals/{apid}/send").json()["sent"] is True
    assert len(mailbox) == 2


def test_send_is_rate_limited_per_account(env, mailbox, monkeypatch):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _, apid = _client_and_approval(owner)
    monkeypatch.setattr(approvals, "SEND_IDEMPOTENT_S", 0)
    for _ in range(approvals.SEND_PER_HOUR):
        assert owner.post(f"/approvals/{apid}/send").status_code == 200
    r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 429, r.text
    assert len(mailbox) == approvals.SEND_PER_HOUR


def test_send_needs_an_agency_plan_an_editor_and_a_contact(env, mailbox):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    c, apid = _client_and_approval(owner)
    # no contact email -> told to add one
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactEmail": ""}).status_code == 200
    r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 400 and "contact email" in r.text
    assert owner.put(f"/agency/clients/{c['id']}", json={"contactEmail": "jane@acme.com"}).status_code == 200
    # a viewer may not send (the API only creates members, so the viewer is seeded directly)
    m = owner.post("/account/members", json={"email": "v@agency.com", "password": "memberpass1",
                                             "permissions": ["campaigns.view"]}).json()
    from adpilot.users import get_user_by_id, save_user

    save_user({**get_user_by_id(m["id"]), "role": "viewer"})
    viewer = TestClient(app)
    assert viewer.post("/auth/login", json={"email": "v@agency.com", "password": "memberpass1"}).status_code == 200
    assert viewer.get("/approvals").status_code == 200
    assert viewer.post(f"/approvals/{apid}/send").status_code == 403
    # a non-agency plan is refused with the upgrade hint
    _plan(admin, aid, "business")
    r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 402, r.text
    assert mailbox == []
    # unknown approval
    _plan(admin, aid, "agency")
    assert owner.post("/approvals/ap_0000000000000000/send").status_code == 404


def test_send_refuses_without_a_mail_provider_instead_of_logging_the_link(env, monkeypatch, caplog):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    _, apid = _client_and_approval(owner)
    with caplog.at_level(logging.DEBUG):
        r = owner.post(f"/approvals/{apid}/send")
    assert r.status_code == 503, r.text
    assert "rv1." not in caplog.text and "/review#" not in caplog.text
    assert approvals.must_get(aid, apid).get("sentAt") is None


def test_only_a_pending_request_can_be_sent(env, mailbox):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _, apid = _client_and_approval(owner)
    assert owner.post(f"/approvals/{apid}/decision", json={"decision": "approve"}).status_code == 200
    assert owner.post(f"/approvals/{apid}/send").status_code == 409
    assert mailbox == []


def test_sender_name_prefers_the_white_label_name(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    assert approvals.sender_name(aid)                       # the workspace name
    owner.put("/agency/whitelabel", json={"name": "Studio One"})
    assert approvals.sender_name(aid) == "Studio One"
