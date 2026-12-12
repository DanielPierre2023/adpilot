"""White-label branding per agency and custom review domains.

Branding (record ``whitelabel/brand`` of the account) is applied to the client review
pages: the agency's name, logo (a gallery image the account owns) and colours, and,
on Agency plans, hiding the "Powered by AdPilot" line.

Custom hostnames map a host such as ``review.agency.com`` to one agency account.
On that host the review pages carry the agency's branding and accept only that
agency's review links. The mapping lives in the platform collection
``custom_hosts/<hostname>`` (account ``__platform__``) with the agency id in
``tenant``; the account keeps a copy in ``custom_host/<hostname>`` for listing.

TLS and routing for custom hostnames use Cloudflare for SaaS. When
``CLOUDFLARE_API_TOKEN`` and ``CLOUDFLARE_ZONE_ID`` are set, adding a hostname also
creates the Cloudflare custom hostname (POST /zones/{zone}/custom_hostnames with
``ssl.method=http``, ``type=dv``) and the status call refreshes it. Without them the
hostname is stored as ``manual`` and the operator creates it in the dashboard. The
owner's setup steps are in ARCHITECTURE.md ("Agency features").

A hostname is SERVED (``tenant_for_host`` binds it to its agency) only once it is
verified: Cloudflare reports the custom hostname ``active`` (ownership proven), or,
for a manual hostname, a platform admin marks it verified (``mark_verified``) after
creating it in the dashboard. Until then the claim binds nothing, so claiming a
hostname one doesn't control has no effect on the requests that host receives.
"""
from __future__ import annotations

import ipaddress
import os
import re
import time
from typing import Optional
from urllib.parse import urlparse

WL = "whitelabel"
WL_RID = "brand"
HOSTS = "custom_hosts"            # platform index: hostname -> tenant
ACCT_HOSTS = "custom_host"        # per-account copy
PLATFORM = "__platform__"
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_CF_API = "https://api.cloudflare.com/client/v4"
_CACHE: dict = {}
_CACHE_TTL = 30.0
HOST_LIMITS = {"agency": 1, "agency_pro": 5, "enterprise": 10, "owner": 50}


class WhiteLabelError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _store():
    from .store import get_store

    return get_store()


def _aid(a: Optional[str]) -> str:
    return (a or "default").strip().lower() or "default"


def _plan(aid: str) -> str:
    from . import entitlements as ent

    try:
        return ent.plan_of(aid)
    except Exception:
        return "free"


def _require_agency(aid: str) -> None:
    from .clients import AGENCY_PLANS

    if _plan(aid) not in AGENCY_PLANS:
        raise WhiteLabelError("white-label is part of the Agency plans — upgrade to use it", 402)


# --------------------------------------------------------------------------- #
# Branding
# --------------------------------------------------------------------------- #
DEFAULTS = {"name": "", "logoId": "", "accent": "#0f766e", "ink": "#0b1220", "hidePoweredBy": False,
            "supportEmail": ""}


def get_branding(account_id: Optional[str]) -> dict:
    try:
        rec = _store().get_record(WL, WL_RID, _aid(account_id)) or {}
    except Exception:
        rec = {}
    out = dict(DEFAULTS)
    out.update({k: rec[k] for k in DEFAULTS if k in rec})
    return out


def set_branding(account_id: Optional[str], data: dict) -> dict:
    aid = _aid(account_id)
    _require_agency(aid)
    cur = get_branding(aid)
    if "name" in data:
        cur["name"] = re.sub(r"\s+", " ", str(data.get("name") or "")).strip()[:60]
    for k in ("accent", "ink"):
        if k in data and data[k] not in (None, ""):
            v = str(data[k]).strip()
            if not _HEX.match(v):
                raise WhiteLabelError(f"{k} must be a colour like #0f766e")
            cur[k] = v.lower()
    if "logoId" in data or "logo_id" in data:
        from . import gallery

        lid = gallery.clean_id(data.get("logoId") or data.get("logo_id") or "")
        if lid and gallery.owner_of(lid) != aid:
            raise WhiteLabelError("upload the logo to your gallery first", 404)
        cur["logoId"] = lid or ""
    if "hidePoweredBy" in data or "hide_powered_by" in data:
        cur["hidePoweredBy"] = bool(data.get("hidePoweredBy", data.get("hide_powered_by")))
    if "supportEmail" in data:
        e = str(data.get("supportEmail") or "").strip().lower()[:254]
        if e and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e):
            raise WhiteLabelError("enter a valid support email")
        cur["supportEmail"] = e
    _store().put_record(WL, WL_RID, cur, aid)
    return cur


