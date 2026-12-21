"""Opt-in acceptance of two disposable workspaces on the AdPilot dev deployment."""

import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

ORIGIN = "https://adpilot-staging.daniel-dobos.workers.dev"
DEV = "https://rapid-skunk-151.eu-west-1.convex.cloud"


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def identity(seed, slot):
    password = hmac.digest(
        bytes.fromhex(seed), f"staging/fixture/{slot}/v1".encode(), hashlib.sha256
    ).hex()
    return dict(email=f"adpilot-qa-{slot}@example.invalid", password=password)


def ensure_admin(users, auth):
    state = users.bootstrap_state()
    if state == "open":
        token = os.environ.get("ADPILOT_SETUP_TOKEN", "")
        check(
            re.fullmatch("[a-f0-9]{64}", token) and not users.list_users(),
            "fresh staging only",
        )
        password = hmac.digest(
            bytes.fromhex(token), b"adpilot/staging/admin/v1", hashlib.sha256
        ).hex()
        admin = auth.signup(
            email="adpilot-qa-admin@example.invalid",
            password=password,
            name="AdPilot staging operator",
            setup_token=token,
        )
        check(
            admin.get("platformAdmin") and not admin.get("accountId"),
            "operator creation",
        )
        print("stage:created", file=sys.stderr)
    elif state != "active":
        print("stage:sealed", file=sys.stderr)
        raise RuntimeError("operator recovery required")
    check(
        any(u.get("platformAdmin") for u in users.list_users()), "staging administrator"
    )


def fixtures():
    """Only callable in the restricted child process. Never change an existing user."""
    check(
        os.environ["CONVEX_URL"] == DEV and os.environ["ADPILOT_STORE"] == "convex",
        "development store",
    )
    from adpilot import accounts, auth, users
    from adpilot.store import get_store

    print("stage:store", file=sys.stderr)
    store = get_store()
    check(store.url == DEV, "deployment")
    health = store.health()
    if not health["ready"]:
        print("stage:unhealthy", file=sys.stderr)
        raise RuntimeError("store health")
    print("stage:admin", file=sys.stderr)
    ensure_admin(users, auth)
    ids = []
    for slot in ("a", "b"):
        creds = identity(os.environ["QA_SEED"], slot)
        name = "AdPilot QA " + slot
        print("stage:signup", file=sys.stderr)
        if not users.get_user(creds["email"]):
            auth.signup(**creds, name=name)
        print("stage:login", file=sys.stderr)
        user = auth.login(**creds)
        aid = user["accountId"]
        check(
            user["role"] == "owner"
            and not user.get("platformAdmin")
            and user["name"] == name
            and re.fullmatch("[a-f0-9]{16}", aid)
            and aid not in ids,
            "synthetic owner",
        )
        print("stage:plan", file=sys.stderr)
        if accounts.get_or_create(aid)["plan"] != "agency":
            accounts.set_plan(aid, "agency")
        ids.append(aid)
    return ids


APPROVED_SITE = "https://add-individual-solutions.com"


def rollout(values, ids, site=""):
    check(site in ("", APPROVED_SITE), "unapproved QA origin")
    check(
        len(ids) == 2
        and len(set(ids)) == 2
        and all(re.fullmatch("[a-f0-9]{16}", i) for i in ids),
        "two synthetic tenants",
    )
    if site:
        values["ADPILOT_BROWSER_KEYS"] = json.dumps({ids[0]: secrets.token_hex(32)})
        values["ADPILOT_EXPORT_ORIGINS"] = json.dumps({ids[0]: [site]})
    for flag in ("TOOL_CONTROL", "TOOL_CATALOG", "INTEL_EXPORT", "INTELLIGENCE"):
        values["ADPILOT_" + flag] = ",".join(ids)
    values["ADPILOT_WEB_TOOLS"] = json.dumps(
        {i: ["browser", "rebuild", "places"] for i in ids}
    )
    values["ADPILOT_PRIVATE_TOOLS"] = json.dumps({i: ["desktop", "voice"] for i in ids})


def call(client, path, body=None, *, method=None, expected=200, headers=None):
    verb = method or ("POST" if body is not None else "GET")
    r = client.request(verb, path, json=body, headers=headers)
    if r.status_code != expected:
        # No raw response data. Distinguish application denials from proxy errors.
        layer = "application" if r.headers.get("X-AdPilot-Code") else "unclassified"
        print("Unexpected HTTP response", r.status_code, layer, flush=True)
        label = (
            path
            if path in {"/actions/preview", "/actions/inspect", "/actions/policy"}
            else "/" + path.split("/")[1].split("?")[0]
        )
        raise RuntimeError(f"{verb} {label} expected {expected} got {r.status_code}")
    return r.json() if expected < 300 else None


