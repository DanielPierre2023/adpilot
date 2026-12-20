"""GDPR: export (JSON + media zip, no secrets), erasure that cascades to every tenant
table while other tenants stay untouched, the deletion-hook abort path, retention,
and the cron-secret ops endpoints."""
from __future__ import annotations

import io
import json
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("ADPILOT_PUBLIC_ORIGIN", raising=False)
    monkeypatch.delenv("ADPILOT_GALLERY_DIR", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    return app


def _tenant(app, email):
    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": email, "password": "password1", "name": "N"})
    assert r.status_code == 200, r.text
    return c, r.json()["accountId"]


def _seed(aid: str) -> str:
    """A brand, a record with a secret, a sealed value and one image for ``aid``."""
    from adpilot import gallery
    from adpilot.models import BrandProfile
    from adpilot.store import get_store

    s = get_store()
    s.save_brand(BrandProfile(slug="acme", name="Acme", url="https://acme.example"), account_id=aid)
    s.put_record("posts", "p1", {"text": "hello"}, aid)
    s.put_record("connections", "meta", {"platform": "meta", "accessToken": "EAAsecret-token-value",
                                         "pageName": "Acme"}, aid)
    s.put_record("creative_docs", "d1", {"title": "doc", "apiKey": "v1:k1:c2VhbGVk"}, aid)
    mid, _url = gallery.save(PNG, account_id=aid)
    return mid


@pytest.fixture
def app(monkeypatch, tmp_path):
    return _fresh(monkeypatch, tmp_path)


def _export(client) -> dict:
    """Start an export, run the queue, return the finished job record."""
    from adpilot import jobs

    r = client.post("/account/export")
    assert r.status_code == 202, r.text
    st = r.json()
    assert st["status"] == "queued" and st["downloadUrl"] is None and st["statusUrl"].startswith("/jobs/")
    assert jobs.run_pending(limit=5)["ran"] >= 1
    j = client.get(st["statusUrl"]).json()
    return j


def test_export_zip_contains_data_and_media_but_no_secrets(app):
    _admin, _ = _tenant(app, "admin@x.com")
    owner, aid = _tenant(app, "o@acme.com")
    mid = _seed(aid)
    j = _export(owner)
    assert j["status"] == "succeeded", j
    res = j["result"]
    assert res["files"] == 1 and res["truncated"] is False and res["downloadUrl"].startswith("/account/export/x")
    h = owner.head(res["downloadUrl"])
    assert h.status_code == 200 and h.headers["content-type"] == "application/zip" and h.content == b""
    r = owner.get(res["downloadUrl"])
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/zip"
    assert "no-store" in r.headers["cache-control"]
    assert r.headers["content-disposition"].startswith('attachment; filename="adpilot-export-')
    assert r.headers["x-content-type-options"] == "nosniff"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    assert {"data.json", "README.txt", f"media/{mid}.png"} <= names
    assert z.read(f"media/{mid}.png") == PNG
    readme = z.read("README.txt").decode()
    assert "AI-generated content" in readme and "provenance" in readme and "digitalSourceType" in readme
    raw = z.read("data.json").decode()
    data = json.loads(raw)
    assert data["workspace"]["id"] == aid
    assert [b["slug"] for b in data["brands"]] == ["acme"]
    assert data["records"]["posts"][0]["text"] == "hello"
    assert data["users"][0]["email"] == "o@acme.com"
    # secrets never leave
    assert "EAAsecret" not in raw and "pbkdf2" not in raw.lower() and "c2VhbGVk" not in raw
    assert data["records"]["connections"][0]["accessToken"] == "[withheld]"
    assert data["records"]["creative_docs"][0]["apiKey"] == "[encrypted, withheld]"
    assert "password" not in data["users"][0]
    # the export is not visible to another workspace, and never served before it is ready
    other, _oid = _tenant(app, "o@globex.com")
    assert other.get(res["downloadUrl"]).status_code == 404
    assert owner.get("/account/export/x" + "0" * 24).status_code == 404
    assert owner.get("/account/export/../etc/passwd").status_code in (404, 422)


def test_export_is_owner_only_and_rate_limited(app):
    _tenant(app, "admin@x.com")
    owner, aid = _tenant(app, "o@acme.com")
    assert TestClient(app).post("/account/export").status_code == 401
    assert TestClient(app).get("/account/export/x" + "a" * 24).status_code == 401
    for _ in range(3):
        assert owner.post("/account/export").status_code == 202
    assert owner.post("/account/export").status_code == 429


def test_export_not_ready_expired_and_purged(app, monkeypatch):
    from adpilot import gdpr

    _tenant(app, "admin@x.com")
    owner, aid = _tenant(app, "o@acme.com")
    _seed(aid)
    st = owner.post("/account/export").json()
    assert owner.get(st["downloadUrl"] or f"/account/export/{st['id']}").status_code == 409   # queued, not ready
    j = _export(owner)                                                   # runs both queued exports
    url = j["result"]["downloadUrl"]
    assert owner.get(url).status_code == 200
    # the spool file disappears (another container instance served the download): it is
    # restored from durable storage when the store has one, otherwise reported gone
    path = gdpr._spool() / (url.rsplit("/", 1)[1] + ".zip")
    path.unlink()
    rec = gdpr.get_export(aid, url.rsplit("/", 1)[1])
    expect = 200 if rec.get("storageId") else 410
    assert owner.get(url).status_code == expect
    # past its day the export is gone and the purge removes the record
    monkeypatch.setattr(gdpr.time, "time", lambda: rec["createdAt"] + gdpr.EXPORT_TTL_S + 5)
    assert owner.get(url).status_code == 410
    assert gdpr.purge_exports() >= 1
    assert owner.get(url).status_code == 404


def test_house_workspace_can_export_but_not_erase(app):
    from adpilot import gdpr

    from adpilot.store.records import HOUSE

    admin, _ = _tenant(app, "admin@x.com")           # the first signup is the operator's (house) workspace
    j = _export(admin)
    assert j["status"] == "succeeded"
    r = admin.get(j["result"]["downloadUrl"])
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    data = json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("data.json"))
    assert data["workspace"]["id"] == HOUSE
    with pytest.raises(gdpr.GdprError):
        gdpr.erase_account(HOUSE)


