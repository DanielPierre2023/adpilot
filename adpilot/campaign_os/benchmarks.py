"""The facts the marketing team plans with: posting cadence, windows, format lengths,
caption and hashtag rules, hook archetypes, safe zones, the brand-to-activation split,
measurement thresholds and refresh rules — each with its published source and date.

Every number here is a PRIOR: the research sheet behind MARKETING_TEAM_PROGRAM.md
(14 Dec 2026) found that timing studies disagree, so an account's own metrics override
these once it has four weeks of data. Nothing in this module calls a model or the
network; the plan builder (``team.py``) reads it and quotes the ``why`` lines so every
recommendation in a plan carries its source.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

CHECKED = "2026-12-14"


@dataclass(frozen=True)
class Why:
    """A one-line reason with its source: shown next to the recommendation it backs."""
    text: str
    source: str
    date: str

    def public(self) -> dict:
        return {"text": self.text, "source": self.source, "date": self.date}


# -- cadence: posts per week per network (min / target / max) ----------------------- #
# Buffer 2026 (2.1M posts): reach per post +12% at 3-5/wk, +18% at 6-9, +24% at 10+;
# never below 3 a week on an active network. Rival IQ 2026 medians: IG 3.7, TikTok 2.0.
CADENCE: dict[str, dict] = {
    "meta": {"min": 3, "target": 4, "max": 5, "stories_per_week": 12,
             "why": Why("Instagram: 3-5 feed posts a week plus about two Stories a day; reach per post rises "
                        "12% at 3-5 a week and 18% at 6-9.", "buffer.com/resources/social-media-frequency-guide", "2026")},
    "tiktok": {"min": 3, "target": 4, "max": 5,
               "why": Why("TikTok: 2-5 posts a week; brand median is 2.0, growth needs at least 3.",
                          "rivaliq.com social-media-industry-benchmark-report", "2026")},
    "google": {"min": 1, "target": 3, "max": 4,      # YouTube: 1 long-form + 2-3 Shorts cut from it
               "why": Why("YouTube: one long-form a week and 1-3 Shorts cut from it.",
                          "buffer.com/resources/social-media-frequency-guide", "2026")},
    "linkedin": {"min": 2, "target": 3, "max": 5,
                 "why": Why("LinkedIn: 2-5 posts a week; brand actuals average 5.5.",
                            "blog.hootsuite.com/how-often-to-post-on-social-media", "2025")},
    "x": {"min": 7, "target": 14, "max": 21,
          "why": Why("X: 2-4 posts a day; brand actuals average 18 a week.",
                     "blog.hootsuite.com/how-often-to-post-on-social-media", "2025")},
    "reddit": {"min": 1, "target": 2, "max": 3,
               "why": Why("Reddit rewards few, substantive posts in the right communities; replies matter more "
                          "than volume.", "AdPilot editorial rule", CHECKED)},
    "amazon": {"min": 1, "target": 1, "max": 2,
               "why": Why("Amazon Posts: one a week keeps the brand feed fresh without diluting the catalogue.",
                          "AdPilot editorial rule", CHECKED)},
}
MIN_POSTS_PER_WEEK = 3
MIN_POSTS_WHY = Why("Never under 3 posts a week on an active network: accounts posting 3-5 a week gained 0.26% "
                    "followers a week against 0.12% at 1-2.", "buffer.com/resources/social-media-frequency-guide", "2026")

# -- posting windows: weekday indexes (Mon=0) and local hours -------------------------- #
# Sprout Social 2026 (about 2B engagements, 307k profiles). Buffer 2026 disagrees on
# some networks, so these are priors the account's own data replaces.
WINDOWS: dict[str, dict] = {
    "meta": {"days": (1, 2), "hours": (12, 19),
             "why": Why("Instagram engagement peaks Tuesday 1-7 pm and Wednesday 12-9 pm; Sunday is weakest.",
                        "sproutsocial.com/insights/best-times-to-post-on-social-media", "2026")},
    "tiktok": {"days": (1, 2, 3, 4), "hours": (14, 18),
               "why": Why("TikTok: Tuesday to Friday 2-6 pm.", "sproutsocial.com/insights/best-times-to-post-on-social-media", "2026")},
    "google": {"days": (3, 4, 5), "hours": (15, 20),
               "why": Why("YouTube: Thursday to Saturday afternoons and evenings.",
                          "buffer.com/resources/best-time-to-post-on-social-media", "2026")},
    "linkedin": {"days": (1, 2, 3), "hours": (11, 17),
                 "why": Why("LinkedIn: Tuesday to Thursday 11 am-5 pm.", "sproutsocial.com/insights/best-times-to-post-on-social-media", "2026")},
    "x": {"days": (1, 2, 3), "hours": (12, 18),
          "why": Why("X: Tuesday to Thursday 12-6 pm.", "sproutsocial.com/insights/best-times-to-post-on-social-media", "2026")},
    "reddit": {"days": (0, 1, 2), "hours": (9, 12), "why": Why("Reddit: weekday mornings.", "AdPilot editorial rule", CHECKED)},
    "amazon": {"days": (1, 3), "hours": (10, 14), "why": Why("Amazon Posts: mid-week, late morning.", "AdPilot editorial rule", CHECKED)},
}
WINDOWS_WHY = Why("Posting beats not posting; timing is second-order. Windows are priors until the account's own "
                  "four weeks of data replace them.", "buffer.com 52M-post timing study", "2026")

# -- formats: what each network's week is made of ---------------------------------- #
# (format, share of the week's posts); the plan rotates through them in this order
FORMAT_MIX: dict[str, tuple[tuple[str, float], ...]] = {
    "meta": (("video", 0.5), ("carousel", 0.25), ("image", 0.25)),
    "tiktok": (("video", 1.0),),
    "google": (("video", 1.0),),
    "linkedin": (("carousel", 0.4), ("image", 0.3), ("video", 0.3)),
    "x": (("image", 0.6), ("video", 0.4)),
    "reddit": (("image", 1.0),),
    "amazon": (("image", 1.0),),
}
FORMAT_WHY: dict[str, Why] = {
    "meta": Why("Reels of 45-60 s earn the highest engagement; carousels and stills still win engagement while Reels "
                "win reach, so a week mixes them.", "socialinsider.io/blog/instagram-reels-length", "2025"),
    "tiktok": Why("15-30 s clips earn the highest engagement rate (6.0%); 90-180 s earn the most views.",
                  "socialinsider.io/blog/tiktok-video-length", "2026"),
    "google": Why("Shorts of 25-35 s travel furthest; one long-form a week feeds them.", "Toptal, YouTube Shorts study", "2025"),
    "linkedin": Why("Document carousels and stills outperform links on LinkedIn; video adds reach.",
                    "buffer.com engagement-per-reach medians", "2026"),
}
VIDEO_SECONDS: dict[str, tuple[int, int]] = {"meta": (30, 60), "tiktok": (15, 30), "google": (25, 35),
                                             "linkedin": (30, 60), "x": (15, 45)}

# -- copy rules ------------------------------------------------------------------- #
CAPTION = {"organic_min": 100, "organic_max": 150, "sponsored_max": 125,
           "why": Why("Instagram captions of 138-150 characters perform best organically; sponsored captions at most 125.",
                      "blog.hootsuite.com instagram caption length", "2025")}
HASHTAGS = {"meta": 5, "tiktok": 5, "google": 3, "linkedin": 3, "x": 2, "reddit": 0, "amazon": 0,
            "why": Why("Instagram caps hashtags at 5; on TikTok 5 tags lift reach 18% against none.",
                       "buffer.com/resources/tiktok-hashtags-study", "2026")}
HOOK_ARCHETYPES = ("value_promise", "statement_of_intent", "question")
HOOK_WHY = Why("Three hook archetypes (a value promise, a statement of intent, a question); a hook in both picture "
               "and sound makes an ad 1.5 times likelier to land in the top fifth for purchase intent.",
               "Meta, The Science of the Hook", "2025-12")
HOOK_SECONDS = 3           # the proposition is on screen by the third second
BRAND_SECONDS = 2          # the brand is recognisable within two seconds
HOOK_SECONDS_WHY = Why("TikTok creative codes: hook in the first 3 s, brand recognisable by 2 s (+25% brand choice).",
                       "ads.tiktok.com/business/en/blog/creative-effectiveness", "2025")
SAFE_ZONE = {"top": 0.14, "bottom": 0.35, "sides": 0.06,
             "why": Why("Vertical safe zone: keep text out of the top 14%, bottom 35% and 6% at each side; ads that "
                        "broke the Reels safe zone had 28% lower click-through.", "Meta Reels safe zone guidance", "2025")}
VARIANTS_PER_AD_GROUP = (3, 5)
DIVERSIFY_WHY = Why("Diversify by angle, persona and format, not only by hook; 3-5 creatives per ad group.",
                    "Meta creative diversification guidance; TikTok creative best practices", "2025")

# -- strategy rules ------------------------------------------------------------------ #
# brand : activation share by category class (Binet & Field, IPA)
SPLIT: dict[str, tuple[int, int]] = {"consumer": (60, 40), "b2b": (50, 50), "high_consideration": (80, 20)}
SPLIT_WHY = Why("Brand-building to activation about 60:40 for consumer brands, nearer 50:50 in B2B, up to 80:20 in "
                "high-consideration categories.", "ipa.co.uk, The Long and the Short of It", "2025-11")
ESOV_WHY = Why("Ten points of excess share of voice are worth about 0.6 points of market share a year.",
               "ipa.co.uk, Binet & Field", "2025-11")
PILOT_WHY = Why("Rehearse the big idea small, then escalate when the community reacts: Duolingo's Sick Duo "
                "(30M impressions) preceded Dead Duo (1.7B).", "rohringresults.com duolingo-dead-duo-campaign", "2025")
SHOW_WHY = Why("Repeatable, episodic formats build memory structures; meme-chasing flattens a brand.",
               "worldaviationfestival.com, the new rules of social media marketing", "2026-12-08")
REPLY_WHY = Why("Replying to comments lifts engagement: Threads +42%, LinkedIn +30%, Instagram +21%.",
                "buffer.com/resources/reply-to-comments-study", "2025-11")
PILLAR_SHARES: tuple[tuple[str, int], ...] = (("show", 40), ("proof", 25), ("community", 20), ("culture", 10), ("offer", 5))

# -- measurement thresholds -------------------------------------------------------- #
THRESHOLDS = {
    "hook_rate": 0.30,                       # 3-second plays / impressions
    "er_per_reach": {"meta": 0.05, "linkedin": 0.06, "tiktok": 0.04, "google": 0.03, "x": 0.02, "reddit": 0.03, "amazon": 0.02},
    "boost_multiple": 2.0,                   # boost when 24 h engagement per reach >= 2x the account median
    "frequency_tof": 2.5, "frequency_mid": 3.5,
    "cost_per_result_multiple": 1.5,         # rotate when cost per result > 1.5x the two-week median
    "reply_within_hours": 1, "reply_window_hours": 6,
    "refresh_weeks": {"tof": (1, 2), "mid": (2, 4), "retargeting": (4, 6)},
    "pillar_patience_weeks": 3, "show_patience_weeks": 8,
}
THRESHOLD_WHY = {
    "hook_rate": Why("Hook rate is 3-second plays over impressions; a healthy floor is 30%.", "facebook.com/business/help hook rate", "2025"),
    "er_per_reach": Why("Engagement per reach medians: LinkedIn about 6.1%, Instagram 5.4%, TikTok 4.9%.", "buffer.com", "2026"),
    "boost": Why("Organic first, then boost the winners (Oatly: 100M organic views, 114M after a Spark boost).",
                 "sprinklr.com/customers/oatly", "2024"),
    "frequency": Why("Conversion likelihood drops about 45% by the fourth repeated exposure; Meta flags fatigue when "
                     "cost per result doubles.", "medium.com/@AnalyticsAtMeta creative fatigue", "2024"),
    "refresh": Why("Top-of-funnel creatives rotate every 1-2 weeks, mid-funnel 2-4, retargeting 4-6.",
                   "goodmorningco.com meta ad refresh cadence", "2026-05"),
}

# -- creators: stage plans by follower count ----------------------------------------- #
CREATOR_STAGES: tuple[dict, ...] = (
    {"key": "start", "max_followers": 1_000, "posts_per_week": 7, "seconds": (15, 30), "platforms": 1,
     "why": Why("At 1-5k followers TikTok accounts grew 150% a year against 22% on Instagram: post daily on one "
                "short-video network and reply to every comment.", "socialinsider.io/blog/social-media-growth-rate", "2025")},
    {"key": "systematise", "max_followers": 10_000, "posts_per_week": 5, "seconds": (15, 60), "platforms": 2,
     "why": Why("Batch one long piece a week into 5-10 cuts; keep at least 4 posts a week; first nano deals at a "
                "median $134 per deliverable.", "opensponsorship.com influencer pricing benchmarks", "2025")},
    {"key": "compound", "max_followers": 100_000, "posts_per_week": 4, "seconds": (30, 90), "platforms": 3,
     "why": Why("Add a second network and an owned channel, one tentpole series a quarter, monthly collaborations "
                "with a 2-5x larger creator; growth decays with size (10-50k: TikTok +60%, Instagram +17% a year).",
                "socialinsider.io/blog/social-media-growth-rate", "2025")},
    {"key": "scale", "max_followers": None, "posts_per_week": 4, "seconds": (30, 90), "platforms": 3,
     "why": Why("Above 100k, sell packages (posts + Stories + usage rights) and diversify income: brand deals are "
                "about 70% of creator income and volatile.", "gigapay.co creator economy report", "2026")},
)


def creator_stage(followers: int) -> dict:
    """The stage plan for a creator with ``followers`` on the primary network."""
    n = max(0, int(followers or 0))
    for st in CREATOR_STAGES:
        if st["max_followers"] is None or n < st["max_followers"]:
            return st
    return CREATOR_STAGES[-1]


def cadence_for(platform: str) -> dict:
    return CADENCE.get(platform) or CADENCE["meta"]


def window_for(platform: str) -> dict:
    return WINDOWS.get(platform) or WINDOWS["meta"]


def split_for(category: str) -> tuple[int, int]:
    """brand : activation for a brand class from ``autopilot.strategy.classify``."""
    if category in ("b2b_services",):
        return SPLIT["b2b"]
    if category in ("lifestyle", "education"):
        return SPLIT["high_consideration"]
    return SPLIT["consumer"]


def specs_for(platform: str) -> dict:
    """The creative spec enforced on every asset for ``platform`` (plain data, with sources)."""
    secs = VIDEO_SECONDS.get(platform)
    return {
        "platform": platform,
        "hook_seconds": HOOK_SECONDS, "brand_seconds": BRAND_SECONDS,
        "hook_archetypes": list(HOOK_ARCHETYPES),
        "video_seconds": list(secs) if secs else None,
        "caption": {"organic": [CAPTION["organic_min"], CAPTION["organic_max"]], "sponsored_max": CAPTION["sponsored_max"]},
        "hashtags_max": HASHTAGS.get(platform, 3),
        "safe_zone": {k: SAFE_ZONE[k] for k in ("top", "bottom", "sides")},
        "variants_per_ad_group": list(VARIANTS_PER_AD_GROUP),
        "why": [HOOK_WHY.public(), HOOK_SECONDS_WHY.public(), CAPTION["why"].public(), HASHTAGS["why"].public(),
                SAFE_ZONE["why"].public(), DIVERSIFY_WHY.public()]
        + ([FORMAT_WHY[platform].public()] if platform in FORMAT_WHY else []),
    }


def measurement() -> dict:
    t = THRESHOLDS
    return {
        "hook_rate_min": t["hook_rate"], "er_per_reach_min": dict(t["er_per_reach"]),
        "boost_multiple": t["boost_multiple"], "frequency_max": {"tof": t["frequency_tof"], "mid": t["frequency_mid"]},
        "cost_per_result_multiple": t["cost_per_result_multiple"],
        "reply_within_hours": t["reply_within_hours"], "reply_window_hours": t["reply_window_hours"],
        "why": [w.public() for w in (THRESHOLD_WHY["hook_rate"], THRESHOLD_WHY["er_per_reach"], THRESHOLD_WHY["boost"],
                                      THRESHOLD_WHY["frequency"], REPLY_WHY)],
    }


def refresh_rules() -> dict:
    t = THRESHOLDS
    return {
        "refresh_weeks": {k: list(v) for k, v in t["refresh_weeks"].items()},
        "retire_when_cost_per_result_multiple": t["cost_per_result_multiple"],
        "pillar_patience_weeks": t["pillar_patience_weeks"], "show_patience_weeks": t["show_patience_weeks"],
        "double_down_top_share": 0.2,
        "why": [THRESHOLD_WHY["refresh"].public(), SHOW_WHY.public(), PILOT_WHY.public()],
    }


def all_sources() -> list[dict]:
    """Every Why in the module, for the operator panel and the tests (each has a source and a date)."""
    out: list[Why] = [MIN_POSTS_WHY, WINDOWS_WHY, HOOK_WHY, HOOK_SECONDS_WHY, DIVERSIFY_WHY, SPLIT_WHY, ESOV_WHY,
                      PILOT_WHY, SHOW_WHY, REPLY_WHY, CAPTION["why"], HASHTAGS["why"], SAFE_ZONE["why"]]
    out += [c["why"] for c in CADENCE.values()] + [w["why"] for w in WINDOWS.values()]
    out += list(FORMAT_WHY.values()) + list(THRESHOLD_WHY.values()) + [s["why"] for s in CREATOR_STAGES]
    return [w.public() for w in out]
