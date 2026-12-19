import json
import pytest
from test_intel_api import tenants

URL = "/brands/shop/intel/export"
BODY = {"rights_confirmed": True}


@pytest.fixture
def site(tenants, monkeypatch):
    from adpilot import netguard

    monkeypatch.setenv("ADPILOT_INTEL_EXPORT", "*")
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", '{"*":["https://shop.example"]}')
    calls = []
    nodes = [
        {"@type": "Product", "name": name, "sku": sku}
        for sku, name in [
            ("s1", "Salt Kiln"),
            ("s2", "Reed Press"),
            ("s3", "Pine Loom"),
            ("s1", "Salt Kiln"),
            ("s4", ""),
        ]
    ]
    pages = {
        "/robots.txt": (200, "User-agent: *\nAllow: /"),
        "/": (
            200,
            '<script type="application/ld+json">' + json.dumps(nodes) + "</script>",
        ),
    }

    def fetch(url, **kw):
        assert kw["follow_redirects"] is False
        assert url.startswith("https://shop.example/")
        path = url[len("https://shop.example") :]
        calls.append(path)
        status, content = pages[path]
        return netguard.SafeResponse(status, {}, content.encode(), url)

    monkeypatch.setattr(netguard, "safe_get", fetch)
    return *tenants, pages, calls


def test_export(site):
    a, b, pages, calls = site
    assert b.post(URL, json=BODY).status_code == 404
    assert a.post(URL, json={"rights_confirmed": False}).status_code == 422
    assert not calls
    r = a.post(URL, json=BODY)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["counts"] == dict(inputs=5, accepted=3, rejected=2)
    assert [x["reason"] for x in data["rejections"]] == ["duplicate", "missing_name"]
    assert (
        data["records"][0]["provenance"]["name"]["source_url"]
        == "https://shop.example/"
    )
    assert data["records"] == a.post(URL, json=BODY).json()["records"]
    assert a.get("/brands/shop/intel").json().get("products") is None


@pytest.mark.parametrize(
    "robots,status",
    [
        ((200, "User-agent: *\nDisallow: /"), 403),
        ((403, ""), 403),
        ((302, ""), 403),
        ((429, ""), 403),
    ],
)
def test_stop_before_content(site, robots, status):
    a, b, pages, calls = site
    pages["/robots.txt"] = robots
    assert a.post(URL, json=BODY).status_code == status
    assert calls == ["/robots.txt"]


def test_export_bounds(site, monkeypatch):
    a, b, pages, calls = site
    assert a.post(URL, json={**BODY, "paths": ["//foreign.test"]}).status_code == 422
    assert a.post(URL, json={**BODY, "paths": ["/x"] * 6}).status_code == 422
    assert not calls
    pages["/robots.txt"] = (404, "")
    pages["/a"] = (403, "")
    assert a.post(URL, json={**BODY, "paths": ["/a", "/b"]}).status_code == 403
    assert calls == ["/robots.txt", "/a"]
    monkeypatch.delenv("ADPILOT_EXPORT_ORIGINS")
    assert a.post(URL, json=BODY).status_code == 403


def test_export_rechecks_authorized_origin_and_tenant_flag(site, monkeypatch):
    a, b, pages, calls = site
    assert a.get(URL).json() == {"enabled": True, "origin": "https://shop.example"}
    assert (
        a.post(URL, json={**BODY, "origin": "https://other.example"}).status_code == 409
    )
    monkeypatch.delenv("ADPILOT_INTEL_EXPORT")
    assert a.get(URL).json() == {"enabled": False}
    assert a.post(URL, json=BODY).status_code == 404
    assert calls == []


def test_origin_withdrawn_while_reading_first_product(site, monkeypatch):
    from adpilot.brand import export

    a, _, pages, calls = site
    fetch = export.fetch

    def withdraw(url, *args, **kwargs):
        result = fetch(url, *args, **kwargs)
        if url.endswith("/"):
            monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
        return result

    monkeypatch.setattr(export, "fetch", withdraw)
    result = a.post(URL, json=dict(BODY, paths=["/", "/another"]))
    assert result.status_code == 403
    assert calls == ["/robots.txt", "/"]
    assert "Salt Kiln" not in result.text
