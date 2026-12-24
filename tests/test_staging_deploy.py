import base64
import json
import shutil
from pathlib import Path

import pytest
import yaml

from adpilot.staging_access import staging_headers
from scripts import staging as s

SHA = "1" * 40
ORIGIN = "https://adpilot-staging.test.workers.dev"
ENV = dict(
    GITHUB_REPOSITORY="DanielPierre2023/adpilot",
    GITHUB_REF=s.BRANCH,
    GITHUB_EVENT_NAME="push",
    GITHUB_SHA=SHA,
    STAGING_SHA=SHA,
    STAGING_PASSWORD="b" * 64,
    STAGING_SEED="a" * 64,
    STAGING_SETUP_TOKEN="c" * 64,
    STAGING_ACCOUNT_ID="e" * 32,
    STAGING_CF_TOKEN="test",
    STAGING_CONVEX_URL="https://test-123.eu-west-1.convex.cloud",
    STAGING_CONVEX_DEPLOY_KEY="dev:test-123|fake",
)


@pytest.mark.parametrize(
    "change",
    [
        {"STAGING_CONVEX_DEPLOY_KEY": "prod:test-123|fake"},
        {"GITHUB_REF": "refs/heads/main"},
        {
            "STAGING_CONVEX_URL": "https://coordinated-otter-408.convex.cloud",
            "STAGING_CONVEX_DEPLOY_KEY": "dev:coordinated-otter-408|fake",
        },
        {"STAGING_CONVEX_URL": "https://test-123.convex.cloud.invalid"},
        {"STAGING_SHA": ""},
        {"GITHUB_EVENT_NAME": "pull_request"},
        {"STAGING_SEED": "b" * 64},
        {"STAGING_CONVEX_DEPLOY_KEY": "dev:wrong|fake"},
        {"STAGING_TENANTS": "*"},
        {"STAGING_TENANTS": "0" * 16 + "," + "0" * 16},
        {"STAGING_ACCOUNT_ID": ""},
    ],
)
def test_fail_closed(change):
    with pytest.raises(SystemExit):
        s.config(ENV | change)


def test_rollout():
    values = s.config(ENV)
    assert values == s.config(ENV)
    assert len(base64.b64decode(values["ADPILOT_ENCRYPTION_KEY"])) == 32
    assert (
        len(
            {
                values["ADPILOT_" + k]
                for k in ("AUTH_SECRET", "BACKEND_KEY", "CRON_SECRET")
            }
        )
        == 3
    )
    assert values["ADPILOT_WEB_TOOLS"] == "{}"
    a, b = "0" * 16, "1" * 16
    active = s.config(
        ENV
        | dict(
            STAGING_TENANTS=a + "," + b,
            STAGING_EXPORT_ORIGIN="https://example.org",
            STAGING_BROWSER_TOKEN="d" * 64,
            STAGING_ADMIN_ID="9" * 16,
            STAGING_PLACES_KEY="test",
        )
    )
    assert set(json.loads(active["ADPILOT_WEB_TOOLS"])) == {a, b}
    assert set(json.loads(active["ADPILOT_BROWSER_KEYS"])) == {a}
    assert set(json.loads(active["ADPILOT_EXPORT_ORIGINS"])) == {a}


