"""Why Facebook refuses the creative on a link card: a self-diagnosis.

Facebook honours ``picture`` / ``name`` / ``description`` on a link post only when the
posting Page OWNS the link's domain: the domain is verified in a Meta Business Manager
business, the Page is an asset of that same business, and the Page is ticked under the
domain's "Connect assets". When one of the three is missing the publish gets
``(#100) Only owners of the URL have the ability to specify the picture, name,
thumbnail or description params`` and the studio falls back to a photo post.

``diagnose(link, token, page_id)`` asks Facebook, with the Page token, for everything
it will tell us and names the missing piece:

* ``GET /me?fields=id,name``                      the Page the token really posts as
* ``GET /{page}?fields=business{id,name}``        the business that owns the Page (if any)
* ``GET /{business}/owned_domains``               the domains verified in that business
* ``GET /?id=<link>&fields=ownership_permissions`` Facebook's own answer for the link
  (``link_card.ask_ownership`` with a re-scrape, so a stale copy of the link is refreshed)

Every step is optional: a step Facebook refuses (permission, token) is recorded as a
reason and the diagnosis is made from what could be read. The result is plain data for
the studio (``diagnosis`` code + fields) and for API users (``summary`` in English).
Nothing is written to Facebook, and nothing is cached here: the user presses the
button after each change in Business Manager and wants the current answer.
"""
from __future__ import annotations

import logging
from typing import Optional

from . import graph
from . import link_card as _lc
from .link_line import _host, _is_http

_log = logging.getLogger("adpilot.publish.link_ownership")

# diagnosis codes (studio strings pub.own.<code> ×5, docs LINK OWNERSHIP)
OK = "ok"                                  # Facebook lets this Page customise the card
UNKNOWN = "unknown"                        # Facebook could not be asked (token, network)
PAGE_MISMATCH = "page_mismatch"            # the token posts as another Page than the connection
NO_BUSINESS = "no_business"                # the Page belongs to no business
DOMAIN_NOT_IN_BUSINESS = "domain_not_in_business"   # the business owns other domains, not this one
PAGE_NOT_CONNECTED = "page_not_connected"  # domain is in the business: Connect assets lacks this Page
NOT_OWNED = "not_owned"                    # Facebook says no; the business' domains could not be read


def _page_of(token: str) -> tuple[Optional[dict], Optional[str]]:
    try:
        me = graph.get("me", token, fields="id,name")
    except graph.GraphError as e:
        return None, str(e)[:200]
    if not isinstance(me, dict) or not me.get("id"):
        return None, "Facebook returned no Page for this token"
    return {"id": str(me["id"]), "name": str(me.get("name") or "")}, None


def _business_of(page_id: str, token: str) -> tuple[Optional[dict], Optional[str]]:
    try:
        res = graph.get(graph.check_path(page_id), token, fields="business{id,name}")
    except graph.GraphError as e:
        return None, str(e)[:200]
    biz = res.get("business") if isinstance(res, dict) else None
    if not isinstance(biz, dict) or not biz.get("id"):
        return None, None
    return {"id": str(biz["id"]), "name": str(biz.get("name") or "")}, None


def _domains_of(business_id: str, token: str) -> tuple[Optional[list[str]], Optional[str]]:
    path = f"{graph.check_path(business_id)}/owned_domains"
    last = None
    for params in ({"fields": "id,domain_name", "limit": 200}, {"limit": 200}):
        try:
            res = graph.get(path, token, **params)
        except graph.GraphError as e:
            last = str(e)[:200]
            continue
        rows = res.get("data") if isinstance(res, dict) else None
        if not isinstance(rows, list):
            return [], None
        out = []
        for r in rows:
            if isinstance(r, dict):
                name = r.get("domain_name") or r.get("name") or r.get("domain")
                if name:
                    out.append(str(name).lower().strip("."))
        return out, None
    return None, last


def _matches(host: str, domain: str) -> bool:
    host, domain = host.lower().strip("."), domain.lower().strip(".")
    if host.startswith("www."):
        host = host[4:]
    if domain.startswith("www."):
        domain = domain[4:]
    return bool(host) and bool(domain) and (host == domain or host.endswith("." + domain))


