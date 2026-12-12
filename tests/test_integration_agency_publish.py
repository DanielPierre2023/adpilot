"""Agency client access and approval holds on the merged publishing, video and
intelligence routes (agency x publish-meta x networks x intelligence)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.test_agency_portal import _brand, _plan, env  # noqa: F401  (fixture)
from tests.test_agency_review import _restricted_member

_SOON = (datetime.now(timezone.utc) + timedelta(days=20)).replace(microsecond=0).isoformat()


def test_restricted_member_is_refused_other_clients_brands_on_every_track(env):
    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    _brand(owner, "bolt-bikes")
    acme = owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"]}).json()
    owner.post("/agency/clients", json={"name": "Bolt", "brands": ["bolt-bikes"]})
    r = owner.post("/publish", json={"brand": "bolt-bikes", "platform": "meta", "caption": "bolt",
                                     "scheduled_for": _SOON})
    assert r.status_code == 200, r.text
    bolt_post = r.json()["posts"][0]
    _, mem = _restricted_member(app, owner, ["campaigns.manage", "campaigns.view"], [acme["id"]])
    # brand in the path (intelligence), in a JSON body (video, score), in the query
    assert mem.get("/memory/bolt-bikes").status_code == 404
    assert mem.get("/radar/bolt-bikes").status_code == 404
    assert mem.post("/video", json={"brand": "bolt-bikes"}).status_code == 404
    assert mem.post("/score/variant", json={"brand": "bolt-bikes", "headline": "x"}).status_code == 404
    assert mem.get("/publish/destinations", params={"brand": "bolt-bikes"}).status_code == 404
    assert mem.post("/publish/preview", json={"brand": "bolt-bikes", "platform": "meta",
                                              "caption": "x"}).status_code == 404
    # another client's post is invisible by id too
    for method, path in (("GET", f"/publish/posts/{bolt_post['id']}"),
                         ("PATCH", f"/publish/posts/{bolt_post['id']}"),
                         ("POST", f"/publish/posts/{bolt_post['id']}/retry"),
                         ("DELETE", f"/publish/posts/{bolt_post['id']}")):
        kw = {"json": {"caption": "changed"}} if method == "PATCH" else {}
        assert mem.request(method, path, **kw).status_code == 404, (method, path)
    assert owner.get(f"/publish/posts/{bolt_post['id']}").json()["caption"] == "bolt"
    # its own client's brand still works
    assert mem.get("/memory/acme-shoes").status_code == 200


def test_multi_destination_publish_is_held_under_one_approval(env):
    from adpilot import approvals
    from adpilot.publish import connections
    from adpilot.publish.scheduler import due_posts, get_post

    app, admin, owner, aid = env
    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    owner.post("/agency/clients", json={"name": "Acme", "brands": ["acme-shoes"], "requireApproval": True})
    pin = connections.save_connection({"platform": "pinterest", "token": "T", "target": "1", "name": "Board"}, aid)
    meta = connections.get_connection("meta", aid)
    r = owner.post("/publish", json={"brand": "acme-shoes", "caption": "Spring drop",
                                     "destinations": [meta["id"], pin["id"]],
                                     "media": ["https://cdn.example.com/a.jpg"]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["held_for_approval"] is True and len(out["posts"]) == 2
    assert {p["status"] for p in out["posts"]} == {"awaiting_approval"}
    held_ids = {p["id"] for p in out["posts"]}
    assert not held_ids & {p["id"] for p in due_posts()}
    rec = approvals.get(aid, out["approval_id"])
    assert set(rec["postIds"]) == held_ids and len(rec["items"]) == 2
    assert {p["status"] for p in owner.get("/publish/posts", params={"status": "awaiting_approval"})
            .json()["posts"]} == {"awaiting_approval"}
    approvals.decide(aid, out["approval_id"], "approve", {"type": "user", "id": "o"})
    assert {get_post(pid, aid)["status"] for pid in held_ids} == {"pending"}


def test_api_key_post_goes_through_the_merged_publish_route(env):
    app, admin, owner, aid = env
    from fastapi.testclient import TestClient

    _plan(admin, aid, "agency")
    _brand(owner, "acme-shoes")
    key = owner.post("/account/api-keys", json={"name": "ci", "scopes": ["publish"]}).json()["key"]
    c = TestClient(app)
    auth = {"Authorization": f"Bearer {key}"}
    p = c.post("/api/v1/posts", headers=auth, json={"brand": "acme-shoes", "caption": "Hi",
                                                    "scheduled_for": _SOON}).json()
    assert p["status"] == "scheduled" and p["platform"] == "meta" and p["connection_id"]
    # no connection for the platform: a clear 409, nothing queued
    r = c.post("/api/v1/posts", headers=auth, json={"brand": "acme-shoes", "caption": "Hi", "platform": "x"})
    assert r.status_code == 409 and "connect x" in r.json()["detail"]
