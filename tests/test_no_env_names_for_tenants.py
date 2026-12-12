"""Environment-variable names (``ADPILOT_…``) are operator vocabulary. They may appear
in logs and in operator-only endpoints (cron runner, ops), never in a message a
workspace owner, editor or viewer sees: nobody but the platform operator can act on
them (the competitor radar used to tell every owner to "set ADPILOT_META_AD_LIBRARY_TOKEN")."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# operator-only surfaces: cron-secret runners and the owner diagnostics
OPERATOR_FILES = {"adpilot/api/routes_jobs.py", "adpilot/api/routes_ops.py", "adpilot/api/routes_publish.py",
                  "adpilot/media_urls.py", "adpilot/publish/networks/threads.py", "adpilot/api/routes_billing.py"}
TENANT_TEXT = re.compile(r'(?:HTTPException\([^\n]*|errors\.append\([^\n]*|"detail"[^\n]*)ADPILOT_[A-Z_]+')


def test_no_tenant_facing_message_names_an_environment_variable():
    hits = []
    for p in (ROOT / "adpilot").rglob("*.py"):
        rel = p.relative_to(ROOT).as_posix()
        if rel in OPERATOR_FILES:
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if TENANT_TEXT.search(line):
                hits.append(f"{rel}:{i}: {line.strip()}")
    assert not hits, "\n".join(hits)


def test_the_studio_bundle_never_prints_an_environment_variable_name():
    # the one exception is the Help view's operator guide, rendered only for the
    # platform admin (tests/test_help_studio_ext.py checks the gate)
    for p in list((ROOT / "adpilot" / "api" / "static" / "ext").glob("*.js")) + [ROOT / "adpilot" / "api" / "studio.html"]:
        if p.name == "95-help.js":
            continue
        assert "ADPILOT_" not in p.read_text(encoding="utf-8"), p.name


def test_operator_only_exceptions_stay_behind_the_cron_secret_or_the_owner():
    # the operator files above may name variables only on 503s for unconfigured operator features
    for rel in OPERATOR_FILES:
        for line in (ROOT / rel).read_text(encoding="utf-8").splitlines():
            if "ADPILOT_" in line and "HTTPException" in line:
                assert "503" in line, f"{rel}: {line.strip()}"
