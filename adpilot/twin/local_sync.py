"""Experimental, offline audio-driven mouth synthesis from consented motion clips.

Input is one continuous frontal take at 30 Hz, starting with closed lips.
No network, weights, shared identity cache or automatic provider retries.
"""
from dataclasses import dataclass

import numpy as np

FPS = 30
RATE = 16000
MAX_FRAMES = 300


@dataclass(frozen=True)
class Anchor:
    x: int
    y: int
    width: int  # distance between lip corners


def acoustics(pcm, n):
    """Spectral shape, voicing energy and temporal context at frame centers."""
    if not 1 <= n <= MAX_FRAMES or pcm.ndim != 1 or not np.isfinite(pcm).all():
        raise ValueError("Invalid waveform or frame count")
    if abs(len(pcm) - n * RATE / FPS) > RATE / FPS:
        raise ValueError("Audio and video duration mismatch")
    centers = np.rint((np.arange(n) + .5) * RATE / FPS).astype(int)
    block = np.pad(pcm.astype(float), 900)[centers[:, None] + np.arange(500, 1300)]
    rms = np.sqrt(np.mean(block ** 2, axis=1))
    peak = np.percentile(rms, 95)
    if peak < .001:
        raise ValueError("Insufficient speech")
    energy = np.clip(1 + np.log10(np.maximum(rms / peak, .01)) / 2, 0, 1)
    spectrum = abs(np.fft.rfft(block * np.hanning(800), axis=1)) ** 2
    edges = [3, 12, 20, 32, 46, 65, 87, 115, 150, 210, 300, 400]
    power = np.stack([spectrum[:, a:b].sum(1) for a, b in zip(edges, edges[1:])], axis=1)
    shape = np.log(1 + 1000 * power / np.maximum(power.sum(1, keepdims=True), 1e-8))
    features = np.column_stack((shape * energy[:, None], 6 * energy))
    padded = np.pad(features, ((1, 1), (0, 0)), mode="edge")
    return np.hstack((features, .45 * padded[:-2], .45 * padded[2:])), energy


