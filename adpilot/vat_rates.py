"""EU-27 standard VAT rates, for DISPLAYING VAT-inclusive prices to consumers.

Display only. The amount a customer pays is computed by Stripe Tax at checkout
(Stripe prices are net, ``tax_behavior=exclusive``; a business with a valid VAT ID
in another Member State pays no VAT under the reverse charge). Every label that shows
a gross price from this module must say that the final amount is confirmed at
checkout.

Electronically supplied services to consumers are taxed at the customer's Member State
standard rate (VAT Directive 2006/112/EC Art. 58). Region-specific rates (Azores,
Madeira, Canary Islands, Greek islands, Heligoland, ...) are not modelled: the
mainland standard rate is shown.

Sources (checked 2026-12-12)
----------------------------
* All 27 rates: European Commission, Your Europe, "VAT rules and rates", table of
  standard rates, https://europa.eu/youreurope/business/taxation/vat/vat-rules-rates/index_en.htm
  (page marked "Last checked: 13/07/2026"; fetched 2026-12-12).
* Recent changes cross-checked with the national tax authority:
  - FI 25.5 % since 1 Sep 2024: Vero (Finnish Tax Administration),
    https://www.vero.fi/en/businesses-and-corporations/taxes-and-charges/vat/rates-of-vat/
  - EE 24 % since 1 Jul 2025: Maksu- ja Tolliamet (EMTA),
    https://emta.ee/en/business-client/taxes-and-payment/value-added-tax (via search
    extract; the page itself returned 404 to the fetcher).
* NOT verified against a national authority (secondary sources only, consistent with
  the Commission table): RO 21 % since 1 Aug 2025 (Law 141/2025), SK 23 % since
  1 Jan 2025. No standard-rate change for 13 Jul - 12 Dec 2026 was found in any
  source, but no official source dated after 13 Jul 2026 covers all 27 states.
Re-check this table whenever a Member State announces a rate change, and at least
every January and July.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Mapping, Optional

CHECKED = "2026-12-12"
DEFAULT_COUNTRY = "CY"          # the seller's country: the rate shown when the visitor's is unknown

# ISO 3166-1 alpha-2 (Greece is GR here; its VAT prefix is EL) -> standard rate in percent
STANDARD_RATES: dict[str, Decimal] = {
    "AT": Decimal("20"), "BE": Decimal("21"), "BG": Decimal("20"), "CY": Decimal("19"),
    "CZ": Decimal("21"), "DE": Decimal("19"), "DK": Decimal("25"), "EE": Decimal("24"),
    "GR": Decimal("24"), "ES": Decimal("21"), "FI": Decimal("25.5"), "FR": Decimal("20"),
    "HR": Decimal("25"), "HU": Decimal("27"), "IE": Decimal("23"), "IT": Decimal("22"),
    "LT": Decimal("21"), "LU": Decimal("17"), "LV": Decimal("21"), "MT": Decimal("18"),
    "NL": Decimal("21"), "PL": Decimal("23"), "PT": Decimal("23"), "RO": Decimal("21"),
    "SE": Decimal("25"), "SI": Decimal("22"), "SK": Decimal("23"),
}
EU_COUNTRIES: frozenset[str] = frozenset(STANDARD_RATES)
# rates confirmed only by the Commission table and secondary sources (see docstring)
UNVERIFIED_NATIONALLY: frozenset[str] = frozenset({"RO", "SK"})

_CODE = re.compile(r"^[A-Z]{2}$")
VISITOR_HEADER = "x-visitor-country"


def normalize(country: Optional[str]) -> str:
    """An EU country code, or :data:`DEFAULT_COUNTRY` for anything else."""
    c = (country or "").strip().upper()
    if c == "EL":                       # Greece's VAT prefix
        c = "GR"
    return c if _CODE.match(c) and c in EU_COUNTRIES else DEFAULT_COUNTRY


def rate(country: Optional[str] = DEFAULT_COUNTRY) -> Decimal:
    """The standard rate in percent (e.g. ``Decimal("25.5")``)."""
    return STANDARD_RATES[normalize(country)]


def _bp(country: Optional[str]) -> int:
    return int(rate(country) * 100)      # hundredths of a percent: 25.5 % -> 2550


def gross(net_cents: int, country: Optional[str] = DEFAULT_COUNTRY) -> int:
    """The VAT-inclusive amount in cents. VAT is rounded half-up to the cent (the
    commercial rounding used on EU invoices); negative amounts mirror positive ones."""
    n = int(net_cents)
    sign = -1 if n < 0 else 1
    return sign * (abs(n) + vat(abs(n), country))


def vat(net_cents: int, country: Optional[str] = DEFAULT_COUNTRY) -> int:
    """The VAT amount in cents on ``net_cents`` (half-up)."""
    n = int(net_cents)
    sign = -1 if n < 0 else 1
    return sign * ((abs(n) * _bp(country) + 5000) // 10000)


def visitor_country(source: Any) -> str:
    """The visitor's EU country from the ``X-Visitor-Country`` header the Cloudflare
    Worker sets from ``request.cf.country`` (it overwrites any client-sent value).
    ``source`` is a Starlette request or a headers mapping. Anything missing,
    malformed or outside the EU gives :data:`DEFAULT_COUNTRY`."""
    headers: Mapping = getattr(source, "headers", source) or {}
    try:
        value = headers.get(VISITOR_HEADER) or headers.get("X-Visitor-Country")
    except Exception:
        value = None
    return normalize(value if isinstance(value, str) else None)
