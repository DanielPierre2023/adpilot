"""adpilot/vat_rates.py: EU-27 display rates, gross rounding and the visitor country."""
from __future__ import annotations

from decimal import Decimal

import pytest

from adpilot import vat_rates as vr

EU27 = {"AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "GR", "ES", "FI", "FR", "HR", "HU", "IE",
        "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"}


def test_table_covers_exactly_the_eu27():
    assert set(vr.STANDARD_RATES) == EU27 and len(vr.STANDARD_RATES) == 27


@pytest.mark.parametrize("cc,pct", [
    ("CY", "19"), ("DE", "19"), ("FI", "25.5"), ("EE", "24"), ("RO", "21"), ("SK", "23"),
    ("HU", "27"), ("LU", "17"), ("GR", "24"), ("FR", "20"), ("IE", "23"), ("MT", "18"),
])
def test_rates_from_the_commission_table(cc, pct):
    assert vr.rate(cc) == Decimal(pct)


def test_every_rate_is_within_the_directive_floor():
    # Directive 2006/112/EC Art. 97: the standard rate is at least 15 %
    assert all(Decimal("15") <= r <= Decimal("30") for r in vr.STANDARD_RATES.values())


def test_default_country_is_cyprus():
    assert vr.DEFAULT_COUNTRY == "CY"
    assert vr.rate() == Decimal("19")
    assert vr.gross(2900) == 3451                     # 29.00 * 1.19 = 34.51


@pytest.mark.parametrize("net,cc,expected", [
    (2900, "CY", 3451),        # 551 VAT exactly
    (7900, "DE", 9401),        # 1501 VAT exactly
    (2900, "FI", 3640),        # 739.5 -> 740 (half-up)
    (1, "FI", 1),              # 0.255 -> 0
    (2, "FI", 3),              # 0.51 -> 1
    (19900, "HU", 25273),      # 5373 VAT exactly
    (0, "SE", 0),
    (44900, "LU", 52533),      # 7633 VAT exactly
])
def test_gross_rounds_vat_half_up_to_the_cent(net, cc, expected):
    assert vr.gross(net, cc) == expected
    assert vr.gross(net, cc) - net == vr.vat(net, cc)


def test_negative_amounts_mirror_positive_ones():
    assert vr.gross(-2900, "FI") == -vr.gross(2900, "FI")


@pytest.mark.parametrize("value,expected", [
    ("DE", "DE"), ("de", "DE"), (" fr ", "FR"), ("GR", "GR"), ("EL", "GR"),
    ("US", "CY"), ("GB", "CY"), ("CH", "CY"), ("XX", "CY"), ("T1", "CY"), ("", "CY"), (None, "CY"),
    ("DEU", "CY"), ("D", "CY"), ("D\nE", "CY"), ("<script>", "CY"),
])
def test_normalize_accepts_only_eu_codes(value, expected):
    assert vr.normalize(value) == expected


def test_visitor_country_reads_the_worker_header():
    assert vr.visitor_country({"x-visitor-country": "AT"}) == "AT"
    assert vr.visitor_country({"X-Visitor-Country": "pl"}) == "PL"
    assert vr.visitor_country({}) == "CY"
    assert vr.visitor_country({"x-visitor-country": "US"}) == "CY"
    assert vr.visitor_country(None) == "CY"


def test_visitor_country_from_a_starlette_request():
    from starlette.requests import Request

    req = Request({"type": "http", "headers": [(b"x-visitor-country", b"IT")]})
    assert vr.visitor_country(req) == "IT"


def test_sources_are_recorded():
    doc = vr.__doc__ or ""
    assert "europa.eu/youreurope" in doc and vr.CHECKED in doc
    assert vr.UNVERIFIED_NATIONALLY <= set(vr.STANDARD_RATES)
