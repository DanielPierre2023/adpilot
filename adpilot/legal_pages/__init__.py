"""The public legal pages — ``/legal``, ``/terms``, ``/privacy``, ``/cookies`` and
``/accessibility`` — in English, Romanian, Greek, French and German.

The wording lives in one module per language (``en.py`` … ``de.py``), all with the same
pages and section ids. Every fact that the code knows is filled in here at render time
so the pages cannot drift from it:

* company facts from :mod:`adpilot.company` (the registered office stays "to be
  published" until ``REGISTERED_OFFICE`` is set — never invented);
* plans, allowances, packs and credit costs from :mod:`adpilot.entitlements`, the
  trial from :mod:`adpilot.payments.stripe_billing`, opt-in overage from
  :mod:`adpilot.billing_overage`, and VAT-inclusive prices for the visitor's country
  from :mod:`adpilot.vat_rates`;
* the withdrawal instructions and model form from :mod:`adpilot.legal_texts`;
* cookie and storage names and lifetimes from :mod:`adpilot.auth` /
  :mod:`adpilot.consent` (and :data:`STORAGE`, which a test keeps equal to the keys the
  front-end really uses);
* processors from :data:`PROCESSORS` (a test checks each one is really called by the
  code), the data region from ``company.DATA_HOSTING``, media retention and export
  limits from :mod:`adpilot.gdpr`.

Text is plain in the language modules; it is escaped here, and only then are the
``{placeholders}`` replaced with HTML this module builds (links, escaped values).
Each page carries a visible "draft, pending legal review" note.
"""
from __future__ import annotations

from html import escape
from typing import Optional

from .. import company
from ..legal_texts import norm_lang
from . import de, el, en, fr, ro

CONTENT = {"en": en.C, "ro": ro.C, "el": el.C, "fr": fr.C, "de": de.C}
PAGE_KEYS = {"/legal": "legal", "/terms": "terms", "/privacy": "privacy", "/cookies": "cookies",
             "/accessibility": "accessibility"}
ACCESSIBILITY_DATE = "2026-12-12"     # when the accessibility statement was prepared
AUTHORITY_URL = "https://www.gov.cy/dataprotection/"
DSA_LANGUAGES = ("en", "el")          # languages of the DSA points of contact (Art. 11(3), 12)

# Processors: (name, purpose key, location key, safeguard key, code marker). The marker is
# a string that occurs in the code calling that provider (checked by a test).
PROCESSORS: tuple[tuple[str, str, str, str, str], ...] = (
    ("Cloudflare", "p_hosting", "loc_global", "sg_dpf", "cloudflare"),
    ("Convex", "p_db", "loc_hosting", "sg_eu", "convex"),
    ("Stripe", "p_pay", "loc_stripe", "sg_dpf", "api.stripe.com|StripeClient"),
    ("Resend / SMTP", "p_mail", "loc_us", "sg_dpf", "api.resend.com"),
    ("Anthropic", "p_text", "loc_us", "sg_dpf", "api.anthropic.com"),
    ("OpenAI", "p_openai", "loc_us", "sg_dpf", "api.openai.com"),
    ("Google (Gemini, Veo)", "p_google", "loc_us", "sg_dpf", "generativelanguage.googleapis.com"),
    ("OpenRouter", "p_router", "loc_us", "sg_dpf", "openrouter.ai"),
    ("fal.ai (FLUX by Black Forest Labs, Kling, Seedance)", "p_fal", "loc_us", "sg_dpf", "fal.run"),
    ("Runway", "p_video", "loc_us", "sg_dpf", "runwayml.com"),
    ("ElevenLabs", "p_voice", "loc_us", "sg_dpf", "api.elevenlabs.io"),
    ("Ideogram", "p_image", "loc_tbc", "sg_dpf", "api.ideogram.ai"),
    ("Recraft", "p_image", "loc_tbc", "sg_dpf", "api.recraft.ai"),
)

