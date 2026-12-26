"""The Agent's closed skill catalogue.

A skill is a named task the panel offers from the ``/`` menu: it says which council
roles answer (specialists.ROLES), the instruction those roles get on top of the
council prompt, whether it only reads tenant data (phase 2) or also produces assets
(phase 3), and the lowest plan that may use it. Tenants see the label keys (five
languages in static/ext/49-agent.js), never engine or vendor names.
"""
from __future__ import annotations

from dataclasses import dataclass

from .. import specialists
from ..entitlements import PLANS

PLAN_ORDER: tuple[str, ...] = tuple(p for p in PLANS if p != "owner")


@dataclass(frozen=True)
class Skill:
    id: str
    label_key: str
    roles: tuple[str, ...]
    instruction: str
    read_only: bool
    min_plan: str
    phase: int


def _skill(id: str, roles: tuple[str, ...], instruction: str, *, min_plan: str = "free",
           phase: int = 2) -> Skill:
    unknown = set(roles) - set(specialists.ROLES)
    if unknown:
        raise ValueError(f"skill {id!r} names unknown council roles {sorted(unknown)}")
    if len(instruction) > 600:
        raise ValueError(f"skill {id!r}: instruction over 600 characters")
    return Skill(id=id, label_key=f"ag2.skill.{id}", roles=roles, instruction=instruction.strip(),
                 read_only=(phase == 2), min_plan=min_plan, phase=phase)


SKILLS: dict[str, Skill] = {s.id: s for s in (
    _skill("market", ("market", "strategy"),
           "Market research. From the SITE FACTS (products, prices, positioning, audiences, proof), "
           "the PROFILE and the markets in the context, say who buys, when, at what price anchor, "
           "and which angle the market leaves open. Name the three facts a campaign should rest on "
           "and the one assumption to test first. Figures only from the context; what is not known, "
           "say in one line with the view that gathers it, then answer with what is known."),
    _skill("competitors", ("market", "critic"),
           "Competitor analysis. Read the RADAR line (the last scan: advertisers and angles) and the "
           "competitors the SITE FACTS or the memory name: their positioning, offers, hooks and "
           "formats. Say where they crowd, where they leave room, and which of their claims the brand "
           "can beat with the proof points in the context. Without a scan, work from the named "
           "competitors and the brand's own positioning, and say the Competitor radar view scans "
           "their ads. Never recommend copying a competitor's creative; recommend out-positioning it."),
    _skill("audience", ("strategy", "brand"),
           "Audience. From the audiences and objections in the SITE FACTS, the PROFILE's audience "
           "line and the brand memory, describe the two or three people most likely to buy: their "
           "situation, the trigger that makes them look, the objection that stops them, the words "
           "they use. Rank the segments by how fast they can be reached with the brand's budget."),
    _skill("copy", ("copy", "linguist", "critic"),
           "Ad copy. Write in the brand's language and register, for the platform asked, within "
           "its limits: headlines, primary text, call to action, or a short script. Give three "
           "distinct angles, each a draft card the person can copy into a creative, and say in "
           "one line which to test first and why."),
    _skill("analysis", ("social", "strategy"),
           "Instagram and TikTok analysis. Read the scorecard and the account insights: cadence, "
           "engagement against the network's benchmark, spread. Say what the figures mean, the "
           "one lever that adds the most points next month, and what to post this week.",
           min_plan="creator"),
    _skill("virality", ("social", "copy", "critic"),
           "Virality analysis. Judge the selected creative or idea against the virality rules: "
           "the hook in the first second, the tension, the share trigger, the platform's native "
           "shape. Score it, say what would make people send it to a friend, and give the one "
           "change with the biggest lift."),
    _skill("variator", ("art", "critic"),
           "Image variator. From the selected creative, propose variants that keep the brand's "
           "kit and the logo: a new angle, a new scene, a new offer treatment. Each variant is a "
           "brief the remix engine can run; say which to score first.",
           min_plan="creator", phase=3),
    _skill("recreate", ("art", "film", "critic"),
           "Recreate an ad. From a reference the person owns or may use, describe the structure "
           "to keep and the brand elements to replace, then hand the brief to the remix engine "
           "behind the compliance gate. Refuse when ownership is not confirmed.",
           min_plan="business", phase=3),
    _skill("localize", ("film", "linguist", "critic"),
           "Localize a video for an audience. Suggest natural short captions, preserve each price, currency, "
           "billing period, VAT qualification and negation. Explain what needs review. Offer the localization "
           "studio to import SRT or VTT, review the offer and choose clips. Never claim to render, dub or "
           "publish anything from chat.", min_plan="creator", phase=3),
    _skill("brief", ("strategy", "budget", "copy"),
           "Creative brief. From the campaign intent, the budget and the dates, write the brief "
           "for one plan slot: objective, audience, message, proof, format, platform, offer and "
           "the measure of success. Short, concrete, ready for the production team.",
           min_plan="creator", phase=3),
)}


def for_plan(plan: str) -> list[Skill]:
    """The skills a plan may use, in catalogue order (``owner`` sees everything)."""
    if plan == "owner":
        plan = PLAN_ORDER[-1]
    if plan not in PLAN_ORDER:
        raise ValueError(f"unknown plan {plan!r}")
    rank = PLAN_ORDER.index(plan)
    return [s for s in SKILLS.values() if PLAN_ORDER.index(s.min_plan) <= rank]


# what the panel suggests first, per view: (skill id, string key of the suggested question)
SUGGESTIONS: dict[str, list[tuple[str, str]]] = {
    "dashboard": [("market", "ag2.sug.market"), ("audience", "ag2.sug.audience")],
    "studio": [("copy", "ag2.sug.copy"), ("virality", "ag2.sug.virality")],
    "ext-video": [("virality", "ag2.sug.virality"), ("copy", "ag2.sug.script")],
    "ext-calendar": [("brief", "ag2.sug.brief"), ("analysis", "ag2.sug.week")],
    "ext-ip-radar": [("competitors", "ag2.sug.competitors")],
    "ext-ag-clients": [("brief", "ag2.sug.brief"), ("market", "ag2.sug.market")],
    "ext-engage": [("analysis", "ag2.sug.analysis"), ("virality", "ag2.sug.virality")],
}
