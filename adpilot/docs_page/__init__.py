"""The technical documentation (``GET /docs``) in EN/RO/EL/FR/DE.

The wording lives in one module per language (``en.py`` … ``de.py``), all with the same
keys (``en.py`` is the reference); the page structure, and everything on it that is code
(routes, scopes, MCP tool names, permission and status keys, env variables in tables,
the curl example), is defined once here. ``adpilot/api/docs.html`` is the page shell:
``{{key}}`` tokens are the escaped ``ui`` strings, ``{{=lang}}`` the page language and
``<!--D:name-->`` markers the blocks built here.

As on the help center (:mod:`adpilot.help_center`), nothing the page states is typed as
a number or a list: plan allowances, credit costs, networks, permissions, statuses, API
routes and scopes, MCP tools, limits and the overage offer all come from the modules
that enforce them (:mod:`adpilot.kb`), and studio labels are quoted by their key (double
square brackets) and shown in the page language from the studio's own string tables.
A key missing in a language falls back to English. ``tests/test_kb_pages.py`` checks the
REST and MCP lists against the router and the MCP server, and the scopes against the
service functions; ``tests/test_docs_i18n.py`` keeps the languages in step.

Served through :func:`adpilot.public_site.respond`; :data:`public_site.PAGES` lists all
five languages for ``/docs`` (html lang, canonical, hreflang, sitemap, switcher).
"""
from __future__ import annotations

import inspect
import re
from html import escape
from pathlib import Path
from typing import Optional

from .. import company, kb, public_site
from . import de, el, en, fr, ro

LANGS = company.LOCALES
CONTENT = {"en": en.C, "ro": ro.C, "el": el.C, "fr": fr.C, "de": de.C}
# languages whose module is a real translation (all five); tests/test_docs_i18n.py
# enforces translation coverage and localized help pictures for each of them
TRANSLATED: tuple[str, ...] = LANGS
TEMPLATE = Path(__file__).resolve().parent.parent / "api" / "docs.html"
LANG = "en"

# REST routes of the public API: (method, path, service function in api/agency_api.py).
# The scope each one needs is read from that function (``need(p, "<scope>")``).
API_ROUTES: tuple[tuple[str, str, str], ...] = (
    ("GET", "/api/v1/brands", "list_brands"),
    ("POST", "/api/v1/campaign-kits", "create_campaign_kit"),
    ("GET", "/api/v1/jobs/{job_id}", "get_job"),
    ("GET", "/api/v1/creatives", "list_creatives"),
    ("GET", "/api/v1/localizations", "list_localizations"),
    ("POST", "/api/v1/approvals", "request_approval"),
    ("POST", "/api/v1/posts", "schedule_post"),
)
# MCP tools: (tool name, service function). The tool list is checked against the server.
MCP_TOOLS: tuple[tuple[str, str], ...] = (
    ("list_brands", "list_brands"), ("create_campaign_kit", "create_campaign_kit"), ("get_job", "get_job"),
    ("list_creatives", "list_creatives"), ("request_approval", "request_approval"),
    ("list_localizations", "list_localizations"),
    ("schedule_post", "schedule_post"),
)
KEY_ROUTES: tuple[tuple[str, str], ...] = (
    ("GET", "/account/api-keys"), ("POST", "/account/api-keys"), ("DELETE", "/account/api-keys/{kid}"),
)
ROLE_KEYS: tuple[str, ...] = ("owner", "member", "viewer")

# English wording, by key (the permission keys come from auth.PERMISSIONS, the statuses
# from publish.scheduler.STATUSES; a test fails if one is added without a line in en.py)
API_PURPOSE: dict[str, str] = en.C["api"]
PERM_SCOPE: dict[str, str] = en.C["perms"]
STATUS_NOTE: dict[str, str] = en.C["statuses"]
UI: dict[str, str] = en.C["ui"]

SECTION_IDS: tuple[str, ...] = ("overview", "accounts", "roles", "create", "agent", "publishing", "clients", "ads", "plans",
                                "api", "security", "privacy", "legal")


def scope_of(fn_name: str) -> str:
    """The API-key scope a service function requires (``need(p, "<scope>")``)."""
    from ..api import agency_api

    src = inspect.getsource(getattr(agency_api, fn_name))
    m = re.search(r'need\(p,\s*"([a-z_]+)"\)', src)
    return m.group(1) if m else ""


# --------------------------------------------------------------------------- #
# language lookup
# --------------------------------------------------------------------------- #
def _lang(lang: Optional[str]) -> str:
    return lang if lang in LANGS else "en"


def _missing(v) -> bool:
    return v is None or v == "" or v == []


