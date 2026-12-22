"""Offline screening for one frontal speaker. Mouth aperture is a timing proxy,
not a phoneme classifier. No images, landmarks or audio are persisted.
Run from an isolated Python environment with mediapipe 0.10.21 and imageio-ffmpeg.
"""
import json
import subprocess
import sys

import numpy as np


def lag(a, v):
    scores = {}
    for shift in range(-10, 11):
        x, y = a[10:-10], v[10+shift:len(v)-10+shift]
        if len(x) < 20 or x.std() < .001 or y.std() < .001:
            return 0, 0.
        scores[shift] = float(np.corrcoef(x, y)[0, 1])
    best = max(scores, key=scores.get)
    second = max(s for k, s in scores.items() if abs(k-best) >= 3)
    # A repeatable, separated peak is required. This is a screening score,
    # never a probability or a substitute for human evaluation.
    return best*40, max(0., min(1., scores[best] / .75, (scores[best]-second)/.10))


def measure(audio, mouth):
    n = min(len(audio), len(mouth))
    v = np.asarray(mouth[:n], dtype=float)
    a = np.log1p(np.asarray(audio[:n], dtype=float))
    good = np.isfinite(v)
    bad = {"artifacts": True, "confidence": 0., "offset_ms": 0, "drift_ms": 0}
    if n < 100 or good.mean() < .97 or not np.isfinite(a).all() or a.std() < .05:
        return bad
    v = np.interp(np.arange(n), np.flatnonzero(good), v[good])
    if np.ptp(v) < .035 or np.max(np.abs(np.diff(v))) > .55:
        return bad
    delay, score = lag(a, v)
    width = min(n, max(60, n//3))
    windows = [lag(a[i:i+width], v[i:i+width]) for i in (0, (n-width)//2, n-width)]
    offsets = [delay] + [o for o, _ in windows]
    return {"offset_ms": delay, "confidence": min(score, *(s for _, s in windows)),
            "drift_ms": max(offsets)-min(offsets), "artifacts": False}


def analyze(video, narration):
    import imageio_ffmpeg
    import mediapipe as mp

    binary = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [binary, "-nostdin", "-v", "error", "-protocol_whitelist", "file", "-i"]
    pcm = subprocess.run(cmd + [narration, "-vn", "-t", "121", "-ar", "8000", "-ac", "1",
                                "-f", "s16le", "-"], check=True, timeout=30, capture_output=True).stdout
    samples = np.frombuffer(pcm, "<i2").astype(float)
    if len(samples) > 120*8000:
        raise ValueError("Split scenes longer than two minutes.")
    audio = np.sqrt(np.mean(samples[:len(samples)//320*320].reshape(-1, 320)**2, axis=1))
    inputs = cmd + [video, "-an", "-t", "121", "-vf",
                    "fps=25,scale=384:384:force_original_aspect_ratio=decrease,pad=384:384:(ow-iw)/2:(oh-ih)/2",
                    "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    mouth = []
    with mp.solutions.face_mesh.FaceMesh(max_num_faces=2, min_detection_confidence=.65,
                                        min_tracking_confidence=.65) as mesh:
        with subprocess.Popen(inputs, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as reader:
            try:
                while True:
                    frame = reader.stdout.read(384*384*3)
                    if not frame:
                        break
                    faces = mesh.process(np.frombuffer(frame, np.uint8).reshape(384,384,3)).multi_face_landmarks
                    if not faces:
                        mouth.append(float("nan"))
                        continue
                    if len(faces) != 1:
                        raise ValueError("Multiple presenters")
                    pts = faces[0].landmark
                    def distance(i, j):
                        return np.hypot(pts[i].x-pts[j].x, pts[i].y-pts[j].y)
                    width = distance(61, 291)
                    mouth.append(distance(13, 14)/width if width > .045 else float("nan"))
                if reader.wait(timeout=5):
                    raise ValueError("Cannot decode video")
            finally:
                if reader.poll() is None:
                    reader.kill()
    return measure(audio, mouth)


if __name__ == "__main__":
    print(json.dumps(analyze(*sys.argv[1:]), allow_nan=False))
