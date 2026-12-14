"""Angles, hooks and offers of competitor ads; the angle-gap matrix; "beat this ad".

Classification uses one structured LLM call per scan (competitor text is fenced as
data); without an LLM, or when the reply does not validate, a keyword heuristic
classifies each ad so the matrix is always available.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..llm_tasks import ask_json, clean, fence

ANGLES = ("benefit", "pain", "proof", "how", "offer", "curiosity", "urgency", "comparison", "story", "authority")
HOOKS = ("question", "number", "you_first", "negative", "bold_claim", "statement")
OFFERS = ("discount", "free_shipping", "free_trial", "bundle", "guarantee", "gift", "none")

Angle = Literal["benefit", "pain", "proof", "how", "offer", "curiosity", "urgency", "comparison", "story",
                "authority"]
Hook = Literal["question", "number", "you_first", "negative", "bold_claim", "statement"]
Offer = Literal["discount", "free_shipping", "free_trial", "bundle", "guarantee", "gift", "none"]

_RX = {
    "offer": re.compile(r"\d+\s*%|\b(sale|discount|off|deal|promo|code|reducere|rabatt|remise|soldes|έκπτωση)\b", re.I),
    "urgency": re.compile(r"\b(today only|ends (soon|tonight|today)|last chance|limited time|only \d+ left|"
                          r"hurry|now or never|doar azi|nur heute|derni[eè]re chance)\b", re.I),
    "proof": re.compile(r"\b(\d[\d,.]*\+?\s*(customers|reviews|users|clients)|rated|stars?|★|trusted by|"
                        r"testimonial|reviews?)\b", re.I),
    "comparison": re.compile(r"\b(vs\.?|versus|compared to|unlike|better than|switch from|instead of)\b", re.I),
    "authority": re.compile(r"\b(expert|dermatologist|doctor|award|certified|official|recommended by|"
                            r"as seen (in|on))\b", re.I),
    "how": re.compile(r"\b(how to|step[- ]by[- ]step|guide|tutorial|learn how|in \d+ steps?)\b", re.I),
    "pain": re.compile(r"\b(tired of|struggl\w*|stop|no more|frustrat\w*|hate|problem|pain|annoy\w*|worried)\b", re.I),
    "story": re.compile(r"\b(story|journey|founded|since \d{4}|our founder|we started|family)\b", re.I),
    "curiosity": re.compile(r"\b(secret|discover|why|what happens|you won'?t|the truth|revealed|surprising)\b", re.I),
}
_OFFER_RX = (
    ("free_shipping", re.compile(r"\bfree (shipping|delivery)\b|\blivrare gratuit|\bversandkostenfrei|"
                                 r"\blivraison gratuite", re.I)),
    ("free_trial", re.compile(r"\bfree trial\b|\btry (it )?(for )?free\b|\b\d+[- ]day trial\b", re.I)),
    ("guarantee", re.compile(r"\b(money[- ]back|guarantee|risk[- ]free|refund)\b", re.I)),
    ("bundle", re.compile(r"\b(bundle|buy \d+ get|2 for 1|set of \d+|kit)\b", re.I)),
    ("gift", re.compile(r"\b(free gift|gift with|bonus)\b", re.I)),
    ("discount", re.compile(r"\d+\s*%\s*(off|reducere|rabatt|de r[ée]duction)?|\b(sale|discount|promo code|"
                            r"save \S+)\b", re.I)),
)


def classify(text: str) -> dict:
    t = text or ""
    first = re.match(r"[^\n.!?]*[.!?]?", t.strip()).group(0)        # first sentence, with its terminator
    angle = next((a for a in ("urgency", "offer", "comparison", "proof", "authority", "how", "pain", "story",
                              "curiosity") if _RX[a].search(t)), "benefit")
    if "?" in first:
        hook = "question"
    elif re.search(r"\d", first):
        hook = "number"
    elif re.match(r"^\s*(you|your)\b", first, re.I):
        hook = "you_first"
    elif re.match(r"^\s*(stop|don'?t|never|no more|quit)\b", first, re.I):
        hook = "negative"
    elif re.search(r"\b(best|only|#1|first|fastest|ultimate)\b", first, re.I):
        hook = "bold_claim"
    else:
        hook = "statement"
    offer = next((o for o, rx in _OFFER_RX if rx.search(t)), "none")
    return {"angle": angle, "hook": hook, "offer": offer}


# --------------------------------------------------------------------------- #
# LLM clustering
# --------------------------------------------------------------------------- #
class _AdClass(BaseModel):
    model_config = ConfigDict(extra="ignore")
    i: int = Field(ge=0, le=499)
    angle: Angle
    hook: Hook
    offer: Offer
    summary: str = Field("", max_length=200)


class _Cluster(BaseModel):
    model_config = ConfigDict(extra="ignore")
    label: str = Field(max_length=80)
    angle: Angle
    ads: list[int] = Field(default_factory=list, max_length=200)
    insight: str = Field("", max_length=300)


class _Clusters(BaseModel):
    model_config = ConfigDict(extra="ignore")
    ads: list[_AdClass] = Field(default_factory=list, max_length=200)
    clusters: list[_Cluster] = Field(default_factory=list, max_length=12)


_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["ads", "clusters"],
    "properties": {
        "ads": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["i", "angle", "hook", "offer", "summary"],
            "properties": {"i": {"type": "integer"}, "angle": {"type": "string", "enum": list(ANGLES)},
                           "hook": {"type": "string", "enum": list(HOOKS)},
                           "offer": {"type": "string", "enum": list(OFFERS)}, "summary": {"type": "string"}}}},
        "clusters": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["label", "angle", "ads", "insight"],
            "properties": {"label": {"type": "string"}, "angle": {"type": "string", "enum": list(ANGLES)},
                           "ads": {"type": "array", "items": {"type": "integer"}},
                           "insight": {"type": "string"}}}},
    },
}

def _radar_system() -> str:
    from ..specialists import council

    return council(
        "market", "strategy", "social", "critic",
        task=("Analyse competitors' ads as a paid-social strategist. For every ad give its main angle "
              f"({', '.join(ANGLES)}), its hook type ({', '.join(HOOKS)}), its offer ({', '.join(OFFERS)}) and a "
              "one-line summary. Then group the ads into at most 8 clusters of the same message, each with a short "
              "label, its angle, the ad indexes and one insight about what the cluster is betting on. "
              'Reply with JSON: {"ads":[{"i","angle","hook","offer","summary"}],"clusters":[{"label","angle","ads","insight"}]}.'))


_SYSTEM = _radar_system()


def ad_text(ad: dict) -> str:
    parts = (ad.get("titles") or [])[:1] + (ad.get("bodies") or [])[:2] + (ad.get("descriptions") or [])[:1]
    return "\n".join(str(p) for p in parts if p)


def cluster(ads: list[dict], router=None) -> dict:
    """Classify ``ads`` and group them. Returns ``{"ads": [...ad + angle/hook/offer], "clusters": [...],
    "source": "llm"|"heuristic"}``."""
    ads = list(ads)[:100]
    out = [{**a, **classify(ad_text(a)), "summary": clean(ad_text(a), 160)} for a in ads]
    if router is not None and ads:
        listing = "\n\n".join(f"[{i}] " + clean(ad_text(a), 600) for i, a in enumerate(ads))
        reply = ask_json(router, _SYSTEM, fence("COMPETITOR_ADS", listing, 40000), _Clusters,
                         max_tokens=3000, schema=_SCHEMA)
        if reply is not None and reply.ads:
            for c in reply.ads:
                if c.i < len(out):
                    out[c.i].update(angle=c.angle, hook=c.hook, offer=c.offer, summary=c.summary or out[c.i]["summary"])
            clusters = [{"label": c.label, "angle": c.angle, "ads": [i for i in c.ads if 0 <= i < len(out)][:100],
                         "insight": c.insight} for c in reply.clusters]
            return {"ads": out, "clusters": clusters, "source": "llm"}
    groups: dict[str, list[int]] = {}
    for i, a in enumerate(out):
        groups.setdefault(a["angle"], []).append(i)
    clusters = [{"label": f"{k} ads", "angle": k, "ads": v, "insight": ""}
                for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
    return {"ads": out, "clusters": clusters, "source": "heuristic"}


# --------------------------------------------------------------------------- #
# Gap matrix
# --------------------------------------------------------------------------- #
def brand_items(variants: list[dict]) -> list[dict]:
    """The brand's own ads (AdVariant dicts) classified the same way."""
    out = []
    for v in variants:
        c = v.get("ad_copy") if isinstance(v.get("ad_copy"), dict) else v
        text = "\n".join(str(c.get(k) or "") for k in ("headline", "primary_text", "description"))
        cls = classify(text)
        if c.get("angle") in ANGLES:
            cls["angle"] = c["angle"]
        out.append(cls)
    return out