def diagnose(link: Optional[str], token: Optional[str], page_id: Optional[str]) -> dict:
    """See the module docstring. Always returns a dict with ``diagnosis``."""
    out: dict = {"link": str(link or "").strip() or None, "domain": _host(str(link or "")) or None,
                 "connection_page_id": str(page_id) if page_id else None,
                 "page": None, "business": None, "domains": None, "owned": None,
                 "reason": None, "errors": {}, "diagnosis": UNKNOWN, "summary": ""}
    if not token:
        out["errors"]["token"] = "no Page token stored: reconnect Facebook"
        out["summary"] = "No Page token is stored for this connection; reconnect Facebook first."
        return out
    if not _is_http(link):
        out["errors"]["link"] = "no website link: give the brand a website or pass link="
        out["summary"] = "No website link to check: give the brand a website (or pass link=)."
        return out

    page, err = _page_of(token)
    if err:
        out["errors"]["page"] = err
    out["page"] = page
    if page and page_id and str(page_id) != page["id"]:
        out["diagnosis"] = PAGE_MISMATCH
        out["summary"] = (f"The stored token posts as Page {page['name']!r} ({page['id']}), not as the connected "
                          f"Page {page_id}. Reconnect Facebook and pick the right Page.")
        return out

    pid = (page or {}).get("id") or (str(page_id) if page_id else None)
    if pid:
        biz, err = _business_of(pid, token)
        if err:
            out["errors"]["business"] = err
        out["business"] = biz
        if biz:
            domains, err = _domains_of(biz["id"], token)
            if err:
                out["errors"]["domains"] = err
            out["domains"] = domains

    owned, why = _lc.ask_ownership(link, token, rescrape=True)
    out["owned"] = owned
    out["reason"] = why or None

    host = out["domain"] or ""
    biz = out["business"]
    domains = out["domains"]
    in_business = any(_matches(host, d) for d in (domains or []))
    bname = f"{biz['name']!r} ({biz['id']})" if biz else ""
    pname = f"{page['name']!r} ({page['id']})" if page else f"Page {pid}"

    if owned is True:
        out["diagnosis"] = OK
        out["summary"] = f"{pname} owns {host}: your creative goes on the link card with the button."
    elif owned is None:
        out["diagnosis"] = UNKNOWN
        out["summary"] = f"Facebook could not be asked whether {pname} owns {host}: {why}."
    elif not biz and "business" not in out["errors"]:
        out["diagnosis"] = NO_BUSINESS
        out["summary"] = (f"{pname} belongs to no Meta business, so no verified domain can be connected to it. "
                          f"In Meta Business Manager add the Page under Business settings, Accounts, Pages of the "
                          f"business where {host} is verified, then press Connect assets on the domain and tick it.")
    elif biz and domains is not None and not in_business:
        out["diagnosis"] = DOMAIN_NOT_IN_BUSINESS
        listed = ", ".join(domains) if domains else "none"
        out["summary"] = (f"{pname} belongs to business {bname}, whose verified domains are: {listed}. {host} is not "
                          f"among them: verify {host} in THAT business (Business settings, Brand safety, Domains), "
                          f"then press Connect assets and tick the Page.")
    elif biz and in_business:
        out["diagnosis"] = PAGE_NOT_CONNECTED
        out["summary"] = (f"{host} is verified in business {bname} and {pname} belongs to it, but Facebook still "
                          f"says the Page does not own the link ({why}). On the domain press Connect assets and make "
                          f"sure exactly this Page ({page['id'] if page else pid}) is ticked; then wait a few minutes "
                          f"and press this check again (the link was re-scraped).")
    else:
        out["diagnosis"] = NOT_OWNED
        out["summary"] = (f"Facebook says {pname} does not own {host} ({why}). In Meta Business Manager verify the "
                          f"domain, press Connect assets on it and tick this Page; the Page must be an asset of the "
                          f"same business.")
    return out
