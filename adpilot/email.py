"""Transactional email — one provider-agnostic ``send()``.

Provider, chosen from the environment (first match wins):

* ``RESEND_API_KEY``  -> Resend HTTP API (``POST https://api.resend.com/emails``)
* ``SMTP_HOST``       -> SMTP (``SMTP_PORT`` default 587, ``SMTP_USER``,
  ``SMTP_PASSWORD``, STARTTLS unless ``SMTP_STARTTLS=0``; port 465 uses implicit TLS)
* neither             -> development: the message is logged (outside production
  only) and ``send`` returns False. In production nothing is logged but the fact
  that no provider is configured.

Sender: ``ADPILOT_EMAIL_FROM`` (default ``AdPilot <no-reply@adpilot.app>``).

The API key and SMTP password are never logged. Bodies are logged only in
development, where no provider is configured.
"""
from __future__ import annotations

import html as _html
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Optional

_log = logging.getLogger("adpilot.email")

RESEND_URL = "https://api.resend.com/emails"
DEFAULT_FROM = "AdPilot <no-reply@adpilot.app>"
TIMEOUT_S = 10.0


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def provider() -> str:
    if _env("RESEND_API_KEY"):
        return "resend"
    if _env("SMTP_HOST"):
        return "smtp"
    return "log"


def _production() -> bool:
    try:
        from .auth import is_production

        return is_production()
    except Exception:
        return True


def _clean_header(v: str) -> str:
    return " ".join(str(v or "").replace("\r", " ").replace("\n", " ").split())[:300]


def send(to: str, subject: str, text: str, *, html: Optional[str] = None,
         idempotency_key: Optional[str] = None) -> bool:
    """Send one email. Returns True when a provider accepted it. Never raises for a
    provider failure (callers treat email as best-effort and log the miss)."""
    to = _clean_header(to)
    subject = _clean_header(subject)
    if "@" not in to:
        return False
    sender = _clean_header(_env("ADPILOT_EMAIL_FROM") or DEFAULT_FROM)
    body_html = html or "<p>" + "</p><p>".join(_html.escape(p) for p in (text or "").split("\n\n")) + "</p>"
    kind = provider()
    try:
        if kind == "resend":
            return _send_resend(sender, to, subject, text, body_html, idempotency_key)
        if kind == "smtp":
            return _send_smtp(sender, to, subject, text, body_html)
    except Exception as e:
        _log.error("email to %s via %s failed: %s", _mask(to), kind, type(e).__name__)
        return False
    if _production():
        _log.warning("email not sent (no RESEND_API_KEY / SMTP_HOST configured): %s", subject)
    else:
        _log.info("[dev email] to=%s subject=%s\n%s", to, subject, text)
    return False


def _mask(addr: str) -> str:
    name, _, dom = addr.partition("@")
    return (name[:2] + "***@" + dom) if dom else "***"


def _send_resend(sender: str, to: str, subject: str, text: str, body_html: str,
                 idem: Optional[str]) -> bool:
    import httpx

    headers = {"Authorization": f"Bearer {_env('RESEND_API_KEY')}", "Content-Type": "application/json"}
    if idem:
        headers["Idempotency-Key"] = idem[:256]
    r = httpx.post(RESEND_URL, headers=headers, timeout=TIMEOUT_S,
                   json={"from": sender, "to": [to], "subject": subject, "text": text, "html": body_html})
    if r.status_code >= 300:
        _log.error("resend rejected an email to %s: HTTP %s", _mask(to), r.status_code)
        return False
    return True


def _send_smtp(sender: str, to: str, subject: str, text: str, body_html: str) -> bool:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(text)
    msg.add_alternative(body_html, subtype="html")
    host = _env("SMTP_HOST")
    port = int(_env("SMTP_PORT") or 587)
    ctx = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT_S, context=ctx)
    else:
        server = smtplib.SMTP(host, port, timeout=TIMEOUT_S)
    try:
        if port != 465 and _env("SMTP_STARTTLS") not in ("0", "false", "no"):
            server.starttls(context=ctx)
        if _env("SMTP_USER"):
            server.login(_env("SMTP_USER"), _env("SMTP_PASSWORD"))
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass
    return True
