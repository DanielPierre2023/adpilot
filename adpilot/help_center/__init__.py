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
from html.parser import HTMLParser
from html import escape
from pathlib import Path
from typing import Optional

from .. import company, kb, public_site
from . import de, el, en, fr, ro

LANGS = company.LOCALES
CONTENT = {"en": en.C, "ro": ro.C, "el": el.C, "fr": fr.C, "de": de.C}
TEMPLATE = Path(__file__).resolve().parent.parent / "api" / "help.html"

# (group, articles) in page order — the same grouping drives the studio's Help view
STRUCTURE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("start", ("account", "first", "dashboard", "agent", "publishall")),
    ("create", ("brandkit", "editor", "quality", "product", "cartoon", "plan", "campaignos")),
    ("video", ("video", "remix", "twin")),
    ("intelligence", ("intel", "memory", "radar", "markets", "compliance")),
    ("publish", ("connect", "fbproblems", "sheet", "calendar", "holds", "engage", "ads")),
    ("team", ("team", "clients", "whitelabel", "api")),
    ("billing", ("billing", "vat", "overage", "cancel", "settings")),
    ("account", ("security", "data", "ai", "cookies", "problems")),
)
# data blocks shown after an article's steps
BLOCKS: dict[str, tuple[str, ...]] = {
    "connect": ("networks",), "calendar": ("statuses",), "team": ("perms",),
    "billing": ("plans", "weights", "addons"), "cookies": ("storage",), "quality": ("weights",),
}
ARTICLES: tuple[str, ...] = tuple(a for _, arts in STRUCTURE for a in arts)

# The footage resolution each video quality renders at (adpilot/providers/video_router.py maps
# premium -> 1080p, 4k -> 4k and everything else -> 720p; tests/test_help_api.py keeps this equal).
VIDEO_RES: dict[str, str] = {"draft": "720p", "standard": "720p", "premium": "1080p", "4k": "4K"}


def facts(lang: str) -> dict:
    """:func:`adpilot.kb.facts` plus the few values only the help articles state."""
    from .. import approvals
    from ..payments import pricing_html
    from ..radar import service as radar_service

    fx = kb.facts(lang)
    w = pricing_html.catalog()["weights"]["video"]
    fx.update({
        "ratio4k": max(1, round(w["4k"] / max(1, w["standard"]))),     # footage per credit, standard vs 4K
        "remind_h": approvals.REMIND_AFTER_S // 3600, "send_per_hour": approvals.SEND_PER_HOUR,
        "review_items": approvals.MAX_ITEMS,
        "radar_sites": radar_service.MAX_SITES, "radar_pages": 10,     # page ids per scan (radar.service.collect)
        "res_std": VIDEO_RES["standard"], "res_prem": VIDEO_RES["premium"], "res_4k": VIDEO_RES["4k"],
    })
    return fx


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


def _table(tb: dict, lang: str, fx: dict) -> str:
    """An article's comparison table (``head`` + ``rows``, first cell of a row is its header)."""
    head = "".join(f'<th scope="col">{kb.render(c, lang, fx)}</th>' for c in tb["head"])
    rows = "".join(
        "<tr>" + "".join((f'<th scope="row">{kb.render(c, lang, fx)}</th>' if i == 0 else f"<td>{kb.render(c, lang, fx)}</td>")
                         for i, c in enumerate(r)) + "</tr>" for r in tb["rows"])
    cap = escape(plain(tb["caption"], lang, fx))
    return (f'<div class="kb-tw" role="region" aria-label="{cap}" tabindex="0"><table class="kb-table">'
            f'<caption class="sr">{cap}</caption><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>')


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
    if art.get("table"):
        out.append(_table(art["table"], lang, fx))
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
    fx = facts(lang)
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


# --------------------------------------------------------------------------- #
# structured articles (GET /help/api/articles, the studio's Help view)
# --------------------------------------------------------------------------- #
# The studio builds its DOM with textContent only, so it gets the SAME text as the public
# page, but as plain-text runs instead of HTML: ``{"t": text}``, ``{"ui": studio label}``
# and ``{"a": text, "href": root-relative path}`` — exactly the three things kb.render
# can produce. The data blocks (plan table, networks, …) are the public page's own HTML
# read back into headings, lists and tables, so nothing is stated twice.
_INLINE = re.compile(kb._LABEL.pattern + "|" + kb._LINK.pattern)


def runs(text: str, lang: str, fx: Optional[dict] = None) -> list[dict]:
    """``text`` with its facts filled in, split into text / studio-label / site-link runs."""
    s = text.format_map(fx) if fx is not None and "{" in text else text
    out, pos = [], 0
    for m in _INLINE.finditer(s):
        if m.start() > pos:
            out.append({"t": s[pos:m.start()]})
        if m.group(1):
            out.append({"ui": kb.label(lang, m.group(1))})
        else:
            out.append({"a": m.group(2), "href": kb.href(m.group(3), lang)})
        pos = m.end()
    if pos < len(s):
        out.append({"t": s[pos:]})
    return out


def plain(text: str, lang: str, fx: Optional[dict] = None) -> str:
    return "".join(r.get("t") or r.get("ui") or r.get("a") or "" for r in runs(text, lang, fx))


