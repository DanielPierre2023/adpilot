"""Observability: request ids, secret redaction, sanitised 500s, metrics, access log,
and the CSRF hardening (Origin null / Sec-Fetch-Site)."""
from __future__ import annotations

import json
import logging

from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    return app


# --------------------------------------------------------------------------- #
# redaction
# --------------------------------------------------------------------------- #
def test_redact_masks_common_secrets():
    from adpilot.observability import redact

    samples = {
        "Authorization: Bearer abcdefghijklmnop1234": "abcdefghijklmnop1234",
        "key sk-ant-api03-AAAAAAAAAAAAAAAAAAAA failed": "sk-ant-api03-AAAAAAAAAAAAAAAAAAAA",
        "stripe sk_live_51HxxxxxxxxxxxxxxXXX": "sk_live_51HxxxxxxxxxxxxxxXXX",
        "hook whsec_abcdefgh12345678": "whsec_abcdefgh12345678",
        "google AIzaSyA1234567890abcdefghijklmnop": "AIzaSyA1234567890abcdefghijklmnop",
        'body {"password": "hunter2hunter2"}': "hunter2hunter2",
        "GET /cb?code=SECRETCODE123&state=xyz": "SECRETCODE123",
        "cookie eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.c2lnbmF0dXJlMTIz": "eyJhbGciOiJIUzI1NiJ9",
        "meta EAAGm0PX4ZCpsBAKZCZBabcdefghijklmnopqrstu": "EAAGm0PX4ZCpsBAKZCZBabcdefghijklmnopqrstu",
        "sealed v1:k1:QUJDREVGR0hJSktMTU5PUFFSU1RVVg": "QUJDREVGR0hJSktMTU5PUFFSU1RVVg",
    }
    for text, secret in samples.items():
        out = redact(text)
        assert secret not in out, (text, out)
    assert redact("plain message, nothing to hide") == "plain message, nothing to hide"


def test_redact_masks_provider_keys_used_by_this_app():
    """Resend, Replicate, fal.ai and Google OAuth credentials are masked too."""
    from adpilot.observability import redact

    samples = {
        "resend re_AbC123de_FGhijkLMnopQRstuVWxy rejected": "re_AbC123de_FGhijkLMnopQRstuVWxy",
        "replicate r8_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789": "r8_AbCdEfGhIjKlMnOpQrStUvWxYz0123456789",
        "fal 1234abcd-12ab-12ab-12ab-123456abcdef:0123456789abcdef0123456789abcdef": "0123456789abcdef0123456789abcdef",
        "google ya29.a0AfH6SMBxxxxxxxxxxxxxxxxx": "a0AfH6SMBxxxxxxxxxxxxxxxxx",
        "refresh 1//0gAbCdEfGhIjKlMnOpQrStUvWxYz": "0gAbCdEfGhIjKlMnOpQrStUvWxYz",
    }
    for text, secret in samples.items():
        assert secret not in redact(text), text
    # ordinary text is left alone
    for plain in ("re_render failed for brand acme", "ratio 1/16 at 2026-12-11", "uuid 1234abcd-12ab-12ab-12ab-123456abcdef"):
        assert redact(plain) == plain


def test_log_records_are_redacted_before_any_handler(caplog):
    from adpilot import observability

    observability.install_redaction()
    log = logging.getLogger("adpilot.test")
    with caplog.at_level(logging.INFO, logger="adpilot.test"):
        log.info("calling provider with key %s", "sk-proj-ABCDEFGHIJKLMNOPQRSTUV")
        try:
            raise RuntimeError("upstream said Bearer zzzzzzzzzzzzzzzzzzzz")
        except RuntimeError:
            log.exception("boom")
    text = caplog.text
    assert "ABCDEFGHIJKLMNOPQRSTUV" not in text and "zzzzzzzzzzzzzzzzzzzz" not in text
    assert "[REDACTED" in text


def test_json_formatter_is_one_json_object_with_request_id():
    from adpilot import observability

    rec = logging.LogRecord("adpilot.x", logging.WARNING, __file__, 1, "token=abc123456 seen", (), None)
    tok = observability._request_id.set("req-12345678")
    try:
        line = observability.JsonFormatter().format(rec)
    finally:
        observability._request_id.reset(tok)
    d = json.loads(line)
    assert d["level"] == "warning" and d["request_id"] == "req-12345678"
    assert "abc123456" not in d["msg"]


