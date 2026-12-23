"""Fitting a picture or a clip into an output frame of another aspect.

A reel is 9:16, a feed post 4:5 or 1:1, a YouTube spot 16:9. When the source does not
match the output, a cover crop throws away the sides or the top and bottom — the
headline baked into a creative, the product at the edge, the face at the top. The
professional cut is the *blur fill*: the whole source fitted inside the frame, over a
blurred, slightly darkened copy of itself that fills the rest. Both stills (Pillow,
before the push-in) and clips (ffmpeg, before the overlay) use it; a source that already
matches the output within the tolerance is cover-cropped as before (no blur bands).
"""
from __future__ import annotations

import io
from typing import Optional

TOLERANCE = 0.08          # relative aspect difference above which the blur fill is used


def mismatch(sw: int, sh: int, W: int, H: int) -> bool:
    """True when a ``sw x sh`` source does not fit a ``W x H`` frame without cropping
    more than the tolerance allows."""
    if sw <= 0 or sh <= 0 or W <= 0 or H <= 0:
        return False
    return abs((sw / sh) - (W / H)) / (W / H) > TOLERANCE


def fit_image(data: bytes, W: int, H: int, *, fmt: str = "JPEG") -> Optional[bytes]:
    """The picture inside a ``W x H`` frame: blur fill when the aspects differ, a cover
    crop otherwise. Returns encoded bytes (JPEG by default; PNG keeps alpha-less RGB),
    or None when the data is not a picture."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            sw, sh = im.size
            if mismatch(sw, sh, W, H):
                bg = ImageOps.fit(im, (W, H), method=Image.LANCZOS, centering=(0.5, 0.5))
                bg = bg.filter(ImageFilter.GaussianBlur(radius=max(6, min(W, H) // 45)))
                bg = ImageEnhance.Brightness(bg).enhance(0.82)
                bg = ImageEnhance.Color(bg).enhance(0.9)
                fg = im.copy()
                fg.thumbnail((W, H), Image.LANCZOS)
                bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
                out = bg
            else:
                out = ImageOps.fit(im, (W, H), method=Image.LANCZOS, centering=(0.5, 0.5))
            buf = io.BytesIO()
            if fmt.upper() == "PNG":
                out.save(buf, format="PNG", optimize=True)
            else:
                out.save(buf, format="JPEG", quality=92, subsampling=0)
            return buf.getvalue()
    except Exception:
        return None


def ffmpeg_fit(W: int, H: int, sw: int, sh: int, src: str = "0:v", out: str = "b", *, presenter: bool = False) -> str:
    """The filtergraph fragment that fits the ``src`` stream into ``W x H``: a blur fill
    when the aspects differ, a cover crop otherwise. Only numbers and our own labels
    reach the parser."""
    # Preserve facial detail on the foreground only. Blur the backdrop at
    # reduced resolution before enlarging it, avoiding a full-HD blur per frame.
    scale = ":flags=lanczos" if presenter else ""
    if mismatch(sw, sh, W, H):
        bw, bh = (max(32, W//4*2), max(32, H//4*2)) if presenter else (W, H)
        expand = f",scale={W}:{H}" if presenter else ""
        r = min(max(8, min(bw, bh) // 50), min(bw, bh)//4)
        return (f"[{src}]split=2[fitA][fitB];"
                f"[fitA]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
                f"boxblur=luma_radius={r}:luma_power=3:chroma_radius={max(4, r // 2)}:chroma_power=3,"
                f"eq=brightness=-0.07:saturation=0.9{expand}[fitBg];"
                f"[fitB]scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2{scale}[fitFg];"
                f"[fitBg][fitFg]overlay=({W}-w)/2:({H}-h)/2,setsar=1[{out}]")
    return f"[{src}]scale={W}:{H}:force_original_aspect_ratio=increase{scale},crop={W}:{H},setsar=1[{out}]"
