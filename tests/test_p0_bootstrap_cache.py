"""Bootstrap state: cached once a user exists, never re-opened by an emptied users
table, and the auth guard's store calls run off the event loop."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("ADPILOT_SETUP_TOKEN", raising=False)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import users

    users.invalidate()
    from adpilot.api.app import app

    return app


def test_no_user_scan_per_request_after_bootstrap(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    from adpilot.store.base import Store

    c = TestClient(app)
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    calls = {"list": 0, "any": 0}
    real_list, real_any = Store.list_users, Store.has_any_user

    def counting_list(self, *a, **k):
        calls["list"] += 1
        return real_list(self, *a, **k)

    def counting_any(self, *a, **k):
        calls["any"] += 1
        return real_any(self, *a, **k)

    monkeypatch.setattr(Store, "list_users", counting_list)
    monkeypatch.setattr(Store, "has_any_user", counting_any)
    for _ in range(5):
        assert c.get("/brands").status_code == 200
    assert calls == {"list": 0, "any": 0}


def test_state_transitions(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot import users
    from adpilot.store import get_store

    assert users.bootstrap_state() == "open"
    users.save_user({"id": "u1", "email": "a@x.com", "role": "owner", "platformAdmin": True})
    assert users.bootstrap_state() == "active"
    # empty the table behind the app's back, drop the in-process cache (a cold start)
    get_store().delete_user("a@x.com")
    users.invalidate()
    assert users.bootstrap_state() == "sealed"
    assert users.has_any_user() is True


def test_emptied_users_table_does_not_reopen_api(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    from adpilot import users
    from adpilot.store import get_store

    c = TestClient(app)
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    get_store().delete_user("admin@x.com")
    users.invalidate()

    anon = TestClient(app)
    assert anon.get("/auth/config").json()["needs_setup"] is False
    assert anon.get("/brands").status_code == 401          # not bootstrap-open
    r = anon.post("/auth/signup", json={"email": "intruder@x.com", "password": "password1"})
    assert r.status_code == 200
    assert r.json().get("platformAdmin") is not True       # a customer, not the operator
    assert anon.get("/settings").status_code == 403


def test_sealed_admin_recovery_needs_setup_token(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    from adpilot import users
    from adpilot.store import get_store

    users.save_user({"id": "u1", "email": "a@x.com", "role": "owner", "platformAdmin": True})
    get_store().delete_user("a@x.com")
    users.invalidate()
    monkeypatch.setenv("ADPILOT_SETUP_TOKEN", "operator-token-123")
    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": "ops@x.com", "password": "password1",
                                     "setup_token": "operator-token-123"})
    assert r.status_code == 200
    assert c.get("/settings").status_code == 200           # platform admin again


def _in_event_loop() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False


def test_guard_store_calls_run_off_event_loop(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    from adpilot import auth, users

    c = TestClient(app)
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200
    seen = {}
    real_state, real_auth = users.bootstrap_state, auth.authenticate_token

    def state():
        seen["state_in_loop"] = _in_event_loop()
        return real_state()

    def authn(tok):
        seen["auth_in_loop"] = _in_event_loop()
        return real_auth(tok)

    monkeypatch.setattr(users, "bootstrap_state", state)
    monkeypatch.setattr(auth, "authenticate_token", authn)
    assert c.get("/brands").status_code == 200
    assert seen == {"state_in_loop": False, "auth_in_loop": False}


def test_guard_returns_503_when_user_lookup_fails(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)
    from adpilot import auth

    c = TestClient(app)
    assert c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"}).status_code == 200

    def boom(_tok):
        raise RuntimeError("store down")

    monkeypatch.setattr(auth, "authenticate_token", boom)
    r = c.get("/brands")
    assert r.status_code == 503 and r.json()["code"] == "store_unavailable"


@pytest.mark.parametrize("missing", [False, True])
def test_convex_has_any_user_uses_indexed_query_with_fallback(monkeypatch, missing):
    from adpilot.store import convex_store as cs

    st = object.__new__(cs.ConvexStore)
    paths = []

    def fake_query(path, args=None):
        paths.append(path)
        if path == "users:hasAnyUser":
            if missing:
                raise cs.ConvexError("users:hasAnyUser: Could not find function", kind="function_missing")
            return True
        if path == "users:listUsers":
            return [{"userId": "u1", "email": "a@x.com", "name": "A", "platformAdmin": True,
                     "createdAt": "2026-12-11T00:00:00Z"}]
        raise AssertionError(path)

    monkeypatch.setattr(st, "_query", fake_query, raising=False)
    assert st.has_any_user() is True
    assert paths == (["users:hasAnyUser", "users:listUsers"] if missing else ["users:hasAnyUser"])


def test_convex_has_any_user_propagates_other_errors(monkeypatch):
    from adpilot.store import convex_store as cs

    st = object.__new__(cs.ConvexStore)

    def fake_query(path, args=None):
        raise cs.ConvexError("users:hasAnyUser: unauthorized", kind="unauthorized")

    monkeypatch.setattr(st, "_query", fake_query, raising=False)
    with pytest.raises(cs.ConvexError):
        st.has_any_user()
