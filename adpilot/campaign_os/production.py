"""The production team: an adopted plan's visuals, built unasked (MARKETING_TEAM_PROGRAM.md,
phase 3, "the team that produces").

A *production* takes the Calendar the marketing team adopted (the planner plan behind a
team plan) and builds every planned slot on the engine its spec calls for:

* ``still``  — image, carousel and story slots: one directed concept through the same
  run as the Create view (copy + a bespoke background + every placement), billed as
  one standard image;
* ``twin``   — a video slot when the account chose a consented twin whose voice is
  ready: a one-scene script in the slot's hook, rendered through Twin Studio (avatar
  + speech credits, the cheapest footage in the house);
* ``video``  — any other video slot: the video director's storyboard rendered as a
  spot at the chosen footage tier (draft or standard), billed per 15 s block.

Every still goes through the critic round: the pre-flight Creative Score (hook, offer,
contrast, legibility, safe zone, policy). A still under ``CRITIC_MIN`` is rebuilt once
with the critic's notes in its brief, at most ``MAX_RETRIES`` times per run, and the
better of the two is kept. Videos are not re-rendered by the critic (their storyboards
already pass the director's QA and a redo is a person's call in the review).

The run is a job (``team.produce``) that ticks: a couple of stills per tick (each is a
synchronous generation), video and twin renders submitted and polled through their own
jobs. Credits are reserved by each engine as it starts, so the estimate is the honest
ceiling and a slot the balance can no longer cover is marked ``unfunded`` rather than
started. Finished items wait in the review reel (``review``); a person approves a week
or a single item, or asks for a redo. Every produced creative is written back to its
Calendar slot (``creative_ids``, status ``generated``).
"""
from __future__ import annotations

import logging
import re
import secrets
import time
from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field

from .. import jobs, planner
from ..llm_tasks import ask_json, fence
from . import benchmarks as B

_log = logging.getLogger("adpilot.campaign_os.production")

COLLECTION = "team_productions"
JOB_KIND = "team.produce"
TIERS = ("draft", "standard")
ENGINES = ("still", "video", "twin")
ITEM_STATUSES = ("pending", "working", "review", "approved", "failed", "unfunded")
STATUSES = ("queued", "running", "ready", "failed")
CRITIC_MIN = 50                     # the score below which a still is rebuilt once
MAX_RETRIES = 3                     # critic rebuilds per run (each costs one more still)
PER_TICK = 2                        # stills built per job tick (each is a synchronous run)
TICK_S = 8.0
MAX_ITEMS = planner.MAX_SLOTS
VIDEO_CAP_S = 30                    # a directed spot is the network's benchmark minimum, capped
TWIN_MAX_WORDS = 60
_ID = re.compile(r"^pr_[0-9a-f]{16}$")
_FORMATS = {"image": ["square"], "carousel": ["square", "portrait"], "story": ["story"]}
_ASPECT = {"meta": "9:16", "tiktok": "9:16", "google": "16:9", "linkedin": "1:1", "x": "1:1", "reddit": "1:1",
           "amazon": "1:1"}

FAILED_BLOCKED = "The Compliance shield blocked this creative's copy; change the hook or theme and redo it."
FAILED_ENGINE = "The engine could not build this item; redo it or build it by hand from the Calendar."
FAILED_NO_VIDEO = "Video is not included in this plan; upgrade or change the slot to an image."
UNFUNDED = "Not enough credits left for this item; top up, then redo it."


def _now() -> float:
    return time.time()


def _store():
    from ..store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(account_id)


def valid_id(pid: Any) -> bool:
    return isinstance(pid, str) and bool(_ID.match(pid))


# --------------------------------------------------------------------------- #
# routing and the estimate
# --------------------------------------------------------------------------- #
def twin_ready(twin: Optional[dict]) -> bool:
    return bool(twin) and twin.get("status") == "ready" and (twin.get("voice") or {}).get("status") == "ready"


def engine_for(slot: dict, twin: Optional[dict]) -> str:
    if (slot.get("format") or "image") != "video":
        return "still"
    return "twin" if twin_ready(twin) else "video"


def video_seconds(platform: str) -> int:
    secs = B.VIDEO_SECONDS.get(platform)
    return int(min(VIDEO_CAP_S, secs[0])) if secs else 15


