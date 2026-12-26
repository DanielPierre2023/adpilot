"""Install the private CPU runtime at build time only, with verified wheels and model files."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".venv" / "framing"
BASE = "https://storage.googleapis.com/mediapipe-models/"
# Google MediaPipe model cards (litert-community). Never follow a moving "latest" alias.
MODELS = {
    "pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task":
        "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
    "face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite":
        "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f",
    "object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite":
        "0720bf247bd76e6594ea28fa9c6f7c5242be774818997dbbeffc4da460c723bb",
    "image_classifier/efficientnet_lite0/int8/1/efficientnet_lite0.tflite":
        "bc2ffe19c1118de0c0c2a9088992da5589722656e0fba81421385300a4a34b16",
}


def install(dest: Path):
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir", "--no-deps",
                    "--only-binary=:all:", "--no-compile", "--require-hashes", "--target", str(dest),
                    "-r", str(ROOT / "scripts" / "framing.lock")], check=True)
    # This pinned wheel eagerly imports plotting and drawing helpers from the vision
    # package. Omit their re-exports in the private copy. Inference uses no OpenCV,
    # GUI, plotting or audio capture. Refuse to patch any other source revision.
    entry = dest / "mediapipe/tasks/python/vision/__init__.py"
    if hashlib.sha256(entry.read_bytes()).hexdigest() != "75bf16c20b70c39f4f7fa6b5702204c47a1036b5b7da310e914c7ad12e76c63b":
        raise RuntimeError("Review MediaPipe imports before updating")
    lines = entry.read_text().splitlines(keepends=True)
    entry.write_text("# Modified by AdPilot to omit the optional drawing exports.\n" +
                     "".join(line for line in lines if "drawing_" not in line))
    for relative, expected in MODELS.items():
        with urllib.request.urlopen(BASE + relative, timeout=60) as response:
            data = response.read(8_000_000)
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError(f"Unexpected model content for {relative}")
        (dest / Path(relative).name).write_bytes(data)
    license_path = dest / "mediapipe-0.10.32.dist-info/licenses/LICENSE"
    (dest / "LICENSE").write_bytes(license_path.read_bytes())
    (dest / "NOTICE").write_text(
        "Google MediaPipe Tasks and models, Apache License 2.0.\n"
        "The private Python namespace omits unused drawing exports. Models are unmodified.\n"
        + "".join(BASE + path + "\n" for path in MODELS))


if __name__ == "__main__":
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        raise SystemExit("Install into a clean build directory")
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as tmp:
        build = Path(tmp) / "runtime"
        install(build)
        build.rename(TARGET)
