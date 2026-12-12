"""Legacy (unowned) media migration: every tenant's references are bound to that tenant
(idempotent, resumable), /ops/readyz reports how many legacy references remain, and the
server stops serving unowned media once a complete run reports 0 (or the flag is 0)."""
from __future__ import annotations

import io
import json
import secrets

import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (4, 4), (1, 2, 3)).save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", "https://app.example")
    monkeypatch.delenv("ADPILOT_SERVE_LEGACY_MEDIA", raising=False)
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "cron-test-secret")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import media_migrate

    media_migrate.invalidate()
    from adpilot.api.app import app

    def signup(email):
        c = TestClient(app, base_url="https://testserver")
        r = c.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200, r.text
        c.account = r.json()["accountId"]
        return c

    admin = signup("admin@x.com")
    acme, globex = signup("a@acme.com"), signup("b@globex.com")
    yield admin, acme, globex, TestClient(app, base_url="https://testserver")
    media_migrate.invalidate()


def _legacy_file(ext="png") -> str:
    from adpilot import gallery

    mid = secrets.token_hex(16)
    (gallery._dir() / f"{mid}.{ext}").write_bytes(_png() if ext == "png" else b"\x00\x00\x00\x18ftypmp42")
    return mid


def _seed(acme, globex):
    """acme refers to img_a and vid_a, globex to img_g, both to shared; one dangling ref."""
    from adpilot.store import get_store

    s = get_store()
    ids = {"img_a": _legacy_file(), "vid_a": _legacy_file("mp4"), "img_g": _legacy_file(),
           "shared": _legacy_file(), "orphan": _legacy_file(), "gone": secrets.token_hex(16)}
    s.put_record("posts", "p1", {"image_url": f"/gallery/{ids['img_a']}.png",
                                 "video": {"url": f"/video/file/{ids['vid_a']}"},
                                 "extra": f"/gallery/{ids['shared']}"}, acme.account)
    s.put_record("creative_docs", "d1", {"layers": [{"src": f"https://app.example/gallery/{ids['img_g']}"},
                                                   {"id": ids["shared"], "type": "image"},
                                                   {"image_id": ids["gone"]}]}, globex.account)
    return ids


def test_references_finds_every_shape():
    from adpilot import media_migrate

    a, b, c, d, e = (secrets.token_hex(16) for _ in range(5))
    refs = media_migrate.references({"x": [f"see /gallery/{a}.png", {"u": f"https://h/video/file/{b}"}],
                                     "m": f"/m/jpeg/{c}?exp=1&sig=z", "image_id": d,
                                     "items": [{"id": e, "type": "video"}], "id": "notmedia", "n": 3})
    assert refs == {a: "image", b: "video", c: "image", d: "image", e: "video"}
    assert media_migrate.references({"layer": {"id": "abcdefghij", "type": "text"}}) == {}


def test_migration_claims_reports_and_turns_legacy_serving_off(env):
    from adpilot import gallery, media_migrate

    _admin, acme, globex, anon = env
    ids = _seed(acme, globex)
    hdr = {"x-cron-secret": "cron-test-secret"}
    rz = anon.get("/ops/readyz", headers=hdr).json()["legacy_media"]
    assert rz["remaining"] is None and rz["complete"] is False and rz["serving"] is True
    # before: any signed-in user reads another tenant's legacy media
    assert globex.get(f"/gallery/{ids['img_a']}.png").status_code == 200

    dry = media_migrate.run(dry_run=True)
    assert dry["claimed"] == 3 and dry["conflicts"] == 1 and dry["missing"] == 1 and dry["remaining"] == 4
    assert gallery.owner_of(ids["img_a"]) is None and media_migrate.status() is None   # nothing written

    out = media_migrate.run()
    assert out["complete"] is True and out["claimed"] == 3 and out["remaining"] == 1 and out["missing"] == 1
    assert gallery.owner_of(ids["img_a"]) == acme.account and gallery.owner_of(ids["vid_a"]) == acme.account
    assert gallery.owner_of(ids["img_g"]) == globex.account
    assert gallery.owner_of(ids["shared"]) is None                       # conflict: left for the operator
    assert [c["media_id"] for c in media_migrate.conflicts()] == [ids["shared"]]
    # the stored reference now goes through the owner check
    assert acme.get(f"/gallery/{ids['img_a']}.png").status_code == 200
    assert globex.get(f"/gallery/{ids['img_a']}.png").status_code == 404
    assert acme.get("/account/export").status_code == 200
    rz = anon.get("/ops/readyz", headers=hdr).json()["legacy_media"]
    assert rz["remaining"] == 1 and rz["serving"] is True                 # one left: still served
    assert globex.get(f"/gallery/{ids['orphan']}.png").status_code == 200

    media_migrate.assign(ids["shared"], acme.account)
    rz = anon.get("/ops/readyz", headers=hdr).json()["legacy_media"]
    assert rz["remaining"] == 0 and rz["complete"] is True and rz["serving"] is False
    assert gallery.legacy_media_served() is False
    # 0 remaining: unowned media is no longer served even though the flag is unset (default 1)
    assert globex.get(f"/gallery/{ids['orphan']}.png").status_code == 404
    assert acme.get(f"/gallery/{ids['shared']}.png").status_code == 200

    again = media_migrate.run()                                          # idempotent
    assert again["this_run"]["claimed"] == 0 and again["remaining"] == 0 and again["claimed"] == 3


