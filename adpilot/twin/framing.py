"""Private, per-image movement selection. Never perform inference in a listing or cost estimate."""
import json
import logging
from pathlib import Path
import subprocess
import sys
import threading

VERSION = 1
MODES = ("close", "wide", "desk", "cafe", "podcast", "default")
_MAX_BYTES = 16_000_000
_RUNTIME = Path(__file__).resolve().parents[2] / ".venv" / "framing"
_WORKER = Path(__file__).with_name("_framing_worker.py")
_SLOTS = threading.BoundedSemaphore(1)
_log = logging.getLogger(__name__)


def available() -> bool:
    return sys.platform.startswith("linux") and (_RUNTIME / "pose_landmarker_lite.task").is_file()


def _run(data, *args):
    if not available() or not _SLOTS.acquire(timeout=3):
        return None
    try:
        # A fresh process prevents cross-request state and isolates native decoders.
        # No account context, service credentials, inherited sockets or temporary image files.
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(_WORKER), *args], input=data, timeout=12,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
            env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "LANG": "C.UTF-8"},
        )
        return proc.stdout
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        _log.warning("Framing worker unavailable (%s)", type(exc).__name__)
    finally:
        _SLOTS.release()
    return None


def healthy() -> bool:
    """Deploy probe. The isolated child checks all four models and denies network access."""
    return bool(_run(b"", "--check"))


def analyze(data: bytes) -> dict | None:
    """Return coarse observations. None means unavailable, distinct from an ambiguous photo."""
    if not data or len(data) > _MAX_BYTES:
        return None
    try:
        result = json.loads(_run(data) or b"null")
    except ValueError:
        return None
    if isinstance(result, dict) and result.get("mode") in MODES:
        return result
    return None


def profile(image_id: str, data: bytes) -> dict | None:
    """Persist only the movement enum and its binding. Discard boxes, landmarks and labels."""
    result = analyze(data)
    if not result or not image_id:
        return None
    return {"version": VERSION, "imageId": image_id, "mode": result["mode"]}


def current(record, image_id):
    return (bool(image_id) and isinstance(record, dict) and record.get("version") == VERSION
            and record.get("imageId") == image_id and record.get("mode") in MODES)


def attach(target, aid, image_id, pixels=None):
    """Call only for ready, consented references or authorized appearances before saving."""
    from .. import gallery
    from ..video import pipeline
    target.pop("framing", None)
    if not aid or not image_id:
        return
    try:
        if not pipeline._owned(image_id, aid):
            return
        stored = profile(image_id, pixels if pixels is not None else gallery.load_image(image_id))
        if stored:
            target["framing"] = stored
    except Exception as exc:
        # A missing model must never roll back a successful consent, import or paid look.
        _log.warning("Skipping framing on attachment (%s)", type(exc).__name__)


def after_save(aid, tid, image_id, look_id=None):
    """A job must never write an old twin snapshot back after running inference.
    Commit the normal receipt first, then conditionally patch only the eligible photo.
    """
    from ..video import pipeline
    target = {}
    attach(target, aid, image_id)
    if "framing" in target:
        try:
            pipeline._store().set_twin_framing(aid, tid, look_id, target["framing"])
        except Exception as exc:
            _log.warning("Framing update deferred (%s)", type(exc).__name__)


def pin(scene, twin, image_id, image):
    """Resolve once at submission after authorization, including pre-existing uploads.
    Only the server creates render metadata. Never change the basis of an old paid clip.
    """
    render = scene["render"]
    if scene.get("direction", "default") != "default":
        return
    if scene.get("lookId"):
        source = next((look for look in twin.get("looks", []) if look.get("imageId") == image_id
                       and look.get("status", "ready") == "ready"), None)
        if image_id != scene["lookId"] or not source:
            return
    else:
        if image_id != twin.get("portraitId"):
            return
        source = twin
    record = source.get("framing")
    if not current(record, image_id):
        record = profile(image_id, image)
    if current(record, image_id):
        render["framing"] = {"version": VERSION, "imageId": image_id, "mode": record["mode"]}


def presenter_hint(result):
    from .direction import DIRECTIONS
    return DIRECTIONS.get((result or {}).get("mode"), "")
