"""Offline demo editing and subtitle search. Use only locally authorised media."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unicodedata

_TIMING = re.compile(r"^(\d{2}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}[,.]\d{3})")


def _terms(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    return set(re.findall(r"\w+", "".join(c for c in folded if not unicodedata.combining(c))))


def _millis(stamp):
    h, m, s, ms = map(int, re.split("[:,.]", stamp))
    if m > 59 or s > 59:
        raise ValueError("Invalid subtitle time")
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def moments(captions, query):
    """Match all query terms in a single SRT or full timestamp VTT cue."""
    words = _terms(query)
    if not words:
        raise ValueError("Supply at least one search term")
    for block in re.split(r"\n[ \t]*\n", captions.replace("\r\n", "\n")):
        lines = block.strip().splitlines()
        for i, line in enumerate(lines[:2]):
            timing = _TIMING.match(line)
            if timing:
                start, end = map(_millis, timing.groups())
                text = re.sub("<[^<>]*>", "", " ".join(lines[i+1:]))
                if start < end and words <= _terms(text):
                    yield {"start_ms": start, "end_ms": end, "text": text}
                break


def _video_info(src):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-select_streams", "v:0", "-show_entries", "stream=width,height,duration:stream_side_data=rotation",
        "-of", "json", str(src)
    ], capture_output=True, check=True, timeout=30, text=True)
    stream = json.loads(probe.stdout)["streams"][0]
    if any(d.get("rotation") for d in stream.get("side_data_list", [])):
        raise ValueError("Normalise rotation before defining pixel masks")
    return stream["width"], stream["height"], int(float(stream["duration"]) * 1000)


def render(source: Path, plan: dict, output: Path):
    """Write a new, silent preview. Rectangles refer to the unscaled source pixels."""
    if not source.is_file() or source.suffix.lower() not in (".mp4", ".mov"):
        raise ValueError("A local MP4 or MOV source is required")
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("Choose a new MP4 output")
    if not isinstance(plan, dict) or set(plan) != {"clips", "masks"}:
        raise ValueError("Explicit clips and masks arrays required")
    clips, masks = plan["clips"], plan["masks"]
    if not isinstance(clips, list) or not 1 <= len(clips) <= 24 or not isinstance(masks, list) or len(masks) > 24:
        raise ValueError("Expected 1–24 clips and up to 24 static masks")
    w, h, duration = _video_info(source.resolve())
    if not (0 < w <= 4096 and 0 < h <= 4096 and 0 < duration <= 1800000):
        raise ValueError("Source exceeds 4096 pixels per side or 30 minutes")
    filters = ["setpts=PTS-STARTPTS"]
    for box in masks:
        if not isinstance(box, list) or len(box) != 4 or any(type(n) is not int for n in box):
            raise ValueError("Expected [x, y, width, height] in pixels")
        x, y, width, height = box
        if min(x, y) < 0 or min(width, height) < 1 or x+width > w or y+height > h:
            raise ValueError("Mask outside frame")
        filters.append(f"drawbox=x={x}:y={y}:w={width}:h={height}:color=black:t=fill")
    filters.extend(["fps=30", "format=yuv420p", "pad=ceil(iw/2)*2:ceil(ih/2)*2"])
    total = 0
    for clip in clips:
        if not isinstance(clip, list) or len(clip) != 2 or any(type(n) is not int for n in clip):
            raise ValueError("Expected [start_ms, end_ms]")
        start, end = clip
        if not 0 <= start < end <= duration or end-start < 100:
            raise ValueError("Invalid or too short clip")
        total += end-start
    if total > 180000:
        raise ValueError("Preview limit is three minutes")

    # Seek separately to keep out-of-order cuts from queuing decoded frames in RAM.
    base = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-protocol_whitelist", "file"]
    clean = ["-map", "0:v:0", "-map_metadata", "-1", "-map_chapters", "-1", "-an", "-sn"]
    with TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp).resolve()
        path = folder / "preview.mp4"
        parts = []
        for i, (start, end) in enumerate(clips):
            part = folder / f"clip{i}.mp4"
            subprocess.run(base + ["-ss", f"{start/1000:.3f}", "-f", "mov", "-i", str(source.resolve()),
                                   "-t", f"{(end-start)/1000:.3f}", *clean, "-vf", ",".join(filters),
                                   "-c:v", "libx264", "-crf", "18", str(part)], check=True, timeout=300)
            parts.append(f"file '{part.name}'")
        manifest = folder / "cuts.txt"
        manifest.write_text("\n".join(parts) + "\n", encoding="ascii")
        subprocess.run(base + ["-f", "concat", "-safe", "1", "-i", str(manifest), *clean, "-c:v", "copy",
                               "-movflags", "+faststart", str(path)], check=True, timeout=60)
        if abs(_video_info(path)[2] - total) > 70 * len(clips):
            raise ValueError("Unexpected output duration")
        output.hardlink_to(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    search = sub.add_parser("find")
    search.add_argument("query")
    search.add_argument("files", nargs="+", type=Path)
    edit = sub.add_parser("render")
    for name in ("source", "plan", "output"):
        edit.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.action == "find":
        for path in args.files:
            for cue in moments(path.read_text(encoding="utf-8-sig"), args.query):
                print(json.dumps({"file": str(path), **cue}, ensure_ascii=False))
    else:
        render(args.source, json.loads(args.plan.read_text(encoding="utf-8")), args.output)


if __name__ == "__main__":
    main()
