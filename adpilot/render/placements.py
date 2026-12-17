"""Placement catalogue: canvas sizes, aspect ratios and UI safe zones.

One concept is laid out once per placement. A placement is a canvas size plus the
"safe zone" — the inset (fractions of the canvas) where the network's own UI covers
the creative (profile bar and reply box on Stories, caption and buttons on Reels and
TikTok). Copy, logo and CTA are kept inside the safe area; the background still fills
the whole canvas.

Safe-zone values follow the networks' published guidance (2025-2026):

* Meta Stories: keep ~14% (250 px of 1920) top and ~20% bottom free.
* Meta Reels: ~14% top, ~35% bottom (caption, CTA) and the right column (buttons).
* TikTok: ~8% top, ~25% bottom and ~12% on the right (like/comment/share rail).
* Feed / landscape / Pinterest placements have no overlay; a design margin applies.

Keys: ``square`` 1:1, ``portrait`` 4:5, ``story`` 9:16, ``reel`` 9:16 (Reels/TikTok
safe zone), ``landscape`` 1.91:1, ``wide`` 16:9, ``pin`` 2:3.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from ..models import CreativeFormat, Platform


@dataclass(frozen=True)
class Placement:
    key: str
    label: str
    ratio: str
    width: int
    height: int
    safe: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)     # top, right, bottom, left

    @property
    def aspect(self) -> float:
        return self.width / self.height

    def sized(self, width: int, height: int) -> "Placement":
        return Placement(self.key, self.label, self.ratio, int(width), int(height), self.safe)

    def as_dict(self) -> dict:
        t, r, b, left = self.safe
        return {"key": self.key, "label": self.label, "ratio": self.ratio, "width": self.width,
                "height": self.height, "safe_zone": {"top": t, "right": r, "bottom": b, "left": left}}


PLACEMENTS: dict[str, Placement] = {
    "square": Placement("square", "Feed square", "1:1", 1080, 1080),
    "portrait": Placement("portrait", "Feed portrait", "4:5", 1080, 1350),
    "story": Placement("story", "Stories", "9:16", 1080, 1920, (0.14, 0.0, 0.20, 0.0)),
    "reel": Placement("reel", "Reels / TikTok", "9:16", 1080, 1920, (0.12, 0.13, 0.30, 0.0)),
    "landscape": Placement("landscape", "Link card", "1.91:1", 1200, 628),
    "wide": Placement("wide", "Widescreen", "16:9", 1600, 900),
    "pin": Placement("pin", "Pinterest pin", "2:3", 1000, 1500),
}

# CreativeFormat (models.py) -> default placement key
_FORMAT_KEY = {
    CreativeFormat.square: "square", CreativeFormat.portrait: "portrait",
    CreativeFormat.story: "story", CreativeFormat.landscape: "landscape",
}


def get(key: str) -> Optional[Placement]:
    return PLACEMENTS.get((key or "").strip().lower())


def for_platform(platform: Platform, key: str) -> Optional[Placement]:
    """The placement sized for ``platform`` (its spec size when it lists that format).

    ``landscape`` on X is 16:9 (1600x900), so it becomes ``wide``; TikTok's vertical
    format uses the Reels/TikTok safe zone."""
    from ..platforms.specs import PLATFORM_SPECS

    base = get(key)
    if base is None:
        return None
    spec = PLATFORM_SPECS.get(platform)
    fmt = next((f for f, k in _FORMAT_KEY.items() if k == key), None)
    if key == "reel":
        fmt = CreativeFormat.story
    if spec and fmt in spec.sizes:
        w, h = spec.sizes[fmt]
        if abs(w / h - base.aspect) > 0.12:          # the network's size has another ratio
            alt = min(PLACEMENTS.values(), key=lambda p: abs(p.aspect - w / h))
            base = alt
        base = base.sized(w, h)
    if platform == Platform.tiktok and base.key == "story":
        base = PLACEMENTS["reel"].sized(base.width, base.height)
    return base


def max_per_concept(default: int = 4) -> int:
    """``ADPILOT_MAX_PLACEMENTS`` (1..number of placements; a bad value -> default)."""
    import os

    try:
        n = int(os.environ.get("ADPILOT_MAX_PLACEMENTS", "").strip() or default)
    except ValueError:
        n = default
    return max(1, min(len(PLACEMENTS), n))


# Networks whose post unit is the LINK POST (publish/link_card.py): Facebook shows the
# card picture at 1.91:1, so every creative for them is also rendered at that size.
LINK_CARD_PLATFORMS = (Platform.meta,)
LINK_CARD_KEY = "landscape"


def link_card_placement(platform: Platform) -> Optional[Placement]:
    """The 1.91:1 placement a link post's card picture is rendered at (None for a
    network without link cards)."""
    if platform not in LINK_CARD_PLATFORMS:
        return None
    return for_platform(platform, LINK_CARD_KEY)


def for_request(platform: Platform, *, placements: Optional[Iterable[str]] = None,
                formats: Optional[Iterable[CreativeFormat]] = None, limit: int = 4) -> list[Placement]:
    """Placements to build for one platform: explicit placement keys win, then
    explicit formats, then the platform's preferred formats. Deduplicated by size.

    Without an explicit choice, a link-card network (Facebook) always gets the 1.91:1
    card size too, even when the limit is tight: a feed creative Facebook crops to
    the card ratio loses its headline, so the card gets its own rendition."""
    from ..platforms.specs import PLATFORM_SPECS

    keys: list[str] = []
    card: Optional[Placement] = None
    if placements:
        keys = [str(k).strip().lower() for k in placements]
    elif formats:
        keys = [_FORMAT_KEY.get(f, "") for f in formats]
    else:
        spec = PLATFORM_SPECS.get(platform)
        keys = [_FORMAT_KEY.get(f, "") for f in (spec.preferred_formats if spec else [])] or ["portrait"]
        card = link_card_placement(platform)
        if card is not None and LINK_CARD_KEY not in keys:
            keys.append(LINK_CARD_KEY)
    out: list[Placement] = []
    seen: set[tuple[int, int, str]] = set()
    for k in keys:
        p = for_platform(platform, k)
        if p is None:
            continue
        sig = (p.width, p.height, p.key)
        if sig in seen:
            continue
        seen.add(sig)
        out.append(p)
        if len(out) >= max(1, limit):
            break
    if card is not None and not any(p.key == card.key for p in out):
        if len(out) >= max(1, limit) and len(out) > 1:
            out[-1] = card                       # the card size matters more than the last extra size
        else:
            out.append(card)
    return out or [PLACEMENTS["portrait"]]


def for_concept(base: list[Placement], platform: Platform, fmt: Optional[str], *,
                explicit: bool = False, limit: int = 4) -> list[Placement]:
    """Honour the director's per-concept format (ENG-05).

    A concept the director chose as ``story`` (or ``short_video``, shown as a still)
    leads with the platform's vertical 9:16 placement when the network has one, so the
    primary creative is the vertical one. Explicit placements or formats chosen by the
    user always win and are returned unchanged."""
    if explicit or (fmt or "") not in ("story", "short_video"):
        return list(base)
    from ..platforms.specs import PLATFORM_SPECS

    spec = PLATFORM_SPECS.get(platform)
    if not spec or CreativeFormat.story not in spec.sizes:
        return list(base)
    vert = for_platform(platform, "reel" if fmt == "short_video" else "story")
    if vert is None:
        return list(base)
    rest = [p for p in base if p.aspect >= 0.75]          # drop the other 9:16 duplicate
    return ([vert] + rest)[:max(1, limit)]


# --------------------------------------------------------------------------- #
# Master image aspect: one AI background per concept, cropped to every placement
# --------------------------------------------------------------------------- #
def crop_loss(src: float, dst: float) -> float:
    """Fraction of the source image lost when cover-cropping aspect ``src`` to ``dst``."""
    return 1.0 - min(src / dst, dst / src)


def best_master_aspect(targets: Iterable[float], candidates: Iterable[tuple[int, int]]) -> tuple[int, int]:
    """The candidate (w, h) whose worst-case crop over all target aspects is smallest
    (ties: the smaller total loss)."""
    ts = [t for t in targets if t > 0] or [1.0]
    cands = list(candidates)
    return min(cands, key=lambda c: (round(max(crop_loss(c[0] / c[1], t) for t in ts), 4),
                                     sum(crop_loss(c[0] / c[1], t) for t in ts)))
