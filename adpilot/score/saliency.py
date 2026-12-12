"""Spectral-residual visual saliency (Hou & Zhang, CVPR 2007) in numpy.

``saliency_map(image)`` returns a float map (rows x cols, summing to 1) computed on a
small grey copy of the image (64 px wide): the log-amplitude spectrum minus its local
average is the "spectral residual"; transformed back with the original phase, squared
and blurred, it highlights what stands out. Cheap (~1 ms) and dependency-free.

Measures on the map (boxes are normalised ``(x, y, w, h)``):

* ``share(sal, box)``  — fraction of all attention inside the box;
* ``lift(sal, box)``   — share / area (1.0 = as much as an average region; >1 draws the eye);
* ``concentration(sal)`` — attention held by the top 10% of pixels (a clear focal point
  scores high, a busy or flat image low);
* ``peak(sal)``        — the normalised (x, y) of the most salient point.
"""
from __future__ import annotations

import numpy as np

_W = 64


def _box_blur(a: np.ndarray, k: int = 3) -> np.ndarray:
    pad = k // 2
    p = np.pad(a, pad, mode="edge")
    out = np.zeros_like(a)
    for dy in range(k):
        for dx in range(k):
            out += p[dy:dy + a.shape[0], dx:dx + a.shape[1]]
    return out / (k * k)


def _gauss(a: np.ndarray, sigma: float = 2.5) -> np.ndarray:
    r = max(1, int(round(sigma * 3)))
    x = np.arange(-r, r + 1, dtype=float)
    k = np.exp(-(x ** 2) / (2 * sigma ** 2))
    k /= k.sum()
    p = np.pad(a, ((0, 0), (r, r)), mode="edge")
    a = np.apply_along_axis(lambda row: np.convolve(row, k, mode="valid"), 1, p)
    p = np.pad(a, ((r, r), (0, 0)), mode="edge")
    return np.apply_along_axis(lambda col: np.convolve(col, k, mode="valid"), 0, p)


def saliency_map(image) -> np.ndarray:
    """``image``: a Pillow image. Returns an (h, 64) map that sums to 1."""
    from PIL import Image

    w, h = image.size
    hh = max(8, int(round(_W * h / max(1, w))))
    g = np.asarray(image.convert("L").resize((_W, hh), Image.BILINEAR), dtype=float) / 255.0
    f = np.fft.fft2(g)
    amp = np.log(np.abs(f) + 1e-8)
    phase = np.angle(f)
    residual = amp - _box_blur(amp, 3)
    sal = np.abs(np.fft.ifft2(np.exp(residual + 1j * phase))) ** 2
    sal = _gauss(sal, 2.5)
    total = float(sal.sum())
    if not np.isfinite(total) or total <= 0:
        return np.full(sal.shape, 1.0 / sal.size)
    return sal / total


def _cells(sal: np.ndarray, box) -> tuple[slice, slice]:
    x, y, w, h = box
    rows, cols = sal.shape
    c0, c1 = int(np.floor(max(0.0, x) * cols)), int(np.ceil(min(1.0, x + w) * cols))
    r0, r1 = int(np.floor(max(0.0, y) * rows)), int(np.ceil(min(1.0, y + h) * rows))
    return slice(r0, max(r0 + 1, r1)), slice(c0, max(c0 + 1, c1))


def share(sal: np.ndarray, box) -> float:
    rs, cs = _cells(sal, box)
    return float(sal[rs, cs].sum())


def lift(sal: np.ndarray, box) -> float:
    rs, cs = _cells(sal, box)
    n = sal[rs, cs].size
    return float(sal[rs, cs].sum() / (n / sal.size)) if n else 0.0


def concentration(sal: np.ndarray, top: float = 0.10) -> float:
    flat = np.sort(sal.ravel())[::-1]
    k = max(1, int(round(flat.size * top)))
    return float(flat[:k].sum())


def peak(sal: np.ndarray) -> tuple[float, float]:
    r, c = np.unravel_index(int(np.argmax(sal)), sal.shape)
    return (float((c + 0.5) / sal.shape[1]), float((r + 0.5) / sal.shape[0]))