def public_branding(account_id: Optional[str], ttl: int = 3600) -> dict:
    """What a review page may show (signed logo URL; no ids)."""
    from . import media_urls

    b = get_branding(account_id)
    agency = _plan(_aid(account_id)) in HOST_LIMITS
    out = {"name": b["name"] or "", "accent": b["accent"], "ink": b["ink"],
           "poweredBy": not (agency and b["hidePoweredBy"]), "supportEmail": b["supportEmail"],
           "logo_url": None}
    if b.get("logoId"):
        try:
            out["logo_url"] = media_urls.sign(b["logoId"], "image", ttl=ttl)
        except ValueError:
            pass
    return out


# --------------------------------------------------------------------------- #
# Custom hostnames
# --------------------------------------------------------------------------- #
def _own_hosts() -> set:
    out = set()
    for v in (os.environ.get("ADPILOT_PUBLIC_ORIGIN", ""), *os.environ.get("ADPILOT_ALLOWED_ORIGINS", "").split(",")):
        v = (v or "").strip()
        if v:
            out.add((urlparse(v if "//" in v else "//" + v).hostname or "").lower())
    return {h for h in out if h}


def clean_hostname(h: str) -> str:
    host = str(h or "").strip().lower().rstrip(".")
    if host.startswith(("http://", "https://")):
        host = urlparse(host).hostname or ""
    if not _HOST.match(host):
        raise WhiteLabelError("enter a hostname like review.youragency.com")
    try:
        ipaddress.ip_address(host)
        raise WhiteLabelError("use a hostname, not an IP address")
    except ValueError:
        pass
    blocked = ("workers.dev", "pages.dev", "adpilot.app", "localhost", "cloudflare.com")
    if any(host == b or host.endswith("." + b) for b in blocked) or host in _own_hosts():
        raise WhiteLabelError("that hostname can't be used as a custom domain")
    return host


def _cf_config() -> Optional[tuple]:
    tok = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    zone = os.environ.get("CLOUDFLARE_ZONE_ID", "").strip()
    if tok and re.fullmatch(r"[a-f0-9]{32}", zone):
        return tok, zone
    return None


def _cf(method: str, path: str, body: Optional[dict] = None) -> dict:
    import httpx

    cfg = _cf_config()
    if not cfg:
        raise WhiteLabelError("Cloudflare for SaaS is not configured", 503)
    tok, zone = cfg
    r = httpx.request(method, f"{_CF_API}/zones/{zone}/custom_hostnames{path}", json=body,
                      headers={"Authorization": f"Bearer {tok}"}, timeout=20)
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400 or not data.get("success", False):
        errs = "; ".join(str(e.get("message", ""))[:120] for e in (data.get("errors") or [])[:3])
        raise WhiteLabelError(f"Cloudflare refused the hostname: {errs or r.status_code}", 502)
    return data.get("result") or {}


def _cf_summary(res: dict) -> dict:
    ov = res.get("ownership_verification") or {}
    ovh = res.get("ownership_verification_http") or {}
    ssl = res.get("ssl") or {}
    return {"cfId": str(res.get("id") or "")[:64], "status": str(res.get("status") or "pending")[:32],
            "sslStatus": str(ssl.get("status") or "")[:32],
            "verification": {"txt_name": str(ov.get("name") or "")[:253], "txt_value": str(ov.get("value") or "")[:128],
                             "http_url": str(ovh.get("http_url") or "")[:500],
                             "http_body": str(ovh.get("http_body") or "")[:128]},
            "errors": [str(e)[:200] for e in (res.get("verification_errors") or [])[:5]]}


def list_hosts(account_id: Optional[str]) -> list:
    try:
        return _store().list_records(ACCT_HOSTS, _aid(account_id), limit=100)
    except Exception:
        return []


def add_host(account_id: Optional[str], hostname: str, reserved=()) -> dict:
    """``reserved``: hosts the app itself answers on (the request's own host), which
    can never become an agency's custom domain."""
    aid = _aid(account_id)
    _require_agency(aid)
    host = clean_hostname(hostname)
    if host in {str(r or "").strip().lower().split(":")[0] for r in reserved or ()}:
        raise WhiteLabelError("that hostname can't be used as a custom domain")
    if len(list_hosts(aid)) >= HOST_LIMITS.get(_plan(aid), 0):
        raise WhiteLabelError("your plan's custom domain limit is reached", 402)
    s = _store()
    existing = s.get_record(HOSTS, host, PLATFORM)
    if existing and existing.get("tenant") != aid:
        raise WhiteLabelError("that hostname is already in use", 409)
    rec = {"hostname": host, "tenant": aid, "status": "manual", "createdAt": time.time()}
    if _cf_config():
        rec.update(_cf_summary(_cf("POST", "", {"hostname": host, "ssl": {"method": "http", "type": "dv"}})))
    s.put_record(HOSTS, host, rec, PLATFORM)
    out = s.put_record(ACCT_HOSTS, host, rec, aid)
    _CACHE.pop(host, None)
    return out


