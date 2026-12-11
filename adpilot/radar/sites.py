"""Competitor landing pages through the brand extraction pipeline.

``extract_brand`` fetches through ``netguard.safe_get`` (public hosts only, every
redirect re-checked); no LLM and no image sampling are used here, so a radar scan of a
competitor's site is free.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from ..netguard import UnsafeURLError, assert_safe_url


def normalise_url(url_or_domain: str) -> str:
    u = (url_or_domain or "").strip()
    if not u:
        raise ValueError("empty URL")
    if not urlparse(u).scheme:
        u = "https://" + u
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("not an http(s) URL")
    return u[:500]


def scan(url_or_domain: str, *, name: str = "") -> dict:
    """The competitor's own positioning as an ad-like record (``source: site``)."""
    from ..brand.extractor import extract_brand

    url = normalise_url(url_or_domain)
    assert_safe_url(url)                                     # fail fast; extract_brand re-checks each hop
    prof = extract_brand(url, sample_image=False, use_llm=False, timeout=12)
    props = [str(v)[:300] for v in (prof.value_props or [])[:6]]
    bodies = [b for b in [prof.description or "", " · ".join(props)] if b]
    return {
        "id": "site:" + (urlparse(url).hostname or "")[:200],
        "page_name": (name or prof.name or "")[:200],
        "titles": [t for t in [prof.tagline or ""] if t][:1],
        "bodies": [b[:2000] for b in bodies][:2],
        "descriptions": [],
        "captions": [],
        "cta": (prof.default_cta or "")[:60],
        "keywords": [str(k)[:60] for k in (prof.keywords or [])[:10]],
        "url": url,
        "source": "site",
    }


def safe_scan(url_or_domain: str, *, name: str = "") -> Optional[dict]:
    try:
        return scan(url_or_domain, name=name)
    except (UnsafeURLError, ValueError):
        raise
    except Exception:
        return None
