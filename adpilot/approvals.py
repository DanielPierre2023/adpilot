"""Approvals: client sign-off on creatives, videos and posts, with a full audit trail.

Lifecycle of an approval request (``approvals/<id>``)::

    pending --approve--> approved
       |  \\--request changes--> changes_requested --resubmit (version+1)--> pending
       \\------------------------------------- cancel --> canceled

* **Items** (max 20) are snapshots of what is being approved, taken when the request
  is made or resubmitted: an image creative document is rendered to PNG; an image or
  video must be owned by the account; a queued post keeps its caption, link and
  image; a ``variant`` carries its copy and image inline (used by the closed loop).
  What the client approves is exactly what was shown to them.
* **Comments** (``approval_comments``) belong to a version and an item, and may be
  pinned to a point on the image (``x``,``y`` in 0..1), a layer (``layer_id``) or a
  video timestamp (``t`` seconds).
* **Audit trail** (``approval_events``): every request, view, comment, decision,
  resubmission, link creation and revocation, with the actor (team user or a named
  reviewer on a review link) and the version.
* **Held posts.** When a client requires approval, POST /publish stores the post
  with status ``awaiting_approval`` (the scheduler ignores it) and opens a request.
  Approving releases it to ``scheduled`` / ``pending``; cancelling cancels it.

Review links (``review_links/<lid>``) are magic links for people without an account:
``<origin>/review#<token>`` where the token is HMAC-signed (account, link id, expiry),
expires (1 hour .. 30 days), and can be revoked. The token sits in the URL fragment,
so browsers never send it to the server in a request line, a log or a Referer; the
review page sends it in the ``X-Review-Token`` header.

Client pipeline (Draft -> Sent -> Viewed -> Approved / Changes requested -> Scheduled /
Published): :func:`send_for_review` emails the client's contact (adpilot/clients.py)
the review link in the client's language (adpilot/client_mail.py) from the agency's
name, records ``sentAt``/``sentTo`` on the approval, is idempotent for
:data:`SEND_IDEMPOTENT_S` and limited to :data:`SEND_PER_HOUR` sends per account and
hour. The first visit of the review page sets ``viewedAt`` (:func:`mark_viewed`).
:func:`remind_pending`, run by the scheduler tick, sends ONE reminder for a request
still pending :data:`REMIND_AFTER_S` after it was sent (``remindedAt``). The token
only ever travels in the email body: never in a subject, a log line or an
idempotency key.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Optional

APPROVALS = "approvals"
EVENTS = "approval_events"
COMMENTS = "approval_comments"
LINKS = "review_links"
DECISIONS = "approval_decisions"     # counters: one decision per version
STATUSES = ("pending", "approved", "changes_requested", "canceled")
ITEM_KINDS = ("creative", "image", "video", "post", "variant")
MAX_ITEMS = 20
MAX_COMMENT = 2000
MIN_TTL_H, MAX_TTL_H, DEFAULT_TTL_H = 1, 30 * 24, 7 * 24
HELD = "awaiting_approval"
SENDS = "approval_sends"             # counters: one reminder per sent version
SEND_PER_HOUR = 10
SEND_IDEMPOTENT_S = 10 * 60
REMIND_AFTER_S = 48 * 3600
_ID_RE = re.compile(r"^ap_[a-f0-9]{16}$")
_LID_RE = re.compile(r"^rl_[a-f0-9]{16}$")
_REF_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_LAYER_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class ApprovalError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from .store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _clip(v, n: int) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(v or "")).strip()[:n]


def actor_user(user: Optional[dict]) -> dict:
    u = user or {}
    return {"kind": "user", "id": _clip(u.get("id"), 64), "name": _clip(u.get("name") or u.get("email"), 80)}


def actor_reviewer(link: dict, name: str = "") -> dict:
    return {"kind": "reviewer", "id": _clip(link.get("id"), 64),
            "name": _clip(name or link.get("label") or "Reviewer", 80)}


# --------------------------------------------------------------------------- #
# Audit events
# --------------------------------------------------------------------------- #
def log_event(account_id: str, approval_id: str, action: str, actor: dict, *, version: int = 0,
              detail: str = "") -> dict:
    rec = {"approvalId": approval_id, "action": action[:40], "actor": actor, "version": int(version),
           "detail": _clip(detail, 500), "ts": _now_iso(), "tsEpoch": time.time()}
    rid = f"{int(time.time() * 1000):013d}-{secrets.token_hex(4)}"
    return _store().put_record(EVENTS, rid, rec, _aid(account_id))


def events(account_id: str, approval_id: str) -> list:
    rows = _store().list_records(EVENTS, _aid(account_id), where={"approvalId": approval_id}, limit=1000)
    return sorted(rows, key=lambda r: r.get("tsEpoch") or 0)


# --------------------------------------------------------------------------- #
# Snapshots of items
# --------------------------------------------------------------------------- #
def _gallery_id(v) -> Optional[str]:
    from . import gallery

    s = str(v or "")
    m = re.search(r"/(?:gallery|m/image)/([A-Za-z0-9_-]{8,128})", s)
    return gallery.clean_id(m.group(1) if m else s)


def _owned(media_id: Optional[str], aid: str) -> bool:
    from . import gallery

    return bool(media_id) and gallery.can_access(media_id, aid)


def snapshot_item(account_id: str, item: dict, brand: Optional[str] = None) -> dict:
    """Validate one requested item and freeze what the reviewer will see. A queued
    post must belong to ``brand`` (the approval's brand)."""
    aid = _aid(account_id)
    kind = str((item or {}).get("kind") or "")
    if kind not in ITEM_KINDS:
        raise ApprovalError(f"item kind must be one of {', '.join(ITEM_KINDS)}")
    ref = str(item.get("ref") or "")
    label = _clip(item.get("label"), 120)
    out: dict = {"kind": kind, "ref": ref, "label": label}
    if kind == "creative":
        from . import creative_doc as cd
        from . import gallery

        rec = cd.get_doc(ref, aid) if _REF_RE.match(ref) else None
        if not rec:
            raise ApprovalError("unknown creative", 404)
        doc = cd.parse_doc(rec)
        out["docVersion"] = rec.get("version")
        if isinstance(doc, cd.CreativeDoc):
            saved = gallery.save(cd.render_png(doc, aid), account_id=aid)
            if not saved:
                raise ApprovalError("could not render the creative", 500)
            out["imageId"] = saved[0]
            out["layers"] = [{"id": getattr(l, "id", None) or str(i), "type": l.type}
                             for i, l in enumerate(doc.layers)][:50]
        else:   # a video document: approve its rendered file when one is given
            vid = _gallery_id(item.get("video_id"))
            if vid:
                if not _owned(vid, aid):
                    raise ApprovalError("unknown video", 404)
                out["videoId"] = vid
    elif kind == "image":
        mid = _gallery_id(ref)
        if not _owned(mid, aid):
            raise ApprovalError("unknown image", 404)
        out["imageId"] = out["ref"] = mid
    elif kind == "video":
        mid = _gallery_id(ref)
        if not _owned(mid, aid):
            raise ApprovalError("unknown video", 404)
        out["videoId"] = out["ref"] = mid
    elif kind == "post":
        from .publish.scheduler import get_post

        post = get_post(ref, aid) if _REF_RE.match(ref) else None
        if not post or (brand is not None and post.get("brand") != brand):
            raise ApprovalError("unknown post", 404)
        out.update({"caption": _clip(post.get("caption"), 5000), "link": _clip(post.get("link"), 2048),
                    "platform": _clip(post.get("platform"), 20), "scheduledFor": post.get("scheduled_for")})
        media = [m for m in (post.get("media") or []) if isinstance(m, dict)]
        first = media[0] if media else {}
        mid = _gallery_id(first.get("media_id") or first.get("url") or post.get("image") or post.get("video"))
        if mid and _owned(mid, aid):
            out["videoId" if first.get("type") == "video" else "imageId"] = mid
    elif kind == "variant":
        out.update({"headline": _clip(item.get("headline"), 300),
                    "primaryText": _clip(item.get("primary_text") or item.get("primaryText"), 3000),
                    "cta": _clip(item.get("cta"), 40), "angle": _clip(item.get("angle"), 40)})
        mid = _gallery_id(item.get("image_id") or item.get("imageId"))
        if mid:
            if not _owned(mid, aid):
                raise ApprovalError("unknown image", 404)
            out["imageId"] = mid
        out["ref"] = ref if _REF_RE.match(ref) else "v_" + secrets.token_hex(6)
        if item.get("data") and isinstance(item["data"], dict):    # loop context (ad ids), not shown
            out["data"] = {k: _clip(v, 128) for k, v in list(item["data"].items())[:10]}
    return out


# --------------------------------------------------------------------------- #
# Approval requests
# --------------------------------------------------------------------------- #
def check_id(apid: str) -> str:
    if not isinstance(apid, str) or not _ID_RE.match(apid):
        raise ApprovalError("unknown approval", 404)
    return apid


def get(account_id: Optional[str], apid: str) -> Optional[dict]:
    try:
        check_id(apid)
    except ApprovalError:
        return None
    return _store().get_record(APPROVALS, apid, _aid(account_id))


def must_get(account_id: Optional[str], apid: str) -> dict:
    rec = get(account_id, apid)
    if not rec:
        raise ApprovalError("unknown approval", 404)
    return rec


def list_approvals(account_id: Optional[str], *, status: Optional[str] = None, brand: Optional[str] = None,
                   brands: Optional[set] = None, limit: int = 200) -> list:
    where = {}
    if status:
        if status not in STATUSES:
            raise ApprovalError("unknown status")
        where["status"] = status
    if brand:
        where["brand"] = brand
    rows = _store().list_records(APPROVALS, _aid(account_id), where=where or None, limit=min(limit, 1000))
    if brands is not None:
        rows = [r for r in rows if r.get("brand") in brands]
    return sorted(rows, key=lambda r: r.get("createdAtEpoch") or 0, reverse=True)


def create(account_id: Optional[str], *, brand: str, items: list, actor: dict, title: str = "",
           note: str = "", post_ids: Optional[list] = None, source: str = "manual") -> dict:
    aid = _aid(account_id)
    from .config import load_brands
    from . import clients

    if brand not in load_brands(account_id=aid):
        raise ApprovalError(f"unknown brand '{_clip(brand, 60)}'", 404)
    if not items or not isinstance(items, list):
        raise ApprovalError("add at least one item to approve")
    if len(items) > MAX_ITEMS:
        raise ApprovalError(f"at most {MAX_ITEMS} items per approval")
    snaps = [snapshot_item(aid, it if isinstance(it, dict) else {}, brand) for it in items]
    client = clients.client_for_brand(aid, brand)
    apid = "ap_" + secrets.token_hex(8)
    rec = {"title": _clip(title, 160) or f"{brand} — {len(snaps)} item{'s' if len(snaps) != 1 else ''}",
           "brand": brand, "clientId": (client or {}).get("id", ""), "status": "pending", "version": 1,
           "items": snaps, "note": _clip(note, 2000), "postIds": [p for p in (post_ids or []) if _REF_RE.match(str(p))],
           "requestedBy": actor, "createdAt": _now_iso(), "createdAtEpoch": time.time(),
           "decidedAt": None, "decidedBy": None, "source": _clip(source, 20)}
    out = _store().put_record(APPROVALS, apid, rec, aid)
    log_event(aid, apid, "requested", actor, version=1, detail=rec["note"])
    return out


def _set_posts(aid: str, rec: dict, release: bool, cancel: bool = False) -> None:
    from .publish.scheduler import get_post, save_post

    for pid in rec.get("postIds") or []:
        post = get_post(pid, aid)
        if not post or post.get("status") != HELD:
            continue
        post = dict(post)
        if cancel:
            post["status"] = "canceled"
        elif release:
            post["status"] = "scheduled" if post.get("scheduled_for") else "pending"
        else:
            continue
        post["approvalId"] = rec["id"]
        save_post(post)


def decide(account_id: Optional[str], apid: str, decision: str, actor: dict, note: str = "") -> dict:
    aid = _aid(account_id)
    rec = dict(must_get(aid, apid))
    if decision not in ("approve", "request_changes"):
        raise ApprovalError("decision must be approve or request_changes")
    if rec.get("status") != "pending":
        raise ApprovalError(f"this approval is {rec.get('status')} — nothing to decide", 409)
    # one decision per version, atomically (two reviewers clicking at once: the
    # second gets 409 and the approved hook runs once)
    if _store().add_counter(DECISIONS, apid, f"v{int(rec.get('version') or 1)}", 1, aid) > 1:
        raise ApprovalError("this version was already decided", 409)
    rec["status"] = "approved" if decision == "approve" else "changes_requested"
    rec["decidedAt"], rec["decidedBy"] = _now_iso(), actor
    rec["decisionNote"] = _clip(note, 2000)
    out = _store().put_record(APPROVALS, apid, rec, aid)
    log_event(aid, apid, "approved" if decision == "approve" else "changes_requested", actor,
              version=rec.get("version", 1), detail=note)
    if rec["status"] == "approved":
        _set_posts(aid, rec, release=True)
        _on_approved(aid, out)
    return out


def resubmit(account_id: Optional[str], apid: str, actor: dict, items: Optional[list] = None,
             note: str = "") -> dict:
    aid = _aid(account_id)
    rec = dict(must_get(aid, apid))
    if rec.get("status") not in ("changes_requested", "pending"):
        raise ApprovalError(f"this approval is {rec.get('status')}", 409)
    if items is not None:
        if not items or len(items) > MAX_ITEMS:
            raise ApprovalError(f"send 1..{MAX_ITEMS} items")
        rec["items"] = [snapshot_item(aid, it if isinstance(it, dict) else {}, rec.get("brand")) for it in items]
    else:   # re-snapshot the same refs (picks up the edited creative)
        rec["items"] = [snapshot_item(aid, {**it, "ref": it.get("ref"), "image_id": it.get("imageId"),
                                            "primary_text": it.get("primaryText"),
                                            "video_id": it.get("videoId")}, rec.get("brand"))
                        for it in rec.get("items") or []]
    rec["version"] = int(rec.get("version") or 1) + 1
    rec["status"] = "pending"
    rec["decidedAt"] = rec["decidedBy"] = None
    out = _store().put_record(APPROVALS, apid, rec, aid)
    log_event(aid, apid, "resubmitted", actor, version=rec["version"], detail=note)
    return out


def cancel(account_id: Optional[str], apid: str, actor: dict) -> dict:
    aid = _aid(account_id)
    rec = dict(must_get(aid, apid))
    if rec.get("status") in ("approved", "canceled"):
        raise ApprovalError(f"this approval is already {rec.get('status')}", 409)
    rec["status"] = "canceled"
    out = _store().put_record(APPROVALS, apid, rec, aid)
    _set_posts(aid, rec, release=False, cancel=True)
    log_event(aid, apid, "canceled", actor, version=rec.get("version", 1))
    return out


_APPROVED_HOOKS: list = []


def on_approved(fn):
    """Register ``fn(account_id, approval)`` to run when a request is approved
    (the closed loop uses it to swap in approved variants)."""
    _APPROVED_HOOKS.append(fn)
    return fn


def _on_approved(aid: str, rec: dict) -> None:
    import logging

    for fn in list(_APPROVED_HOOKS):
        try:
            fn(aid, rec)
        except Exception as e:   # a hook never undoes the client's decision
            logging.getLogger("adpilot.approvals").error("approval hook failed: %s", e)


# --------------------------------------------------------------------------- #
# Comments
# --------------------------------------------------------------------------- #
def _pin(p) -> Optional[dict]:
    if not isinstance(p, dict):
        return None
    out: dict = {}
    for k in ("x", "y"):
        if k in p and p[k] is not None:
            try:
                v = float(p[k])
            except (TypeError, ValueError):
                raise ApprovalError("pin x and y must be numbers between 0 and 1")
            if not (0.0 <= v <= 1.0):
                raise ApprovalError("pin x and y must be numbers between 0 and 1")
            out[k] = round(v, 4)
    if p.get("t") is not None:
        try:
            t = float(p["t"])
        except (TypeError, ValueError):
            raise ApprovalError("pin t must be a number of seconds")
        if not (0 <= t <= 24 * 3600):
            raise ApprovalError("pin t must be a number of seconds")
        out["t"] = round(t, 2)
    if p.get("layer_id"):
        lid = str(p["layer_id"])
        if not _LAYER_RE.match(lid):
            raise ApprovalError("bad layer id")
        out["layer_id"] = lid
    return out or None


def add_comment(account_id: Optional[str], apid: str, actor: dict, *, text: str, item: int = 0,
                pin=None) -> dict:
    aid = _aid(account_id)
    rec = must_get(aid, apid)
    if rec.get("status") == "canceled":
        raise ApprovalError("this approval was canceled", 409)
    text = _clip(text, MAX_COMMENT)
    if not text:
        raise ApprovalError("write a comment")
    try:
        item = int(item)
    except (TypeError, ValueError):
        raise ApprovalError("bad item")
    if not (0 <= item < len(rec.get("items") or [])):
        raise ApprovalError("bad item")
    cm = {"approvalId": apid, "version": int(rec.get("version") or 1), "item": item, "text": text,
          "pin": _pin(pin), "author": actor, "ts": _now_iso(), "tsEpoch": time.time(), "resolved": False}
    out = _store().put_record(COMMENTS, f"{int(time.time()*1000):013d}-{secrets.token_hex(4)}", cm, aid)
    log_event(aid, apid, "commented", actor, version=cm["version"], detail=text[:200])
    return out


def comments(account_id: Optional[str], apid: str) -> list:
    rows = _store().list_records(COMMENTS, _aid(account_id), where={"approvalId": apid}, limit=1000)
    return sorted(rows, key=lambda r: r.get("tsEpoch") or 0)


# --------------------------------------------------------------------------- #
# Review links (magic links)
# --------------------------------------------------------------------------- #
def _key() -> bytes:
    from .auth import _secret

    return hmac.new(_secret(), b"adpilot-review-link-v1", hashlib.sha256).digest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(payload: dict) -> str:
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = _b64(hmac.new(_key(), body.encode("ascii"), hashlib.sha256).digest())
    return f"rv1.{body}.{sig}"


def create_link(account_id: Optional[str], apid: str, actor: dict, *, label: str = "",
                ttl_hours: int = DEFAULT_TTL_H) -> dict:
    aid = _aid(account_id)
    rec = must_get(aid, apid)
    if rec.get("status") == "canceled":
        raise ApprovalError("this approval was canceled", 409)
    try:
        ttl = int(ttl_hours)
    except (TypeError, ValueError):
        raise ApprovalError("ttl_hours must be a number")
    ttl = max(MIN_TTL_H, min(MAX_TTL_H, ttl))
    lid = "rl_" + secrets.token_hex(8)
    exp = int(time.time()) + ttl * 3600
    link = {"approvalId": apid, "label": _clip(label, 80), "expiresAt": exp, "revoked": False,
            "createdBy": actor, "createdAt": _now_iso(), "lastUsedAt": None}
    _store().put_record(LINKS, lid, link, aid)
    log_event(aid, apid, "link_created", actor, version=rec.get("version", 1),
              detail=f"{lid} {link['label']}".strip())
    token = _sign({"a": aid, "l": lid, "e": exp})
    return {"id": lid, "token": token, "expires_at": exp, "label": link["label"]}


def list_links(account_id: Optional[str], apid: str) -> list:
    rows = _store().list_records(LINKS, _aid(account_id), where={"approvalId": apid}, limit=200)
    return [{"id": r["id"], "label": r.get("label"), "expiresAt": r.get("expiresAt"),
             "revoked": bool(r.get("revoked")), "createdAt": r.get("createdAt"),
             "lastUsedAt": r.get("lastUsedAt")} for r in rows]


def revoke_link(account_id: Optional[str], apid: str, lid: str, actor: dict) -> bool:
    aid = _aid(account_id)
    if not isinstance(lid, str) or not _LID_RE.match(lid):
        return False
    link = _store().get_record(LINKS, lid, aid)
    if not link or link.get("approvalId") != apid:
        return False
    link = dict(link)
    link["revoked"] = True
    _store().put_record(LINKS, lid, link, aid)
    log_event(aid, apid, "link_revoked", actor, detail=lid)
    return True


def verify_token(token: str, *, host_account: Optional[str] = None) -> tuple:
    """(account_id, link, approval) for a valid token; raises ApprovalError(401/404).
    ``host_account``: when the request came in on an agency's custom hostname, only
    that agency's links are valid there."""
    bad = ApprovalError("this review link is invalid or has expired", 401)
    if not isinstance(token, str) or len(token) > 600 or not token.startswith("rv1."):
        raise bad
    try:
        _, body, sig = token.split(".", 2)
        want = _b64(hmac.new(_key(), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(want, sig):
            raise bad
        payload = json.loads(_unb64(body))
        aid, lid, exp = str(payload["a"]), str(payload["l"]), int(payload["e"])
    except ApprovalError:
        raise
    except Exception:
        raise bad from None
    if exp < time.time() or not _LID_RE.match(lid):
        raise bad
    if host_account is not None and host_account != aid:
        raise bad
    link = _store().get_record(LINKS, lid, aid)
    if not link or link.get("revoked") or int(link.get("expiresAt") or 0) < time.time():
        raise bad
    rec = get(aid, link.get("approvalId", ""))
    if not rec:
        raise bad
    return aid, link, rec


def touch_link(aid: str, link: dict) -> None:
    try:
        l2 = dict(link)
        l2["lastUsedAt"] = _now_iso()
        _store().put_record(LINKS, link["id"], l2, aid)
    except Exception:
        pass


def mark_viewed(aid: str, rec: dict) -> None:
    """The client opened the review page: remember the first time (the "Viewed" stage
    of the pipeline). Never raises."""
    if rec.get("viewedAt"):
        return
    try:
        r2 = dict(rec)
        r2["viewedAt"] = _now_iso()
        _store().put_record(APPROVALS, rec["id"], r2, aid)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Sending the review to the client (email) and the one reminder
# --------------------------------------------------------------------------- #
def _mask(addr: str) -> str:
    name, _, dom = str(addr or "").partition("@")
    return (name[:2] + "***@" + dom) if dom else "***"


def sender_name(account_id: Optional[str]) -> str:
    """Whose name the client sees: the white-label agency name, else the workspace name."""
    aid = _aid(account_id)
    try:
        from . import whitelabel as wl

        name = str((wl.get_branding(aid) or {}).get("name") or "").strip()
        if name:
            return name
    except Exception:
        pass
    try:
        from . import accounts

        return str(accounts.tenant_name(aid) or "").strip() or "Your agency"
    except Exception:
        return "Your agency"


def _brand_label(aid: str, slug: str) -> str:
    try:
        from .config import load_brands

        b = load_brands(account_id=aid).get(slug)
        return str(getattr(b, "name", "") or "").strip() or slug
    except Exception:
        return slug


def _mailer():
    from . import email as mail

    return mail


def _mail_ready() -> None:
    # the development mailer logs the whole body: a review link must never end up there
    if _mailer().provider() == "log":
        raise ApprovalError("email isn't set up for this workspace yet — copy the review link instead", 503)


def _idem(*parts) -> str:
    # a stable key per (account, approval, version, link, kind): never the token itself
    return "adpilot-review-" + hashlib.sha256(":".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:40]


def send_for_review(account_id: Optional[str], apid: str, actor: dict, *, origin: str,
                    sender: Optional[str] = None) -> dict:
    """Email the client's contact a fresh review link for a pending approval.
    Idempotent for :data:`SEND_IDEMPOTENT_S` (same version, same address: no second
    email), at most :data:`SEND_PER_HOUR` sends per account and hour. Returns the
    public view plus ``sent`` (False when the earlier send still counts)."""
    from . import client_mail, clients, ratelimit

    aid = _aid(account_id)
    rec = dict(must_get(aid, apid))
    if rec.get("status") != "pending":
        raise ApprovalError(f"this approval is {rec.get('status')} — only a pending request can be sent", 409)
    client = clients.client_for_brand(aid, str(rec.get("brand") or ""))
    to = str((client or {}).get("contactEmail") or "").strip().lower()
    if not client:
        raise ApprovalError("assign this brand to a client first", 400)
    if not to:
        raise ApprovalError("add a contact email to the client first", 400)
    version = int(rec.get("version") or 1)
    now = time.time()
    if (rec.get("sentTo") == to and int(rec.get("sentVersion") or 0) == version
            and now - float(rec.get("sentAtEpoch") or 0) < SEND_IDEMPOTENT_S):
        out = public_view(aid, rec, for_reviewer=False)
        out.update({"sent": False, "sentAt": rec.get("sentAt"), "sentTo": to})
        return out
    _mail_ready()
    if not ratelimit.allow(f"approval-send:{aid}", SEND_PER_HOUR, window=3600):
        raise ApprovalError(f"at most {SEND_PER_HOUR} review emails per hour — try again later", 429)
    label = str((client or {}).get("contactName") or "").strip() or to
    link = create_link(aid, apid, actor, label=label, ttl_hours=DEFAULT_TTL_H)
    url = f"{str(origin or '').rstrip('/')}/review#{link['token']}"
    hours = max(1, int((int(link["expires_at"]) - now) // 3600))
    subject, text = client_mail.review_request((client or {}).get("contactLang"), sender=sender or sender_name(aid),
                                               brand=_brand_label(aid, str(rec.get("brand") or "")),
                                               items=len(rec.get("items") or []), hours=hours, url=url)
    if not _mailer().send(to, subject, text, idempotency_key=_idem(aid, apid, version, link["id"], "req")):
        raise ApprovalError("the review email could not be sent — copy the review link instead", 502)
    rec.update({"sentAt": _now_iso(), "sentAtEpoch": now, "sentTo": to, "sentVersion": version,
                "sentLinkId": link["id"], "sentOrigin": str(origin or "").rstrip("/"),
                "sentCount": int(rec.get("sentCount") or 0) + 1, "remindedAt": None})
    out_rec = _store().put_record(APPROVALS, apid, rec, aid)
    log_event(aid, apid, "sent", actor, version=version, detail=_mask(to))
    out = public_view(aid, out_rec, for_reviewer=False)
    out.update({"sent": True, "sentAt": rec["sentAt"], "sentTo": to})
    return out


def _remind_one(rec: dict, now: float) -> bool:
    """One reminder for one approval; True when an email went out."""
    from . import client_mail, clients

    aid = _aid(rec.get("accountId"))
    apid = str(rec.get("id") or "")
    lid = str(rec.get("sentLinkId") or "")
    if not _LID_RE.match(lid):
        return False
    link = _store().get_record(LINKS, lid, aid)
    exp = int((link or {}).get("expiresAt") or 0)
    if not link or link.get("revoked") or exp <= now + 3600:        # expired (or about to): nothing to open
        return False
    version = int(rec.get("version") or 1)
    # claim first, atomically: two ticks never send two reminders
    if _store().add_counter(SENDS, apid, f"rem{version}", 1, aid) > 1:
        return False
    r2 = dict(rec)
    r2["remindedAt"] = _now_iso()
    _store().put_record(APPROVALS, apid, r2, aid)
    client = clients.client_for_brand(aid, str(rec.get("brand") or "")) or {}
    to = str(client.get("contactEmail") or rec.get("sentTo") or "").strip().lower()
    if not to:
        return False
    url = f"{str(rec.get('sentOrigin') or '').rstrip('/')}/review#{_sign({'a': aid, 'l': lid, 'e': exp})}"
    subject, text = client_mail.review_reminder(client.get("contactLang"), sender=sender_name(aid),
                                                brand=_brand_label(aid, str(rec.get("brand") or "")),
                                                items=len(rec.get("items") or []),
                                                hours=max(1, int((exp - now) // 3600)), url=url)
    sent = bool(_mailer().send(to, subject, text, idempotency_key=_idem(aid, apid, version, lid, "rem")))
    if sent:
        log_event(aid, apid, "reminded", {"kind": "system", "id": "scheduler", "name": "Scheduler"},
                  version=version, detail=_mask(to))
    return sent


def remind_pending(now: Optional[float] = None, limit: int = 500) -> int:
    """Scheduler tick: email ONE reminder for every approval that was sent at least
    :data:`REMIND_AFTER_S` ago, is still pending, was not reminded yet and whose link
    is still valid. Returns the number of reminders sent. Never raises for one record."""
    import logging

    now = float(now if now is not None else time.time())
    if _mailer().provider() == "log":
        return 0
    n = 0
    try:
        rows = _store().list_all_records(APPROVALS, where={"status": "pending"}, limit=limit)
    except Exception:
        return 0
    for rec in rows:
        sent_at = float(rec.get("sentAtEpoch") or 0)
        if not sent_at or rec.get("remindedAt") or now - sent_at < REMIND_AFTER_S:
            continue
        try:
            if _remind_one(rec, now):
                n += 1
        except Exception as e:       # one bad record never stops the sweep
            logging.getLogger("adpilot.approvals").warning("review reminder skipped: %s", type(e).__name__)
    return n


def pipeline(aid: str, rec: dict) -> dict:
    """The client-pipeline fields the studio draws (Draft -> Sent -> Viewed -> decision
    -> Scheduled / Published). ``publishState`` is ``published`` when a held post of an
    approved request went live, ``scheduled`` while it waits in the queue, else None."""
    state = None
    if rec.get("status") == "approved" and rec.get("postIds"):
        from .publish.scheduler import get_post

        for pid in list(rec.get("postIds") or [])[:MAX_ITEMS]:
            st = str(((get_post(pid, aid) or {}).get("status")) or "")
            if st == "posted":
                state = "published"
                break
            if st in ("scheduled", "pending", "processing", "scheduled_remote", "retrying"):
                state = "scheduled"
    return {"sentAt": rec.get("sentAt"), "sentTo": rec.get("sentTo"), "viewedAt": rec.get("viewedAt"),
            "remindedAt": rec.get("remindedAt"), "publishState": state}


# --------------------------------------------------------------------------- #
# Views
# --------------------------------------------------------------------------- #
def _media_urls(it: dict, ttl: int) -> dict:
    from . import media_urls

    out = {}
    if it.get("imageId"):
        out["image_url"] = media_urls.sign(it["imageId"], "image", ttl=ttl)
    if it.get("videoId"):
        out["video_url"] = media_urls.sign(it["videoId"], "video", ttl=ttl)
    return out


def public_view(aid: str, rec: dict, *, ttl: int = 3600, for_reviewer: bool = True) -> dict:
    """The approval as a reviewer (or the team) sees it: no internal ids of other
    accounts, signed short-lived media URLs."""
    items = []
    for i, it in enumerate(rec.get("items") or []):
        view = {"index": i, "kind": it.get("kind"), "label": it.get("label") or "",
                "headline": it.get("headline"), "primaryText": it.get("primaryText"),
                "caption": it.get("caption"), "link": it.get("link"), "cta": it.get("cta"),
                "platform": it.get("platform"), "scheduledFor": it.get("scheduledFor"),
                "layers": it.get("layers") or []}
        view.update(_media_urls(it, ttl))
        if not for_reviewer:
            view["ref"] = it.get("ref")
        items.append(view)
    cms = [{"id": c["id"], "item": c.get("item"), "version": c.get("version"), "text": c.get("text"),
            "pin": c.get("pin"), "author": {"kind": (c.get("author") or {}).get("kind"),
                                            "name": (c.get("author") or {}).get("name")},
            "ts": c.get("ts")} for c in comments(aid, rec["id"])]
    evs = [{"action": e.get("action"), "version": e.get("version"), "ts": e.get("ts"),
            "actor": {"kind": (e.get("actor") or {}).get("kind"), "name": (e.get("actor") or {}).get("name")}}
           for e in events(aid, rec["id"]) if e.get("action") not in ("viewed",) or not for_reviewer]
    return {"id": rec["id"], "title": rec.get("title"), "brand": rec.get("brand"), "status": rec.get("status"),
            "version": rec.get("version"), "note": rec.get("note"), "items": items, "comments": cms,
            "events": evs, "createdAt": rec.get("createdAt"), "decidedAt": rec.get("decidedAt"),
            "decidedBy": (rec.get("decidedBy") or {}).get("name") if rec.get("decidedBy") else None}


# --------------------------------------------------------------------------- #
# Publishing gate
# --------------------------------------------------------------------------- #
def hold_posts(account_id: Optional[str], brand: str, posts: list, *, actor: dict) -> dict:
    """Hold posts (one per destination) for the client's sign-off: they are stored
    ``awaiting_approval`` (the scheduler skips them) under one approval request.
    Approving releases them to the queue; cancelling cancels them. Posts created
    already held (``scheduler.enqueue(held=True)``, as ``POST /publish`` does) are
    not written again before the request exists. Returns ``{"approval_id", "posts"}``."""
    from .publish.scheduler import save_post

    aid = _aid(account_id)
    held = [p if p.get("status") == HELD else save_post({**dict(p), "status": HELD}) for p in posts]
    nets = ", ".join(dict.fromkeys(str(p.get("platform") or "") for p in held)) or "post"
    ap = create(aid, brand=brand, items=[{"kind": "post", "ref": p["id"]} for p in held][:MAX_ITEMS],
                actor=actor, title=f"{brand} — {nets} post", post_ids=[p["id"] for p in held],
                source="publish")
    out = [save_post({**p, "approvalId": ap["id"]}) for p in held]
    return {"approval_id": ap["id"], "posts": out}
