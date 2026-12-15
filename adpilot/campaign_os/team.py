"""The marketing team that works unasked (MARKETING_TEAM_PROGRAM.md, phase 3).

One question on entry — who is this for: ``company`` / ``creator`` / ``agency`` /
``other`` — is the account's *team profile*. From it and a brand the team runs as a job
(``team.campaign``) through nine steps, each signed by a specialist and saved as it
finishes so the studio shows the feed live:

    research -> positioning -> big idea -> pillars -> 30-day calendar -> creative specs
    -> publishing rules -> measurement -> refresh loop

Every step quotes the benchmark it leans on (``benchmarks.Why``), so a plan is
fact-based and arguable. Themes and hooks for the calendar come from one LLM task
(the planner's) when a model is configured, otherwise from the brand's own facts; the
positioning and the ideas have the same two paths. Nothing here publishes or spends
credits on pictures: a plan is adopted into the Calendar (``adopt``) and each slot is
then generated when its day comes, through the existing planner flow.

Records: ``team_profiles`` (one per account) and ``team_plans`` (per brand run). Both
are tenant records, so they behave the same on the JSON store and on Convex.
"""
from __future__ import annotations

import logging
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field

from .. import jobs, planner
from ..llm_tasks import ask_json, fence
from . import benchmarks as B

_log = logging.getLogger("adpilot.campaign_os")

COLLECTION = "team_plans"
PROFILES = "team_profiles"
JOB_KIND = "team.campaign"
INTENTS = ("company", "creator", "agency", "other")
DAYS = 30
MAX_SLOTS = planner.MAX_SLOTS            # the planner's idea task answers for at most this many
MAX_PLATFORMS = 4
STATUSES = ("queued", "running", "ready", "failed")
STEPS: tuple[tuple[str, str], ...] = (
    ("research", "researcher"), ("positioning", "strategist"), ("idea", "creative_director"),
    ("pillars", "content_lead"), ("calendar", "media_planner"), ("specs", "art_director"),
    ("publishing", "community_manager"), ("measurement", "analyst"), ("refresh", "growth_lead"),
)
ARCS = ("announce", "escalate", "escalate", "payoff")          # week 1..4 of the month
ARC_PHASE = {"announce": "launch", "escalate": "build", "payoff": "push"}
_ID = re.compile(r"^tp_[0-9a-f]{16}$")
_SID = re.compile(r"^s[0-9]{1,3}$")


def _s(v: Any, cap: int) -> str:
    return planner._s(v, cap)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# the team profile (the entry question)
# --------------------------------------------------------------------------- #
def _store():
    from ..store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(account_id)


def _prid(aid: str) -> str:
    return "tpro_" + re.sub(r"[^A-Za-z0-9_-]", "", aid)[:48]


def get_profile(account_id: Optional[str]) -> dict:
    aid = _acct(account_id)
    rec = _store().get_record(PROFILES, _prid(aid), aid) or {}
    return {"intent": rec.get("intent") if rec.get("intent") in INTENTS else None,
            "goal": _s(rec.get("goal"), 300), "niche": _s(rec.get("niche"), 120),
            "primary_platform": _s(rec.get("primary_platform"), 20),
            "followers": {k: int(v) for k, v in (rec.get("followers") or {}).items()
                          if isinstance(v, (int, float)) and k in B.CADENCE},
            "hours_per_week": int(rec.get("hours_per_week") or 0),
            "updatedAt": rec.get("updatedAt")}


def save_profile(account_id: Optional[str], data: dict) -> dict:
    """Store the (validated) entry answers; unknown keys are dropped."""
    aid = _acct(account_id)
    cur = get_profile(aid)
    cur.pop("updatedAt", None)
    for k in ("intent", "goal", "niche", "primary_platform", "followers", "hours_per_week"):
        if k in data and data[k] is not None:
            cur[k] = data[k]
    if cur.get("intent") not in INTENTS:
        cur["intent"] = None
    _store().put_record(PROFILES, _prid(aid), cur, aid)
    return get_profile(aid)


# --------------------------------------------------------------------------- #
# research: what the team reads before it thinks
# --------------------------------------------------------------------------- #
def _intel(brand) -> dict:
    intel = getattr(brand, "site_intel", None) or {}
    return intel if isinstance(intel, dict) else {}


def _list(intel: dict, key: str, cap: int = 6, width: int = 160) -> list[str]:
    return [_s(x, width) for x in (intel.get(key) or []) if x][:cap]


