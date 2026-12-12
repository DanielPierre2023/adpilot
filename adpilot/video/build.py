"""Turn the video director's spec into an editable :class:`VideoDoc` (storyboard fidelity).

The director (``generate/video_director.direct_video``) returns::

    {"brief": {..., "end_card": {"cta_label", "destination_url"}, "language", "pace", "music"},
     "storyboard": {"beats": [{"t_start", "t_end", "scene", "shot", "on_screen_text",
                               "voiceover", "branding"}, ...]},
     "master_prompt": {"shots": [{"prompt", "duration_s", ...}, ...]},
     "language", "aspect", "duration_s", ...}

Every beat but the last becomes a scene: its ``on_screen_text`` (native language) is
the scene text, its ``voiceover`` the scene's voice-over line, and the matching
master-prompt shot is the generation prompt. The last beat is the CTA end card,
built from ``brief.end_card`` (label + destination) — never from brand defaults when
the director gave one. Voice-over lines also become timed captions (sound-off
viewing). Scene lengths are scaled so scenes + end card = the requested duration.
"""
from __future__ import annotations

import re
from typing import Optional

from ..creative_doc import VideoDoc

_PACE_TO_TRACK = {"punchy": "drive", "calm": "calm", "cinematic": "cinematic"}


def _s(v, n: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _music_for(brief: dict) -> str:
    pace = str(brief.get("pace") or "").lower()
    for k, v in _PACE_TO_TRACK.items():
        if k in pace:
            return v
    m = str(brief.get("music") or "").lower()
    if any(w in m for w in ("calm", "soft", "ambient", "gentle")):
        return "calm"
    if any(w in m for w in ("cinematic", "epic", "orchestral")):
        return "cinematic"
    if any(w in m for w in ("punchy", "energetic", "upbeat", "electronic", "fast")):
        return "drive"
    return "uplift"


def doc_from_spec(spec: dict, brand, *, doc_id: str, quality: str = "standard", engine: str = "",
                  outputs: Optional[list] = None, image_id: Optional[str] = None,
                  voice: str = "", music: Optional[str] = None, title: str = "") -> VideoDoc:
    brief = spec.get("brief") or {}
    sb = spec.get("storyboard") or {}
    beats = [b for b in (sb.get("beats") if isinstance(sb, dict) else sb) or [] if isinstance(b, dict)]
    shots = [s for s in ((spec.get("master_prompt") or {}).get("shots") or []) if isinstance(s, dict)]
    lang = _s(spec.get("language") or brief.get("language") or "en", 8).lower() or "en"
    if not re.match(r"^[a-z]{2,3}(?:-[a-z]{2,4})?$", lang):
        lang = "en"
    aspect = spec.get("aspect") if spec.get("aspect") in ("9:16", "1:1", "4:5", "16:9") else "9:16"
    total = float(spec.get("duration_s") or 15)

    end_beat = None
    if len(beats) > 1:                   # the director's contract: the last beat is the end card
        end_beat = beats[-1]
        beats = beats[:-1]
    ec = brief.get("end_card") or {}
    cta = _s(ec.get("cta_label") or (end_beat or {}).get("on_screen_text") or getattr(brand, "default_cta", ""), 80)
    dest = _s(ec.get("destination_url") or getattr(brand, "default_landing_url", None) or getattr(brand, "url", ""), 2000)
    headline = _s((end_beat or {}).get("on_screen_text"), 200)
    if not headline or headline == cta:
        headline = _s(getattr(brand, "tagline", "") or getattr(brand, "name", ""), 200)
    end_len = 2.5
    if end_beat:
        try:
            end_len = max(1.5, min(3.5, float(end_beat.get("t_end", 0)) - float(end_beat.get("t_start", 0))))
        except (TypeError, ValueError):
            end_len = 2.5
    end_len = min(end_len, max(1.0, total * 0.3))

    raw = []
    for b in beats:
        try:
            raw.append(max(1.0, float(b.get("t_end", 0)) - float(b.get("t_start", 0))))
        except (TypeError, ValueError):
            raw.append(3.0)
    if not beats:                        # director gave nothing usable: one brand scene
        beats = [{"on_screen_text": getattr(brand, "tagline", "") or getattr(brand, "name", ""),
                  "scene": f"{getattr(brand, 'name', '')} brand film", "voiceover": ""}]
        raw = [3.0]
    body = max(1.0 * len(beats), total - end_len)
    scale = body / sum(raw)
    durs = [round(max(1.0, r * scale), 2) for r in raw]
    drift = round(body - sum(durs), 2)
    durs[-1] = round(max(1.0, durs[-1] + drift), 2)

    try:
        primary, accent = brand.primary_color, brand.accent_color
    except Exception:
        primary, accent = "#0f172a", "#14b8a6"
    scenes, captions, t = [], [], 0.0
    for i, (b, d) in enumerate(zip(beats, durs)):
        shot = shots[i] if i < len(shots) else {}
        prompt = _s(shot.get("prompt") or
                    f"High-end commercial footage for {getattr(brand, 'name', '')}. {b.get('scene', '')}. "
                    f"{b.get('shot', '')}. No text, no logos.", 4000)
        vo = _s(b.get("voiceover"), 600)
        sc = {"sid": f"s{i + 1}", "duration": d, "prompt": prompt, "text": _s(b.get("on_screen_text"), 300),
              "voiceover": vo, "transition": "cut" if i == 0 else "fade",
              "color": primary if i % 2 == 0 else accent}
        if quality == "motion":
            sc["source"] = "image" if (image_id and i == 0) else "color"
        else:
            sc["source"] = "generated"
        if image_id and i == 0:
            sc["asset_id"] = image_id           # animate the product still / hero image
        scenes.append(sc)
        if vo:
            captions.append({"start": round(t + 0.15, 2), "end": round(t + d - 0.1, 2), "text": vo[:300]})
        t += d
    end_card = {"headline": headline, "cta": cta, "duration": round(end_len, 2)}
    if dest.startswith("https://"):
        end_card["url"] = dest
    vo_text = " ".join(s["voiceover"] for s in scenes if s["voiceover"])
    data = {
        "kind": "video", "id": doc_id, "brand": _s(getattr(brand, "slug", ""), 80),
        "title": _s(title or brief.get("concept") or getattr(brand, "name", ""), 120),
        "aspect": aspect, "duration": round(t + end_len, 2), "scenes": scenes, "captions": captions,
        "audio": {"voiceover_text": vo_text[:4000], "voice": voice or "",
                  "music_track": _music_for(brief) if music is None else music},
        "end_card": end_card, "language": lang, "quality": quality, "engine": engine or "",
        "outputs": list(outputs or [aspect]),
        "script_ai": spec.get("source") != "offline",     # the template director wrote no AI text
    }
    return VideoDoc.model_validate(data)
