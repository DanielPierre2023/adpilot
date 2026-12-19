"""Private tools integration tests. No real identity, device, model or external requests."""

import base64
import io
import json
import wave
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
from cryptography.exceptions import InvalidSignature
from fastapi.testclient import TestClient
from test_agency_api import env, _plan
from adpilot import twin, gallery
from adpilot.private_tools import service as s, device, protocol, inference
from adpilot.video import tts

TID = "tw" + "b" * 20
SAMPLE = b"synthetic test fixture"


def wav():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        w.writeframes(b"\x00\x10" * 4000)
    return buf.getvalue()


@pytest.fixture
def lab(env, tmp_path, monkeypatch):
    app, admin, owner, aid = env
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    monkeypatch.setenv("ADPILOT_PRIVATE_TOOLS", json.dumps({aid: ["desktop", "voice"]}))
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", base64.b64encode(b"z" * 32).decode())
    _plan(admin, aid, "agency")
    mid = gallery.save_audio(SAMPLE, aid, protect=True)[0]
    twin._put(
        dict(
            name="Example",
            language="en",
            status="ready",
            consent=dict(
                verifiedAt=1234,
                checks={"code_heard": True},
                audioId=mid,
                protected=True,
            ),
        ),
        TID,
        aid,
    )
    return SimpleNamespace(app=app, owner=owner, aid=aid, admin=admin, mid=mid)


def pairing(lab, kind):
    r = lab.owner.post("/devices/pair", json={"kind": kind, "name": "managed"})
    assert r.status_code == 200, r.text
    data = r.json()
    data.pop("expires")
    return data


def paired(lab, kind):
    code = pairing(lab, kind)
    c = TestClient(lab.app)
    res = c.post("/private-device/enroll", json=code)
    assert res.status_code == 200, res.text
    auth = res.json()
    assert c.post("/private-device/enroll", json=code).status_code == 403
    c.headers.update(
        {
            "Authorization": "Bearer " + auth["token"],
            "X-Device-Account": lab.aid,
            "X-Device-Kind": kind,
        }
    )
    return c, auth


def task(auth):
    return dict(device=auth["device"], request_id="retry-0001", text="Private copy")


def grant(lab, auth):
    path = "/local-voice/" + auth["device"] + "/consent"
    body = dict(
        twin_id=TID, purpose="internal-review", minutes=10, speaker_authorized=True
    )
    assert (
        lab.owner.post(path, json=dict(body, speaker_authorized=False)).status_code
        == 422
    )
    r = lab.owner.post(path, json=body)
    assert r.status_code == 200, r.text
    return r.json()["grant"]["id"]


def start(lab):
    c, auth = paired(lab, "voice")
    g = grant(lab, auth)
    req = dict(task(auth), purpose="internal-review", grant=g)
    assert (
        lab.owner.post(
            "/local-voice", json=dict(req, purpose="campaign-narration")
        ).status_code
        == 403
    )
    r = lab.owner.post("/local-voice", json=req)
    assert r.status_code == 202, r.text
    j = r.json()["job"]["id"]
    claimed = protocol.verify(auth, c.post("/private-device/poll").json(), "claimed")
    assert claimed["job"] == j and "reference" not in claimed
    packet = c.post("/private-device/approve", json={"job": j})
    assert packet.status_code == 200, packet.text
    approved = protocol.verify(auth, packet.json(), "approved")
    assert protocol.unwrap(auth["token"], j, approved["reference"]) == SAMPLE
    return c, j, "/local-voice/" + auth["device"] + "/consent/" + g


def finish(c, j):
    return c.post(
        "/private-device/finish",
        json=dict(job=j, status="completed", audio=protocol.encode(wav())),
    )


def test_voice_delivery_and_withdrawal(lab):
    assert SAMPLE not in (gallery._dir() / (lab.mid + ".mp3")).read_bytes()
    c, j, path = start(lab)
    assert finish(c, j).status_code == 200
    assert finish(c, j).status_code == 409
    url = "/local-voice/" + j + "/audio"
    out = lab.owner.get(url)
    assert out.content == wav() and out.headers["x-synthetic-media"] == "voice"
    assert "no-store" in out.headers["cache-control"]
    state = s.read(lab.aid, "voice")
    assert state["audio"].startswith("v1:") and "Private copy" not in str(state)
    assert lab.owner.delete(path).status_code == 200
    assert lab.owner.get(url).status_code == 404
    assert "audio" not in s.read(lab.aid, "voice")


