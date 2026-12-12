"""The public landing page shows the approved plan catalog (server-rendered from
entitlements.py, escaped), the monthly/annual toggle script, and no stale claims."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

STATIC = Path(__file__).resolve().parent.parent / "adpilot" / "api" / "static"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def test_landing_pricing_rows_match_the_catalog(client):
    html = client.get("/").text
    assert "<!--PRICING_ROWS-->" not in html and "<!--PRICING_ADDONS-->" not in html
    plans = {p["plan"]: p for p in client.get("/plans").json()["plans"]}
    for key in ("creator", "business", "agency", "agency_pro"):
        p = plans[key]
        m, y = int(p["price_net_eur"]), int(p["price_annual_month_eur"])
        assert f'data-month="€{m}" data-year="€{y}"' in html, key
        assert f'<td class="pn">{p["name"]}</td>' in html
    assert '<td class="pn">Free</td>' in html and "10 one-time" in html
    # Free credits are one-time, Free publishes renew monthly (regression: "3 one-time")
    assert "<td class=\"n\">3</td>" in html and "3 one-time" not in html
    # Enterprise: no SSO claim (not implemented), a contact CTA instead
    text = re.sub(r"data:[^\"']+", "", html)                      # inline images may contain any letters
    assert not re.search(r"\bSSO\b", text)
    assert 'href="mailto:contact@add-individual-solutions.com?subject=AdPilot%20Enterprise">Contact us</a>' in html
    assert '<td class="pn">Enterprise</td>' in html and "Owner" not in re.findall(r'class="pn">([^<]+)<', html)
    assert "100 for €15" in html and "2,000 for €299" in html
    assert "exclude VAT" in html
    # the ops track stamps a per-response CSP nonce on every script tag
    assert re.search(r'<script (?:nonce="[^"]+" )?src="/static/landing-pricing.js" defer></script>', html)
    # stale claims are gone
    assert "One credit is one campaign" not in html and "3 campaigns" not in html


def test_landing_pricing_values_are_escaped(monkeypatch):
    from adpilot import billing
    from adpilot.payments import pricing_html

    evil = [{"plan": "x", "name": "<script>alert(1)</script>", "purchasable": True, "price_net_eur": 1,
             "price_annual_month_eur": 1, "credits": 1, "publishes": 1, "brands": 1, "seats": 1, "video": False}]
    monkeypatch.setattr(billing, "plans", lambda: evil)
    out = pricing_html.rows()
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_landing_pricing_render_never_raises(monkeypatch):
    from adpilot import billing
    from adpilot.payments import pricing_html

    monkeypatch.setattr(billing, "plans", lambda: 1 / 0)
    assert pricing_html.render("a<!--PRICING_ROWS-->b<!--PRICING_ADDONS-->c") == "abc"


def test_landing_pricing_script_is_served_and_parses(client, tmp_path):
    r = client.get("/static/landing-pricing.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")
    src = (STATIC / "landing-pricing.js").read_text(encoding="utf-8")
    assert "innerHTML" not in src and "eval(" not in src
    if shutil.which("node"):
        out = subprocess.run(["node", "--check", str(STATIC / "landing-pricing.js")], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
