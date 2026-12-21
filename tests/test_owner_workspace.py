"""Platform administrator and a newly registered owner have distinct workspaces."""
import json

from fastapi.testclient import TestClient

from test_agency_api import env, _brand, _key, _auth


def test_house_rollout_is_not_a_customer_role(env, monkeypatch):
    app, admin, customer, aid = env
    assert admin.get("/auth/me").json()["accountId"] is None
    assert customer.get("/auth/me").json()["role"] == "owner"
    assert aid != "default"
    for flag in ("TOOL_CONTROL", "TOOL_CATALOG", "INTELLIGENCE", "INTEL_EXPORT"):
        monkeypatch.setenv("ADPILOT_" + flag, "default")
    for flag, values in (
        ("PRIVATE_TOOLS", ["desktop", "voice"]),
        ("WEB_TOOLS", ["browser", "rebuild", "places"]),
        ("EXPORT_ORIGINS", ["https://house.example.com"]),
    ):
        monkeypatch.setenv("ADPILOT_" + flag, json.dumps({"default": values}))
    monkeypatch.setenv("ADPILOT_PLACES_KEY", "fake-test-key")
    monkeypatch.setenv("ADPILOT_BROWSER_KEYS", "{}")
    monkeypatch.setenv("ADPILOT_CODE_MAP_ACL", "{}")
    for client in (admin, customer):
        _brand(client, "house")
        internal = client is admin
        caps = client.get("/intelligence/capabilities").json()
        assert bool(caps["tools"]) is internal
        assert not caps["engineering"]
        assert client.get("/actions/policy").status_code == (200 if internal else 404)
        settings = client.get("/account/api-keys").json()
        assert settings["catalog"] is settings["control"] is internal
        assert client.get("/brands/house/intel/export").json()["enabled"] is internal
        tools = client.get("/web-tools?brand=house").json()
        assert tools["places"] == 0
        assert bool(tools.get("places_sample")) is internal
        assert bool(tools.get("rebuild")) is internal
        assert not tools.get("browser")
        devices = client.get("/devices").json()
        for kind in ("desktop", "voice"):
            assert devices[kind]["enabled"] is internal

    key = _key(admin, ["read"])
    reader = TestClient(app)
    path = "/api/v1/tool-catalog"
    headers = _auth(key["key"])
    assert reader.get(path, headers=headers).json()["tools"]
    assert admin.delete("/account/api-keys/" + key["id"]).status_code == 200
    assert reader.get(path, headers=headers).status_code == 401