def tx(lang: str, *path):
    """The text at ``path`` in ``lang`` (``tx("ro", "sections", "ads", "p")``), English
    when the language lacks it. A list falls back as a whole when its length differs."""
    ref, cur = en.C, CONTENT[_lang(lang)]
    for k in path:
        ref = ref[k]
        cur = cur.get(k) if isinstance(cur, dict) else None
    if _missing(cur) or type(cur) is not type(ref) or (isinstance(ref, list) and len(cur) != len(ref)):
        return ref
    return cur


def ui(lang: str, key: str) -> str:
    return tx(lang, "ui", key)


class _Doc:
    """One rendering: language, facts and the section being built."""

    def __init__(self, lang: str, fx: dict):
        self.lang, self.fx = lang, fx

    def t(self, *path):
        return tx(self.lang, *path)

    def r(self, text: str) -> str:
        return kb.render(text, self.lang, self.fx)

    def ps(self, texts) -> str:
        return "".join(f"<p>{self.r(t)}</p>" for t in texts)

    def ul(self, texts) -> str:
        return '<ul class="kb-list">' + "".join(f"<li>{self.r(t)}</li>" for t in texts) + "</ul>"

    def h3(self, text: str) -> str:
        return f"<h3>{escape(text)}</h3>"

    def label(self, key: str) -> str:
        return escape(kb.label(self.lang, key))

    def table(self, name: str, rows: list[list[str]]) -> str:
        """``rows`` cells are already-safe HTML; caption and headers come from ``tables``."""
        caption, head = self.t("tables", name, "caption"), self.t("tables", name, "cols")
        th = "".join(f'<th scope="col">{escape(h)}</th>' for h in head)
        body = "".join("<tr>" + f'<th scope="row">{r[0]}</th>' + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>"
                       for r in rows)
        return (f'<div class="kb-tw" role="region" aria-label="{escape(caption)}" tabindex="0">'
                f'<table class="kb-table"><caption class="sr">{escape(caption)}</caption><thead><tr>{th}</tr></thead>'
                f"<tbody>{body}</tbody></table></div>")

    def keyed(self, group: str, key: str) -> str:
        """``group[key]`` in the page language; English, then empty, for an unknown key."""
        loc = CONTENT[self.lang].get(group) or {}
        return loc.get(key) or en.C[group].get(key, "")


def _code(s: str) -> str:
    return f"<code>{escape(s)}</code>"


# --------------------------------------------------------------------------- #
# sections
# --------------------------------------------------------------------------- #
def s_overview(d: _Doc, s: dict) -> str:
    return d.ps(s["p"])


def s_agent(d: _Doc, s: dict) -> str:
    return d.ps(s["p"])


def s_accounts(d: _Doc, s: dict) -> str:
    return d.ps(s["p"])


def s_roles(d: _Doc, s: dict) -> str:
    from .. import auth

    roles = [[_code(r), d.label("role." + r), escape(d.keyed("roles", r))] for r in ROLE_KEYS]
    perms = [[_code(p), d.label("perm." + p), escape(d.keyed("perms", p))] for p in auth.PERMISSIONS]
    return d.ps(s["p"]) + d.table("roles", roles) + d.table("perms", perms)


def s_create(d: _Doc, s: dict) -> str:
    return (d.ps(s["p"]) + d.h3(s["editor_h"]) + d.ps(s["editor"]) + d.h3(s["photo_h"]) + d.ps(s["photo"])
            + d.h3(s["video_h"]) + d.ps(s["video"]) + d.h3(s["intel_h"]) + d.ul(s["intel"]))


def _statuses():
    from ..publish import scheduler

    return scheduler.STATUSES


def s_publishing(d: _Doc, s: dict) -> str:
    rows = []
    for r in kb.network_rows():
        gate = (_code(r["approval_env"]) + " (" + escape(s["gate_pending"] if r["gated"] else s["gate_ok"]) + ")") \
            if r["approval_env"] else "—"
        if d.lang == "en":                       # English is the connector's own wording
            target, formats = r["target"], ", ".join(r["formats"])
        else:
            target = d.keyed("targets", r["key"]) or r["target"]
            formats = ", ".join(d.keyed("formats", f) or f for f in r["formats"])
        rows.append([escape(r["name"]), escape(target), escape(formats),
                     " ".join(_code(sc) for sc in r["scopes"]), gate,
                     escape(s["ai_yes"]) if r["ai_label"] else "—"])
    statuses = [[_code(st), d.label("pub.status." + st), escape(d.keyed("statuses", st))] for st in _statuses()]
    return (d.ps(s["p"]) + d.table("networks", rows) + d.ps(s["gate"])
            + d.h3(s["all_h"]) + d.ps(s["all"]) + d.h3(s["sheet_h"]) + d.ps(s["sheet"])
            + d.h3(s["sched_h"]) + d.ps(s["sched"]) + d.table("statuses", statuses) + d.ps(s["calendar"]))


def s_clients(d: _Doc, s: dict) -> str:
    return d.ps(s["p"])


def s_ads(d: _Doc, s: dict) -> str:
    return d.ps(s["p"])


