"""Romanian scene timing. Soundtrack evidence alone cannot certify mouth motion."""
import io
import subprocess
import unicodedata
import wave

import numpy as np

from ..video.assemble import ffmpeg_exe, probe_duration


def normalize_speech(text):
    return unicodedata.normalize("NFC", text).translate(str.maketrans("ŞşŢţ", "ȘșȚț"))


class Rejected(Exception):
    pass


def prepare_turbo_wav(data: bytes) -> tuple[bytes, float]:
    """Make one mono take for the avatar, timing and final mix before persisting it."""
    try:
        with wave.open(io.BytesIO(data), "rb") as src:
            rate, frames = src.getframerate(), src.getnframes()
            # The longest supported presenter scene is ten minutes. Never
            # accept a truncated container or take a prefix of a longer clip.
            if (src.getnchannels() not in (1, 2) or src.getsampwidth() != 2
                    or not 8000 <= rate <= 96000 or not 0 < frames <= rate * 600
                    or int.from_bytes(data[4:8], "little") + 8 != len(data)):
                raise ValueError
        proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                               "-protocol_whitelist", "pipe", "-f", "wav", "-i", "pipe:0",
                               "-vn", "-t", "601", "-ac", "1", "-ar", "24000", "-f", "s16le", "pipe:1"],
                              input=data, capture_output=True, timeout=60, check=True)
        pcm = np.frombuffer(proc.stdout, dtype="<i2")
        if abs(len(pcm) - frames * 24000 / rate) > 1:
            raise ValueError
    except (wave.Error, EOFError, ValueError, OSError, subprocess.SubprocessError) as exc:
        raise Rejected("Cannot read the Romanian voice recording.") from exc

    # Work in 10 ms bins. Exclude silence, DC and isolated clicks before
    # paying for animation. Use all activity, even faint attacks, for edges.
    blocks = pcm[:len(pcm)//240*240].reshape(-1, 240).astype(np.float32)
    rms = np.sqrt(np.mean(blocks * blocks, axis=1))
    active = np.flatnonzero(rms > max(50, rms.max(initial=0) * .015))
    audible = np.flatnonzero(blocks.std(axis=1) > 50)
    if not len(active) or not np.any(audible[2:] - audible[:-2] == 2):
        raise Rejected("The Romanian recording has no sustained audible speech.")
    # Keep 240 ms before the onset and 260 ms after the last voiced bin.
    # Energy alone can miss a quiet word. Only discard digital silence,
    # including the final incomplete bin, and never shorten internal pauses.
    start = max(0, (int(active[0]) - 24) * 240)
    end = min(len(pcm), (int(active[-1]) + 27) * 240)
    if pcm[:start].any():
        start = 0
    if pcm[end:].any():
        end = len(pcm)
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        dst.writeframes(pcm[start:end].tobytes())
    return out.getvalue(), (end - start) / 24000


def levels(path):
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-i", path, "-vn",
                           "-t", "601", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                          timeout=60, capture_output=True)
    if proc.returncode:
        return np.array([])
    pcm = np.frombuffer(proc.stdout, dtype="<i2").astype(float)
    frames = pcm[:len(pcm)//160*160].reshape(-1, 160)
    return np.sqrt(np.mean(frames**2, axis=1))


def offset(master, embedded):
    """Estimate leading padding in the returned soundtrack, in 20 ms frames."""
    n = min(len(master), len(embedded))
    if n < 75:
        return None
    def score(i):
        x, y = master[max(0, -i):n-max(0, i)], embedded[max(0, i):n-max(0, -i)]
        if min(x.std(), y.std()) < 15:
            return -1
        return float(np.mean((x-x.mean())*(y-y.mean())) / (x.std()*y.std()))
    scores = {i: score(i) for i in range(-25, 26)}
    best = max(scores, key=scores.get)
    second = max(s for i, s in scores.items() if abs(i-best) > 2)
    if scores[best] < .90 or scores[best]-second < .08:
        return None
    return best*20


def _windows(master, track):
    n = min(len(master), len(track))
    width = min(200, n // 2)
    if width < 75:
        return []
    return [offset(master[i:i+width], track[i:i+width])
            for i in sorted({0, (n-width)//2, n-width})]


def estimate_trim(master, track):
    """Only compensate consistent leading padding. Unknown tracks keep their timing."""
    full = offset(master, track)
    local = [x for x in _windows(master, track) if x is not None]
    known = local + ([] if full is None else [full])
    if not known:
        return 0.
    if max(known) - min(known) > 40:
        raise Rejected("Scene timing drifts during speech.")
    if max(map(abs, known)) <= 40:
        return 0.
    if full is None or not 40 < full <= 400 or len(local) < 2:
        raise Rejected("Scene timing cannot be corrected reliably.")
    return full / 1000


def _matching_padding(video, trim):
    """Require a repeated opening frame followed by motion at the expected cut.

    A delayed soundtrack alone is insufficient reason to remove picture frames.
    Tolerate slight codec noise and one frame of timing quantization.
    """
    count = round(trim * 30)
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                           "-i", video, "-an", "-frames:v", str(count + 3),
                           "-vf", "fps=30,scale=96:96", "-pix_fmt", "gray",
                           "-f", "rawvideo", "-"], capture_output=True, timeout=30)
    if proc.returncode or len(proc.stdout) != (count + 3) * 96 * 96:
        raise Rejected("Cannot verify the beginning of the scene.")
    frames = np.frombuffer(proc.stdout, np.uint8).reshape(-1, 96 * 96).astype(np.int16)
    change = np.abs(frames - frames[0]).mean(axis=1)
    return bool(change[:count].max() <= .15 and change[count:].max() >= .5)


def _check_speech_tail(video, speech, duration):
    """Reject missing picture under speech before the assembler clones a final frame.

    Probe only the last 300 ms of sustained speech. A long trailing silence,
    an isolated click or up to two output frames of rounding are harmless.
    """
    if len(speech) < 5:
        return
    threshold = max(60., float(np.percentile(speech, 90)) * .045)
    active = np.convolve((speech > threshold).astype(int), np.ones(3), mode="valid")
    sustained = np.flatnonzero(active == 3)
    if not len(sustained):
        return
    end = min(duration, (int(sustained[-1]) + 3) / 50)
    start = max(0., end - .30)
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                           "-ss", f"{start:.6f}", "-i", video, "-an", "-t", "0.30",
                           "-vf", "fps=30,scale=2:2", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                          capture_output=True, timeout=30)
    if proc.returncode or len(proc.stdout)//4 < max(1, round((end-start)*30)-2):
        raise Rejected("The presenter footage ends before the last spoken word.")


def scene_trim(video, speech, duration):
    trim = estimate_trim(speech, levels(video))
    if trim and not _matching_padding(video, trim):
        # The assembler replaces this soundtrack with the original narration.
        # Preserve the picture when only the provider audio proves a delay.
        trim = 0.
    if not trim:
        _check_speech_tail(video, speech, duration)
        return 0.
    if probe_duration(video) - trim + .04 < duration:
        raise Rejected("Correcting the scene would cut off the final word.")
    # Count decoded frames after seeking. Container length can include trailing audio.
    proc = subprocess.run([ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror",
                           "-ss", str(trim), "-i", video, "-an", "-t", str(duration),
                           "-vf", "fps=30,scale=2:2", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                          capture_output=True, timeout=120)
    if proc.returncode or len(proc.stdout)//4 < round(duration*30)-1:
        raise Rejected("Too few video frames after timing correction.")
    return trim


def _check_envelope(master, track):
    """Reject a different take even if no reliable delay can be estimated.

    Twin exports use the original recording without a music bed. Compare relative
    loudness after a short smoothing pass for AAC and fractional 20 ms bins.
    Never apply this check to a provider preview that may have no audio.
    """
    n = min(len(master), len(track))
    if n < 75:
        return
    a, b = [np.convolve(x[:n], [.25, .5, .25], mode="valid") for x in (master, track)]
    width = min(len(a), 200)
    for pos in sorted({*range(0, len(a)-width+1, 100), len(a)-width}):
        x, y = a[pos:pos+width], b[pos:pos+width]
        # A sustained note or sparse silence has too little timing information.
        if np.count_nonzero(x > 60) < 25 or x.std() < max(30., .15*x.mean()):
            continue
        ref = x[2:-2] - x[2:-2].mean()
        if ref.std() < 15:
            continue
        for i in range(5):
            part = y[i:i+len(ref)]
            part = part - part.mean()
            denom = np.linalg.norm(ref) * np.linalg.norm(part)
            if denom > 0 and np.dot(ref, part) >= .84 * denom:
                break
        else:
            raise Rejected("Exported narration does not match the recorded take.")


def verify_scene(master, track):
    """Check the final mix across the whole scene including pauses between phrases."""
    if len(track) + 2 < len(master) or not len(master) or not len(track) or master.max() < 30:
        raise Rejected("Missing or incomplete scene narration.")
    delays = [offset(master, track), *_windows(master, track)]
    if any(d is not None and abs(d) > 40 for d in delays):
        raise Rejected("Exported narration shifted relative to the scene.")
    _check_envelope(master, track)
    # AAC can bleed into neighbouring frames. Allow a 40 ms margin on both sides.
    for i in range(0, len(master)-24, 10):
        if (np.count_nonzero(master[i:i+25] > 60) >= 12
                and track[max(0, i-2):i+27].max() < 30):
            raise Rejected("Speech dropped out in the exported scene.")


def verify_export(path, scenes):
    track = levels(path)
    start = 0.
    for speech, seconds in scenes:
        verify_scene(speech, track[round(start*50):round((start+seconds)*50)])
        start += seconds