# Browser storage: (name, type, purpose key, duration key, category). Cookie names and
# lifetimes come from the code; the web-storage keys are checked against the front-end.
# A key may also be used as a prefix, "<key>:<opaque user id>" (the dashboard keeps one list
# per signed-in user); tests/test_legal_pages.py only accepts that form for a listed key.
LOCAL_KEYS = ("ap_cookie_ack", "adpilot_locale", "adpilot.theme", "adpilot.rail", "adpilot.panel", "adpilot.panelW", "adpilot_brand", "adpilot_ob_done",
              "adpilot.dash.stars", "adpilot.dash.pins", "adpilot.review.lang")
SESSION_KEYS = ("adpilot.twin.selection", "adpilot.review.name", "adpilot.review.token")


def storage() -> list[tuple[str, str, str, str, str]]:
    from .. import auth, consent

    days = max(1, round(auth._TOKEN_TTL / 86400))
    minutes = max(1, round(consent.COOKIE_TTL_S / 60))
    return [
        (auth.COOKIE_NAME, "t_cookie", "s_session", f"d_days:{days}", "cat_necessary"),
        (consent.COOKIE, "t_cookie", "s_consent", f"d_minutes:{minutes}", "cat_necessary"),
        ("ap_cookie_ack", "t_local", "s_ack", "d_until_clear", "cat_functional"),
        ("adpilot_locale", "t_local", "s_locale", "d_until_clear", "cat_functional"),
        ("adpilot.theme", "t_local", "s_theme", "d_until_clear", "cat_functional"),
        ("adpilot.rail", "t_local", "s_rail", "d_until_clear", "cat_functional"),
        ("adpilot.panel", "t_local", "s_panel", "d_until_clear", "cat_functional"),
        ("adpilot.panelW", "t_local", "s_panel_w", "d_until_clear", "cat_functional"),
        ("adpilot_brand", "t_local", "s_brand", "d_until_clear", "cat_functional"),
        ("adpilot_ob_done", "t_local", "s_ob", "d_until_clear", "cat_functional"),
        ("adpilot.dash.stars", "t_local", "s_dash_stars", "d_until_clear", "cat_functional"),
        ("adpilot.dash.pins", "t_local", "s_dash_pins", "d_until_clear", "cat_functional"),
        ("adpilot.review.lang", "t_local", "s_rlang", "d_until_clear", "cat_functional"),
        ("adpilot.twin.selection", "t_session", "s_twin_selection", "d_tab", "cat_functional"),
        ("adpilot.review.name", "t_session", "s_rname", "d_tab", "cat_functional"),
        ("adpilot.review.token", "t_session", "s_rtoken", "d_tab", "cat_necessary"),
    ]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _ui(lang: str, key: str, **kw) -> str:
    s = CONTENT[lang]["ui"].get(key) or CONTENT["en"]["ui"][key]
    return s.format(**kw) if kw else s


def _a(href: str, text: str) -> str:
    return f'<a href="{escape(href)}">{escape(text)}</a>'


def _money(cents: int, lang: str) -> str:
    from ..legal_mail import money

    return money(int(cents), lang, "eur")


def _cents(eur: Optional[float]) -> Optional[int]:
    return None if eur is None else int(round(float(eur) * 100))


def _price(net_cents: int, lang: str, country: str) -> str:
    from .. import vat_rates

    if net_cents == 0:
        return _money(0, lang)
    rate = vat_rates.rate(country)                     # percent, e.g. Decimal("25.5")
    pct = f"{rate:.0f}" if rate == int(rate) else f"{rate:.1f}"
    if lang != "en":
        pct = pct.replace(".", ",")
    return _ui(lang, "price_fmt", net=_money(net_cents, lang), gross=_money(vat_rates.gross(net_cents, country), lang),
               rate=pct, country=country)