def s_plans(d: _Doc, s: dict) -> str:
    from ..payments import pricing_html

    trial = d.ps([s["trial"]]) if d.fx.get("has_trial") else ""
    ov = d.ps([s["ov_on"] if d.fx.get("ov_available") else s["ov_off"]])
    table = pricing_html.compare_table(d.lang).replace('id="cmp-h"', 'id="kb-cmp-h"').replace(
        'aria-labelledby="cmp-h"', 'aria-labelledby="kb-cmp-h"')
    return (d.ps(s["p"]) + table + pricing_html.weights_table(d.lang) + trial
            + d.h3(s["ov_h"]) + ov + d.h3(s["vat_h"]) + d.ps(s["vat"]))


def s_api(d: _Doc, s: dict) -> str:
    from ..api import routes_api  # noqa: F401  (the router the rows are checked against)

    rows = [[_code(f"{m} {p}"), _code(scope_of(fn)), escape(d.keyed("api", fn))] for m, p, fn in API_ROUTES]
    tools = [[_code(t), _code(scope_of(fn)), escape(d.keyed("api", fn))] for t, fn in MCP_TOOLS]
    keys = [[_code(f"{m} {p}"), _code("keys.manage"), escape(d.keyed("keys", m))] for m, p in KEY_ROUTES]
    curl = ("<pre tabindex=\"0\"><code>curl -H 'Authorization: Bearer adp_…' "
            + escape(public_site.absolute("/api/v1/brands")) + "</code></pre>")
    return d.ps(s["p"]) + curl + d.table("rest", rows) + d.table("mcp", tools) + d.table("keys", keys)


def s_security(d: _Doc, s: dict) -> str:
    return d.ul(s["li"])


def s_privacy(d: _Doc, s: dict) -> str:
    from .. import legal_pages

    return d.ps(s["p"]) + legal_pages.storage_table(d.lang)


def s_legal(d: _Doc, s: dict) -> str:
    return d.ul(s["li"])


_BUILD = {"overview": s_overview, "accounts": s_accounts, "roles": s_roles, "create": s_create, "agent": s_agent,
          "publishing": s_publishing, "clients": s_clients, "ads": s_ads, "plans": s_plans, "api": s_api,
          "security": s_security, "privacy": s_privacy, "legal": s_legal}

# (id, English title, builder) in page order
SECTIONS: tuple[tuple[str, str, object], ...] = tuple(
    (sid, en.C["sections"][sid]["title"], _BUILD[sid]) for sid in SECTION_IDS)


def _section_texts(lang: str, sid: str) -> dict:
    """The texts of section ``sid`` in ``lang``, each key falling back to English."""
    return {k: tx(lang, "sections", sid, k) for k in en.C["sections"][sid]}


def section(sid: str, d: _Doc) -> str:
    s = _section_texts(d.lang, sid)
    return (f'<section class="kb-art" id="{sid}" aria-labelledby="{sid}-h"><h2 id="{sid}-h">{escape(s["title"])}</h2>'
            f"{_BUILD[sid](d, s)}"
            f'<p class="kb-totop"><a href="#main">{escape(ui(d.lang, "top"))}</a></p></section>')


def toc(lang: str = "en") -> str:
    lang = _lang(lang)
    return '<ul class="kb-tocl"><li class="kb-tg"><ul>' + "".join(
        f'<li><a href="#{sid}">{escape(tx(lang, "sections", sid, "title"))}</a></li>' for sid in SECTION_IDS
    ) + "</ul></li></ul>"


# --------------------------------------------------------------------------- #
# page
# --------------------------------------------------------------------------- #
_TOKEN = re.compile(r"\{\{(=?[a-z0-9_]+)\}\}")
_BLOCK = re.compile(r"<!--D:([a-z_]+)-->")


def render(lang: str = "en", template: Optional[str] = None) -> str:
    """The docs page for ``lang`` (before public_site adds head links and the footer)."""
    lang = _lang(lang)
    fx = kb.facts(lang)
    fx.setdefault("company", company.NAME)
    d = _Doc(lang, fx)
    html = template if template is not None else TEMPLATE.read_text(encoding="utf-8")

    def tok(m):
        k = m.group(1)
        if k == "=lang":
            return lang
        return escape(ui(lang, k), quote=True)   # plain text, also safe inside attributes

    blocks = {
        "toc": lambda: toc(lang),
        "sections": lambda: "".join(section(sid, d) for sid in SECTION_IDS),
        "langs": lambda: kb.lang_nav("/docs", lang),
    }
    html = _TOKEN.sub(tok, html)
    return _BLOCK.sub(lambda m: blocks[m.group(1)]() if m.group(1) in blocks else "", html)


def respond(request):
    lang, _ = public_site.pick_lang(request)
    return public_site.respond(request, "/docs", render(public_site.content_lang("/docs", lang)))
