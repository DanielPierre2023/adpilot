"""Campaign planner: an objective, a budget, a period and the markets become a dated
plan of creative slots that the Calendar shows and the Create view generates from.

The skeleton (which days, which network, which market, where a local holiday gives a
hook, how the budget splits over launch / build / push) is deterministic and needs no
model. One LLM task then writes each slot's theme, hook and angle in the brand's
language; without a model the themes rotate through the brand's own value props and
products. A slot becomes a saved brief on demand (``slot_brief``) so ``/generate``
follows it, and it is dated, so the Calendar lists it next to the real posts.
"""
from __future__ import annotations

import logging
import re
import secrets
from datetime import date, timedelta
from typing import Any, Optional

from pydantic import BaseModel, Field

from .expand import holidays
from .llm_tasks import ask_json, clean, fence

_log = logging.getLogger("adpilot.planner")

COLLECTION = "plans"
MIN_DAYS = 3
MAX_DAYS = 120
MAX_SLOTS = 60
MAX_MARKETS = 8
MAX_PLATFORMS = 6
PHASES = (("launch", 0.2), ("build", 0.5), ("push", 0.3))      # share of the period and the budget
SLOT_STATUSES = ("planned", "generated", "scheduled", "done", "skipped")
PREFERRED_WEEKDAYS = (1, 3, 5, 2, 4, 0, 6)                     # Tue, Thu, Sat, Wed, Fri, Mon, Sun
HOLIDAY_LEAD_DAYS = 2                                          # post two days before the day itself
FORMATS = {"meta": ("image", "video", "carousel", "story"), "tiktok": ("video",),
           "linkedin": ("image", "carousel", "video"), "google": ("image", "video"),
           "x": ("image", "video"), "reddit": ("image",), "amazon": ("image",)}
_ID = re.compile(r"^pl_[0-9a-f]{16}$")
_SID = re.compile(r"^s[0-9]{1,3}$")


def _s(v: Any, cap: int) -> str:
    return clean(v, cap).strip()


# --------------------------------------------------------------------------- #
# skeleton
# --------------------------------------------------------------------------- #
def holiday_hooks(markets: list[str], start: date, end: date) -> list[dict]:
    """Local holidays inside the period, per market (the brand's own market when none)."""
    out = []
    for m in markets or [""]:
        if not m:
            continue
        for h in holidays.upcoming(m, start=start, days=(end - start).days):
            out.append({"market": m, "date": date.fromisoformat(h["date"]), "name": h["name"]})
    return out


