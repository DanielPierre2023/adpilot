"""Experimental single-take motion prediction. No network or persistent weights."""
import numpy as np


def context(features):
    # Look ahead and behind by 100 ms. No wrap across take boundaries.
    x = np.pad(features[:, :12], ((3, 3), (0, 0)), mode="edge")
    return np.concatenate([x[i:i+len(features)] for i in (0, 2, 3, 4, 6)], axis=1)


def predict(source, target, labels):
    """Fit a small regularized temporal MLP on this take alone."""
    x, query = context(source), context(target)
    if len(x) < 15 or len(labels) != len(x) or not all(
        np.isfinite(a).all() for a in (x, query, labels)
    ):
        raise ValueError("Invalid training take")
    mean, scale = x.mean(0), np.maximum(x.std(0), .3)
    x, query = [(a-mean)/scale for a in (x, query)]
    rng = np.random.default_rng(42)
    hidden = rng.normal(0, .08, (x.shape[1], 32))
    output = rng.normal(0, .05, (32, labels.shape[1]))
    center = labels.mean(0)
    for _ in range(90):
        h = np.tanh(x @ hidden)
        error = (h @ output + center - labels) / len(x)
        hidden -= .12 * (x.T @ ((error @ output.T) * (1-h*h)) + .015*hidden)
        output -= .12 * (h.T @ error + .015*output)
    return np.clip(np.tanh(query @ hidden) @ output + center, 0, 1)


def penalty(source, target, patches, w):
    """Prefer units with predicted dark cavity area and visible teeth."""
    lips = patches[:, w-w//5:w+w//4, w-w//2:w+w//2, 1].astype(float)
    cavity = (lips < np.percentile(lips[0], 15)-8).mean((1, 2))
    teeth = (lips > np.percentile(lips[0], 98)+12).mean((1, 2))
    values = np.column_stack((cavity, teeth))
    span = np.percentile(values, 95, axis=0)-values[0]
    if span.max() < .04:
        raise ValueError("Insufficient visible articulation")
    labels = np.clip((values-values[0])/np.maximum(span, .07), 0, 1)
    expected = predict(source, target, labels)
    return ((expected[:, None]-labels)**2 @ np.array([14., 5.]))


def blend(frame, donor, x, y, w):
    """Edit a native pixel ROI only. Outside it the RGB image is untouched."""
    dest = frame[y-w:y+w, x-w:x+w]
    if dest.shape != (2*w, 2*w, 3) or donor.shape != dest.shape:
        raise ValueError("Mouth outside frame")
    yy, xx = np.mgrid[-w:w, -w:w] / w
    radius = np.hypot(xx/.78, (yy-.09)/.46)
    alpha = np.clip((1-radius)*3, 0, 1)[..., None]
    alpha = alpha**2 * (3 - 2*alpha)
    border = (radius >= .91) & (radius < 1.15)
    shift = np.clip(dest[border].mean(0)-donor[border].mean(0), -16, 16)
    dest[:] = np.clip(np.rint(dest*(1-alpha) + (donor+shift)*alpha), 0, 255)
