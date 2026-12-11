"""Music beds for video spots — bundled, royalty-free by construction.

The bundled tracks are SYNTHESISED here (numpy -> 44.1 kHz stereo WAV) from simple
chord progressions, so they are original works of this codebase with no third-party
licence attached. Each track is deterministic and loops cleanly; ffmpeg trims and
fades it to the spot's length.

An operator can replace or add tracks with licensed recordings: put
``<track>.mp3`` / ``.m4a`` / ``.wav`` files in ``ADPILOT_MUSIC_DIR`` (track ids are
``[a-z0-9_-]``); a file there wins over the synthesised version.

    TRACKS                          # id -> label
    track_path("uplift", 15.0, d)   # -> path to an audio file, or None for "none"
"""
from __future__ import annotations

import os
import re
import wave
from pathlib import Path
from typing import Optional

SR = 44100

TRACKS: dict[str, str] = {
    "uplift": "Uplifting (bright, mid-tempo)",
    "calm": "Calm (soft pads)",
    "drive": "Drive (punchy, minor)",
    "cinematic": "Cinematic (drone + swell)",
}

# MIDI note numbers per chord, four chords per bar cycle
_PROG = {
    "uplift": ([60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]),      # C G Am F
    "calm": ([57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]),        # Am F C G
    "drive": ([57, 60, 64], [57, 60, 64], [53, 57, 60], [55, 59, 62]),       # Am Am F G
    "cinematic": ([50, 57, 62], [46, 53, 58], [48, 55, 60], [45, 52, 57]),   # Dm Bb C A
}
_BPM = {"uplift": 104, "calm": 72, "drive": 122, "cinematic": 80}
_ID_RE = re.compile(r"^[a-z0-9_-]{1,32}$")


def _hz(n: int) -> float:
    return 440.0 * 2 ** ((n - 69) / 12.0)


def synth(track: str, seconds: float):
    """The track as a float32 stereo array in [-1, 1]."""
    import numpy as np

    prog, bpm = _PROG[track], _BPM[track]
    n = int(SR * max(1.0, seconds))
    t = np.arange(n) / SR
    beat = 60.0 / bpm
    bar = beat * 4
    out = np.zeros(n, dtype=np.float64)
    chord_idx = (t // bar).astype(int) % len(prog)
    pos_in_bar = t % bar
    # pads: three detuned sines per chord note, slow attack/release per bar
    env = np.minimum(1.0, pos_in_bar / 0.35) * np.minimum(1.0, (bar - pos_in_bar) / 0.5)
    for ci, chord in enumerate(prog):
        mask = chord_idx == ci
        if not mask.any():
            continue
        tt = t[mask]
        for note in chord:
            f = _hz(note)
            out[mask] += (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt)
                          + 0.25 * np.sin(2 * np.pi * f * 2 * tt)) * env[mask] * 0.12
        bass = _hz(chord[0] - 12)
        out[mask] += np.sin(2 * np.pi * bass * tt) * 0.18 * env[mask]
    pos_in_beat = t % beat
    if track in ("uplift", "drive"):
        # soft kick on every beat (pitch-dropping sine burst) + offbeat hat (noise tick)
        kick_env = np.exp(-pos_in_beat * 18.0)
        kick_f = 50 + 70 * np.exp(-pos_in_beat * 30.0)
        out += np.sin(2 * np.pi * kick_f * pos_in_beat) * kick_env * (0.55 if track == "drive" else 0.35)
        rng = np.random.default_rng(7)
        noise = rng.standard_normal(n)
        off = (t + beat / 2) % beat
        out += noise * np.exp(-off * 60.0) * 0.04
    if track == "cinematic":
        swell = np.clip(t / max(1.0, seconds * 0.8), 0, 1) ** 2
        out += np.sin(2 * np.pi * _hz(38) * t) * 0.22 * (0.4 + 0.6 * swell)
        out *= 0.6 + 0.4 * swell
    if track == "calm":
        out *= 0.85
    peak = float(np.max(np.abs(out))) or 1.0
    out = out / peak * 0.8
    left = out
    right = np.roll(out, int(SR * 0.012))           # a touch of width
    return np.stack([left, right], axis=1).astype(np.float32)


def _write_wav(path: str, data) -> None:
    import numpy as np

    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def track_path(track: str, seconds: float, workdir: str) -> Optional[str]:
    """A file for ``track`` at least ``seconds`` long (None for no music / unknown)."""
    track = (track or "").strip().lower()
    if not track or track == "none" or not _ID_RE.match(track):
        return None
    mdir = (os.environ.get("ADPILOT_MUSIC_DIR") or "").strip()
    if mdir:
        for ext in (".mp3", ".m4a", ".wav"):
            p = Path(mdir) / f"{track}{ext}"
            try:
                if p.is_file() and p.resolve().parent == Path(mdir).resolve():
                    return str(p)
            except OSError:
                continue
    if track not in TRACKS:
        return None
    out = os.path.join(workdir, f"music-{track}.wav")
    _write_wav(out, synth(track, seconds + 0.5))
    return out


def catalog() -> list[dict]:
    return [{"id": "", "label": "No music"}] + [{"id": k, "label": v} for k, v in TRACKS.items()]