def entry_points(brand, intel: dict) -> list[str]:
    """Category entry points: the buying situations the content must show up in
    (Ehrenberg-Bass). Built from the audiences' pains, the products and the value
    props, eight at most."""
    out: list[str] = []
    for a in (intel.get("audience_profiles") or [])[:4]:
        if isinstance(a, dict):
            pain, desire = _s(a.get("pain"), 120), _s(a.get("desire"), 120)
            if pain:
                out.append(f"When {pain[0].lower() + pain[1:]}")
            if desire:
                out.append(f"When someone wants {desire[0].lower() + desire[1:]}")
    for p in (getattr(brand, "products", None) or [])[:4]:
        out.append(f"When it is time to choose {_s(p, 80)}")
    for v in (getattr(brand, "value_props", None) or [])[:3]:
        out.append(f"When {_s(v, 100)[0].lower() + _s(v, 100)[1:]} matters most")
    seen, uniq = set(), []
    for e in out:
        k = e.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return uniq[:8]


def distinctive_assets(brand, intel: dict) -> list[dict]:
    """The brand's own recognisable devices and whether each works inside two seconds of video."""
    out = []
    if getattr(brand, "logo_url", None):
        out.append({"asset": "logo", "in_two_seconds": True})
    colors = getattr(brand, "colors", None) or []
    if colors:
        out.append({"asset": "colours", "value": ", ".join(str(c) for c in colors[:3]), "in_two_seconds": True})
    if getattr(brand, "tagline", None):
        out.append({"asset": "tagline", "value": _s(brand.tagline, 120), "in_two_seconds": False})
    tone = _list(intel, "tone_words", 4, 40) or [str(t) for t in (getattr(brand, "tone", None) or [])[:4]]
    if tone:
        out.append({"asset": "voice", "value": ", ".join(tone), "in_two_seconds": False})
    return out


def research(brand, profile: dict, *, connected: list[str]) -> dict:
    from ..autopilot import strategy

    intel = _intel(brand)
    try:
        category = strategy.classify(brand)
    except Exception:
        category = "general"
    split = B.split_for(category)
    competitors = _list(intel, "competitors_mentioned", 6, 80)
    return {
        "category": category, "intent": profile.get("intent") or "company",
        "positioning_on_site": _s(intel.get("positioning"), 300),
        "audiences": [{"segment": _s(a.get("segment"), 80), "pain": _s(a.get("pain"), 160), "desire": _s(a.get("desire"), 160)}
                      for a in (intel.get("audience_profiles") or [])[:4] if isinstance(a, dict)],
        "key_messages": _list(intel, "key_messages"), "proof_points": _list(intel, "proof_points"),
        "objections": _list(intel, "objections"), "hooks_on_site": _list(intel, "hooks"),
        "pillars_on_site": _list(intel, "content_pillars"), "competitors": competitors,
        "entry_points": entry_points(brand, intel), "assets": distinctive_assets(brand, intel),
        "connected": list(connected), "split": {"brand": split[0], "activation": split[1]},
        "why": [B.SPLIT_WHY.public(), B.ESOV_WHY.public()],
    }


# --------------------------------------------------------------------------- #
# positioning and the big idea: one LLM task each, with an offline path
# --------------------------------------------------------------------------- #
class _Positioning(BaseModel):
    job_to_be_done: str = Field("", max_length=300)
    tension: str = Field("", max_length=300)
    promise: str = Field("", max_length=300)
    proof_points: list[str] = Field(default_factory=list, max_length=5)
    tone: str = Field("", max_length=200)
    reference: str = Field("", max_length=120)
    show_format: str = Field("", max_length=300)


class _Idea(BaseModel):
    title: str = Field("", max_length=120)
    description: str = Field("", max_length=400)
    entertainment: int = Field(3, ge=1, le=5)
    brand_fit: int = Field(3, ge=1, le=5)
    culture_fit: int = Field(3, ge=1, le=5)
    repeatable: int = Field(3, ge=1, le=5)
    executable: int = Field(3, ge=1, le=5)
    earned_media: int = Field(3, ge=1, le=5)


class _Ideas(BaseModel):
    ideas: list[_Idea] = Field(default_factory=list, max_length=12)


def _system(task: str, language: str) -> str:
    from ..specialists import council

    return council("strategy", "social", "copy", "critic", language=language, story="copy", task=task)


def _brand_text(brand, res: dict) -> str:
    lines = [f"Name: {getattr(brand, 'name', '')}", f"Tagline: {getattr(brand, 'tagline', '') or ''}",
             f"Description: {getattr(brand, 'description', '') or ''}", f"Category class: {res.get('category')}",
             f"Positioning on the site: {res.get('positioning_on_site') or '-'}",
             "Audiences: " + "; ".join(f"{a['segment']} (pain: {a['pain']}; wants: {a['desire']})" for a in res.get("audiences") or []),
             "Key messages: " + "; ".join(res.get("key_messages") or []),
             "Proof points: " + "; ".join(res.get("proof_points") or []),
             "Objections: " + "; ".join(res.get("objections") or []),
             "Products: " + "; ".join(str(p) for p in (getattr(brand, "products", None) or [])[:8]),
             "Value props: " + "; ".join(str(p) for p in (getattr(brand, "value_props", None) or [])[:6]),
             "Entry points: " + "; ".join(res.get("entry_points") or []),
             "Competitors mentioned: " + ", ".join(res.get("competitors") or [])]
    return "\n".join(lines)


