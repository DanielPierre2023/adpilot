"""The networks' own AI-content disclosure flags, set automatically on publish.

``PostPayload.ai_generated`` (adpilot/publish/base.py) says a post carries AI-generated
or AI-composited media. A connector calls :func:`ai_fields` with its network name and
merges the result into the request it sends; :func:`apply` does the bookkeeping on a
payload (``payload.extra["ai_disclosure"]``).

Verified API fields (Dec 2026):

* TikTok Content Posting API — ``post_info.is_aigc: true`` (direct post);
* YouTube Data API — ``status.containsSyntheticMedia: true`` (videos.insert/update);
* Instagram Graph API — ``is_ai_generated: true`` on ``POST /{ig-user-id}/media``.

Networks with no API flag (Facebook Pages, LinkedIn, Pinterest, X) label from the
embedded IPTC/C2PA metadata (shield/provenance.py) or not at all; for them
:func:`ai_fields` returns ``{}`` and the caption disclosure (:func:`caption_note`) is
the visible fallback when the account turns it on.
"""
from __future__ import annotations

from typing import Optional

_FIELDS: dict[str, dict] = {
    "tiktok": {"post_info": {"is_aigc": True}},
    "youtube": {"status": {"containsSyntheticMedia": True}},
    "instagram": {"is_ai_generated": True},
}
# networks that read embedded IPTC / C2PA metadata to show their own label
_METADATA_LABEL = ("meta", "facebook", "instagram", "threads", "linkedin", "pinterest", "youtube", "tiktok")

_NOTE = {"en": "Made with AI", "ro": "Realizat cu AI", "el": "Δημιουργήθηκε με AI",
         "fr": "Créé avec l'IA", "de": "Mit KI erstellt", "es": "Creado con IA", "it": "Creato con l'IA"}


def ai_fields(network: str, ai_generated: bool = True) -> dict:
    """Request fields that turn on ``network``'s AI label (a fresh dict; merge it)."""
    if not ai_generated:
        return {}
    import copy

    return copy.deepcopy(_FIELDS.get((network or "").strip().lower(), {}))


def merge(body: dict, fields: dict) -> dict:
    """Deep-merge ``fields`` into ``body`` (in place) and return it."""
    for k, v in (fields or {}).items():
        if isinstance(v, dict) and isinstance(body.get(k), dict):
            merge(body[k], v)
        else:
            body[k] = v
    return body


def caption_note(language: Optional[str]) -> str:
    return _NOTE.get((language or "en").split("-")[0].lower(), _NOTE["en"])


def apply(payload, network: str) -> dict:
    """Record what disclosure ``network`` gets for ``payload``; returns the API fields."""
    ai = bool(getattr(payload, "ai_generated", False))
    fields = ai_fields(network, ai)
    extra = getattr(payload, "extra", None)
    if isinstance(extra, dict):
        extra["ai_disclosure"] = {
            "ai_generated": ai, "network": network, "api_fields": fields,
            "metadata_label": ai and (network or "").lower() in _METADATA_LABEL,
        }
    return fields


def summary() -> list[dict]:
    """What each network gets, for the studio's compliance panel."""
    nets = sorted(set(_FIELDS) | {"meta", "linkedin", "pinterest", "x"})
    return [{"network": n, "api_flag": bool(_FIELDS.get(n)), "fields": _FIELDS.get(n, {}),
             "metadata_label": n in _METADATA_LABEL} for n in nets]
