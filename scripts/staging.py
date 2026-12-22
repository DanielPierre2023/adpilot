"""GitHub staging deploy. Only disposable dev deployments and a private Worker."""

import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from adpilot.staging_access import staging_config_proofs

ROOT = Path(__file__).resolve().parents[1]
CF = ROOT / "deploy/cloudflare"
BRANCH = "refs/heads/feature/phase4-private-tools"
TWIN_BRANCH = "refs/heads/feature/enterprise-twin-studio-v2"


def require(condition, label):
    if not condition:
        raise SystemExit("Staging stopped. Check " + label)


def config(env, *, rehearsal=False):
    sha = env.get("GITHUB_SHA", "")
    require(
        env.get("GITHUB_REPOSITORY") == "DanielPierre2023/adpilot"
        and (env.get("GITHUB_REF") == BRANCH or (env.get("GITHUB_REF") == TWIN_BRANCH and rehearsal and not env.get("STAGING_TENANTS")))
        and env.get("GITHUB_EVENT_NAME") == "push"
        and re.fullmatch("[a-f0-9]{40}", sha)
        and sha == env.get("STAGING_SHA"),
        "branch and STAGING_SHA",
    )
    for field in ("STAGING_PASSWORD", "STAGING_SEED", "STAGING_SETUP_TOKEN"):
        require(re.fullmatch("[a-f0-9]{64}", env.get(field, "")), field)
    require(
        len({env["STAGING_PASSWORD"], env["STAGING_SEED"], env["STAGING_SETUP_TOKEN"]})
        == 3,
        "independent random secrets",
    )
    require(
        re.fullmatch("[a-f0-9]{32}", env.get("STAGING_ACCOUNT_ID", ""))
        and bool(env.get("STAGING_CF_TOKEN")) != bool(env.get("SHARED_WORKERS_TOKEN")),
        "Cloudflare staging credentials",
    )
    url = env.get("STAGING_CONVEX_URL", "")
    match = re.fullmatch(r"https://([a-z0-9-]+)(?:\.[a-z0-9-]+)?\.convex\.cloud", url)
    require(
        match
        and match[1] != "coordinated-otter-408"
        and re.fullmatch(
            "dev:" + re.escape(match[1]) + r"\|[^\s|]+",
            env.get("STAGING_CONVEX_DEPLOY_KEY", ""),
        ),
        "matching Convex development key and URL",
    )
    seed = bytes.fromhex(env["STAGING_SEED"])

    def derive(label):
        return hmac.digest(
            seed, ("adpilot/staging/v1/" + label).encode(), hashlib.sha256
        )

    values = {
        "CONVEX_URL": url,
        "STAGING_PASSWORD": env["STAGING_PASSWORD"],
        "ADPILOT_SETUP_TOKEN": env["STAGING_SETUP_TOKEN"],
        "ADPILOT_ENCRYPTION_KEY": base64.b64encode(derive("encryption")).decode(),
    }
    for key in ("BACKEND_KEY", "CRON_SECRET", "AUTH_SECRET"):
        values["ADPILOT_" + key] = derive(key).hex()
    ids = env.get("STAGING_TENANTS", "")
    require(
        not ids
        or re.fullmatch("[a-f0-9]{16},[a-f0-9]{16}", ids)
        and len(set(ids.split(","))) == 2,
        "STAGING_TENANTS (two distinct synthetic account IDs)",
    )
    tenants = ids.split(",") if ids else []
    for key in ("TOOL_CONTROL", "TOOL_CATALOG", "INTEL_EXPORT", "INTELLIGENCE"):
        values["ADPILOT_" + key] = ids or "disabled"
    values["ADPILOT_WEB_TOOLS"] = json.dumps(
        {a: ["browser", "rebuild", "places"] for a in tenants}
    )
    values["ADPILOT_PRIVATE_TOOLS"] = json.dumps(
        {a: ["desktop", "voice"] for a in tenants}
    )
    values["ADPILOT_PLACES_KEY"] = env.get("STAGING_PLACES_KEY") or ""
    values["ADPILOT_INTELLIGENCE_TOOLS"] = "docs,design,skills,assistant"
    values["ADPILOT_CODE_MAP_ACL"] = "{}"
    values["ADPILOT_BROWSER_KEYS"] = "{}"
    values["ADPILOT_EXPORT_ORIGINS"] = "{}"
    if ids:
        admin = env.get("STAGING_ADMIN_ID", "")
        source = env.get("STAGING_EXPORT_ORIGIN", "")
        token = env.get("STAGING_BROWSER_TOKEN", "")
        require(re.fullmatch("[a-f0-9]{16}", admin), "STAGING_ADMIN_ID")
        require(
            re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+", source),
            "STAGING_EXPORT_ORIGIN",
        )
        require(
            re.fullmatch("[a-f0-9]{64}", token)
            and token
            not in (
                env["STAGING_PASSWORD"],
                env["STAGING_SETUP_TOKEN"],
                env["STAGING_SEED"],
            ),
            "STAGING_BROWSER_TOKEN",
        )
        values["ADPILOT_CODE_MAP_ACL"] = json.dumps(
            {"DanielPierre2023/adpilot": [admin]}
        )
        values["ADPILOT_BROWSER_KEYS"] = json.dumps({tenants[0]: token})
        values["ADPILOT_EXPORT_ORIGINS"] = json.dumps({tenants[0]: [source]})
        require(values["ADPILOT_PLACES_KEY"], "restricted STAGING_PLACES_KEY")
    else:
        values.pop("ADPILOT_PLACES_KEY")
    return values


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(url, headers):
    request = urllib.request.Request(
        url, headers={"User-Agent": "AdPilot-Staging-Readiness/1.0", **headers}
    )
    try:
        with urllib.request.build_opener(NoRedirect).open(
            request, timeout=15
        ) as result:
            payload = json.loads(result.read(65536))
            return result.status, payload if isinstance(payload, dict) else {}
    except urllib.error.HTTPError as error:
        return error.code, {}
    except (OSError, ValueError) as exc:
        print(f"Probe transport or JSON failure: {type(exc).__name__}", flush=True)
        return 0, {}