_REFERENCE = {"b2b_services": "a calm expert who shows the work (think a senior partner on LinkedIn)",
              "education": "a patient teacher who makes one idea land per post",
              "media": "a sharp newsroom voice: fast, factual, a little dry",
              "lifestyle": "a warm host who lets the pictures breathe",
              "general": "a confident shopkeeper who knows every customer by name"}


def offline_positioning(brand, res: dict, profile: dict) -> dict:
    name = getattr(brand, "name", "") or "the brand"
    aud = (res.get("audiences") or [{}])[0]
    vp = (getattr(brand, "value_props", None) or [])
    products = getattr(brand, "products", None) or []
    promise = res.get("positioning_on_site") or (vp[0] if vp else getattr(brand, "tagline", "") or f"{name}, done properly")
    tension = (res.get("objections") or [None])[0] or aud.get("pain") or "too many choices, too little proof"
    jtbd = aud.get("desire") or (f"get {products[0]} right" if products else f"get what {name} offers, without the usual friction")
    if profile.get("intent") == "creator":
        show = f"A weekly episode where {name} shows one real thing from the week, the same opening line every time"
    else:
        show = f"'{name} in 60 seconds': one product, one real customer situation, one proof, every week, same opening shot"
    return {"job_to_be_done": _s(jtbd, 300), "tension": _s(tension, 300), "promise": _s(promise, 300),
            "proof_points": (res.get("proof_points") or vp)[:3],
            "tone": ", ".join(str(t) for t in (getattr(brand, "tone", None) or [])[:4]) or "clear, warm, specific",
            "reference": _REFERENCE.get(res.get("category") or "general", _REFERENCE["general"]),
            "show_format": _s(show, 300), "source": "offline", "why": [B.SHOW_WHY.public()]}


def positioning(brand, res: dict, profile: dict, *, language: str, router=None) -> dict:
    if router is not None:
        task = ("You are the lead strategist. From the brand facts write a ONE-PAGE positioning as JSON: "
                '{"job_to_be_done": "what the customer hires the brand to do, one sentence", "tension": "the one '
                'enemy or friction the brand fights", "promise": "one sentence, specific, no hype", "proof_points": '
                '["up to 5, only from the facts"], "tone": "3-4 words", "reference": "a human reference for the voice, '
                'one phrase", "show_format": "the repeatable episodic format the brand will own: name it, say what '
                'every episode shows and the opening device a viewer recognises in two seconds"}. Write in the '
                "language asked. Nothing outside the JSON.")
        user = (f"Language: {language}. Audience intent: {profile.get('intent') or 'company'}"
                + (f". Stated goal: {profile.get('goal')}" if profile.get("goal") else "") + "\n"
                + fence("BRAND", _brand_text(brand, res), 5000))
        reply = ask_json(router, _system(task, language), user, _Positioning, max_tokens=1200)
        if reply is not None and reply.promise.strip():
            d = reply.model_dump()
            d["proof_points"] = [_s(p, 200) for p in d["proof_points"] if p][:5]
            d.update(source="llm", why=[B.SHOW_WHY.public()])
            return d
    return offline_positioning(brand, res, profile)


_SCORE_KEYS = ("entertainment", "brand_fit", "culture_fit", "repeatable", "executable", "earned_media")


def _score(idea: dict) -> int:
    return sum(int(idea.get(k) or 0) for k in _SCORE_KEYS)


def offline_ideas(brand, res: dict, pos: dict) -> list[dict]:
    name = getattr(brand, "name", "") or "the brand"
    products = [str(p) for p in (getattr(brand, "products", None) or [])][:3] or ["what we make"]
    ideas = [
        {"title": f"The {name} show", "description": pos.get("show_format") or f"A weekly episode about {products[0]}",
         "entertainment": 4, "brand_fit": 5, "culture_fit": 3, "repeatable": 5, "executable": 5, "earned_media": 3},
        {"title": "Proof, not promises", "description": f"One real customer situation per post, solved with {products[0]}, "
                                                          f"the proof on screen in the first three seconds",
         "entertainment": 3, "brand_fit": 5, "culture_fit": 3, "repeatable": 4, "executable": 5, "earned_media": 2},
        {"title": "Answer the objection", "description": "Each episode takes one objection people raise and answers it "
                                                         "on camera, inviting the next one in the comments",
         "entertainment": 3, "brand_fit": 4, "culture_fit": 4, "repeatable": 5, "executable": 5, "earned_media": 3},
    ]
    for o in (res.get("objections") or [])[:1]:
        ideas[2]["description"] = f"Start with: '{o}'. " + ideas[2]["description"]
    return ideas


