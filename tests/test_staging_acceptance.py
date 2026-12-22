import base64

import pytest
from fastapi.testclient import TestClient

from scripts import staging_acceptance as qa
from test_agency_api import env, _plan


def test_synthetic_rehearsal(env, monkeypatch):
    from adpilot import netguard

    app, admin, a, aid = env
    b = TestClient(app)
    bid = b.post(
        "/auth/signup",
        json={"email": "other@example.invalid", "password": "testing-only"},
    ).json()["accountId"]
    values = {}
    qa.rollout(values, [aid, bid])
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    for i in [aid, bid]:
        _plan(admin, i, "agency")
    monkeypatch.setenv("ADPILOT_ENCRYPTION_KEY", base64.b64encode(b"z" * 32).decode())
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", "{}")
    monkeypatch.setenv("ADPILOT_PLACES_KEY", "")
    monkeypatch.setattr(
        netguard,
        "safe_get",
        lambda url, **kw: netguard.SafeResponse(
            200,
            {"content-type": "text/html"},
            b'<main><h2 id="parser">Parser</h2><p>The parser reads HTML product pages.</p></main>',
            url,
        ),
    )
    qa.exercise(a, b, TestClient(app), [aid, bid])
    with pytest.raises(RuntimeError):
        qa.rollout({}, [aid, bid], "https://other.example")
    qa.rollout(values, [aid, bid], qa.APPROVED_SITE)
    monkeypatch.setenv("ADPILOT_EXPORT_ORIGINS", values["ADPILOT_EXPORT_ORIGINS"])

    def fetch(url, **kw):
        assert url.startswith(qa.APPROVED_SITE + "/")
        if url.endswith("/robots.txt"):
            return netguard.SafeResponse(200, {}, b"User-agent: *\nAllow: /", url)
        return netguard.SafeResponse(
            200,
            {},
            b'<script type="application/ld+json">{"@type":"Service","name":"QA"}</script>',
            url,
        )

    monkeypatch.setattr(netguard, "safe_get", fetch)
    qa.export_check(a, b, qa.APPROVED_SITE)
    assert not qa.rebuild_check(a, b, qa.APPROVED_SITE)
    import json
    from deploy.browser import runner

    monkeypatch.setenv("ADPILOT_BROWSER_KEYS", values["ADPILOT_BROWSER_KEYS"])

    def execute(document, active):
        assert document and active()
        return [
            dict(
                width=w,
                title=True,
                main=True,
                missing_alt=0,
                headings=1,
                overflow=False,
            )
            for w in [390, 1440]
        ]

    monkeypatch.setattr(runner, "execute", execute)
    qa.browser_check(
        a,
        b,
        TestClient(app),
        aid,
        json.loads(values["ADPILOT_BROWSER_KEYS"])[aid],
        qa.APPROVED_SITE,
        "test-request-12",
    )


def test_qa_scope():
    for ids in (["*", "a" * 16], ["a" * 16] * 2, []):
        with pytest.raises(RuntimeError):
            qa.rollout({}, ids)
    assert (
        qa.identity("1" * 64, "a")["password"] != qa.identity("1" * 64, "b")["password"]
    )


def test_bootstrap_empty_only(monkeypatch, capsys):
    from unittest.mock import Mock

    users, auth = Mock(), Mock()
    monkeypatch.setenv("ADPILOT_SETUP_TOKEN", "a" * 64)
    users.bootstrap_state.return_value = "sealed"
    with pytest.raises(RuntimeError):
        qa.ensure_admin(users, auth)
    users.bootstrap_state.return_value = "active"
    users.list_users.return_value = [{"platformAdmin": True}]
    qa.ensure_admin(users, auth)
    users.bootstrap_state.return_value = "open"
    with pytest.raises(RuntimeError):
        qa.ensure_admin(users, auth)
    auth.signup.assert_not_called()
    users.list_users.side_effect = [[], [{"platformAdmin": True}]]
    auth.signup.return_value = {"platformAdmin": True}
    qa.ensure_admin(users, auth)
    auth.signup.assert_called_once()
    params = auth.signup.call_args.kwargs
    assert params["password"] != params["setup_token"] == "a" * 64
    captured = capsys.readouterr()
    for secret in (params["password"], params["setup_token"]):
        assert secret not in captured.out + captured.err