def _table(head: list[str], rows: list[list[str]], caption: str = "") -> str:
    """A table; ``head`` and ``rows`` are plain text (escaped here)."""
    cap = f"<caption>{escape(caption)}</caption>" if caption else ""
    th = "".join(f'<th scope="col">{escape(h)}</th>' for h in head)
    body = "".join("<tr>" + "".join((f'<th scope="row">{escape(c)}</th>' if i == 0 else f"<td>{escape(c)}</td>")
                                    for i, c in enumerate(r)) + "</tr>" for r in rows)
    # the wrapper scrolls sideways on a phone: focusable, so keyboard users can scroll it (WCAG 2.1.1)
    label = escape(caption or ", ".join(head))
    return (f'<div class="ps-tablewrap" role="region" tabindex="0" aria-label="{label}">'
            f'<table class="ps-table">{cap}<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')


def _num(n: int, lang: str) -> str:
    if n < 0:
        return _ui(lang, "unlimited")
    s = f"{n:,}"
    return s if lang == "en" else s.replace(",", " ")


# --------------------------------------------------------------------------- #
# dynamic blocks
# --------------------------------------------------------------------------- #
def plans_table(lang: str, country: str) -> str:
    from .. import entitlements as ent
    from ..payments import pricing_html

    rows = []
    for key, p in ent.PLANS.items():
        if p.get("internal"):
            continue
        if p.get("custom"):
            # limits and price are set by contract (as on the pricing page), never copied
            by = pricing_html.t(lang, "by_contract")
            rows.append([p["name"], _ui(lang, "on_request"), _ui(lang, "on_request"), by, by, by, by, by])
            continue
        else:
            month = _price(_cents(p["price_net_eur"]), lang, country)
            y = p.get("price_annual_month_eur")
            year = _price(_cents(y), lang, country) if (y is not None and p.get("purchasable")) else "—"
        credits = _num(p["credits"], lang)
        if p.get("credits_one_time"):
            credits = _ui(lang, "once", n=credits)
        rows.append([p["name"], month, year, credits, _num(p["publishes"], lang), _num(p["brands"], lang),
                     _num(p["seats"], lang), _num(p["byo_gen_cap"], lang) if p.get("byo") else "—"])
    head = [_ui(lang, k) for k in ("th_plan", "th_month", "th_year", "th_credits", "th_publishes", "th_brands",
                                   "th_seats", "th_byo")]
    return _table(head, rows, _ui(lang, "plans_caption", country=country))


def packs_table(lang: str, country: str) -> str:
    from .. import entitlements as ent
    from ..payments import stripe_billing as sb

    rows = []
    for key, a in ent.ADDONS.items():
        g = a["grants"]
        label = {"credits": _ui(lang, "pack_credits", n=_num(a["qty"], lang)),
                 "publishes": _ui(lang, "pack_publishes", n=_num(a["qty"], lang)),
                 "brands": _ui(lang, "extra_brand"), "seats": _ui(lang, "extra_seat")}.get(g, key)
        billing = _ui(lang, "billing_month") if key in sb.RECURRING_ADDONS else _ui(lang, "billing_once")
        rows.append([label, _price(_cents(a["price_eur"]), lang, country), billing])
    return _table([_ui(lang, "th_item"), _ui(lang, "th_price"), _ui(lang, "th_billing")], rows)


