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
# Billing gate — customers never grant themselves a plan or credits
# --------------------------------------------------------------------------- #
def test_customer_plan_and_topup_always_need_checkout(monkeypatch, tmp_path):
    # the retired X-Billing-Secret header grants nothing: plans and credits come only
    # from a signed Stripe webhook (tests/test_stripe_billing.py)
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    c = _client(monkeypatch, tmp_path)
    for hdrs in ({}, {"x-billing-secret": "whsec"}):
        assert c.post("/account/plan", json={"plan": "pro"}, headers=hdrs).status_code == 402
        assert c.post("/account/topup", json={"credits": 100}, headers=hdrs).status_code == 402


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


# --------------------------------------------------------------------------- #
# Client IP: a spoofed X-Forwarded-For must not pick the rate-limit bucket
# --------------------------------------------------------------------------- #
def test_client_ip_ignores_x_forwarded_for_unless_trusted(monkeypatch):
    from adpilot.request_ctx import client_ip

    monkeypatch.delenv("ADPILOT_TRUST_XFF", raising=False)
    assert client_ip({"x-forwarded-for": "1.2.3.4"}, "10.0.0.9") == "10.0.0.9"
    assert client_ip({"cf-connecting-ip": "5.6.7.8", "x-forwarded-for": "1.2.3.4"}, "10.0.0.9") == "5.6.7.8"
    assert client_ip({}, None) == "unknown"
    monkeypatch.setenv("ADPILOT_TRUST_XFF", "1")
    # the trusted proxy appends the real caller; what the client wrote before it is ignored
    assert client_ip({"x-forwarded-for": "1.2.3.4, 9.9.9.9"}, "10.0.0.9") == "9.9.9.9"
    assert client_ip({"cf-connecting-ip": "5.6.7.8", "x-forwarded-for": "9.9.9.9"}, "10.0.0.9") == "5.6.7.8"
    assert client_ip({"x-forwarded-for": " , "}, "10.0.0.9") == "10.0.0.9"


def test_signup_rate_limit_is_not_bypassed_by_rotating_x_forwarded_for(monkeypatch, tmp_path):
    monkeypatch.delenv("ADPILOT_TRUST_XFF", raising=False)
    c = _client(monkeypatch, tmp_path)
    codes = [c.post("/auth/signup", json={"email": f"u{i}@x.com", "password": "password1"},
                    headers={"X-Forwarded-For": f"203.0.113.{i}"}).status_code for i in range(7)]
    assert 429 in codes


def test_api_key_failures_are_counted_per_real_ip(monkeypatch):
    from adpilot.api import routes_api

    monkeypatch.delenv("ADPILOT_TRUST_XFF", raising=False)
    assert routes_api._ip({"x-forwarded-for": "1.2.3.4"}, ("10.0.0.9", 5000)) == "10.0.0.9"
    assert routes_api._ip({"cf-connecting-ip": "5.6.7.8"}, ("10.0.0.9", 5000)) == "5.6.7.8"


def test_trust_xff_is_documented_and_reaches_the_container():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    assert re.search(r"^ADPILOT_TRUST_XFF=", (root / ".env.example").read_text(), re.M)
    src = (root / "deploy" / "cloudflare" / "worker" / "index.ts").read_text()
    block = src[src.index("CONTAINER_ENV_KEYS"):src.index("];", src.index("CONTAINER_ENV_KEYS"))]
    assert '"ADPILOT_TRUST_XFF"' in block
