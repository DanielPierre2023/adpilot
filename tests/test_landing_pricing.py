"""Landing page pricing (adpilot/payments/pricing_html.py + /static/landing-pricing.js).

Every amount comes from the catalog (stripe_billing.catalog_items) and the VAT helper
(vat_rates.gross); consumers see VAT-inclusive prices for their country, businesses can
switch to net; the monthly/annual switch shows the annual total "billed once a year".
The browser script must reproduce the server render exactly for every control state.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adpilot import vat_rates
from adpilot.payments import pricing_html as ph
from adpilot.payments import stripe_billing as sb

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "adpilot" / "api" / "static" / "landing-pricing.js"
HARNESS = Path(__file__).resolve().parent / "landing_pricing_harness.js"
NODE = shutil.which("node")
PAID = ("creator", "business", "agency", "agency_pro")


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


class _Section(HTMLParser):
    """Collects what the pricing script reads and writes from a rendered section."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.app, self.boxes, self.addons, self.options = {}, [], [], []
        self.status = ""
        self._plan = None
        self._cap = None          # (target dict, key) the next text goes to

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if a.get("id") == "pricing-app":
            self.app = {k: v for k, v in a.items() if k.startswith("data-")}
        if tag == "article" and "pc" in cls:
            self._plan = a.get("data-plan")
        if "pc-price" in cls:
            self.boxes.append({"plan": self._plan, "m": int(a["data-m"]), "y": int(a["data-y"]),
                               "ym": int(a["data-ym"]), "amt": "", "tax": "", "sub": ""})
        for k in ("amt", "tax", "sub"):
            if f"pc-{k}" in cls:
                self._cap = (self.boxes[-1], k)
        if "ad-price" in cls:
            self.addons.append({"net": int(a["data-net"]), "text": ""})
            self._cap = (self.addons[-1], "text")
        if tag == "option":
            self.options.append({"value": a["value"], "bp": int(a["data-bp"]), "rate": a["data-rate"],
                                 "name": a["data-name"], "selected": "selected" in a})
        if a.get("id") == "pr-status":
            self._cap = (self, "status")

    def handle_endtag(self, tag):
        if tag in ("span", "p"):
            self._cap = None

    def handle_data(self, data):
        if self._cap:
            tgt, k = self._cap
            if isinstance(tgt, dict):
                tgt[k] += data
            else:
                setattr(tgt, k, getattr(tgt, k) + data)


def _parse(html: str) -> _Section:
    p = _Section()
    p.feed(html)
    return p


def _items():
    return sb.catalog_items()