def weights_table(lang: str) -> str:
    from .. import entitlements as ent

    q = lambda k: _ui(lang, "q_" + k)  # noqa: E731
    rows = []
    for k, v in ent.CREDIT_WEIGHTS.get("image", {}).items():
        rows.append([_ui(lang, "w_image", q=q(k)), str(v)])
    for k, v in ent.CREDIT_WEIGHTS.get("video", {}).items():
        if k == "motion":
            label = _ui(lang, "w_motion", s=ent.VIDEO_BLOCK_SECONDS)
        elif k == "broll":
            label = _ui(lang, "w_broll")
        else:
            label = _ui(lang, "w_video", q=q(k), s=ent.VIDEO_BLOCK_SECONDS)
        rows.append([label, str(v)])
    for k, v in ent.CREDIT_WEIGHTS.get("cast", {}).items():
        rows.append([_ui(lang, "w_cast_" + k), str(v)])
    for k, v in ent.CREDIT_WEIGHTS.get("avatar", {}).items():
        rows.append([_ui(lang, "w_avatar", q=q(k), s=ent.VIDEO_BLOCK_SECONDS), str(v)])
    for k, v in ent.CREDIT_WEIGHTS.get("speech", {}).items():
        rows.append([_ui(lang, "w_speech", q=q(k)), str(v)])
    for k, v in ent.CREDIT_WEIGHTS.get("clone", {}).items():
        rows.append([_ui(lang, "w_clone", q=q(k)), str(v)])
    for _k, v in ent.CREDIT_WEIGHTS.get("copy", {}).items():
        rows.append([_ui(lang, "w_copy"), str(v)])
    return _table([_ui(lang, "th_output"), _ui(lang, "th_cost")], rows)


def scopes_table(lang: str) -> str:
    """The OAuth permissions AdPilot asks each network for, read from the connectors
    (adpilot/kb.py network_rows) and the Meta ad-account connection, so the privacy
    policy cannot drift from the code."""
    from .. import kb
    from ..ads import accounts as ad_accounts

    rows = [[r["name"], ", ".join(r["scopes"]) or "—"] for r in kb.network_rows()]
    for spec in ad_accounts.NETWORKS.values():
        if spec.get("oauth"):
            rows.append([spec["display"], ", ".join(spec["scopes"])])
    return _table([_ui(lang, "th_network"), _ui(lang, "th_scopes")], rows, _ui(lang, "scopes_caption"))


def processors_table(lang: str) -> str:
    hosting = company.DATA_HOSTING
    rows = []
    for name, purpose, loc, sg, _marker in PROCESSORS:
        where = (f"{hosting['location']} ({hosting['region']})" if loc == "loc_hosting" else _ui(lang, loc))
        rows.append([name, _ui(lang, purpose), where, _ui(lang, sg)])
    return _table([_ui(lang, k) for k in ("th_provider", "th_purpose", "th_location", "th_safeguard")], rows)


def storage_table(lang: str) -> str:
    rows = []
    for name, typ, purpose, dur, cat in storage():
        key, _, n = dur.partition(":")
        rows.append([name, _ui(lang, typ), _ui(lang, purpose), _ui(lang, key, n=n) if n else _ui(lang, key),
                     _ui(lang, cat)])
    return _table([_ui(lang, k) for k in ("th_name", "th_type", "th_purpose", "th_duration", "th_category")], rows)


def withdrawal_block(lang: str) -> str:
    from ..legal_texts import model_form, withdrawal_instructions
    from ..public_site import absolute, page_url

    url = absolute(page_url("/withdraw", lang))
    w = withdrawal_instructions(lang, url=url)
    f = model_form(lang)
    out = [f'<div class="ps-box" id="withdrawal-instructions"><h3>{escape(w["title"])}</h3>']
    out += [f"<p>{escape(p)}</p>" for p in w["body"]]
    out.append(f"<h4>{escape(w['effects_title'])}</h4>")
    out += [f"<p>{escape(p)}</p>" for p in w["effects"]]
    out.append("</div>")
    out.append(f'<div class="ps-box" id="model-form"><h3>{escape(f["title"])}</h3><p>{escape(f["note"])}</p>')
    out.append("<ul>" + "".join(f"<li>{escape(ln)}</li>" for ln in f["lines"]) + "</ul>")
    out.append(f'<p class="ps-help">{escape(f["foot"])}</p></div>')
    return "".join(out)


