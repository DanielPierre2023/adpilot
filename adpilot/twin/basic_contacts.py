"""Conservative acoustic cues for word-initial Romanian bilabials in Basic.

Caption boundaries narrow the search. Only the local waveform can support an
edit. These are intended lip-contact intervals in the original narration, not
evidence that a particular video needs correction. Never shift the soundtrack.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
import re
import subprocess
import unicodedata

import numpy as np

from ..video.assemble import ffmpeg_exe


@dataclass(frozen=True)
class Contact:
    index: int
    sound: str
    start: float
    end: float

    @property
    def center(self) -> float:
        return (self.start + self.end) / 2


def _initial(text):
    # Skip initials, identifiers, acronyms and punctuation-only tokens.
    w = unicodedata.normalize("NFC", text).strip('„“”«»"()[]{}.,!?:;…')
    if w.isupper():
        return ""
    w = w.casefold()
    if not re.fullmatch(r"[mbp][lr]?[aeiouăîâ][a-zăîâșțşţ]*(?:-[a-zăîâșțşţ]+)?", w):
        return ""
    return w[0]


def _acoustics(pcm):
    # 20 ms windows centered on 10 ms ticks. Subtract DC before testing for
    # a low-frequency murmur. Chunk the FFT to bound memory on long scenes.
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(pcm, 80), 160)[::80]
    rms = np.empty(len(windows))
    bright = np.empty_like(rms)
    taper = np.hanning(160)
    for i in range(0, len(windows), 512):
        sl = slice(i, i + 512)
        x = windows[sl].astype(float)
        x -= x.mean(axis=1, keepdims=True)
        rms[sl] = np.sqrt(np.mean(x*x, axis=1))
        power = np.abs(np.fft.rfft(x * taper)) ** 2
        # Power above the lowest voice band (400 Hz to 4 kHz).
        bright[sl] = power[:, 8:].sum(axis=1) / (power.sum(axis=1) + 1)
    return rms, bright


def _speech_release(pcm, bright, tick, limit):
    # Reject an isolated click, unpitched noise or a pure high-frequency
    # tone masquerading as a release. Look for periodic energy close to
    # the release over a short window, not a particular speaker's pitch.
    if np.count_nonzero(bright[tick:tick+4] <= .93) < 2:
        return False
    x = pcm[tick*80:min(tick+4, limit)*80].astype(float)
    if len(x) < 240:
        return False
    x -= x.mean()
    corr = np.correlate(x, x, "full")[len(x)-1:]
    return np.max(corr[22:111]) > .38 * corr[0]


def _voiced(t, limit, rms, bright, floor, pcm):
    # /m/ has sustained low-band energy before the mouth opens. Some /b/
    # tokens start with prevoicing. In either case require a clear transition
    # into the following sound and reject ambiguous or continuous low tones.
    starts = []
    for i in range(max(4, t-6), min(t+5, limit-6)):
        if rms[i] <= floor or bright[i] >= .045:
            continue
        if not (np.all(rms[i-4:i] <= floor) or
                np.count_nonzero((rms[i-4:i] > floor) & (bright[i-4:i] >= .065)) >= 3):
            continue
        if rms[i-1] > floor and bright[i-1] < .045:
            continue
        j = i + 1
        while j < min(limit-3, i+18) and rms[j] > floor and bright[j] < .045:
            j += 1
        if not 5 <= j-i < 18 or j+3 > limit:
            continue
        # A natural release can rise over two windows.
        if (np.max(rms[i:j]) >= 3 * floor and np.min(rms[j:j+3]) >= 2 * floor
                and np.count_nonzero(bright[j:j+3] >= .08) >= 2
                and _speech_release(pcm, bright, j, limit)):
            # In connected speech the preceding nasal may share the same
            # murmur. Never take more than two ticks from the preceding word.
            onset = max(t, i)
            end = min(j-2, onset+6)
            if end - onset >= 2:
                starts.append((onset-2, end))
    return starts


def _stop(t, limit, rms, bright, floor, pcm):
    # /p/ contact is BEFORE its audible burst. A quiet run alone is not
    # enough. Require a sustained release with energy above the voice band.
    found = []
    for i in range(max(6, t-4), min(t+5, limit-4)):
        if rms[i] <= floor or np.any(rms[i-6:i] > floor):
            continue
        if (np.min(rms[i+1:i+5]) < 2 * floor or np.max(rms[i:i+5]) < 4 * floor
                or np.count_nonzero(bright[i:i+4] >= .055) < 2
                or not _speech_release(pcm, bright, i, limit)):
            continue
        first = i-6
        while first > max(i-9, 0) and rms[first-1] <= floor:
            first -= 1
        found.append((first, i-2))
    return found


def _targets(pcm, words):
    rms, bright = _acoustics(pcm)
    floor = max(60., float(np.percentile(rms, 90)) * .055)
    out = []
    for index, (sound, t, limit) in enumerate(words):
        if not sound or limit - t < 8:
            continue
        limit = min(limit, len(rms))
        candidates = []
        if sound in ("m", "b"):
            candidates = _voiced(t, limit, rms, bright, floor, pcm)
        if sound in ("p", "b"):
            candidates += _stop(t, limit, rms, bright, floor, pcm)
        if len(candidates) != 1:
            continue
        a, b = candidates[0]
        if out and a / 100 - out[-1].end < .08:
            continue
        out.append(Contact(index, sound, a/100, b/100))
    return out


def plan(audio_path, words, *, language="ro") -> list[Contact]:
    """Plan full-contact windows in seconds for a verified Basic scene only.

    The caller gates model, tier and locale. Reject malformed or overlapping
    word timings, missing media, silent inputs and unsupported languages.
    """
    if not isinstance(language, str) or not re.fullmatch(r"ro(?:[-_]\w+)*", language, re.I):
        return []
    if not isinstance(words, (tuple, list)) or not 1 <= len(words) <= 4096:
        return []
    try:
        targets = []
        previous = 0.
        for w in words:
            if (not isinstance(w.text, str) or len(w.text) > 1024
                    or not math.isfinite(w.start) or not math.isfinite(w.end)
                    or not previous <= w.start < w.end <= 601):
                return []
            targets.append((_initial(w.text), round(w.start*100), round(w.end*100)))
            previous = w.end
        if not any(sound for sound, _, _ in targets):
            return []
        path = os.path.abspath(os.fspath(audio_path))
        if not os.path.isfile(path):
            return []
        proc = subprocess.run(
            [ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file",
             "-i", path, "-vn", "-t", "601", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
            capture_output=True, timeout=60, check=True)
        pcm = np.frombuffer(proc.stdout, dtype="<i2")
        if not 1600 <= len(pcm) <= 8000 * 600 or previous > len(pcm)/8000 + .021:
            return []
        return _targets(pcm, targets)
    except (AttributeError, OSError, TypeError, ValueError, ArithmeticError, subprocess.SubprocessError):
        return []