def test_export_zip_helper_still_builds_in_memory(app):
    from adpilot import gdpr

    _tenant(app, "admin@x.com")
    _owner, aid = _tenant(app, "o@acme.com")
    mid = _seed(aid)
    z = zipfile.ZipFile(io.BytesIO(gdpr.export_zip(aid)))
    assert f"media/{mid}.png" in z.namelist()


def test_erase_removes_only_that_tenant(app):
    from adpilot import accounts, gallery, users
    from adpilot.store import get_store
    from adpilot.store.records import PLATFORM

    _tenant(app, "admin@x.com")
    a, aid_a = _tenant(app, "a@a.com")
    b, aid_b = _tenant(app, "b@b.com")
    mid_a, mid_b = _seed(aid_a), _seed(aid_b)
    r = a.request("DELETE", "/account", json={"password": "password1", "confirm": "DELETE"})
    assert r.status_code == 200, r.text
    rep = r.json()["report"]
    assert rep["users"] == 1 and rep["media_blobs"] >= 1
    s = get_store()
    users.invalidate()
    accounts.invalidate()
    # tenant A is gone everywhere
    assert users.get_user("a@a.com") is None
    assert s.list_brands(account_id=aid_a) == []
    assert s.list_records("posts", aid_a) == [] and s.list_records("media", aid_a) == []
    assert gallery.load_image(mid_a) is None
    assert s.get_record(gallery.OWNER_COLLECTION, mid_a, PLATFORM) is None
    assert not accounts.get_tenant(aid_a)
    # the session cookie is dead too
    assert a.get("/auth/me").status_code == 401
    # tenant B is untouched
    assert users.get_user("b@b.com") is not None
    assert [x.slug for x in s.list_brands(account_id=aid_b)] == ["acme"]
    assert len(s.list_records("posts", aid_b)) == 1
    assert gallery.load_image(mid_b) == PNG
    assert b.get("/auth/me").status_code == 200
    # an audit trace without personal data
    audit = s.list_records("audit_log", PLATFORM)
    assert audit and "a@a.com" not in json.dumps(audit) and aid_a not in json.dumps(audit)


