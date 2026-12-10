"""Enterprise hardening: CSRF, billing gate, setup token, closeable signup, rate-limit."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, auth, ratelimit, users

    users.invalidate()
    accounts.invalidate()
    auth._reset_secret_cache()
    ratelimit._hits.clear()
    from adpilot.api.app import app

    return TestClient(app)


# --------------------------------------------------------------------------- #
# CSRF — cross-origin mutating requests are blocked; no-Origin callers are not
# --------------------------------------------------------------------------- #
def test_csrf_blocks_cross_origin_post(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/auth/signup", json={"email": "a@b.com", "password": "password1"},
               headers={"origin": "https://evil.example", "host": "testserver"})
    assert r.status_code == 403 and "cross-origin" in r.json()["detail"]


def test_csrf_allows_same_origin_and_no_origin(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    # no Origin (server-to-server / test) -> allowed
    assert c.post("/auth/signup", json={"email": "a@b.com", "password": "password1"}).status_code == 200
    # matching Origin -> allowed (different email; same store on disk)
    r = c.post("/auth/signup", json={"email": "b@b.com", "password": "password1"},
               headers={"origin": "http://testserver", "host": "testserver"})
    assert r.status_code == 200


# --------------------------------------------------------------------------- #
# Billing gate — plan/top-up need the billing secret when it's configured
# --------------------------------------------------------------------------- #
def test_billing_gate_enforced_when_secret_set(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_BILLING_SECRET", "whsec")
    c = _client(monkeypatch, tmp_path)
    assert c.post("/account/plan", json={"plan": "pro"}).status_code == 403
    assert c.post("/account/topup", json={"credits": 100}).status_code == 403
    ok = c.post("/account/plan", json={"plan": "pro"}, headers={"x-billing-secret": "whsec"})
    assert ok.status_code == 200 and ok.json()["plan"] == "pro"


def test_billing_open_in_dev_when_secret_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("ADPILOT_BILLING_SECRET", raising=False)
    c = _client(monkeypatch, tmp_path)
    assert c.post("/account/topup", json={"credits": 100}).status_code == 200


# --------------------------------------------------------------------------- #
# First-owner setup token + closeable signup
# --------------------------------------------------------------------------- #
def test_setup_token_guards_first_owner(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_SETUP_TOKEN", "letmein")
    c = _client(monkeypatch, tmp_path)
    assert c.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).status_code == 400
    ok = c.post("/auth/signup", json={"email": "o@x.com", "password": "password1", "setup_token": "letmein"})
    assert ok.status_code == 200 and ok.json()["role"] == "owner"


def test_signups_can_be_closed(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/auth/signup", json={"email": "o@x.com", "password": "password1"}).status_code == 200  # owner
    monkeypatch.setenv("ADPILOT_OPEN_SIGNUP", "false")
    r = c.post("/auth/signup", json={"email": "v@x.com", "password": "password1"})
    assert r.status_code == 400 and "closed" in r.json()["detail"]
    assert c.get("/auth/config").json()["open_signup"] is False


# --------------------------------------------------------------------------- #
# Rate limiting
# --------------------------------------------------------------------------- #
def test_slug_path_traversal_blocked(monkeypatch, tmp_path):
    import os

    c = _client(monkeypatch, tmp_path)
    r = c.post("/brands", json={"name": "Evil", "slug": "../../pwned"})
    assert r.status_code == 200
    slug = r.json()["slug"]
    assert "/" not in slug and ".." not in slug                 # sanitised
    assert c.get("/brands/" + slug).status_code == 200          # retrievable under the safe slug
    # nothing was written outside the brands dir
    assert not os.path.exists(str(tmp_path / "pwned.json"))
    assert not os.path.exists(str(tmp_path / "data" / "pwned.json"))


def test_signup_rate_limited(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    codes = [c.post("/auth/signup", json={"email": f"u{i}@x.com", "password": "password1"}).status_code
             for i in range(7)]
    assert 429 in codes                         # the limiter kicks in within 7 rapid attempts
    assert codes[0] == 200                       # ...but the first ones went through


# --------------------------------------------------------------------------- #
# Credit metering is atomic — concurrent /generate meters must not lose updates
# (regression: read-modify-write on the account used to clobber under load, made
#  worse by the 10s read cache; accounts._apply now serialises the RMW).
# --------------------------------------------------------------------------- #
def test_meter_is_atomic_under_concurrency(monkeypatch, tmp_path):
    import threading

    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts

    accounts.invalidate()
    aid = "race-test"
    accounts.get_or_create(aid)

    n = 50
    start = threading.Barrier(n)

    def worker():
        start.wait()            # fire all threads at once -> maximal contention
        accounts.meter(aid, 1)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    accounts.invalidate()
    assert accounts.usage(aid)["used"] == n   # every credit counted, none lost


# --------------------------------------------------------------------------- #
# SSRF — an asset URL returned in a provider API response is fetched through the
# netguard, so a response pointing at cloud metadata / loopback is refused.
# --------------------------------------------------------------------------- #
def test_image_provider_asset_download_is_ssrf_guarded(monkeypatch):
    import base64 as _b64

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.providers.images import OpenAIImageProvider

    p = OpenAIImageProvider(cfg.get_settings())
    # a normal inline image still decodes (no network involved)
    assert p._extract({"data": [{"b64_json": _b64.b64encode(b"img").decode()}]}) == b"img"
    # internal / metadata asset URLs are blocked before any fetch -> None
    assert p._extract({"data": [{"url": "http://169.254.169.254/latest/meta-data/"}]}) is None
    assert p._extract({"data": [{"url": "http://127.0.0.1:8000/x.png"}]}) is None