# --------------------------------------------------------------------------- #
# request ids, sanitised errors, access log
# --------------------------------------------------------------------------- #
def test_request_id_is_returned_and_incoming_one_kept(monkeypatch, tmp_path):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    r = c.get("/health")
    assert len(r.headers["x-request-id"]) >= 8
    r = c.get("/health", headers={"X-Request-ID": "abcDEF12-trace"})
    assert r.headers["x-request-id"] == "abcDEF12-trace"
    r = c.get("/health", headers={"X-Request-ID": "bad id with spaces <script>"})
    assert r.headers["x-request-id"] != "bad id with spaces <script>"
    r = c.get("/health", headers={"cf-ray": "8f1e2d3c4b5a6978-LHR"})
    assert r.headers["x-request-id"] == "8f1e2d3c4b5a6978-LHR"


def test_unhandled_error_is_sanitised(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path)

    def explode():
        raise RuntimeError("db password=supersecret at 10.0.0.5")

    for r in app.router.routes:
        if getattr(r, "path", "") == "/health":
            monkeypatch.setattr(r, "endpoint", explode)
            monkeypatch.setattr(r.dependant, "call", explode)
    c = TestClient(app, raise_server_exceptions=False)
    r = c.get("/health")
    assert r.status_code == 500
    body = r.json()
    assert body["code"] == "internal_error" and body["detail"] == "internal error"
    assert body["request_id"] == r.headers["x-request-id"]
    assert "supersecret" not in r.text and "10.0.0.5" not in r.text


def test_access_log_has_no_query_string(monkeypatch, tmp_path, caplog):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    with caplog.at_level(logging.INFO, logger="adpilot.access"):
        c.get("/readyz?token=topsecretvalue")
    lines = [r for r in caplog.records if r.name == "adpilot.access"]
    assert lines and all("topsecretvalue" not in r.getMessage() for r in lines)
    assert lines[-1].http["path"] == "/readyz" and "ip" in lines[-1].http


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def test_metrics_aggregate_flush_to_store_and_admin_endpoint(monkeypatch, tmp_path):
    app = _fresh(monkeypatch, tmp_path, ADPILOT_REQUIRE_ADMIN_MFA="0")
    from adpilot.observability import metrics

    metrics.reset()
    metrics.incr("provider_failure_openai")
    metrics.incr("provider_failure_openai")
    metrics.observe_ms("gen_copy_image", 1200)
    assert metrics.flush() >= 3
    day = next(iter(metrics.read(1)))
    assert metrics.read(1)[day]["provider_failure_openai"] == 2
    assert metrics.read(1)[day]["gen_copy_image_le_5000"] == 1

    admin, cust = TestClient(app), TestClient(app)
    admin.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"})
    assert cust.get("/admin/api/ops/metrics").status_code == 403
    r = admin.get("/admin/api/ops/metrics?days=2")
    assert r.status_code == 200 and r.json()["days"][day]["provider_failure_openai"] == 2


def test_generation_routes_are_timed(monkeypatch, tmp_path):
    from adpilot.observability import _route_metric

    assert _route_metric("/generate") == "gen_copy_image"
    assert _route_metric("/video") == "gen_video"
    assert _route_metric("/autopilot/launch") == "gen_launch"
    assert _route_metric("/creatives/abc/render") == "gen_render"
    assert _route_metric("/creatives/abc") is None
    assert _route_metric("/brands/acme/map") == "scrape_map"
    assert _route_metric("/brands") is None


