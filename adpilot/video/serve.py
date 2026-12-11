"""Serve stored MP4s with HTTP Range support (iOS Safari needs byte ranges to play
``<video>``), a strong ETag, conditional requests and chunked streaming.

Durable (Convex) videos are fetched once into a bounded local cache
(``<ADPILOT_DATA_DIR>/video_cache``, LRU by mtime, ``ADPILOT_VIDEO_CACHE_MB``,
default 2048) so seeking does not re-download the whole file per request; local
gallery files are streamed in place. Only the id-derived path is ever opened.
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from typing import Optional

CHUNK = 256 * 1024
_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
_lock = threading.Lock()


def _cache_dir() -> Path:
    p = Path(os.environ.get("ADPILOT_DATA_DIR", "data")) / "video_cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _cache_limit() -> int:
    try:
        return max(64, int(os.environ.get("ADPILOT_VIDEO_CACHE_MB", "2048"))) * 1024 * 1024
    except ValueError:
        return 2048 * 1024 * 1024


def _trim_cache(keep: Path) -> None:
    files = sorted((f for f in _cache_dir().glob("*.mp4") if f.is_file()), key=lambda f: f.stat().st_mtime)
    total = sum(f.stat().st_size for f in files)
    for f in files:
        if total <= _cache_limit():
            break
        if f == keep:
            continue
        try:
            total -= f.stat().st_size
            f.unlink()
        except OSError:
            pass


def local_path(video_id: str) -> Optional[Path]:
    """A local file holding the video's bytes (gallery file or cache), or None."""
    from .. import gallery

    vid = gallery.clean_id(video_id)
    if not vid:
        return None
    disk = gallery._dir() / f"{vid}.mp4"
    if disk.is_file():
        return disk
    cached = _cache_dir() / f"{vid}.mp4"
    if cached.is_file():
        try:
            os.utime(cached)
        except OSError:
            pass
        return cached
    data = gallery.load_durable(vid)
    if data is None:
        return None
    with _lock:
        tmp = cached.with_suffix(".part")
        tmp.write_bytes(data)
        os.replace(tmp, cached)
        _trim_cache(cached)
    return cached


def parse_range(header: Optional[str], size: int):
    """(start, end) inclusive for a single satisfiable range; None for no/ignored
    range (serve 200); "unsatisfiable" for 416."""
    if not header:
        return None
    h = header.strip()
    if "," in h:                     # multi-range: serve the whole file (allowed by RFC 9110)
        return None
    m = _RANGE_RE.match(h)
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    if a == "" and b == "":
        return None
    if a == "":                      # suffix: last N bytes
        n = int(b)
        if n == 0:
            return "unsatisfiable"
        return max(0, size - n), size - 1
    start = int(a)
    end = int(b) if b else size - 1
    if start >= size or end < start:
        return "unsatisfiable"
    return start, min(end, size - 1)


def _iter(path: Path, start: int, length: int):
    with open(path, "rb") as f:
        f.seek(start)
        left = length
        while left > 0:
            chunk = f.read(min(CHUNK, left))
            if not chunk:
                break
            left -= len(chunk)
            yield chunk


def response(request, video_id: str, *, cache_control: str = "private, max-age=86400"):
    """The Starlette response for ``video_id`` honouring Range / If-None-Match / If-Range."""
    from fastapi import HTTPException
    from fastapi.responses import Response, StreamingResponse

    path = local_path(video_id)
    if path is None:
        raise HTTPException(404, "video not found")
    size = path.stat().st_size
    etag = f'"{Path(path).stem[:40]}-{size}"'
    base = {"Accept-Ranges": "bytes", "ETag": etag, "Cache-Control": cache_control,
            "X-Content-Type-Options": "nosniff"}
    headers = request.headers if request is not None else {}
    inm = headers.get("if-none-match")
    if inm and etag in [x.strip() for x in inm.split(",")]:
        return Response(status_code=304, headers=base)
    rng = parse_range(headers.get("range"), size)
    if_range = headers.get("if-range")
    if rng is not None and if_range and if_range.strip() != etag:
        rng = None
    if rng == "unsatisfiable":
        return Response(status_code=416, headers={**base, "Content-Range": f"bytes */{size}"})
    if request is not None and request.method == "HEAD":
        return Response(status_code=200, media_type="video/mp4", headers={**base, "Content-Length": str(size)})
    if rng is None:
        return StreamingResponse(_iter(path, 0, size), media_type="video/mp4",
                                 headers={**base, "Content-Length": str(size)})
    start, end = rng
    length = end - start + 1
    return StreamingResponse(_iter(path, start, length), status_code=206, media_type="video/mp4",
                             headers={**base, "Content-Length": str(length),
                                      "Content-Range": f"bytes {start}-{end}/{size}"})
