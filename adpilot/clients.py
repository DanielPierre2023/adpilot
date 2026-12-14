"""Client workspaces inside an agency account.

An agency account groups its brands per *client*. Each client has its own brands,
an approval rule (``requireApproval``: nothing for this client's brands goes live
without a client sign-off) and an optional contact. Members can be limited to some
clients: a restricted member only sees and works on those clients' brands.

Storage (tenant records, see adpilot/store/records.py):

* ``clients/<cid>``        {name, brands[], requireApproval, contactName, contactEmail,
                            contactLang, notes, archived, createdAt, createdBy}

The contact is who receives review requests (adpilot/approvals.py ``send_for_review``):
``contactEmail`` is validated, ``contactLang`` (``en``/``ro``/``el``/``fr``/``de``, default
``en``) picks the language of those emails.
* ``client_access/<uid>``  {restricted: bool, clients: [cid...]} for one member

A brand belongs to at most one client. Brands that belong to no client are visible
only to unrestricted users.

Plans: client workspaces are an Agency feature (``agency``, ``agency_pro``,
``enterprise`` and the house ``owner`` plan). The number of clients is bounded by the
plan's brand limit (each client needs at least one brand to be useful).

Usage export (``usage_rows`` / ``usage_csv``): per client and brand, for a period:
house credits spent, BYO generations, videos, publishes and paid-ad spend. CSV
cells are protected against formula injection.
"""
from __future__ import annotations

import csv
import io
import re
import secrets
from datetime import datetime, timezone
from typing import Iterable, Optional

CLIENTS = "clients"
ACCESS = "client_access"
AGENCY_PLANS = ("agency", "agency_pro", "enterprise", "owner")
MAX_CLIENTS_HARD = 500
_NAME_MAX = 80
CONTACT_LANGS = ("en", "ro", "el", "fr", "de")
_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,24}$")
_CID_RE = re.compile(r"^c_[a-f0-9]{12}$")


class ClientError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from .store import get_store

    return get_store()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _aid(account_id: Optional[str]) -> str:
    return (account_id or "default").strip().lower() or "default"


# --------------------------------------------------------------------------- #
# Plan gate
# --------------------------------------------------------------------------- #
def agency_enabled(account_id: Optional[str]) -> bool:
    from . import entitlements as ent

    try:
        return ent.plan_of(_aid(account_id)) in AGENCY_PLANS
    except Exception:
        return False


def require_agency(account_id: Optional[str]) -> None:
    if not agency_enabled(account_id):
        raise ClientError("client workspaces are part of the Agency plans — upgrade to use them", 402)


# --------------------------------------------------------------------------- #
# Clients
# --------------------------------------------------------------------------- #
def _clean_name(v) -> str:
    name = re.sub(r"\s+", " ", str(v or "")).strip()[:_NAME_MAX]
    if not name:
        raise ClientError("give the client a name")
    return name


def _clean_email(v) -> str:
    e = str(v or "").strip().lower()[:254]
    if e and not _EMAIL_RE.match(e):
        raise ClientError("enter a valid contact email")
    return e


def _clean_lang(v) -> str:
    """The contact's language: one of CONTACT_LANGS (empty -> ``en``)."""
    lang = str(v or "").strip().lower().replace("_", "-").split("-", 1)[0]
    if not lang:
        return "en"
    if lang not in CONTACT_LANGS:
        raise ClientError("contact language must be one of " + ", ".join(CONTACT_LANGS))
    return lang


def check_cid(cid: str) -> str:
    if not isinstance(cid, str) or not _CID_RE.match(cid):
        raise ClientError("unknown client", 404)
    return cid


def list_clients(account_id: Optional[str], include_archived: bool = False) -> list:
    try:
        rows = _store().list_records(CLIENTS, _aid(account_id), limit=1000)
    except Exception:
        return []
    rows = [r for r in rows if include_archived or not r.get("archived")]
    return sorted(rows, key=lambda r: (r.get("name") or "").lower())


def get_client(account_id: Optional[str], cid: str) -> Optional[dict]:
    try:
        check_cid(cid)
    except ClientError:
        return None
    return _store().get_record(CLIENTS, cid, _aid(account_id))