def verify(origin, values, sha):
    edge = {"X-Staging-Access": values["STAGING_PASSWORD"]}
    cron = {**edge, "X-Cron-Secret": values["ADPILOT_CRON_SECRET"]}
    # Do not send privileged headers until both lower-privilege checks pass.
    for path, headers in (("/readyz", {}), ("/ops/readyz", edge)):
        code, _ = get(origin + path, headers)
        if code != 401:
            print(f"Denial check {path}: expected 401, got {code}", flush=True)
            return False
    public, data = get(origin + "/readyz", edge)
    status, ops = get(origin + "/ops/readyz", cron)
    print(
        f"Readiness HTTP {public}/{status}, "
        f"Convex ready={data.get('ready') is True and ops.get('ready') is True}, "
        f"revision matched={ops.get('staging_revision') == sha}, "
        f"index matched={ops.get('staging_index_matches') is True}",
        flush=True,
    )
    expected = staging_config_proofs(values)
    actual = ops.get("staging_config")
    mismatch = [
        name
        for name, proof in expected.items()
        if not isinstance(actual, dict) or actual.get(name) != proof
    ]
    if mismatch and ops.get("staging_revision") == sha:
        print("Staging configuration mismatch", ", ".join(mismatch), flush=True)
    healthy = (
        bool(expected)
        and not mismatch
        and public == status == 200
        and data.get("ready") is True
        and data.get("backend") == "convex"
        and ops.get("backend") == "convex"
        and ops.get("staging_revision") == sha
        and ops.get("staging_index_matches") is True
        and all(
            ops.get(k) is True
            for k in (
                "ready",
                "backend_key_configured",
                "auth_secret_configured",
                "encryption_key_configured",
                "public_origin_configured",
            )
        )
    )

    if not healthy:
        return False
    # Exercise the application session boundary separately from the edge gate.
    config_status, state = get(origin + "/auth/config", edge)
    session, _ = get(origin + "/auth/me", edge)
    admin, _ = get(origin + "/diag", edge)
    setup = state.get("needs_setup")
    print(
        f"Auth config/session/admin HTTP {config_status}/{session}/{admin}, "
        f"bootstrap required={setup is True}",
        flush=True,
    )
    return (
        config_status == 200
        and isinstance(setup, bool)
        and isinstance(state.get("open_signup"), bool)
        and session == admin == 401
    )


