"""Experimental script-constrained Romanian phone timing for the offline lab.

All spans are half-open in 10 ms ticks. Estimates, not recognised speech.
"""
from dataclasses import dataclass
import re
import unicodedata

import numpy as np

from .timing import align


@dataclass(frozen=True)
class Phone:
    word: int
    sound: str
    start: int
    end: int
    supported: bool


def sounds(token):
    t = unicodedata.normalize("NFC", token.casefold()).replace("ş", "ș").replace("ţ", "ț")
    t = t.strip(".,!?;:()„”«»")
    if t == "3":
        t = "trei"
    if not re.fullmatch("[a-zăâîșț]+", t):
        raise ValueError("Spell out numbers and symbols for phone timing")
    t = re.sub("ch(?=[ei])", "k", t)
    t = re.sub("gh(?=[ei])", "G", t)
    t = re.sub("c(?=[ei])", "Č", t)
    t = re.sub("g(?=[ei])", "Ǧ", t)
    return tuple(t.replace("G", "g").replace("c", "k").replace("â", "î").replace("x", "ks"))


def _evidence(pcm):
    # Overlapping windows, one estimate per 10 ms.
    count = len(pcm)//160
    audio = np.pad(pcm.astype(float), 120)
    frames = np.lib.stride_tricks.sliding_window_view(audio, 400)[::160][:count]
    rms = frames.std(axis=1)
    if rms.max() < .001:
        raise ValueError("No speech")
    energy = np.clip(rms/max(.001, np.percentile(rms, 90)), 0, 1)
    power = abs(np.fft.rfft(frames*np.hanning(400), axis=1))**2
    total = np.maximum(1e-10, power.sum(1))
    low = power[:, 1:10].sum(1)/total
    high = power[:, 50:].sum(1)/total
    active = np.clip(energy*7, 0, 1)
    vowel = active * (.45 + .55*energy) * (1-high)
    nasal = active * low * (1-.55*energy)
    hiss = active * np.sqrt(high)
    stop = np.clip(1-4*energy, 0, 1)
    return dict(vowel=vowel, nasal=nasal, hiss=hiss, stop=stop,
                voiced=np.maximum(stop, nasal), other=active*.62, pause=stop**2)


def _kind(sound):
    if sound in "aeiouăî":
        return "vowel"
    if sound in "mn":
        return "nasal"
    if sound in "szșțjfhČǦ":
        return "hiss"
    if sound in "ptk":
        return "stop"
    if sound in "bdg":
        return "voiced"
    return "other"


def estimate(pcm, text, *, ctc=None):
    """Minimum-cost segmentation with duration priors and soft word boundaries."""
    if (pcm.ndim != 1 or not 8000 <= len(pcm) <= 160000 or not np.isfinite(pcm).all()
            or not isinstance(text, str) or not text.strip() or len(text) > 2048):
        raise ValueError("Invalid phone alignment input")
    evidence = _evidence(pcm)
    levels = [round(float(np.max(abs(pcm[k:k+320])))*32767) for k in range(0,len(pcm),320)]
    if ctc is None:
        words = align(text, levels, language="ro")
    else:
        from .ro_ctc import words as ctc_words
        words = ctc_words(text, *ctc, len(pcm)/16000)
    if not words:
        raise ValueError("Insufficient audio for transcript")
    seq = []
    for i, word in enumerate(words):
        seq.append((i, "_", "pause", None))
        for j, sound in enumerate(sounds(word.text)):
            seq.append((i, sound, _kind(sound), round(100*word.start) if not j else None))
    seq.append((len(words), "_", "pause", None))
    n = len(evidence["stop"])
    if len(seq) > n or len(seq) > 350:
        raise ValueError("Transcript too dense")
    # Integrate evidence once so all candidate segments use constant-time sums.
    sums = {k: np.r_[0., np.cumsum(1-v)] for k, v in evidence.items()}
    cost = np.full(n+1, np.inf)
    cost[0] = 0.
    back = []
    ends = np.arange(n+1)
    for i, sound, kind, anchor in seq:
        pause = kind == "pause"
        typical = 8 if kind == "vowel" else 5
        lengths = np.arange(0 if pause else 2, min(n, 150 if pause else 50 if kind == "vowel" else 28)+1)[:, None]
        start = ends - lengths
        safe = start.clip(min=0)
        loss = cost[safe] + sums[kind][ends] - sums[kind][safe]
        if pause:
            loss += .45*(lengths > 0) + .075*lengths
        else:
            loss += .9*((lengths-typical)/typical)**2
        if anchor is not None:
            loss += ((start-anchor)/10)**2
        loss[start < 0] = np.inf
        index = loss.argmin(0)
        back.append(start[index, ends])
        cost = loss[index, ends]
    if not np.isfinite(cost[n]):
        raise ValueError("Cannot fit transcript to audio")
    result = []
    for (i, sound, kind, _), row in zip(reversed(seq), reversed(back)):
        start = int(row[n])
        if kind != "pause":
            region = evidence[kind][start:n]
            ok = region.mean() >= .4
            if sound in "pb":
                ok = ok and evidence["vowel"][n:n+9].max(initial=0) >= .35
            result.append(Phone(i, sound, start, n, bool(ok)))
        n = start
    return result[::-1]


def guidance(phones, count):
    """Frame-level contact mask and soft open/round targets for the donor search."""
    closed = np.zeros(count, dtype=bool)
    vowels = np.zeros((count, 2))
    centers = (np.arange(count)+.5)*100/30
    for p in phones:
        if not p.supported:
            continue
        midpoint = (p.start+p.end)/2
        if p.sound in "mbp":
            # Share a single gesture across clustered stops. Do not span gaps
            # when the intervening consonant lacks supporting evidence.
            reach = min(3.3, (p.end-p.start)/2)
            near = abs(centers-midpoint) <= reach
            if not near.any() and p.end-p.start >= 3:
                near[abs(centers-midpoint).argmin()] = True
            closed |= near
        elif p.sound in "aăou":
            width = max(3., (p.end-p.start)/2)
            weight = np.maximum(0, 1-abs(centers-midpoint)/width)
            col = int(p.sound in "ou")
            vowels[:, col] = np.maximum(vowels[:, col], weight)
    vowels[closed] = 0
    return closed, vowels


def shape_cost(lips, vowels):
    """Prefer a wider opening on a and a narrower opening on o/u.

    Dark cavity area and width are proxies. Avoid constant or low-contrast
    recordings. Never synthesize teeth or replace pixels with drawings.
    """
    h, w = lips.shape[1:]
    threshold = np.percentile(lips[0], 15) - 8
    cavity = lips < threshold
    area = cavity.mean((1, 2))
    span = (cavity.sum(1) >= max(2, h//8)).mean(1)
    if np.ptp(area) < .035 or w < 20:
        return np.zeros((len(vowels), len(lips)))
    opening = np.clip((area-area[0])/max(.04, np.percentile(area, 90)-area[0]), 0, 1)
    narrow = np.clip(1-abs(span-.35)*2.5, 0, 1) * np.minimum(1, opening*2)
    return 3 * (vowels @ np.stack([1-opening, 1-narrow]))