def session(password):
    return httpx.Client(
        base_url=ORIGIN,
        headers={
            "Origin": ORIGIN,
            "X-Staging-Access": password,
            "User-Agent": "AdPilot-Staging-Readiness/1.0",
        },
        follow_redirects=False,
        timeout=45,
    )


def device(a, agent, kind, aid, rid):
    from adpilot.private_tools import protocol

    ticket = call(a, "/devices/pair", dict(kind=kind, name="QA loopback"))
    ticket.pop("expires")
    auth = call(agent, "/private-device/enroll", ticket)
    did = auth["device"]
    headers = {
        "Authorization": "Bearer " + auth["token"],
        "X-Device-Account": aid,
        "X-Device-Kind": kind,
    }
    try:
        call(agent, "/private-device/enroll", ticket, expected=403)
        if kind == "desktop":
            call(
                a,
                "/desktop/jobs",
                dict(device=did, request_id=rid, text="QA sample"),
                expected=202,
            )
            packet = protocol.verify(
                auth,
                call(agent, "/private-device/poll", method="POST", headers=headers),
                "claimed",
            )
            check(packet["text"] == "QA sample", "signed desktop task")
            job = {"job": packet["job"]}
            call(agent, "/private-device/approve", job, headers=headers)
            call(
                agent,
                "/private-device/finish",
                dict(job, status="completed"),
                headers=headers,
            )
        else:
            call(
                a,
                "/local-voice/" + did + "/consent",
                dict(
                    twin_id="tw" + "b" * 20,
                    purpose="internal-review",
                    minutes=10,
                    speaker_authorized=False,
                ),
                expected=422,
            )
    finally:
        call(a, "/devices/" + kind + "/" + did, method="DELETE")
    call(agent, "/private-device/poll", method="POST", headers=headers, expected=403)