def twin_text(slot: dict) -> str:
    """The spoken line of a twin slot when no model writes one (also the estimate's basis)."""
    hook = " ".join(str(slot.get("hook") or "").split())
    theme = " ".join(str(slot.get("theme") or "").split())
    text = (hook + (" " if hook and theme else "") + theme).strip()
    words = text.split()
    return " ".join(words[:TWIN_MAX_WORDS]) or "Here is what we are building this month."


def week_of(pplan: dict, slot: dict) -> int:
    try:
        return (date.fromisoformat(slot["date"]) - date.fromisoformat(pplan["start"])).days // 7 + 1
    except Exception:
        return 1


def item_credits(engine: str, slot: dict, *, tier: str, twin: Optional[dict]) -> int:
    from .. import entitlements as ent
    from ..video import pipeline as pl

    if engine == "still":
        return ent.credits_for("image", 1, quality="standard")
    if engine == "twin":
        from ..twin import speech_rung
        from ..twin.scripts import scene_seconds

        secs = scene_seconds(twin_text(slot))
        return (ent.credits_for("avatar", 1, quality="economy", duration_s=secs)
                + ent.credits_for("speech", 1, quality=speech_rung(twin or {})))
    blocks = pl.blocks(video_seconds(slot.get("platform") or "meta"))
    return ent.credits_for("video", blocks, quality=tier if tier in TIERS else "draft", duration_s=pl.BLOCK)


def video_allowed(aid: str) -> bool:
    from .. import entitlements as ent

    try:
        return bool(ent.plan(ent.plan_of(aid))["video"])
    except Exception:
        return False


def plan_items(pplan: dict, *, tier: str, twin: Optional[dict], weeks: Optional[list[int]] = None,
               video_ok: bool = True) -> list[dict]:
    """The items a production of ``pplan`` would build: every planned slot (not skipped,
    not already generated), optionally only the given weeks. A video slot on a plan
    without video is listed as unavailable (nothing is charged; the run marks it)."""
    out = []
    for s in (pplan.get("slots") or [])[:MAX_ITEMS]:
        if s.get("status") != "planned":
            continue
        wk = week_of(pplan, s)
        if weeks and wk not in weeks:
            continue
        eng = engine_for(s, twin)
        ok = video_ok or eng == "still"
        out.append({"sid": s["sid"], "date": s.get("date"), "time": s.get("time"), "platform": s.get("platform"),
                    "format": s.get("format") or "image", "pillar": s.get("pillar"), "week": wk,
                    "theme": s.get("theme") or "", "hook": s.get("hook") or "", "engine": eng, "available": ok,
                    "credits_est": item_credits(eng, s, tier=tier, twin=twin) if ok else 0})
    return out


def estimate(aid: str, pplan: dict, *, tier: str = "draft", twin: Optional[dict] = None,
             weeks: Optional[list[int]] = None) -> dict:
    from .. import entitlements as ent

    video_ok = video_allowed(aid)
    items = plan_items(pplan, tier=tier, twin=twin, weeks=weeks, video_ok=video_ok)
    by_engine: dict[str, dict] = {}
    for it in items:
        row = by_engine.setdefault(it["engine"], {"items": 0, "credits": 0})
        row["items"] += 1
        row["credits"] += it["credits_est"]
    still = ent.credits_for("image", 1, quality="standard")
    retries = min(MAX_RETRIES, by_engine.get("still", {}).get("items", 0)) * still
    base = sum(it["credits_est"] for it in items)
    try:
        balance = ent.available(aid)
    except Exception:
        balance = None
    return {"items": len(items), "credits": base, "retry_reserve": retries, "ceiling": base + retries,
            "by_engine": by_engine, "tier": tier if tier in TIERS else "draft", "video": video_ok,
            "unavailable": sum(1 for it in items if not it["available"]),
            "twin_id": twin.get("id") if twin_ready(twin) else None,
            "weeks": sorted({it["week"] for it in items}),
            "balance": balance, "affordable": balance is None or balance >= base,
            "per_item": {"still": still, "video_block": ent.credits_for("video", 1, quality=tier if tier in TIERS else "draft"),
                         "twin_block": ent.credits_for("avatar", 1, quality="economy")}}


# --------------------------------------------------------------------------- #
# records
# --------------------------------------------------------------------------- #
def save(account_id: Optional[str], rec: dict) -> dict:
    rid = rec.get("id") if valid_id(rec.get("id")) else "pr_" + secrets.token_hex(8)
    body = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(COLLECTION, rid, body, _acct(account_id))


