# ruff: noqa: F811
"""Offline acceptance checks. No external generation or customer assets."""
import base64
import io

import pytest
from PIL import Image

from adpilot import gallery
from tests.test_twin_studio import tenv, env, _ready_twin, _script, _drain, _upload_clip  # noqa: F401


def picture(fmt="PNG", size=384):
    data = io.BytesIO()
    Image.new("RGB", (size, size), "navy").save(data, format=fmt)
    return "data:image/" + fmt.lower() + ";base64," + base64.b64encode(data.getvalue()).decode()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_import_normalization(fmt):
    from adpilot.twin.assets import normalize

    assert normalize(picture(fmt)).startswith(b"\x89PNG")
    for bad in [picture(size=50), "https://example.com/image", "data:image/png;base64,invalid"]:
        with pytest.raises(ValueError):
            normalize(bad)


def test_tenant_assets_and_voice(tenv):
    c = tenv["cust"]
    t, mid = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    url = path + "/appearance"
    c.post(path + "/voice", json={"rung": "economy"}).raise_for_status()
    before = c.get(path).json()["voice"]
    assert tenv["other"].post(url, json={"action": "remove"}).status_code == 404
    assert c.post(url, json={"action": "import", "image": picture()}).status_code == 409
    params = {"action": "import", "name": "Navy", "authorized": True, "image": picture()}
    response = c.post(url, json=params)
    assert response.status_code == 200, response.text
    look = response.json()["looks"][0]["image_id"]
    assert c.post(url, json={"action": "default", "selected": mid}).status_code == 409
    c.post(url, json={"action": "default", "selected": look}).raise_for_status()
    result = c.post(url, json={"action": "remove"}).json()
    assert result["default_look_id"] == look and result["voice"] == before
    assert not result["portrait"]["image_id"] and not gallery.load_image(mid)
    assert gallery.load_image(look)
    assert c.post(path + "/looks", json={"prompt": "new office"}).status_code == 409
    s = _script(c, t)
    assert all(sc["look_id"] == look for sc in s["scenes"])
    portrait_only = _script(c, t, scenes=[{"text": "Missing portrait", "look_id": None}])
    assert c.post("/twins/scripts/" + portrait_only["id"] + "/render").status_code == 409
    result = c.post(url, json=dict(params, action="replace")).json()
    assert result["portrait"]["image_id"] != mid and result["voice"] == before
    c.delete(path + "/looks/" + look).raise_for_status()
    assert not c.get(path).json()["default_look_id"]


def test_shared_and_storage_failure(tenv, monkeypatch):
    c = tenv["cust"]
    t, mid = _ready_twin(tenv)
    url = "/twins/" + t["id"] + "/appearance"
    with monkeypatch.context() as m:
        m.setattr(gallery, "delete_local", lambda _: False)
        assert c.post(url, json={"action": "remove"}).status_code == 409
    c.post("/twins", json={"name": "Second", "portrait_image_id": mid}).raise_for_status()
    assert c.post(url, json={"action": "remove"}).status_code == 409
    assert gallery.load_image(mid)


def test_mutation_guard_is_tenant_local(tenv):
    from adpilot.api.routes_twin import _mutation_guard

    t, _ = _ready_twin(tenv)
    url = "/twins/" + t["id"] + "/appearance"
    guard = _mutation_guard(None, tenv["aid"])
    next(guard)
    try:
        assert tenv["cust"].post(url, json={"action": "remove"}).status_code == 409
        assert tenv["other"].post(url, json={"action": "remove"}).status_code == 404
    finally:
        guard.close()
    tenv["cust"].post(url, json={"action": "remove"}).raise_for_status()


def test_stale_removal_cannot_delete_replacement(tenv):
    c = tenv["cust"]
    t, original = _ready_twin(tenv)
    path = "/twins/" + t["id"] + "/appearance"
    change = {"action": "replace", "image": picture("WEBP"), "authorized": True, "selected": original}
    new = c.post(path, json=change).json()["portrait"]["image_id"]
    assert c.post(path, json={"action": "remove", "selected": original}).status_code == 409
    assert c.post(path, json=change).status_code == 409
    assert gallery.load_image(new) and gallery.load_image(original)


def test_private_framing_lifetime(tenv, monkeypatch):
    from adpilot.twin import framing

    calls = []
    def analyze(data):
        assert data
        calls.append(True)
        return {"mode": ("close", "desk", "wide")[len(calls)-1], "face": [0, 0, 1, 1], "props": ["private"]}

    monkeypatch.setattr(framing, "analyze", analyze)
    c = tenv["cust"]
    t, original = _ready_twin(tenv)
    path = "/twins/" + t["id"]
    url = path + "/appearance"
    assert t["portrait"]["auto_direction"] == "close"
    assert "framing" not in t and "face" not in t["portrait"]
    params = {"action": "import", "image": picture(), "authorized": True}
    assert tenv["other"].post(url, json=params).status_code == 404
    assert c.post(url, json=dict(params, authorized=False)).status_code == 409
    assert len(calls) == 1
    result = c.post(url, json=params).json()
    assert result["looks"][0]["auto_direction"] == "desk"
    assert "props" not in result["looks"][0]
    result = c.post(url, json=dict(params, action="replace", selected=original)).json()
    assert result["portrait"]["auto_direction"] == "wide"
    assert result["looks"][0]["auto_direction"] == "desk"
    result = c.post(url, json={"action": "remove"}).json()
    assert result["portrait"]["auto_direction"] is None
    assert c.get(path).json()["looks"][0]["auto_direction"] == "desk"
    assert len(calls) == 3


def test_deletion_during_analysis_stays_deleted(tenv, monkeypatch):
    from adpilot import twin
    from adpilot.twin import framing

    monkeypatch.setattr(framing, "analyze", lambda _: None)
    t, mid = _ready_twin(tenv)
    aid, tid = tenv["aid"], t["id"]

    def delete_while_analyzing(data):
        assert twin.delete(aid, tid)
        return {"mode": "desk"}

    monkeypatch.setattr(framing, "analyze", delete_while_analyzing)
    framing.after_save(aid, tid, mid)
    assert twin.get(aid, tid) is None
    assert tenv["cust"].get("/twins/" + tid).status_code == 404