@pytest.mark.parametrize("reason", ["withdraw", "twin", "voice", "disable", "expire"])
def test_mid_job_revocation(lab, reason, monkeypatch):
    c, j, path = start(lab)
    if reason == "withdraw":
        assert lab.owner.delete(path).status_code == 200
    if reason == "voice":
        assert lab.owner.delete("/twins/" + TID + "/voice").status_code == 200
    if reason == "twin":
        assert lab.owner.delete("/twins/" + TID).status_code == 200
        assert gallery.load_audio(lab.mid) is None
    if reason == "disable":
        monkeypatch.setenv("ADPILOT_PRIVATE_TOOLS", "{}")
    if reason == "expire":
        expiry = s.read(lab.aid, "voice")["grant"]["expires"]
        monkeypatch.setattr(s, "time", SimpleNamespace(time=lambda: expiry + 1))
    assert finish(c, j).status_code in (403, 404, 409)
    assert lab.owner.get("/local-voice/" + j + "/audio").status_code == 404
    status = lab.owner.get("/devices").json()["voice"]
    assert status["audit"] and "audio" not in status and "job" not in status
    assert "Private copy" not in str(status) and "synthetic test fixture" not in str(
        status
    )


def test_pair_and_task_scope(lab, monkeypatch):
    c, auth = paired(lab, "desktop")
    req = task(auth)
    assert (
        lab.owner.post("/desktop/jobs", json=dict(req, app="shell")).status_code == 422
    )
    assert (
        lab.owner.post("/desktop/jobs", json=dict(req, text="\x01")).status_code == 422
    )
    first = lab.owner.post("/desktop/jobs", json=req)
    assert first.status_code == 202, first.text
    assert (
        lab.owner.post("/desktop/jobs", json=req).json()["job"] == first.json()["job"]
    )
    assert (
        lab.owner.post("/desktop/jobs", json=dict(req, text="other")).status_code == 409
    )
    assert (
        c.post("/private-device/poll", headers={"X-Device-Kind": "voice"}).status_code
        == 403
    )
    msg = c.post("/private-device/poll").json()
    assert protocol.verify(auth, msg, "claimed")["text"] == req["text"]
    assert c.post("/private-device/poll").json() == {"task": None}
    with pytest.raises(ValueError):
        protocol.verify(dict(auth, account="other"), msg, "claimed")
    msg["task"]["text"] = "modified"
    with pytest.raises(InvalidSignature):
        protocol.verify(auth, msg, "claimed")
    j = first.json()["job"]["id"]
    assert (
        c.post(
            "/private-device/finish", json=dict(job=j, status="completed")
        ).status_code
        == 409
    )
    assert lab.owner.delete("/devices/desktop/" + auth["device"]).status_code == 200
    assert c.post("/private-device/approve", json={"job": j}).status_code == 403


def test_device_pair_race(lab):
    body = pairing(lab, "desktop")

    def enroll(_):
        return TestClient(lab.app).post("/private-device/enroll", json=body).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(enroll, range(2)))
    assert codes.count(200) == 1 and set(codes) <= {200, 403, 409}


def test_task_timeout(lab, monkeypatch):
    c, auth = paired(lab, "desktop")
    j = lab.owner.post("/desktop/jobs", json=task(auth)).json()["job"]
    msg = c.post("/private-device/poll").json()
    clock = SimpleNamespace(time=lambda: j["expires"] + 1)
    monkeypatch.setattr(s, "time", clock)
    monkeypatch.setattr(protocol, "time", clock)
    with pytest.raises(ValueError):
        protocol.verify(auth, msg, "claimed")
    assert c.post("/private-device/approve", json={"job": j["id"]}).status_code == 409


def test_inference_dispatch_never_falls_back(monkeypatch):
    monkeypatch.setattr(tts, "_key", lambda *a, **kw: pytest.fail("hosted provider"))
    assert tts.synth_timed("hello", "consented", source="private") == (None, None)
    monkeypatch.setattr(
        inference,
        "generate",
        lambda text, ref: wav() if text == "hello" and ref == SAMPLE else None,
    )
    data = {"text": "hello", "audio": protocol.encode(SAMPLE)}
    assert inference.run(data) == wav()

    def fail(*a):
        raise RuntimeError("model missing")

    monkeypatch.setattr(inference, "generate", fail)
    with pytest.raises(RuntimeError):
        inference.run(data)


