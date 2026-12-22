import json

import pytest
from test_webtools import web, env, _brand, ORIGIN, RUN  # noqa: F401
from adpilot.webtools import cloud_browser as cf


@pytest.fixture
def pilot(web, monkeypatch):
    _brand(web.admin, "acme")
    monkeypatch.setenv(
        "ADPILOT_WEB_TOOLS",
        json.dumps({aid: ["browser"] for aid in ("default", web.aid)}),
    )
    monkeypatch.setenv(
        "ADPILOT_EXPORT_ORIGINS", json.dumps({"default": [ORIGIN], web.aid: [ORIGIN]})
    )
    monkeypatch.delenv("ADPILOT_BROWSER_KEYS")
    monkeypatch.setenv("ADPILOT_CF_LAYOUT_PILOT", "1")
    monkeypatch.setenv("ADPILOT_CRON_SECRET", "c" * 40)
    return web


def test_gates(pilot, monkeypatch):
    assert not cf.config("default", {"role": "editor"})
    assert not cf.config(pilot.aid, {"role": "owner"})
    assert pilot.owner.post("/browser-runs", json=RUN).status_code == 503
    assert cf.config("default", {"role": "owner"})
    monkeypatch.setenv("ADPILOT_CF_LAYOUT_PILOT", "0")
    assert not cf.config("default", {"role": "owner"})


@pytest.mark.parametrize(
    "case", ["success", "missing", "invalid", "cancel", "revoked", "oversized"]
)
def test_dispatch(pilot, monkeypatch, case):
    admin = pilot.admin
    headers = {"X-Cron-Secret": "c" * 40}

    def run():
        return admin.post("/browser-runs", json=RUN)

    res = run()
    assert res.status_code == 202, res.text
    data = res.json()
    assert data["dispatch_layout"]
    rid = data["id"]
    path = "/browser-runs/" + rid
    assert "dispatch_layout" not in run().json()
    assert admin.post(path + "/internal-claim").status_code == 401
    assert (
        admin.post(
            "/browser-runs", json=dict(RUN, request_id="browser-0002")
        ).status_code
        == 429
    )
    assert len(cf.browser.load("default")[1]) == 1
    if case == "oversized":
        monkeypatch.setattr(cf.common, "read_page", lambda *a: "a" * 200000)
    if case == "revoked":
        monkeypatch.setenv("ADPILOT_WEB_TOOLS", "{}")
    claim = admin.post(path + "/internal-claim", headers=headers)
    if case in ("oversized", "revoked"):
        assert claim.status_code == (422 if case == "oversized" else 403)
        assert "code" not in claim.json()
        return
    assert claim.status_code == 200, claim.text
    assert "tracker()" not in claim.json()["code"]
    assert admin.post(path + "/internal-claim", headers=headers).status_code == 409
    lease = claim.json()["lease"]
    rows = [
        dict(width=w, overflow=False, headings=1, missing_alt=1, main=True, title=True)
        for w in [390, 1440]
    ]

    def finish(checks):
        return admin.post(
            path + "/internal-finish", headers=headers, json=dict(lease, checks=checks)
        )

    if case == "cancel":
        assert admin.post(path + "/cancel").status_code == 200
        assert finish(None).status_code == 409
        return
    if case == "invalid":
        rows[0]["extra"] = "private"
        assert finish(rows).status_code == 422
    assert finish(rows if case == "success" else None).status_code == 200
    assert admin.get(path).json()["status"] == (
        "completed" if case == "success" else "failed"
    )
    assert finish(None).status_code == 409


def test_limit_and_rollover(pilot):
    from fastapi import HTTPException

    for i in range(10):
        cf.common.commit("default", [cf.reservation("default", 1800000000 + 100 * i)])
    with pytest.raises(HTTPException) as exc:
        cf.reservation("default", 1800002000)
    assert exc.value.status_code == 429
    cf.common.commit("default", [cf.reservation("default", 1800000000 + 32 * 86400)])