def big_idea(brand, res: dict, pos: dict, *, language: str, router=None) -> dict:
    """Ten ideas scored on six criteria; the top two are kept, the stronger piloted small first."""
    ideas: list[dict] = []
    source = "offline"
    if router is not None:
        task = ("You are the creative director of a top agency. Propose TEN campaign ideas for this brand, each a "
                "repeatable device (a show, a ritual, a character, a stunt arc) not a one-off post. Score each 1-5 on "
                "entertainment, brand_fit, culture_fit, repeatable, executable (in-house, small first), earned_media. "
                'Reply with JSON only: {"ideas": [{"title": "...", "description": "two sentences: what people see, why '
                'they share it", "entertainment": 4, "brand_fit": 5, "culture_fit": 3, "repeatable": 5, "executable": 4, '
                '"earned_media": 3}]}. Write in the language asked.')
        user = (f"Language: {language}.\nPositioning: {pos.get('promise')} | tension: {pos.get('tension')} | show: "
                f"{pos.get('show_format')}\n" + fence("BRAND", _brand_text(brand, res), 5000))
        reply = ask_json(router, _system(task, language), user, _Ideas, max_tokens=3000)
        if reply is not None and len(reply.ideas) >= 3:
            ideas = [i.model_dump() for i in reply.ideas if i.title.strip()]
            source = "llm"
    if not ideas:
        ideas = offline_ideas(brand, res, pos)
    for i in ideas:
        i["title"], i["description"] = _s(i.get("title"), 120), _s(i.get("description"), 400)
        i["score"] = _score(i)
    ideas.sort(key=lambda i: -i["score"])
    for n, i in enumerate(ideas):
        i["keep"] = n < 2
        i["pilot"] = n == 0
    return {"ideas": ideas[:10], "source": source, "why": [B.PILOT_WHY.public(), B.SHOW_WHY.public()]}


# --------------------------------------------------------------------------- #
# pillars, calendar, specs, publishing, measurement, refresh
# --------------------------------------------------------------------------- #
_PILLAR_TEXT = {
    "company": {"show": "The show: the repeatable episode from the big idea", "proof": "Product proof and entry points: real situations, real results",
                "community": "Community: replies, user content, questions answered in public",
                "culture": "Culture and tentpoles: seasonal moments and conversations the brand can join honestly",
                "offer": "Offers and activation: the clear ask, dated"},
    "creator": {"show": "The show: your repeatable format, same opening every time", "proof": "Behind the work: how you do it, what it took",
                "community": "Community: replies, duets, questions from comments", "culture": "Trends and moments, only when they fit the show",
                "offer": "Asks: follow, subscribe, the link, a product or a deal"},
}


