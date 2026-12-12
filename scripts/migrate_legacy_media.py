#!/usr/bin/env python3
"""Bind legacy (unowned) media to its tenant so the server can stop serving it to
every signed-in user (``adpilot/media_migrate.py``; runbook in
deploy/cloudflare/README.md, "Legacy media migration").

Runs against the store the environment selects (the same variables as the app:
``CONVEX_URL`` + ``ADPILOT_BACKEND_KEY`` for Convex, else the JSON store under
``ADPILOT_DATA_DIR``). Keys come from the environment, never the command line.

    python scripts/migrate_legacy_media.py --dry-run          # count, change nothing
    python scripts/migrate_legacy_media.py                    # run / resume to the end
    python scripts/migrate_legacy_media.py --max-tenants 200  # one bounded batch
    python scripts/migrate_legacy_media.py --status
    python scripts/migrate_legacy_media.py --conflicts
    python scripts/migrate_legacy_media.py --assign <media_id>=<account_id>
    python scripts/migrate_legacy_media.py --accept-unverified  # after reviewing --conflicts

Idempotent and resumable: an interrupted run continues after the last finished
tenant; a finished run re-checks every tenant and claims nothing twice. Exit code
0 when the migration is complete with 0 remaining and no collection cut off at the
row cap, 2 when it is complete with conflicts / unverified ids left or a truncated
scan (legacy media stays served), 3 when the scan is not finished yet, 1 on error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="count legacy references; change nothing")
    ap.add_argument("--max-tenants", type=int, default=None, help="scan at most N tenants in this call")
    ap.add_argument("--restart", action="store_true", help="forget the scan progress and rescan every tenant")
    ap.add_argument("--status", action="store_true", help="print the last status and what /ops/readyz reports")
    ap.add_argument("--conflicts", action="store_true", help="list media referenced by more than one tenant")
    ap.add_argument("--assign", metavar="MEDIA_ID=ACCOUNT_ID", help="resolve a conflict: set the owner")
    ap.add_argument("--accept-unverified", action="store_true",
                    help="also give ids referred to by one tenant only from user-written records to that "
                         "tenant (review --conflicts first)")
    a = ap.parse_args(argv)

    from adpilot import media_migrate

    try:
        if a.status:
            out = media_migrate.report()
        elif a.conflicts:
            out = {"conflicts": media_migrate.conflicts()}
        elif a.assign:
            mid, sep, aid = a.assign.partition("=")
            if not sep or not mid or not aid:
                ap.error("--assign takes MEDIA_ID=ACCOUNT_ID")
            out = media_migrate.assign(mid.strip(), aid.strip())
        else:
            out = media_migrate.run(dry_run=a.dry_run, max_tenants=a.max_tenants, restart=a.restart,
                                    accept_unverified=a.accept_unverified)
    except (RuntimeError, ValueError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, sort_keys=True))
    if a.dry_run or a.conflicts or a.assign:
        return 0
    if a.status:
        return 0 if out.get("complete") and out.get("remaining") == 0 and out.get("truncated") == 0 else 2
    if not out.get("complete"):
        return 3
    return 0 if out.get("remaining") == 0 and out.get("truncated") == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
