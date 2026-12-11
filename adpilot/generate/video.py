"""Template video ads.

Builds a short vertical (or any-format) video ad with zero generative-video API
cost: render 3 branded "scenes" as PNGs (hook -> value -> CTA), give each a slow
Ken-Burns zoom, and crossfade them together with ffmpeg into an MP4 (H.264,
yuv420p, silent audio track for platform compatibility).

AI-generated video spots go through ``adpilot/video`` (async render jobs over
``providers/video_router.py``); this module is the batteries-included template.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from ..models import AdCopy, BrandProfile, CreativeFormat
from .creative import CreativeRenderer, get_spec_size


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH — install ffmpeg to render template video.")
    return exe


def scenes_from_copy(brand: BrandProfile, copy: AdCopy) -> list[dict]:
    """Default 3-scene storyboard derived from a copy variant."""
    vps = brand.value_props or [brand.tagline or brand.description or brand.name]
    hook = copy.headline or (brand.tagline or brand.name)
    value = vps[1] if len(vps) > 1 else vps[0]
    return [
        {"kicker": (brand.tagline or "")[:32], "headline": hook, "subhead": None, "cta": ""},
        {"kicker": "", "headline": value, "subhead": (vps[0] if vps else None), "cta": ""},
        {"kicker": "", "headline": brand.name, "subhead": (brand.tagline or None), "cta": copy.cta},
    ]


def render_template_video(
    brand: BrandProfile,
    scenes: list[dict],
    out_path: str,
    fmt: CreativeFormat = CreativeFormat.story,
    renderer: Optional[CreativeRenderer] = None,
    seconds_per_scene: float = 2.6,
    fps: int = 30,
    fade: float = 0.6,
) -> str:
    ffmpeg = _ffmpeg()
    w, h = get_spec_size(brand, fmt)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="adpilot_vid_"))

    owns_renderer = renderer is None
    if owns_renderer:
        renderer = CreativeRenderer().__enter__()

    try:
        # 1) render each scene to a PNG
        pngs: list[Path] = []
        for i, sc in enumerate(scenes):
            p = tmp / f"scene_{i}.png"
            renderer.render(
                brand, fmt,
                headline=sc.get("headline", ""),
                subhead=sc.get("subhead"),
                cta=sc.get("cta") or brand.default_cta,
                out_path=str(p),
                kicker=sc.get("kicker"),
            )
            pngs.append(p)

        # 2) each PNG -> a clip with a gentle Ken-Burns zoom
        frames = int(seconds_per_scene * fps)
        clips: list[Path] = []
        for i, png in enumerate(pngs):
            clip = tmp / f"clip_{i}.mp4"
            zoom = (
                f"scale={int(w*1.25)}:{int(h*1.25)},"
                f"zoompan=z='min(zoom+0.0015,1.12)':d={frames}"
                f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps={fps},"
                f"format=yuv420p"
            )
            subprocess.run(
                [ffmpeg, "-y", "-loop", "1", "-i", str(png), "-t", f"{seconds_per_scene}",
                 "-r", str(fps), "-vf", zoom, "-c:v", "libx264", "-preset", "medium",
                 "-pix_fmt", "yuv420p", str(clip)],
                check=True, capture_output=True,
            )
            clips.append(clip)

        # 3) crossfade the clips into one, add a silent audio track
        if len(clips) == 1:
            video_only = clips[0]
        else:
            inputs: list[str] = []
            for c in clips:
                inputs += ["-i", str(c)]
            filt: list[str] = []
            prev = "0:v"
            for k in range(1, len(clips)):
                out = f"x{k}" if k < len(clips) - 1 else "vout"
                offset = k * (seconds_per_scene - fade)
                filt.append(
                    f"[{prev}][{k}:v]xfade=transition=fade:duration={fade}:offset={offset:.3f}[{out}]"
                )
                prev = out
            video_only = tmp / "video.mp4"
            subprocess.run(
                [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filt),
                 "-map", "[vout]", "-c:v", "libx264", "-preset", "medium",
                 "-pix_fmt", "yuv420p", str(video_only)],
                check=True, capture_output=True,
            )

        # 4) mux a silent stereo track (some platforms reject video without audio)
        subprocess.run(
            [ffmpeg, "-y", "-i", str(video_only), "-f", "lavfi",
             "-i", "anullsrc=r=44100:cl=stereo", "-c:v", "copy", "-c:a", "aac",
             "-shortest", out_path],
            check=True, capture_output=True,
        )
        return out_path
    except subprocess.CalledProcessError as e:  # surface ffmpeg's own message
        raise RuntimeError(f"ffmpeg failed: {e.stderr.decode('utf-8', 'ignore')[-800:]}") from e
    finally:
        if owns_renderer:
            renderer.__exit__(None, None, None)
        shutil.rmtree(tmp, ignore_errors=True)
