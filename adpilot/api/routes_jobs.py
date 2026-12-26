"""Background job endpoints (see adpilot/jobs.py).

* ``POST /jobs/run`` — the cron runner. Public path (no session); authenticates with
  the ``X-Cron-Secret`` header = ``ADPILOT_CRON_SECRET`` (constant-time compare).
  Fails closed: 503 when no secret is configured, 401 on a wrong one. Body (optional):
  ``{"limit": 1-50}``. Stops starting new jobs after ~25 s.
* ``GET /jobs/{job_id}`` — the job's status/progress/result for the caller's own
  account only (404 for any other account's job). Any signed-in role may read.
"""
from __future__ import annotations

import hmac
import os
import time
from typing import Optional

from fastapi import BackgroundTasks, Body, Depends, HTTPException, Request

from .. import jobs
from .deps import (check_brand_access, current_account_id, new_router, optional_user, register_public_path,
                   require_role)

router = new_router(tags=["jobs"])
register_public_path("/jobs/run")

RUN_BUDGET_S = 25.0


@router.post("/jobs/run")
def jobs_run(request: Request, background_tasks: BackgroundTasks,
             body: Optional[dict] = Body(None), _u=Depends(optional_user)):
    want = os.environ.get("ADPILOT_CRON_SECRET", "").strip()
    got = (request.headers.get("x-cron-secret") or "").strip()
    if not want:
        raise HTTPException(503, "job runner disabled: ADPILOT_CRON_SECRET not set")
    if not got or not hmac.compare_digest(got.encode(), want.encode()):
        raise HTTPException(401, "bad cron secret")
    try:
        limit = int((body or {}).get("limit", 10))
    except (TypeError, ValueError):
        raise HTTPException(400, "limit must be a number")
    started = time.time()
    result = jobs.run_pending(limit=max(1, min(50, limit)), deadline=started + RUN_BUDGET_S)
    from ..twin.backfill import schedule
    schedule(background_tasks, result, started)
    return result


@router.get("/jobs/{job_id}")
def jobs_get(job_id: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    rec = jobs.get(job_id, aid)
    if not rec:
        raise HTTPException(404, "unknown job")
    payload = rec.get("payload") if isinstance(rec.get("payload"), dict) else {}
    req = payload.get("request") if isinstance(payload.get("request"), dict) else {}
    brand = payload.get("brand") or req.get("brand")
    if brand:                       # a job for one brand: same client access as the brand
        check_brand_access(_r, brand, "job")
    return jobs.public(rec)


# Local development: run queued jobs in-process (opt-in; production uses the cron).
jobs.start_dev_runner()