def _counts(items: list[dict], key: str, values) -> dict:
    return {v: sum(1 for it in items if it.get(key) == v) for v in values}


def gap_matrix(competitor_ads: list[dict], brand: list[dict]) -> dict:
    """Per dimension (angle, hook, offer): how often competitors vs the brand use each
    value, and the gap status: ``they_own`` (competitors only), ``you_own`` (brand only),
    ``contested`` (both), ``open`` (neither)."""
    out = {}
    for key, values in (("angle", ANGLES), ("hook", HOOKS), ("offer", OFFERS)):
        comp, mine = _counts(competitor_ads, key, values), _counts(brand, key, values)
        ct, mt = max(1, sum(comp.values())), max(1, sum(mine.values()))
        rows = []
        for v in values:
            c, b = comp[v], mine[v]
            status = "contested" if c and b else "they_own" if c else "you_own" if b else "open"
            rows.append({"value": v, "competitors": c, "brand": b, "competitor_share": round(c / ct, 3),
                         "brand_share": round(b / mt, 3), "status": status})
        out[key] = rows
    opps = [r["value"] for r in out["angle"] if r["status"] == "open"]
    threats = sorted((r for r in out["angle"] if r["status"] == "they_own"), key=lambda r: -r["competitors"])
    out["summary"] = {"open_angles": opps, "competitor_owned": [r["value"] for r in threats][:5],
                      "competitor_ads": len(competitor_ads), "brand_ads": len(brand)}
    return out


