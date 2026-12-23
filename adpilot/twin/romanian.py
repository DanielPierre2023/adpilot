"""Romanian scene timing. Soundtrack evidence alone cannot certify mouth motion."""
import subprocess
import unicodedata

import numpy as np

from ..video.assemble import ffmpeg_exe, probe_duration


def normalize_speech(text):
    return unicodedata.normalize("NFC", text).translate(str.maketrans("ŞşŢţ", "ȘșȚț"))


class Rejected(Exception):
    pass


def levels(path):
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


def _windows(master, track):
    n = min(len(master), len(track))
    width = min(200, n // 2)
    if width < 75:
        return []
    return [offset(master[i:i+width], track[i:i+width])
            for i in sorted({0, (n-width)//2, n-width})]


def estimate_trim(master, track):
    """Only compensate consistent leading padding. Unknown tracks keep their timing."""
    full = offset(master, track)
    local = [x for x in _windows(master, track) if x is not None]
    known = local + ([] if full is None else [full])
    if not known:
        return 0.
    if max(known) - min(known) > 40:
        raise Rejected("Scene timing drifts during speech.")
    if max(map(abs, known)) <= 40:
        return 0.
    if full is None or not 40 < full <= 400 or len(local) < 2:
        raise Rejected("Scene timing cannot be corrected reliably.")
    return full / 1000


def _matching_padding(video, trim):
    """Require a repeated opening frame followed by motion at the expected cut.

    A delayed soundtrack alone is insufficient reason to remove picture frames.
    Tolerate slight codec noise and one frame of timing quantization.
    """
    count = round(trim * 30)
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                           "-i", video, "-an", "-frames:v", str(count + 3),
                           "-vf", "fps=30,scale=96:96", "-pix_fmt", "gray",
                           "-f", "rawvideo", "-"], capture_output=True, timeout=30)
    if proc.returncode or len(proc.stdout) != (count + 3) * 96 * 96:
        raise Rejected("Cannot verify the beginning of the scene.")
    frames = np.frombuffer(proc.stdout, np.uint8).reshape(-1, 96 * 96).astype(np.int16)
    change = np.abs(frames - frames[0]).mean(axis=1)
    return bool(change[:count].max() <= .15 and change[count:].max() >= .5)


def scene_trim(video, speech, duration):
    trim = estimate_trim(speech, levels(video))
    if trim and not _matching_padding(video, trim):
        # The assembler replaces this soundtrack with the original narration.
        # Preserve the picture when only the provider audio proves a delay.
        return 0.
    if trim and probe_duration(video) - trim + .04 < duration:
        raise Rejected("Correcting the scene would cut off the final word.")
    if trim:
        # Count decoded frames after seeking. Container length can include trailing audio.
        proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                               "-ss", str(trim), "-i", video, "-an", "-t", str(duration),
                               "-vf", "fps=30,scale=2:2", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                              capture_output=True, timeout=120)
        if proc.returncode or len(proc.stdout)//4 < round(duration*30)-1:
            raise Rejected("Too few video frames after timing correction.")
    return trim


def verify_scene(master, track):
    """Check the final mix across the whole scene including pauses between phrases."""
    if len(track) + 2 < len(master) or not len(master) or not len(track) or master.max() < 30:
        raise Rejected("Missing or incomplete scene narration.")
    delays = [offset(master, track), *_windows(master, track)]
    if any(d is not None and abs(d) > 40 for d in delays):
        raise Rejected("Exported narration shifted relative to the scene.")
    # AAC can bleed into neighbouring frames. Allow a 40 ms margin on both sides.
    for i in range(0, len(master)-24, 10):
        if (np.count_nonzero(master[i:i+25] > 60) >= 12
                and track[max(0, i-2):i+27].max() < 30):
            raise Rejected("Speech dropped out in the exported scene.")


def verify_export(path, scenes):
    track = levels(path)
    start = 0.
    for speech, seconds in scenes:
        verify_scene(speech, track[round(start*50):round((start+seconds)*50)])
        start += seconds
