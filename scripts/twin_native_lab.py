"""Offline Romanian QA. Requires trusted 1080x1920 footage at 30 fps."""
from pathlib import Path
import os
import subprocess
import tempfile

import numpy as np

from adpilot.twin.local_sync import FPS, RATE, acoustics, select, track
from adpilot.twin.ro_motion import blend, penalty
from adpilot.twin.ro_phones import estimate, guidance
from scripts.twin_sync_lab import decode


def render(source, target, destination, anchor, source_span, target_span, text,
           progress=lambda stage, done, total: None, neural=True, ctc=None):
    """Target supplies only PCM. Work in a private directory and publish atomically."""
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(destination)
    size = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
        "-of", "csv=p=0", str(Path(source).resolve())], timeout=15).strip()
    if size != b"1080,1920,30/1":
        raise ValueError("Expected 1080x1920, 30 fps")
    start, count = source_span
    n = target_span[1]
    progress("tracking", 0, n)
    frames = decode(source, start, count, video=True)
    reference = decode(source, start, count)
    speech = decode(target, *target_span)
    positions = np.asarray(track(frames, anchor))
    w = anchor.width
    patches = np.stack([f[y-w:y+w, x-w:x+w] for f, (x, y) in zip(frames, positions)])
    del frames
    progress("alignment", 0, n)
    cues, vowels = guidance(estimate(speech, text, ctc=ctc), n)
    src, dst = acoustics(reference, count), acoustics(speech, n)
    learned = penalty(src[0], dst[0], patches, w) if neural else None
    path = select(src, dst, patches, w, closures=cues, vowels=vowels, learned=learned)
    xy = positions*2 - [0, 100]
    w *= 2
    if np.any((xy < w) | (xy > 1080-w)):
        raise ValueError("Mouth outside clean crop")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        rgb, pcm, output = (Path(tmp)/name for name in ("source.rgb", "speech.raw", "out.mp4"))
        pcm.write_bytes(speech.tobytes())
        ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
        subprocess.run(ff + ["-protocol_whitelist", "file", "-ss", str(start/FPS),
            "-i", str(Path(source).resolve()), "-an", "-frames:v", str(count),
            "-vf", "fps=30,crop=1080:1080:0:100", "-pix_fmt", "rgb24", "-f", "rawvideo",
            str(rgb)], timeout=90, check=True)
        native = np.memmap(rgb, np.uint8, "r", shape=(count, 1080, 1080, 3))
        cmd = ff + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1080",
            "-r", str(FPS), "-i", "-", "-f", "f32le", "-ar", str(RATE), "-ac", "1",
            "-i", str(pcm), "-c:v", "libx264", "-threads", "3", "-preset", "veryfast",
            "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(output)]
        timeline = np.rint(np.linspace(0, count-1, n)).astype(int)
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            try:
                for k, (body, unit) in enumerate(zip(timeline, path)):
                    frame = native[body].copy()
                    x, y = xy[unit]
                    blend(frame, native[unit, y-w:y+w, x-w:x+w], *xy[body], w)
                    encoder.stdin.write(frame)
                    if k % FPS == 0:
                        progress("encoding", k+1, n)
                encoder.stdin.close()
                if encoder.wait(timeout=90):
                    raise RuntimeError("Encoder failed")
            finally:
                if encoder.poll() is None:
                    encoder.kill()
        del native
        os.link(output, destination)
    progress("complete", n, n)
    return path.tolist()
