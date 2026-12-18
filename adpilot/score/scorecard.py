"""The social media scorecard: one letter grade for a brand's connected accounts.

Three questions, each answered against a published benchmark for the network:

* **Engagement** — interactions per post over the audience that could see it
  (followers on Instagram, Facebook, YouTube and X; views on TikTok and Threads;
  impressions on LinkedIn and Pinterest), as a percentage. The network's average is
  worth 50 points, a strong account 80, an excellent one 100, straight lines between.
* **Cadence** — posts per week against the range the network rewards: full marks inside
  the range and up to twice its top, proportional below it, a mild penalty far above.
* **Spread** — how many networks carry the brand, minus ten when one holds 85 % or more
  of the audience.

The card's score weighs engagement 55, cadence 30 and spread 15 (only the parts that
could be measured); A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, else F. Engagement is weighted by
followers across networks, cadence is a plain average.

Every benchmark is a PRIOR with its source and date (``BENCH[...].source``): the
2026 readings of Socialinsider, Rival IQ, Buffer and Hootsuite. An account's own
history beats them once it has a few months of data, which is why the card shows the
rate next to the benchmark rather than only the grade. Nothing here talks to a
network: ``publish/insights.py`` reads the figures, this module only scores them.
Ported from Northpost's scorecard (MIT) and re-sourced.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

CHECKED = "2026-12-18"


@dataclass(frozen=True)
class Bench:
    """A network's engagement benchmark and cadence range, with its source."""
    basis: str                 # followers | views | impressions
    avg: float                 # the network's average (or median) engagement rate, %
    stat: str                  # average | median
    strong: float
    excellent: float
    cadence: tuple             # recommended posts per week (low, high)
    interactions: str          # what counts as an interaction
    source: str
    cadence_source: str
    date: str = "2026"

    def public(self) -> dict:
        return {"basis": self.basis, "avg": self.avg, "stat": self.stat, "strong": self.strong,
                "excellent": self.excellent, "cadence": list(self.cadence), "interactions": self.interactions,
                "source": self.source, "cadence_source": self.cadence_source, "date": self.date}


_SI = "socialinsider.io/social-media-benchmarks"
_RIVAL = "quid.com 2026 Social Media Industry Benchmark Report (Rival IQ)"
_BUFFER_ENG = "buffer.com/resources/state-of-social-media-engagement-2026"
_BUFFER_FREQ = "buffer.com/resources/social-media-frequency-guide"
_HOOT_FREQ = "blog.hootsuite.com/how-often-to-post-on-social-media"

BENCH: dict[str, Bench] = {
    "instagram": Bench("followers", 0.45, "average", 1.0, 3.0, (3, 5), "likes + comments",
                       f"Socialinsider H1 2026 average ({_SI})", f"Buffer and Hootsuite agree on 3-5 a week ({_BUFFER_FREQ})"),
    "tiktok": Bench("views", 3.85, "average", 6.0, 10.0, (2, 5), "likes + comments + shares + saves",
                    f"Socialinsider Q2 2026 reading ({_SI}/tiktok)", f"Buffer 2-5 a week, Hootsuite 3-5 ({_BUFFER_FREQ})"),
    "youtube": Bench("followers", 0.21, "median", 0.5, 1.2, (1, 3), "likes + comments",
                     f"Rival IQ 2026 all-industry median by subscribers ({_RIVAL})",
                     f"Buffer: one long-form a week plus Shorts ({_BUFFER_FREQ})"),
    "meta": Bench("followers", 0.15, "average", 0.35, 0.8, (5, 14), "reactions + comments + shares",
                  f"Socialinsider 2026 Facebook benchmarks ({_SI}/facebook)", f"Hootsuite and Buffer: 1-2 a day ({_HOOT_FREQ})"),
    "linkedin": Bench("impressions", 5.2, "average", 8.0, 12.0, (2, 14), "reactions + comments + reposts + clicks",
                      f"Socialinsider 2026 average for business pages ({_SI}/linkedin)",
                      f"Buffer 2-5 a week, Hootsuite 1-2 a day ({_BUFFER_FREQ})"),
    "x": Bench("followers", 0.1, "average", 0.25, 0.6, (14, 28), "likes + reposts",
               f"Socialinsider Q4 2025 - Q2 2026 ({_SI})", f"Hootsuite 2-3 a day, Buffer 3-4 ({_HOOT_FREQ})"),
    "threads": Bench("views", 3.6, "median", 6.0, 10.0, (14, 21), "likes + replies + reposts + quotes",
                     f"Buffer 2025 median of posts published through Buffer ({_BUFFER_ENG})", f"Hootsuite 2-3 a day ({_HOOT_FREQ})"),
    "pinterest": Bench("impressions", 3.9, "median", 6.0, 10.0, (1, 140), "saves + clicks + reactions",
                       f"Buffer 2025 median of Pins published through Buffer ({_BUFFER_ENG})",
                       f"Pinterest says weekly (Hootsuite, Sprout); Buffer and Tailwind 15-25 a day ({_BUFFER_FREQ})"),
}
_ALIASES = {"facebook": "meta", "google": "youtube"}
SIZE_TIERS = ((1_000_000, "celebrity"), (500_000, "mega"), (50_000, "macro"), (10_000, "micro"), (1_000, "nano"),
              (0, "starting"))
