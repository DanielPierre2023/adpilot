import json
import httpx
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
    monkeypatch.setenv("ADPILOT_CF_LAYOUT_TOKEN", "T" * 40)
    monkeypatch.setenv("ADPILOT_CF_LAYOUT_ACCOUNT", "a" * 32)
    return web


def test_gates(pilot, monkeypatch):
    assert not cf.config("default", {"role": "editor"})
    assert not cf.config(pilot.aid, {"role": "owner"})
    assert pilot.owner.post("/browser-runs", json=RUN).status_code == 503
    assert cf.config("default", {"role": "owner"})
    monkeypatch.setenv("ADPILOT_CF_LAYOUT_PILOT", "0")
    assert not cf.config("default", {"role": "owner"})


@pytest.mark.parametrize(
    "case", ["success", "missing", "invalid", "timeout", "redirect", "cancel"]
)
def test_dispatch(pilot, monkeypatch, case):
    sent = []

    def post(self, url, headers, json):
        sent.append(url)
        assert (
            url
            == "https://api.cloudflare.com/client/v4/accounts/"
            + "a" * 32
            + "/browser-run/script?keep_alive=10000"
        )
        assert json["timeout"] == 15000 and json["library"] == "playwright"
        assert "tracker()" not in json["code"] and "T" * 40 not in json["code"]
        if case == "timeout":
            raise httpx.ReadTimeout("test")
        if case == "redirect":
            return httpx.Response(307)
        if case == "cancel":
            job = cf.browser.load("default")[1][-1]
            cf.browser.cancel(
                "default", job["id"], {"id": job["actor"], "role": "owner"}
            )
        rows = [
            dict(
                width=w,
                overflow=False,
                headings=1,
                missing_alt=1,
                main=True,
                title=True,
            )
            for w in [390, 1440]
        ]
        if case == "invalid":
            rows[0]["extra"] = "private"
        return httpx.Response(
            200, json={"success": True, "result": rows if case != "missing" else None}
        )

    real = httpx.Client.post
    monkeypatch.setattr(
        httpx.Client,
        "post",
        lambda self, url, *a, **kw: (
            post(self, url, **kw)
            if str(url).startswith("https://api.cloudflare.com")
            else real(self, url, *a, **kw)
        ),
    )

    def run():
        return pilot.admin.post("/browser-runs", json=RUN)

    res = run()
    assert res.status_code == (409 if case == "cancel" else 202), res.text
    data = run().json()
    assert data["status"] == {"success": "completed", "cancel": "cancelled"}.get(
        case, "failed"
    )
    assert len(sent) == 1
    assert (
        pilot.admin.post(
            "/browser-runs", json=dict(RUN, request_id="browser-0002")
        ).status_code
        == 429
    )
    assert len(cf.browser.load("default")[1]) == 1


def test_limit_and_rollover(pilot):
    from fastapi import HTTPException

    for i in range(10):
        cf.common.commit("default", [cf.reservation("default", 1800000000 + 100 * i)])
    with pytest.raises(HTTPException) as exc:
        cf.reservation("default", 1800002000)
    assert exc.value.status_code == 429
    cf.common.commit("default", [cf.reservation("default", 1800000000 + 32 * 86400)])