def pillars(res: dict, pos: dict, intent: str) -> dict:
    texts = _PILLAR_TEXT["creator" if intent == "creator" else "company"]
    split = res.get("split") or {"brand": 60, "activation": 40}
    rows = []
    for key, share in B.PILLAR_SHARES:
        desc = texts[key]
        if key == "show" and pos.get("show_format"):
            desc = _s(pos["show_format"], 300)
        rows.append({"key": key, "share": share, "description": desc})
    # the activation pillar takes the activation share of the split, the rest is scaled to fit
    act = int(split.get("activation") or 40)
    offer = next(r for r in rows if r["key"] == "offer")
    offer["share"] = max(5, min(40, act // 2))
    rest = [r for r in rows if r["key"] != "offer"]
    total = sum(r["share"] for r in rest)
    room = 100 - offer["share"]
    acc = 0
    for r in rest[:-1]:
        r["share"] = max(5, round(r["share"] * room / max(1, total)))
        acc += r["share"]
    rest[-1]["share"] = max(5, room - acc)
    return {"pillars": rows, "split": split, "why": [B.SPLIT_WHY.public()]}


def _weeks(start: date) -> list[tuple[date, date]]:
    end = start + timedelta(days=DAYS - 1)
    out, d = [], start
    while d <= end:
        e = min(end, d + timedelta(days=6))
        out.append((d, e))
        d = e + timedelta(days=1)
    return out


def _pick_days(week_start: date, week_end: date, platform: str, n: int) -> list[date]:
    """``n`` posting days in the week, the network's best weekdays first; a network that
    posts more than once a day (X) repeats its best days."""
    pref = list(B.window_for(platform)["days"])
    order = pref + [d for d in planner.PREFERRED_WEEKDAYS if d not in pref]
    rank = {wd: i for i, wd in enumerate(order)}
    days = [week_start + timedelta(days=i) for i in range((week_end - week_start).days + 1)]
    days.sort(key=lambda d: rank.get(d.weekday(), 9))
    return sorted(days[i % len(days)] for i in range(max(0, n)))


def _format_cycle(platform: str, n: int) -> list[str]:
    mix = B.FORMAT_MIX.get(platform) or (("image", 1.0),)
    out: list[str] = []
    for fmt, share in mix:
        out += [fmt] * max(1, round(share * n))
    return out[:n] or [mix[0][0]]


def _pillar_cycle(rows: list[dict], n: int) -> list[str]:
    weights = [(r["key"], r["share"]) for r in rows if r["key"] != "offer"] + [("offer", next(r["share"] for r in rows if r["key"] == "offer"))]
    out: list[str] = []
    acc = {k: 0.0 for k, _ in weights}
    for _ in range(n):
        for k, w in weights:
            acc[k] += w
        best = max(acc, key=acc.get)
        out.append(best)
        acc[best] -= 100
    return out


def calendar(brand, res: dict, pos: dict, idea: dict, pil: dict, *, start: date, platforms: list[str],
             intent: str, profile: dict, objective: str, language: str, router=None) -> dict:
    """Thirty days of dated slots: each network at its benchmark cadence on its best days,
    the week's formats mixed, pillars rotated by share, hook archetypes rotated, the
    month shaped as announce -> escalate -> pay-off; themes and hooks from the planner's
    idea task (or the brand's facts)."""
    platforms = [p for p in platforms if p in B.CADENCE][:MAX_PLATFORMS] or ["meta"]
    stage = None
    per_week: dict[str, int] = {}
    for p in platforms:
        per_week[p] = int(B.cadence_for(p)["target"])
    if intent == "creator":
        primary = profile.get("primary_platform") if profile.get("primary_platform") in platforms else platforms[0]
        stage = B.creator_stage((profile.get("followers") or {}).get(primary, 0))
        per_week[primary] = max(per_week[primary], int(stage["posts_per_week"]))
    weeks = _weeks(start)
    rows: list[dict] = []
    kept = [i for i in idea.get("ideas") or [] if i.get("keep")]
    pcycle_src = pil["pillars"]
    for wi, (ws, we) in enumerate(weeks):
        arc = ARCS[min(wi, len(ARCS) - 1)]
        for p in platforms:
            n = per_week[p]
            if (we - ws).days < 6:                                    # a partial last week
                n = max(1, round(n * ((we - ws).days + 1) / 7))
            days = _pick_days(ws, we, p, n)
            fmts = _format_cycle(p, len(days))
            pills = _pillar_cycle(pcycle_src, len(days))
            hours = B.window_for(p)["hours"]
            same_day: dict[str, int] = {}
            for k, d in enumerate(days):
                nth = same_day.get(d.isoformat(), 0)
                same_day[d.isoformat()] = nth + 1
                hour = min(int(hours[1]), int(hours[0]) + 2 * nth)
                rows.append({"date": d.isoformat(), "time": f"{hour:02d}:00", "platform": p,
                             "format": fmts[k % len(fmts)], "pillar": pills[k % len(pills)],
                             "archetype": B.HOOK_ARCHETYPES[len(rows) % len(B.HOOK_ARCHETYPES)],
                             "arc": arc, "phase": ARC_PHASE[arc], "market": "", "holiday": "",
                             "idea": kept[0]["title"] if (kept and pills[k % len(pills)] == "show") else ""})
    rows.sort(key=lambda r: (r["date"], r["platform"]))
    if len(rows) > MAX_SLOTS:                                        # thin evenly, keep the shape
        step = len(rows) / MAX_SLOTS
        rows = [rows[int(i * step)] for i in range(MAX_SLOTS)]
    for i, r in enumerate(rows):
        r["sid"] = f"s{i + 1}"
    notes = (f"Positioning: {pos.get('promise')}. Tension: {pos.get('tension')}. Show format: {pos.get('show_format')}. "
             f"Big idea: {kept[0]['title'] + ' - ' + kept[0]['description'] if kept else '-'}. "
             "Each slot names its pillar and hook archetype (value_promise / statement_of_intent / question): "
             "write the hook in that archetype and the theme inside that pillar.")
    for r in rows:
        r["theme_hint"] = f"pillar {r['pillar']}, hook archetype {r['archetype']}"
    ideas, source = planner.ideas_for(brand, None, objective=objective, budget=0.0,
                                      currency=str(getattr(brand, "currency", "") or "EUR"), language=language,
                                      notes=notes, slots=rows, router=router)
    for r, idea_row in zip(rows, ideas["slots"]):
        r.update(theme=idea_row["theme"], hook=idea_row["hook"], angle=idea_row["angle"], status="planned")
        r.pop("theme_hint", None)
        if source == "offline":
            r["hook"] = offline_hook(r["archetype"], r["theme"], pos)
    why = [B.cadence_for(p)["why"].public() for p in platforms] + [B.MIN_POSTS_WHY.public(), B.WINDOWS_WHY.public(),
                                                                    B.HOOK_WHY.public()]
    if stage is not None:
        why.append(stage["why"].public())
    end = start + timedelta(days=DAYS - 1)
    return {"start": start.isoformat(), "end": end.isoformat(), "platforms": platforms, "per_week": per_week,
            "slots": rows, "summary": _s(ideas.get("summary"), 1200), "source": source,
            "stage": ({"key": stage["key"], "posts_per_week": stage["posts_per_week"], "seconds": list(stage["seconds"]),
                       "platforms": stage["platforms"]} if stage else None),
            "why": why}


def offline_hook(archetype: str, theme: str, pos: dict) -> str:
    """A first line in the slot's hook archetype when no model wrote one: the fact the
    theme names (the planner's offline themes read "verb: fact"), framed as a value
    promise, a statement of intent or a question."""
    fact = _s(theme.split(": ", 1)[-1] if ": " in theme else theme, 160).rstrip(".")
    if archetype == "value_promise":
        return f"What you get: {fact}."
    if archetype == "statement_of_intent":
        return f"We set out to prove one thing: {fact}."
    tension = _s(pos.get("tension") or "", 120).rstrip(".")
    return f"Still dealing with {tension[0].lower() + tension[1:]}? {fact}." if tension else f"What would {fact} change for you?"


def specs(platforms: list[str]) -> dict:
    return {"platforms": {p: B.specs_for(p) for p in platforms}, "why": [B.HOOK_WHY.public(), B.SAFE_ZONE["why"].public()]}


def publishing(platforms: list[str], connected: list[str]) -> dict:
    t = B.THRESHOLDS
    return {
        "windows": {p: {"days": list(B.window_for(p)["days"]), "hours": list(B.window_for(p)["hours"])} for p in platforms},
        "stagger_minutes": 60,
        "reply_within_hours": t["reply_within_hours"], "reply_window_hours": t["reply_window_hours"],
        "boost_when_er_multiple": t["boost_multiple"],
        "ai_disclosure": True,                       # synthetic media is flagged on publish (platform flags)
        "not_connected": [p for p in platforms if p not in connected],
        "why": [B.window_for(p)["why"].public() for p in platforms] + [B.REPLY_WHY.public(), B.THRESHOLD_WHY["boost"].public()],
    }


# --------------------------------------------------------------------------- #
# the run
# --------------------------------------------------------------------------- #
def _connected_platforms(aid: str) -> list[str]:
    try:
        from ..api.routes_studio import _connected_platforms as conn

        return list(conn(aid))
    except Exception:
        return []


def build(brand, profile: dict, *, account_id: Optional[str], objective: str = "awareness", start: Optional[date] = None,
          platforms: Optional[list[str]] = None, language: str = "", router=None,
          on_step: Optional[Callable[[str, dict], None]] = None) -> dict:
    """Run the nine steps; ``on_step(key, plan_so_far)`` is called after each one."""
    intent = profile.get("intent") if profile.get("intent") in INTENTS else "company"
    start = start or (datetime.now(timezone.utc).date() + timedelta(days=1))
    language = (language or (getattr(brand, "languages", None) or ["en"])[0] or "en")[:20]
    connected = _connected_platforms(account_id) if account_id else []
    wanted = [p for p in (platforms or []) if p in B.CADENCE] or [p for p in connected if p in B.CADENCE][:MAX_PLATFORMS] or ["meta", "tiktok"]
    if intent == "creator" and profile.get("primary_platform") in B.CADENCE and profile["primary_platform"] not in wanted:
        wanted.insert(0, profile["primary_platform"])
    wanted = wanted[:MAX_PLATFORMS]
    plan: dict = {"brand": str(getattr(brand, "slug", "")), "intent": intent, "objective": objective, "language": language,
                  "platforms": wanted, "steps": [{"key": k, "role": r, "status": "pending"} for k, r in STEPS]}

    def done(key: str, payload: dict) -> None:
        plan[key] = payload
        for st in plan["steps"]:
            if st["key"] == key:
                st["status"] = "done"
                st["source"] = payload.get("source", "rules")
        if on_step:
            on_step(key, plan)

    res = research(brand, profile, connected=connected)
    done("research", res)
    pos = positioning(brand, res, profile, language=language, router=router)
    done("positioning", pos)
    idea = big_idea(brand, res, pos, language=language, router=router)
    done("idea", idea)
    pil = pillars(res, pos, intent)
    done("pillars", pil)
    cal = calendar(brand, res, pos, idea, pil, start=start, platforms=wanted, intent=intent, profile=profile,
                   objective=objective, language=language, router=router)
    done("calendar", cal)
    done("specs", specs(wanted))
    done("publishing", publishing(wanted, connected))
    done("measurement", B.measurement())
    done("refresh", B.refresh_rules())
    plan["source"] = "llm" if any(plan[k].get("source") == "llm" for k in ("positioning", "idea", "calendar")) else "offline"
    plan["summary"] = cal.get("summary") or pos.get("promise") or ""
    return plan


# --------------------------------------------------------------------------- #
# records + the job
# --------------------------------------------------------------------------- #
def valid_id(pid: Any) -> bool:
    return isinstance(pid, str) and bool(_ID.match(pid))


def save(account_id: Optional[str], plan: dict) -> dict:
    pid = plan.get("id") if valid_id(plan.get("id")) else "tp_" + secrets.token_hex(8)
    rec = {k: v for k, v in plan.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(COLLECTION, pid, rec, _acct(account_id))


def get(pid: str, account_id: Optional[str]) -> Optional[dict]:
    if not valid_id(pid):
        return None
    return _store().get_record(COLLECTION, pid, _acct(account_id))


def list_for(account_id: Optional[str], brand: Optional[str] = None, limit: int = 20) -> list[dict]:
    from ..store.records import newest_first

    rows = _store().list_records(COLLECTION, _acct(account_id), where={"brand": brand} if brand else None,
                                 limit=max(1, min(100, int(limit))))
    return newest_first(rows)


def delete(pid: str, account_id: Optional[str]) -> bool:
    if not valid_id(pid):
        return False
    return _store().delete_record(COLLECTION, pid, _acct(account_id))


def public(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if k != "accountId"}


def start(account_id: str, brand_slug: str, *, objective: str, platforms: list[str], language: str,
          start_on: Optional[date] = None) -> dict:
    """Create the plan record (queued) and the job that fills it. Returns the record."""
    profile = get_profile(account_id)
    rec = save(account_id, {"brand": brand_slug, "intent": profile.get("intent") or "company", "objective": objective,
                            "platforms": platforms, "language": language, "status": "queued",
                            "start": (start_on.isoformat() if start_on else None),
                            "steps": [{"key": k, "role": r, "status": "pending"} for k, r in STEPS],
                            "createdAt": _now()})
    job = jobs.enqueue(JOB_KIND, {"plan_id": rec["id"], "brand": brand_slug}, account_id,
                       idempotency_key=f"team:{rec['id']}", max_attempts=2)
    rec["job_id"] = job["id"]
    rec["status"] = "queued"
    return save(account_id, rec)


@jobs.register(JOB_KIND)
def run(ctx: jobs.JobContext) -> dict:
    from .. import brand_memory as bm
    from .. import entitlements as ent
    from ..config import load_brands
    from ..llm_tasks import account_router

    aid = ctx.account_id
    pid = str(ctx.payload.get("plan_id") or "")
    rec = get(pid, aid)
    if not rec:
        raise jobs.PermanentError("The plan record is gone.")
    brand = load_brands(account_id=aid).get(rec.get("brand") or "")
    if brand is None:
        rec.update(status="failed", error="The brand no longer exists.")
        save(aid, rec)
        raise jobs.PermanentError("The brand no longer exists.")
    try:
        acct = ent.require_active(aid)
        res = ent.reserve(aid, "copy", 1, meta={"feature": "team"})
    except ent.EntitlementError as e:
        rec.update(status="failed", error=str(e)[:200])
        save(aid, rec)
        raise jobs.PermanentError(str(e)[:200])
    rec["status"] = "running"
    save(aid, rec)
    total = len(STEPS)

    def on_step(key: str, plan: dict) -> None:
        n = sum(1 for s in plan["steps"] if s["status"] == "done")
        ctx.progress(int(n * 90 / total), key)
        rec.update({k: plan[k] for k in plan if k not in ("id", "accountId")})
        save(aid, rec)

    try:
        with account_router(acct) as router:
            router = bm.wrap_router(router, brand.slug, aid) if router else None
            start_on = date.fromisoformat(rec["start"]) if rec.get("start") else None
            plan = build(brand, get_profile(aid), account_id=aid, objective=rec.get("objective") or "awareness",
                         start=start_on, platforms=list(rec.get("platforms") or []), language=rec.get("language") or "",
                         router=router, on_step=on_step)
    except BaseException:
        ent.release(res, note="team run failed")
        rec.update(status="failed")
        save(aid, rec)
        raise
    ent.commit(res, ref=f"team:{pid}")
    rec.update({k: plan[k] for k in plan if k not in ("id", "accountId")})
    rec.update(status="ready", finishedAt=_now())
    save(aid, rec)
    ctx.progress(100, "ready")
    return {"plan_id": pid, "slots": len((plan.get("calendar") or {}).get("slots") or []), "source": plan.get("source")}


# --------------------------------------------------------------------------- #
# edits and adoption into the Calendar
# --------------------------------------------------------------------------- #
def find_slot(plan: dict, sid: str) -> Optional[dict]:
    if not isinstance(sid, str) or not _SID.match(sid):
        return None
    return next((s for s in (plan.get("calendar") or {}).get("slots") or [] if s.get("sid") == sid), None)


def edit(plan: dict, patch: dict) -> dict:
    """Apply a validated patch: drop or change slots, drop ideas, change the positioning
    text, rename or drop pillars. The caller saves."""
    cal = plan.get("calendar") or {}
    for sid in patch.get("drop_slots") or []:
        cal["slots"] = [s for s in cal.get("slots") or [] if s.get("sid") != sid]
    for sid, ch in (patch.get("slots") or {}).items():
        s = find_slot(plan, sid)
        if s is None:
            continue
        for k in ("theme", "hook"):
            if k in ch and ch[k] is not None:
                s[k] = _s(ch[k], 300)
        if ch.get("date") and cal.get("start") <= ch["date"] <= cal.get("end", "9999"):
            s["date"] = ch["date"]
        if ch.get("platform") in B.CADENCE:
            s["platform"] = ch["platform"]
        if ch.get("format") in ("image", "video", "carousel", "story"):
            s["format"] = ch["format"]
        if ch.get("status") in ("planned", "skipped"):
            s["status"] = ch["status"]
    if cal.get("slots") is not None:
        cal["slots"].sort(key=lambda s: (s.get("date", ""), s.get("platform", "")))
    for title in patch.get("drop_ideas") or []:
        ideas = (plan.get("idea") or {}).get("ideas") or []
        plan["idea"]["ideas"] = [i for i in ideas if i.get("title") != title]
    pos = plan.get("positioning") or {}
    for k in ("promise", "tension", "job_to_be_done", "show_format", "tone"):
        if (patch.get("positioning") or {}).get(k) is not None:
            pos[k] = _s(patch["positioning"][k], 300)
    for key in patch.get("drop_pillars") or []:
        rows = (plan.get("pillars") or {}).get("pillars") or []
        if len(rows) > 2:
            plan["pillars"]["pillars"] = [r for r in rows if r.get("key") != key]
    plan["edited"] = True
    return plan


def adopt(account_id: Optional[str], plan: dict) -> dict:
    """Write the calendar into the campaign planner, so every slot sits in the Calendar
    and can be generated as a brief when its day comes. Idempotent per plan."""
    cal = plan.get("calendar") or {}
    slots = [s for s in cal.get("slots") or [] if s.get("status") != "skipped"]
    if not slots:
        raise ValueError("the plan has no slots to adopt")
    start, end = date.fromisoformat(cal["start"]), date.fromisoformat(cal["end"])
    phases = planner.phases_for(start, end)
    rows = []
    for i, s in enumerate(slots):
        rows.append({"sid": f"s{i + 1}", "date": s["date"], "platform": s["platform"], "market": "",
                     "format": s.get("format") or "image", "phase": s.get("phase") or "build", "holiday": "",
                     "theme": s.get("theme") or "", "hook": s.get("hook") or "", "angle": s.get("angle") or "story",
                     "status": "planned", "brief_id": None, "creative_ids": [], "budget": 0.0,
                     "pillar": s.get("pillar"), "archetype": s.get("archetype"), "time": s.get("time")})
    existing = planner.get(plan.get("planner_id") or "", account_id) if plan.get("planner_id") else None
    pplan = existing or {}
    pplan.update({"brand": plan.get("brand"), "objective": plan.get("objective") or "awareness", "budget": 0.0,
                  "currency": "EUR", "start": start.isoformat(), "end": end.isoformat(), "markets": [],
                  "platforms": list(cal.get("platforms") or []), "cadence": max(1, min(7, round(len(rows) / 4.3))),
                  "language": plan.get("language") or "en", "focus": "", "notes": _s(plan.get("summary"), 1000),
                  "summary": _s(plan.get("summary"), 1200), "phases": phases, "slots": rows,
                  "source": plan.get("source") or "offline", "holidays": [], "team_plan": plan.get("id")})
    saved = planner.save(account_id, pplan)
    plan["planner_id"] = saved["id"]
    plan["adoptedAt"] = _now()
    return saved
