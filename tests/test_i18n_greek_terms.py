"""Greek uses one word per concept across the studio and its extensions.

The browser pass found "brand", "social" and "domain" left in English inside Greek
sentences, and the subscription called both "πρόγραμμα" and "πακέτο" (πακέτο is kept for
credit packs only), and the period's allowance "όριο" in the studio but "κατανομή" in Billing.
Technical names (API, MCP, token, network names) stay as they are.
"""
import re

import pytest

from tests.test_i18n_register import ROOT, _dump, pytestmark  # noqa: F401  (skip without node)

LATIN = re.compile(r"(?i)(?<![\w/.-])(brands?|social|domains?)(?![\w/.-])")
PLAN_AS_PACK = re.compile(r"πακέτ\w*\s+(?:σας\s+)?(?:Agency|Pro|Starter|Free|Δωρεάν|συνδρομ)|πακέτου σας|(?:στο|του|το) πακέτο σας")


@pytest.fixture(scope="module")
def greek():
    return _dump(ROOT)["el"]


def test_greek_strings_do_not_keep_english_product_words(greek):
    bad = [f"{e['src']} {k}: {e['v']}" for k, e in greek.items() if LATIN.search(re.sub(r"\{\w+\}", "", e["v"]))]
    assert not bad, "\n".join(bad)


def test_greek_calls_the_subscription_a_plan_not_a_pack(greek):
    bad = [f"{e['src']} {k}: {e['v']}" for k, e in greek.items() if PLAN_AS_PACK.search(e["v"])]
    assert not bad, "\n".join(bad)


def test_greek_names_the_period_allowance_one_way(greek):
    bad = [f"{e['src']} {k}: {e['v']}" for k, e in greek.items() if "κατανομ" in e["v"]]
    assert not bad, "\n".join(bad)
