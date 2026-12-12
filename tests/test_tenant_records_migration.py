"""Connections, posts, OAuth state and bug reports live in tenant-scoped records:
isolated per account, tokens sealed at rest, legacy settings-KV rows migrated."""
from __future__ import annotations

import json

import pytest


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.publish import connections, scheduler

    connections.invalidate()
    scheduler._migrated.clear()
    from adpilot.store import get_store

    return get_store()


def test_connection_token_is_sealed_at_rest(env):
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": "PAGE-TOKEN-1", "target": "P"}, "acme")
    raw = env.get_record("connections", "meta:P", "acme")      # one record per (network, target)
    assert raw["token"].startswith("v1:") and "PAGE-TOKEN-1" not in json.dumps(raw)
    assert connections.get_connection("meta", "acme")["token"] == "PAGE-TOKEN-1"
    assert connections.get_connection("meta", "globex") is None
    assert "token" not in connections.public(connections.get_connection("meta", "acme"))


def test_sealed_token_copied_to_another_account_does_not_open(env):
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": "T", "target": "P"}, "acme")
    stolen = env.get_record("connections", "meta:P", "acme")
    env.put_record("connections", "meta", stolen, "globex")
    connections.invalidate()
    assert connections.get_connection("meta", "globex")["token"] is None
    assert connections.public(connections.get_connection("meta", "globex"))["connected"] is False


def test_legacy_kv_connections_migrate_into_records(env):
    from adpilot.publish import connections

    env.set_setting("__conn__acme::linkedin", json.dumps({"platform": "linkedin", "token": "LI", "target": "org"}))
    env.set_setting("__conn__meta", json.dumps({"platform": "meta", "token": "OLD", "target": "pg"}))
    assert connections.get_connection("linkedin", "acme")["token"] == "LI"
    assert connections.get_connection("meta", "acme") is None             # legacy global = default only
    assert connections.get_connection("meta", "default")["token"] == "OLD"
    assert env.get_setting("__conn__acme::linkedin") is None and env.get_setting("__conn__meta") is None
    assert env.get_record("connections", "linkedin", "acme")["token"].startswith("v1:")


def test_posts_are_records_and_legacy_posts_migrate(env):
    from adpilot.publish import scheduler

    env.set_setting("__post__old1", json.dumps({"id": "old1", "accountId": "acme", "status": "pending",
                                                "platform": "meta", "brand": "b", "caption": "c"}))
    p = scheduler.save_post({"brand": "b", "platform": "meta", "caption": "new", "status": "pending",
                             "accountId": "globex"})
    assert [r["id"] for r in scheduler.list_posts(account_id="acme")] == ["old1"]
    assert [r["id"] for r in scheduler.list_posts(account_id="globex")] == [p["id"]]
    assert scheduler.get_post("old1", "globex") is None
    assert scheduler.delete_post("old1", "globex") is False
    assert {r["id"] for r in scheduler.due_posts()} == {"old1", p["id"]}
    assert env.get_setting("__post__old1") is None


def test_oauth_state_is_signed_single_use_and_bound(env):
    from adpilot.publish import oauth_state

    st = oauth_state.issue("tiktok", "acme", "u1", "https://x/cb", pkce=True)
    assert st["code_challenge"] and st["code_challenge_method"] == "S256"
    assert oauth_state.consume(st["state"], "tiktok", "acme", "u2") is None      # other user
    assert oauth_state.consume(st["state"], "tiktok", "globex", "u1") is None    # other account
    assert oauth_state.consume(st["state"], "linkedin", "acme", "u1") is None    # other network
    rec = oauth_state.consume(st["state"], "tiktok", "acme", "u1")
    assert rec and rec["redirectUri"] == "https://x/cb"
    import base64
    import hashlib

    chal = base64.urlsafe_b64encode(hashlib.sha256(rec["codeVerifier"].encode()).digest()).decode().rstrip("=")
    assert chal == st["code_challenge"]
    assert oauth_state.consume(st["state"], "tiktok", "acme", "u1") is None      # single use
    forged = st["state"].split(".")[0] + ".AAAA"
    assert oauth_state.consume(forged, "tiktok", "acme", "u1") is None


def test_oauth_state_expires(env, monkeypatch):
    from adpilot.publish import oauth_state

    st = oauth_state.issue("x", "acme", "u1")
    monkeypatch.setattr(oauth_state, "TTL", -1.0)
    assert oauth_state.consume(st["state"], "x", "acme", "u1") is None


def test_meta_app_comes_from_the_environment_only(env, monkeypatch):
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    from adpilot.publish import oauth

    env.set_setting("__meta_app_secret__", "legacy-plain")      # an old build's pasted config
    env.set_setting("__meta_app_id__", "1")
    assert oauth.get_config() == {"app_id": "", "app_secret": "", "source": "none"}
    assert oauth.public_config()["legacy_stored_ignored"] is True
    monkeypatch.setenv("META_APP_ID", "1")
    monkeypatch.setenv("META_APP_SECRET", "env-secret")
    assert oauth.get_config()["app_secret"] == "env-secret"
    assert not hasattr(oauth, "set_config")                       # nothing writes app secrets to the store


def test_bug_reports_are_records_listed_for_admin(env):
    from adpilot import bugs

    env.set_setting("__bug__aa", json.dumps({"id": "aa", "title": "old", "status": "open",
                                             "created_at": "2026-01-01T00:00:00+00:00"}))
    b = bugs.report("New issue", account_id="acme")
    assert env.get_record("bugs", b["id"], "acme")["title"] == "New issue"
    assert {x["id"] for x in bugs.list_bugs()} == {"aa", b["id"]}
    assert bugs.set_status(b["id"], "resolved")["status"] == "resolved"
    assert bugs.get_bug(b["id"])["accountId"] == "acme"
    assert bugs.counts()["by_status"]["resolved"] == 1