SPREAD_BY_COUNT = (0, 50, 65, 75, 82, 88, 93, 96, 98, 100)
WEIGHTS = {"engagement": 55, "cadence": 30, "spread": 15}
PLATFORM_WEIGHTS = {"engagement": 0.6, "cadence": 0.4}


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(hi, max(lo, v))


def _pos(v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if f > 0 and f == f else 0.0


def bench_for(platform: str) -> Optional[Bench]:
    p = (platform or "").strip().lower()
    return BENCH.get(_ALIASES.get(p, p))


def size_tier(followers) -> str:
    f = _pos(followers)
    for floor, label in SIZE_TIERS:
        if f >= floor:
            return label
    return "starting"


def letter(score) -> str:
    s = float(score)
    return "A" if s >= 85 else "B" if s >= 70 else "C" if s >= 55 else "D" if s >= 40 else "F"


def engagement_points(rate: float, b: Bench) -> float:
    """0..100: the benchmark is worth 50, strong 80, excellent 100, straight lines between."""
    if not rate or rate <= 0:
        return 0.0
    if rate <= b.avg:
        return rate / b.avg * 50
    if rate <= b.strong:
        return 50 + (rate - b.avg) / (b.strong - b.avg) * 30
    if rate <= b.excellent:
        return 80 + (rate - b.strong) / (b.excellent - b.strong) * 20
    return 100.0


def tier_for(rate: float, b: Bench) -> str:
    if rate >= b.excellent:
        return "excellent"
    if rate >= b.strong:
        return "strong"
    if rate >= b.avg * 0.75:
        return "around"
    return "below"


def cadence_points(per_week: float, cadence: tuple) -> float:
    """0..100: full inside the range and up to twice its top, proportional below, -20 at most far above."""
    lo, hi = cadence
    if not per_week or per_week <= 0:
        return 0.0
    if per_week < lo:
        return _clamp(per_week / lo * 100, 0, 100)
    if per_week <= hi * 2:
        return 100.0
    return 100 - _clamp((per_week - hi * 2) / (hi * 2), 0, 1) * 20


def spread_points(count: int, top_share: float) -> float:
    base = SPREAD_BY_COUNT[int(_clamp(round(count), 0, 9))]
    penalty = 10 if count >= 2 and top_share >= 0.85 else 0
    return _clamp(base - penalty, 0, 100)


def engagement_rate(interactions, followers, denominator, b: Bench) -> Optional[float]:
    """Interactions per post over the audience, in %: followers for a followers-based
    network, else the average views / impressions per post. None when it cannot be worked out."""
    inter = _pos(interactions)
    if not inter:
        return None
    denom = _pos(followers) if b.basis == "followers" else _pos(denominator)
    return inter / denom * 100 if denom else None


def targets_for(followers, b: Bench) -> dict:
    """What an average, strong and excellent post looks like for this audience (interactions
    per post on a followers basis, else the rate itself)."""
    f = _pos(followers)
    if b.basis == "followers" and f:
        return {"unit": "interactions", "average": round(f * b.avg / 100, 1), "strong": round(f * b.strong / 100, 1),
                "excellent": round(f * b.excellent / 100, 1)}
    return {"unit": "rate", "average": b.avg, "strong": b.strong, "excellent": b.excellent}


def score_platform(platform: str, *, followers=0, interactions_per_post=None, denominator_per_post=None,
                   posts_per_week=None, total_followers: float = 0) -> dict:
    """One network's row: rate, tier, points, cadence points and its own 0..100 score."""
    b = bench_for(platform)
    if b is None:
        return {"platform": platform, "scored": False, "reason": "no benchmark for this network"}
    f = _pos(followers)
    rate = engagement_rate(interactions_per_post, f, denominator_per_post, b)
    eng = None if rate is None else engagement_points(rate, b)
    ppw = _pos(posts_per_week)
    cad = cadence_points(ppw, b.cadence) if ppw > 0 else None
    if eng is not None and cad is not None:
        score = round(eng * PLATFORM_WEIGHTS["engagement"] + cad * PLATFORM_WEIGHTS["cadence"])
    elif eng is not None:
        score = round(eng)
    elif cad is not None:
        score = round(cad)
    else:
        score = None
    return {
        "platform": platform, "scored": score is not None, "basis": b.basis, "followers": int(f),
        "size_tier": size_tier(f), "share": (f / total_followers) if total_followers > 0 else 0.0,
        "targets": targets_for(f, b),
        "rate": None if rate is None else round(rate, 2), "tier": "unscored" if rate is None else tier_for(rate, b),
        "engagement_points": None if eng is None else round(eng), "cadence_points": None if cad is None else round(cad),
        "cadence": list(b.cadence), "posts_per_week": round(ppw, 1) if ppw > 0 else None,
        "score": score, "grade": None if score is None else letter(score), "bench": b.public(),
    }


def score_card(rows: list[dict]) -> dict:
    """The brand's card from network inputs ``{platform, followers, interactions_per_post,
    denominator_per_post, posts_per_week}``. Networks without followers are listed but
    not scored."""
    active = [r for r in rows if _pos(r.get("followers")) > 0 and bench_for(r.get("platform") or "")]
    total = sum(_pos(r.get("followers")) for r in active)
    scored = [score_platform(r["platform"], followers=r.get("followers"),
                             interactions_per_post=r.get("interactions_per_post"),
                             denominator_per_post=r.get("denominator_per_post"),
                             posts_per_week=r.get("posts_per_week"), total_followers=total) for r in active]
    for src, dst in zip(active, scored):
        dst.update({k: src[k] for k in ("connection_id", "name", "network_label", "source", "reason", "fetched_at",
                                        "posts_28d", "interactions_28d", "denominator_28d")
                    if k in src})
    with_eng = [r for r in scored if r.get("engagement_points") is not None]
    engagement = None
    if with_eng:
        w = sum(r["followers"] for r in with_eng) or 1
        engagement = sum(r["engagement_points"] * r["followers"] / w for r in with_eng)
    with_cad = [r for r in scored if r.get("cadence_points") is not None]
    cadence = sum(r["cadence_points"] for r in with_cad) / len(with_cad) if with_cad else None
    top = max((r["share"] for r in scored), default=0.0)
    spread = spread_points(len(scored), top) if scored else 0.0
    score = None
    if engagement is not None or cadence is not None:
        parts = [(v, WEIGHTS[k]) for k, v in (("engagement", engagement), ("cadence", cadence), ("spread", spread))
                 if v is not None]
        score = round(_clamp(sum(v * w for v, w in parts) / sum(w for _, w in parts), 0, 100))
    if engagement is not None and cadence is not None:
        based = "engagement_cadence_spread"
    elif engagement is not None:
        based = "engagement_spread"
    elif cadence is not None:
        based = "cadence_spread"
    else:
        based = "none"
    return {
        "networks": scored, "engagement": None if engagement is None else round(engagement),
        "cadence": None if cadence is None else round(cadence), "spread": round(spread),
        "score": score, "grade": None if score is None else letter(score), "based_on": based,
        "total_followers": int(total), "active": len(scored), "top_share": round(top, 3),
        "lever": next_lever(scored, len(scored), top), "weights": dict(WEIGHTS), "checked": CHECKED,
    }


def next_lever(rows: list[dict], count: int, top_share: float) -> dict:
    """The single change that adds the most points, as a code and its parameters (the UI
    words it in the user's language)."""
    if not rows:
        return {"kind": "need_followers"}
    under = [r for r in rows if r.get("posts_per_week") is not None and r["posts_per_week"] < r["cadence"][0]]
    if under:
        r = min(under, key=lambda x: x["posts_per_week"] / x["cadence"][0])
        return {"kind": "post_more", "platform": r["platform"], "per_week": r["posts_per_week"],
                "low": r["cadence"][0], "high": r["cadence"][1]}
    below = [r for r in rows if r.get("tier") in ("below", "around")]
    if below:
        r = max(below, key=lambda x: x["followers"])
        return {"kind": "lift_engagement", "platform": r["platform"], "rate": r.get("rate"),
                "avg": r["bench"]["avg"], "basis": r["basis"]}
    if count == 1:
        return {"kind": "add_network", "platform": rows[0]["platform"]}
    if count >= 2 and top_share >= 0.85:
        r = max(rows, key=lambda x: x["share"])
        return {"kind": "rebalance", "platform": r["platform"], "share": round(top_share * 100)}
    unscored = [r for r in rows if r.get("rate") is None or r.get("posts_per_week") is None]
    if unscored:
        return {"kind": "add_figures", "platform": unscored[0]["platform"]}
    return {"kind": "keep_going"}


def public_benchmarks() -> dict:
    return {k: v.public() for k, v in BENCH.items()}
