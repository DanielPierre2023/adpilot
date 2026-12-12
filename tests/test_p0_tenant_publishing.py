"""Social connections, queued posts and the OAuth state are per account: one tenant
can't see, use, remove or complete another tenant's. All Graph calls are mocked."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, ratelimit, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    ratelimit._hits.clear()
    from adpilot.api.app import app as _app

    return _app


def _signup(app, email):
    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c, r.json()


@pytest.fixture
def tenants(app):
    admin, _ = _signup(app, "admin@x.com")
    acme, a = _signup(app, "a@acme.com")
    globex, b = _signup(app, "b@globex.com")
    assert a["accountId"] and b["accountId"] and a["accountId"] != b["accountId"]
    return admin, (acme, a["accountId"]), (globex, b["accountId"])


def _connected(client, platform="meta"):
    rows = {p["platform"]: p for p in client.get("/connections").json()["platforms"]}
    return rows[platform]["connected"]


def test_connections_are_per_account(tenants):
    _admin, (acme, _a), (globex, _b) = tenants
    assert acme.post("/connections/meta", json={"token": "tok-A", "target": "pageA"}).status_code == 200
    assert _connected(acme) is True
    assert _connected(globex) is False                    # B doesn't see A's Page
    # B "disconnecting" meta must not remove A's connection
    assert globex.delete("/connections/meta").status_code == 200
    from adpilot.publish import connections

    connections.invalidate()
    assert _connected(acme) is True
    # B connecting its own Page leaves A's untouched
    globex.post("/connections/meta", json={"token": "tok-B", "target": "pageB"})
    connections.invalidate()
    rows_a = {p["platform"]: p for p in acme.get("/connections").json()["platforms"]}
    assert rows_a["meta"]["target"] == "pageA"


def test_posts_are_per_account(tenants):
    from adpilot import request_ctx
    from adpilot.publish import scheduler

    _admin, (acme, a), (globex, b) = tenants
    request_ctx.set_account(a)
    try:
        post = scheduler.enqueue("demo", "meta", "A's post")
    finally:
        request_ctx.set_account(None)
    assert post["accountId"] == a
    assert [p["id"] for p in acme.get("/publish/posts").json()["posts"]] == [post["id"]]
    assert globex.get("/publish/posts").json()["posts"] == []
    assert globex.delete(f"/publish/posts/{post['id']}").status_code == 404
    assert [p["id"] for p in acme.get("/publish/posts").json()["posts"]] == [post["id"]]
    assert acme.delete(f"/publish/posts/{post['id']}").status_code == 200


def test_runner_publishes_each_post_with_its_own_accounts_connection(tenants, monkeypatch):
    from adpilot import request_ctx
    from adpilot.publish import connections, publishers, scheduler

    _admin, (acme, a), (globex, b) = tenants
    acme.post("/connections/meta", json={"token": "tok-A", "target": "pageA"})
    connections.invalidate()
    request_ctx.set_account(b)
    try:
        b_post = scheduler.enqueue("demo", "meta", "B's post")
    finally:
        request_ctx.set_account(a)
    try:
        a_post = scheduler.enqueue("demo", "meta", "A's post")
    finally:
        request_ctx.set_account(None)

    used = []

    def fake_meta(conn, rec):
        used.append((rec["id"], conn["token"]))
        return {"ok": True, "remote_id": "R"}

    monkeypatch.setitem(publishers._PUBLISHERS, "meta", fake_meta)
    summary = scheduler.process_due(publisher=publishers.publish_post)
    assert (summary["processed"], summary["posted"], summary["needs_reconnect"]) == (2, 1, 1)
    assert used == [(a_post["id"], "tok-A")]               # never B's post with A's token
    request_ctx.set_account(b)
    try:
        res = scheduler.get_post(b_post["id"])["result"]
    finally:
        request_ctx.set_account(None)
    assert res["needs_connect"] is True


def test_legacy_connection_belongs_to_default_workspace(tenants):
    from adpilot.publish import connections
    from adpilot.store import get_store

    admin, (acme, _a), _b = tenants
    get_store().set_setting("__conn__meta", json.dumps(
        {"platform": "meta", "token": "legacy", "target": "pageL"}))
    connections.invalidate()
    assert _connected(admin) is True                        # platform admin = default workspace
    assert _connected(acme) is False
    assert connections.get_connection("meta", "default")["target"] == "pageL"


def test_oauth_state_is_bound_to_the_starting_account(tenants, monkeypatch):
    from adpilot import request_ctx
    from adpilot.publish import connections, oauth

    _admin, (acme, a), (globex, b) = tenants
    uid_a = acme.get("/auth/me").json()["id"]
    request_ctx.set_account(a)
    try:
        st = oauth.new_state(user_id=uid_a)
    finally:
        request_ctx.set_account(None)
    called = []
    monkeypatch.setattr(oauth, "exchange_and_connect",
                        lambda code, redir, account_id=None: called.append(account_id) or {})
    r = globex.get(f"/connections/facebook/callback?code=C&state={st}", follow_redirects=False)
    assert r.status_code == 303 and "fb=badstate" in r.headers["location"]
    assert called == []
    # the state was consumed; A gets a fresh one and completes for A's account
    request_ctx.set_account(a)
    try:
        st2 = oauth.new_state(user_id=uid_a)
    finally:
        request_ctx.set_account(None)
    r = acme.get(f"/connections/facebook/callback?code=C&state={st2}", follow_redirects=False)
    assert "fb=connected" in r.headers["location"]
    assert called == [a]


def test_exchange_stores_connection_for_given_account(app, monkeypatch):
    from adpilot.publish import connections, oauth

    monkeypatch.setattr(oauth, "get_config", lambda: {"app_id": "1", "app_secret": "s",
                                                      "configured": True, "source": "env"})
    replies = iter([{"access_token": "short"}, {"access_token": "long"},
                    {"data": [{"id": "P1", "name": "Page", "access_token": "pt"}]}])
    monkeypatch.setattr(oauth, "_get_json", lambda url, params: next(replies))
    oauth.exchange_and_connect("CODE", "https://x/cb", account_id="acc_zeta")
    connections.invalidate()
    assert connections.get_connection("meta", "acc_zeta")["target"] == "P1"
    assert connections.get_connection("meta", "default") is None
