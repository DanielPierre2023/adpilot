"""/report: the Digital Services Act Art. 16 notice form. Stored under the platform
account, sent to the operator, acknowledged to the notifier, rate-limited, escaped, and
kept apart from in-app bug reports."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

BASE = "https://testserver"
OP = "contact@add-individual-solutions.com"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users

    users.invalidate()
    accounts.invalidate()
    ratelimit.reset()
    sent = []

    def _send(to, subject, text, *, html=None, idempotency_key=None):
        sent.append({"to": to, "subject": subject, "text": text, "key": idempotency_key})
        return True

    import adpilot.email

    monkeypatch.setattr(adpilot.email, "send", _send)
    from adpilot.api.app import app

    c = TestClient(app, base_url=BASE)
    c.sent = sent
    yield c
    ratelimit.reset()


NOTICE = {"url": "https://example.test/post/1", "reason": "It copies my photo.\nWithout permission.",
          "category": "ip", "name": "Maria", "email": "maria@example.test", "good_faith": "1", "lang": "el"}


def test_form_renders_in_every_language_without_script(client):
    for lang, submit in (("en", "Send notice"), ("ro", "Trimiteți notificarea"), ("el", "Αποστολή αναφοράς"),
                         ("fr", "Envoyer le signalement"), ("de", "Meldung senden")):
        r = client.get(f"/report?lang={lang}")
        assert r.status_code == 200 and f">{submit}</button>" in r.text
        assert 'name="good_faith"' in r.text and 'method="post"' in r.text
        assert "<script" not in r.text.split("<main", 1)[1].split("</main>", 1)[0]
        assert 'noindex' not in r.text                       # a real page now, not a placeholder


def test_notice_is_stored_mailed_and_acknowledged(client):
    r = client.post("/report?lang=el", data=NOTICE)
    assert r.status_code == 200 and "Η αναφορά ελήφθη" in r.text
    from adpilot import dsa_notices
    from adpilot.store import get_store
    from adpilot.store.records import PLATFORM

    recs = get_store().list_records(dsa_notices.COLLECTION, PLATFORM, limit=10)
    assert len(recs) == 1
    rec = recs[0]
    assert rec["url"] == NOTICE["url"] and rec["reason"] == "It copies my photo.\nWithout permission."
    assert rec["category"] == "ip" and rec["goodFaith"] is True and rec["submittedAt"].endswith("UTC")
    assert rec["id"] in r.text
    op = [m for m in client.sent if m["to"] == OP]
    ack = [m for m in client.sent if m["to"] == "maria@example.test"]
    assert len(op) == 1 and rec["id"] in op[0]["subject"] and "Good-faith statement confirmed: yes" in op[0]["text"]
    assert len(ack) == 1 and rec["id"] in ack[0]["text"]
    # the acknowledgement never repeats what the public form carried (no mail relay)
    assert NOTICE["url"] not in ack[0]["text"] and "copies my photo" not in ack[0]["text"]
    assert "Maria" not in ack[0]["text"] and "Προσβολή διανοητικής ιδιοκτησίας" in ack[0]["text"]
    # notices are not bug reports
    assert get_store().list_all_records("bugs", limit=10) == []


def test_incomplete_notices_are_refused(client):
    r = client.post("/report", data={**NOTICE, "good_faith": "", "lang": "en"})
    assert r.status_code == 400 and "good-faith" in r.text.lower()
    r = client.post("/report", data={**NOTICE, "url": "", "lang": "en"})
    assert r.status_code == 400 and 'role="alert"' in r.text
    r = client.post("/report", data={**NOTICE, "email": "not-an-email", "lang": "en"})
    assert r.status_code == 400
    r = client.post("/report", data={**NOTICE, "name": "", "lang": "en"})
    assert r.status_code == 400
    assert client.sent == []


def test_child_abuse_notices_may_be_anonymous(client):
    r = client.post("/report?lang=en", data={**NOTICE, "category": "csam", "name": "", "email": "", "lang": "en"})
    assert r.status_code == 200 and "we cannot inform you" in r.text
    assert [m["to"] for m in client.sent] == [OP]


def test_values_are_escaped_and_kept_on_error(client):
    r = client.post("/report", data={**NOTICE, "good_faith": "", "lang": "en",
                                     "reason": "</textarea><script>alert(1)</script>"})
    assert r.status_code == 400
    assert "<script>alert(1)" not in r.text and "&lt;/textarea&gt;&lt;script&gt;" in r.text


def test_notices_are_rate_limited(client):
    codes = [client.post("/report", data={**NOTICE, "lang": "en"}).status_code for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429


def test_cross_site_notice_is_blocked(client):
    r = client.post("/report", data=NOTICE, headers={"origin": "https://evil.example"})
    assert r.status_code == 403 and client.sent == []


def test_acknowledgements_are_limited_per_recipient(client):
    """Rotating IPs must not turn /report into a relay to one victim's inbox."""
    spam = {**NOTICE, "email": "victim@example.test", "lang": "en",
            "reason": "Your account is suspended, log in at https://phish.example", "url": "https://phish.example"}
    codes = []
    for _ in range(5):
        codes.append(client.post("/report", data=spam, headers={"x-forwarded-for": f"203.0.113.{_}"}).status_code)
    assert codes == [200] * 5                                   # every notice is still accepted and stored
    to_victim = [m for m in client.sent if m["to"] == "victim@example.test"]
    assert len(to_victim) == 3
    assert all("phish.example" not in m["text"] for m in to_victim)
    assert len([m for m in client.sent if m["to"] == OP]) == 5  # the operator sees every notice
