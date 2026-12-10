"""AI video providers (optional).

Two ways to make video ads:

1. ``template`` (default) — AdPilot renders 3 branded "scenes" as images and
   stitches them into an MP4 with ffmpeg (motion + transitions). Zero API cost,
   runs anywhere ffmpeg is installed. Implemented in ``generate.video``.

2. A generative model — Seedance / Veo / Kling / Runway, usually reached through
   an aggregator such as Replicate or fal. Set ``ADPILOT_VIDEO_PROVIDER=replicate``
   and ``REPLICATE_API_TOKEN`` + ``ADPILOT_VIDEO_MODEL``. The call shape is real;
   the specific model slug/version is yours to choose.

This module only exposes the *generative* providers. The template path lives in
``generate.video`` because it depends on the rendered creatives.
"""
from __future__ import annotations

import os
import time
from typing import Optional, Protocol

from ..config import Settings, get_settings


class VideoProvider(Protocol):
    name: str

    def generate(self, prompt: str, seconds: int, width: int, height: int, out_path: str) -> Optional[str]: ...


class TemplateVideoProvider:
    """Marker provider — actual rendering handled by generate.video."""
    name = "template"

    def generate(self, prompt, seconds, width, height, out_path):  # pragma: no cover
        raise NotImplementedError(
            "Template video is produced by generate.video.render_template_video(), "
            "which needs the rendered creatives, not this provider."
        )


class ReplicateVideoProvider:
    """Generic Replicate prediction poller for a text-to-video model."""
    name = "replicate"

    def __init__(self, settings: Settings):
        self.token = os.environ.get("REPLICATE_API_TOKEN", "")
        self.model = os.environ.get("ADPILOT_VIDEO_MODEL", "")
        if not self.token:
            raise RuntimeError("REPLICATE_API_TOKEN is not set")
        if not self.model:
            raise RuntimeError("ADPILOT_VIDEO_MODEL is not set (e.g. 'owner/model:version')")

    def generate(self, prompt: str, seconds: int, width: int, height: int, out_path: str) -> Optional[str]:
        import requests

        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        create = requests.post(
            "https://api.replicate.com/v1/predictions",
            headers=headers,
            json={
                "version": self.model.split(":")[-1],
                "input": {
                    "prompt": prompt,
                    "duration": seconds,
                    "aspect_ratio": f"{width}:{height}",
                },
            },
            timeout=60,
        )
        create.raise_for_status()
        pred = create.json()
        get_url = pred["urls"]["get"]
        for _ in range(120):  # poll up to ~4 min
            time.sleep(2)
            poll = requests.get(get_url, headers=headers, timeout=30).json()
            if poll["status"] == "succeeded":
                out = poll["output"]
                video_url = out[-1] if isinstance(out, list) else out
                from ..netguard import safe_get  # SSRF-guard the asset URL from the API response

                data = safe_get(video_url, timeout=120).content
                with open(out_path, "wb") as f:
                    f.write(data)
                return out_path
            if poll["status"] in ("failed", "canceled"):
                raise RuntimeError(f"video generation {poll['status']}: {poll.get('error')}")
        raise TimeoutError("video generation timed out")


def get_video_provider(settings: Optional[Settings] = None) -> VideoProvider:
    settings = settings or get_settings()
    provider = (settings.video_provider or "template").lower()
    if provider in ("", "template", "ffmpeg"):
        return TemplateVideoProvider()
    if provider == "replicate":
        return ReplicateVideoProvider(settings)
    raise ValueError(f"Unknown video provider: {provider!r}")
