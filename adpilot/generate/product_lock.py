"""Product Lock: ads that show the brand's REAL product, not an invented one.

Two ways to put the product in a scene:

* ``composite`` (default): the product photo from the brand's site is cut out
  (provider background removal when a Recraft key is set, else a simple
  border-colour matte) and pasted, pixel for pixel, onto a generated scene that
  was asked to leave room for it, with a soft contact shadow. With no image
  provider at all the scene is a brand-colour studio gradient.
* ``edit``: an image-edit model (OpenAI images/edits, Gemini, fal Kontext) gets
  the product photo as a reference and renders the scene around it.

Every result gets a fidelity check: a perceptual hash (dHash) of the product and
its colours (mean RGB difference over the product's pixels) are searched for in
the final image. Edits that drifted too far are rejected and
the job falls back to ``composite``. The result also says, for ad-policy
disclosure, whether the scene or the product pixels are AI-generated.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Callable, Optional

from PIL import Image, ImageFilter, ImageOps

PASS_DISTANCE = 10        # of 64 bits: same product
REVIEW_DISTANCE = 18      # likely the same product, worth a human look
COLOR_PASS = 32           # mean RGB difference (0-255) over the product's pixels
COLOR_REVIEW = 56
WORK_SIDE = 384           # the fidelity search runs at this size (cost is size-independent)
MAX_SIDE = 2048


@dataclass
class LockResult:
    png: bytes
    mode: str
    provider: Optional[str]
    usd: float
    fidelity: dict
    cutout_method: str
    flags: list = field(default_factory=list)
    attempts: list = field(default_factory=list)

    @property
    def ai_generated(self) -> bool:
        """Whether a generative model made pixels of the final picture: an accepted
        image edit, or a generated scene behind the product. A brand-colour studio
        gradient is not AI (an edit rejected for drift that fell back to it neither)."""
        return self.mode == "edit" or "ai_generated_scene" in (self.flags or [])

    def meta(self) -> dict:
        return {"mode": self.mode, "provider": self.provider, "usd": round(self.usd, 4),
                "fidelity": self.fidelity, "cutout_method": self.cutout_method,
                "flags": self.flags, "attempts": self.attempts}


# --------------------------------------------------------------------------- #
# loading + cutout
# --------------------------------------------------------------------------- #
def load_product_image(source) -> Image.Image:
    """The product photo as RGBA (a URL is fetched through netguard)."""
    from ..netguard import open_image_bytes, safe_get

    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    else:
        r = safe_get(str(source), timeout=20, max_bytes=12_000_000)
        r.raise_for_status()
        data = r.content
    img = open_image_bytes(data, mode="RGBA")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return img


def _has_real_alpha(img: Image.Image) -> bool:
    a = img.getchannel("A")
    lo, hi = a.getextrema()
    if lo > 250:
        return False
    hist = a.histogram()
    transparent = sum(hist[:20])
    return transparent > 0.05 * img.width * img.height


def simple_matte(img: Image.Image, tolerance: int = 38) -> Image.Image:
    """Cut the product out of a plain studio background: pixels close to the
    border's median colour become transparent, with a feathered edge. Good
    enough for typical e-commerce packshots on white/grey."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    border = []
    px = rgb.load()
    step = max(1, min(w, h) // 64)
    for x in range(0, w, step):
        border += [px[x, 0], px[x, h - 1]]
    for y in range(0, h, step):
        border += [px[0, y], px[w - 1, y]]
    bg = tuple(sorted(c[i] for c in border)[len(border) // 2] for i in range(3))
    from PIL import ImageChops

    r_, g_, b_ = ImageChops.difference(rgb, Image.new("RGB", (w, h), bg)).split()
    diff = ImageChops.lighter(ImageChops.lighter(r_, g_), b_).point(lambda d: 255 if d > tolerance else 0)
    mask = diff.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1.2))
    out = img.copy()
    out.putalpha(mask)
    return out


def cutout(img: Image.Image, *, remover: Optional[Callable[[bytes], bytes]] = None) -> tuple[Image.Image, str]:
    """(RGBA cut-out cropped to the product, method)."""
    if _has_real_alpha(img):
        out, method = img, "source_alpha"
    else:
        out, method = None, ""
        if remover is not None:
            try:
                buf = io.BytesIO()
                img.save(buf, "PNG")
                from ..netguard import open_image_bytes

                out = open_image_bytes(remover(buf.getvalue()), mode="RGBA")
                method = "provider"
            except Exception:
                out = None
        if out is None:
            small = img.copy()
            small.thumbnail((768, 768))
            out, method = simple_matte(small), "simple_matte"
    bbox = out.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    if bbox:
        out = out.crop(bbox)
    return out, method


def default_remover() -> Optional[Callable[[bytes], bytes]]:
    from ..providers import router as R

    key = R._key("recraft")
    if not key:
        return None
    return R.RecraftAdapter(key).remove_background


# --------------------------------------------------------------------------- #
# fidelity
# --------------------------------------------------------------------------- #
def dhash(img: Image.Image, size: int = 8) -> int:
    g = ImageOps.grayscale(img.convert("RGB")).resize((size + 1, size), Image.LANCZOS)
    px = list(g.tobytes())
    bits = 0
    for row in range(size):
        for col in range(size):
            left, right = px[row * (size + 1) + col], px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def _flatten(img: Image.Image, bg=(255, 255, 255)) -> Image.Image:
    base = Image.new("RGB", img.size, bg)
    base.paste(img, mask=img.getchannel("A") if img.mode == "RGBA" else None)
    return base


def _crop_box(img: Image.Image) -> Optional[tuple]:
    """Bounding box of the product inside its own frame (alpha), if any."""
    if img.mode == "RGBA":
        return img.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    return None


def _window_distance(window: Image.Image, product: Image.Image) -> int:
    """Hamming distance between the window and the window with the product
    pasted over it: 0 when the window already shows this exact product, high
    when it shows something else. Comparing against the window itself makes the
    check independent of the scene's background."""
    prod = product.resize(window.size, Image.LANCZOS)
    composed = window.copy()
    composed.paste(prod.convert("RGB"), (0, 0), prod.getchannel("A") if prod.mode == "RGBA" else None)
    return bin(dhash(window) ^ dhash(composed)).count("1")


def _color_delta(window: Image.Image, product: Image.Image) -> float:
    """Mean absolute RGB difference (0-255) between the window and the product
    over the product's opaque pixels. dHash only sees luminance structure, so a
    recoloured product, or a plain product against a flat area, needs this."""
    side = 32
    w = window.convert("RGB").resize((side, side), Image.BILINEAR)
    p = product.convert("RGBA").resize((side, side), Image.BILINEAR)
    mask = p.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    if not mask.getbbox():
        return 255.0
    from PIL import ImageChops, ImageStat

    diff = ImageChops.difference(w, p.convert("RGB"))
    return round(sum(ImageStat.Stat(diff, mask=mask).mean) / 3.0, 2)


def _verdict(distance: int, color: float) -> str:
    if distance <= PASS_DISTANCE and color <= COLOR_PASS:
        return "pass"
    if distance <= REVIEW_DISTANCE and color <= COLOR_REVIEW:
        return "review"
    return "reject"


def find_product(scene: Image.Image, product: Image.Image, *,
                 scales=(0.3, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0), steps: int = 7,
                 box: Optional[tuple] = None) -> dict:
    """How faithfully ``scene`` shows ``product``: over a coarse multi-scale grid
    refined around the best hit (or at ``box`` when the placement is known), the
    window with the smallest combined score of structure (see _window_distance)
    and colour (see _color_delta). The search runs on downscaled copies so its
    cost does not grow with the image size. Returns {distance, color_delta,
    box, verdict}; ``box`` is in the scene's own pixels."""
    rgb = scene.convert("RGB")
    f = min(1.0, WORK_SIDE / max(rgb.size))
    if f < 1.0:
        rgb = rgb.resize((max(1, int(rgb.width * f)), max(1, int(rgb.height * f))), Image.BILINEAR)
    prod = product.copy()
    prod.thumbnail((WORK_SIDE, WORK_SIDE))
    sw, sh = rgb.size
    ar = prod.width / max(1, prod.height)

    def at(b):
        win = rgb.crop(b)
        d = _window_distance(win, prod)
        c = _color_delta(win, prod)
        return (d + c / 6.0, d, c)

    if box:
        bx = tuple(int(round(v * f)) for v in box)
        bx = (max(0, bx[0]), max(0, bx[1]), min(sw, max(bx[0] + 1, bx[2])), min(sh, max(bx[1] + 1, bx[3])))
        best = (at(bx), bx)
    else:
        best = ((1e9, 65, 255.0), None)
        for s in scales:
            h = int(sh * s)
            w = int(h * ar)
            if w > sw:
                w, h = sw, int(sw / ar)
            if w < 16 or h < 16:
                continue
            for iy in range(steps):
                y = int((sh - h) * iy / max(1, steps - 1))
                for ix in range(steps):
                    x = int((sw - w) * ix / max(1, steps - 1))
                    sc = at((x, y, x + w, y + h))
                    if sc[0] < best[0][0]:
                        best = (sc, (x, y, x + w, y + h))
        if best[1]:
            x0, y0, x1, y1 = best[1]
            for _ in range(2):                       # local refinement
                w, h = x1 - x0, y1 - y0
                stp = max(2, min(w, h) // 12)
                for dx in (-stp, 0, stp):
                    for dy in (-stp, 0, stp):
                        for ds in (0.94, 1.0, 1.06):
                            nw, nh = int(w * ds), int(h * ds)
                            nx, ny = x0 + dx - (nw - w) // 2, y0 + dy - (nh - h) // 2
                            if nx < 0 or ny < 0 or nx + nw > sw or ny + nh > sh or nw < 16:
                                continue
                            sc = at((nx, ny, nx + nw, ny + nh))
                            if sc[0] < best[0][0]:
                                best = (sc, (nx, ny, nx + nw, ny + nh))
                x0, y0, x1, y1 = best[1]
    (_, d, c), b = best
    out_box = tuple(int(round(v / f)) for v in b) if b else None
    if box:
        out_box = tuple(box)
    return {"distance": d, "color_delta": c, "box": out_box, "verdict": _verdict(d, c)}


# --------------------------------------------------------------------------- #
# compositing
# --------------------------------------------------------------------------- #
def studio_background(width: int, height: int, primary: str = "#e8eef2", accent: str = "#ffffff") -> Image.Image:
    def rgb(h):
        h = (h or "#ffffff").lstrip("#")
        h = (h * 2) if len(h) == 3 else h
        try:
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return (240, 240, 240)

    top, bottom = rgb(accent), rgb(primary)
    grad = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255
        grad.putpixel((0, y), tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    return grad.resize((width, height), Image.BICUBIC)


def composite(scene: Image.Image, product: Image.Image, *, height_frac: float = 0.55,
              center_y: float = 0.62) -> tuple[Image.Image, tuple]:
    """Paste the cut-out (unchanged pixels, only scaled) onto the scene with a
    soft contact shadow. Returns (image, box)."""
    scene = scene.convert("RGBA")
    sw, sh = scene.size
    ph = int(sh * height_frac)
    pw = int(ph * product.width / max(1, product.height))
    if pw > sw * 0.8:
        pw = int(sw * 0.8)
        ph = int(pw * product.height / max(1, product.width))
    prod = product.resize((max(1, pw), max(1, ph)), Image.LANCZOS)
    x = (sw - pw) // 2
    y = max(0, min(sh - ph, int(sh * center_y - ph / 2)))
    shadow = Image.new("RGBA", scene.size, (0, 0, 0, 0))
    ell = Image.new("L", (max(1, int(pw * 0.9)), max(1, int(ph * 0.08))), 0)
    from PIL import ImageDraw

    ImageDraw.Draw(ell).ellipse((0, 0, ell.width - 1, ell.height - 1), fill=110)
    ell = ell.filter(ImageFilter.GaussianBlur(max(2, ph // 40)))
    shadow.paste((0, 0, 0, 255), (x + int(pw * 0.05), y + ph - ell.height // 2), ell)
    out = Image.alpha_composite(scene, shadow)
    out.alpha_composite(prod, (x, y))
    return out.convert("RGB"), (x, y, x + pw, y + ph)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


SCENE_SUFFIX = (" Leave a clear, uncluttered area in the centre of the lower half for a product "
                "to be placed afterwards. Do not show any product, packaging, text, logo or watermark.")
EDIT_PREFIX = ("Place the product from the reference image into the scene described below. Keep the "
               "product EXACTLY as it is: same shape, proportions, colours, label, text and logo; do "
               "not redraw, restyle or crop it. Scene: ")


def lock(product, scene_prompt: str, *, width: int = 1024, height: int = 1280, mode: str = "composite",
         quality: str = "medium", brand_colors: tuple = ("#e8eef2", "#ffffff"),
         run: Optional[Callable] = None, remover: Optional[Callable] = None,
         use_ai_scene: bool = True, provider_cutout: bool = True) -> LockResult:
    """Build one product-locked image. ``product`` is a URL or bytes. ``run`` is
    the image router's ``run`` (injectable for tests). ``provider_cutout=False``
    keeps background removal local (the simple matte), so no paid provider is
    called; callers use it when no paid work was reserved."""
    from ..providers import router as R

    run = run or R.run
    src = load_product_image(product)
    if remover is None and provider_cutout:
        remover = default_remover()
    cut, method = cutout(src, remover=remover)
    flags: list[str] = []
    attempts: list = []
    usd = 0.0

    if mode == "edit":
        ref = _png(_flatten(cut))
        try:
            res = run("edit", EDIT_PREFIX + scene_prompt, width, height, quality=quality, reference=ref)
            attempts += res.attempts
            usd += res.usd
            if res.image:
                from ..netguard import open_image_bytes

                out = open_image_bytes(res.image, mode="RGB")
                fid = find_product(out, cut)
                if fid["verdict"] != "reject":
                    flags += ["ai_generated_scene", "ai_rendered_product"]
                    if fid["verdict"] == "review":
                        flags.append("product_fidelity_review")
                    return LockResult(_png(out), "edit", res.provider, usd, fid, method, flags, attempts)
                flags.append("edit_rejected_product_drift")
        except R.NoImageProvider:
            flags.append("no_edit_provider")
        mode = "composite"

    scene = None
    provider = None
    if use_ai_scene:
        try:
            res = run("photoreal", scene_prompt + SCENE_SUFFIX, width, height, quality=quality)
            attempts += res.attempts
            usd += res.usd
            if res.image:
                from ..netguard import open_image_bytes

                scene = open_image_bytes(res.image, mode="RGB").resize((width, height), Image.LANCZOS)
                provider = res.provider
                flags.append("ai_generated_scene")
        except R.NoImageProvider:
            flags.append("no_image_provider")
    if scene is None:
        scene = studio_background(width, height, *brand_colors)
        flags.append("studio_background")
    out, box = composite(scene, cut)
    fid = find_product(out, cut, box=box)
    flags.append("original_product_pixels")
    if method == "simple_matte":
        flags.append("simple_cutout_check_edges")
    return LockResult(_png(out), "composite", provider, usd, {**fid, "placed_box": box}, method, flags, attempts)