def test_erase_requires_password_and_confirmation(app):
    _tenant(app, "admin@x.com")
    a, _aid = _tenant(app, "a@a.com")
    assert a.request("DELETE", "/account", json={"password": "password1"}).status_code == 400
    assert a.request("DELETE", "/account", json={"password": "wrong-pass", "confirm": "DELETE"}).status_code in (400, 401, 403)
    assert a.get("/auth/me").status_code == 200


def test_platform_admin_cannot_self_erase(app):
    admin, _ = _tenant(app, "admin@x.com")
    r = admin.request("DELETE", "/account", json={"password": "password1", "confirm": "DELETE"})
    assert r.status_code in (400, 403)


def test_deletion_hook_failure_aborts_before_anything_is_deleted(app, monkeypatch):
    from adpilot import gdpr, users
    from adpilot.store import get_store

    _tenant(app, "admin@x.com")
    a, aid = _tenant(app, "a@a.com")
    _seed(aid)
    called = []

    def boom(account_id):
        called.append(account_id)
        raise RuntimeError("stripe down")

    monkeypatch.setattr(gdpr, "_DELETION_HOOKS", [("billing", boom)])
    r = a.request("DELETE", "/account", json={"password": "password1", "confirm": "DELETE"})
    assert r.status_code == 409
    assert called == [aid]
    users.invalidate()
    assert users.get_user("a@a.com") is not None
    assert len(get_store().list_brands(account_id=aid)) == 1


def test_stripe_hook_is_called_when_billing_is_installed(app, monkeypatch):
    import sys
    import types

    from adpilot import gdpr

    seen = []
    mod = types.ModuleType("adpilot.payments.stripe_billing")
    mod.cancel_for_deleted_account = lambda aid: seen.append(aid)
    pkg = sys.modules.get("adpilot.payments") or types.ModuleType("adpilot.payments")
    monkeypatch.setitem(sys.modules, "adpilot.payments", pkg)
    monkeypatch.setitem(sys.modules, "adpilot.payments.stripe_billing", mod)
    monkeypatch.setattr(pkg, "stripe_billing", mod, raising=False)
    _tenant(app, "admin@x.com")
    _a, aid = _tenant(app, "a@a.com")
    gdpr.erase_account(aid, actor="test")
    assert seen == [aid]


def test_erasure_refuses_a_stripe_customer_without_a_cancel_hook(app, monkeypatch):
    """No billing module installed: a workspace that is a Stripe customer is not
    erased (its subscription could not be cancelled); one that is not, is."""
    import sys

    from adpilot import gdpr, users
    from adpilot.store import get_store

    monkeypatch.setitem(sys.modules, "adpilot.payments", None)      # import fails
    _tenant(app, "admin@x.com")
    _a, aid = _tenant(app, "a@a.com")
    s = get_store()
    sub = s.get_subscription(aid)
    assert sub is not None
    s.save_subscription({**sub, "stripeCustomerId": "cus_test123"})
    with pytest.raises(gdpr.GdprError) as ei:
        gdpr.erase_account(aid, actor="test")
    assert ei.value.status_code == 409
    assert users.get_user("a@a.com") is not None                   # nothing was deleted
    s.save_subscription({**s.get_subscription(aid), "stripeCustomerId": None})
    _b, bid = _tenant(app, "b@b.com")
    gdpr.erase_account(bid, actor="test")
    assert users.get_user("b@b.com") is None


def test_admin_delete_cascades(app):
    from adpilot import users
    from adpilot.store import get_store

    admin, _ = _tenant(app, "admin@x.com")
    _a, aid = _tenant(app, "a@a.com")
    _seed(aid)
    r = admin.delete(f"/admin/api/accounts/{aid}")
    assert r.status_code == 200, r.text
    users.invalidate()
    assert users.get_user("a@a.com") is None
    assert get_store().list_records("posts", aid) == []


def test_house_workspace_cannot_be_erased(app):
    from adpilot import gdpr

    with pytest.raises(gdpr.GdprError):
        gdpr.erase_account("default")
    with pytest.raises(gdpr.GdprError):
        gdpr.erase_account("__platform__")


