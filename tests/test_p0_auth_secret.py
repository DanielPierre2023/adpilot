"""Session signing secret, token claims, Secure cookie and HSTS."""
from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient


def _fresh(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    for k in ("ADPILOT_AUTH_SECRET", "ADPILOT_ENV", "ADPILOT_STORE", "ADPILOT_PUBLIC_ORIGIN"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, auth, ratelimit, users

    users.invalidate()
    accounts.invalidate()
    auth._reset_secret_cache()
    ratelimit._hits.clear()
    return auth


def _b64(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()


USER = {"id": "u1", "email": "a@b.com", "role": "owner"}


def test_secret_never_touches_the_store(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path)
    from adpilot import store as store_mod

    class Boom:
        def __getattr__(self, name):
            raise AssertionError(f"store.{name} must not be used for the signing secret")

    monkeypatch.setattr(store_mod, "get_store", lambda: Boom())
    tok = auth.make_token(USER)
    assert auth.parse_token(tok)["sub"] == "u1"


def test_env_secret_is_used(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path, ADPILOT_AUTH_SECRET="x" * 40)
    tok = auth.make_token(USER)
    monkeypatch.setenv("ADPILOT_AUTH_SECRET", "y" * 40)
    assert auth.parse_token(tok) is None          # rotating the env secret invalidates sessions


def test_dev_secret_is_a_private_file(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path)
    auth.make_token(USER)
    p = tmp_path / "data" / ".auth_secret"
    assert p.exists() and (p.stat().st_mode & 0o077) == 0


@pytest.mark.parametrize("env", [{"ADPILOT_ENV": "production"}, {"ADPILOT_STORE": "convex"}])
def test_production_refuses_without_secret(monkeypatch, tmp_path, env):
    auth = _fresh(monkeypatch, tmp_path, **env)
    assert auth.is_production()
    assert not auth.sessions_available()
    with pytest.raises(auth.AuthConfigError):
        auth.make_token(USER)
    assert auth.parse_token("a.b.c") is None


def test_production_rejects_short_secret(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path, ADPILOT_ENV="production", ADPILOT_AUTH_SECRET="short")
    assert not auth.sessions_available()


def test_production_with_secret_works(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path, ADPILOT_ENV="production", ADPILOT_AUTH_SECRET="z" * 48)
    assert auth.parse_token(auth.make_token(USER))["sub"] == "u1"


def test_convex_store_with_explicit_dev_env_is_not_production(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path, ADPILOT_STORE="convex", ADPILOT_ENV="development")
    assert not auth.is_production()


def test_signup_refused_in_production_without_secret(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_ENV="production")
    from adpilot.api.app import app
    from adpilot.users import count_users

    c = TestClient(app)
    r = c.post("/auth/signup", json={"email": "a@b.com", "password": "password1"})
    assert r.status_code == 503
    assert count_users() == 0                     # nothing created


def test_token_claims_and_alg_checks(monkeypatch, tmp_path):
    auth = _fresh(monkeypatch, tmp_path, ADPILOT_AUTH_SECRET="s" * 40)
    tok = auth.make_token(USER)
    claims = auth.parse_token(tok)
    assert claims["iss"] == "adpilot" and claims["aud"] == "adpilot-session"
    h, p, sig = tok.split(".")
    payload = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    # alg=none with an empty signature
    assert auth.parse_token(_b64({"alg": "none", "typ": "JWT"}) + "." + p + ".") is None
    # another alg header with the original signature
    assert auth.parse_token(_b64({"alg": "HS512", "typ": "JWT"}) + "." + p + "." + sig) is None

    import hashlib
    import hmac

    def signed(pl):
        si = h + "." + _b64(pl)
        mac = hmac.new(b"s" * 40, si.encode(), hashlib.sha256).digest()
        return si + "." + base64.urlsafe_b64encode(mac).rstrip(b"=").decode()

    assert auth.parse_token(signed(payload)) is not None          # control: re-signing works
    assert auth.parse_token(signed({**payload, "aud": "other"})) is None
    assert auth.parse_token(signed({**payload, "iss": "other"})) is None
    no_claims = {k: v for k, v in payload.items() if k not in ("iss", "aud")}
    assert auth.parse_token(signed(no_claims)) is None
    assert auth.parse_token(signed({**payload, "exp": 1})) is None


def _signup(c, **headers):
    return c.post("/auth/signup", json={"email": "a@b.com", "password": "password1"}, headers=headers)


def test_cookie_secure_and_hsts_behind_https_proxy(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot.api.app import app

    c = TestClient(app)
    r = _signup(c, **{"x-forwarded-proto": "https"})
    assert r.status_code == 200
    assert "secure" in r.headers["set-cookie"].lower()
    assert "max-age=31536000" in r.headers.get("strict-transport-security", "")


def test_cookie_secure_with_https_public_origin(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path, ADPILOT_PUBLIC_ORIGIN="https://app.example")
    from adpilot.api.app import app

    r = _signup(TestClient(app))
    assert "secure" in r.headers["set-cookie"].lower()
    assert "strict-transport-security" in r.headers


def test_plain_http_has_no_secure_flag_or_hsts(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    from adpilot.api.app import app

    r = _signup(TestClient(app))
    assert r.status_code == 200
    assert "secure" not in r.headers["set-cookie"].lower()
    assert "strict-transport-security" not in r.headers
