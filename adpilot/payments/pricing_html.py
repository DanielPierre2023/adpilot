"""Server-rendered pricing rows for the public landing page (``GET /``).

The rows come from the approved catalog in ``entitlements.py`` (via
``billing.plans()``), so the landing page, ``GET /plans``, Stripe Checkout and the
studio Billing view show the same numbers. Every value is HTML-escaped. The
monthly/annual toggle is ``/static/landing-pricing.js`` (no inline script)."""
from __future__ import annotations

from html import escape

MARKER = "<!--PRICING_ROWS-->"
HIGHLIGHT = "business"


def _eur(v) -> str:
    v = float(v or 0)
    return f"€{v:,.0f}" if v == int(v) else f"€{v:,.2f}"


def _n(v) -> str:
    v = int(v)
    return "unlimited" if v < 0 else f"{v:,}"


def rows() -> str:
    from .. import billing, company
    from . import stripe_billing as sb

    out = []
    for p in billing.plans():
        key = p.get("plan")
        if not (p.get("purchasable") or p.get("custom") or key == "free"):
            continue                                   # internal plans (house owner) stay hidden
        name = escape(str(p.get("name") or key))
        best = " class=\"best\"" if key == HIGHLIGHT else ""
        if p.get("custom"):
            mail = escape(f"mailto:{company.EMAIL}?subject=AdPilot%20Enterprise")
            out.append(f"<tr{best}><td class=\"pn\">{name}</td><td class=\"n\"><span class=\"pp\">Custom</span></td>"
                       "<td class=\"n\" colspan=\"4\">custom price and limits, set by contract</td><td>yes</td>"
                       f"<td class=\"act\"><a class=\"pbtn\" href=\"{mail}\">Contact us</a></td></tr>")
            continue
        month = _eur(p.get("price_net_eur"))
        year = _eur(p.get("price_annual_month_eur") or p.get("price_net_eur"))
        # Free's credits are one-time; its publishes renew every month like every plan's
        # (entitlements._roll_publish_window), so only the credits cell says "one-time".
        credits = _n(p.get("credits")) + (" one-time" if p.get("credits_one_time") else "")
        publishes = _n(p.get("publishes"))
        if key == "free":
            cta, cls = "Start free", "pbtn"
        elif key in sb.TRIAL_PLANS and sb._trial_days():
            cta, cls = f"{sb._trial_days()}-day trial", "pbtn pri"
        else:
            cta, cls = "Choose", "pbtn"
        out.append(
            f"<tr{best}><td class=\"pn\">{name}</td>"
            f"<td class=\"n\"><span class=\"pp\" data-month=\"{escape(month)}\" data-year=\"{escape(year)}\">"
            f"{escape(month)}</span></td>"
            f"<td class=\"n\">{escape(credits)}</td><td class=\"n\">{escape(publishes)}</td>"
            f"<td class=\"n\">{escape(_n(p.get('brands')))}</td><td class=\"n\">{escape(_n(p.get('seats')))}</td>"
            f"<td>{'yes' if p.get('video') else 'no'}</td>"
            f"<td class=\"act\"><a class=\"{cls}\" href=\"/app\">{escape(cta)}</a></td></tr>")
    return "\n".join(out)


def addons_note() -> str:
    from .. import entitlements as ent

    packs = [f"{a['qty']:,} for {_eur(a['price_eur'])}" for k, a in ent.ADDONS.items() if a.get("grants") == "credits"]
    extra = []
    for k, label in (("publishes_100", "+100 publishes"), ("extra_brand", "extra brand"), ("extra_seat", "extra seat")):
        a = ent.ADDONS.get(k)
        if a:
            extra.append(f"{label} {_eur(a['price_eur'])}" + ("" if k == "publishes_100" else "/month"))
    return escape("Credit packs: " + ", ".join(packs) + ". Add-ons: " + ", ".join(extra) + ".")


def render(html: str) -> str:
    """Fill the landing page's pricing markers. Never raises: on any error the
    markers are left out and the page still renders."""
    try:
        return html.replace(MARKER, rows()).replace("<!--PRICING_ADDONS-->", addons_note())
    except Exception:
        return html.replace(MARKER, "").replace("<!--PRICING_ADDONS-->", "")
