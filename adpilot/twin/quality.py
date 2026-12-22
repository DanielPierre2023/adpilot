"""Local quality checks only. Embedded speech alignment cannot certify mouth motion."""
import json
import math
import os
import subprocess

import numpy as np

from ..video.assemble import ffmpeg_exe, probe_duration


class Rejected(Exception):
    pass


def _levels(path):
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-i", path, "-vn",
                           "-t", "601", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                          timeout=60, capture_output=True)
    if proc.returncode:
        return np.array([])
    pcm = np.frombuffer(proc.stdout, dtype="<i2").astype(float)
    frames = pcm[:len(pcm)//160*160].reshape(-1, 160)
    return np.sqrt(np.mean(frames**2, axis=1))


def offset(master, embedded):
    """Estimate leading padding in the returned soundtrack, in 20 ms frames."""
    n = min(len(master), len(embedded))
    if n < 75:
        return None
    def score(i):
        x, y = master[max(0, -i):n-max(0, i)], embedded[max(0, i):n-max(0, -i)]
        if min(x.std(), y.std()) < 15:
            return -1
        return float(np.mean((x-x.mean())*(y-y.mean())) / (x.std()*y.std()))
    scores = {i: score(i) for i in range(-25, 26)}
    best = max(scores, key=scores.get)
    second = max(s for i, s in scores.items() if abs(i-best) > 2)
    if scores[best] < .90 or scores[best]-second < .08:
        return None
    return best*20


def visual(exe, video, audio):
    try:
        result = subprocess.run([exe, video, audio], capture_output=True, timeout=120, check=True)
        data = json.loads(result.stdout)
        delay = float(data["offset_ms"])
        if (not math.isfinite(delay) or not .9 <= float(data["confidence"]) <= 1
                or data["artifacts"] is not False or abs(float(data["drift_ms"])) > 40
                or not math.isfinite(float(data["drift_ms"]))):
            raise Rejected("Facial motion or timing needs review.")
        return delay
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        raise Rejected("Visual synchronization check unavailable.") from exc


def check_scene(video, audio, length, professional):
    exe = os.getenv("ADPILOT_TWIN_ANALYZER")
    if not exe and os.getenv("ADPILOT_TWIN_REQUIRE_VISUAL") == "1":
        raise Rejected("Visual verification unavailable.")
    if exe:
        delay = visual(exe, video, audio)
    else:
        delay = offset(_levels(audio), _levels(video))
    if delay is None:
        delay = 0
        mode = "duration_only"
    else:
        mode = "visual" if exe else "soundtrack"
    limit = 40 if professional else 80
    if abs(delay) > 400 or (delay < -limit and not exe):
        raise Rejected("The scene timing cannot be corrected safely.")
    trim = delay / 1000 if abs(delay) > limit else 0
    if probe_duration(video) - trim + .12 < length:
        raise Rejected("The avatar footage ends before the narration.")
    return trim, mode


def check_export(path, length):
    if abs(probe_duration(path) - length) > .15:
        raise Rejected("Export duration differs from the narration.")
    levels = _levels(path)
    if not len(levels) or levels.max() < 30 or abs(len(levels)*.02-length) > .18:
        raise Rejected("Missing, silent or incomplete export audio.")
    result = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror", "-i", path,
                             "-map", "0:v:0", "-an", "-f", "null", "-"], timeout=180, capture_output=True)
    if result.returncode:
        raise Rejected("The exported video cannot be decoded.")
    return levels


def verify_narration(export_levels, master, start, duration):
    """Catch missing speech and confident timing shifts introduced during assembly.

    Compare the final AAC speech envelope against each original scene. An
    ambiguous envelope does not establish a visual offset or justify a trim.
    """
    speech = _levels(master)
    segment = export_levels[round(start * 50):round((start + duration) * 50)]
    if not len(speech) or not len(segment) or min(segment.max(), speech.max()) < 30:
        raise Rejected("Missing scene narration.")
    length = min(len(speech), len(segment))
    width = min(length, 250)
    for pos in sorted({0, (length - width) // 2, length - width}):
        window = slice(pos, pos + width)
        delay = offset(speech[window], segment[window])
        if delay is not None and abs(delay) > 40:
            raise Rejected("Exported narration shifted relative to the scene.")


def verify_motion(video, audio, length, trim):
    """Sample decoded frames. Reject long freezes only when speech is present."""
    result = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror", "-ss", str(trim),
                             "-i", video, "-t", str(min(length, 601)), "-an", "-vf", "fps=8,scale=64:64",
                             "-pix_fmt", "gray", "-f", "rawvideo", "-"], timeout=120, capture_output=True)
    if result.returncode or len(result.stdout) // 4096 < int(length * 8) - 1:
        raise Rejected("Incomplete video stream.")
    frames = np.frombuffer(result.stdout, dtype=np.uint8).reshape(-1, 4096)
    if len(frames) < 17:
        return
    frozen = np.all(frames[1:] == frames[:-1], axis=1)
    if not frozen.any():
        return
    speech = _levels(audio)
    for i in np.flatnonzero(np.convolve(frozen, np.ones(16), "valid") == 16):
        start = int(i * 50 / 8)
        if np.count_nonzero(speech[start:start + 100] > 60) >= 25:
            raise Rejected("Video froze during narration.")


def prepare_scene(video, audio, length, professional):
    """At most one local correction. Never submit another provider job here."""
    trim, mode = check_scene(video, audio, length, professional)
    verify_motion(video, audio, length, max(0, trim))
    if trim and mode == "visual":
        # Verify the exact adjusted timeline against the master before final assembly.
        corrected = video + ".aligned.mp4"
        adjust = ["-ss", str(trim), "-i", video] if trim > 0 else [
            "-i", video, "-vf", f"tpad=start_mode=clone:start_duration={-trim:.3f}"]
        result = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", *adjust,
                                 "-an", "-t", str(length), "-c:v", "libx264",
                                 "-preset", "veryfast", "-crf", "16", corrected], timeout=180, capture_output=True)
        if result.returncode or abs(visual(os.environ["ADPILOT_TWIN_ANALYZER"], corrected, audio)) > (40 if professional else 80):
            raise Rejected("The timing correction did not pass verification.")
    return trim, mode
