"""Shared building blocks of the knowledge-base pages: ``/docs`` (technical,
:mod:`adpilot.docs_page`) and ``/help`` (:mod:`adpilot.help_center`), both EN/RO/EL/FR/DE.

Every number and list the two pages state comes from code, never from the text:

* :func:`facts` — plan allowances, credit weights and video bounds (via
  :func:`adpilot.landing.facts`), plus account, publishing, approval, API, overage
  and security constants read from the modules that enforce them;
* :func:`network_rows` — the organic publishing networks from the connector registry
  (:mod:`adpilot.publish.networks`), with their formats, OAuth scopes and whether the
  network still has to approve the app (partner-gated);
* :func:`paid_networks` — the ad networks a tenant can actually connect
  (:data:`adpilot.ads.accounts.NETWORKS` with ``oauth``);
* :data:`AI_LABEL_NETWORKS` — the connectors that set the network's own AI-content
  label (a test checks it against the connector code).

Text markup (:func:`render`), used by the help strings and the docs template, is
applied to plain text AFTER it has been escaped, so a value can never inject HTML:

* ``{name}`` — a fact (formatted first, then escaped with the rest);
* ``[[key]]`` — the studio's own label ``key`` in the page language
  (:mod:`adpilot.help_center.labels`, kept equal to the studio string tables by a
  test), shown as ``<b class="kb-ui">``;
* ``[text](/path)`` — a link to a root-relative path on this site (nothing else is
  accepted); public-site pages get ``?lang=`` so the reader stays in their language.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path
from typing import Optional

from . import company, public_site

LANGS = company.LOCALES
_AND = {"en": "and", "ro": "și", "el": "και", "fr": "et", "de": "und"}

# Connectors whose publish call sets the network's own "AI-generated" flag
# (TikTok is_aigc, YouTube containsSyntheticMedia, Threads is_ai_generated,
# Pinterest ai_disclosures). tests/test_kb_pages.py keeps this equal to the code.
AI_LABEL_NETWORKS: tuple[str, ...] = ("tiktok", "youtube", "threads", "pinterest")

# formats a connector can post, in display order (key in NetworkConnector.supports)
FORMATS = (("organic_image", "image"), ("organic_video", "video"), ("carousel", "carousel"),
           ("story", "story"), ("reel", "reel"))


def join(names: list[str], lang: str) -> str:
    names = [n for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + f" {_AND.get(lang, 'and')} " + names[-1]


def network_name(key: str) -> str:
    from .landing import NETWORK_NAMES

    return NETWORK_NAMES.get(key, key)


def network_rows() -> list[dict]:
    """One row per organic network, Meta first (one connection for Facebook Pages and
    Instagram professional accounts)."""
    from .publish import base, oauth
    from .publish.networks import NETWORKS

    rows = [{"key": "meta", "name": "Facebook + Instagram", "target": "Facebook Page, Instagram professional account",
             "formats": ["image", "video", "carousel", "story", "reel"],
             "scopes": [s for s in re.split(r"[,\s]+", oauth.SCOPES) if s], "gated": False,
             "approval_env": "", "ai_label": False}]
    for n in NETWORKS:
        c = base.get(n)
        sup = getattr(c, "supports", {}) or {}
        env = getattr(c, "approval_env", "") or ""
        rows.append({
            "key": n, "name": network_name(n), "target": getattr(c, "target_label", "") or "",
            "formats": [label for k, label in FORMATS if sup.get(k)],
            "scopes": list(getattr(c, "scopes", ()) or ()),
            "gated": bool(env) and not (c.is_approved() if c else False),
            "approval_env": env, "ai_label": n in AI_LABEL_NETWORKS,
        })
    return rows


def paid_networks() -> list[str]:
    """Display names of the ad networks a workspace can connect today."""
    from .ads import accounts

    return [spec["display"] for spec in accounts.NETWORKS.values() if spec.get("oauth")]


def facts(lang: str = "en") -> dict:
    """Every value the docs and help text is formatted with, localized for ``lang``."""
    from . import apikeys, auth, auth_lifecycle, billing_overage, consent, email_verify, landing, mfa, whitelabel
    from .ads import safety
    from .approvals import DEFAULT_TTL_H
    from .models import MAX_VARIANTS
    from .payments import pricing_html
    from .publish import scheduler, slots

    lang = lang if lang in LANGS else "en"
    cat = pricing_html.catalog()
    fx = dict(landing.facts(lang, cat))
    fi = lambda n: pricing_html.fmt_int(n, lang)  # noqa: E731
    plans = {p["plan"]: p for p in cat["plans"]}
    names = {k: pricing_html.plan_name(p, lang) for k, p in plans.items()}
    order = [p["plan"] for p in cat["plans"]]
    free = plans.get("free", {})
    offer = billing_overage.public_offer()

    def eur(v) -> str:
        return pricing_html.money(int(round(float(v) * 100)), lang) if v is not None else ""

    doms = [f"{names[k]} {fi(n)}" for k, n in whitelabel.HOST_LIMITS.items() if k in names]
    from . import entitlements as ent
    agent = [f"{names[k]} {fi(ent.feature(k, 'agent_credits'))}" for k in order
             if k in names and not plans[k].get("custom") and ent.feature(k, "agent_credits") > 0]
    maxim = [names[k] for k in order if k in names and ent.feature(k, "agent_maxim")]
    daily = [names[k] for k in order if k in names and ent.feature(k, "agent_daily")]
    gated = [r["name"] for r in network_rows() if r["approval_env"]]
    fx.update({
        "free_brands": fi(free.get("brands", 0)), "free_seats": fi(free.get("seats", 0)),
        "max_variants": MAX_VARIANTS,
        "trial_plans": join([names.get(k, k) for k in cat["trial_plans"]], lang),
        "has_trial": bool(cat["trial_days"] and cat["trial_plans"]),
        "save_pct": cat["save_pct"],
        "roles": len(auth.ROLES),
        "invite_days": auth_lifecycle.INVITE_TTL_S // 86400, "reset_min": auth_lifecycle.RESET_TTL_S // 60,
        "code_min": email_verify.CODE_TTL_S // 60,
        "code_digits": 6,                       # email_verify: f"{secrets.randbelow(1_000_000):06d}"
        "mfa_digits": mfa.DIGITS, "recovery": mfa.RECOVERY_CODES,
        "session_days": max(1, round(auth._TOKEN_TTL / 86400)),
        "consent_min": max(1, round(consent.COOKIE_TTL_S / 60)),
        "retries": scheduler.MAX_ATTEMPTS,
        "fb_min": scheduler.NATIVE_MIN_S // 60, "fb_max_days": scheduler.NATIVE_MAX_S // 86400,
        "stagger": slots.STAGGER_S // 60,
        "link_default_days": DEFAULT_TTL_H // 24,
        "domains": ", ".join(doms),
        "agent_ladder": ", ".join(agent), "agent_per_credit": fi(ent.EXCHANGES_PER_CREDIT["standard"]),
        "agent_maxim_plans": join(maxim, lang),
        "agent_daily_plans": join(daily, lang),
        "api_rate": _api_rate(), "max_keys": apikeys.MAX_KEYS, "scopes": ", ".join(apikeys.SCOPES),
        "auto_plans": join([names[k] for k in order if k in safety.AUTO_PLANS], lang),
        "paid_networks": join(paid_networks(), lang),
        "gated_networks": join(gated, lang),
        "ov_available": bool(offer.get("available")),
        "ov_credit": eur(offer.get("credit_price_eur")), "ov_publish": eur(offer.get("publish_price_eur")),
        "ov_credit_on": offer.get("credit_price_eur") is not None,
        "ov_publish_on": offer.get("publish_price_eur") is not None,
        "cap_min": eur(offer.get("cap_min_eur")), "cap_max": eur(offer.get("cap_max_eur")),
        "biz_toggle": pricing_html.t(lang, "business"),
        "withdraw_label": company.WITHDRAW_LABEL[lang],
        "company": company.NAME, "email": company.EMAIL,
    })
    fx.update(_media_facts())
    return fx


def _media_facts() -> dict:
    """Bounds of the product photo studio, Animate and presenter spots, read from the code."""
    out = {"px_scenes": 4, "animate_min": 5, "animate_max": 10, "animate_card_s": 6, "pr_min_s": 4,
           "pr_max_s": 120, "pr_chars": 1200}
    try:                       # the clip length the studio's Animate button asks for
        js = (Path(__file__).resolve().parent / "api" / "static" / "ext" / "30-video.js").read_text(encoding="utf-8")
        m = re.search(r"image_id: imageId, duration: (\d+)", js)
        if m:
            out["animate_card_s"] = int(m.group(1))
    except OSError:
        pass
    try:
        from .video import remix

        out.update(clone_max_s=remix._provider().CLONE_MAX_S, restyle_max_s=remix._provider().RESTYLE_MAX_S,
                   video_upload_mb=remix.VIDEO_UPLOAD_MAX_BYTES // (1024 * 1024), remix_refs=remix.MAX_REFS["static"],
                   clone_refs=remix.MAX_REFS["clone"])
    except Exception:
        out.update(clone_max_s=60, restyle_max_s=15, video_upload_mb=32, remix_refs=4, clone_refs=6)
    try:
        from .video import cartoon

        out.update(cartoon_styles=len(cartoon.STYLES), mascot_poses=len(cartoon.POSES))
    except Exception:
        out.update(cartoon_styles=9, mascot_poses=4)
    try:
        from .api.routes_product import MAX_SCENES
        from .api.routes_video import AnimateCreate
        from .video import presenter

        dur = AnimateCreate.model_fields["duration"].metadata
        out.update(px_scenes=MAX_SCENES, pr_min_s=presenter.MIN_S, pr_max_s=presenter.MAX_S,
                   pr_chars=presenter.MAX_SCRIPT,
                   animate_min=next(int(m.ge) for m in dur if getattr(m, "ge", None) is not None),
                   animate_max=next(int(m.le) for m in dur if getattr(m, "le", None) is not None))
    except Exception:          # the API routers need FastAPI; the docs never fail on it
        pass
    return out


def _api_rate() -> int:
    try:
        from .api.routes_api import KEY_RATE

        return int(KEY_RATE)
    except Exception:          # the API router needs FastAPI; the docs never fail on it
        return 120


# --------------------------------------------------------------------------- #
# text markup
# --------------------------------------------------------------------------- #
_LABEL = re.compile(r"\[\[([A-Za-z0-9_.]+)\]\]")
_LINK = re.compile(r"\[([^\[\]]+)\]\((/[A-Za-z0-9/_.\-]*(?:#[A-Za-z0-9_\-]+)?)\)")
_PUBLIC = set(public_site.PAGES)


def label(lang: str, key: str) -> str:
    from .help_center.labels import LABELS

    table = LABELS.get(lang) or LABELS["en"]
    if key not in table:
        raise KeyError(f"studio label {key!r} is not in help_center.labels")
    return table[key]


def href(path: str, lang: str) -> str:
    """``path`` (root-relative, optional ``#fragment``) with ``?lang=`` for public pages."""
    base, _, frag = path.partition("#")
    if base in _PUBLIC:
        base = public_site.page_url(base, lang)
    return base + (f"#{frag}" if frag else "")


def render(text: str, lang: str, fx: Optional[dict] = None) -> str:
    """Plain ``text`` with facts, studio labels and site links, as safe HTML."""
    s = text.format_map(fx) if fx is not None and "{" in text else text
    s = escape(s, quote=False)
    s = _LABEL.sub(lambda m: f'<b class="kb-ui">{escape(label(lang, m.group(1)))}</b>', s)
    return _LINK.sub(lambda m: f'<a href="{escape(href(m.group(2), lang))}">{m.group(1)}</a>', s)


def labels_used(text: str) -> list[str]:
    return _LABEL.findall(text)


# --------------------------------------------------------------------------- #
# page chrome
# --------------------------------------------------------------------------- #
def lang_nav(path: str, lang: str) -> str:
    return "".join(
        f'<a href="{escape(public_site.page_url(path, c))}" hreflang="{c}" lang="{c}" '
        f'title="{escape(public_site.LANG_NAMES[c])}"' + (' aria-current="true"' if c == lang else "")
        + f">{c.upper()}</a>" for c in LANGS)
