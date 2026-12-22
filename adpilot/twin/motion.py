"""Opt-in video-to-video adapter. Never fall back to animating a portrait."""
import math
import os
import subprocess
import tempfile
from pathlib import Path

from .. import gallery
from ..video.assemble import ffmpeg_exe, probe_duration


def enabled():
    return os.getenv("ADPILOT_TWIN_MOTION") == "1"


def source(twin, scene):
    look = scene.get("lookId")
    if look:
        return next((x.get("motionId") for x in twin.get("looks", []) if x.get("imageId") == look), None)


def prepare(aid, mid):
    if not enabled() or not mid or gallery.owner_of(mid) != aid:
        raise ValueError("Motion reference unavailable.")
    data = gallery.load_video(mid)
    if not data or len(data) > 32*1024*1024 or data[4:8] != b"ftyp":
        raise ValueError("Choose an MP4 up to 32 MB.")
    with tempfile.TemporaryDirectory() as d:
        clip, clean, poster = [Path(d)/name for name in ("in.mp4", "motion.mp4", "frame.png")]
        clip.write_bytes(data)
        try:
            cmd = [ffmpeg_exe(), "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                   "-f", "mov", "-i", str(clip), "-map", "0:v:0", "-an", "-map_metadata", "-1",
                   "-t", "30", "-vf", "scale=1280:1280:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=25",
                   "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", str(clean)]
            subprocess.run(cmd, check=True, timeout=90, capture_output=True)
            if not 2 <= probe_duration(str(clean)) <= 30.1:
                raise ValueError("Use a clip of at least two seconds.")
            subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-i", str(clean),
                            "-frames:v", "1", str(poster)], check=True, timeout=20, capture_output=True)
            return clean.read_bytes(), poster.read_bytes()
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Cannot decode this movie.") from exc


def cost(seconds):
    return math.ceil(seconds) * .105


def submit(provider, aid, mid, audio, key):
    if not enabled() or gallery.owner_of(mid) != aid:
        raise ValueError("Motion reference unavailable.")
    video = gallery.load_video(mid)
    if not video:
        raise ValueError("Missing video.")
    return submit_bytes(provider, video, audio, key)


def submit_bytes(provider, video, audio, key):
    payload = {"video": provider._upload(video, "video/mp4", key, "presenter"),
               "audio": provider._upload(audio, "audio/mpeg", key, "speech"), "sync_mode": "loop"}
    return provider._submit_json("sync/lipsync-2-pro", payload, key)