def company_block(lang: str) -> str:
    rows, head = [], []
    for label, value in company.legal_notice_lines(lang):
        if not label:
            head.append(f"<p><strong>{escape(value)}</strong></p>" if not head else f"<p>{escape(value)}</p>")
            continue
        if value == company.EMAIL:
            v = _a(f"mailto:{value}", value)
        elif label == company.LABELS[lang]["office"] and not company.REGISTERED_OFFICE:
            v = f'<span class="ps-pending">{escape(value)}</span>'
        else:
            v = escape(value)
        rows.append(f"<dt>{escape(label)}</dt><dd>{v}</dd>")
    return "".join(head) + f'<dl class="ps-notice">{"".join(rows)}</dl>'


# --------------------------------------------------------------------------- #
# facts and rendering
# --------------------------------------------------------------------------- #
def facts(lang: str) -> dict[str, str]:
    """Placeholder -> HTML (already escaped) for the page texts."""
    from .. import billing_overage, consent, gdpr
    from .. import entitlements as ent
    from ..payments import stripe_billing as sb
    from ..public_site import TITLES, page_url

    office = company.REGISTERED_OFFICE
    office_txt = company.registered_office(lang)
    free = ent.PLANS["free"]
    trial_plans = [ent.PLANS[p]["name"] for p in sb.TRIAL_PLANS if p in ent.PLANS]
    days = gdpr.retention_days()
    hosting = company.DATA_HOSTING
    v = consent.versions()
    overage = (_ui(lang, "overage_on", min=billing_overage.CAP_MIN_EUR, max=billing_overage.CAP_MAX_EUR)
               if billing_overage.offered() else _ui(lang, "overage_off"))

    def link(path: str, label: Optional[str] = None) -> str:
        return _a(page_url(path, lang), label or TITLES.get(path, {}).get(lang) or path)

    return {
        "name": escape(company.NAME), "legal_form": escape(company.LEGAL_FORM[lang]),
        "reg": escape(company.REGISTRATION_NO), "vat": escape(company.VAT_NO),
        "office": escape(office_txt) if office else f'<span class="ps-pending">{escape(office_txt)}</span>',
        "email": _a(f"mailto:{company.EMAIL}", company.EMAIL),
        "terms": link("/terms"), "privacy": link("/privacy"), "cookies": link("/cookies"),
        "legal": link("/legal"), "report": link("/report"), "accessibility": link("/accessibility"),
        "withdraw": link("/withdraw", company.WITHDRAW_LABEL[lang]),
        "confirm_label": escape(company.CONFIRM_WITHDRAWAL_LABEL[lang]),
        "studio": _a("/app", "studio" if lang in ("en", "fr", "ro") else "Studio"),
        "authority": _a(AUTHORITY_URL, AUTHORITY_URL),
        "trial_days": str(sb._trial_days()), "trial_plans": escape(_ui(lang, "and").join(trial_plans)),
        "free_credits": str(free["credits"]), "free_publishes": str(free["publishes"]),
        "media_retention": escape(_ui(lang, "media_days", n=days) if days else _ui(lang, "media_keep")),
        "hosting": escape(f"{hosting['provider']}, {hosting['location']} ({hosting['region']})"),
        "overage": escape(overage),
        "max_media": escape(_num(gdpr.MAX_MEDIA, lang)),
        "max_media_gb": escape(f"{gdpr.MAX_MEDIA_BYTES / (1024 ** 3):.1f}".replace(".", "," if lang != "en" else ".")),
        "terms_version": escape(v["terms"]), "privacy_version": escape(v["privacy"]),
        "a11y_date": escape(ACCESSIBILITY_DATE),
        "to_confirm": f'<span class="ps-pending">{escape(_ui(lang, "to_confirm"))}</span>',
        "dsa_langs": escape(_ui(lang, "dsa_langs")),
        "ads_scopes": escape(", ".join(_ad_scopes())),
    }


