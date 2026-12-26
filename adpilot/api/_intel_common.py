"""Shared helpers for the intelligence routes (score, memory, shield, radar, expand)."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Optional

from fastapi import HTTPException

from .. import entitlements as ent

# per-account requests per minute for the LLM-backed intelligence features
_RATE = {"localization": ("ADPILOT_RATE_LOCALIZATION_PER_MIN", 120),
         "local-translate": ("ADPILOT_RATE_LOCAL_TRANSLATE_PER_MIN", 10),
         "local-save": ("ADPILOT_RATE_LOCAL_SAVE_PER_MIN", 12),
         "local-voice": ("ADPILOT_RATE_LOCAL_VOICE_PER_MIN", 12),
         "local-render": ("ADPILOT_RATE_LOCAL_RENDER_PER_MIN", 4),
         "score": ("ADPILOT_RATE_SCORE_PER_MIN", 30), "radar": ("ADPILOT_RATE_RADAR_PER_MIN", 4),
         "expand": ("ADPILOT_RATE_EXPAND_PER_MIN", 6), "memory": ("ADPILOT_RATE_MEMORY_PER_MIN", 60),
         "plan": ("ADPILOT_RATE_PLAN_PER_MIN", 6), "cast": ("ADPILOT_RATE_CAST_PER_MIN", 4),
         "twin": ("ADPILOT_RATE_TWIN_PER_MIN", 12),
         "remix": ("ADPILOT_RATE_REMIX_PER_MIN", 6), "upload_video": ("ADPILOT_RATE_UPLOAD_VIDEO_PER_MIN", 10),
         "cartoon": ("ADPILOT_RATE_CARTOON_PER_MIN", 10), "team": ("ADPILOT_RATE_TEAM_PER_MIN", 4),
         "agent": ("ADPILOT_RATE_AGENT_PER_MIN", 20)}


def rate_limit(kind: str, aid: str) -> None:
    from .. import ratelimit

    env, default = _RATE[kind]
    try:
        limit = max(1, int(os.environ.get(env, "") or default))
    except ValueError:
        limit = default
    if not ratelimit.allow(f"intel-{kind}:{aid}", limit):
        raise HTTPException(429, "too many requests for this account — try again in a minute")


def brand_or_404(slug: str, aid: str, user: Optional[dict]):
    """The account's brand ``slug``, or 404 — also when ``user`` is an agency member
    restricted to clients that don't include it (checked here, not only by the auth
    middleware, which can't see every request body)."""
    from ..config import load_brands
    from .deps import check_brand_access

    check_brand_access(user, slug, "brand")
    b = load_brands(account_id=aid).get(slug or "")
    if not b:
        raise HTTPException(404, "unknown brand")
    return b


@contextmanager
def metered(aid: str, feature: str, units: int = 1):
    """Entitlement-metered LLM work: the account must be active; the work is reserved
    and committed as ``copy`` units (0 credits on every plan) so it shows in the
    ledger; it is released when the block raises. Yields the account's LLM router
    (BYO keys only when the plan includes BYO) or None when no LLM is configured."""
    from ..llm_tasks import account_router

    try:
        acct = ent.require_active(aid)
        res = ent.reserve(aid, "copy", max(1, int(units)), meta={"feature": feature})
    except ent.EntitlementError as e:
        raise ent.http_error(e) from None
    try:
        with account_router(acct) as router:
            yield router
    except BaseException:
        ent.release(res, note=f"{feature} failed")
        raise
    try:
        ent.commit(res, ref=feature)
    except Exception:
        pass


def actor(user: Optional[dict]) -> str:
    return str((user or {}).get("email") or (user or {}).get("id") or "")[:120]