def test_metrics_flush_keeps_deltas_when_store_is_down(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot.observability import metrics
    from adpilot.store.jsonstore import JSONStore

    metrics.reset()
    metrics.incr("x_events", 3)

    def down(*a, **k):
        raise ConnectionError("down")

    monkeypatch.setattr(JSONStore, "add_counter", down)
    assert metrics.flush() == 0
    monkeypatch.undo()
    _fresh(monkeypatch, tmp_path)
    assert metrics.flush() == 1


# --------------------------------------------------------------------------- #
# CSRF hardening
# --------------------------------------------------------------------------- #
def test_origin_null_and_cross_site_fetch_metadata_are_rejected(monkeypatch, tmp_path):
    c = TestClient(_fresh(monkeypatch, tmp_path))
    body = {"email": "a@b.com", "password": "password1"}
    assert c.post("/auth/login", json=body, headers={"Origin": "null"}).status_code == 403
    assert c.post("/auth/login", json=body, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    r = c.post("/auth/login", json=body, headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 401                         # reached the endpoint (wrong password)
    assert c.post("/auth/login", json=body).status_code == 401   # server-to-server: no Origin


def test_provider_failures_and_credit_movements_are_counted(monkeypatch):
    from adpilot import entitlements
    from adpilot.observability import metrics
    from adpilot.providers import llm

    metrics.reset()

    class Boom:
        def chat_json(self, *a, **k):
            raise RuntimeError("429 quota")

    monkeypatch.setattr(llm, "build_client", lambda cfg: Boom())
    r = llm.LLMRouter([llm.LLMConfig(provider="openai", api_key="sk-test-not-real", model="m")])
    import pytest

    with pytest.raises(llm.LLMAllFailed):
        r.chat_json("s", "u")
    entitlements._count_credits("consume", "credits", -7)
    snap = metrics.local_snapshot()
    assert snap.get("provider_failure_llm_openai") == 1
    assert snap.get("credits_consume_credits") == 7


def test_site_read_errors_do_not_echo_internal_detail(monkeypatch, tmp_path):
    import requests

    from adpilot.netguard import UnsafeURLError
    from adpilot.observability import fetch_error

    e = fetch_error("read the site", UnsafeURLError("host resolves to a non-public address 10.1.2.3"))
    assert e.status_code == 400 and e.headers["X-AdPilot-Code"] == "blocked_address"
    assert "10.1.2.3" not in e.detail and "non-public" not in e.detail
    e = fetch_error("read the site", requests.ConnectionError("HTTPConnectionPool(host='internal.svc', port=80)"))
    assert e.headers["X-AdPilot-Code"] == "site_unreachable" and "internal.svc" not in e.detail
    e = fetch_error("read the site", RuntimeError("anthropic 401: invalid x-api-key sk-ant-xyz"))
    assert e.headers["X-AdPilot-Code"] == "read_failed" and "sk-ant" not in e.detail and "anthropic" not in e.detail

    # end to end through the endpoint
    app = _fresh(monkeypatch, tmp_path)
    c = TestClient(app)
    c.post("/auth/signup", json={"email": "admin@x.com", "password": "password1"})
    import adpilot.brand.extractor as ex

    def boom(url, **k):
        raise requests.ConnectionError("Max retries exceeded with url: / (Caused by host='10.0.0.7')")

    monkeypatch.setattr(ex, "extract_brand", boom)
    r = c.post("/brands/extract", json={"url": "https://example.com"})
    assert r.status_code == 400 and "10.0.0.7" not in r.text
    assert r.headers["x-adpilot-code"] == "site_unreachable"


def test_launch_errors_keep_user_messages_but_hide_internal_causes(monkeypatch, tmp_path):
    """/autopilot/launch: our own ValueError text reaches the user; any other
    exception (a provider body, an internal host) is replaced by a stable code."""
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from fastapi.testclient import TestClient

    import adpilot.autopilot as ap_mod
    from adpilot.api.app import app

    c = TestClient(app)
    calls = {"exc": ValueError("brand 'nope' not found")}

    def boom(self, *a, **k):
        raise calls["exc"]

    monkeypatch.setattr(ap_mod.Autopilot, "launch", boom)
    r = c.post("/autopilot/launch", json={"brand": "nope", "want_images": False})
    assert r.status_code == 400 and "not found" in r.json()["detail"]
    calls["exc"] = RuntimeError("upstream 500 from http://10.0.0.7:9000/internal body={secret-ish}")
    r = c.post("/autopilot/launch", json={"brand": "nope", "want_images": False})
    assert r.status_code == 400, r.text
    assert "10.0.0.7" not in r.text and "secret-ish" not in r.text
    assert r.headers["x-adpilot-code"] == "launch_failed"
