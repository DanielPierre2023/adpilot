"""Optional vertical composition for InfiniteTalk Fast presenter scenes.

Call only for the verified economy/model pair. The sampled frame is already local.
A single fixed crop is reused for the take. Never stretch the presenter, mirror the
whole shot, or persist inferred image content in the render record.
"""
from __future__ import annotations

from dataclasses import dataclass
import io
import math

from . import framing


@dataclass(frozen=True)
class Plan:
    W: int
    H: int
    w: int
    x: int
    sh: int
    upper: int
    lower: int
    add_top: int
    add_bottom: int
    zones: list[tuple[int, int, int, int]]

    def filter(self) -> str:
        # Keep the middle at native scale and extend only thin strips of scenery.
        # Limit the luma change before interpolation, leaving chroma untouched.
        enhance = ""
        if self.sh < 720:
            enhance = ("split=3[bMain][bLo][bHi];"
                       "[bMain]unsharp=5:5:0.35:3:3:0[bSharp];"
                       "[bSharp][bLo][bHi]maskedclamp=undershoot=4:overshoot=4:planes=1,")
        return (f"[0:v]crop={self.w}:{self.sh}:{self.x}:0,split=3[bSky][bMid][bFloor];"
                f"[bSky]crop=iw:{self.upper}:0:0,scale=iw:{self.upper+self.add_top}:flags=bicubic,setsar=1[bUp];"
                f"[bMid]crop=iw:{self.sh-self.upper-self.lower}:0:{self.upper},setsar=1[bBody];"
                f"[bFloor]crop=iw:{self.lower}:0:{self.sh-self.lower},"
                f"scale=iw:{self.lower+self.add_bottom}:flags=bicubic,setsar=1[bDown];"
                f"[bUp][bBody][bDown]vstack=inputs=3,{enhance}"
                f"scale={self.W}:{self.H}:flags=lanczos,setsar=1[fit]")


def _even(value):
    return round(value / 2) * 2


def _side(frame, movement):
    # Preserve the busier tabletop margin (often a hand, cup or laptop).
    # If both margins are busy or equally quiet, stay centered.
    if movement == "wide":
        return .5
    import numpy as np
    y = np.asarray(frame.convert("L"), dtype=np.int16)
    band = y[round(.47*len(y)):round(.88*len(y))]
    cols = abs(np.diff(band, axis=0)).mean(axis=0)
    margin = max(1, round(.1 * len(cols)))
    left, right = cols[:margin].mean(), cols[-margin:].mean()
    if left > right * 1.15 + .7:
        return .22
    if right > left * 1.15 + .7:
        return .78
    return .5


def plan(W, H, sw, sh, frame, face, movement) -> Plan | None:
    """Return None to retain normal fitting for non-portrait or uncertain shots.

    A broad skin band can be the furniture or background, especially in warm
    lighting. Use the existing isolated single-presenter analysis for the face.
    """
    if (movement not in ("wide", "desk", "cafe", "podcast", "close")
            or any(type(n) is not int or n % 2 or not 144 <= n <= 8192 for n in (W, H, sw, sh))
            or W * 16 != H * 9 or not .61 <= sw/sh <= .77 or frame is None):
        return None
    try:
        fw, fh = frame.size
        if not (96 <= min(fw, fh) <= max(fw, fh) <= 640 and abs(fw/fh-sw/sh) <= .02):
            return None
        buf = io.BytesIO()
        frame.convert("RGB").save(buf, format="PNG")
        obs = framing.analyze(buf.getvalue())
        if (not obs or obs.get("mode") != movement or not .7 <= obs["confidence"] <= 1
                or (movement != "close" and not obs["visible_hands"])):
            return None
        l, t, r, b = map(float, obs["face"])
        if not (.08 < l < r < .92 and .04 < t < b < .70 and .06 < b-t < .53
                and .32 < (l+r)/2 < .68 and .08 < r-l < .68):
            return None
        wide = movement == "wide"
        ratio = .86 if wide or movement == "desk" else .84
        # The narrower the original, the less side trimming is necessary.
        w = min(sw, _even(max(ratio * sw, 1.045 * sh * W / H)))
        x = _even((sw-w) * (_side(frame, movement) if movement != "close" else .5))
        if not (x + .08*w <= l*sw and r*sw <= x+.92*w):
            return None
        extra = _even(w * H / W) - sh
        if not 4 <= extra <= .19 * sh:
            return None
        upper = max(2, _even(sh * (.024 if wide else .034)))
        lower = max(2, _even(sh * (.010 if wide else .034)))
        # Leave room for hair above the detected face. A tight forehead crop
        # makes stretching a top strip unsafe, so retain the original layout.
        if t - .35 * (b-t) <= upper/sh:
            return None
        top = _even(extra * (.35 if wide or movement == "desk" else .25))
        chin = (b * sh + top) / (sh + extra)
        if wide:
            if chin > .32:
                return None
            zones = [(0, 0, W, math.ceil(.61*H))]
        elif movement == "close":
            zones = [(0, 0, W, math.ceil((chin+.035)*H))]
        else:
            start, end = {"desk": (.43, .535), "cafe": (.43, .56),
                          "podcast": (.52, .61)}[movement]
            start = max(start, chin + .04)
            if end - start < .07:
                return None
            zones = [(0, 0, W, math.ceil(start*H)), (0, math.floor(end*H), W, H)]
        return Plan(W, H, w, x, sh, upper, lower, top, extra-top, zones)
    except (AttributeError, ArithmeticError, ImportError, KeyError, OSError, TypeError, ValueError):
        return None