def _ad_scopes() -> list[str]:
    from ..ads import accounts as ad_accounts

    return list(ad_accounts.NETWORKS["meta"]["scopes"])


def _fill(text: str, f: dict[str, str]) -> str:
    return escape(text, quote=False).format_map(f)


def _block(b, lang: str, f: dict, country: str) -> str:
    if isinstance(b, str):
        return f"<p>{_fill(b, f)}</p>"
    kind = b[0]
    if kind == "ul":
        # the trial item only while a trial is offered (STRIPE_TRIAL_DAYS may be 0)
        items = [x for x in b[1] if not ("{trial_days}" in x and f.get("trial_days") in ("0", ""))]
        return "<ul>" + "".join(f"<li>{_fill(x, f)}</li>" for x in items) + "</ul>"
    if kind == "h3":
        return f"<h3>{_fill(b[1], f)}</h3>"
    if kind == "note":
        return f'<p class="ps-note">{_fill(b[1], f)}</p>'
    if kind == "plans":
        return plans_table(lang, country)
    if kind == "packs":
        return packs_table(lang, country)
    if kind == "weights":
        return weights_table(lang)
    if kind == "processors":
        return processors_table(lang)
    if kind == "scopes":
        return scopes_table(lang)
    if kind == "storage":
        return storage_table(lang)
    if kind == "withdrawal":
        return withdrawal_block(lang)
    if kind == "company":
        return company_block(lang)
    raise ValueError(f"unknown block {kind!r}")


def render(path: str, lang: str, *, country: Optional[str] = None) -> str:
    """The inner HTML (below the page title) of legal page ``path`` in ``lang``."""
    from .. import vat_rates

    lang = norm_lang(lang)
    country = vat_rates.normalize(country)
    page = CONTENT[lang][PAGE_KEYS[path]]
    f = facts(lang)
    out = [f'<p class="ps-draft" role="note">{escape(_ui(lang, "draft"))}</p>']
    if page.get("meta"):
        out.append(f'<p class="ps-meta">{_fill(page["meta"], f)}</p>')
    for b in page.get("intro", []):
        out.append(_block(b, lang, f, country))
    sections = page["sections"]
    if len(sections) > 3:
        toc = "".join(f'<li><a href="#{sid}">{escape(h)}</a></li>' for sid, h, _ in sections)
        out.append(f'<nav class="ps-toc" aria-label="{escape(_ui(lang, "toc"))}"><ol>{toc}</ol></nav>')
    numbered = page.get("numbered", True)
    for i, (sid, heading, blocks) in enumerate(sections, 1):
        h = f"{i}. {heading}" if numbered else heading
        out.append(f'<section id="{sid}"><h2>{escape(h)}</h2>')
        out += [_block(b, lang, f, country) for b in blocks]
        out.append("</section>")
    return "".join(out)


def plain_text(path: str, lang: str) -> str:
    """Legal page ``path`` as plain text (for emails: the terms on a durable medium).
    Headings, paragraphs, list items and table rows each start a line; the table of
    contents is left out (it only repeats the headings)."""
    import html as _html
    import re

    h = render(path, lang)
    h = re.sub(r'<nav class="ps-toc".*?</nav>', "", h, flags=re.S)
    h = re.sub(r"<(script|style)\b.*?</\1>", "", h, flags=re.S | re.I)
    h = re.sub(r"<li\b[^>]*>", "\n- ", h)
    h = re.sub(r"</t[dh]>\s*<t[dh]\b[^>]*>", " | ", h)
    h = re.sub(r"</(p|h2|h3|tr|ul|ol|table|section|dt|dd|caption)>", "\n", h)
    h = re.sub(r"<h2\b[^>]*>", "\n", h)
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = _html.unescape(re.sub(r"<[^>]+>", "", h))
    lines = [" ".join(x.split()) for x in h.split("\n")]
    out, blank = [], False
    for ln in lines:
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(out).strip()