def skeleton(start: date, end: date, *, cadence: int, platforms: list[str], markets: list[str],
             hooks: Optional[list[dict]] = None) -> list[dict]:
    """Dated slots: ``cadence`` per week on the days that work best for organic reach,
    plus one ahead of every local holiday; networks and markets rotate. At most
    MAX_SLOTS, thinned evenly when the period asks for more."""
    cadence = max(1, min(7, int(cadence)))
    platforms = [p for p in platforms if p] or ["meta"]
    markets = [m for m in markets if m]
    days: dict[date, dict] = {}
    monday = start - timedelta(days=start.weekday())
    while monday <= end:
        picked = 0
        for wd in PREFERRED_WEEKDAYS:
            if picked >= cadence:
                break
            d = monday + timedelta(days=wd)
            if start <= d <= end:
                days.setdefault(d, {"date": d, "holiday": "", "market": ""})
                picked += 1
        monday += timedelta(days=7)
    for h in hooks or []:
        d = h["date"] - timedelta(days=HOLIDAY_LEAD_DAYS)
        if d < start:
            d = h["date"]
        if not start <= d <= end:
            continue
        slot = days.setdefault(d, {"date": d, "holiday": "", "market": ""})
        if not slot["holiday"]:
            slot["holiday"], slot["market"] = _s(h["name"], 80), h["market"]
    rows = [days[d] for d in sorted(days)]
    if len(rows) > MAX_SLOTS:                     # keep holiday slots, thin the rest evenly
        fixed = [r for r in rows if r["holiday"]][:MAX_SLOTS]
        rest = [r for r in rows if not r["holiday"]]
        room = MAX_SLOTS - len(fixed)
        step = len(rest) / room if room > 0 else 0
        kept = [rest[int(i * step)] for i in range(room)] if room > 0 else []
        rows = sorted(fixed + kept, key=lambda r: r["date"])
    for i, r in enumerate(rows):
        r["sid"] = f"s{i + 1}"
        r["platform"] = platforms[i % len(platforms)]
        if not r["market"]:
            r["market"] = markets[i % len(markets)] if markets else ""
        fmts = FORMATS.get(r["platform"], ("image",))
        r["format"] = fmts[(i // max(1, len(platforms))) % len(fmts)]
        r["date"] = r["date"].isoformat()
    return rows


def phases_for(start: date, end: date) -> list[dict]:
    span = (end - start).days + 1
    out, cursor, used = [], start, 0.0
    for i, (name, share) in enumerate(PHASES):
        used += share
        last = end if i == len(PHASES) - 1 else start + timedelta(days=max(0, round(span * used) - 1))
        if last < cursor:
            last = cursor
        out.append({"name": name, "start": cursor.isoformat(), "end": last.isoformat(), "share": share})
        cursor = last + timedelta(days=1)
    return out


def split_budget(slots: list[dict], phases: list[dict], budget: float) -> None:
    """Each slot's share of ``budget``: the phase's share spread evenly over its slots;
    a phase without slots hands its money to the next one. Sums to the budget."""
    budget = max(0.0, float(budget or 0))
    for s in slots:
        s["phase"] = next((p["name"] for p in phases if p["start"] <= s["date"] <= p["end"]), phases[-1]["name"])
        s["budget"] = 0.0
    if not slots or budget <= 0:
        return
    carry = 0.0
    for i, p in enumerate(phases):
        mine = [s for s in slots if s["phase"] == p["name"]]
        money = budget * p["share"] + carry
        if not mine:
            carry = money
            continue
        carry = 0.0
        each = round(money / len(mine), 2)
        for s in mine:
            s["budget"] = each
        if i == len(phases) - 1 or not any(s["phase"] == q["name"] for q in phases[i + 1:] for s in slots):
            mine[-1]["budget"] = round(mine[-1]["budget"] + (budget - sum(x["budget"] for x in slots)), 2)
    drift = round(budget - sum(s["budget"] for s in slots), 2)
    if drift:
        slots[-1]["budget"] = round(slots[-1]["budget"] + drift, 2)


# --------------------------------------------------------------------------- #
# themes: one LLM task, or the brand's own facts in rotation
# --------------------------------------------------------------------------- #
class _SlotIdea(BaseModel):
    i: int = Field(ge=0, le=MAX_SLOTS)
    theme: str = Field("", max_length=300)
    hook: str = Field("", max_length=300)
    angle: str = Field("", max_length=60)


class PlanReply(BaseModel):
    summary: str = Field("", max_length=1200)
    slots: list[_SlotIdea] = Field(default_factory=list, max_length=MAX_SLOTS)


def _planner_system() -> str:
    from .specialists import council

    return council(
        "strategy", "budget", "market", "social", "copy", "critic", story="copy",
        task=("You are AdPilot's campaign planner, a senior media strategist. You receive a brand, "
              "its objective, budget and period, and a dated list of creative slots (day, network, "
              "market, local holiday when one is near). For every slot write a THEME (one sentence: "
              "what the creative is about, tied to a real product, offer or value of the brand), a "
              "HOOK (the opening line idea, specific, no hype) and an ANGLE (one word: proof, offer, "
              "story, how-to, seasonal, social-proof, launch, urgency, education). Build an arc: "
              "launch slots introduce, build slots deepen with proof and use cases, push slots close "
              "with the offer and the holiday hooks; spend where the audience is and say what each "
              "phase should prove. Never repeat a theme. Write in the language asked. Reply with JSON "
              'only: {"summary": "3 sentences on the arc", "slots": [{"i": 0, "theme": "...", '
              '"hook": "...", "angle": "..."}]} — one entry per slot index given, nothing else.'))


PLANNER_SYSTEM = _planner_system()


def _brand_facts(brand, target: Optional[dict]) -> str:
    parts = [f"Name: {getattr(brand, 'name', '')}", f"Tagline: {getattr(brand, 'tagline', '') or ''}",
             f"Description: {getattr(brand, 'description', '') or ''}",
             f"Audience: {getattr(brand, 'audience', '') or ''}",
             "Value props: " + "; ".join(getattr(brand, "value_props", []) or []),
             "Products: " + "; ".join(getattr(brand, "products", []) or []),
             "Tone: " + ", ".join(getattr(brand, "tone", []) or [])]
    if target:
        parts.append(f"Section to advertise: {target.get('label', '')} — {target.get('purpose', '')} "
                     f"(objective {target.get('objective', '')}, CTA {target.get('cta', '')})")
    if getattr(brand, "notes", None):
        parts.append(f"Notes: {brand.notes}")
    # the campaign brief read from the brand's own site: positioning, audiences, proof, hooks
    from .brand.structured import site_facts_text

    facts = site_facts_text(getattr(brand, "site_intel", None), limit=1800)
    if facts:
        parts.append("Site facts and brief (verified on the brand's site; prices and claims only from here):\n" + facts)
    return "\n".join(parts)


def _slot_lines(slots: list[dict]) -> str:
    return "\n".join(f"{i} | {s['date']} | {s['platform']} | {s.get('market') or '-'} | {s.get('format')} | "
                     f"{s['phase']} | holiday: {s.get('holiday') or '-'}" for i, s in enumerate(slots))


def offline_ideas(brand, target: Optional[dict], objective: str, slots: list[dict]) -> dict:
    """Themes without a model: the brand's value props, products and keywords in rotation,
    holiday slots keyed to their day, the push phase keyed to the objective."""
    facts = [x for x in (getattr(brand, "value_props", []) or []) + (getattr(brand, "products", []) or [])
             + (getattr(brand, "keywords", []) or []) if x]
    if target and target.get("purpose"):
        facts.insert(0, str(target["purpose"]))
    if not facts:
        facts = [getattr(brand, "tagline", None) or getattr(brand, "name", "") or "the brand"]
    closers = {"sales": "the offer, with the price and the button", "leads": "a clear ask: get in touch",
               "subscriptions": "why subscribing now pays off", "traffic": "the page worth a visit",
               "awareness": "what makes the brand different", "engagement": "a question the audience answers",
               "app_installs": "the first thing the app does for you"}
    name = getattr(brand, "name", "") or "the brand"
    ideas = []
    for i, s in enumerate(slots):
        fact = _s(facts[i % len(facts)], 160)
        if s.get("holiday"):
            theme, hook, angle = f"{s['holiday']}: {name} for the day — {fact}", f"{s['holiday']} is coming.", "seasonal"
        elif s["phase"] == "launch":
            theme, hook, angle = f"Introduce {name}: {fact}", f"Meet {name}.", "launch"
        elif s["phase"] == "build":
            theme, hook, angle = f"Show {fact} in use, with proof", f"Here is how {fact} works.", "proof"
        else:
            theme, hook, angle = f"Close with {closers.get(objective, 'the offer')}: {fact}", "Now is the time.", "offer"
        ideas.append({"i": i, "theme": theme, "hook": hook, "angle": angle})
    return {"summary": f"{len(slots)} creatives for {name}: introduce, prove, then close on the objective "
                       f"({objective}).", "slots": ideas}


def ideas_for(brand, target: Optional[dict], *, objective: str, budget: float, currency: str, language: str,
              notes: str, slots: list[dict], router=None) -> tuple[dict, str]:
    """(ideas, source): the LLM's when it answers in shape, the offline rotation otherwise."""
    if router is not None and slots:
        user = (f"Objective: {objective}. Budget: {budget:.0f} {currency} over the period. Language: {language}.\n"
                "Plan like the lead strategist of a top agency: every theme names a real product, offer, proof point "
                "or audience pain from the brand facts; each hook is a specific first line a reader would stop for, "
                "not a slogan; the arc moves from attention (launch) through proof and objections (build) to the "
                "offer and the deadline (push); seasonal slots use the holiday as a reason, not decoration; "
                "spread angles so no two consecutive slots share one.\n"
                + fence("BRAND", _brand_facts(brand, target), 5000)
                + ("\n" + fence("NOTES_FROM_THE_TEAM", notes, 1000) if notes else "")
                + "\n" + fence("SLOTS", _slot_lines(slots), 6000)
                + f"\nReturn exactly {len(slots)} slot entries, i from 0 to {len(slots) - 1}.")
        reply = ask_json(router, PLANNER_SYSTEM, user, PlanReply, max_tokens=4000)
        if reply is not None:
            got = {x.i: x for x in reply.slots if 0 <= x.i < len(slots) and x.theme.strip()}
            if len(got) >= max(1, len(slots) // 2):
                fallback = offline_ideas(brand, target, objective, slots)["slots"]
                ideas = [{"i": i, "theme": _s(got[i].theme, 300), "hook": _s(got[i].hook, 300),
                          "angle": _s(got[i].angle, 60).lower() or "story"} if i in got else fallback[i]
                         for i in range(len(slots))]
                return {"summary": _s(reply.summary, 1200), "slots": ideas}, "llm"
    return offline_ideas(brand, target, objective, slots), "offline"


# --------------------------------------------------------------------------- #
# the plan
# --------------------------------------------------------------------------- #
def build_plan(brand, *, objective: str, budget: float, start: date, end: date, markets: list[str],
               platforms: list[str], cadence: int = 3, target: Optional[dict] = None, notes: str = "",
               language: str = "", router=None) -> dict:
    hooks = holiday_hooks(markets, start, end)
    slots = skeleton(start, end, cadence=cadence, platforms=platforms, markets=markets, hooks=hooks)
    phases = phases_for(start, end)
    split_budget(slots, phases, budget)
    currency = str(getattr(brand, "currency", "") or "EUR")[:3].upper()
    language = (language or (getattr(brand, "languages", None) or ["en"])[0] or "en")[:20]
    ideas, source = ideas_for(brand, target, objective=objective, budget=budget, currency=currency,
                              language=language, notes=notes, slots=slots, router=router)
    for s, idea in zip(slots, ideas["slots"]):
        s.update(theme=idea["theme"], hook=idea["hook"], angle=idea["angle"], status="planned",
                 brief_id=None, creative_ids=[])
    return {"brand": str(getattr(brand, "slug", "")), "objective": objective, "budget": round(float(budget or 0), 2),
            "currency": currency, "start": start.isoformat(), "end": end.isoformat(), "markets": list(markets),
            "platforms": list(platforms), "cadence": int(cadence), "language": language,
            "focus": _s((target or {}).get("key") or "", 128), "notes": _s(notes, 1000),
            "summary": ideas["summary"], "phases": phases, "slots": slots, "source": source,
            "holidays": [{**h, "date": h["date"].isoformat()} for h in hooks]}


def brief_text(plan: dict, slot: dict) -> str:
    """The brief ``/generate`` follows for one slot."""
    lines = [f"Campaign plan slot for {slot['date']} on {slot['platform']}"
             + (f" ({slot['market']})" if slot.get("market") else "") + f", phase: {slot.get('phase')}.",
             f"Objective: {plan.get('objective')}.", f"Theme: {slot.get('theme')}", f"Hook: {slot.get('hook')}",
             f"Angle: {slot.get('angle')}. Format: {slot.get('format')}."]
    if slot.get("holiday"):
        lines.append(f"Local hook: {slot['holiday']} is near — make it the occasion, not the product's whole story.")
    if plan.get("notes"):
        lines.append(f"Notes from the team: {plan['notes']}")
    return "\n".join(lines)[:4000]


# --------------------------------------------------------------------------- #
# storage
# --------------------------------------------------------------------------- #
def _store():
    from .store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from .store.records import norm_account

    return norm_account(account_id)


def valid_id(pid: Any) -> bool:
    return isinstance(pid, str) and bool(_ID.match(pid))


def save(account_id: Optional[str], plan: dict) -> dict:
    pid = plan.get("id") if valid_id(plan.get("id")) else "pl_" + secrets.token_hex(8)
    rec = {k: v for k, v in plan.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(COLLECTION, pid, rec, _acct(account_id))


def get(pid: str, account_id: Optional[str]) -> Optional[dict]:
    if not valid_id(pid):
        return None
    return _store().get_record(COLLECTION, pid, _acct(account_id))


def list_for(account_id: Optional[str], brand: Optional[str] = None, limit: int = 50) -> list[dict]:
    from .store.records import newest_first

    rows = _store().list_records(COLLECTION, _acct(account_id), where={"brand": brand} if brand else None,
                                 limit=max(1, min(200, int(limit))))
    return newest_first(rows)


def delete(pid: str, account_id: Optional[str]) -> bool:
    if not valid_id(pid):
        return False
    return _store().delete_record(COLLECTION, pid, _acct(account_id))


def slots_between(account_id: Optional[str], start: date, end: date, brand: Optional[str] = None) -> list[dict]:
    """Every plan's slots dated in [start, end], newest plan first, each with its plan id."""
    out = []
    for p in list_for(account_id, brand, limit=200):
        if p.get("end", "") < start.isoformat() or p.get("start", "") > end.isoformat():
            continue
        for s in p.get("slots") or []:
            if start.isoformat() <= s.get("date", "") <= end.isoformat():
                out.append({**s, "plan_id": p["id"], "brand": p.get("brand"), "objective": p.get("objective"),
                            "currency": p.get("currency")})
    out.sort(key=lambda s: (s["date"], s["plan_id"], s["sid"]))
    return out


def find_slot(plan: dict, sid: str) -> Optional[dict]:
    if not isinstance(sid, str) or not _SID.match(sid):
        return None
    return next((s for s in plan.get("slots") or [] if s.get("sid") == sid), None)


def public(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if k != "accountId"}
