"""Compose approved subtitles and optional stock narration over existing video only."""
from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path

from PIL import Image

from . import assemble, captions
from .localize import fit

SIZES = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (720, 720), "4:5": (720, 900)}
RATE = 24000


def ff(args, data=None, timeout=30):
    cmd = [assemble.ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args]
    try:
        return subprocess.run(cmd, input=data, capture_output=True, check=True, timeout=timeout).stdout
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        raise ValueError("Media could not be decoded or rendered within the limit") from None


def pcm(data, speed=1.0):
    # Only the speech service's bytes are accepted. No playlists or external sources.
    speech = ff(["-protocol_whitelist", "pipe", "-i", "pipe:0", "-map", "0:a:0", "-vn",
                 "-ac", "1", "-ar", str(RATE), "-af", f"atempo={speed:.6f}" if speed != 1 else "anull",
                 "-t", "91", "-f", "s16le", "pipe:1"], data)
    if not speech or len(speech) >= 90 * RATE * 2:
        raise ValueError("Speech must be shorter than 90 seconds per line")
    return speech


def measure(data):
    return round(len(pcm(data)) * 500 / RATE)


def narration(path, cues, audio, start, stop):
    if len(cues) != len(audio):
        raise ValueError("Every line needs a take")
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        for i, (cue, data) in enumerate(zip(cues, audio)):
            following = cues[i+1].start if i+1 < len(cues) else stop
            gap = following - cue.end
            raw = pcm(data)
            speed = fit(len(raw)*500/RATE, cue.end-cue.start, gap)
            adjusted = pcm(data, speed) if speed != 1 else raw
            room = cue.end - cue.start + min(250, max(0, gap-120))
            if len(adjusted) > room * RATE // 1000 * 2:
                # Account for the audio filter's frame rounding without dropping speech.
                speed = min(1.10, speed * len(adjusted)*500 / RATE / room + .005)
                adjusted = pcm(data, speed)
                if len(adjusted) > room * RATE // 1000 * 2:
                    raise ValueError(f"Shorten spoken line {i+1}")
            position = (cue.start-start)*RATE//1000
            w.writeframesraw(bytes((position-w.tell())*2))
            w.writeframesraw(adjusted)
        w.writeframesraw(bytes(((stop-start)*RATE//1000-w.tell())*2))


def compose(video, cues, language, aspect, start, stop, audio=None):
    """Fit the entire picture inside the frame. Only generated file paths enter concat."""
    if aspect not in SIZES or not 0 < stop-start <= 180000 or len(cues) > 100:
        raise ValueError("Choose at most 180 seconds and 100 lines per MP4")
    if not cues or cues[0].start < start or cues[-1].end > stop:
        raise ValueError("Check the selected range")
    width, height = SIZES[aspect]
    total = (stop-start)/1000
    with tempfile.TemporaryDirectory(prefix="localize-") as tmp:
        wd = Path(tmp)
        src, out = wd/"source.mp4", wd/"result.mp4"
        src.write_bytes(video)
        lines = [dict(start=(c.start-start)/1000, end=(c.end-start)/1000, text=c.text) for c in cues]
        style = {"style": "box", "language": language}
        segs, frames, _ = captions.plan(lines, style, width, height, aspect=aspect,
                                       headline=False, body_end=total, workdir=tmp)
        if " ".join(w for seg in segs for w in seg.words) != " ".join(c.text for c in cues):
            raise ValueError("Split dense subtitles before rendering")
        blank, lst = wd/"blank.png", wd/"timeline.txt"
        Image.new("RGBA", (width, height)).save(blank)
        captions.write_overlay_list(segs, frames, str(blank), total, str(lst), fps=30)
        args = ["-protocol_whitelist", "file", "-f", "mov", "-ss", str(start/1000),
                "-threads", "2", "-i", str(src), "-f", "concat", "-safe", "0", "-i", str(lst)]
        if audio is not None:
            narration(wd/"dub.wav", cues, audio, start, stop)
            args += ["-i", str(wd/"dub.wav")]
        graph = (f"[0:v:0]setpts=PTS-STARTPTS,fps=30,scale={width}:{height}:"
                 f"force_original_aspect_ratio=decrease:force_divisible_by=2,"
                 f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1[base];"
                 "[base][1:v]overlay=eof_action=pass:format=auto,format=yuv420p[v]")
        ff([*args, "-filter_complex_threads", "2", "-filter_complex", graph, "-map", "[v]",
            "-map", "2:a:0" if audio is not None else "0:a:0?", "-map_metadata", "-1",
            "-map_chapters", "-1", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
            "-crf", "21", "-c:a", "aac", "-movflags", "+faststart", "-t", str(total), str(out)],
           timeout=150)
        if abs(assemble.probe_duration(str(out))-total) > .12 or out.stat().st_size > 64*1024*1024:
            raise ValueError("Output exceeds the source duration or file limit")
        return out.read_bytes()