# ---------------------------------------------------------------- server render ---- #
@pytest.mark.parametrize("lang", ph.LANGS)
@pytest.mark.parametrize("country", ["CY", "DE", "FR", "HU", "LU", "FI"])
def test_card_prices_are_the_catalog_price_plus_the_country_vat(lang, country):
    items = _items()
    for interval in ph.INTERVALS:
        for tax in ph.TAX_MODES:
            s = _parse(ph.section(lang, country, tax, interval))
            by_plan = {b["plan"]: b for b in s.boxes}
            assert set(by_plan) == {"free", *PAID}
            assert by_plan["free"]["amt"] == ph.money(0, lang)
            for key in PAID:
                b = by_plan[key]
                month = items[sb.plan_item(key, "month")]["amount"]
                year = items[sb.plan_item(key, "year")]["amount"]
                assert (b["m"], b["y"], b["ym"]) == (month, year, year // 12), key
                net = year // 12 if interval == "year" else month
                want = net if tax == "excl" else vat_rates.gross(net, country)
                assert b["amt"] == ph.money(want, lang), (lang, country, interval, tax, key)
                if interval == "year":
                    total = year if tax == "excl" else vat_rates.gross(year, country)
                    assert ph.money(total, lang) in b["sub"], (key, b["sub"])
            # the status line names the rate and the country, or says prices are net
            if tax == "incl":
                assert ph.rate_label(vat_rates.rate(country), lang) in s.status
                assert ph.country_name(country, lang) in s.status
            assert ph.t(lang, "checkout") in s.status


def test_concrete_prices_cyprus_and_germany():
    """Pinned numbers so a catalog change is a visible, reviewed diff."""
    s = _parse(ph.section("en", "CY", "incl", "month"))
    assert {b["plan"]: b["amt"] for b in s.boxes} == {
        "free": "€0", "creator": "€34.51", "business": "€94.01", "agency": "€236.81", "agency_pro": "€534.31"}
    s = _parse(ph.section("de", "DE", "excl", "year"))
    amt = {b["plan"]: b["amt"] for b in s.boxes}
    assert amt["creator"] == "24 €" and amt["agency_pro"] == "375 €"
    assert "288 €" in [b for b in s.boxes if b["plan"] == "creator"][0]["sub"]


def test_annual_saving_is_computed_not_written():
    cat = ph.catalog()
    best = max(1 - p["net_year"] / (12 * p["net_month"]) for p in cat["plans"] if p.get("net_month"))
    assert cat["save_pct"] == int(best * 100) > 0
    assert ph.t("en", "save", pct=cat["save_pct"]) in ph.section("en", "CY", "incl", "month")


@pytest.mark.parametrize("lang", ph.LANGS)
def test_addons_match_the_catalog_and_say_one_time_or_recurring(lang):
    items = _items()
    html = ph.section(lang, "IE", "incl", "month")
    s = _parse(html)
    cat = ph.catalog()
    assert len(s.addons) == len(cat["addons"]) > 0
    for a, row in zip(cat["addons"], s.addons):
        item = items[sb.addon_item(a["addon"])]
        assert row["net"] == item["amount"]
        assert row["text"] == ph.money(vat_rates.gross(item["amount"], "IE"), lang)
        assert a["recurring"] == bool(item.get("recurring"))
    kinds = re.findall(r'<span class="ad-kind">([^<]*)</span>', html)
    assert kinds == [ph._e(ph.t(lang, "recurring" if a["recurring"] else "one_time")) for a in cat["addons"]]
    assert any(a["recurring"] for a in cat["addons"]) and not all(a["recurring"] for a in cat["addons"])
    assert ph.t(lang, "addons_note") in html            # extra brand/seat need a paid plan


def test_country_selector_lists_the_eu27_with_their_rates():
    s = _parse(ph.section("fr", "AT", "incl", "month"))
    assert {o["value"] for o in s.options} == set(vat_rates.EU_COUNTRIES) and len(s.options) == 27
    for o in s.options:
        assert o["bp"] == int(vat_rates.rate(o["value"]) * 100)
    assert [o["value"] for o in s.options if o["selected"]] == ["AT"]


def test_trial_terms_follow_the_billing_code(monkeypatch):
    html = ph.section("en", "CY", "incl", "month")
    days = sb._trial_days()
    assert days > 0
    for key in sb.TRIAL_PLANS:
        assert re.search(rf'data-plan="{key}".{{0,300}}class="pc-badge">{days}-day free trial', html), key
    assert html.count('class="pc-badge"') == len(sb.TRIAL_PLANS)
    monkeypatch.setenv("STRIPE_TRIAL_DAYS", "0")
    html = ph.section("en", "CY", "incl", "month")
    assert 'class="pc-badge"' not in html and "free trial" not in html.lower()


def test_enterprise_is_contact_only_and_there_is_no_sso_claim():
    html = ph.section("en", "CY", "incl", "month")
    assert 'href="mailto:contact@add-individual-solutions.com?subject=AdPilot%20Enterprise"' in html
    assert 'data-plan="enterprise"' in html and "pc-ent" in html
    assert not re.search(r"\bSSO\b", html)


def test_free_plan_terms_come_from_the_catalog():
    from adpilot import entitlements

    free = entitlements.PLANS["free"]
    s = _parse(ph.section("en", "CY", "incl", "month"))
    html = ph.section("en", "CY", "incl", "month")
    assert f"<dt>Credits (one-time)</dt><dd>{free['credits']}</dd>" in html
    assert f"<dt>Publishes per month</dt><dd>{free['publishes']}</dd>" in html
    assert [b for b in s.boxes if b["plan"] == "free"][0]["sub"] == ph.t("en", "free_price_note")


def test_weights_table_uses_the_credit_weights():
    from adpilot import entitlements as ent

    html = ph.weights_table("en")
    for k, v in ent.CREDIT_WEIGHTS["video"].items():
        assert f"<td>{v}</td>" in html, k
    assert f"started {ent.VIDEO_BLOCK_SECONDS}-second block" in html
    assert ph.video_bounds() == (1, 60)
    assert '<th scope="col">' in html and '<th scope="row">' in html


def test_compare_table_has_headers_and_is_scrollable_region():
    html = ph.compare_table("de")
    assert 'role="region"' in html and 'tabindex="0"' in html
    assert html.count('<th scope="col">') == 7          # feature + 6 plans
    assert '<th scope="row">' in html


def test_section_values_are_escaped(monkeypatch):
    from adpilot import billing

    real = billing.plans()
    evil = [dict(p) for p in real]
    evil[1]["name"] = "<script>alert(1)</script>"
    monkeypatch.setattr(billing, "plans", lambda: evil)
    html = ph.section("en", "CY", "incl", "month")
    assert "<script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_section_never_raises(monkeypatch):
    from adpilot import billing

    monkeypatch.setattr(billing, "plans", lambda: 1 / 0)
    assert ph.section("en", "CY", "incl", "month") == ""


def test_bad_inputs_fall_back_safely():
    s = _parse(ph.section("xx", "ZZ", "weird", "decade"))
    assert [o["value"] for o in s.options if o["selected"]] == [vat_rates.DEFAULT_COUNTRY]
    assert {b["plan"]: b["amt"] for b in s.boxes}["creator"] == ph.money(vat_rates.gross(2900, "CY"), "en")


def test_formatting_per_language():
    assert ph.money(3451, "en") == "€34.51" and ph.money(2900, "en") == "€29"
    assert ph.money(3451, "de") == "34,51 €" and ph.money(450000, "fr") == "4 500 €"
    assert ph.fmt_int(12000, "el") == "12.000" and ph.fmt_int(1400, "en") == "1,400"
    assert ph.money(-150, "ro") == "-1,50 €"


def test_offers_are_net_eur_from_the_catalog():
    items = _items()
    offers = {o["name"]: o for o in ph.offers()}
    assert offers["Creator"]["price"] == f"{items[sb.plan_item('creator', 'month')]['amount'] / 100:.2f}"
    assert all(o["priceCurrency"] == "EUR" for o in offers.values())
    assert all(o["priceSpecification"]["valueAddedTaxIncluded"] is False for o in offers.values())
    assert "Enterprise" not in offers


# ---------------------------------------------------------------- the page ---- #
def test_page_prices_follow_query_and_visitor_country(client):
    html = client.get("/?lang=en", headers={"X-Visitor-Country": "SE"}).text
    s = _parse(html)
    creator = [b for b in s.boxes if b["plan"] == "creator"][0]
    assert creator["amt"] == ph.money(vat_rates.gross(2900, "SE"), "en")
    # no-JS form parameters: country, business toggle, billing period
    html = client.get("/?lang=en&country=AT&tax=excl&billing=year").text
    s = _parse(html)
    creator = [b for b in s.boxes if b["plan"] == "creator"][0]
    assert creator["amt"] == "€24" and "€288" in creator["sub"]
    assert [o["value"] for o in s.options if o["selected"]] == ["AT"]
    # a country outside the EU-27 falls back to the visitor country / Cyprus
    s = _parse(client.get("/?lang=en&country=US").text)
    assert [o["value"] for o in s.options if o["selected"]] == ["CY"]


def test_landing_pricing_script_is_served_and_parses(client):
    r = client.get("/static/landing-pricing.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")
    src = re.sub(r"//[^\n]*", "", SCRIPT.read_text(encoding="utf-8"))     # code, not comments
    assert "innerHTML" not in src and "eval(" not in src and "new Function" not in src
    if NODE:
        out = subprocess.run([NODE, "--check", str(SCRIPT)], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr


# ---------------------------------------------------------------- the browser script ---- #
def _case(lang, start, then):
    s = _parse(ph.section(lang, *start))
    return {"app": s.app, "country": start[0], "tax": start[1], "interval": start[2],
            "boxes": [{k: b[k] for k in ("plan", "m", "y", "ym", "sub")} for b in s.boxes],
            "addons": [a["net"] for a in s.addons], "options": s.options,
            "then": {"country": then[0], "tax": then[1], "interval": then[2]}}


def _run_node(payload):
    out = subprocess.run([NODE, str(HARNESS)], input=json.dumps(payload), capture_output=True,
                         text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("lang", ph.LANGS)
def test_toggles_reproduce_the_server_render_for_every_state(lang):
    """Load the page in one state, switch the controls, and the script must show exactly
    what the server renders for the new state: amounts, VAT labels, annual totals,
    add-on prices and the aria-live status line."""
    states = [(c, tax, iv) for c in sorted(vat_rates.EU_COUNTRIES) for tax in ph.TAX_MODES for iv in ph.INTERVALS]
    cases = [_case(lang, ("CY", "incl", "month"), st) for st in states]
    res = _run_node({"script": str(SCRIPT), "cases": cases})["cases"]
    for st, got in zip(states, res):
        want = _parse(ph.section(lang, *st))
        assert got["amt"] == [b["amt"] for b in want.boxes], (lang, st)
        assert got["tax"] == [b["tax"] for b in want.boxes], (lang, st)
        assert got["sub"] == [b["sub"] for b in want.boxes], (lang, st)
        assert got["addons"] == [a["text"] for a in want.addons], (lang, st)
        assert got["status"] == want.status, (lang, st)
        assert got["js_class"] and got["submit_prevented"]


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_js_money_and_vat_match_python_for_all_countries_plans_and_languages():
    nets = sorted({p[k] for p in ph.catalog()["plans"] for k in ("net_month", "net_year", "net_year_month")}
                  | {a["net"] for a in ph.catalog()["addons"]} | {1, 5, 99, 101, 12345})
    triples = [(n, int(vat_rates.rate(c) * 100), lang, c) for n in nets for c in sorted(vat_rates.EU_COUNTRIES)
               for lang in ph.LANGS]
    res = _run_node({"script": str(SCRIPT), "cases": [], "money": [t[:3] for t in triples]})
    for (n, _bp, lang, c), got, net in zip(triples, res["money"], res["net"]):
        assert got == ph.money(vat_rates.gross(n, c), lang), (n, c, lang)
        assert net == ph.money(n, lang)
