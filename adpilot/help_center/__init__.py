"""The help center (``GET /help``) in EN/RO/EL/FR/DE.

The wording lives in one module per language (``en.py`` … ``de.py``), all with the same
keys; the page structure (groups, article order, which data block an article shows) is
defined once here. ``adpilot/api/help.html`` is the page shell: ``{{key}}`` tokens are
the escaped ``ui`` strings (plain text, no markup), ``{{=lang}}`` the page language, and ``<!--H:name-->``
markers the blocks built here.

What keeps the page true to the product:

* every fact (plan allowances, credit costs, video bounds, publish slots, link
  lifetimes, API limits, overage availability, trial…) comes from
  :func:`adpilot.kb.facts`;
* every button or menu name is a studio label referenced by its key
  (``[[qc.go]]``), taken from :mod:`.labels`, which a test keeps equal to the studio
  string tables in each language;
* the plan table, credit costs and add-ons come from
  :mod:`adpilot.payments.pricing_html`, the network list from the connector
  registry (:func:`adpilot.kb.network_rows`), the permissions from
  :data:`adpilot.auth.PERMISSIONS`, the post statuses from
  :data:`adpilot.publish.scheduler.STATUSES` and the browser storage from
  :func:`adpilot.legal_pages.storage_table`.

Served through :func:`adpilot.public_site.respond` (html lang, canonical, hreflang,
shared footer, per-response CSP nonce). The page has no script.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path
from typing import Optional

from .. import company, kb, public_site
from . import de, el, en, fr, ro

LANGS = company.LOCALES
CONTENT = {"en": en.C, "ro": ro.C, "el": el.C, "fr": fr.C, "de": de.C}
TEMPLATE = Path(__file__).resolve().parent.parent / "api" / "help.html"

# (group, articles) in page order
STRUCTURE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("start", ("account", "first", "publishall")),
    ("create", ("brandkit", "editor", "product", "remix", "cartoon", "video", "intel", "plan")),
    ("publish", ("connect", "sheet", "calendar", "holds", "ads")),
    ("team", ("team", "clients", "whitelabel", "api")),
    ("billing", ("billing", "vat", "overage", "cancel")),
    ("account", ("security", "data", "ai", "cookies", "problems")),
)
# data blocks shown after an article's steps
BLOCKS: dict[str, tuple[str, ...]] = {
    "connect": ("networks",), "calendar": ("statuses",), "team": ("perms",),
    "billing": ("plans", "weights", "addons"), "cookies": ("storage",),
}
ARTICLES: tuple[str, ...] = tuple(a for _, arts in STRUCTURE for a in arts)


def _lang(lang: Optional[str]) -> str:
    return lang if lang in LANGS else "en"


def ui(lang: str, key: str) -> str:
    return CONTENT[_lang(lang)]["ui"].get(key) or en.C["ui"][key]


def _p(text: str, lang: str, fx: dict, tag: str = "p", cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return f"<{tag}{c}>{kb.render(text, lang, fx)}</{tag}>"


# --------------------------------------------------------------------------- #
# data blocks
# --------------------------------------------------------------------------- #
def networks_block(lang: str, fx: dict) -> str:
    note = escape(ui(lang, "partner_note"))
    items = []
    for r in kb.network_rows():
        extra = f' <span class="kb-gate">({note})</span>' if r["gated"] else ""
        items.append(f"<li>{escape(r['name'])}{extra}</li>")
    return f'<h3>{escape(ui(lang, "networks_h"))}</h3><ul class="kb-chips">{"".join(items)}</ul>'


def perms_block(lang: str, fx: dict) -> str:
    from .. import auth

    rows = "".join(f'<li><b class="kb-ui">{escape(kb.label(lang, "perm." + p))}</b></li>' for p in auth.PERMISSIONS)
    return f'<h3>{escape(ui(lang, "perms_h"))}</h3><ul class="kb-list">{rows}</ul>'


def statuses_block(lang: str, fx: dict) -> str:
    from ..publish import scheduler

    rows = "".join(f'<li>{escape(kb.label(lang, "pub.status." + s))}</li>' for s in scheduler.STATUSES)
    return f'<h3>{escape(ui(lang, "statuses_h"))}</h3><ul class="kb-chips">{rows}</ul>'


def storage_block(lang: str, fx: dict) -> str:
    from .. import legal_pages

    return f'<h3>{escape(ui(lang, "storage_h"))}</h3>{legal_pages.storage_table(lang)}'


def plans_block(lang: str, fx: dict) -> str:
    from ..payments import pricing_html

    return pricing_html.compare_table(lang).replace('id="cmp-h"', 'id="kb-cmp-h"').replace(
        'aria-labelledby="cmp-h"', 'aria-labelledby="kb-cmp-h"')


def weights_block(lang: str, fx: dict) -> str:
    from ..payments import pricing_html

    return pricing_html.weights_table(lang)


def addons_block(lang: str, fx: dict) -> str:
    from ..payments import pricing_html as ph

    cat = ph.catalog()
    rows = []
    for a in cat["addons"]:
        name = {"credits": ph.t(lang, "pack", n=ph.fmt_int(a["qty"], lang)),
                "publishes": ph.t(lang, "pub_pack", n=ph.fmt_int(a["qty"], lang)),
                "brands": ph.t(lang, "extra_brand"), "seats": ph.t(lang, "extra_seat")}.get(a["grants"], a["addon"])
        kind = ph.t(lang, "recurring" if a["recurring"] else "one_time")
        rows.append(f"<li>{escape(name)} <span class=\"kb-meta\">{escape(kind)}</span></li>")
    return (f'<h3>{escape(ui(lang, "addons_h"))}</h3><ul class="kb-list">{"".join(rows)}</ul>'
            f'{_p(ui(lang, "addons_note"), lang, fx, cls="kb-small")}')


_BLOCK_FN = {"networks": networks_block, "perms": perms_block, "statuses": statuses_block,
             "storage": storage_block, "plans": plans_block, "weights": weights_block, "addons": addons_block}


# --------------------------------------------------------------------------- #
# articles
# --------------------------------------------------------------------------- #
def _variant(art: dict, field: str, fx: dict):
    """``intro`` / ``steps``: the ``_on`` / ``_off`` form where the article has one
    (overage: whether it is offered)."""
    if field in art:
        return art[field]
    return art.get(f"{field}_{'on' if fx.get('ov_available') else 'off'}")


def article(aid: str, lang: str, fx: dict) -> str:
    lang = _lang(lang)
    c = CONTENT[lang]
    art = c["articles"][aid]
    group = next(g for g, arts in STRUCTURE if aid in arts)
    out = [f'<section class="kb-art" id="{aid}" aria-labelledby="{aid}-h">',
           f'<p class="kb-kick">{escape(c["groups"][group])}</p>',
           f'<h2 id="{aid}-h">{escape(art["title"])}</h2>']
    intro = _variant(art, "intro", fx)
    if intro:
        out.append(_p(intro, lang, fx, cls="kb-intro"))
    steps = _variant(art, "steps", fx) or []
    if steps:
        out.append(f'<ol class="kb-steps" aria-label="{escape(ui(lang, "steps"))}">'
                   + "".join(_p(s, lang, fx, tag="li") for s in steps) + "</ol>")
    for b in BLOCKS.get(aid, ()):
        out.append(f'<div class="kb-block">{_BLOCK_FN[b](lang, fx)}</div>')
    if art.get("trial") and fx.get("has_trial"):
        out.append(_p(art["trial"], lang, fx, cls="kb-note"))
    for n in art.get("notes") or []:
        out.append(_p(n, lang, fx, cls="kb-note"))
    out.append(f'<p class="kb-totop"><a href="#main">{escape(ui(lang, "top"))}</a></p></section>')
    return "".join(out)


def toc(lang: str) -> str:
    c = CONTENT[_lang(lang)]
    parts = []
    for g, arts in STRUCTURE:
        links = "".join(f'<li><a href="#{a}">{escape(c["articles"][a]["title"])}</a></li>' for a in arts)
        parts.append(f'<li class="kb-tg"><span class="kb-th">{escape(c["groups"][g])}</span><ul>{links}</ul></li>')
    return f'<ul class="kb-tocl">{"".join(parts)}</ul>'


# --------------------------------------------------------------------------- #
# page
# --------------------------------------------------------------------------- #
_TOKEN = re.compile(r"\{\{(=?[a-z0-9_]+)\}\}")
_BLOCK = re.compile(r"<!--H:([a-z_]+)-->")


def render(lang: str, template: Optional[str] = None) -> str:
    """The help page for ``lang`` (before public_site adds head links and the footer)."""
    lang = _lang(lang)
    fx = kb.facts(lang)
    html = template if template is not None else TEMPLATE.read_text(encoding="utf-8")

    def tok(m):
        k = m.group(1)
        if k == "=lang":
            return lang
        return escape(ui(lang, k), quote=True)   # plain text, also safe inside attributes

    blocks = {
        "toc": lambda: toc(lang),
        "articles": lambda: "".join(article(a, lang, fx) for a in ARTICLES),
        "langs": lambda: kb.lang_nav("/help", lang),
        "more": lambda: kb.render(ui(lang, "more_docs"), lang, fx),
    }
    html = _TOKEN.sub(tok, html)
    return _BLOCK.sub(lambda m: blocks[m.group(1)]() if m.group(1) in blocks else "", html)


def respond(request):
    lang, _ = public_site.pick_lang(request)
    return public_site.respond(request, "/help", render(public_site.content_lang("/help", lang)))