def _limit(account_id: str) -> int:
    from . import entitlements as ent

    lim = ent.brand_limit(account_id)
    return MAX_CLIENTS_HARD if lim < 0 else min(MAX_CLIENTS_HARD, max(1, lim))


def create_client(account_id: Optional[str], data: dict, actor: Optional[dict] = None) -> dict:
    aid = _aid(account_id)
    require_agency(aid)
    if len(list_clients(aid)) >= _limit(aid):
        raise ClientError("your plan's client limit is reached (one client per brand slot) — "
                          "add a brand or upgrade", 402)
    rec = {"name": _clean_name(data.get("name")), "brands": [],
           "requireApproval": bool(data.get("requireApproval", data.get("require_approval", False))),
           "contactName": str(data.get("contactName") or data.get("contact_name") or "").strip()[:_NAME_MAX],
           "contactEmail": _clean_email(data.get("contactEmail") or data.get("contact_email")),
           "contactLang": _clean_lang(data.get("contactLang") or data.get("contact_lang")),
           "notes": str(data.get("notes") or "")[:1000], "archived": False,
           "createdAt": _now(), "createdBy": str((actor or {}).get("id") or "")[:64]}
    cid = "c_" + secrets.token_hex(6)
    out = _store().put_record(CLIENTS, cid, rec, aid)
    for slug in data.get("brands") or []:
        assign_brand(aid, cid, slug)
    return get_client(aid, cid) or out


def update_client(account_id: Optional[str], cid: str, patch: dict) -> dict:
    aid = _aid(account_id)
    rec = get_client(aid, cid)
    if not rec:
        raise ClientError("unknown client", 404)
    rec = dict(rec)
    if "name" in patch:
        rec["name"] = _clean_name(patch.get("name"))
    for src, dst in (("requireApproval", "requireApproval"), ("require_approval", "requireApproval"),
                     ("archived", "archived")):
        if src in patch:
            rec[dst] = bool(patch[src])
    for src, dst in (("contactName", "contactName"), ("contact_name", "contactName")):
        if src in patch:
            rec[dst] = str(patch.get(src) or "").strip()[:_NAME_MAX]
    for src in ("contactEmail", "contact_email"):
        if src in patch:
            rec["contactEmail"] = _clean_email(patch.get(src))
    for src in ("contactLang", "contact_lang"):
        if src in patch:
            rec["contactLang"] = _clean_lang(patch.get(src))
    if "notes" in patch:
        rec["notes"] = str(patch.get("notes") or "")[:1000]
    return _store().put_record(CLIENTS, cid, rec, aid)


def delete_client(account_id: Optional[str], cid: str) -> bool:
    aid = _aid(account_id)
    if not get_client(aid, cid):
        return False
    ok = bool(_store().delete_record(CLIENTS, cid, aid))
    for a in _store().list_records(ACCESS, aid, limit=1000):
        if cid in (a.get("clients") or []):
            a = dict(a)
            a["clients"] = [c for c in a["clients"] if c != cid]
            _store().put_record(ACCESS, a["id"], a, aid)
    return ok


def _account_brands(aid: str) -> set:
    from .config import load_brands

    try:
        return set(load_brands(account_id=aid))
    except Exception:
        return set()


def assign_brand(account_id: Optional[str], cid: str, slug: str) -> dict:
    """Put ``slug`` under client ``cid`` (moving it from any other client)."""
    aid = _aid(account_id)
    rec = get_client(aid, cid)
    if not rec:
        raise ClientError("unknown client", 404)
    slug = str(slug or "").strip()
    if slug not in _account_brands(aid):
        raise ClientError(f"unknown brand '{slug[:60]}'", 404)
    for other in list_clients(aid, include_archived=True):
        if other["id"] != cid and slug in (other.get("brands") or []):
            o = dict(other)
            o["brands"] = [b for b in o["brands"] if b != slug]
            _store().put_record(CLIENTS, o["id"], o, aid)
    rec = dict(rec)
    if slug not in (rec.get("brands") or []):
        rec["brands"] = list(rec.get("brands") or []) + [slug]
    return _store().put_record(CLIENTS, cid, rec, aid)


