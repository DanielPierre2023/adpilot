from copy import deepcopy
from types import SimpleNamespace

import pytest

from adpilot.twin import recovery as r
from tests.test_twin_studio import tenv, env, _ready_twin  # noqa: F401

REF = "1" * 32
VOICE = "ap1" + "e"*20


@pytest.fixture
def case(monkeypatch):
    state = {"status": "ready", "consent": {"audioId": "clip", "verifiedAt": 100,
             "checks": {"code_heard": True}}, "voice": {"status": "ready", "rung": "economy",
             "error": "HD cloning failed. Check the recording."}}
    job = {"createdAt": 200, "finishedAt": 300, "status": "failed", "payload": {"twin_id": "t"}}
    row = {"id": REF, "model": r.MODEL, "status": "completed", "created_at": 250}
    result = {**row, "outputs": [], "input": {"custom_voice_id": VOICE, "audio": "https://cdn.example/a",
                                             "model": "speech-02-hd"}}
    listing = {"items": [row]}
    calls = []

    def request(method, url, **kw):
        calls.append((method, url))
        if method == "POST" and url.endswith("/v3/predictions"):
            return 200, {"code": 200, "data": listing}
        if method == "GET" and url.endswith("/predictions/" + REF + "/result"):
            return 200, {"code": 200, "data": result}
        pytest.fail("unexpected provider call")

    monkeypatch.setattr(r, "_key", lambda: "mock")
    monkeypatch.setattr(r.vr, "_http", request)
    monkeypatch.setattr(r.entitlements, "require_feature", lambda *a: None)
    monkeypatch.setattr(r.pl, "_store", lambda: SimpleNamespace(list_records=lambda *a, **k: [job]))
    monkeypatch.setattr(r.pl, "_owned", lambda mid, aid: mid == "clip" and aid == "default")
    monkeypatch.setattr(r.gallery, "load_audio", lambda mid: b"original")
    monkeypatch.setattr(r, "fetch_media", lambda url, **k: b"original")
    monkeypatch.setattr(r, "get", lambda *a: deepcopy(state))
    monkeypatch.setattr(r, "_put", lambda rec, *a: state.update(rec))
    return SimpleNamespace(**locals())


def test_complete_without_preview(case):
    assert r.recover("default", "t") == {"status": "ready", "rung": "premium"}
    assert case.state["voice"]["voiceId"] == VOICE
    assert r.recover("default", "t", REF, VOICE)["status"] == "ready"
    assert len(case.calls) == 2


@pytest.mark.parametrize("bad", ["other", "ambiguous", "expired", "consent", "pending", "wrong_id", "model",
                                  "recording", "changed", "mismatch", "not_owned", "timeout", "deleted", "job"])
def test_no_mutation(case, bad, monkeypatch):
    if bad == "ambiguous":
        case.listing["items"].append(case.row)
    if bad == "expired":
        case.row["created_at"] = 20
    if bad == "consent":
        case.state["consent"]["checks"]["code_heard"] = False
    if bad == "pending":
        case.result["status"] = "processing"
    if bad == "wrong_id":
        case.result["id"] = "2"*32
    if bad == "model":
        case.result["model"] = "other"
    if bad == "recording":
        monkeypatch.setattr(r, "fetch_media", lambda *a, **kw: b"different")
    if bad == "changed":
        def change(*a, **kw):
            case.state["status"] = "deleted"
            return b"original"
        monkeypatch.setattr(r, "fetch_media", change)
    if bad == "mismatch":
        case.result["input"]["custom_voice_id"] = "ap1"+"f"*20
    if bad == "not_owned":
        case.state["consent"]["audioId"] = "other"
    if bad == "timeout":
        monkeypatch.setattr(r.vr, "_http", lambda *a, **k: 1/0)
    if bad == "deleted":
        case.state["voice"] = {"status": "none"}
    if bad == "job":
        case.job["payload"]["twin_id"] = "other"
    before = deepcopy(case.state["voice"])
    with pytest.raises(ValueError):
        r.recover("other" if bad == "other" else "default", "t", REF, VOICE)
    assert case.state["voice"] == before


def test_tenant_cannot_recover(tenv):
    twin, _ = _ready_twin(tenv)
    response = tenv["cust"].post(f"/twins/{twin['id']}/recover-hd", json={"task": REF, "expected": VOICE})
    assert response.status_code == 403


def test_redacted_input_requires_independent_receipt(case, monkeypatch):
    del case.result["input"]
    with pytest.raises(ValueError):
        r.recover("default", "t", REF, VOICE)
    proof = r.hashlib.sha256(f"default:t:{REF}:{VOICE}".encode()).hexdigest()
    monkeypatch.setattr(r, "LEGACY_RECEIPTS", {proof})
    with pytest.raises(ValueError):
        r.recover("default", "t", REF, "ap1"+"f"*20)
    assert r.recover("default", "t", REF, VOICE)["status"] == "ready"


def test_recovery_with_saved_reference(case):
    case.state["voice"]["reviewPrediction"] = {"ref": REF, "data": {"expected_voice_id": VOICE}}
    del case.result["input"]
    assert r.recover("default", "t")["status"] == "ready"


def test_pinned_receipt_uses_only_exact_result(case, monkeypatch):
    proof = r.hashlib.sha256(f"default:t:{REF}:{VOICE}".encode()).hexdigest()
    monkeypatch.setattr(r, "LEGACY_RECEIPTS", {proof})
    monkeypatch.setattr(r, "fetch_media", lambda *a, **k: pytest.fail("unnecessary audio download"))
    case.listing.clear()
    for field, value in (("id", "3"*32), ("status", "failed"), ("created_at", 20), ("model", "other")):
        old = case.result[field]
        case.result[field] = value
        with pytest.raises(ValueError):
            r.recover("default", "t", REF, VOICE)
        case.result[field] = old
    case.result["input"]["custom_voice_id"] = "ap1" + "1"*20
    with pytest.raises(ValueError):
        r.recover("default", "t", REF, VOICE)
    case.result["input"]["custom_voice_id"] = VOICE
    assert r.recover("default", "t", REF, VOICE)["status"] == "ready"
    assert all(method == "GET" and url.endswith("/"+REF+"/result") for method, url in case.calls)