def test_deploy(tmp_path, monkeypatch):
    workflow = yaml.safe_load((s.ROOT / ".github/workflows/staging.yml").read_text())
    assert workflow[True] == {
        "push": {"branches": [ref.removeprefix("refs/heads/") for ref in (s.BRANCH, *s.TWIN_REHEARSALS)]}
    }
    assert all(j["environment"] == "staging" for j in workflow["jobs"].values())
    cf = tmp_path / "deploy/cloudflare"
    cf.mkdir(parents=True)
    shutil.copy(s.CF / "wrangler.jsonc", cf)
    shutil.copy(s.ROOT / "Dockerfile", tmp_path)
    monkeypatch.setattr(s, "ROOT", tmp_path)
    monkeypatch.setattr(s, "CF", cf)
    monkeypatch.setattr(s.os, "environ", ENV)
    calls = []

    def run(cmd, env, **kwargs):
        calls.append(cmd[1])
        assert "STAGING_SEED" not in env
        if cmd[1] == "env":
            assert "CONVEX_DEPLOY_KEY" in env and "CLOUDFLARE_API_TOKEN" not in env
            assert Path(cmd[-1]).read_text().startswith("ADPILOT_BACKEND_KEY=")
            return s.subprocess.CompletedProcess(cmd, 0)
        if "--env" in cmd:
            assert cmd[2:5] == ["--env", "staging", "--secrets-file"]
            assert "CONVEX_DEPLOY_KEY" not in env
            assert json.loads(Path(cmd[-1]).read_text()) == s.config(ENV)

    monkeypatch.setattr(s.subprocess, "run", run)

    def get(url, headers):
        if url.startswith("https://api.cloudflare.com/"):
            return 200, {"success": True, "result": {"subdomain": "test"}}
        assert url.startswith(ORIGIN + "/")
        if url.endswith("/auth/config"):
            return 200, {"needs_setup": True, "open_signup": True}
        if url.endswith(("/auth/me", "/diag")):
            return 401, {}
        if not headers or "/ops/" in url and "X-Cron-Secret" not in headers:
            return 401, {}
        return 200, dict(
            ready=True,
            backend="convex",
            backend_key_configured=True,
            auth_secret_configured=True,
            encryption_key_configured=True,
            public_origin_configured=True,
            staging_revision=SHA,
            staging_index_matches=True,
            staging_config=s.staging_config_proofs(s.config(ENV)),
        )

    monkeypatch.setattr(s, "get", get)
    s.main()
    assert calls == ["env", "deploy", "deploy"]
    values = s.config(ENV)
    for field in s.staging_config_proofs(values):
        assert not s.verify(ORIGIN, {**values, "ADPILOT_" + field: "unexpected"}, SHA)
    assert not s.staging_config_proofs({})
    assert not s.verify(ORIGIN, s.config(ENV), "0" * 40)
    for path in ("/auth/me", "/diag", "/auth/config"):
        monkeypatch.setattr(
            s, "get", lambda u, h: (200, {}) if u.endswith(path) else get(u, h)
        )
        assert not s.verify(ORIGIN, s.config(ENV), SHA)
    assert "coordinated-otter-408" not in (tmp_path / "Dockerfile").read_text()
    assert ORIGIN in (cf / "wrangler.jsonc").read_text()


def test_device_guard(monkeypatch):
    monkeypatch.setenv("ADPILOT_STAGING_ACCESS", "a" * 64)
    monkeypatch.setenv("ADPILOT_STAGING_ORIGIN", ORIGIN)
    assert staging_headers(ORIGIN) == {"X-Staging-Access": "a" * 64}
    with pytest.raises(ValueError):
        staging_headers("https://other.example")


def test_shared_account_identity(monkeypatch):
    with pytest.raises(SystemExit):
        s.config(ENV | {"SHARED_WORKERS_TOKEN": "both"})
    monkeypatch.setattr(
        s.os,
        "environ",
        ENV | {"STAGING_CF_TOKEN": "", "SHARED_WORKERS_TOKEN": "shared"},
    )
    monkeypatch.setattr(
        s,
        "get",
        lambda *args: (200, {"success": True, "result": {"subdomain": "other"}}),
    )
    with pytest.raises(SystemExit, match="identity"):
        s.main()


def test_shared_target(tmp_path):
    cf = tmp_path / "deploy/cloudflare"
    cf.mkdir(parents=True)
    path = cf / "wrangler.jsonc"
    shutil.copy(s.CF / "wrangler.jsonc", path)
    shutil.copy(s.ROOT / "Dockerfile", tmp_path)
    raw = path.read_text()
    for bad in (
        raw.replace('"adpilot-staging"', '"adpilot"'),
        raw.replace('["17 3 * * *"]', '["*/5 * * * *", "17 3 * * *"]'),
        raw.replace("adpilot-api-staging", "adpilot-api"),
    ):
        path.write_text(bad)
        with pytest.raises(SystemExit, match="staging-only"):
            s.prepare(tmp_path, "daniel-dobos", SHA)
    path.write_text(raw)
    s.prepare(tmp_path, "daniel-dobos", SHA)
    cfg = json.loads(path.read_text())
    assert cfg["name"] == "adpilot-staging"
    assert cfg["env"]["staging"]["triggers"]["crons"] == ["17 3 * * *"]
    assert '"crons": ["* * * * *", "17 3 * * *"]' in raw
    assert "vars" not in cfg and "containers" not in cfg
    assert "STRIPE" not in path.read_text()