def exercise(a, b, agent, ids, places=False, site="", worker_key=""):
    rid = "qa-" + secrets.token_hex(8)
    failures = []

    def test(name, fn):
        try:
            fn()
            print("PASS", name, flush=True)
        except Exception as exc:
            detail = (
                str(exc)
                if type(exc) is RuntimeError
                and str(exc).startswith(("GET /", "POST /", "PUT /", "DELETE /"))
                else type(exc).__name__
            )
            print("FAIL", name, detail, flush=True)
            failures.append(name)

    uid = call(a, "/auth/me")["id"]
    for c, aid in zip((a, b), ids):
        me = call(c, "/auth/me")
        check(
            me["accountId"] == aid
            and not me["platformAdmin"]
            and me["role"] == "owner",
            "owner scope",
        )
        call(c, "/diag", expected=403)
    print("PASS independent sessions and administrator denial", flush=True)
    brand = "qa-studio"
    base = "/brands/" + brand
    for c in (a, b):
        if not any(item["slug"] == brand for item in call(c, "/brands")):
            call(
                c,
                "/brands",
                dict(
                    slug=brand,
                    name="QA Studio",
                    url="https://qa.example.com",
                    languages=["en"],
                ),
            )

    def isolation():
        def read(index):
            start = time.monotonic()
            aid = call((a, b)[index % 2], "/auth/me")["accountId"]
            return aid, (time.monotonic() - start) * 1000

        for workers in (1, 4, 8):
            with ThreadPoolExecutor(workers) as pool:
                results = list(pool.map(read, range(8)))
            check([aid for aid, _ in results] == ids * 4, "mixed sessions")
            ms = sorted(t for _, t in results)
            print(
                f"Session reads concurrency={workers} successful=8 "
                f"median_ms={(ms[3]+ms[4])/2:.0f} max_ms={ms[-1]:.0f}",
                flush=True,
            )

    test("concurrent tenant session isolation", isolation)

    def design():
        path = base + "/design-tokens"
        other = call(b, path)
        version = call(a, path)["version"]
        data = dict(
            expected_version=version,
            headline="QA design",
            tokens={"background": "#112233"},
        )
        check(call(a, path, data, method="PUT")["version"] == version + 1, "version")
        call(a, path, data, method="PUT", expected=409)
        check(call(b, path) == other, "foreign change")

    test("05 design promotion, conflict and second tenant", design)
    test(
        "06 engineering access denied to tenant owner",
        lambda: call(a, "/internal/code-map?q=intel_export", expected=403),
    )

    def docs():
        d = call(a, "/docs/search", dict(query="parser", provider="python"))
        check(d["status"] == "source_matched" and d["results"], "live documentation")

    test("03 official Python documentation", docs)

    def marketing():
        check(
            len(call(a, "/marketing-skills?brand=" + brand)["skills"]) == 32,
            "32 skills",
        )
        draft = call(
            a,
            "/marketing-skills/social-post/draft",
            dict(brand=brand, reviewer=uid, request_id=rid),
        )
        path = "/marketing-skills/drafts/" + draft["id"]
        check(call(a, path)["output"] == draft["output"] and draft["output"], "draft")
        call(b, path, expected=404)

    test("07 skill library and cross-tenant draft isolation", marketing)

    def plan():
        data = call(
            a,
            "/assistant/preview",
            dict(
                brand=brand, reviewer=uid, request_id=rid, steps=[dict(intent="find")]
            ),
        )
        check(
            data["executed_actions"] == 0
            and any(x["slug"] == brand for x in data["steps"][0]["result"]),
            "preview only",
        )

    test("11 assistant read without dispatch", plan)

    def policy():
        path = "/actions/policy"
        old = call(a, path)
        spec = dict(
            brands=[brand],
            roles=["owner"],
            tools=["create_campaign_kit"],
            data_classes=["brand"],
            daily_units=4,
            max_units=3,
            separate_reviewer=False,
        )

        def update(v):
            return call(a, path, dict(expected_version=v, policy=spec), method="PUT")

        update(old["version"])
        key = call(a, "/account/api-keys", dict(name=rid, scopes=["read", "generate"]))
        headers = {"Authorization": "Bearer " + key["key"]}
        catalog = "/api/v1/tool-catalog"
        try:
            tools = call(agent, catalog, headers=headers)["tools"]
            check(
                any(
                    x["id"] == "create_campaign_kit" and x["requires_preview"]
                    for x in tools
                ),
                "catalog",
            )
            preview = call(
                agent,
                "/actions/preview",
                dict(
                    tool="create_campaign_kit",
                    version=1,
                    reviewer=uid,
                    idempotency_key=rid,
                    arguments=dict(brand=brand, n_variants=2),
                ),
                headers=headers,
            )
            call(a, "/actions/inspect", preview["confirmation"])
            spec["daily_units"] = 5
            update(old["version"] + 1)
            call(a, "/actions/inspect", preview["confirmation"], expected=409)
            check(call(a, path)["policy"]["daily_units"] == 5, "policy edit")
            call(
                a,
                path + "/restore",
                dict(
                    expected_version=old["version"] + 2, from_version=old["version"] + 1
                ),
            )
            restored = call(a, path)
            check(
                restored["version"] == old["version"] + 3
                and restored["policy"]["daily_units"] == 4,
                "policy rollback",
            )
            call(a, "/actions/inspect", preview["confirmation"], expected=409)
            check(call(a, path)["used_units"] == old["used_units"], "unexpected charge")
        finally:
            call(a, "/account/api-keys/" + key["id"], method="DELETE")
        call(agent, catalog, headers=headers, expected=401)

    test(
        "01 04 13 registry, policy invalidation and restore, zero spend and revocation",
        policy,
    )
    source = dict(
        brand=brand,
        origin="https://qa.example.com",
        path="/catalog",
        rights_confirmed=False,
    )
    test(
        "02 browser rights guard",
        lambda: call(a, "/browser-runs", dict(source, request_id=rid), expected=422),
    )
    test(
        "09 rebuild rights guard",
        lambda: call(a, "/site-rebuilds", source, expected=422),
    )
    test(
        "10 extraction rights guard",
        lambda: call(
            a, base + "/intel/export", dict(rights_confirmed=False), expected=422
        ),
    )

    if site:
        test(
            "10 authorized read-only export and isolation",
            lambda: export_check(a, b, site),
        )

        test("09 read-only rebuild source check", lambda: rebuild_check(a, b, site))
        if worker_key:
            test(
                "02 live browser queue, two viewports and isolation",
                lambda: browser_check(a, b, agent, ids[0], worker_key, site, rid),
            )

    def lookup():
        result = call(
            a,
            "/places/search",
            dict(query="Museums in Nicosia"),
            expected=200 if places else 503,
        )
        if places:
            check(result["results"], "Places results")

    test("12 Places search" if places else "12 missing Places key denial", lookup)
    for kind in ("voice", "desktop"):
        test(
            "08 voice pairing, consent denial and revoke"
            if kind == "voice"
            else "14 signed desktop delivery and revoke",
            lambda: device(a, agent, kind, ids[0], rid),
        )
    check(not failures, "staging acceptance failed")


def source_for(site):
    check(site == APPROVED_SITE, "site scope")
    return dict(brand="qa-export-site", origin=site, path="/", rights_confirmed=True)