class _Blocks(HTMLParser):
    """Reads a data block's HTML back into h3 / list / table / p blocks of runs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict] = []
        self._runs: Optional[list] = None     # the runs of the cell / item / paragraph being read
        self._inline: Optional[dict] = None   # an open <a> / <b class="kb-ui"> run
        self._list = self._table = self._row = None
        self._in_head = self._in_caption = False
        self._text: Optional[list] = None     # h3 / caption text

    def _open(self):
        self._runs = []

    def _close(self) -> list:
        out, self._runs, self._inline = self._runs or [], None, None
        merged: list[dict] = []
        for r in out:                          # join adjacent text runs, drop empty ones
            if "t" in r and merged and "t" in merged[-1]:
                merged[-1]["t"] += r["t"]
            elif r.get("t") or "t" not in r:
                merged.append(r)
        for r in merged:
            if "t" in r:
                r["t"] = re.sub(r"\s+", " ", r["t"])
        while merged and merged[0].get("t", "x").strip() == "":
            merged.pop(0)
        while merged and merged[-1].get("t", "x").strip() == "":
            merged.pop()
        if merged and "t" in merged[0]:
            merged[0]["t"] = merged[0]["t"].lstrip()
        if merged and "t" in merged[-1]:
            merged[-1]["t"] = merged[-1]["t"].rstrip()
        return merged

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h3":
            self._text = []
        elif tag in ("ul", "ol"):
            self._list = {"type": "list", "items": [], "ordered": tag == "ol"}
        elif tag == "li" and self._list is not None:
            self._open()
        elif tag == "table":
            self._table = {"type": "table", "caption": "", "head": [], "rows": []}
        elif tag == "caption":
            self._in_caption, self._text = True, []
        elif tag == "thead":
            self._in_head = True
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("th", "td") and self._row is not None:
            self._open()
        elif tag == "p":
            self._open()
        elif tag == "a" and self._runs is not None and a.get("href", "").startswith("/"):
            self._inline = {"a": "", "href": a["href"]}
        elif tag == "b" and self._runs is not None and "kb-ui" in (a.get("class") or ""):
            self._inline = {"ui": ""}

    def handle_endtag(self, tag):
        if tag == "h3" and self._text is not None:
            self.blocks.append({"type": "h3", "text": " ".join("".join(self._text).split())})
            self._text = None
        elif tag == "caption" and self._table is not None:
            self._table["caption"] = " ".join("".join(self._text or []).split())
            self._in_caption, self._text = False, None
        elif tag == "li" and self._list is not None and self._runs is not None:
            self._list["items"].append(self._close())
        elif tag in ("ul", "ol") and self._list is not None:
            self.blocks.append(self._list)
            self._list = None
        elif tag == "thead":
            self._in_head = False
        elif tag in ("th", "td") and self._row is not None and self._runs is not None:
            self._row.append(self._close())
        elif tag == "tr" and self._row is not None:
            if self._in_head and not self._table["head"]:
                self._table["head"] = self._row
            elif not self._in_head:
                self._table["rows"].append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.blocks.append(self._table)
            self._table = None
        elif tag == "p" and self._runs is not None:
            r = self._close()
            if r:
                self.blocks.append({"type": "p", "runs": r})
        elif tag in ("a", "b") and self._inline is not None:
            self._runs.append(self._inline)
            self._inline = None

    def handle_data(self, data):
        if self._text is not None:
            self._text.append(data)
        elif self._inline is not None:
            k = "a" if "a" in self._inline else "ui"
            self._inline[k] += data
        elif self._runs is not None:
            self._runs.append({"t": data})


def html_blocks(html: str) -> list[dict]:
    p = _Blocks()
    p.feed(html)
    p.close()
    return p.blocks


def _p_block(text: str, lang: str, fx: dict, cls: str = "") -> dict:
    out = {"type": "p", "runs": runs(text, lang, fx)}
    if cls:
        out["cls"] = cls
    return out


def article_blocks(aid: str, lang: str, fx: dict) -> dict:
    """One article as the studio renders it: title, summary and blocks of runs."""
    lang = _lang(lang)
    c = CONTENT[lang]
    art = c["articles"][aid]
    group = next(g for g, arts in STRUCTURE if aid in arts)
    blocks: list[dict] = []
    intro = _variant(art, "intro", fx)
    if intro:
        blocks.append(_p_block(intro, lang, fx, "intro"))
    steps = _variant(art, "steps", fx) or []
    if steps:
        blocks.append({"type": "steps", "label": ui(lang, "steps"), "items": [runs(s, lang, fx) for s in steps]})
    if art.get("table"):
        tb = art["table"]
        blocks.append({"type": "table", "caption": plain(tb["caption"], lang, fx), "head": [runs(h, lang, fx) for h in tb["head"]],
                       "rows": [[runs(cell, lang, fx) for cell in r] for r in tb["rows"]]})
    for b in BLOCKS.get(aid, ()):
        blocks.extend(html_blocks(_BLOCK_FN[b](lang, fx)))
    if art.get("trial") and fx.get("has_trial"):
        blocks.append(_p_block(art["trial"], lang, fx, "note"))
    for n in art.get("notes") or []:
        blocks.append(_p_block(n, lang, fx, "note"))
    return {"id": aid, "group": group, "title": art["title"], "summary": plain(intro, lang, fx) if intro else "",
            "url": kb.href(f"/help#{aid}", lang), "blocks": blocks}


def payload(lang: Optional[str]) -> dict:
    """Everything the studio's Help view needs, in ``lang`` (English when unknown)."""
    lang = _lang(lang)
    fx = facts(lang)
    c = CONTENT[lang]
    return {
        "lang": lang,
        "groups": [{"id": g, "title": c["groups"][g], "articles": list(arts)} for g, arts in STRUCTURE],
        "articles": [article_blocks(a, lang, fx) for a in ARTICLES],
        "public": kb.href("/help", lang),
    }
