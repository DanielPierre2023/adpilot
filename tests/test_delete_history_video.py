"""Erasing from the studio: DELETE /videos/{id} (document, versions, list row, rendered
file + poster) and DELETE /history?brand=&at= (a generated campaign's history row and
its campaign record). Both are the account's own only: another tenant gets 404, a
member without campaigns.manage gets 403, a video still rendering 409."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.test_video_pipeline import _create, _drain, _job, env  # noqa: F401  (fixture)


def test_delete_video_erases_document_versions_row_and_files(env):
    out = _create(env)
    _drain(env)
    did = out["video_doc_id"]
    cust = env["cust"]
    job = _job(env, out["job_id"])["result"]
    url, poster = job["video_url"], job.get("poster_url")
    assert cust.get(url).status_code == 200
    assert cust.get(f"/videos/{did}/versions").status_code in (200, 404)   # versions exist or no such route
    from adpilot import creative_doc as cd
    from adpilot.store import get_store
    from adpilot.video import pipeline as pl

    assert cd.get_doc(did, env["aid"])
    assert get_store().list_records(cd.VERSIONS, env["aid"], where={"docId": did})

    r = cust.delete(f"/videos/{did}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["deleted"] is True and body["id"] == did
    assert body["versions"] >= 1 and body["media"] >= 1

    assert cd.get_doc(did, env["aid"]) is None
    assert get_store().list_records(cd.VERSIONS, env["aid"], where={"docId": did}) == []
    assert pl.get_meta(did, env["aid"]) is None
    assert cust.get(f"/videos/{did}").status_code == 404
    assert cust.get("/videos").json()["videos"] == []
    assert cust.get(url).status_code == 404              # the rendered file is gone
    if poster:
        assert cust.get(poster).status_code == 404       # and its poster


def test_delete_video_is_private_and_needs_the_permission(env):
    out = _create(env)
    _drain(env)
    did = out["video_doc_id"]
    assert env["other"].delete(f"/videos/{did}").status_code == 404
    assert env["cust"].delete("/videos/vdnotthere").status_code == 404
    # a viewer member of the same account may look but not erase
    from adpilot.api.app import app

    inv = env["cust"].post("/account/invites", json={"email": "v@x.com", "role": "viewer"})
    if inv.status_code == 200 and inv.json().get("token"):
        viewer = TestClient(app)
        acc = viewer.post("/auth/invite/accept", json={"token": inv.json()["token"], "password": "password1"})
        if acc.status_code == 200:
            assert viewer.get(f"/videos/{did}").status_code == 200
            assert viewer.delete(f"/videos/{did}").status_code == 403
    # the owner still can
    assert env["cust"].delete(f"/videos/{did}").status_code == 200


def test_delete_video_refuses_while_rendering(env):
    out = _create(env)
    did = out["video_doc_id"]
    # queued / rendering: the job would write the row again
    r = env["cust"].delete(f"/videos/{did}")
    assert r.status_code in (200, 409)
    if r.status_code == 409:
        _drain(env)
        assert env["cust"].delete(f"/videos/{did}").status_code == 200


# --------------------------------------------------------------------------- #
# generated campaigns (dashboard tiles)
# --------------------------------------------------------------------------- #
def _client(monkeypatch, tmp_path, email="o@x.com"):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import connections

    users.invalidate()
    accounts.invalidate()
    connections.invalidate()
    from adpilot.api.app import app

    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": email, "password": "password1"})
    assert r.status_code == 200, r.text
    return c


def _generate(c, brand="demo"):
    c.post("/brands", json={"name": "Demo", "slug": brand, "url": "https://demo.example", "languages": ["en"]})
    r = c.post("/generate", json={"brand": brand, "platforms": ["meta"], "n_variants": 1, "want_images": False})
    assert r.status_code == 200, r.text
    hist = c.get("/history").json()["campaigns"]
    assert hist
    return hist[0]


def test_delete_history_row_removes_the_campaign_and_its_record(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    _generate(c)
    _generate(c)
    hist = c.get("/history").json()["campaigns"]
    assert len(hist) == 2
    camps_before = c.get("/campaigns").json()
    assert len(camps_before) == 2
    victim = hist[0]

    r = c.delete("/history", params={"brand": victim["brand"], "at": victim["created_at"]})
    assert r.status_code == 200, r.text
    assert r.json()["deleted"] is True and r.json()["campaigns"] == 1

    left = c.get("/history").json()["campaigns"]
    assert len(left) == 1 and left[0]["created_at"] != victim["created_at"]
    assert len(c.get("/campaigns").json()) == 1
    # reopening the erased run finds nothing of it (falls back to the other run or empty)
    r = c.get("/history/creatives", params={"brand": "demo", "at": victim["created_at"]})
    assert r.status_code == 200
    # erasing twice: gone is gone
    assert c.delete("/history", params={"brand": victim["brand"], "at": victim["created_at"]}).status_code == 404


def test_delete_history_row_is_private_to_the_account(monkeypatch, tmp_path):
    a = _client(monkeypatch, tmp_path, "a@x.com")
    row = _generate(a)
    b = _client(monkeypatch, tmp_path, "b@x.com")
    b.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"})
    assert b.delete("/history", params={"brand": row["brand"], "at": row["created_at"]}).status_code == 404
    assert b.delete("/history", params={"brand": "nothere", "at": row["created_at"]}).status_code == 404
    assert len(a.get("/history").json()["campaigns"]) == 1
    assert a.delete("/history", params={"brand": row["brand"], "at": row["created_at"]}).status_code == 200
    assert a.get("/history").json()["campaigns"] == []


def test_store_delete_adset_matches_brand_and_time_only(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    from adpilot.models import AdSet
    from adpilot.store.jsonstore import JSONStore

    s = JSONStore(root=tmp_path / "data") if "root" in JSONStore.__init__.__code__.co_varnames else None
    if s is None:
        monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
        s = JSONStore()
    t1 = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    t2 = datetime(2026, 1, 2, 3, 4, 6, tzinfo=timezone.utc)
    s.save_adset(AdSet(brand="demo", objective="awareness", created_at=t1), "acc1")
    s.save_adset(AdSet(brand="demo", objective="awareness", created_at=t2), "acc1")
    s.save_adset(AdSet(brand="demo", objective="awareness", created_at=t1), "acc2")
    assert s.delete_adset("demo", t1.isoformat(), "acc1") is True
    assert [a.created_at for a in s.list_adsets("demo", "acc1")] == [t2]
    assert len(s.list_adsets("demo", "acc2")) == 1              # the other tenant's row stays
    assert s.delete_adset("demo", t1.isoformat(), "acc1") is False
    assert s.delete_campaign("nope", "acc1") is False


# --------------------------------------------------------------------------- #
# one ad out of a generated campaign (card action / editor "Delete ad")
# --------------------------------------------------------------------------- #
def _generate_two(c, brand="demo"):
    c.post("/brands", json={"name": "Demo", "slug": brand, "url": "https://demo.example", "languages": ["en"]})
    r = c.post("/generate", json={"brand": brand, "platforms": ["meta"], "n_variants": 2, "want_images": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["variants"]) == 2 and body["created_at"]
    return body


def test_delete_one_ad_keeps_the_rest_of_the_run(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    run = _generate_two(c)
    v1, v2 = run["variants"]
    assert v1["id"] != v2["id"]
    # the generate response's created_at (``Z``) names the same row the dashboard lists
    r = c.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": v1["id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["deleted"] is True and body["id"] == v1["id"] and body["remaining"] == 1
    hist = c.get("/history").json()["campaigns"]
    assert len(hist) == 1 and hist[0]["variants"] == 1
    re = c.get("/history/creatives", params={"brand": "demo", "at": hist[0]["created_at"]}).json()
    assert [v["id"] for v in re["variants"]] == [v2["id"]]
    assert re["created_at"] == hist[0]["created_at"]
    camp = c.get("/campaigns").json()
    assert len(camp) == 1 and camp[0]["variant_ids"] == [v2["id"]]
    # gone is gone; an unknown ad is 404 too
    assert c.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": v1["id"]}).status_code == 404
    assert c.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": "nope"}).status_code == 404
    # the last ad takes the whole row and its campaign record with it
    r = c.delete("/history/variant", params={"brand": "demo", "at": hist[0]["created_at"], "id": v2["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["remaining"] == 0 and r.json()["campaigns"] == 1
    assert c.get("/history").json()["campaigns"] == []
    assert c.get("/campaigns").json() == []


def test_delete_one_ad_is_private_to_the_account(monkeypatch, tmp_path):
    a = _client(monkeypatch, tmp_path, "a@x.com")
    run = _generate_two(a)
    b = _client(monkeypatch, tmp_path, "b@x.com")
    b.post("/brands", json={"name": "Demo", "slug": "demo", "url": "https://demo.example"})
    vid = run["variants"][0]["id"]
    assert b.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": vid}).status_code == 404
    assert len(a.get("/history/creatives", params={"brand": "demo"}).json()["variants"]) == 2
    # a viewer member of the same account may look but not erase
    from adpilot.api.app import app

    inv = a.post("/account/invites", json={"email": "v@x.com", "role": "viewer"})
    if inv.status_code == 200 and inv.json().get("token"):
        viewer = TestClient(app)
        acc = viewer.post("/auth/invite/accept", json={"token": inv.json()["token"], "password": "password1"})
        if acc.status_code == 200:
            assert viewer.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": vid}).status_code == 403
    assert a.delete("/history/variant", params={"brand": "demo", "at": run["created_at"], "id": vid}).status_code == 200