def rebuild_check(a, b, site):
    response = a.post("/site-rebuilds", json=source_for(site))
    if (
        response.status_code == 422
        and response.json().get("detail") == "no usable public paragraphs found"
    ):
        print(
            "UNVERIFIED rebuild download. Homepage has no static paragraphs.",
            flush=True,
        )
        return False
    check(response.status_code == 201, "rebuild creation")
    proof = response.json()
    path = "/site-rebuilds/" + proof["id"]
    call(a, path + "/export", expected=409)
    call(b, path, expected=404)
    call(
        a,
        path + "/approve",
        dict(
            version=proof["version"],
            fingerprint=proof["fingerprint"],
            rights_confirmed=True,
        ),
    )
    download = a.get(path + "/export")
    check(
        download.status_code == 200
        and download.text == proof["html"]
        and "<script" not in download.text.lower(),
        "reviewed download",
    )
    print("PASS reviewed rebuild download", flush=True)
    return True


def browser_check(a, b, agent, aid, key, site, rid):
    from deploy.browser.runner import execute

    headers = {"X-Web-Account": aid, "X-Web-Token": key}
    job = call(a, "/browser-runs", dict(source_for(site), request_id=rid), expected=202)
    path = "/browser-runs/" + job["id"]
    call(b, path, expected=404)
    packet = call(agent, "/web-worker/claim", method="POST", headers=headers)
    lease = packet["job"]
    check(lease and lease["id"] == job["id"], "lease")

    def active():
        return (
            call(agent, "/web-worker/check", lease, headers=headers)["active"] is True
        )

    checks = None
    try:
        checks = execute(packet["html"], active)
    finally:
        call(agent, "/web-worker/finish", dict(lease, checks=checks), headers=headers)
    check(
        checks
        and [c["width"] for c in checks] == [390, 1440]
        and call(a, path)["checks"] == checks,
        "browser results",
    )


def export_check(a, b, site):
    check(site == APPROVED_SITE, "site scope")
    slug = "qa-export-site"
    for client in (a, b):
        if not any(item["slug"] == slug for item in call(client, "/brands")):
            call(
                client,
                "/brands",
                dict(slug=slug, name="QA Export", url=site, languages=["en"]),
            )
    path = f"/brands/{slug}/intel/export"
    body = dict(rights_confirmed=True, origin=site, paths=["/"])
    call(b, path, body, expected=403)
    result = call(a, path, body)
    rows = result["records"]
    counts = result["counts"]
    check(result["sources"] == [site + "/"] and result["brand"] == slug, "source")
    check(
        counts["accepted"] == len(rows)
        and counts["rejected"] == len(result["rejections"])
        and counts["inputs"] == len(rows) + len(result["rejections"]),
        "counts",
    )
    check(
        len({row["id"] for row in rows}) == len(rows)
        and all(
            row["fields"]["name"]
            and row["provenance"]["name"]["source_url"] == site + "/"
            for row in rows
        ),
        "record provenance",
    )
    print("Authorized homepage export records", len(rows), flush=True)
    if not rows:
        print(
            "No structured catalog on homepage. Live populated export remains unverified.",
            flush=True,
        )


def run(values, ids, seed, site=""):
    with (
        session(values["STAGING_PASSWORD"]) as a,
        session(values["STAGING_PASSWORD"]) as b,
        session(values["STAGING_PASSWORD"]) as agent,
    ):
        for slot, c in zip(("a", "b"), (a, b)):
            call(c, "/auth/login", identity(seed, slot))
        exercise(
            a,
            b,
            agent,
            ids,
            bool(values.get("ADPILOT_PLACES_KEY")),
            site,
            json.loads(values["ADPILOT_BROWSER_KEYS"])[ids[0]] if site else "",
        )


def provider_probe(kind):
    # Isolated runner integration checks. No access to deployment or customer data.
    aid = "c" * 16
    check(os.environ["ADPILOT_STORE"] == "json", "temporary store only")
    if kind == "places":
        from adpilot import accounts
        from adpilot.webtools import places

        accounts.set_plan(aid, "agency")
        os.environ["ADPILOT_WEB_TOOLS"] = json.dumps({aid: ["places"]})
        places.configure(aid, {"key": os.environ.pop("ADPILOT_PLACES_KEY"), "revision": 0, "accept_billing": True})
        result = places.request(aid, places.Search(query="Museums in Nicosia", limit=1))
        rows = result["results"]
        check(len(rows) == 1 and rows[0]["name"] and rows[0]["place_id"], "search")
        detail = places.request(aid, places.Lookup(place_id=rows[0]["place_id"]))
        check(detail["results"][0]["name"], "detail")
        print("PASS runner Places search and details")
    elif kind == "site":
        from adpilot.brand import export

        os.environ["ADPILOT_EXPORT_ORIGINS"] = json.dumps({aid: [APPROVED_SITE]})
        result = export.project(
            aid, "qa", APPROVED_SITE, export.ExportRequest(rights_confirmed=True)
        )
        check(result["sources"] == [APPROVED_SITE + "/"], "site source")
        print("PASS runner homepage read, catalog records", len(result["records"]))
    else:
        raise ValueError("unknown probe")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(fixtures()))
    else:
        provider_probe(sys.argv[1])