def unassign_brand(account_id: Optional[str], cid: str, slug: str) -> dict:
    aid = _aid(account_id)
    rec = get_client(aid, cid)
    if not rec:
        raise ClientError("unknown client", 404)
    rec = dict(rec)
    rec["brands"] = [b for b in (rec.get("brands") or []) if b != slug]
    return _store().put_record(CLIENTS, cid, rec, aid)


def client_for_brand(account_id: Optional[str], slug: str) -> Optional[dict]:
    for c in list_clients(account_id, include_archived=True):
        if slug in (c.get("brands") or []):
            return c
    return None


def requires_approval(account_id: Optional[str], slug: str) -> bool:
    c = client_for_brand(account_id, slug)
    return bool(c and c.get("requireApproval") and not c.get("archived"))


# --------------------------------------------------------------------------- #
# Per-member access
# --------------------------------------------------------------------------- #
def get_access(account_id: Optional[str], uid: str) -> dict:
    try:
        rec = _store().get_record(ACCESS, uid, _aid(account_id)) if uid else None
    except Exception:
        rec = None
    return {"restricted": bool((rec or {}).get("restricted")), "clients": list((rec or {}).get("clients") or [])}


def set_access(account_id: Optional[str], uid: str, restricted: bool, client_ids: Iterable) -> dict:
    aid = _aid(account_id)
    known = {c["id"] for c in list_clients(aid, include_archived=True)}
    ids = []
    for c in client_ids or []:
        if c not in known:
            raise ClientError("unknown client", 404)
        if c not in ids:
            ids.append(c)
    return _store().put_record(ACCESS, uid, {"restricted": bool(restricted), "clients": ids}, aid)


def inherit_access(account_id: Optional[str], actor: Optional[dict], uid: str) -> dict:
    """Give member ``uid`` the same client restriction as ``actor`` (a restricted
    member never creates someone who sees more clients than it does)."""
    aid = _aid(account_id)
    mine = get_access(aid, str((actor or {}).get("id") or ""))
    known = {c["id"] for c in list_clients(aid, include_archived=True)}
    return _store().put_record(ACCESS, uid, {"restricted": True,
                                             "clients": [c for c in mine["clients"] if c in known]}, aid)


def can_manage_member(actor: Optional[dict], target: Optional[dict]) -> bool:
    """A member limited to some clients only manages members limited to (a subset
    of) the same clients; unrestricted actors are not limited here."""
    from .team import is_owner

    if is_owner(actor) or allowed_brands(actor) is None:
        return True
    from . import accounts

    aid = accounts.current_account_id(actor)
    mine = set(get_access(aid, str((actor or {}).get("id") or ""))["clients"])
    theirs = get_access(aid, str((target or {}).get("id") or ""))
    return theirs["restricted"] and set(theirs["clients"]) <= mine


def allowed_brands(user: Optional[dict]) -> Optional[set]:
    """None = every brand of the account; else the set of brand slugs this user may use."""
    from .auth import is_platform_admin

    u = user or {}
    if not u or u.get("bootstrap") or u.get("role") == "owner" or is_platform_admin(u):
        return None
    from . import accounts

    aid = accounts.current_account_id(u)
    acc = get_access(aid, str(u.get("id") or ""))
    if not acc["restricted"]:
        return None
    out: set = set()
    for c in list_clients(aid):
        if c["id"] in acc["clients"]:
            out.update(c.get("brands") or [])
    return out


def brand_allowed(user: Optional[dict], slug: str) -> bool:
    allowed = allowed_brands(user)
    return allowed is None or slug in allowed


