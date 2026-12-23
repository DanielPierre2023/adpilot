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


def select(source, target, patches, width):
    """Minimum-cost path through recorded mouth units. Frame zero is neutral."""
    a, _ = source
    b, energy = target
    if len(patches) != len(a) or not len(a) or not len(b):
        raise ValueError("Missing visual units")
    cost = ((b[:, None] - a) ** 2).sum(2) / 12
    w = width
    lips = patches[:, w-w//5:w+w//3, w-w//2:w+w//2, 1].astype(float)
    motion = np.mean(abs(lips - lips[:1]), axis=(1, 2))
    texture = np.mean(abs(np.diff(lips, axis=1)), axis=(1, 2))
    cost += np.maximum(0, 1 - texture / max(1, np.median(texture))) * 2
    cost += (energy[:, None] > .65) * np.maximum(0, 1 - motion / 12) * 2
    cost[energy < .10, 1:] += 1e4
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
    back = np.zeros(cost.shape, dtype=np.int32)
    for k in range(1, len(b)):
        scores = cost[k-1, :, None] + transition
        back[k] = scores.argmin(0)
        cost[k] += scores.min(0)
    path = [cost[-1].argmin()]
    for row in back[:0:-1]:
        path.append(row[path[-1]])
    return np.asarray(path[::-1])


def synthesize(frames, reference, narration, anchor):
    """Return RGB frames and donor indices, keeping body motion in temporal order."""
    n = round(len(narration) * FPS / RATE)
    if frames.ndim != 4 or frames.shape[-1] != 3 or frames.dtype != np.uint8 or len(frames) < 15:
        raise ValueError("Expected RGB motion footage")
    src = acoustics(reference, len(frames))
    dst = acoustics(narration, n)
    positions = track(frames, anchor)
    w = anchor.width
    patches = np.stack([f[y-w:y+w, x-w:x+w] for f, (x, y) in zip(frames, positions)])
    path = select(src, dst, patches, w)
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