@pytest.mark.parametrize("statuses", [[403], [401, 502], [401, 401, 503, 200]])
def test_readiness_diagnostics(monkeypatch, capsys, statuses):
    calls = []

    def probe(url, headers):
        calls.append(headers)
        return statuses[len(calls) - 1], {"detail": "sensitive response"}

    monkeypatch.setattr(s, "get", probe)
    values = s.config(ENV)
    assert not s.verify(ORIGIN, values, SHA)
    assert len(calls) == len(statuses)
    assert all("X-Cron-Secret" not in h for h in calls[:3])
    output = capsys.readouterr().out
    assert str(max(statuses)) in output
    assert "sensitive response" not in output
    assert values["STAGING_PASSWORD"] not in output
    assert values["ADPILOT_CRON_SECRET"] not in output


@pytest.mark.parametrize("existing", [b"identical\n", b"different", b""])
def test_repeat_backend_import(monkeypatch, existing, capsys):
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd[2])
        assert "--force" not in cmd
        assert kwargs["stderr"] == s.subprocess.DEVNULL
        if cmd[2] == "set":
            return s.subprocess.CompletedProcess(cmd, 1)
        return s.subprocess.CompletedProcess(cmd, 0, stdout=existing)

    monkeypatch.setattr(s.subprocess, "run", run)
    if existing == b"identical\n":
        s.ensure_backend_key("cli", {}, "backend.env", "identical")
    else:
        with pytest.raises(SystemExit, match="existing backend key"):
            s.ensure_backend_key("cli", {}, "backend.env", "identical")
    assert calls == ["set", "get"]
    assert not capsys.readouterr().out


def test_packaged_index(tmp_path, monkeypatch):
    from adpilot.intelligence import code_map
    from adpilot.staging_access import staging_index_matches
    from scripts.build_code_map import index

    artifact = tmp_path / "symbols.json"
    monkeypatch.setattr(code_map, "ARTIFACT", artifact)
    assert not staging_index_matches(SHA)
    data = index(s.ROOT, SHA, "test")
    try:
        for value, expected in (
            (data, True),
            ({**data, "commit": "2" * 40}, False),
            ({**data, "repository": "another/repo"}, False),
            ({**data, "symbols": {}}, False),
            (None, False),
        ):
            artifact.write_text(json.dumps(value))
            code_map._load.cache_clear()
            assert staging_index_matches(SHA) is expected
            assert not staging_index_matches(None)
    finally:
        code_map._load.cache_clear()


@pytest.mark.parametrize("ref", s.TWIN_REHEARSALS)
def test_twin_branch_requires_disposable_rehearsal(ref):
    env = ENV | {"GITHUB_REF": ref}
    with pytest.raises(SystemExit):
        s.config(env)
    with pytest.raises(SystemExit):
        s.config(env | {"STAGING_TENANTS": "0"*16}, rehearsal=True)
    assert s.config(env, rehearsal=True) == s.config(ENV)


@pytest.mark.parametrize("twin", [True, False])
def test_twin_staging_excludes_retained_places_binding(tmp_path, twin):
    cf = tmp_path / "deploy/cloudflare"
    cf.mkdir(parents=True)
    path = cf / "wrangler.jsonc"
    shutil.copy(s.CF / "wrangler.jsonc", path)
    shutil.copy(s.ROOT / "Dockerfile", tmp_path)
    s.prepare(tmp_path, "daniel-dobos", SHA, twin=twin)
    variables = json.loads(path.read_text())["env"]["staging"]["vars"]
    assert variables.get("STAGING_DISABLE_PLACES") == ("1" if twin else None)


def test_twin_selection_expires_after_one_attempt():
    workflow = yaml.safe_load((s.ROOT / ".github/workflows/staging.yml").read_text())
    jobs = workflow["jobs"]
    check = next(step for step in jobs["prepare"]["steps"] if step.get("id") == "check")
    selector = check["env"]["SELECTED"]
    assert "vars[format('TWIN_QA_{0}_{1}', github.run_id, github.run_attempt)]" in selector
    assert "|| 'unselected'" in selector
    gates = [step["env"]["STAGING_SHA"] for step in jobs["deploy"]["steps"]
             if "STAGING_SHA" in step.get("env", {})]
    assert gates == [selector]