def is_verified(rec: Optional[dict]) -> bool:
    """Cloudflare reports the custom hostname active, or an operator verified it."""
    r = rec or {}
    return r.get("status") == "active" or bool(r.get("verifiedAt"))


def mark_verified(hostname: str, actor: Optional[dict]) -> dict:
    """Platform admin: mark a manual hostname verified once it is set up (and its
    ownership checked) in the Cloudflare dashboard."""
    host = clean_hostname(hostname)
    s = _store()
    idx = s.get_record(HOSTS, host, PLATFORM)
    if not idx or not idx.get("tenant"):
        raise WhiteLabelError("unknown hostname", 404)
    aid = idx["tenant"]
    who = str((actor or {}).get("email") or (actor or {}).get("id") or "")[:120]
    clean = {k: v for k, v in idx.items() if k not in ("id", "accountId", "updatedAt")}
    clean.update({"verifiedAt": time.time(), "verifiedBy": who})
    s.put_record(HOSTS, host, clean, PLATFORM)
    acct = s.get_record(ACCT_HOSTS, host, aid) or clean
    out = s.put_record(ACCT_HOSTS, host, {**{k: v for k, v in acct.items() if k not in ("id", "accountId", "updatedAt")},
                                          "verifiedAt": clean["verifiedAt"], "verifiedBy": who}, aid)
    _CACHE.pop(host, None)
    return out


def refresh_host(account_id: Optional[str], hostname: str) -> dict:
    aid = _aid(account_id)
    host = clean_hostname(hostname)
    s = _store()
    rec = s.get_record(ACCT_HOSTS, host, aid)
    if not rec:
        raise WhiteLabelError("unknown hostname", 404)
    rec = dict(rec)
    if _cf_config() and rec.get("cfId") and re.fullmatch(r"[A-Za-z0-9-]{8,64}", rec["cfId"]):
        rec.update(_cf_summary(_cf("GET", f"/{rec['cfId']}")))
    idx = s.get_record(HOSTS, host, PLATFORM) or {}
    if idx.get("tenant") not in (None, aid):
        raise WhiteLabelError("that hostname is already in use", 409)
    if idx.get("verifiedAt"):                       # an operator's verification is kept
        rec.setdefault("verifiedAt", idx["verifiedAt"])
    s.put_record(HOSTS, host, {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}, PLATFORM)
    _CACHE.pop(host, None)
    return s.put_record(ACCT_HOSTS, host, {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")},
                        aid)


def remove_host(account_id: Optional[str], hostname: str) -> bool:
    aid = _aid(account_id)
    host = clean_hostname(hostname)
    s = _store()
    rec = s.get_record(ACCT_HOSTS, host, aid)
    if not rec:
        return False
    if _cf_config() and rec.get("cfId") and re.fullmatch(r"[A-Za-z0-9-]{8,64}", rec["cfId"]):
        try:
            _cf("DELETE", f"/{rec['cfId']}")
        except WhiteLabelError:
            pass
    idx = s.get_record(HOSTS, host, PLATFORM)
    if idx and idx.get("tenant") == aid:
        s.delete_record(HOSTS, host, PLATFORM)
    s.delete_record(ACCT_HOSTS, host, aid)
    _CACHE.pop(host, None)
    return True


def request_host(request) -> str:
    """The public host of a request (the Worker sets X-Forwarded-Host)."""
    h = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0]
    return h.strip().lower().split(":")[0]


def tenant_for_host(host: str) -> Optional[str]:
    """The agency account that owns ``host`` as a VERIFIED custom domain, else None.
    A claimed but unverified hostname (manual, or pending at Cloudflare) is not served."""
    host = (host or "").strip().lower()
    if not host or not _HOST.match(host):
        return None
    hit = _CACHE.get(host)
    if hit and hit[1] > time.time():
        return hit[0]
    try:
        rec = _store().get_record(HOSTS, host, PLATFORM)
    except Exception:
        rec = None
    tenant = ((rec or {}).get("tenant") or None) if is_verified(rec) else None
    _CACHE[host] = (tenant, time.time() + _CACHE_TTL)
    return tenant
