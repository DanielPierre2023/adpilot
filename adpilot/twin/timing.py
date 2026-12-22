"""Estimate word boundaries from local narration. No transcription or network calls."""
import re
import subprocess

from ..video.assemble import ffmpeg_exe
from ..video.captions import Word, norm_text


def align(text: str, levels: list[int]) -> list[Word]:
    """Allocate syllable weights over audible 20 ms frames, snapping to nearby pauses.

    This is acoustic timing, not word recognition. Keep repeated lines scene-local.
    """
    tokens = norm_text(text).split()
    if not tokens or not levels or max(levels) < 60:
        return []
    threshold = max(50, sorted(levels)[int(len(levels)*0.9)] * .045)
    active = [i for i, level in enumerate(levels) if level > threshold]
    if len(active) < 2 * len(tokens):
        return []
    weights = [1 + .6 * len(re.findall(r"[aeiouăâîéèêöüäαεηιουω]+", w.casefold()))
               + .10 * len(w) for w in tokens]
    # Anchor strong gaps first. Allocate the remaining words inside each
    # utterance independently, so an early pause cannot shift later phrases.
    prefix = [0.0]
    for weight in weights:
        prefix.append(prefix[-1] + weight)
    gaps = [(active[k] - active[k-1] - 1, k) for k in range(2, len(active)-1)
            if active[k] - active[k-1] >= 13]
    anchors = {0: 0, len(tokens): len(active)}
    for gap, k in sorted(gaps, reverse=True)[:len(tokens)-1]:
        left = max(i for i, t in anchors.items() if t < k)
        right = min(i for i, t in anchors.items() if t > k)
        choices = range(max(left + 1, right - (anchors[right]-k)//2),
                        min(right - 1, left + (k-anchors[left])//2) + 1)
        if not choices:
            continue
        def penalty(i):
            fraction = (prefix[i]-prefix[left]) / (prefix[right]-prefix[left])
            expected = anchors[left] + fraction*(anchors[right]-anchors[left])
            return abs(k - expected) - (6 if re.search(r"[.!?,;:…]$", tokens[i-1]) else 0)

        idx = min(choices, key=penalty)
        if penalty(idx) <= max(18, 1.5 * len(active)/len(tokens)) or gap >= 25:
            anchors[idx] = k
    cuts = [0]
    ordered = sorted(anchors)
    for left, right in zip(ordered, ordered[1:]):
        for i in range(left+1, right):
            fraction = (prefix[i] - prefix[left])/(prefix[right]-prefix[left])
            target = anchors[left] + fraction*(anchors[right]-anchors[left])
            lo, hi = cuts[-1] + 2, anchors[right] - 2*(right-i)
            mid = max(lo, min(hi, round(target)))
            radius = min(10, max(3, round(.5 * len(active)/len(tokens))))
            choices = range(max(lo, mid-radius), min(hi, mid+radius)+1)
            cuts.append(min(choices, key=lambda k: abs(k-mid) - .8*min(10, active[k]-active[k-1]-1)))
        cuts.append(anchors[right])
    return [Word(w, active[a]/50, (active[b-1]+1)/50)
            for w, a, b in zip(tokens, cuts, cuts[1:])]


def narration(path: str, text: str) -> tuple[float, list[Word]]:
    """Measure decoded duration rather than padded avatar length or MP3 metadata."""
    proc = subprocess.run([ffmpeg_exe(), "-v", "error", "-nostdin", "-i", path, "-vn",
                           "-t", "601", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                          capture_output=True, timeout=60)
    if proc.returncode or not proc.stdout:
        raise ValueError("Unreadable narration")
    pcm = memoryview(proc.stdout).cast("h")
    levels = [max(map(abs, pcm[i:i+160])) for i in range(0, len(pcm), 160)]
    return len(pcm)/8000, align(text, levels)
