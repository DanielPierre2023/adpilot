"""Per-platform ad specifications.

These are the guardrails every generated ad is validated against: pixel sizes
per creative format, recommended character limits per copy field, and the set of
call-to-action buttons each platform actually supports.

Numbers reflect the platforms' published recommendations as of 2025-2026. They
are intentionally kept in one place so that when a platform changes a limit you
edit exactly one file.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import CreativeFormat, Platform

# (width, height) in pixels for each creative format, per platform.
Size = tuple[int, int]


@dataclass(frozen=True)
class CopyLimits:
    headline: int
    primary_text: int
    description: int
    long_headline: int = 0  # 0 => not used by this platform


@dataclass(frozen=True)
class PlatformSpec:
    platform: Platform
    label: str
    sizes: dict[CreativeFormat, Size]
    copy: CopyLimits
    ctas: list[str]
    # formats the platform is happiest with, best first
    preferred_formats: list[CreativeFormat] = field(default_factory=list)
    supports_video: bool = True
    notes: str = ""

    def size(self, fmt: CreativeFormat) -> Size:
        if fmt in self.sizes:
            return self.sizes[fmt]
        # fall back to the first preferred / any available size
        if self.preferred_formats:
            return self.sizes[self.preferred_formats[0]]
        return next(iter(self.sizes.values()))


_SQ = CreativeFormat.square
_ST = CreativeFormat.story
_PT = CreativeFormat.portrait
_LS = CreativeFormat.landscape


PLATFORM_SPECS: dict[Platform, PlatformSpec] = {
    Platform.meta: PlatformSpec(
        platform=Platform.meta,
        label="Meta (Facebook/Instagram)",
        sizes={_SQ: (1080, 1080), _PT: (1080, 1350), _ST: (1080, 1920), _LS: (1200, 628)},
        # Recommended (not hard-max) limits before truncation in-feed.
        copy=CopyLimits(headline=40, primary_text=125, description=30),
        ctas=[
            "Learn More", "Shop Now", "Sign Up", "Download", "Get Offer",
            "Subscribe", "Book Now", "Contact Us", "Apply Now",
        ],
        preferred_formats=[_SQ, _PT, _ST],
        supports_video=True,
        notes="Primary text truncates at ~125 chars in feed before 'See more'.",
    ),
    Platform.google: PlatformSpec(
        platform=Platform.google,
        label="Google Ads",
        # Display sizes; RSA is text-only. 1:1 and 1.91:1 are the display staples.
        sizes={_SQ: (1200, 1200), _LS: (1200, 628), _PT: (1080, 1350)},
        # RSA: headline<=30 (x15), description<=90 (x4), long headline 90.
        copy=CopyLimits(headline=30, primary_text=90, description=90, long_headline=90),
        ctas=["Automated"],  # Google chooses; you supply text + final URL.
        preferred_formats=[_LS, _SQ],
        supports_video=True,
        notes="Responsive Search Ads: up to 15 headlines (30) + 4 descriptions (90).",
    ),
    Platform.tiktok: PlatformSpec(
        platform=Platform.tiktok,
        label="TikTok Ads",
        sizes={_ST: (1080, 1920), _SQ: (1080, 1080)},
        copy=CopyLimits(headline=0, primary_text=100, description=0),
        ctas=[
            "Shop Now", "Learn More", "Sign Up", "Download", "Watch Now",
            "Apply Now", "Get Quote", "Subscribe",
        ],
        preferred_formats=[_ST],
        supports_video=True,
        notes="Vertical video first. Ad text 1-100 chars; no separate headline.",
    ),
    Platform.linkedin: PlatformSpec(
        platform=Platform.linkedin,
        label="LinkedIn Ads",
        sizes={_LS: (1200, 627), _SQ: (1200, 1200), _PT: (1080, 1350)},
        # intro text recommended <=150 (max 600), headline recommended <=70 (max 200)
        copy=CopyLimits(headline=70, primary_text=150, description=100),
        ctas=[
            "Learn More", "Sign Up", "Download", "Register", "Request Demo",
            "Subscribe", "Apply Now", "Get Quote",
        ],
        preferred_formats=[_LS, _SQ],
        supports_video=True,
        notes="B2B. Intro text truncates ~150 chars on desktop.",
    ),
    Platform.x: PlatformSpec(
        platform=Platform.x,
        label="X (Twitter) Ads",
        sizes={_LS: (1600, 900), _SQ: (1080, 1080)},
        copy=CopyLimits(headline=70, primary_text=280, description=0),
        ctas=["Learn More", "Shop Now", "Sign Up", "Book Now", "Download"],
        preferred_formats=[_LS],
        supports_video=True,
        notes="Post copy <=280 chars; website card title <=70.",
    ),
    Platform.reddit: PlatformSpec(
        platform=Platform.reddit,
        label="Reddit Ads",
        sizes={_LS: (1200, 628), _SQ: (1080, 1080)},
        copy=CopyLimits(headline=300, primary_text=300, description=0),
        ctas=["Learn More", "Shop Now", "Sign Up", "Download", "View More"],
        preferred_formats=[_SQ, _LS],
        supports_video=True,
        notes="Native tone wins. Headline <=300 chars.",
    ),
    Platform.amazon: PlatformSpec(
        platform=Platform.amazon,
        label="Amazon Ads",
        sizes={_LS: (1200, 628), _SQ: (1200, 1200)},
        copy=CopyLimits(headline=50, primary_text=0, description=0),
        ctas=["Shop Now"],
        preferred_formats=[_LS],
        supports_video=True,
        notes="Sponsored Brands headline ~50 chars; requires products in catalogue.",
    ),
}


def get_spec(platform: Platform) -> PlatformSpec:
    return PLATFORM_SPECS[platform]


def fit(text: str, limit: int) -> str:
    """Trim ``text`` to ``limit`` chars on a word boundary (0 => unlimited)."""
    text = " ".join((text or "").split())
    if limit <= 0 or len(text) <= limit:
        return text
    cut = text[:limit]
    # only backtrack to the last space if we cut mid-word
    if not text[limit].isspace() and " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,.;:-&") or text[:limit]