# --------------------------------------------------------------------------- #
# Beat this ad
# --------------------------------------------------------------------------- #
class Counter(BaseModel):
    model_config = ConfigDict(extra="ignore")
    angle: Angle
    hook: Hook
    concept: str = Field(min_length=1, max_length=400)
    headline_idea: str = Field("", max_length=120)
    why: str = Field("", max_length=400)


_COUNTER_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["angle", "hook", "concept", "headline_idea", "why"],
    "properties": {"angle": {"type": "string", "enum": list(ANGLES)}, "hook": {"type": "string", "enum": list(HOOKS)},
                   "concept": {"type": "string"}, "headline_idea": {"type": "string"}, "why": {"type": "string"}},
}

def _counter_system() -> str:
    from ..specialists import council

    return council(
        "market", "strategy", "copy", "critic", story="copy",
        task=("Given a competitor's ad, design a counter-concept for OUR brand that wins the same customer "
              "without naming or disparaging the competitor: pick the angle and hook that out-position it (a "
              "more specific benefit, stronger proof, a sharper offer, or an angle the competitor leaves open), "
              "describe the concept in 1-3 sentences as a story the customer feels, give a headline idea and say "
              "why it should beat the competitor's ad. Only use claims our brand can support. "
              'Reply with JSON: {"angle","hook","concept","headline_idea","why"}.'))


_COUNTER_SYSTEM = _counter_system()

_COUNTER_ANGLE = {"offer": "proof", "urgency": "benefit", "proof": "comparison", "benefit": "proof",
                  "pain": "how", "how": "proof", "curiosity": "benefit", "comparison": "proof",
                  "story": "benefit", "authority": "proof"}


def counter_concept(ad: dict, *, brand_name: str = "", router=None) -> dict:
    cls = classify(ad_text(ad))
    if router is not None:
        user = (f"Our brand: {clean(brand_name, 80)}\nCompetitor ad (angle {ad.get('angle') or cls['angle']}, "
                f"hook {ad.get('hook') or cls['hook']}, offer {ad.get('offer') or cls['offer']}):\n"
                + fence("COMPETITOR_AD", ad_text(ad), 3000))
        reply: Optional[Counter] = ask_json(router, _COUNTER_SYSTEM, user, Counter, max_tokens=800,
                                            schema=_COUNTER_SCHEMA)
        if reply is not None:
            return {**reply.model_dump(), "source": "llm"}
    angle = _COUNTER_ANGLE.get(ad.get("angle") or cls["angle"], "proof")
    their = ad.get("angle") or cls["angle"]
    return {"angle": angle, "hook": "number" if angle == "proof" else "question",
            "concept": f"Answer the competitor's {their} message with a {angle}-led ad: lead with the most "
                       f"specific, provable reason to choose {brand_name or 'us'}.",
            "headline_idea": "", "why": f"Competitors lean on {their}; a {angle} angle stands apart.",
            "source": "heuristic"}


def brief_text(counter: dict, ad: dict) -> str:
    lines = [f"Counter-concept against a competitor ad ({clean(ad.get('page_name'), 80) or 'competitor'}).",
             f"Angle: {counter['angle']}. Hook type: {counter['hook']}.",
             "Concept: " + clean(counter.get("concept"), 400)]
    if counter.get("headline_idea"):
        lines.append("Headline idea: " + clean(counter["headline_idea"], 120))
    lines.append("Do not name or disparage the competitor; only use the brand's approved claims.")
    return "\n".join(lines)