def test_cross_account_voice(lab, monkeypatch):
    other = TestClient(lab.app)
    aid = other.post(
        "/auth/signup", json={"email": "other@agency.com", "password": "password1"}
    ).json()["accountId"]
    monkeypatch.setenv(
        "ADPILOT_PRIVATE_TOOLS", json.dumps({lab.aid: ["voice"], aid: ["voice"]})
    )
    c, j, path = start(lab)
    assert (
        c.post(
            "/private-device/check", json={"job": j}, headers={"X-Device-Account": aid}
        ).status_code
        == 403
    )
    assert finish(c, j).status_code == 200
    assert other.get("/local-voice/" + j + "/audio").status_code == 404
    assert other.delete(path).status_code == 404


def test_enrollment_expiry_and_disabled(lab, monkeypatch):
    req = pairing(lab, "desktop")
    expiry = s.read(lab.aid, "desktop")["pair"]["expires"]
    monkeypatch.setattr(s, "time", SimpleNamespace(time=lambda: expiry + 1))
    assert (
        TestClient(lab.app).post("/private-device/enroll", json=req).status_code == 403
    )
    monkeypatch.setenv("ADPILOT_PRIVATE_TOOLS", "{}")
    assert (
        lab.owner.post(
            "/devices/pair", json={"kind": "desktop", "name": "PC"}
        ).status_code
        == 404
    )


def test_voice_client_with_local_transport(lab, monkeypatch):
    import httpx

    ticket = pairing(lab, "voice")

    def local(request):
        result = TestClient(lab.app).post(
            request.url.path, content=request.content, headers=dict(request.headers)
        )
        return httpx.Response(result.status_code, json=result.json())

    client_factory = httpx.Client
    monkeypatch.setattr(
        device.httpx,
        "Client",
        lambda **kw: client_factory(transport=httpx.MockTransport(local), **kw),
    )
    cl = device.Client(
        "https://studio.example", "%s" % lab.aid, "voice", ticket["code"]
    )
    g = grant(lab, cl.session)
    req = dict(task(cl.session), purpose="internal-review", grant=g)
    job = lab.owner.post("/local-voice", json=req).json()["job"]

    def offline(text, reference, active):
        assert reference == SAMPLE and text == req["text"] and active()
        return wav()

    assert device.voice_once(cl, offline)
    assert lab.owner.get("/local-voice/" + job["id"] + "/audio").content == wav()
    assert not device.voice_once(cl, offline)
    cl.stop()
    assert "device" not in lab.owner.get("/devices").json()["voice"]


def test_maintenance_purges_expired_output(lab, monkeypatch):
    from adpilot import gdpr

    c, j, _ = start(lab)
    assert finish(c, j).status_code == 200
    expiry = s.read(lab.aid, "voice")["job"]["expires"]
    monkeypatch.setattr(s, "time", SimpleNamespace(time=lambda: expiry + 1))
    gdpr.run_retention()
    rec = s.read(lab.aid, "voice")
    assert "audio" not in rec and "job" not in rec and rec["audit"]


def test_reference_must_be_verified_and_encrypted(lab):
    c, auth = paired(lab, "voice")
    rec = twin.get(lab.aid, TID)
    rec["consent"]["protected"] = False
    twin._put(rec, TID, lab.aid)
    assert lab.owner.get("/twins/" + TID).json()["consent"]["private_renewal"]
    grant_body = dict(
        twin_id=TID, purpose="internal-review", speaker_authorized=True, minutes=1
    )
    assert (
        lab.owner.post(
            "/local-voice/" + auth["device"] + "/consent", json=grant_body
        ).status_code
        == 409
    )
    rec["consent"]["protected"] = True
    rec["consent"]["checks"]["code_heard"] = False
    twin._put(rec, TID, lab.aid)
    assert (
        lab.owner.post(
            "/local-voice/" + auth["device"] + "/consent", json=grant_body
        ).status_code
        == 409
    )


