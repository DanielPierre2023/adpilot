import base64
from types import SimpleNamespace
import pytest
from test_agency_api import env  # noqa: F401
from adpilot.api import routes_twin as rt
from adpilot.video import pipeline, fetch


@pytest.mark.parametrize(
    "case", ["ok", "revoked", "premium", "unverified", "overbudget", "failed"]
)
def test_operator_audio_only(env, monkeypatch, case):
    _, admin, customer, _ = env
    tid = "tw" + "1" * 20
    path = "/twins/" + tid + "/economy-preview"
    assert customer.post(path).status_code == 404
    assert not customer.get("/twins").json()["owner_preview"]
    assert admin.get("/twins").json()["owner_preview"]
    rec = dict(
        status="ready",
        language="en",
        voice=dict(status="ready", rung="premium" if case == "premium" else "economy"),
        consent=dict(
            audioId="ref", verifiedAt=1, checks=dict(code_heard=case != "unverified")
        ),
    )
    monkeypatch.setattr(rt.tw, "get", lambda *a: rec)
    monkeypatch.setattr(rt.tw, "_key", lambda: "test")
    monkeypatch.setattr(pipeline, "_house_budget_ok", lambda *a: case != "overbudget")
    calls = []
    monkeypatch.setattr(rt.tw, "submit_speech", lambda *a: calls.append(a))
    monkeypatch.setattr(
        rt.tw,
        "_provider",
        lambda: SimpleNamespace(
            poll=lambda *a: SimpleNamespace(
                state="failed" if case == "failed" else "done", url="fake"
            )
        ),
    )

    def media(*a, **k):
        if case == "revoked":
            rec["status"] = "deleted"
        return b"mp3"

    monkeypatch.setattr(fetch, "fetch_media", media)
    monkeypatch.setattr(rt.tw, "_seconds_of", lambda *a: 4)
    res = admin.post(path)
    if case in ("premium", "unverified", "overbudget"):
        assert not calls and res.status_code in (409, 429)
        return
    if case == "ok":
        assert res.status_code == 200, res.text
        assert base64.b64decode(res.json()["mp3"]) == b"mp3"
        assert "no-store" in res.headers["cache-control"]
    else:
        assert res.status_code == 502
    assert admin.post(path).status_code == 409
    assert len(calls) == 1


def test_play_existing_speech_only(env, monkeypatch):
    from adpilot import gallery

    _, admin, customer, _ = env
    tid = "tw" + "1" * 20
    path = "/twins/" + tid + "/scene-audio"
    assert customer.get(path).status_code == 404
    rec = dict(
        status="ready",
        language="en",
        voice=dict(status="ready", rung="economy"),
        consent=dict(audioId="ref", verifiedAt=1, checks=dict(code_heard=True)),
    )
    monkeypatch.setattr(rt.tw, "get", lambda *a: rec)
    render = {"audioId": "scene"}
    script = {"twinId": tid, "createdAt": 2, "scenes": [{"render": render}]}
    monkeypatch.setattr(rt.ts, "_records", lambda *a, **k: [script])
    monkeypatch.setattr(rt.ts, "_current", lambda *a: True)
    monkeypatch.setattr(
        pipeline,
        "_owned",
        lambda mid, aid: mid in ("scene", "ref") and aid == "default",
    )
    monkeypatch.setattr(gallery, "load_audio", lambda mid: b"RIFFwave")
    res = admin.get(path)
    assert (
        res.status_code == 200
        and res.content == b"RIFFwave"
        and res.headers["content-type"] == "audio/wav"
    )
    assert "no-store" in res.headers["cache-control"]
    for mid in ("ref", "other", None):
        render["audioId"] = mid
        assert admin.get(path).status_code == 404
    render["audioId"] = "scene"
    script["createdAt"] = 0
    assert admin.get(path).status_code == 404
    rec["status"] = "deleted"
    assert admin.get(path).status_code == 409