# --------------------------------------------------------------------------- #
# Usage / cost export
# --------------------------------------------------------------------------- #
def _parse_ts(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def _month_bounds(month: Optional[str]) -> tuple:
    now = datetime.now(timezone.utc)
    if month:
        m = re.fullmatch(r"(\d{4})-(\d{2})", month.strip())
        if not m or not (1 <= int(m.group(2)) <= 12):
            raise ClientError("month must look like 2026-12")
        y, mo = int(m.group(1)), int(m.group(2))
    else:
        y, mo = now.year, now.month
    start = datetime(y, mo, 1, tzinfo=timezone.utc)
    end = datetime(y + (mo == 12), 1 if mo == 12 else mo + 1, 1, tzinfo=timezone.utc)
    return start.timestamp(), end.timestamp(), f"{y:04d}-{mo:02d}"


def usage_rows(account_id: Optional[str], month: Optional[str] = None,
               brands: Optional[set] = None) -> list:
    """One row per (client, brand) with the period's usage. ``brands`` limits the rows
    (a restricted member's export)."""
    aid = _aid(account_id)
    t0, t1, label = _month_bounds(month)
    by_brand: dict = {}

    def row(slug: str) -> dict:
        return by_brand.setdefault(slug, {"brand": slug, "credits": 0, "byo_generations": 0,
                                          "images": 0, "videos": 0, "publishes": 0, "ad_spend": 0.0,
                                          "ad_currency": ""})

    s = _store()
    try:
        res = s.list_records("reservations", aid, where={"status": "committed"}, limit=1000)
    except Exception:
        res = []
    for r in res:
        if not (t0 <= _parse_ts(r.get("ts")) < t1):
            continue
        slug = str((r.get("meta") or {}).get("brand") or "")
        if not slug:
            continue
        x = row(slug)
        used_units = int(r.get("usedUnits") or 0)
        if r.get("byo"):
            x["byo_generations"] += used_units
        else:
            x["credits"] += int(r.get("usedCredits") or 0)
        if r.get("kind") == "video":
            x["videos"] += used_units
        elif r.get("kind") == "image":
            x["images"] += used_units
    try:
        posts = s.list_records("posts", aid, where={"status": "posted"}, limit=1000)
    except Exception:
        posts = []
    for p in posts:
        when = _parse_ts(p.get("posted_at") or p.get("scheduled_for") or p.get("created_at"))
        if t0 <= when < t1 and p.get("brand"):
            row(str(p["brand"]))["publishes"] += 1
    try:
        ins = s.list_records("ad_insights", aid, limit=1000)
    except Exception:
        ins = []
    for i in ins:
        day = _parse_ts(str(i.get("date") or "") + "T00:00:00+00:00")
        if t0 <= day < t1 and i.get("brand"):
            x = row(str(i["brand"]))
            x["ad_spend"] = round(x["ad_spend"] + float(i.get("spend") or 0), 2)
            x["ad_currency"] = str(i.get("currency") or x["ad_currency"])
    owner = {}
    for c in list_clients(aid, include_archived=True):
        for b in c.get("brands") or []:
            owner[b] = c
            row(b)
    out = []
    for slug, x in sorted(by_brand.items()):
        if brands is not None and slug not in brands:
            continue
        c = owner.get(slug) or {}
        out.append({"month": label, "client_id": c.get("id", ""), "client": c.get("name", ""), **x})
    return sorted(out, key=lambda r: (r["client"].lower(), r["brand"]))


_CSV_FIELDS = ("month", "client_id", "client", "brand", "credits", "byo_generations", "images",
               "videos", "publishes", "ad_spend", "ad_currency")


def _cell(v) -> str:
    s = "" if v is None else str(v)
    if s[:1] in ("=", "+", "-", "@", "\t", "\r") and not re.fullmatch(r"-?\d+(\.\d+)?", s):
        s = "'" + s                     # spreadsheet formula injection guard
    return s


def usage_csv(rows: list) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(_CSV_FIELDS)
    for r in rows:
        w.writerow([_cell(r.get(k)) for k in _CSV_FIELDS])
    return buf.getvalue()


def public(rec: Optional[dict]) -> Optional[dict]:
    if not rec:
        return None
    keep = ("id", "name", "brands", "requireApproval", "contactName", "contactEmail", "notes",
            "archived", "createdAt")
    out = {k: rec.get(k) for k in keep}
    out["contactLang"] = rec.get("contactLang") or "en"     # clients saved before the field existed
    return out


__all__ = ["ClientError", "CONTACT_LANGS", "agency_enabled", "require_agency", "list_clients", "get_client", "create_client",
           "update_client", "delete_client", "assign_brand", "unassign_brand", "client_for_brand",
           "requires_approval", "get_access", "set_access", "inherit_access", "can_manage_member", "allowed_brands", "brand_allowed",
           "usage_rows", "usage_csv", "public"]
