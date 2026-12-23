"""The Dec 2026 plan recalibration: credit weights and per-plan limits for the cartoon
style, static ad remix, video ad clone, own-ad restyle, brand mascots and generated
presenters live in ONE table (entitlements) and reach every surface from it: the
public /plans catalogue, the landing comparison and credit-weight tables in five
languages, the studio Billing plan cards (five languages, plural forms), Help's plan
block, and the Stripe product description + metadata the bootstrap script maintains."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "ro", "el", "fr", "de")


# --------------------------------------------------------------------------- #
# entitlements: weights, features, gates
# --------------------------------------------------------------------------- #
def test_new_credit_weights_match_the_approved_table():
    from adpilot import entitlements as e

    assert e.credits_for("image", 1, quality="cartoon") == 2
    assert e.credits_for("image", 1, quality="remix") == 3
    assert e.credits_for("cast", 1, quality="mascot") == 11
    assert e.credits_for("cast", 1, quality="presenter") == 12
    assert e.credits_for("video", 1, quality="clone") == 55
    assert e.credits_for("video", 1, quality="clone_hd") == 80
    assert e.credits_for("video", 1, quality="clone_hd", duration_s=30) == 160
    assert e.credits_for("video", 1, quality="restyle") == 65
    assert e.credits_for("video", 1, quality="restyle_hd") == 130
    # a presenter spot is "standard", premium presenter "premium" (Dec 2026 margin review: 59)
    assert e.credits_for("video", 1) == 59 and e.credits_for("video", 1, quality="premium") == 130


def test_every_weight_is_at_least_twice_the_house_cost_floor():
    """Price >= 2x house cost at the floor (Agency Pro annual fully used, 0.114 EUR/credit):
    a credit must never buy an item whose house cost is above 0.057 EUR per credit."""
    from adpilot import entitlements as e

    ap = e.PLANS["agency_pro"]
    assert ap["price_annual_month_eur"] == 399.0 and ap["credits"] == 3500      # the Dec 2026 decision
    floor_eur_per_credit = ap["price_annual_month_eur"] / ap["credits"]          # Agency Pro annual, fully used
    max_cost_per_credit = floor_eur_per_credit / 2
    # verified house costs (USD, Dec 2026 list prices) at 0.92 USD->EUR
    usd = {("image", "cartoon"): 0.075, ("image", "remix"): 0.115, ("cast", "mascot"): 0.20,
           ("cast", "presenter"): 0.58, ("video", "clone"): 2.20, ("video", "clone_hd"): 3.70,
           ("video", "restyle"): 3.0, ("video", "restyle_hd"): 6.0}
    for (kind, q), cost in usd.items():
        credits = e.CREDIT_WEIGHTS[kind][q]
        assert cost * 0.92 / credits <= max_cost_per_credit, (kind, q)


def test_plan_feature_matrix_is_the_approved_one():
    from adpilot import entitlements as e

    f = {k: p["features"] for k, p in e.PLANS.items()}
    assert set(e.PLAN_FEATURES) == set(e.PLANS)
    for k, v in f.items():
        assert set(v) == set(e.FEATURE_KEYS), k
    assert f["free"] == {"cartoon": True, "cartoon_trial": 2, "mascots": 0, "remix": False, "clone": False,
                         "restyle": False, "presenters": 0, "premium_presenter": False, "twins": 0,
                         "agent_credits": 3, "agent_maxim": False, "agent_daily": False}
    assert [f[k]["agent_credits"] for k in ("creator", "business", "agency", "agency_pro")] == [3, 9, 27, 81]
    assert not f["creator"]["agent_maxim"] and f["business"]["agent_maxim"]
    assert not f["creator"]["agent_daily"] and f["business"]["agent_daily"] and f["owner"]["agent_daily"]
    assert f["creator"]["mascots"] == 1 and f["creator"]["presenters"] == 1 and f["creator"]["remix"]
    assert f["creator"]["twins"] == 1 and f["business"]["twins"] == 3 and f["agency"]["twins"] == 10
    assert f["agency_pro"]["twins"] == -1 and f["enterprise"]["twins"] == -1 and f["owner"]["twins"] == -1
    assert not f["creator"]["clone"] and not f["creator"]["restyle"] and not f["creator"]["premium_presenter"]
    assert f["business"]["mascots"] == 3 and f["business"]["presenters"] == 3
    assert f["business"]["clone"] and f["business"]["restyle"] and f["business"]["premium_presenter"]
    assert f["agency"]["mascots"] == -1 and f["agency"]["presenters"] == 10
    assert f["agency_pro"]["mascots"] == -1 and f["agency_pro"]["presenters"] == -1
    assert f["enterprise"] == f["agency_pro"]
    assert f["owner"] == {**f["agency_pro"], "agent_credits": -1}            # the house workspace: unlimited Agent
    assert e.feature("starter", "presenters") == 1                 # aliases resolve
    with pytest.raises(ValueError):
        e.feature("creator", "nonsense")


def test_feature_gates_and_cast_limits(monkeypatch, tmp_path):
    from tests.test_entitlements import _fresh

    accounts, e = _fresh(monkeypatch, tmp_path)
    accounts.get_or_create("acme")                                 # free
    with pytest.raises(e.NotEntitled) as ei:
        e.require_feature("acme", "clone")
    assert ei.value.status_code == 402 and ei.value.code == "not_in_plan"
    assert "Free" in ei.value.detail and "upgrade" in ei.value.detail
    with pytest.raises(e.NotEntitled):
        e.require_feature("acme", "presenters")                    # 0 per brand on Free
    assert e.require_feature("acme", "cartoon")["name"] == "Free"
    assert e.cast_limit("acme", "presenters") == 0
    accounts.set_plan("acme", "business")
    assert e.require_feature("acme", "clone")["name"] == "Business"
    assert e.cast_limit("acme", "presenters") == 3 and e.cast_limit("acme", "mascots") == 3
    accounts.set_plan("acme", "agency_pro")
    assert e.cast_limit("acme", "presenters") == -1
    assert e.snapshot("acme")["limits"]["features"] == e.PLAN_FEATURES["agency_pro"]
    with pytest.raises(ValueError):
        e.cast_limit("acme", "cartoon")


def test_public_catalogue_carries_the_features():
    from adpilot import billing, entitlements as e

    rows = {p["plan"]: p for p in billing.plans()}
    assert rows["creator"]["features"] == e.PLAN_FEATURES["creator"]
    assert "owner" not in rows
    cat = {p["plan"]: p for p in e.catalog()}
    assert cat["business"]["features"]["presenters"] == 3


# --------------------------------------------------------------------------- #
# landing page tables, five languages
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lang", LANGS)
def test_compare_table_shows_the_new_rows_in_every_language(lang):
    from adpilot.payments import pricing_html as ph

    html = ph.compare_table(lang)
    rows = {m.group(1): m.group(2) for m in re.finditer(r'<tr><th scope="row">(.*?)</th>(.*?)</tr>', html)}
    e = ph._e
    for key in ("cmp_cartoon", "cmp_mascots", "cmp_remix", "cmp_clone", "cmp_restyle", "cmp_presenters",
                "cmp_premium_presenter"):
        assert e(ph.t(lang, key)) in rows, key
    cells = lambda k: [c for c in re.findall(r"<td>(.*?)</td>", rows[e(ph.t(lang, k))])]  # noqa: E731
    yes, no = ph.t(lang, "yes"), ph.t(lang, "no")
    # columns: free, creator, business, agency, agency_pro, enterprise
    assert cells("cmp_cartoon") == [e(ph.t(lang, "cmp_cartoon_trial", n="2")), yes, yes, yes, yes, yes]
    assert cells("cmp_presenters") == [no, e(ph.t(lang, "per_brand", n="1")), e(ph.t(lang, "per_brand", n="3")),
                                       e(ph.t(lang, "per_brand", n="10")), e(ph.t(lang, "unlimited")),
                                       ph.t(lang, "by_contract")]
    assert cells("cmp_mascots")[3:5] == [e(ph.t(lang, "unlimited"))] * 2 and cells("cmp_mascots")[0] == no
    # the landing never claims "unlimited" (consumer law: an uncapped count is fair use)
    assert not re.search(r"unlimited|illimit|unbegrenzt|nelimitat|απεριόριστ", html, re.I)
    assert cells("cmp_clone") == [no, no, yes, yes, yes, yes]
    assert cells("cmp_restyle") == cells("cmp_clone")
    assert cells("cmp_remix") == [no, yes, yes, yes, yes, yes]
    assert cells("cmp_premium_presenter") == [no, no, yes, yes, yes, yes]


@pytest.mark.parametrize("lang", LANGS)
def test_weights_table_lists_the_new_items(lang):
    from adpilot import entitlements as e
    from adpilot.payments import pricing_html as ph

    html = ph.weights_table(lang)
    rows = dict(re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td></tr>', html))
    for kind, prefix in (("image", "w_img_"), ("video", "w_vid_"), ("cast", "w_cast_")):
        for q, w in e.CREDIT_WEIGHTS[kind].items():
            assert rows[ph._e(ph.t(lang, prefix + q))] == str(w), (kind, q)
    assert ph._e(ph.t(lang, "w_presenter_note")) in html


def test_landing_strings_are_complete_in_every_language():
    from adpilot.payments import pricing_html as ph

    for lang in LANGS:
        assert set(ph.PT[lang]) == set(ph.PT["en"]), lang
        for k, v in ph.PT["en"].items():
            assert sorted(re.findall(r"\{\w+\}", v)) == sorted(re.findall(r"\{\w+\}", ph.PT[lang][k])), (lang, k)


def test_help_plan_block_carries_the_new_rows():
    from adpilot import help_center

    html = help_center.plans_block("de", {})
    assert "Generierte Presenter" in html and "Cartoon-Stil" in html and 'id="kb-cmp-h"' in html


# --------------------------------------------------------------------------- #
# studio Billing cards
# --------------------------------------------------------------------------- #
def test_billing_cards_list_the_features_with_plural_forms(tmp_path, monkeypatch):
    from tests.test_billing_studio_ext import _run, catalog as _catalog

    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    cat = _catalog.__wrapped__(monkeypatch, tmp_path)
    res = _run(tmp_path, cat)
    texts = res["texts"]
    assert "2 cartoon stills to try (watermarked)" in texts
    assert "1 mascot per brand" in texts and "1 presenter per brand" in texts
    assert "3 mascots per brand" in texts and "3 presenters per brand · Premium presenter tier" in texts
    assert "Mascots: no fixed limit (fair use)" in texts and "10 presenters per brand · Premium presenter tier" in texts
    assert "Presenters: no fixed limit (fair use) · Premium presenter tier" in texts
    assert "Static ad remix" in texts and "Static ad remix · Video ad clone · Own-ad restyle" in texts


def test_billing_feature_strings_exist_in_all_five_languages():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    from tests.test_i18n_register import _dump

    tables = _dump(ROOT)
    keys = [k for k in tables["en"] if k.startswith("bill.feat.")]
    assert len(keys) >= 14
    for L in LANGS:
        for k in keys:
            v = str((tables[L].get(k) or {}).get("v") or "")
            assert v.strip(), (L, k)
            assert sorted(re.findall(r"\{\w+\}", v)) == sorted(re.findall(r"\{\w+\}", tables["en"][k]["v"])), (L, k)


# --------------------------------------------------------------------------- #
# Stripe: product description + metadata follow the catalogue
# --------------------------------------------------------------------------- #
def test_stripe_product_description_and_metadata_follow_the_catalogue():
    from adpilot.payments import stripe_billing as sb

    items = sb.catalog_items()
    biz = items[sb.plan_item("business", "month")]
    d = sb.product_description(biz)
    assert d.startswith("500 credits and 120 publishes per month; 3 brands, 3 seats.")
    for s in ("Video", "own API keys", "cartoon style", "static ad remix", "video ad clone", "own-ad restyle",
              "3 mascots per brand", "3 presenters per brand, premium tier", "paid ads on meta, google, tiktok, linkedin"):
        assert s in d, s
    assert len(d) <= 400
    pro = sb.product_description(items[sb.plan_item("agency_pro", "year")])
    assert "presenters without a fixed limit (fair use) per brand" in pro and "paid ads on all networks" in pro
    cre = sb.product_description(items[sb.plan_item("creator", "month")])
    assert "1 brand, 1 seat" in cre and "1 mascot per brand" in cre and "video ad clone" not in cre
    md = sb.product_metadata(biz)
    assert md["adpilot_plan"] == "business" and md["adpilot_presenters"] == "3" and md["adpilot_clone"] == "1"
    assert all(isinstance(v, str) and len(k) <= 40 for k, v in md.items())
    pack = items[sb.addon_item("credits_500")]
    assert sb.product_description(pack).startswith("500 AdPilot credits, one-time")
    assert sb.product_metadata(pack) == {"adpilot_grants": "credits", "adpilot_qty": "500"}


def test_bootstrap_creates_products_with_the_description_and_updates_drift(monkeypatch):
    from tests.test_stripe_bootstrap import Fake, _load
    from adpilot.payments import stripe_billing as sb

    mod = _load()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_123")
    fake = Fake()
    updates = []

    def p_update(pid, params=None, options=None):
        fake.products[pid].update(params)
        updates.append((pid, params))
        return fake.products[pid]

    fake.v1.products = SimpleNamespace(retrieve=fake.v1.products.retrieve, create=fake.v1.products.create,
                                       update=p_update)
    mod.run([], client=fake)
    biz = fake.products["adpilot_plan_business"]
    spec = sb.catalog_items()[sb.plan_item("business", "month")]
    assert biz["description"] == sb.product_description(spec)
    assert biz["metadata"]["adpilot_presenters"] == "3" and biz["metadata"]["adpilot_product"] == "adpilot_plan_business"
    assert updates == []
    # a stale description (an older catalogue level) is brought up to date on the next run
    biz["description"] = "old text"
    fake.products["adpilot_addon_credits_100"]["metadata"] = {"adpilot_product": "adpilot_addon_credits_100"}
    mod.run([], client=fake)
    assert sorted(u[0] for u in updates) == ["adpilot_addon_credits_100", "adpilot_plan_business"]
    assert fake.products["adpilot_plan_business"]["description"] == sb.product_description(spec)
    # dry run never writes
    biz["description"] = "old text"
    mod.run(["--dry-run"], client=fake)
    assert len(updates) == 2 and fake.products["adpilot_plan_business"]["description"] == "old text"
