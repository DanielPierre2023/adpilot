"""remind_pending(): one reminder, 48 h after the review was sent, only while the request
is still pending and the link still works; wired into the scheduler tick behind a guard."""
from __future__ import annotations

import time

from adpilot import approvals
from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)
from tests.test_approvals_send import _client_and_approval, mailbox  # noqa: F401  (fixture)

H = 3600


def _sent(owner, lang="ro", slug="acme-shoes", email="jane@acme.com"):
    _, apid = _client_and_approval(owner, slug=slug, email=email, lang=lang)
    assert owner.post(f"/approvals/{apid}/send").json()["sent"] is True
    return apid


def test_reminder_goes_out_once_after_48_hours_and_not_before(env, mailbox):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    apid = _sent(owner)
    t0 = time.time()
    assert len(mailbox) == 1
    assert approvals.remind_pending(now=t0 + 47 * H) == 0
    assert len(mailbox) == 1
    assert approvals.remind_pending(now=t0 + 49 * H) == 1
    assert len(mailbox) == 2
    m = mailbox[1]
    assert m["to"] == "jane@acme.com" and m["subject"].startswith("Memento")        # the client's language
    token = m["text"].split("/review#", 1)[1].split()[0]
    assert token == mailbox[0]["text"].split("/review#", 1)[1].split()[0]           # the same link, re-signed
    assert token not in m["subject"] and token not in m["idem"]
    # exactly once: later ticks send nothing more
    assert approvals.remind_pending(now=t0 + 50 * H) == 0
    assert approvals.remind_pending(now=t0 + 100 * H) == 0
    assert len(mailbox) == 2
    full = owner.get(f"/approvals/{apid}").json()
    assert full["remindedAt"] and "reminded" in [e["action"] for e in full["events"]]
    assert owner.get("/approvals").json()["approvals"][0]["remindedAt"]


def test_no_reminder_when_decided_expired_or_never_sent(env, mailbox):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    t0 = time.time()
    decided = _sent(owner, slug="acme-shoes")
    assert owner.post(f"/approvals/{decided}/decision", json={"decision": "request_changes"}).status_code == 200
    never = _client_and_approval(owner, slug="bolt-bikes", email="bob@bolt.com")[1]
    expired = _sent(owner, slug="zed-zips", email="zed@zed.com")
    n = len(mailbox)
    # the default link lasts 7 days: at day 8 there is nothing left to open
    assert approvals.remind_pending(now=t0 + 8 * 24 * H) == 0
    assert len(mailbox) == n
    for apid in (decided, never, expired):
        assert approvals.must_get(aid, apid).get("remindedAt") is None


def test_a_resend_resets_the_reminder(env, mailbox, monkeypatch):
    """Each sent version gets its own single reminder: a resubmit + resend starts over."""
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    apid = _sent(owner)
    t0 = time.time()
    assert approvals.remind_pending(now=t0 + 49 * H) == 1
    assert owner.post(f"/approvals/{apid}/resubmit", json={"note": "v2"}).json()["version"] == 2
    monkeypatch.setattr(approvals, "SEND_IDEMPOTENT_S", 0)
    assert owner.post(f"/approvals/{apid}/send").json()["sent"] is True
    assert approvals.must_get(aid, apid).get("remindedAt") is None
    assert approvals.remind_pending(now=t0 + 47 * H) == 0          # not before 48 h after the resend
    assert approvals.remind_pending(now=t0 + 49 * H) == 1
    assert approvals.remind_pending(now=t0 + 49 * H) == 0          # and once only
    assert len(mailbox) == 4 and "v2" not in mailbox[3]["subject"]


def test_nothing_is_sent_without_a_mail_provider(env, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    assert approvals.remind_pending(now=time.time() + 100 * H) == 0


def test_scheduler_tick_runs_the_sweep_and_survives_its_failure(env, mailbox, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "cron-secret-for-tests")
    hdr = {"X-Cron-Secret": "cron-secret-for-tests"}
    r = owner.post("/publish/run-due", headers=hdr)
    assert r.status_code == 200 and r.json().get("review_reminders") == 0
    calls = []
    monkeypatch.setattr(approvals, "remind_pending", lambda *a, **k: calls.append(1) or 3)
    assert owner.post("/publish/run-due", headers=hdr).json()["review_reminders"] == 3 and calls

    def boom(*a, **k):
        raise RuntimeError("store down")

    monkeypatch.setattr(approvals, "remind_pending", boom)
    r = owner.post("/publish/run-due", headers=hdr)
    assert r.status_code == 200 and "review_reminders" not in r.json()