def test_retention_deletes_old_media_only(app, monkeypatch):
    from adpilot import gallery, gdpr
    from adpilot.store import get_store

    _tenant(app, "admin@x.com")
    _a, aid = _tenant(app, "a@a.com")
    old, _ = gallery.save(PNG, account_id=aid)
    s = get_store()
    rec = s.get_record("media", old, aid)
    # age the record: rewrite with an old updatedAt
    import adpilot.store.records as recmod

    real_stamp = recmod.stamp
    monkeypatch.setattr(recmod, "stamp", lambda d, r, a: {**real_stamp(d, r, a), "updatedAt": time.time() - 40 * 86400})
    s.put_record("media", old, {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}, aid)
    monkeypatch.setattr(recmod, "stamp", real_stamp)
    new, _ = gallery.save(PNG, account_id=aid)
    assert gdpr.run_retention()["media_deleted"] == 0          # off by default
    monkeypatch.setenv("ADPILOT_MEDIA_RETENTION_DAYS", "30")
    out = gdpr.run_retention()
    assert out["media_deleted"] == 1
    assert gallery.load_image(old) is None and gallery.load_image(new) == PNG


def test_maintenance_and_readyz_need_the_cron_secret(app, monkeypatch):
    c = TestClient(app)
    assert c.post("/ops/maintenance/run").status_code == 503          # not configured
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "s3cret-cron-value")
    assert c.post("/ops/maintenance/run").status_code == 401
    assert c.post("/ops/maintenance/run", headers={"x-cron-secret": "nope"}).status_code == 401
    r = c.post("/ops/maintenance/run", headers={"x-cron-secret": "s3cret-cron-value"})
    assert r.status_code == 200, r.text
    assert c.get("/ops/readyz").status_code == 401
    r = c.get("/ops/readyz", headers={"x-cron-secret": "s3cret-cron-value"})
    assert r.status_code == 200
    body = r.json()
    assert "backend_key_configured" in body and "ready" in body
    assert "s3cret" not in r.text


def test_retention_reaches_old_media_behind_newer_media_of_other_tenants(app, monkeypatch):
    """Lists are newest-first and capped: old media of one tenant must not stay
    forever because other tenants have more recent media than the cap."""
    import adpilot.store.records as recmod
    from adpilot import gallery, gdpr
    from adpilot.store import get_store

    _tenant(app, "admin@x.com")
    _a, aid_a = _tenant(app, "a@a.com")
    _b, aid_b = _tenant(app, "b@b.com")
    s = get_store()
    real_stamp = recmod.stamp
    monkeypatch.setattr(recmod, "stamp", lambda d, r, a: {**real_stamp(d, r, a), "updatedAt": time.time() - 40 * 86400})
    old, _ = gallery.save(PNG, account_id=aid_a)
    monkeypatch.setattr(recmod, "stamp", real_stamp)
    for i in range(5):                       # newer than the old one, more than the cap
        s.put_record("media", f"{i:032x}", {"kind": "image", "bytes": 1}, aid_b)
    monkeypatch.setattr(recmod, "MAX_LIMIT", 3)
    monkeypatch.setenv("ADPILOT_MEDIA_RETENTION_DAYS", "30")
    out = gdpr.run_retention()
    assert out["media_deleted"] == 1, out
    assert gallery.load_image(old) is None
    assert s.get_record("media", old, aid_a) is None
    assert len(s.list_records("media", aid_b, limit=3)) == 3      # the new ones stay


def test_staging_proofs_require_operator_and_do_not_return_keys(app, monkeypatch):
    from adpilot.staging_access import staging_config_proofs

    c = TestClient(app)
    settings = {"ADPILOT_CRON_SECRET": "operator-only", "ADPILOT_PLACES_KEY": "dummy-key"}
    for k, v in settings.items():
        monkeypatch.setenv(k, v)
    headers = {"x-cron-secret": settings["ADPILOT_CRON_SECRET"]}
    monkeypatch.setenv("ADPILOT_STAGE", "production")
    assert "staging_config" not in c.get("/ops/readyz", headers=headers).json()
    monkeypatch.setenv("ADPILOT_STAGE", "staging")
    assert c.get("/ops/readyz").status_code == 401
    result = c.get("/ops/readyz", headers=headers)
    assert result.json()["staging_config"]["PLACES_KEY"] == staging_config_proofs(settings)["PLACES_KEY"]
    assert all(value not in result.text for value in settings.values())
