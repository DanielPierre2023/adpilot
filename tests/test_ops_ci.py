"""CI / deploy workflow invariants: production deploys only run for a green push to
this repository's main branch, after the tests, Convex before Cloudflare."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


def _load(name: str) -> dict:
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def test_deploy_runs_only_for_a_green_push_from_this_repository():
    d = _load("deploy.yml")
    on = d.get("on") or d.get(True)          # PyYAML reads the bare key `on` as True
    assert on["workflow_run"]["workflows"] == ["tests"] and on["workflow_run"]["branches"] == ["main"]
    cond = " ".join(str(d["jobs"]["convex"]["if"]).split())
    # a fork pull request whose branch is called "main" also produces a workflow_run on
    # "main": the event and the head repository must be checked as well
    assert "github.event.workflow_run.conclusion == 'success'" in cond
    assert "github.event.workflow_run.event == 'push'" in cond
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in cond
    assert d["jobs"]["cloudflare"]["needs"] == "convex"
    assert d["jobs"]["verify"]["needs"] == "cloudflare"


def test_ci_runs_the_convex_contract_suite():
    steps = _load("ci.yml")["jobs"]["js"]["steps"]
    assert any("tests/convex/run.sh" in str(s.get("run", "")) for s in steps)