def test_assign_refuses_owned_media(env):
    from adpilot import media_migrate

    _admin, acme, globex, _anon = env
    ids = _seed(acme, globex)
    media_migrate.run()
    with pytest.raises(ValueError):
        media_migrate.assign(ids["img_a"], globex.account)


def test_flag_zero_stops_legacy_serving_without_a_migration(env, monkeypatch):
    _admin, _acme, globex, _anon = env
    mid = _legacy_file()
    assert globex.get(f"/gallery/{mid}.png").status_code == 200
    monkeypatch.setenv("ADPILOT_SERVE_LEGACY_MEDIA", "0")
    assert globex.get(f"/gallery/{mid}.png").status_code == 404


def test_migration_is_resumable(env, monkeypatch):
    from adpilot import gallery, media_migrate

    _admin, acme, globex, _anon = env
    ids = _seed(acme, globex)
    first = media_migrate.run(max_tenants=1)
    assert first["complete"] is False and first["done"] == 1
    assert media_migrate.status() is None and gallery.owner_of(ids["img_a"]) is None   # no claim mid-scan
    # an interruption on the next tenant keeps the finished ones
    real = media_migrate.tenant_references
    calls = []

    def flaky(aid):
        calls.append(aid)
        if len(calls) == 2:
            raise RuntimeError("interrupted")
        return real(aid)

    monkeypatch.setattr(media_migrate, "tenant_references", flaky)
    with pytest.raises(RuntimeError):
        media_migrate.run()
    monkeypatch.setattr(media_migrate, "tenant_references", lambda aid: (calls.append(aid), real(aid))[1])
    calls.clear()
    out = media_migrate.run()
    assert out["complete"] is True and out["claimed"] == 3
    tenants = media_migrate.tenants()
    assert len(calls) == len(tenants) - 2                                 # resumed: done tenants skipped
    assert gallery.owner_of(ids["img_g"]) == globex.account


def test_owner_index_read_failure_does_not_make_media_legacy(env, monkeypatch):
    """Regression: owner_of() returned None when the store read failed, so can_access
    treated every id as legacy media and served it to any signed-in user."""
    from adpilot import gallery

    _admin, acme, _globex, _anon = env
    r = acme.post("/media/upload", json={"image": "data:image/png;base64," + __import__("base64").b64encode(_png()).decode()})
    mid = gallery.clean_id(r.json()["url"].rsplit("/", 1)[1])
    assert gallery.can_access(mid, acme.account)

    class Broken:
        def get_record(self, *a, **k):
            raise ConnectionError("store down")

    monkeypatch.setattr("adpilot.store.get_store", lambda *a, **k: Broken())
    assert gallery.can_access(mid, "someone-else") is False
    assert gallery.can_access(mid, acme.account) is False                 # fail closed
    with pytest.raises(gallery.OwnerLookupError):
        gallery.owner_lookup(mid)


def test_ops_migrate_endpoint_needs_the_cron_secret(env):
    _admin, acme, globex, anon = env
    _seed(acme, globex)
    assert anon.post("/ops/legacy-media/migrate").status_code == 401
    assert acme.post("/ops/legacy-media/migrate", json={}).status_code == 401
    hdr = {"x-cron-secret": "cron-test-secret"}
    r = anon.post("/ops/legacy-media/migrate", json={"dry_run": True}, headers=hdr)
    assert r.status_code == 200 and r.json()["remaining"] == 4
    r = anon.post("/ops/legacy-media/migrate", json={"max_tenants": 500}, headers=hdr)
    assert r.status_code == 200 and r.json()["complete"] is True and r.json()["remaining"] == 1


def test_script_dry_run_and_status(env, capsys):
    import importlib.util
    from pathlib import Path

    _admin, acme, globex, _anon = env
    _seed(acme, globex)
    path = Path(__file__).resolve().parents[1] / "scripts" / "migrate_legacy_media.py"
    spec = importlib.util.spec_from_file_location("migrate_legacy_media", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["remaining"] == 4
    assert mod.main([]) == 2                                              # complete, one conflict left
    capsys.readouterr()
    assert mod.main(["--status"]) == 2
    st = json.loads(capsys.readouterr().out)
    assert st["remaining"] == 1 and st["serving"] is True
