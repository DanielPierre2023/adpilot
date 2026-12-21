"""Synthetic in-process rehearsal. No external provider, publication or credentials."""

import time, collections
from concurrent.futures import ThreadPoolExecutor

from test_agency_api import env
from test_tool_control import tenant, policy, preview
from adpilot.api import agency_api


def test_local_pressure(tenant, monkeypatch):
    owner, c, k, uid, aid = tenant
    policy(owner, daily_units=2)
    monkeypatch.setenv("ADPILOT_INTELLIGENCE", aid)
    paths = [
        "/actions/policy",
        "/intelligence/capabilities",
        "/web-tools?brand=acme",
        "/devices",
        "/marketing-skills?brand=acme",
        "/brands/acme/design-tokens",
    ]
    for path in paths:
        owner.get(path).raise_for_status()

    def get(i):
        start = time.perf_counter()
        r = owner.get(paths[i % len(paths)])
        return r.status_code, (time.perf_counter() - start) * 1000

    for threads in (1, 8, 16):
        with ThreadPoolExecutor(threads) as pool:
            start = time.perf_counter()
            out = list(pool.map(get, range(120)))
            times = sorted(t for code, t in out)
            print(
                threads,
                collections.Counter(code for code, t in out),
                "p50/p95/p99 ms",
                *[round(times[i], 1) for i in [59, 113, 118]],
                "rps",
                round(120 / (time.perf_counter() - start), 1),
            )
            assert all(code == 200 for code, t in out)
    calls = []

    def stub(*args, **kw):
        calls.append(kw)
        return {"queued": True}

    monkeypatch.setattr(agency_api, "create_campaign_kit", stub)
    request = preview(tenant).json()["confirmation"]
    with ThreadPoolExecutor(16) as pool:
        responses = list(
            pool.map(lambda i: owner.post("/actions/confirm", json=request), range(32))
        )
        out = [r.status_code for r in responses]
        print(
            "rejections",
            collections.Counter(
                (r.status_code, r.json().get("detail"))
                for r in responses
                if r.status_code != 200
            ),
        )
        assert all(
            r.json().get("detail") == "daily budget exceeded"
            for r in responses
            if r.status_code == 403
        )
    print("duplicate confirms", collections.Counter(out), "dispatches", len(calls))
    assert (
        out.count(200) == 1
        and out.count(403) + out.count(409) == 31
        and len(calls) == 1
    )
    assert owner.get("/actions/policy").json()["used_units"] == 2
