"""Notices of illegal content (Digital Services Act, Regulation (EU) 2022/2065, Art. 16).

Anyone can send a notice through ``/report``: the exact URL or another precise
reference to the content, the reasons why it is considered illegal, the notifier's name
and email address (optional for child sexual abuse material, Art. 16(2)(c)) and a
statement of good faith. Each notice is

* stored under the platform account (collection ``dsa_notices``, rid = its reference)
  with the submission time, so the decision and its timing can be shown later;
* sent to the operator at :data:`adpilot.company.EMAIL`;
* acknowledged to the notifier by email when an address was given (Art. 16(4)) — with
  the reference, time and category only, never the typed text, and at most three a day
  per address (the form is public: it must not work as a mail relay).

Separate from in-app bug reports (:mod:`adpilot.bugs`): those are product feedback from
signed-in users, these are legal notices from anyone.
"""
from __future__ import annotations

import logging
import secrets
import time
from datetime import datetime, timezone

from . import company

_log = logging.getLogger("adpilot.dsa_notices")

COLLECTION = "dsa_notices"
CATEGORIES = ("ip", "privacy", "hate", "fraud", "csam", "other")
ANONYMOUS_OK = frozenset({"csam"})        # Art. 16(2)(c)
MAX_URL, MAX_REASON, MAX_NAME, MAX_EMAIL = 2000, 5000, 120, 200


class NoticeError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def clean_block(v, limit: int) -> str:
    """Multi-line plain text: control characters other than newlines removed."""
    s = str(v or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(ch if (ch == "\n" or ch.isprintable()) else " " for ch in s)
    lines = [" ".join(x.split()) for x in s.split("\n")]
    out = "\n".join(lines).strip()
    while "\n\n\n" in out:
        out = out.replace("\n\n\n", "\n\n")
    return out[:limit]


def new_ref(now: float) -> str:
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%d")
    return f"N-{day}-{secrets.token_hex(4).upper()}"


def submit(*, url: str, reason: str, category: str, name: str, email: str, good_faith: bool,
           lang: str, ip_hash: str = "") -> dict:
    """Validate, store and route one notice. Raises NoticeError(``missing`` |
    ``good_faith``) for an incomplete notice. Returns the stored record (with ``id``)."""
    from .legal_mail import notice_ack, notice_operator, when
    from .store import get_store
    from .store.records import PLATFORM
    from .withdrawal import clean_text, valid_email

    url = clean_text(url, MAX_URL)
    reason = clean_block(reason, MAX_REASON)
    category = category if category in CATEGORIES else "other"
    name = clean_text(name, MAX_NAME)
    email = clean_text(email, MAX_EMAIL).lower()
    anonymous_ok = category in ANONYMOUS_OK
    if not url or not reason:
        raise NoticeError("missing")
    if email and not valid_email(email):
        raise NoticeError("missing")
    if not anonymous_ok and (not name or not email):
        raise NoticeError("missing")
    if not good_faith:
        raise NoticeError("good_faith")
    now = time.time()
    ref = new_ref(now)
    rec = {"url": url, "reason": reason, "category": category, "name": name, "email": email,
           "goodFaith": True, "lang": lang, "submittedAt": when(now), "submittedEpoch": now,
           "status": "received", "ipHash": ip_hash}
    get_store().put_record(COLLECTION, ref, rec, PLATFORM)
    subj, text = notice_operator(ref=ref, submitted_at=now, url=url, reason=reason, name=name or "-",
                                 email=email or "-", category=category, lang=lang, good_faith=True)
    _send(company.EMAIL, subj, text, f"adpilot-notice-op-{ref}")
    if email and _ack_allowed(email):
        subj, text = notice_ack(lang, ref=ref, submitted_at=now, category=category)
        rec["ackSent"] = _send(email, subj, text, f"adpilot-notice-ack-{ref}")
    elif email:                     # recipient limit reached: the notice still counts, no more mail
        rec["ackSent"] = False
        _log.warning("notice %s: acknowledgement withheld (recipient limit)", ref)
    rec["id"] = ref
    return rec


ACK_PER_RECIPIENT = (3, 86400.0)            # acknowledgements per address per day


def _ack_allowed(email: str) -> bool:
    """At most :data:`ACK_PER_RECIPIENT` acknowledgements to one address a day, so the
    public form cannot be used to flood someone's inbox from the company's address."""
    import hashlib

    from . import ratelimit

    n, window = ACK_PER_RECIPIENT
    return ratelimit.allow("report:ack:" + hashlib.sha256(email.encode()).hexdigest()[:24], n, window)


def _send(to: str, subject: str, text: str, key: str) -> bool:
    try:
        from . import email as mail

        return bool(mail.send(to, subject, text, idempotency_key=key))
    except Exception as e:
        _log.warning("notice email failed: %s", type(e).__name__)
        return False
