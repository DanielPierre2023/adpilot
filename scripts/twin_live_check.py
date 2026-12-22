"""One private QA render. Run after revision verification, never on a generic push."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

from adpilot.providers.video_router import WaveSpeedProvider
from adpilot.twin import motion, quality
from adpilot.video.assemble import ffmpeg_exe, probe_duration
from adpilot.video.fetch import fetch_media


def authorized(env):
    sha = env.get("GITHUB_SHA", "")
    return (env.get("GITHUB_REPOSITORY") == "DanielPierre2023/adpilot"
            and env.get("GITHUB_REF") == "refs/heads/feature/enterprise-twin-studio-v2"
            and len(sha) == 40 and env.get("STAGING_SHA") == "qa-" + sha
            and env.get("GITHUB_RUN_ID", "").isdigit() and env.get("GITHUB_RUN_ATTEMPT", "").isdigit()
            and env.get("APPROVED_TEST") == ":".join([sha, env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]])
            and bool(env.get("QA_VIDEO") and env.get("STAGING_WAVESPEED_API_KEY")))


def run(directory):
    if not authorized(os.environ):
        raise ValueError("No matching authorization")
    base = Path(directory)
    source, video, audio, output = [base/name for name in ("in.mp4", "motion.mp4", "master.mp3", "out.mp4")]
    source.write_bytes(fetch_media(os.environ["QA_VIDEO"], max_bytes=32*1024*1024, deadline=60))
    cmd = [ffmpeg_exe(), "-nostdin", "-v", "error", "-protocol_whitelist", "file",
           "-f", "mov", "-i", str(source), "-map_metadata", "-1", "-t", "5.60"]
    subprocess.run(cmd+["-map","0:v:0","-an","-c:v","libx264","-pix_fmt","yuv420p","-r","25",str(video)],
                   check=True, capture_output=True, timeout=60)
    subprocess.run(cmd+["-map","0:a:0","-vn","-ac","1","-ar","24000","-c:a","libmp3lame",str(audio)],
                   check=True, capture_output=True, timeout=30)
    length = probe_duration(str(audio))
    if not 5 <= length <= 5.85 or not 5 <= probe_duration(str(video)) <= 5.85 or motion.cost(length) > .631:
        raise ValueError("Unexpected sample duration")
    quality.verify_motion(str(video), str(audio), 5, 0)
    if quality._levels(str(audio)).max() < 60:
        raise ValueError("Silent reference")
    key = os.environ["STAGING_WAVESPEED_API_KEY"]
    provider = WaveSpeedProvider()
    job = motion.submit_bytes(provider, video.read_bytes(), audio.read_bytes(), key)
    # No retries of POST, even on provider timeout. Only poll the existing job.
    for _ in range(40):
        result = provider.poll(job, key)
        if result.state == "done":
            output.write_bytes(fetch_media(result.url, max_bytes=48*1024*1024, deadline=60))
            from scripts.twin_visual import analyze
            metrics = analyze(str(output), str(audio))
            print("Visual screening", metrics, flush=True)
            quality.verify_motion(str(output), str(audio), 5, 0)
            if (metrics["artifacts"] or metrics["confidence"] < .9 or abs(metrics["offset_ms"]) > 40
                    or abs(metrics["drift_ms"]) > 40):
                raise ValueError("Visual review required")
            return
        if result.state != "pending":
            raise ValueError("Provider failure")
        time.sleep(6)
    raise TimeoutError


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory() as work:
            run(work)
    except Exception as exc:
        raise SystemExit("Live review incomplete. No automatic retry. " + type(exc).__name__) from None