def prepare(root, subdomain, sha, *, twin=False):
    require(re.fullmatch("[a-z0-9-]{1,63}", subdomain), "workers.dev subdomain")
    origin = f"https://adpilot-staging.{subdomain}.workers.dev"
    path = root / "deploy/cloudflare/wrangler.jsonc"
    raw = path.read_text()
    old = "https://adpilot-staging.daniel-dobos.workers.dev"
    require(
        raw.count(old) == 2 and '"ADPILOT_STAGE": "staging"' in raw,
        "Wrangler staging configuration",
    )
    # Generate a runner-only config with no production routes, vars or bindings.
    # This file uses line comments, including trailing comments after JSON values.
    cfg = json.loads(re.sub(r"(?m)\s+//[^\n]*", "", raw.replace(old, origin)))
    target = cfg["env"]["staging"]
    require(
        target["name"] == "adpilot-staging"
        and [c["name"] for c in target["containers"]] == ["adpilot-api-staging"]
        and target["vars"]["ADPILOT_PUBLIC_ORIGIN"] == origin
        and target["vars"]["ADPILOT_ALLOWED_ORIGINS"] == origin
        and target["vars"]["ADPILOT_STAGE"] == "staging"
        and target.get("triggers") == {"crons": ["17 3 * * *"]}
        and not {"routes", "route", "services", "dispatch_namespaces"}.intersection(
            target
        ),
        "staging-only Worker, container and origin",
    )
    # Restart a warm staging instance when deploying a new candidate. The
    # actual revision is always read from the image, never the Worker binding.
    target["vars"]["ADPILOT_STAGE_ROLLOUT"] = sha
    if twin:
        target["vars"]["STAGING_DISABLE_PLACES"] = "1"
    target["workers_dev"] = True
    target["preview_urls"] = False
    path.write_text(
        json.dumps(
            {
                "name": "adpilot-staging",
                "main": "worker/index.ts",
                "compatibility_date": cfg["compatibility_date"],
                "env": {"staging": target},
            }
        )
    )
    docker = root / "Dockerfile"
    lines = [
        line
        for line in docker.read_text().splitlines()
        if not line.startswith(
            ("ENV CONVEX_URL=", "ENV CONVEX_SITE_URL=", "ENV ADPILOT_ALLOWED_ORIGINS=")
        )
    ]
    docker.write_text("\n".join(lines) + f"\nENV ADPILOT_STAGING_REVISION={sha}\n")
    return origin


