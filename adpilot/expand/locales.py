"""Per-market language, currency and number formatting (EU/EEA + GB, CH).

Formats follow CLDR conventions for the market's main language. Bulgaria uses the euro
from 2026-01-01. Amounts are formatted, never converted: a price for another currency
must come from the brand (``prices``) or an explicit rate the caller supplies.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

NBSP = " "
NNBSP = " "


@dataclass(frozen=True)
class Locale:
    market: str
    name: str
    language: str
    currency: str
    symbol: str
    symbol_first: bool
    decimal: str
    group: str
    space: bool = True            # space between number and symbol
    decimals: int = 2


_L = [
    Locale("AT", "Austria", "de", "EUR", "€", True, ",", NBSP),
    Locale("BE", "Belgium", "nl", "EUR", "€", True, ",", "."),
    Locale("BG", "Bulgaria", "bg", "EUR", "€", False, ",", NBSP),
    Locale("HR", "Croatia", "hr", "EUR", "€", False, ",", "."),
    Locale("CY", "Cyprus", "el", "EUR", "€", False, ",", "."),
    Locale("CZ", "Czechia", "cs", "CZK", "Kč", False, ",", NBSP),
    Locale("DK", "Denmark", "da", "DKK", "kr.", False, ",", "."),
    Locale("EE", "Estonia", "et", "EUR", "€", False, ",", NBSP),
    Locale("FI", "Finland", "fi", "EUR", "€", False, ",", NBSP),
    Locale("FR", "France", "fr", "EUR", "€", False, ",", NNBSP),
    Locale("DE", "Germany", "de", "EUR", "€", False, ",", "."),
    Locale("GR", "Greece", "el", "EUR", "€", False, ",", "."),
    Locale("HU", "Hungary", "hu", "HUF", "Ft", False, ",", NBSP, decimals=0),
    Locale("IE", "Ireland", "en", "EUR", "€", True, ".", ",", space=False),
    Locale("IT", "Italy", "it", "EUR", "€", False, ",", "."),
    Locale("LV", "Latvia", "lv", "EUR", "€", False, ",", NBSP),
    Locale("LT", "Lithuania", "lt", "EUR", "€", False, ",", NBSP),
    Locale("LU", "Luxembourg", "fr", "EUR", "€", False, ",", "."),
    Locale("MT", "Malta", "en", "EUR", "€", True, ".", ",", space=False),
    Locale("NL", "Netherlands", "nl", "EUR", "€", True, ",", "."),
    Locale("PL", "Poland", "pl", "PLN", "zł", False, ",", NBSP),
    Locale("PT", "Portugal", "pt", "EUR", "€", False, ",", NBSP),
    Locale("RO", "Romania", "ro", "RON", "lei", False, ",", "."),
    Locale("SK", "Slovakia", "sk", "EUR", "€", False, ",", NBSP),
    Locale("SI", "Slovenia", "sl", "EUR", "€", False, ",", "."),
    Locale("ES", "Spain", "es", "EUR", "€", False, ",", "."),
    Locale("SE", "Sweden", "sv", "SEK", "kr", False, ",", NBSP),
    Locale("GB", "United Kingdom", "en", "GBP", "£", True, ".", ",", space=False),
    Locale("CH", "Switzerland", "de", "CHF", "CHF", True, ".", "’"),
    Locale("NO", "Norway", "nb", "NOK", "kr", False, ",", NBSP),
    Locale("IS", "Iceland", "is", "ISK", "kr.", False, ",", ".", decimals=0),
]
LOCALES: dict[str, Locale] = {lc.market: lc for lc in _L}
LANGUAGE_NAMES = {
    "bg": "Bulgarian", "cs": "Czech", "da": "Danish", "de": "German", "el": "Greek", "en": "English",
    "es": "Spanish", "et": "Estonian", "fi": "Finnish", "fr": "French", "hr": "Croatian", "hu": "Hungarian",
    "is": "Icelandic", "it": "Italian", "lt": "Lithuanian", "lv": "Latvian", "nb": "Norwegian (Bokmål)",
    "nl": "Dutch", "pl": "Polish", "pt": "Portuguese (European)", "ro": "Romanian", "sk": "Slovak",
    "sl": "Slovenian", "sv": "Swedish",
}


def get(market: str) -> Optional[Locale]:
    from ..shield.rules import norm_market

    return LOCALES.get(norm_market(market))


def _group(int_part: str, sep: str) -> str:
    out = []
    while len(int_part) > 3:
        out.insert(0, int_part[-3:])
        int_part = int_part[:-3]
    out.insert(0, int_part)
    return sep.join(out)


def format_number(amount, lc: Locale, decimals: Optional[int] = None) -> str:
    d = lc.decimals if decimals is None else decimals
    q = Decimal(str(amount)).quantize(Decimal(1) if d == 0 else Decimal("1." + "0" * d), rounding=ROUND_HALF_UP)
    neg = q < 0
    s = f"{abs(q):f}"
    ip, _, fp = s.partition(".")
    grouped = ip if (lc.market in ("ES", "PL") and len(ip) == 4) else _group(ip, lc.group)   # CLDR min grouping 2
    out = grouped + (lc.decimal + fp if d else "")
    return ("-" if neg else "") + out


# every currency a price may be given in: the markets' own plus USD
CURRENCIES: dict[str, tuple[str, int]] = {"EUR": ("€", 2), "USD": ("$", 2)}
for _lc in _L:
    CURRENCIES.setdefault(_lc.currency, (_lc.symbol, _lc.decimals))


def format_money(amount, market: str, *, currency: Optional[str] = None, decimals: Optional[int] = None) -> str:
    """``amount`` written the way ``market`` writes money. ``currency`` is the currency the
    amount is IN (default: the market's own). Nothing is converted: an EUR price shown in
    Romania stays an EUR price (``19,99 €``), it never becomes ``19,99 lei``."""
    lc = get(market)
    if lc is None:
        raise ValueError("unknown market")
    cur = (currency or lc.currency).upper()
    if cur not in CURRENCIES:
        raise ValueError("unknown currency")
    symbol, cur_decimals = (lc.symbol, lc.decimals) if cur == lc.currency else CURRENCIES[cur]
    num = format_number(amount, lc, cur_decimals if decimals is None else decimals)
    if lc.symbol_first:
        return symbol + (NBSP if lc.space else "") + num
    return num + NBSP + symbol


def summary(market: str) -> dict:
    lc = get(market)
    if lc is None:
        raise ValueError("unknown market")
    return {"market": lc.market, "name": lc.name, "language": lc.language,
            "language_name": LANGUAGE_NAMES.get(lc.language, lc.language), "currency": lc.currency,
            "example_price": format_money(1234.5, lc.market)}
