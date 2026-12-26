"""Local, same-take contact repair for Romanian InfiniteTalk Fast footage."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import logging
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

import numpy as np

from ..video.assemble import ffmpeg_exe, probe_dims
from . import basic_contacts, framing

_log = logging.getLogger(__name__)
_MAX_BYTES = 256 << 20


class _NoReference(Exception):
    """No clean closed lip frame in this take."""


def _texture(a, x, y):
    """Catmull-Rom interpolation keeps a thin, closed seam from blurring open."""
    def basis(value):
        i = np.floor(value).astype(int)
        t = value-i
        return i, (-.5*t*(1-t)**2, 1-2.5*t*t+1.5*t**3,
                   .5*t+2*t*t-1.5*t**3, -.5*t*t*(1-t))
    i, wx = basis(x)
    j, wy = basis(y)
    return sum(u*v*a[(j+dy).clip(0, a.shape[0]-1), (i+dx).clip(0, a.shape[1]-1)]
               for dx, u in enumerate(wx, -1) for dy, v in enumerate(wy, -1))



def _sample(a, x, y):
    x = x.clip(0, a.shape[1]-1.001)
    y = y.clip(0, a.shape[0]-1.001)
    i, j = x.astype(int), y.astype(int)
    dx, dy = x-i, y-j
    return ((1-dy)*((1-dx)*a[j, i] + dx*a[j, i+1]) +
            dy*((1-dx)*a[j+1, i] + dx*a[j+1, i+1]))


@dataclass
class Lip:
    center: np.ndarray
    axis: np.ndarray
    nose: np.ndarray
    width: float
    depth: float
    gap: float
    opening: float


def _seam(line):
    # Estimate the width of the central lip shadow relative to inter-eye distance.
    # A thin closed seam and a dark open mouth can have the same minimum luma.
    y = np.arange(-11, 12)
    levels = np.linspace(line[:2].mean(), line[-2:].mean(), len(y))
    shade = levels-line
    shade[:2] = shade[-2:] = 0
    peak = shade.argmax()
    weights = np.maximum(0., shade-.5*shade[peak])
    weights[abs(y-y[peak]) > 5] = 0
    if weights.sum() < 5:
        return None
    cy = y @ weights / weights.sum()
    return cy, 3.25*np.sqrt((y-cy)**2 @ weights / weights.sum()), np.ptp(line)


def _locate(luma, points):
    p = np.asarray(points, dtype=float)
    if (p.shape != (4, 2) or not np.isfinite(p).all() or
            (p < 0).any() or (p >= luma.shape[::-1]).any()):
        return None
    delta = p[1] - p[0]
    width = np.linalg.norm(delta)
    if not 26 <= width <= min(135, min(luma.shape)*.4) or delta[0] < .90*width:
        return None
    u, v = delta / width
    axis = np.array([[u, v], [-v, u]])
    nose, pos = (p[2:]-p[:2].mean(0)) @ axis.T / width
    if (abs(pos[0]) > .28 or not .72 < pos[1] < 1.4 or abs(nose[0]) > .3 or
            not .25 < nose[1] < .82 or not .18 < pos[1]-nose[1] < .84 or
            (np.minimum(p[3], luma.shape[::-1]-p[3]) < width*.66).any()):
        return None
    y, x = np.mgrid[-11:12,-10:11] * (width/50)
    grid = _sample(luma, p[3,0]+x*u-y*v, p[3,1]+x*v+y*u)
    results = [_seam(np.median(grid[:, a:b],axis=1)) for a,b in [(0,6),(4,17),(15,21)]]
    if None in results:
        return None
    left, middle, right = results
    offset = .25 * (left[0]+2*middle[0]+right[0])
    if abs(offset) > 6.5 or abs(left[0]-right[0]) > 5.5 or abs(offset-middle[0]) > 2.5:
        return None
    center = p[3] + offset * width/50 * axis[1]
    for scale in (1, 2):
        xy = np.rint(center/scale)
        radius = np.ceil(.57*width/scale)
        if (xy < radius).any() or (xy + radius >= np.array(luma.shape[::-1])//scale).any():
            return None
    line = np.median(grid[:,4:17],axis=1)
    peak = line.argmin()
    opening = np.percentile(line,85) - line[max(0, peak-2):peak+3].mean()
    return Lip(center,axis,nose,width,middle[2],middle[1],opening)


def _track(frames, h):
    w = frames[0].shape[1]
    result = []
    step = min(64, 16_000_000 // (w*h))
    for k in range(0, len(frames), step):
        part = frames[k:k+step]
        raw = b"".join(f[:h].tobytes() for f in part)
        pts = json.loads(framing._run(raw, "--lip-points", str(w), str(h), str(len(part))) or b"null")
        if not isinstance(pts, list) or len(pts) != len(part):
            raise ValueError("Unavailable landmarks")
        result.extend(_locate(f[:h], p) for f,p in zip(part,pts))
    return result


def _donor(lip):
    return lip and 48 <= lip.depth and 1 <= lip.gap <= 2.45 and lip.opening < .71*lip.depth


def _compatible(ref, current):
    return (current and .82 < current.width/ref.width < 1.21 and current.depth >= 40.
            and current.axis[0] @ ref.axis[0] > .958
            and np.linalg.norm(current.center-ref.center) < 1.5*ref.width
            and np.abs(current.nose - ref.nose).max() < .18)


def _planes(frame, h):
    w = frame.shape[1]
    return (frame[:h], *frame[h:].reshape(2, h//2, w//2))


def _restore(frame, at, donor, ref, h, weight):
    # Register a closed lip texture from this same take. The skin ring outside
    # the lip determines the local exposure adjustment. Do not copy the chin,
    # nose or outer expression, or change the timing of the head or body.
    for i, (dst, src) in enumerate(zip(_planes(frame,h), _planes(donor,h))):
        scale = 2 if i else 1
        radius = int(np.ceil(.57*at.width / scale))
        x, y = np.round(at.center/scale).astype(int)
        patch = dst[y-radius:y+radius+1, x-radius:x+radius+1]
        b,a = np.mgrid[-radius:radius+1, -radius:radius+1]
        dx = ((x+a)*scale+(scale-1)*.5-at.center[0])/at.width
        dy = ((y+b)*scale+(scale-1)*.5-at.center[1])/at.width
        u,v = at.axis[0]
        across,down = dx*u+dy*v, dy*u-dx*v
        dist = np.sqrt((across/.452)**2+(down/.204)**2)
        alpha = np.clip((1.-dist)/.48,0,1)
        alpha = weight * alpha**2 * (3.-2*alpha)
        u,v = ref.axis[0]
        sx = ref.center[0] + (across*u-down*v)*ref.width
        sy = ref.center[1] + (across*v+down*u)*ref.width
        other = _texture(src,(sx-(scale-1)*.5)/scale,(sy-(scale-1)*.5)/scale)
        ring = (dist>.82)&(dist<1.10)
        delta = np.median((patch-other)[ring])
        if abs(delta) > (42 if not i else 22):
            raise ValueError("Incompatible lighting")
        limit = 28 if not i else 12
        diff = other + np.clip(delta, -limit, limit) - patch
        patch[:] = np.rint(patch + diff*alpha).clip(0,255)


def _weights(cue, trim):
    # Native Fast frames have 40 ms spacing. Ease into the seal and release
    # before the following vowel. The soundtrack and word timeline never move.
    a,b = cue.start + trim, cue.end + trim
    out = {}
    for j in range(max(0,int(25*a)-2), int(25*b)+3):
        t = j/25
        val = min(1., 1+(t-a)/.080, 1+(b-t)/(.047 if cue.sound == "b" else .017))
        if val > .08:
            out[j] = val*val*(3-2*val)
    # Measure the next native frame even if no blend is scheduled on it.
    release = int(b*25+1e-6)+1
    out.setdefault(release, 0.)
    return out


def _reference(frames, lips):
    # Confirm a stable narrow seam on multiple frames in initial silence.
    good = [i for i in range(3) if _donor(lips[i])]
    if len(good) < 2:
        return None
    # A single blurred frame can appear equally light but substantially wider
    # than the other neutral frames. Do not copy that outlier into the take.
    typical = np.median([lips[i].gap for i in good])
    good = [i for i in good if lips[i].gap <= 1.20*typical]
    if len(good) < 2:
        return None
    best = min(good, key=lambda i: lips[i].opening)
    ref = lips[best]
    if any(not _compatible(ref, lips[i]) or
           np.linalg.norm(ref.center - lips[i].center) > .09*ref.width for i in good):
        return None
    return frames[best].copy(), ref


def _repair(frames, lips, donor, ref, h, weights):
    # Reject the whole gesture if its track could be a chin shadow or if the
    # presenter turns away. No isolated one-frame inserts.
    core = [k for k, weight in weights.items() if weight >= .99]
    if len(core) < 2 or not all(_compatible(ref, lips.get(k)) for k in core):
        return False
    # Do not erase the only opening of a short vowel. Require a clear release
    # in the underlying take, even where we could synthesize contact.
    release = lips.get(core[-1]+1)
    if (not _compatible(ref, release) or release.gap < max(ref.gap+.65, 2.7)
            or release.gap < .60*max(lips[i].gap for i in core)
            or release.opening < ref.opening*1.15):
        return False
    # Do not extend an existing slightly early closure into a burst.
    if any(w >= .9 and i < core[0] and lips.get(i) and
           lips[i].gap <= 2.3 and lips[i].opening <= ref.opening*1.20
           for i,w in weights.items()):
        return False
    if sum(lips[k].opening >= max(ref.opening*1.28, 54.) and
           lips[k].gap >= ref.gap+.38 for k in core) < 2:
        return False
    ids = [k for k, weight in weights.items() if weight > .08 and _compatible(ref, lips.get(k))]
    if any(b != a+1 or np.linalg.norm(lips[a].center-lips[b].center) > .28*ref.width
           for a,b in zip(ids,ids[1:])):
        return False
    candidate = {}
    try:
        for i in ids:
            candidate[i] = frames[i].copy()
            _restore(candidate[i],lips[i],donor,ref,h,weights[i])
    except ValueError:
        return False
    frames.update(candidate)
    return True


def _batch(frames, groups, h, source):
    lips = dict(zip(frames, _track(list(frames.values()), h), strict=True))
    if source is None:
        source = _reference(frames,lips)
        if source is None:
            return None, 0
    return source, sum(_repair(frames,lips,*source,h,w) for w in groups)


def _valid_clock(log, w, h, count):
    # The pass is only calibrated for native progressive 25 fps Fast frames.
    # Reject variable frame rates, range conversion or a changed frame size.
    log.seek(0)
    seen = colors = 0
    for line in log:
        if not line.startswith(b"[Parsed_showinfo_"):
            continue
        if b"color_range:" in line:
            if b"color_range:tv color_space:bt709 color_primaries:bt709 color_trc:bt709" not in line:
                return False
            colors += 1
        if b"pts_time:" not in line:
            continue
        stamp = re.search(rb"pts_time:([0-9.]+)\s", line)
        if (not stamp or abs(float(stamp[1])-seen/25) > .001 or b"fmt:yuv420p " not in line
                or f" s:{w}x{h} i:P ".encode() not in line):
            return False
        seen += 1
    return 3 <= seen == count == colors <= 15000


def _process(reader, writer, groups, w, h):
    # Bounded batches. Do not split a single contact across two inference jobs.
    stride = w*h*3//2
    batch = min(90, 32_000_000//stride)
    digest = hashlib.sha256()
    start = n = changes = 0
    source = None
    while start <= 15000:
        end = start+batch
        first = n
        while n < len(groups) and max(groups[n]) < end:
            n += 1
        if n < len(groups):
            end = min(end, min(groups[n]))
        block = reader.read((end-start)*stride)
        if not block:
            break
        if len(block) % stride:
            raise ValueError("Partial frame")
        raw = np.frombuffer(block, np.uint8).reshape(-1,h*3//2,w)
        end = start+len(raw)
        wants = groups[first:n]
        indices = {0,1,2} if start == 0 else set()
        if any(min(g) < start for g in wants):
            raise ValueError("Overlapping contact batches")
        indices.update(k for group in wants for k in group if k < end)
        frames = {k: raw[k-start] for k in sorted(indices)}
        if frames:
            source, changed = _batch(frames, wants, h, source)
            if source is None:
                raise _NoReference
            changes += changed
        for offset, frame in enumerate(raw):
            data = frames.get(start+offset,frame)
            digest.update(data)
            writer.write(data)
        start = end
    return changes, start, digest.hexdigest()


def _transcode(path, output, w, h, groups, budget=_MAX_BYTES):
    # Video only. Original speech and captions continue through the usual
    # assembler. Verify all native YUV bytes before using the lossless edit.
    exe = ffmpeg_exe()
    common = [exe, "-hide_banner", "-nostdin", "-nostats", "-xerror", "-threads", "2"]
    decode = common + ["-protocol_whitelist", "file", "-i", str(path), "-map", "0:v:0",
                       "-vf", "showinfo=checksum=0", "-frames:v", "15001",
                       "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"]
    encode = common + ["-f", "rawvideo", "-s", f"{w}x{h}", "-framerate", "25", "-pix_fmt",
                       "yuv420p", "-i", "-", "-vf",
                       "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
                       "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast", "-qp", "0",
                       "-fs", str(budget), "-n", str(output)]
    with tempfile.TemporaryFile(dir=output.parent) as log, \
            subprocess.Popen(decode, stdout=subprocess.PIPE, stderr=log) as reader, \
            subprocess.Popen(encode, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL) as writer:
        def stop():
            for proc in (reader, writer):
                if proc.poll() is None:
                    proc.kill()

        deadline = threading.Timer(180, stop)
        deadline.start()
        try:
            changes, count, checksum = _process(reader.stdout, writer.stdin, groups, w, h)
            writer.stdin.close()
            if reader.wait() or writer.wait() or output.stat().st_size >= budget:
                raise OSError("Temporary encode failed")
            if not changes or not _valid_clock(log, w, h, count):
                return False
        finally:
            deadline.cancel()
            stop()
    verify = subprocess.run(common + ["-v", "error", "-protocol_whitelist", "file", "-i",
                            str(output), "-map", "0:v:0", "-c:v", "rawvideo", "-f", "hash",
                            "-hash", "sha256", "-"], capture_output=True, check=True, timeout=90)
    return verify.stdout.strip() == f"SHA256={checksum}".encode()


def correct(video, audio, words, trim, speech, language, *, deferred=None):
    """Return a temporary picture track, or the unchanged original on any doubt.

    Called exactly once per qualifying scene, never from submission or billing.
    No plaintext frames, landmarks or facial references leave the assembly job.
    """
    if (not framing.available() or not words or words[0].start < .15 or
            len(speech) < 10 or np.max(speech[:6]) > 60 or not 0 <= trim <= .5):
        return video
    folder = Path(video).parent
    scratch = None
    try:
        cues = basic_contacts.plan(audio, words, language=language)
        if not cues:
            return video
        w,h = probe_dims(video)
        if not (160 <= min(w,h) <= max(w,h) <= 960 and w*h <= 420000 and not (w%2 or h%2)):
            return video
        groups = [_weights(c, trim) for c in cues]
        if any(not g or min(g)<3 for g in groups):
            return video
        # All scenes share one private assembly directory. Reserve space for
        # regular assembly even if every scene is eligible for correction.
        used = sum(p.stat().st_size for p in folder.glob("contacts-*/edit.mp4"))
        budget = min(_MAX_BYTES-used, shutil.disk_usage(folder).free - (512 << 20))
        if budget < 8 << 20:
            raise OSError("Insufficient local workspace")
        scratch = Path(tempfile.mkdtemp(prefix="contacts-", dir=folder))
        output = scratch / "edit.mp4"
        if _transcode(video, output, w, h, groups, budget):
            scratch = None  # The assembler removes this directory with the rest of the take.
            return str(output)
    except _NoReference:
        return video
    except (OSError, ValueError, TypeError, IndexError, ArithmeticError, subprocess.SubprocessError) as exc:
        if deferred is not None:
            deferred()
        _log.warning("Optional Basic lip pass skipped (%s)", type(exc).__name__)
    finally:
        if scratch is not None:
            shutil.rmtree(scratch, ignore_errors=True)
    return video