def get(rid: str, account_id: Optional[str]) -> Optional[dict]:
    if not valid_id(rid):
        return None
    return _store().get_record(COLLECTION, rid, _acct(account_id))


def for_plan(plan: dict, account_id: Optional[str]) -> Optional[dict]:
    rid = plan.get("production_id")
    return get(rid, account_id) if rid else None


def public(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    items = []
    for it in rec.get("items") or []:
        items.append({k: it.get(k) for k in ("sid", "date", "time", "platform", "format", "pillar", "week", "theme",
                                             "hook", "engine", "status", "credits_est", "credits_used", "creative_ids",
                                             "image_url", "video_url", "poster_url", "headline", "primary_text",
                                             "score", "grade", "critic", "verdict", "note", "attempts", "available")})
    done = sum(1 for it in items if it["status"] in ("review", "approved"))
    return {"id": rec.get("id"), "plan_id": rec.get("planId"), "planner_id": rec.get("plannerId"),
            "brand": rec.get("brand"), "status": rec.get("status"), "tier": rec.get("tier"),
            "twin_id": rec.get("twinId"), "items": items, "job_id": rec.get("jobId"), "error": rec.get("error"),
            "retries_left": rec.get("retriesLeft"),
            "totals": {"items": len(items), "done": done,
                       "approved": sum(1 for it in items if it["status"] == "approved"),
                       "failed": sum(1 for it in items if it["status"] in ("failed", "unfunded")),
                       "credits_est": sum(int(it.get("credits_est") or 0) for it in items),
                       "credits_used": sum(int(it.get("credits_used") or 0) for it in items)},
            "createdAt": rec.get("createdAt"), "finishedAt": rec.get("finishedAt"), "updatedAt": rec.get("updatedAt")}


# --------------------------------------------------------------------------- #
# start, review
# --------------------------------------------------------------------------- #
def start(aid: str, plan: dict, pplan: dict, *, tier: str = "draft", twin: Optional[dict] = None,
          weeks: Optional[list[int]] = None) -> dict:
    """Create the production record and its job. Raises ValueError when there is nothing
    to build or a run is already working, QuotaExceeded when the balance cannot cover
    the estimate."""
    from .. import entitlements as ent

    cur = for_plan(plan, aid)
    if cur and cur.get("status") in ("queued", "running"):
        raise ValueError("the production team is still working on this plan")
    tier = tier if tier in TIERS else "draft"
    twin = twin if twin_ready(twin) else None
    est = estimate(aid, pplan, tier=tier, twin=twin, weeks=weeks)
    if not est["items"]:
        raise ValueError("every slot of this plan is built or skipped already")
    if est["balance"] is not None and est["balance"] < est["credits"]:
        raise ent.QuotaExceeded(f"Building these {est['items']} items needs {est['credits']} credits; "
                                f"{est['balance']} left. Top up or build fewer weeks.", code="production_budget")
    items = [{**it, "status": "pending", "credits_used": 0, "creative_ids": [], "attempts": 0, "note": None,
              "ref": {}} for it in plan_items(pplan, tier=tier, twin=twin, weeks=weeks, video_ok=est["video"])]
    rec = save(aid, {"planId": plan.get("id"), "plannerId": pplan.get("id"), "brand": pplan.get("brand"),
                     "status": "queued", "tier": tier, "twinId": twin.get("id") if twin else None,
                     "language": pplan.get("language") or plan.get("language") or "en",
                     "objective": pplan.get("objective") or "awareness", "items": items,
                     "retriesLeft": min(MAX_RETRIES, est["by_engine"].get("still", {}).get("items", 0)),
                     "estimate": est, "seq": 1, "createdAt": _now(), "error": None})
    job = jobs.enqueue(JOB_KIND, {"production_id": rec["id"]}, aid, idempotency_key=f"produce:{rec['id']}:1",
                       max_attempts=3)
    rec["jobId"] = job["id"]
    return save(aid, rec)


def find_item(rec: dict, sid: str) -> Optional[dict]:
    return next((it for it in rec.get("items") or [] if it.get("sid") == sid), None)


def review(aid: str, rec: dict, sid: str, action: str) -> dict:
    """``approve`` a finished item; ``redo`` builds it again (its credits again) through
    a new job tick when the run is not working."""
    it = find_item(rec, sid)
    if it is None:
        raise LookupError("unknown item")
    if action == "approve":
        if it.get("status") != "review":
            raise ValueError("only a finished item can be approved")
        it["status"] = "approved"
        return save(aid, rec)
    if action != "redo":
        raise ValueError("unknown action")
    if it.get("status") in ("pending", "working"):
        raise ValueError("this item is being built")
    it.update(status="pending", note=None, score=None, grade=None, critic=None, verdict=None, ref={},
              creative_ids=[], image_url=None, video_url=None, poster_url=None, headline=None, primary_text=None)
    if rec.get("status") not in ("queued", "running"):
        rec["seq"] = int(rec.get("seq") or 1) + 1
        rec.update(status="queued", error=None, finishedAt=None)
        job = jobs.enqueue(JOB_KIND, {"production_id": rec["id"]}, aid, idempotency_key=f"produce:{rec['id']}:{rec['seq']}",
                           max_attempts=3)
        rec["jobId"] = job["id"]
    return save(aid, rec)


def approve_all(aid: str, rec: dict, week: Optional[int] = None) -> dict:
    for it in rec.get("items") or []:
        if it.get("status") == "review" and (week is None or it.get("week") == week):
            it["status"] = "approved"
    return save(aid, rec)


# --------------------------------------------------------------------------- #
# the job
# --------------------------------------------------------------------------- #
def _user(aid: str) -> dict:
    """The run acts as the account's owner (the person who pressed Build): every brand of
    the account, the account's own credits and keys."""
    return {"accountId": aid, "role": "owner", "id": "production-team", "permissions": []}


def _write_back(aid: str, rec: dict, it: dict) -> None:
    """The produced creative into its Calendar slot."""
    try:
        pplan = planner.get(rec.get("plannerId") or "", aid)
        slot = planner.find_slot(pplan, it["sid"]) if pplan else None
        if slot is None:
            return
        slot["creative_ids"] = list(it.get("creative_ids") or [])[:20]
        slot["status"] = "generated" if slot["creative_ids"] else slot.get("status")
        planner.save(aid, pplan)
    except Exception as e:
        _log.warning("calendar write-back failed for %s/%s: %s", rec.get("id"), it.get("sid"), e)


def _brief(aid: str, rec: dict, it: dict, critique: str = "") -> str:
    from .. import brand_memory as bm

    text = planner.brief_text({"objective": rec.get("objective"), "notes": ""},
                              {"date": it.get("date"), "platform": it.get("platform"), "phase": "", "theme": it.get("theme"),
                               "hook": it.get("hook"), "angle": "story", "format": it.get("format"), "market": ""})
    if it.get("pillar"):
        text += f"\nContent pillar: {it['pillar']}."
    if critique:
        text += "\nThe reviewer rejected the first attempt: " + critique + " Fix exactly these points."
    brief = bm.save_brief(aid, rec.get("brand") or "", "production", text,
                          meta={"production": rec.get("id"), "slot": it.get("sid"), "date": it.get("date")})
    return brief["id"]


def _critic(aid: str, acct: dict, rec: dict, variant) -> dict:
    """Score the variant as the pre-flight Creative Score does (document mode when the
    run laid the creative out, copy mode otherwise). Never raises."""
    from .. import brand_memory as bm
    from .. import creative_doc as cd
    from ..llm_tasks import account_router
    from ..score import engine

    copy = variant.ad_copy
    extra = copy.extra or {}
    text = {"headline": copy.headline or "", "primary_text": copy.primary_text or "",
            "description": copy.description or "", "cta": copy.cta or ""}
    lang = str(copy.language or rec.get("language") or "en")[:8]
    try:
        mem = bm.model_of(rec.get("brand") or "", aid)
    except Exception:
        mem = None
    try:
        with account_router(acct) as llm:
            doc_id = str(extra.get("creative_doc_id") or "")
            drec = cd.get_doc(doc_id, aid) if doc_id else None
            doc = cd.parse_doc(drec) if drec else None
            if isinstance(doc, cd.CreativeDoc):
                res = engine.score_doc(doc, aid, copy=text, memory=mem, language=lang, router=llm,
                                       brand_name=rec.get("brand") or "")
                res["version"] = drec.get("version")
                engine.save_score(doc_id, aid, res)
            else:
                res = engine.score_copy(text, memory=mem, language=lang, router=llm, brand_name=rec.get("brand") or "")
    except Exception as e:
        _log.warning("critic round failed for %s: %s", rec.get("id"), e)
        return {"score": None, "grade": None, "issues": []}
    issues = [str(i.get("message") or "") for i in (res.get("issues") or []) if i.get("message")][:3]
    return {"score": int(res.get("score") or 0), "grade": res.get("grade"), "issues": issues}


def _build_still(aid: str, acct: dict, rec: dict, it: dict, critique: str = "") -> dict:
    """One concept for the slot through the Create run; returns what the item records."""
    from ..api.app import generate_core
    from ..api.schemas import GenerateRequest

    req = GenerateRequest(brand=rec.get("brand") or "", brief_id=_brief(aid, rec, it, critique),
                          platforms=[it.get("platform") or "meta"], objective=rec.get("objective") or "awareness",
                          language=rec.get("language") or None, formats=_FORMATS.get(it.get("format"), ["square"]),
                          want_images=True, n_variants=1)
    adset = generate_core(req, user=_user(aid))
    if not adset.variants:
        raise RuntimeError("the run produced no creative")
    v = adset.variants[0]
    extra = v.ad_copy.extra or {}
    credits = int(((adset.meta or {}).get("credits_used")) or 0)
    if extra.get("blocked"):
        return {"blocked": True, "credits_used": credits}
    crit = _critic(aid, acct, rec, v)
    return {"blocked": False, "credits_used": credits, "creative_ids": [v.id], "image_url": extra.get("image_url"),
            "headline": v.ad_copy.headline, "primary_text": v.ad_copy.primary_text, **crit}


def _apply_still(it: dict, out: dict) -> None:
    it["credits_used"] = int(it.get("credits_used") or 0) + int(out.get("credits_used") or 0)
    it.update(creative_ids=out.get("creative_ids") or [], image_url=out.get("image_url"), headline=out.get("headline"),
              primary_text=out.get("primary_text"), score=out.get("score"), grade=out.get("grade"),
              critic=out.get("issues") or [], status="review")


def _still(aid: str, acct: dict, rec: dict, it: dict) -> None:
    it["attempts"] = int(it.get("attempts") or 0) + 1
    out = _build_still(aid, acct, rec, it)
    if out.get("blocked"):
        it.update(status="failed", note=FAILED_BLOCKED, credits_used=int(it.get("credits_used") or 0) + int(out.get("credits_used") or 0))
        return
    _apply_still(it, out)
    it["verdict"] = "kept"
    score = out.get("score")
    if score is not None and score < CRITIC_MIN and int(rec.get("retriesLeft") or 0) > 0 and _funded(aid, it):
        rec["retriesLeft"] = int(rec["retriesLeft"]) - 1
        it["attempts"] += 1
        try:
            again = _build_still(aid, acct, rec, it, critique="; ".join(out.get("issues") or []) or "the creative scored weak")
        except Exception as e:
            _log.warning("critic rebuild failed for %s/%s: %s", rec.get("id"), it.get("sid"), e)
            again = None
        if again and not again.get("blocked") and (again.get("score") or 0) >= score:
            first_credits = it["credits_used"]
            _apply_still(it, again)
            it["credits_used"] = first_credits + int(again.get("credits_used") or 0)
            it["verdict"] = "rebuilt"
        else:
            if again:
                it["credits_used"] += int(again.get("credits_used") or 0)
            it["verdict"] = "kept_first"


class _TwinLines(BaseModel):
    lines: list[str] = Field(default_factory=list, max_length=3)


def _twin_lines(brand, it: dict, language: str, router) -> list[str]:
    """What the twin says: one to three spoken lines in the slot's hook, written by the
    presenter's council when a model is there, else the hook and theme as they stand."""
    if router is not None:
        from ..specialists import council

        system = council("presenter", "copy", "linguist", language=language, story="copy",
                         task=("Write what a real person says to camera for this social post: 1-3 short spoken lines, "
                               f"at most {TWIN_MAX_WORDS} words in all, in the language asked, opening with the hook as "
                               "the first line, natural speech (contractions, no hashtags, no emoji, no stage "
                               "directions), ending with one clear ask. Answer as JSON: {\"lines\": [\"...\"]}."))
        user = fence("SLOT", f"Brand: {getattr(brand, 'name', '')}\nLanguage: {language}\nHook: {it.get('hook')}\n"
                             f"Theme: {it.get('theme')}\nPillar: {it.get('pillar')}\nNetwork: {it.get('platform')}", 1500)
        try:
            reply = ask_json(router, system, user, _TwinLines, max_tokens=400)
        except Exception:
            reply = None
        lines = [" ".join(str(x).split()) for x in (reply.lines if reply else []) if str(x).strip()]
        if lines and sum(len(x.split()) for x in lines) <= TWIN_MAX_WORDS + 10:
            return lines[:3]
    return [twin_text(it)]


def _start_twin(aid: str, acct: dict, rec: dict, it: dict, brand) -> None:
    from .. import twin as tw
    from ..llm_tasks import account_router
    from ..twin import scripts

    twin = tw.get(aid, rec.get("twinId") or "")
    if not twin_ready(twin):
        raise RuntimeError("the twin is no longer ready")
    with account_router(acct) as router:
        lines = _twin_lines(brand, it, rec.get("language") or "en", router)
    aspect = _ASPECT.get(it.get("platform") or "meta", "9:16")
    srec = scripts.create(aid, twin, {"title": (it.get("hook") or it.get("theme") or "Post")[:60],
                                      "language": rec.get("language") or twin.get("language") or "en",
                                      "rung": "economy", "aspects": [aspect], "caption_style": "highlight",
                                      "scenes": [{"text": ln} for ln in lines]})
    scripts.start_render(aid, srec, twin)
    it["ref"] = {"script_id": srec["id"], "aspect": aspect}
    it["status"] = "working"


def _poll_twin(aid: str, it: dict) -> None:
    from ..twin import scripts

    srec = scripts.get(aid, (it.get("ref") or {}).get("script_id") or "")
    if not srec:
        it.update(status="failed", note=FAILED_ENGINE)
        return
    if srec.get("status") == "ready":
        out = (srec.get("outputs") or {}).get(it["ref"].get("aspect")) or next(iter((srec.get("outputs") or {}).values()), {})
        it.update(status="review", video_url=out.get("url"), poster_url=out.get("poster_url"),
                  creative_ids=[srec["id"]], credits_used=int(srec.get("creditsUsed") or 0),
                  headline=it.get("hook"), primary_text=" ".join(sc.get("text") or "" for sc in srec.get("scenes") or []))
    elif srec.get("status") == "failed":
        it.update(status="failed", note=srec.get("error") or FAILED_ENGINE)


def _start_video(aid: str, acct: dict, rec: dict, it: dict, brand) -> None:
    import secrets as _rand

    from .. import creative_doc as cd
    from .. import entitlements as ent
    from ..generate.video_director import direct_video
    from ..llm_tasks import account_router
    from ..models import Objective, Platform
    from ..video import pipeline as pl
    from ..video.build import doc_from_spec

    plan_spec = ent.plan(ent.plan_of(aid))
    if not plan_spec["video"]:
        raise ent.NotEntitled(FAILED_NO_VIDEO)
    platform = it.get("platform") if it.get("platform") in {p.value for p in Platform} else "meta"
    try:
        objective = Objective(rec.get("objective") or "awareness")
    except ValueError:
        objective = Objective.awareness
    secs = video_seconds(platform)
    aspect = _ASPECT.get(platform, "9:16")
    brief = {"message": f"Hook: {it.get('hook')}. Theme: {it.get('theme')}. Content pillar: {it.get('pillar')}.",
             "must_say": [it.get("hook")] if it.get("hook") else []}
    with account_router(acct) as router:
        spec = direct_video(brand, platform=Platform(platform), objective=objective, language=rec.get("language") or None,
                            user_brief=brief, duration=secs, aspect=aspect, router=router)
    doc = doc_from_spec(spec, brand, doc_id="v" + _rand.token_hex(10), quality=rec.get("tier") or "draft",
                        outputs=[aspect], voice="warm", title=(it.get("hook") or it.get("theme") or "Spot")[:120])
    saved = cd.save_doc(doc, aid)
    out = pl.start_render(saved, aid, initial=True, idempotency_key=f"produce:{rec['id']}:{it['sid']}:{it.get('attempts')}")
    it["ref"] = {"doc_id": saved["id"], "render_id": out["render_id"], "job_id": out["job_id"]}
    it["status"] = "working"


def _poll_video(aid: str, it: dict) -> None:
    from ..video import pipeline as pl

    ref = it.get("ref") or {}
    rrec = pl.reconcile(ref.get("render_id") or "", aid)
    if not rrec:
        it.update(status="failed", note=FAILED_ENGINE)
        return
    if rrec.get("status") == "succeeded":
        res = rrec.get("result") or {}
        it.update(status="review", video_url=res.get("video_url"), poster_url=res.get("poster_url"),
                  creative_ids=[ref.get("doc_id")], credits_used=int(res.get("credits_used") or 0),
                  headline=it.get("hook"), primary_text=it.get("theme"))
    elif rrec.get("status") == "failed":
        it.update(status="failed", note=pl.public_error(rrec.get("error")) or FAILED_ENGINE)


def _funded(aid: str, it: dict) -> bool:
    from .. import entitlements as ent

    try:
        left = ent.available(aid)
    except Exception:
        return True
    return left is None or left >= int(it.get("credits_est") or 0)


def _dispatch(aid: str, acct: dict, rec: dict, it: dict, brand) -> None:
    from .. import entitlements as ent

    if not it.get("available", True):
        it.update(status="failed", note=FAILED_NO_VIDEO)
        return
    if not _funded(aid, it):
        it.update(status="unfunded", note=UNFUNDED)
        return
    try:
        if it["engine"] == "still":
            _still(aid, acct, rec, it)
        elif it["engine"] == "twin":
            it["attempts"] = int(it.get("attempts") or 0) + 1
            _start_twin(aid, acct, rec, it, brand)
        else:
            it["attempts"] = int(it.get("attempts") or 0) + 1
            _start_video(aid, acct, rec, it, brand)
    except ent.QuotaExceeded as e:
        it.update(status="unfunded", note=str(e)[:200] or UNFUNDED)
    except ent.EntitlementError as e:
        it.update(status="failed", note=str(e)[:200] or FAILED_ENGINE)
    except Exception as e:
        # the detail is for the operator; a tenant sees an authored sentence
        _log.warning("production %s item %s (%s) failed: %s: %s", rec.get("id"), it.get("sid"), it.get("engine"),
                     type(e).__name__, str(e)[:300])
        it.update(status="failed", note=FAILED_ENGINE)


@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    from .. import entitlements as ent
    from ..config import load_brands

    aid = ctx.account_id
    rid = str(ctx.payload.get("production_id") or "")
    rec = get(rid, aid)
    if not rec:
        raise jobs.PermanentError("The production record is gone.")
    if rec.get("status") in ("ready", "failed"):
        return {"production_id": rid, "status": rec["status"]}
    brand = load_brands(account_id=aid).get(rec.get("brand") or "")
    if brand is None:
        rec.update(status="failed", error="The brand no longer exists.", finishedAt=_now())
        save(aid, rec)
        raise jobs.PermanentError("The brand no longer exists.")
    try:
        acct = ent.require_active(aid)
    except ent.EntitlementError as e:
        rec.update(status="failed", error=str(e)[:200], finishedAt=_now())
        save(aid, rec)
        raise jobs.PermanentError(str(e)[:200])
    rec["status"] = "running"
    items = rec.get("items") or []
    built = 0
    for it in items:
        if it.get("status") == "working":
            if it["engine"] == "twin":
                _poll_twin(aid, it)
            else:
                _poll_video(aid, it)
            if it["status"] == "review":
                _write_back(aid, rec, it)
            save(aid, rec)
    for it in items:
        if it.get("status") != "pending" or built >= PER_TICK:
            continue
        _dispatch(aid, acct, rec, it, brand)
        built += 1
        if it["status"] == "review":
            _write_back(aid, rec, it)
        save(aid, rec)
    open_items = [it for it in items if it.get("status") in ("pending", "working")]
    done = len(items) - len(open_items)
    ctx.progress(int(done * 95 / max(1, len(items))), f"{done}/{len(items)}")
    if open_items:
        save(aid, rec)
        raise jobs.Reschedule(TICK_S, "building")
    rec.update(status="ready", finishedAt=_now())
    save(aid, rec)
    ctx.progress(100, "ready")
    return {"production_id": rid, "items": len(items),
            "review": sum(1 for it in items if it.get("status") == "review"),
            "failed": sum(1 for it in items if it.get("status") in ("failed", "unfunded"))}