def track(frames, anchor):
    """Follow the nose above the lips by coarse-to-fine normalized correlation."""
    x, y, w = anchor.x, anchor.y, anchor.width
    h, width = frames.shape[1:3]
    if not 20 <= w <= 160 or not w <= x < width-w or not 2*w <= y < h-w:
        raise ValueError("Bad mouth anchor")
    yy, xx = np.mgrid[-w:-w//5:2, -w:w+1:2]
    base = frames[0, y+yy, x+xx, 1].astype(float)
    base -= base.mean()
    base /= max(np.linalg.norm(base), 1)
    positions = []
    for frame in frames:
        for step in (3, 1):
            dy, dx = np.mgrid[-3:4, -3:4] * step
            ys, xs = y + dy.ravel(), x + dx.ravel()
            valid = (ys >= w) & (ys < h-w) & (xs >= w) & (xs < width-w)
            ys, xs = ys[valid], xs[valid]
            sample = frame[ys[:, None, None]+yy, xs[:, None, None]+xx, 1].astype(float)
            sample -= sample.mean(axis=(1, 2), keepdims=True)
            score = (sample * base).sum((1, 2)) / np.maximum(np.linalg.norm(sample, axis=(1, 2)), 1)
            best = score.argmax()
            x, y = xs[best], ys[best]
        if score[best] < .45:
            raise ValueError("Lost facial tracking")
        positions.append((x, y))
    return positions


def _fine_contact(pcm, start, end, stop, lower):
    """Recover a single supported stop missed by video-rate analysis.

    Work on 10 ms windows so a release does not obscure the preceding valley.
    Limit the search to this word and the latter half of its predecessor.
    """
    hop = RATE // 100
    blocks = pcm[:len(pcm)//hop*hop].reshape(-1, hop).astype(float)
    levels = blocks.std(axis=1)
    peak = max(.001, np.percentile(levels, 95))
    levels /= peak
    candidates = []
    center = round(start * 100)
    radius = 20 if stop == "p" else 10
    lo = max(6, center-radius, round(lower * 100)+4)
    hi = min(len(levels)-3, center+radius+1, round(end * 100)-2)
    for k in range(lo, hi):
        valley = levels[k-4:k]
        if levels[k] < .50 or min(levels[k+1:k+3]) < .40:
            continue
        if stop == "p":
            if max(levels[k-6:k-1]) > .10 or valley[-1] > .18:
                continue
        else:
            if max(valley) > .45 or min(valley) < .04 or levels[k] < 2*max(valley):
                continue
            # A voiced /b/ can hold substantial low-frequency energy.
            samples = blocks[k-4:k].ravel()
            spectrum = abs(np.fft.rfft(samples * np.hanning(len(samples))))**2
            if spectrum[2:16].sum() < .80 * spectrum.sum():
                continue
        candidates.append(k)
    if len(candidates) != 1:
        return None
    return round(candidates[0] * FPS / 100)


def romanian_closures(pcm, text):
    """Estimate word-initial bilabial contact from a matching Romanian script."""
    from .timing import align

    n = round(len(pcm) * FPS / RATE)
    if not 1 <= n <= MAX_FRAMES or pcm.ndim != 1 or not np.isfinite(pcm).all():
        raise ValueError("Invalid narration")
    if not isinstance(text, str) or not text.strip() or len(text) > 2048:
        raise ValueError("Expected a short Romanian transcript")
    block = RATE // 50
    levels = [round(float(np.max(abs(pcm[k:k+block]))) * 32767)
              for k in range(0, len(pcm), block)]
    words = align(text, levels, language="ro")
    mask = np.zeros(n, dtype=bool)
    if not words:
        return mask
    # Match the 20 ms word estimates to the video clock without cumulative rounding.
    frames = np.array_split(pcm, n)
    rms = np.array([np.sqrt(np.mean(f.astype(float)**2)) for f in frames])
    peak = max(.001, np.percentile(rms, 95))
    for index, word in enumerate(words):
        first = word.text.casefold().lstrip('„“"«(')[:1]
        if first not in {"m", "p", "b"} or word.end - word.start < .10:
            continue
        start = round(word.start * FPS)
        end = min(n, round(word.end * FPS))
        if first == "m":
            # A voiced nasal can be loud. Require low-frequency dominance close
            # to the estimated onset, followed by a more open sound.
            candidates = []
            for k in range(max(0, start-2), min(start+3, end-2)):
                frame = frames[k]
                power = abs(np.fft.rfft(frame * np.hanning(len(frame))))**2
                ratio = power[2:13].sum() / max(power.sum(), 1e-10)
                if ratio > .78 and .04*peak < rms[k] < .85*peak and max(rms[k+1:end]) > 1.15*rms[k]:
                    candidates.append((abs(k-start), rms[k], k))
            if candidates:
                k = min(candidates)[2]
                mask[max(0, k-1):k+1] = True
        else:
            # Search for a brief low-energy interval followed by a release.
            releases = [k for k in range(max(2, start-2), min(start+5, end))
                        if rms[k-1] < .14*peak and rms[k] > max(.15*peak, 2*rms[k-1])]
            if not releases and first == "b":
                # Voiced closure may retain energy. Only allow a softer valley
                # with two low frames, a strong release and a narrow time window.
                releases = [k for k in range(max(2, start-2), min(start+3, end))
                            if max(rms[k-2:k]) < .20*peak and rms[k] > .65*peak]
            if releases:
                k = min(releases, key=lambda x: abs(x-start))
                mask[k-2:k] = True
            elif index:
                previous = words[index-1]
                lower = (previous.start + previous.end) / 2
                k = _fine_contact(pcm, word.start, word.end, first, lower)
                if k is not None and k >= 2 and not mask[max(0, k-4):k].any():
                    mask[k-2:k] = True
    return mask


def _release(energy, closures):
    """Allow a brief decay after speech instead of snapping shut in a gap."""
    quiet = energy < .10
    release = np.zeros(len(energy))
    for k in np.flatnonzero(quiet & ~np.r_[True, quiet[:-1]]):
        if energy[max(0, k-4):k].max() < .55:
            continue
        # A breath between words can relax. A trailing pause or codec click
        # must not leave the mouth hanging open at the end of a take.
        following = energy[k:k+30]
        if np.count_nonzero(following > .55) < 3:
            continue
        for j in range(k, min(k+10, len(energy))):
            if not quiet[j] or closures[j]:
                break
            release[j] = (k+10-j)/10
    # End a take at rest when there is a clear trailing pause.
    if len(energy) >= 3 and quiet[-3:].all():
        release[-1] = 0
    return release


def select(source, target, patches, width, *, closures=None, vowels=None, learned=None):
    """Minimum-cost path through recorded mouth units. Frame zero is neutral."""
    a, _ = source
    b, energy = target
    if len(patches) != len(a) or not len(a) or not len(b):
        raise ValueError("Missing visual units")
    cost = ((b[:, None] - a) ** 2).sum(2) / 12
    if learned is not None:
        if learned.shape != cost.shape or not np.isfinite(learned).all():
            raise ValueError("Invalid learned costs")
        cost += learned
    w = width
    lips = patches[:, w-w//5:w+w//3, w-w//2:w+w//2, 1].astype(float)
    motion = np.mean(abs(lips - lips[:1]), axis=(1, 2))
    texture = np.mean(abs(np.diff(lips, axis=1)), axis=(1, 2))
    cost += np.maximum(0, 1 - texture / max(1, np.median(texture))) * 2
    cost += (energy[:, None] > .65) * np.maximum(0, 1 - motion / 12) * 2
    guided = vowels is not None and closures is not None
    quiet = energy < .10
    relax = np.zeros(len(b), dtype=bool)
    if vowels is not None:
        from .ro_phones import shape_cost
        if vowels.shape != (len(b), 2) or not np.isfinite(vowels).all() or np.any((vowels < 0) | (vowels > 1)):
            raise ValueError("Invalid vowel guidance")
        cost += shape_cost(lips, vowels)
    if closures is not None:
        if closures.shape != energy.shape or closures.dtype != np.bool_:
            raise ValueError("Expected one boolean closure cue per target frame")
        if guided:
            # Discourage a closed pose during loud speech. Supported consonants
            # override this penalty below, including voiced m and b.
            area = (lips < np.percentile(lips[0], 15)-8).mean((1, 2))
            span = np.percentile(area, 90)-area[0]
            if span > .04:
                aperture = np.clip((area-area[0])/span, 0, 1)
                strength = np.clip((energy-.55)/.4, 0, 1)
                cost += 4 * strength[:, None] * np.maximum(0, 1-3*aperture)

            release = _release(energy, closures)
            relax = release > 0
            quiet = quiet & ~relax
            # Keep each relaxed pose close to the previous mouth movement.
            # Keep source speech acoustics out of the silent interval.
            if span > .04:
                cost[relax] = 6 * abs(aperture - .68*release[relax, None])
            else:
                cost[relax] = 2 * abs(motion/32 - .65*release[relax, None])
        # Restrict contact to units close to neutral. Encourage adjacent frames to
        # approach it gradually without blending teeth across frames.
        neutral = motion <= 6
        cost[closures] = np.where(neutral, motion / 6, np.inf)
        near = np.pad(closures, 1)
        if guided:
            cost[near[:-2]] += np.minimum(motion / 32, 1)
        else:
            cost[near[:-2] | near[2:]] += 2.5 * np.minimum(motion / 32, 1)
    cost[quiet, 1:] += 1e4
    desc = lips[:, ::3, ::3].reshape(len(a), -1) / 35
    gram = desc @ desc.T / desc.shape[1]
    d = gram.diagonal()
    jump = np.maximum(0, d[:, None] + d - 2*gram)
    i = np.arange(len(a))
    step = i[None, :] - i[:, None]
    # Favor short stretches of natural movement over isolated acoustic matches.
    # Advancing two frames permits faster speech without penalizing it as a cut.
    continuity = np.select([step == 1, step == 2, step == 0], [0., .45, .8], default=3.0)
    transition = .85 * np.minimum(jump, 5) + continuity
    if closures is not None and closures.any():
        # Penalize discontinuities between mouth shapes even when both donors
        # are good acoustic matches. Keep normal recorded transitions cheaper.
        transition += .55 * (step == 0)  # discourage frozen vowels
        transition += 2.5 * (abs(step) > 2) + .95 * np.minimum(jump, 4)
        if vowels is not None:
            transition += 2.0 * (abs(step) > 2) + .4 * (step == 0)
    if guided:
        # Prefer changes in small steps and avoid cuts between unlike poses.
        transition += 1.15 * np.maximum(jump - .45, 0)
        # Limit large aperture changes even when the lip crop is small.
        if span > .04:
            delta = abs(aperture[:, None] - aperture)
            transition += 5 * np.maximum(delta-.45, 0)**2
    back = np.zeros(cost.shape, dtype=np.int32)
    for k in range(1, len(b)):
        scores = cost[k-1, :, None] + transition
        if relax[k]:
            scores += jump + (abs(step) > 1)
            scores[i, i] = cost[k-1] + .55
        back[k] = scores.argmin(0)
        cost[k] += scores.min(0)
    path = [cost[-1].argmin()]
    for row in back[:0:-1]:
        path.append(row[path[-1]])
    return np.asarray(path[::-1])


def synthesize(frames, reference, narration, anchor, *, closures=None, vowels=None):
    """Return RGB frames and donor indices, keeping body motion in temporal order."""
    n = round(len(narration) * FPS / RATE)
    if frames.ndim != 4 or frames.shape[-1] != 3 or frames.dtype != np.uint8 or len(frames) < 15:
        raise ValueError("Expected RGB motion footage")
    src = acoustics(reference, len(frames))
    dst = acoustics(narration, n)
    positions = track(frames, anchor)
    w = anchor.width
    patches = np.stack([f[y-w:y+w, x-w:x+w] for f, (x, y) in zip(frames, positions)])
    path = select(src, dst, patches, w, closures=closures, vowels=vowels)
    yy, xx = np.mgrid[-w:w, -w:w] / w
    radius = np.sqrt((xx/.78)**2 + ((yy-.09)/.46)**2)
    alpha = np.clip((1-radius)*3, 0, 1)[..., None]
    alpha = alpha**2 * (3 - 2*alpha)
    border = (radius >= .91) & (radius < 1.15)
    timeline = np.rint(np.linspace(0, len(frames)-1, n)).astype(int)
    out = frames[timeline].copy()
    for frame, body, unit in zip(out, timeline, path):
        x, y = positions[body]
        dest = frame[y-w:y+w, x-w:x+w]
        donor = patches[unit]
        shift = np.clip(dest[border].mean(0)-donor[border].mean(0), -16, 16)
        dest[:] = np.clip(np.rint(dest*(1-alpha) + (donor+shift)*alpha), 0, 255)
    return out, path
