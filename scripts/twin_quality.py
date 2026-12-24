"""Private lab diagnostics only. Missing evidence always blocks a recommendation."""
import math
from numbers import Real
import subprocess
from pathlib import Path

import numpy as np

from adpilot.twin.local_sync import Anchor, RATE, track
from scripts.twin_sync_lab import decode

LOOKS = ("news", "cafe", "suit", "portrait", "podcast")
MODELS = ("omnihuman-2", "avatar-iv", "avatar-6-turbo", "infinitetalk",
          "latentsync-1.6", "bytedance-lipsync", "local")


def lag_ms(a, b):
    """Audio transport offset, never a measure of mouth timing."""
    if len(a) != len(b) or len(a) < 8000 or not np.isfinite([a, b]).all():
        raise ValueError("Invalid pair")
    a, b = [v.astype(float)-v.mean() for v in (a, b)]
    norm = np.linalg.norm(a)*np.linalg.norm(b)
    if norm < 1e-6:
        raise ValueError("No audio")
    n = 2*len(a)
    corr = np.fft.irfft(np.fft.rfft(b, n)*np.conj(np.fft.rfft(a, n)), n)/norm
    peak = int(corr.argmax())
    if corr[peak] < .95:
        raise ValueError("Different soundtrack")
    return (peak if peak < len(a) else peak-n)*1000/RATE


def detail(frames, anchor):
    # Compare upper-face edge energy in the same framing at the same scale.
    # This is sensitive to pose, light and sharpening. It cannot certify realism.
    w = anchor.width
    positions = track(frames, anchor)
    eyes = np.stack([frame[y-2*w:y-w//2, x-w:x+w, 1]
                     for frame, (x, y) in zip(frames, positions)]).astype(float)
    return float(np.mean(np.diff(eyes, n=2, axis=1)**2))


def compare(reference, span, preview, anchor):
    start, count = span
    pcm = decode(reference, start, count)
    offset = lag_ms(pcm, decode(preview, 0, count)[:len(pcm)])
    crop = Anchor(anchor.x, anchor.y-50, anchor.width)
    baseline = detail(decode(reference, start, count, video=True)[:, 50:590], crop)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-xerror",
        "-protocol_whitelist", "file", "-i", str(Path(preview).resolve()),
        "-frames:v", str(count+1), "-vf", "scale=540:540", "-pix_fmt", "rgb24",
        "-f", "rawvideo", "-"], timeout=60)
    candidate = np.frombuffer(raw, np.uint8).reshape(count, 540, 540, 3)
    if baseline <= 0:
        raise ValueError("Bad reference")
    return dict(audio_offset_ms=offset, detail_ratio=detail(candidate, crop)/baseline)


def missing(results):
    return [(m, look) for m in MODELS for look in LOOKS if not results.get((m, look))]


def blockers(results):
    """Offline screening of independently reviewed results. Never triggers deployment."""
    issues = [f"missing {model}/{look}" for model, look in missing(results)]
    for look in LOOKS:
        row = results.get(("local", look))
        if not row:
            continue
        limits = {
            "audio_offset_ms": lambda v: abs(v) <= 10,
            "detail_ratio": lambda v: .8 <= v <= 1.25,
            "median_lip_ms": lambda v: 0 <= v <= 40,
            "p95_lip_ms": lambda v: 0 <= v <= 80,
            "p95_caption_ms": lambda v: 0 <= v <= 100,
            "visible_defects": lambda v: v == 0,
            "blind_preference": lambda v: .6 < v <= 1,
            "usd_per_minute": lambda v: 0 <= v < 2,
            "short_edge_px": lambda v: v >= 1080,
        }
        for key, check in limits.items():
            value = row.get(key)
            if (isinstance(value, bool) or not isinstance(value, Real)
                    or not math.isfinite(value) or not check(value)):
                issues.append(f"{look}/{key}")
        for key in ("staging", "permission_review", "romanian_review", "independent_review"):
            if row.get(key) is not True:
                issues.append(f"{look}/{key}")
    return issues