def test_disposable_voice_container_cleanup(monkeypatch):
    import subprocess

    calls = []

    class Process:
        def communicate(self, *a, **kw):
            raise subprocess.TimeoutExpired("docker", 2)

        def poll(self):
            return None

        def kill(self):
            calls.append("kill")

        def wait(self):
            calls.append("wait")

    def launch(cmd, **kwargs):
        calls.append(cmd)
        assert (
            "--network=none" in cmd and "--read-only" in cmd and "--cap-drop=ALL" in cmd
        )
        assert "-e" not in cmd and "private phrase" not in str(cmd)
        return Process()

    monkeypatch.setattr(device.subprocess, "Popen", launch)
    monkeypatch.setattr(device.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    active = iter([True, False])
    assert device.synthesize("private phrase", SAMPLE, lambda: next(active)) is None
    assert calls[1] == ["docker", "rm", "-f", calls[0][calls[0].index("--name") + 1]]
    assert calls[-2:] == ["kill", "wait"]


def test_enrollment_rejects_plain_http_and_bad_credentials(lab):
    with pytest.raises(ValueError):
        device.Client("http://studio.example", lab.aid, "desktop", "bad")
    c = TestClient(lab.app)
    for endpoint in ("poll", "approve", "check", "finish", "stop"):
        assert c.post("/private-device/" + endpoint, json={}).status_code == 403


def test_forbidden_audio_and_replay(lab):
    c, auth = paired(lab, "desktop")
    req = task(auth)
    r = lab.owner.post("/desktop/jobs", json=req)
    j = r.json()["job"]["id"]
    claimed = protocol.verify(auth, c.post("/private-device/poll").json(), "claimed")
    approved = protocol.verify(
        auth, c.post("/private-device/approve", json={"job": j}).json(), "approved"
    )
    assert approved == {**claimed, "phase": "approved"}
    assert c.post("/private-device/approve", json={"job": j}).status_code == 409
    assert finish(c, j).status_code == 422
    body = dict(job=j, status="completed")
    assert c.post("/private-device/finish", json=body).status_code == 200
    assert c.post("/private-device/finish", json=body).status_code == 409
    assert (
        lab.owner.post("/desktop/jobs", json=req).json()["job"]["status"] == "completed"
    )
    assert c.post("/private-device/poll").json()["task"] is None


def test_live_check_rechecks_distinct_job_owner(lab):
    c, auth = paired(lab, "desktop")
    job = lab.owner.post("/desktop/jobs", json=task(auth)).json()["job"]
    c.post("/private-device/poll").raise_for_status()
    ticket = {"job": job["id"]}
    c.post("/private-device/approve", json=ticket).raise_for_status()
    state = s.read(lab.aid, "desktop")
    state["job"]["actor"] = "removed-user"
    s.save(lab.aid, "desktop", state)
    assert c.post("/private-device/check", json=ticket).status_code == 403


def test_device_check_observes_concurrent_revoke(lab, monkeypatch):
    c, auth = paired(lab, "desktop")
    job = lab.owner.post("/desktop/jobs", json=task(auth)).json()["job"]
    c.post("/private-device/poll").raise_for_status()
    ticket = {"job": job["id"]}
    c.post("/private-device/approve", json=ticket).raise_for_status()
    original = s.still_current

    def revoke_before_fence(session, current):
        s.revoke(lab.aid, "desktop", session[2]["owner"], auth["device"])
        return original(session, current)

    monkeypatch.setattr(s, "still_current", revoke_before_fence)
    assert c.post("/private-device/check", json=ticket).json() == {"active": False}
    assert "device" not in s.read(lab.aid, "desktop")


def test_private_maintenance_rotates_bounded_batches(lab, monkeypatch):
    from adpilot import gdpr
    from adpilot.store.records import PLATFORM

    monkeypatch.setenv("ADPILOT_PRIVATE_TOOLS", json.dumps({"a": [], "b": [], "c": []}))
    seen = []
    monkeypatch.setattr(s, "sweep", lambda aid, kind: seen.append((aid, kind)))
    for expected in ["a", "b", "c", "a"]:
        seen.clear()
        gdpr.run_retention(limit=1)
        assert seen == [(expected, "voice"), (expected, "desktop")]
    saved = s.get_store().control_read(PLATFORM, "maintenance.private.offset")
    assert saved["offset"] == 1
    assert "device" not in saved and "grant" not in saved


def test_private_voice_rejects_unsealed_media_even_with_protected_metadata(lab):
    c, auth = paired(lab, "voice")
    g = grant(lab, auth)
    request = dict(task(auth), purpose="internal-review", grant=g)
    job = lab.owner.post("/local-voice", json=request).json()["job"]
    c.post("/private-device/poll").raise_for_status()
    path = gallery._dir() / (lab.mid + ".mp3")
    path.write_bytes(b"legacy reference")
    assert gallery.load_audio(lab.mid) == b"legacy reference"
    response = c.post("/private-device/approve", json={"job": job["id"]})
    assert response.status_code == 409
    assert "reference" not in response.json()
    assert s.read(lab.aid, "voice")["job"]["status"] == "claimed"
