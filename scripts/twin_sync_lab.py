"""Offline developer benchmark for trusted, local test media only."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from adpilot.twin.local_sync import Anchor, FPS, MAX_FRAMES, RATE, romanian_closures, synthesize


def decode(path, start, count, video=False):
    if not Path(path).is_file() or start < 0 or not 15 <= count <= MAX_FRAMES:
        raise ValueError("Invalid input or duration")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file",
           "-ss", str(start / FPS), "-i", str(Path(path).resolve()), "-t", str(count / FPS)]
    if video:
        cmd += ["-an", "-vf", "fps=30,scale=540:960", "-pix_fmt", "rgb24", "-f", "rawvideo"]
    else:
        cmd += ["-vn", "-ar", str(RATE), "-ac", "1", "-f", "f32le"]
    raw = subprocess.run(cmd + ["-"], capture_output=True, timeout=60, check=True).stdout
    if video:
        return np.frombuffer(raw, np.uint8).reshape(count, 960, 540, 3)
    samples = np.frombuffer(raw, "<f4")
    if abs(len(samples) - round(count * RATE / FPS)) > 2:
        raise ValueError("Short audio")
    return samples


def render(source, target, destination, anchor, source_span, target_span, *, romanian_text=None, phones=False):
    frames = decode(source, *source_span, video=True)
    reference = decode(source, *source_span)
    speech = decode(target, *target_span)
    vowels = None
    trace = []
    if phones:
        from adpilot.twin.ro_phones import estimate, guidance
        timings = estimate(speech, romanian_text)
        cues, vowels = guidance(timings, target_span[1])
        trace = [vars(p) for p in timings]
    else:
        cues = romanian_closures(speech, romanian_text) if romanian_text is not None else None
    output, path = synthesize(frames, reference, speech, anchor, closures=cues, vowels=vowels)
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "speech.f32"
        audio.write_bytes(speech.tobytes())
        # Crop the old caption band out of the reference. Never transfer its text.
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", "540x960", "-r", str(FPS), "-i", "-", "-f", "f32le", "-ar", str(RATE),
               "-ac", "1", "-i", str(audio), "-vf", "crop=540:540:0:50",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "15", "-c:a", "aac",
               "-movflags", "+faststart", "-f", "mp4", str(Path(destination).resolve())]
        subprocess.run(cmd, input=output.tobytes(), check=True, timeout=90)
    return {"phones": trace, "frames": len(path), "distinct_units": len(set(path)), "donor_frames": path.tolist(),
            "closure_frames": np.flatnonzero(cues).tolist() if cues is not None else []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "target", "destination"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--mouth", type=int, nargs=3, required=True, metavar=("X", "Y", "WIDTH"))
    for name in ("source", "target"):
        parser.add_argument("--" + name + "-span", nargs=2, type=int, required=True, metavar=("START", "COUNT"))
    parser.add_argument("--romanian-text", help="Exact spoken transcript of the target span")
    parser.add_argument("--phones", action="store_true", help="Experimental Romanian phone alignment")
    args = parser.parse_args()
    print(json.dumps(render(args.source, args.target, args.destination, Anchor(*args.mouth),
                            args.source_span, args.target_span, romanian_text=args.romanian_text, phones=args.phones)))


if __name__ == "__main__":
    main()