def ensure_backend_key(cli, convex, backend, expected):
    """Retry a no-overwrite import only by verifying the existing dev key."""
    result = subprocess.run(
        [cli, "env", "set", "--from-file", backend],
        env=convex,
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        # Non-interactive imports can decline to replace even an identical key.
        existing = subprocess.run(
            [cli, "env", "get", "ADPILOT_BACKEND_KEY"],
            env=convex,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        require(
            existing.returncode == 0
            and hmac.compare_digest(existing.stdout.rstrip(b"\r\n"), expected.encode()),
            "Convex environment permissions or existing backend key",
        )


def main():
    e = dict(os.environ)
    rehearsal = e.get("STAGING_SHA") == "qa-" + e.get("GITHUB_SHA", "")
    if rehearsal:
        e["STAGING_SHA"] = e["STAGING_SHA"][3:]
        require(not e.get("STAGING_TENANTS"), "QA mode requires disposable tenants")
    values = config(e, rehearsal=rehearsal)
    account = e["STAGING_ACCOUNT_ID"]
    token = e.get("SHARED_WORKERS_TOKEN") or e["STAGING_CF_TOKEN"]
    status, response = get(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/workers/subdomain",
        {"Authorization": "Bearer " + token},
    )
    require(
        status == 200 and response.get("success"), "Cloudflare Workers subdomain access"
    )
    sha = e["GITHUB_SHA"]
    subdomain = response["result"]["subdomain"]
    if e.get("SHARED_WORKERS_TOKEN"):
        require(subdomain == "daniel-dobos", "shared Workers account identity")
    origin = prepare(ROOT, subdomain, sha, twin=e["GITHUB_REF"] == TWIN_BRANCH)
    if rehearsal:
        from scripts import staging_acceptance as qa

        require(
            origin == qa.ORIGIN and values["CONVEX_URL"] == qa.DEV,
            "QA deployment identity",
        )
        seed = hmac.digest(
            bytes.fromhex(e["STAGING_SEED"]), b"adpilot/qa/v1", hashlib.sha256
        ).hex()
    base = {k: e[k] for k in ("PATH", "HOME", "CI", "LANG") if k in e}
    convex = dict(base, CONVEX_DEPLOY_KEY=e["STAGING_CONVEX_DEPLOY_KEY"])
    cli = ROOT / "node_modules/.bin/convex"
    for value in values.values():
        print(
            "::add-mask::"
            + value.replace("%", "%25").replace("\n", "%0A").replace("\r", "%0D"),
            flush=True,
        )
    with tempfile.TemporaryDirectory() as folder:
        backend = Path(folder) / "backend.env"
        backend.write_text(
            "ADPILOT_BACKEND_KEY=" + values["ADPILOT_BACKEND_KEY"] + "\n"
        )
        # Never overwrite a different existing backend key.
        ensure_backend_key(cli, convex, backend, values["ADPILOT_BACKEND_KEY"])
        subprocess.run([cli, "deploy", "-y"], env=convex, cwd=ROOT, check=True)
        if rehearsal:
            site = e.get("STAGING_EXPORT_ORIGIN", "")
            require(site in ("", qa.APPROVED_SITE), "authorized origin")
            places_failed = site_failed = False
            for kind, enabled in (
                ("places", e.get("STAGING_PLACES_KEY")),
                ("site", site),
            ):
                if not enabled:
                    continue
                with tempfile.TemporaryDirectory() as work:
                    probe = dict(base, ADPILOT_STORE="json", ADPILOT_DATA_DIR=work)
                    if kind == "places":
                        probe["ADPILOT_PLACES_KEY"] = enabled
                    outcome = subprocess.run(
                        [sys.executable, "-m", "scripts.staging_acceptance", kind],
                        env=probe,
                        cwd=ROOT,
                        capture_output=True,
                        timeout=60,
                        text=True,
                    )
                    if outcome.returncode:
                        print("FAIL runner integration", kind, flush=True)
                    else:
                        print("PASS runner integration", kind, flush=True)
                        match = re.search(r"catalog records ([0-9]+)", outcome.stdout)
                        if match:
                            print("Homepage catalog records", int(match[1]), flush=True)
                    if kind == "places":
                        places_failed = bool(outcome.returncode)
                    else:
                        site_failed = bool(outcome.returncode)
            fixture_env = dict(
                base,
                QA_SEED=seed,
                CONVEX_URL=qa.DEV,
                ADPILOT_STORE="convex",
                ADPILOT_BACKEND_KEY=values["ADPILOT_BACKEND_KEY"],
                ADPILOT_ENCRYPTION_KEY=values["ADPILOT_ENCRYPTION_KEY"],
                ADPILOT_SETUP_TOKEN=values["ADPILOT_SETUP_TOKEN"],
            )
            result = subprocess.run(
                [sys.executable, "-m", "scripts.staging_acceptance"],
                cwd=ROOT,
                env=fixture_env,
                capture_output=True,
                timeout=180,
            )
            if result.returncode:
                stages = re.findall(
                    rb"^stage:(store|unhealthy|admin|sealed|created|signup|login|plan)$",
                    result.stderr,
                    re.M,
                )
                stage = stages[-1].decode() if stages else "startup"
                print(
                    "Fixture failure at", stage, "exit", result.returncode, flush=True
                )
                lines = re.findall(
                    rb'File "[^"]*/(staging_acceptance|auth|accounts|users|convex_store)\.py", line ([0-9]+)',
                    result.stderr,
                )
                for module, line in lines[-4:]:
                    print(module.decode(), int(line), flush=True)
            require(
                result.returncode == 0,
                "synthetic fixture provisioning and administrator bootstrap",
            )
            if b"stage:created" in result.stderr.splitlines():
                print(
                    "Fresh development store initialized with synthetic staging operator.",
                    flush=True,
                )
            ids = json.loads(result.stdout)
            qa.rollout(values, ids, site)
            if site:
                print(
                    "::add-mask::" + json.loads(values["ADPILOT_BROWSER_KEYS"])[ids[0]],
                    flush=True,
                )
                print("::add-mask::" + values["ADPILOT_BROWSER_KEYS"], flush=True)
            if e.get("STAGING_PLACES_KEY"):
                values["ADPILOT_PLACES_KEY"] = e["STAGING_PLACES_KEY"]
            print(
                "Confirmed active staging administrator and two separate synthetic owners.",
                flush=True,
            )
        secrets = Path(folder) / "worker.json"
        secrets.write_text(json.dumps(values))
        cloud = dict(
            base,
            CLOUDFLARE_API_TOKEN=token,
            CLOUDFLARE_ACCOUNT_ID=account,
        )
        subprocess.run(
            [
                CF / "node_modules/.bin/wrangler",
                "deploy",
                "--env",
                "staging",
                "--secrets-file",
                secrets,
            ],
            cwd=CF,
            env=cloud,
            check=True,
        )
    for _ in range(24):
        if verify(origin, values, sha):
            print(
                f"Private staging ready at {origin} for {sha}. Live acceptance still required."
            )
            if rehearsal:
                with tempfile.TemporaryDirectory() as work:
                    if site:
                        upstream = Path(work) / "upstream.json"
                        profile = Path(work) / "seccomp.json"
                        for command in [
                            [
                                "curl",
                                "-fsSL",
                                "--retry",
                                "2",
                                "https://raw.githubusercontent.com/microsoft/playwright/v1.66.1/utils/docker/seccomp_profile.json",
                                "-o",
                                upstream,
                            ],
                            [
                                sys.executable,
                                "deploy/browser/profile.py",
                                upstream,
                                profile,
                            ],
                            [
                                "docker",
                                "build",
                                "-f",
                                "deploy/browser/Dockerfile",
                                "-t",
                                "adpilot-browser:v1",
                                ".",
                            ],
                        ]:
                            subprocess.run(
                                command, cwd=ROOT, env=base, check=True, timeout=420
                            )
                        os.environ["ADPILOT_BROWSER_SECCOMP"] = str(profile)
                    qa.run(values, ids, seed, site)
                    if e.get("GITHUB_REF") == TWIN_BRANCH:
                        scopes = []
                        for slot in ("a", "b"):
                            with qa.session(values["STAGING_PASSWORD"]) as client:
                                qa.call(client, "/auth/login", qa.identity(seed, slot))
                                cat = qa.call(client, "/twins")
                                scopes.append(cat["studio_scope"])
                                summary = qa.call(client, "/twins/ops/quality")
                                require("scene_checks" in summary, "Twin quality API")
                        require(all(scopes) and scopes[0] != scopes[1], "Twin account scopes")
                require(not places_failed and not site_failed, "runner integrations")
                print(
                    "Scoped rehearsal passed. External integration and human acceptance gates remain."
                )
            return
        time.sleep(15)
    raise SystemExit(
        "Access, readiness or revision checks failed. Keep the merge blocked."
    )


if __name__ == "__main__":
    main()
