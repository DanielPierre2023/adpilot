"""A connection to a partner-gated network the platform app is not approved for yet
(Snapchat's Public Profile API, Reddit's Data API) is not a usable destination.

Regression (browser e2e): a Snapchat connection made while the network was approved
stayed "usable" in the publish sheet after the approval flag was turned off. A post to
it was accepted, took one of the plan's publishes and only failed at go-live. Now the
destination says why it can't be used, ``POST /publish`` refuses it before anything is
held (issue ``approval_required``) and "Publish all" skips it. Nothing reaches a network.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.test_agency_portal import _brand, env  # noqa: F401  (fixture)

_SOON = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0).isoformat()


def _connect_snapchat(aid):
    from adpilot.publish import connections

    connections.save_connection({"platform": "snapchat", "token": "ST", "target": "prof-1", "name": "Acme Snap"}, aid)
    connections.invalidate()


def test_gated_destination_is_not_usable_and_says_why(env, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", raising=False)
    _brand(owner, "acme")
    _connect_snapchat(aid)
    rows = {d["platform"]: d for d in owner.get("/publish/destinations?brand=acme").json()["destinations"]}
    assert rows["snapchat"]["usable"] is False
    assert rows["snapchat"]["availability"] == "approval_required"
    assert "Snap" in rows["snapchat"]["availability_note"]
    assert rows["meta"]["usable"] is True and rows["meta"]["availability"] == "available"
    # once Snap approved the app, the same connection is usable again
    monkeypatch.setenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", "1")
    rows = {d["platform"]: d for d in owner.get("/publish/destinations?brand=acme").json()["destinations"]}
    assert rows["snapchat"]["usable"] is True and rows["snapchat"]["availability"] == "available"


def test_a_post_to_a_gated_network_is_refused_before_it_holds_a_publish(env, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", raising=False)
    _brand(owner, "acme")
    _connect_snapchat(aid)
    before = owner.get("/account").json()["publishes"]
    r = owner.post("/publish", json={"brand": "acme", "caption": "hello", "media": ["https://cdn.example.com/a.jpg"],
                                     "format": "story", "destinations": ["snapchat:prof-1"],
                                     "scheduled_for": _SOON})
    assert r.status_code == 422, r.text
    issues = r.json()["detail"]["destinations"][0]["issues"]
    assert [i["code"] for i in issues if i["level"] == "error"] == ["approval_required"]
    assert owner.get("/account").json()["publishes"] == before
    # with something else wrong too (no media), the approval is what the refusal names first
    r = owner.post("/publish", json={"brand": "acme", "caption": "hello", "media": [], "format": "story",
                                     "destinations": ["snapchat:prof-1"], "scheduled_for": _SOON})
    assert r.status_code == 422, r.text
    assert r.json()["detail"]["destinations"][0]["issues"][0]["code"] == "approval_required"
    assert "approval" in r.json()["detail"]["detail"].lower()
    assert owner.get("/account").json()["publishes"] == before
    from adpilot.publish import scheduler

    assert not [p for p in scheduler.list_posts(account_id=aid, limit=50) if p.get("platform") == "snapchat"]


def test_publish_all_skips_a_gated_network(env, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.delenv("SNAPCHAT_PUBLIC_PROFILE_APPROVED", raising=False)
    _brand(owner, "acme")
    _connect_snapchat(aid)
    r = owner.post("/publish/all", json={"brand": "acme", "timezone": "UTC", "variants": [
        {"platform": "snapchat", "caption": "snap only", "media": []},
        {"platform": "meta", "caption": "page post", "media": []}]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert [p["platform"] for p in out["posts"]] == ["meta"]
    assert {"variant": 0, "network": "snapchat", "destination": "snapchat:prof-1",
            "reason": "approval_required"}.items() <= out["summary"]["skipped"][0].items()
