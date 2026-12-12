"""Shared provider plumbing: JSON extraction + a tiny HTTP helper.

Providers are intentionally thin wrappers over REST endpoints (via ``httpx`` when
available, falling back to ``requests``) so the package has no hard dependency on
any vendor SDK. Swapping OpenAI for Anthropic (or a self-hosted model) is a
config change, not a code change.
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional


def _host(url: str) -> str:
    try:
        return url.split("//", 1)[-1].split("/", 1)[0]
    except Exception:
        return url


class ProviderHTTPError(RuntimeError):
    """An HTTP error answer from a provider API. ``status`` and ``retry_after``
    (seconds, from the Retry-After header when sent) let callers tell a
    transient failure (429/5xx) from one that will not change on retry."""

    def __init__(self, message: str, *, status: int, retry_after: Optional[float] = None,
                 body: str = ""):
        super().__init__(message)
        self.status = int(status)
        self.retry_after = retry_after
        self.body = body

    @property
    def transient(self) -> bool:
        return self.status in (408, 409, 425, 429, 500, 502, 503, 504, 529)


class ProviderTimeout(RuntimeError):
    """The provider did not answer in time. The work may still have been done
    (and billed) on the provider side, so callers must not blindly repeat a
    paid call after this."""


def _retry_after(headers) -> Optional[float]:
    try:
        v = (headers or {}).get("retry-after") or (headers or {}).get("Retry-After")
        if v is None:
            return None
        return max(0.0, min(float(v), 120.0))
    except (TypeError, ValueError):
        return None


def _raise_with_body(status: int, body: str, url: str, headers=None) -> None:
    """Raise an error that INCLUDES the API's own message. raise_for_status()
    hides the response body, so a 400 shows only 'Bad Request' with no reason —
    useless for diagnosing which parameter a provider rejected. We surface it
    (truncated) so the admin's 'Test my keys' tells you exactly what to fix."""
    snippet = re.sub(r"\s+", " ", (body or "")).strip()[:400]
    raise ProviderHTTPError(f"HTTP {status} from {_host(url)}: {snippet}", status=status,
                            retry_after=_retry_after(headers), body=snippet)


def _http_post(url: str, headers: dict, payload: dict, timeout: int = 60) -> dict:
    try:
        import httpx
    except ImportError:
        httpx = None
    if httpx is not None:
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=timeout)
        except httpx.TimeoutException as e:
            raise ProviderTimeout(f"timed out after {timeout}s waiting for {_host(url)}") from e
        if r.status_code >= 400:
            _raise_with_body(r.status_code, r.text, url, r.headers)
        return r.json()
    import requests

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=timeout)
    except requests.Timeout as e:
        raise ProviderTimeout(f"timed out after {timeout}s waiting for {_host(url)}") from e
    if r.status_code >= 400:
        _raise_with_body(r.status_code, r.text, url, r.headers)
    return r.json()


def extract_json(text: str) -> Any:
    """Best-effort parse of a model response that should contain JSON.

    Handles ```json fenced blocks and leading/trailing prose.
    """
    if not text:
        raise ValueError("empty model response")
    text = text.strip()
    # strip code fences
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # find the first balanced [...] or {...}
    for opener, closer in (("[", "]"), ("{", "}")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            snippet = text[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                continue
    raise ValueError(f"could not parse JSON from model response: {text[:200]!r}")
