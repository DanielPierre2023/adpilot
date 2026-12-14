"""adpilot/legal_pages: /legal, /terms, /privacy, /cookies and /accessibility in five
languages. The pages must say the same thing in every language, show the draft note,
and take every fact from the code (company, plans and prices with VAT, processors,
cookies and storage keys), so they cannot drift."""
from __future__ import annotations

import pathlib
import re
from html import escape, unescape
from html.parser import HTMLParser

import pytest
from fastapi.testclient import TestClient

from adpilot import company, legal_pages, vat_rates
from adpilot import entitlements as ent
from adpilot.legal_mail import money

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANGS = ("en", "ro", "el", "fr", "de")
PAGES = tuple(legal_pages.PAGE_KEYS)
ORIGIN = "https://adpilot.daniel-dobos.workers.dev"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def _placeholders(v) -> list[str]:
    out: list[str] = []
    if isinstance(v, str):
        out += re.findall(r"\{(\w+)\}", v)
    elif isinstance(v, (list, tuple)):
        for i in v:
            out += _placeholders(i)
    elif isinstance(v, dict):
        for i in v.values():
            out += _placeholders(i)
    return sorted(out)


def _shape(blocks) -> list:
    return [("p" if isinstance(b, str) else (b[0], len(b[1]) if len(b) > 1 and isinstance(b[1], list) else None))
            for b in blocks]


def _text(html: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", html))


# --------------------------------------------------------------------------- #
# same content in every language
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lang", LANGS[1:])
def test_every_language_has_the_same_pages_sections_blocks_and_placeholders(lang):
    en, c = legal_pages.CONTENT["en"], legal_pages.CONTENT[lang]
    assert set(c) == set(en)
    assert set(c["ui"]) == set(en["ui"])
    for k, v in en["ui"].items():
        assert _placeholders(c["ui"][k]) == _placeholders(v), (lang, k)
    for page in legal_pages.PAGE_KEYS.values():
        e, t = en[page], c[page]
        assert set(t) == set(e), (lang, page)
        assert [s[0] for s in t["sections"]] == [s[0] for s in e["sections"]], (lang, page)
        for se, st in zip(e["sections"], t["sections"]):
            assert _shape(st[2]) == _shape(se[2]), (lang, page, se[0])
            assert _placeholders(st[2]) == _placeholders(se[2]), (lang, page, se[0])
            assert st[1].strip(), (lang, page, se[0])
        for k in ("intro", "meta"):
            assert _placeholders(t.get(k)) == _placeholders(e.get(k)), (lang, page, k)


@pytest.mark.parametrize("lang", LANGS[1:])
def test_translations_are_not_english_left_overs(lang):
    en, c = legal_pages.CONTENT["en"], legal_pages.CONTENT[lang]
    same = [k for k, v in en["ui"].items() if c["ui"][k] == v and re.search(r"[a-z]{4}", v)]
    # product, unit or proper names may stay identical; prose may not
    assert set(same) <= {"t_cookie", "q_premium", "q_standard", "q_4k", "th_cost", "th_brands", "p_video",
                         "p_image", "w_image", "d_minutes", "pack_credits", "th_credits"}, same
    for page in legal_pages.PAGE_KEYS.values():
        for se, st in zip(en[page]["sections"], c[page]["sections"]):
            if se[1] not in ("Contact",):
                assert st[1] != se[1] or len(se[1]) < 8, (lang, page, se[1])


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("path", PAGES)
def test_every_page_renders_with_draft_note_and_section_anchors(path, lang):
    html = legal_pages.render(path, lang, country="DE")
    assert 'class="ps-draft"' in html
    assert legal_pages.CONTENT[lang]["ui"]["draft"] in unescape(html)
    for sid, _h, _b in legal_pages.CONTENT[lang][legal_pages.PAGE_KEYS[path]]["sections"]:
        assert f'<section id="{sid}">' in html
    assert "{" not in _text(html), "unfilled placeholder"


def test_english_draft_note_wording():
    assert "pending legal review by counsel" in legal_pages.CONTENT["en"]["ui"]["draft"]


# --------------------------------------------------------------------------- #
# facts from the code
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("lang", LANGS)
def test_company_facts_on_legal_terms_and_privacy(lang):
    for path in ("/legal", "/terms", "/privacy"):
        t = _text(legal_pages.render(path, lang))
        assert company.NAME in t and company.REGISTRATION_NO in t
        assert company.EMAIL in t
        assert company.registered_office(lang) in t
    assert company.VAT_NO in _text(legal_pages.render("/terms", lang))


def test_registered_office_is_never_invented(monkeypatch):
    # published: the owner-provided address from company.py, not marked pending
    html = legal_pages.render("/legal", "en")
    assert company.REGISTERED_OFFICE and company.REGISTERED_OFFICE in _text(html)
    assert f'<span class="ps-pending">{company.LABELS["en"]["office_pending"]}</span>' not in html
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "1 Example Street, 1000 Nicosia, Cyprus")
    assert "1 Example Street, 1000 Nicosia, Cyprus" in _text(legal_pages.render("/terms", "en"))
    # unset: the localized "to be published" line in that one spot, nothing invented
    monkeypatch.setattr(company, "REGISTERED_OFFICE", None)
    html = legal_pages.render("/legal", "en")
    assert f'<span class="ps-pending">{company.registered_office("en")}</span>' in html


@pytest.mark.parametrize("country", ["DE", "FR", "CY", "FI"])
def test_plans_table_matches_entitlements_with_gross_prices(country):
    html = legal_pages.plans_table("en", country)
    t = _text(html)
    for key, p in ent.PLANS.items():
        if p.get("internal"):
            assert p["name"] not in t or key == "free"
            continue
        assert p["name"] in t
        if not p.get("custom") and p.get("price_net_eur"):
            net = int(round(p["price_net_eur"] * 100))
            assert money(net, "en", "eur") in t
            assert money(vat_rates.gross(net, country), "en", "eur") in t
    assert country in t


def test_plans_table_shows_allowances_from_the_code():
    t = _text(legal_pages.plans_table("en", "DE"))
    for p in ent.PLANS.values():
        if p.get("internal"):
            continue
        if p["publishes"] >= 0:
            assert f"{p['publishes']:,}" in t


def test_vat_rate_is_a_percent_not_a_fraction():
    t = _text(legal_pages.plans_table("en", "DE"))
    assert "incl. 19% VAT (DE)" in t and "1900" not in t
    t = _text(legal_pages.plans_table("de", "FI"))
    assert "25,5 %" in t


def test_packs_and_credit_weights_come_from_entitlements():
    t = _text(legal_pages.packs_table("en", "CY"))
    for a in ent.ADDONS.values():
        net = int(round(a["price_eur"] * 100))
        assert money(net, "en", "eur") in t
    w = _text(legal_pages.weights_table("en"))
    for kind in ("image", "video", "copy"):
        for v in ent.CREDIT_WEIGHTS.get(kind, {}).values():
            assert str(v) in w


def test_terms_page_follows_the_visitor_country(client):
    r = client.get("/terms?lang=en", headers={"X-Visitor-Country": "FR"})
    assert r.status_code == 200
    assert "incl. 20% VAT (FR)" in unescape(r.text)
    r = client.get("/terms?lang=en")
    assert f"({vat_rates.DEFAULT_COUNTRY})" in unescape(r.text)


def _code_files():
    for p in (ROOT / "adpilot").rglob("*.py"):
        if "legal_pages" not in p.parts:
            yield p.read_text(encoding="utf-8", errors="ignore")


def test_every_listed_processor_is_really_called_by_the_code():
    code = "\n".join(_code_files())
    for name, *_rest, marker in legal_pages.PROCESSORS:
        assert any(m in code for m in marker.split("|")), f"{name}: no {marker!r} in the code"


def test_no_unlisted_ai_provider_hosts_in_the_code():
    code = "\n".join(_code_files())
    listed = " ".join(m for *_x, m in legal_pages.PROCESSORS)
    for host in re.findall(r"https://(api\.[a-z0-9.-]+\.(?:com|ai|io))", code):
        if any(k in host for k in ("anthropic", "openai", "elevenlabs", "ideogram", "recraft", "resend",
                                   "stripe", "runway", "replicate", "stability", "mistral", "cohere")):
            assert host in listed or "runwayml" in host and "runwayml.com" in listed, host


_STORAGE_CALL = re.compile(r"\b(local|session)Storage\s*\.\s*(?:getItem|setItem|removeItem)\s*\(")
_IDENT = r"[A-Za-z_$][\w$]*"


def _first_arg(s: str, i: int) -> str:
    """The source text of the call's first argument, starting just after its "("."""
    depth, q, j = 0, "", i
    while j < len(s):
        ch = s[j]
        if q:
            if ch == "\\":
                j += 1
            elif ch == q:
                q = ""
        elif ch in "'\"`":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            break
        j += 1
    return s[i:j].strip()


def _storage_key(arg: str, consts: dict, where: str) -> str:
    """Resolve a storage key argument to the name the legal pages must list. Accepted forms:
    a string literal, a string constant, or ``CONST + ':' + <suffix>`` (one entry per user).
    Anything else (a function call, a lookup, a template) cannot be checked, so it fails."""
    m = re.fullmatch(r"'([^'\\]+)'|\"([^\"\\]+)\"", arg)
    if m:
        return m.group(1) or m.group(2)
    if re.fullmatch(_IDENT, arg):
        assert arg in consts, f"{where}: storage key {arg} is not a string constant"
        return consts[arg]
    m = re.fullmatch(rf"({_IDENT})\s*\+\s*(['\"]):\2\s*\+\s*.+", arg, re.S)
    if m:
        assert m.group(1) in consts, f"{where}: storage key prefix {m.group(1)} is not a string constant"
        return consts[m.group(1)]
    raise AssertionError(f"{where}: storage key {arg!r} is computed; use a literal, a constant "
                         "or CONST+':'+id so the privacy / cookie pages can list it")


def _front_end_files():
    for p in (ROOT / "adpilot").rglob("*"):
        if p.is_file() and p.suffix in (".js", ".html", ".py") and "legal_pages" not in p.parts \
                and "__pycache__" not in p.parts:
            yield p, p.read_text(encoding="utf-8", errors="ignore")


def test_storage_keys_match_the_front_end():
    found = {"local": set(), "session": set()}
    for p, s in _front_end_files():
        # keys passed through a string constant, e.g. var KEY = "x"; localStorage.getItem(KEY)
        consts = dict(re.findall(rf"\b(?:var|let|const)\s+({_IDENT})\s*=\s*['\"]([^'\"]+)['\"]\s*[;,\n]", s))
        for m in _STORAGE_CALL.finditer(s):
            line = s.count("\n", 0, m.start()) + 1
            found[m.group(1)].add(_storage_key(_first_arg(s, m.end()), consts, f"{p.name}:{line}"))
        # no other way in: no aliasing, indexing, key()/clear() enumeration
        bad = re.findall(r"(?:local|session)Storage\s*(?:\[|\.\s*(?:key|clear)\s*\(|\.\s*length\b)"
                         r"|=\s*(?:window\.)?(?:local|session)Storage\s*[;,)\n]"
                         r"|Object\.(?:keys|entries)\(\s*(?:window\.)?(?:local|session)Storage", s)
        assert not bad, f"{p.name}: storage accessed in a way this test cannot check: {bad}"
    assert found["local"] == set(legal_pages.LOCAL_KEYS)
    assert found["session"] == set(legal_pages.SESSION_KEYS)
    listed = {n for n, *_ in legal_pages.storage()}
    assert set(legal_pages.LOCAL_KEYS) | set(legal_pages.SESSION_KEYS) <= listed


@pytest.mark.parametrize("arg", ["dashStore(kind)", "KEYS[kind]", "`adpilot.${k}`", "'adpilot.'+kind",
                                 "PFX+':'+u", "UNKNOWN"])
def test_storage_key_checker_rejects_what_it_cannot_resolve(arg):
    with pytest.raises(AssertionError):
        _storage_key(arg, {"KNOWN": "adpilot.x"}, "x.js:1")


def test_storage_key_checker_accepts_the_documented_forms():
    consts = {"K": "adpilot.dash.stars"}
    assert _storage_key("'adpilot_brand'", consts, "x") == "adpilot_brand"
    assert _storage_key('"adpilot.theme"', consts, "x") == "adpilot.theme"
    assert _storage_key("K", consts, "x") == "adpilot.dash.stars"
    assert _storage_key("K+':'+u", consts, "x") == "adpilot.dash.stars"
    src = "localStorage.getItem(dashStore(kind))"
    assert _first_arg(src, _STORAGE_CALL.search(src).end()) == "dashStore(kind)"
    src = "localStorage.setItem(K+':'+u, JSON.stringify(v))"
    assert _first_arg(src, _STORAGE_CALL.search(src).end()) == "K+':'+u"


def test_dashboard_storage_key_never_uses_the_email():
    s = (ROOT / "adpilot" / "api" / "studio.html").read_text(encoding="utf-8")
    body = s[s.index("function dashUid()"):s.index("function dashToggleSet(")]
    assert "email" not in body
    assert "DASH_STARS_KEY+':'+u" in body and "DASH_PINS_KEY+':'+u" in body


def test_cookie_names_and_lifetimes_come_from_the_code():
    from adpilot import auth, consent

    t = _text(legal_pages.render("/cookies", "en"))
    assert auth.COOKIE_NAME in t and consent.COOKIE in t
    assert f"{round(auth._TOKEN_TTL / 86400)} days" in t
    assert f"{round(consent.COOKIE_TTL_S / 60)} minutes" in t


def test_cookie_page_lists_everything_also_on_privacy():
    for lang in LANGS:
        priv = _text(legal_pages.render("/privacy", lang))
        for name, *_ in legal_pages.storage():
            assert name in priv


def test_withdrawal_instructions_and_model_form_are_on_terms():
    from adpilot.legal_texts import model_form, withdrawal_instructions

    for lang in LANGS:
        html = legal_pages.render("/terms", lang)
        assert 'id="withdrawal-instructions"' in html and 'id="model-form"' in html
        t = _text(html)
        assert withdrawal_instructions(lang, url="x")["title"] in t
        assert model_form(lang)["title"] in t
        assert company.WITHDRAW_LABEL[lang] in t
        assert company.CONFIRM_WITHDRAWAL_LABEL[lang] in t


def test_privacy_keeps_the_meta_data_deletion_details():
    for lang in LANGS:
        t = _text(legal_pages.render("/privacy", lang))
        assert "/meta/data-deletion" in t and "/meta/data-deletion/status" in t
        for perm in ("pages_show_list", "pages_manage_posts", "instagram_content_publish"):
            assert perm in t


def test_overage_text_follows_the_billing_switch(monkeypatch):
    from adpilot import billing_overage

    monkeypatch.setattr(billing_overage, "offered", lambda: False)
    t = _text(legal_pages.render("/terms", "en"))
    assert "never charged automatically" in t
    monkeypatch.setattr(billing_overage, "offered", lambda: True)
    t = _text(legal_pages.render("/terms", "en"))
    assert f"€{billing_overage.CAP_MIN_EUR} and €{billing_overage.CAP_MAX_EUR}" in t
    assert "Overage is off by default" in t


def test_no_superlatives_or_competitor_claims():
    bad = re.compile(r"\b(best|leading|cheapest|number one|#1|better than|unlike other|world-class|fastest)\b", re.I)
    for page in legal_pages.PAGE_KEYS.values():
        assert not bad.search(_text(str(legal_pages.CONTENT["en"][page])))


def test_values_are_escaped(monkeypatch):
    monkeypatch.setattr(company, "REGISTERED_OFFICE", "<script>x</script>")
    html = legal_pages.render("/legal", "en")
    assert "<script>" not in html and "&lt;script&gt;" in html


# --------------------------------------------------------------------------- #
# served pages
# --------------------------------------------------------------------------- #
class _Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang, self.alts, self.robots = None, set(), None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "link" and a.get("rel") == "alternate":
            self.alts.add(a.get("hreflang"))
        elif tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content")


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("lang", LANGS)
def test_served_pages_are_indexable_localised_and_have_hreflang(client, path, lang):
    r = client.get(f"{path}?lang={lang}")
    assert r.status_code == 200
    h = _Head()
    h.feed(r.text)
    assert h.lang == lang
    assert h.robots is None or "noindex" not in h.robots
    assert set(LANGS) <= h.alts
    assert "ps-draft" in r.text
    assert re.search(r"<script(?![^>]*\bnonce=)(?![^>]*\bsrc=)[^>]*>", r.text) is None
    assert re.search(r"\son[a-z]+=", r.text) is None


def test_old_static_terms_and_privacy_files_are_gone():
    assert not (ROOT / "adpilot" / "api" / "terms.html").exists()
    assert not (ROOT / "adpilot" / "api" / "privacy.html").exists()


def test_tables_scroll_inside_a_wrapper_at_phone_width():
    css = (ROOT / "adpilot" / "api" / "static" / "public-site.css").read_text(encoding="utf-8")
    assert re.search(r"\.ps-tablewrap\s*\{[^}]*overflow-x:\s*auto", css)
    html = legal_pages.render("/terms", "en")
    assert html.count('<div class="ps-tablewrap" role="region" tabindex="0"') == html.count("<table")


@pytest.mark.parametrize("lang,phrase", [
    ("en", "share of the period's included credits you had used"),
    ("ro", "partea din creditele incluse în perioadă"),
    ("el", "το μέρος των μονάδων της περιόδου που είχατε ήδη χρησιμοποιήσει"),
    ("fr", "la part des crédits inclus de la période"),
    ("de", "den Anteil der im Zeitraum enthaltenen Credits"),
])
def test_terms_state_the_same_withdrawal_formula_as_the_code(lang, phrase):
    # adpilot/withdrawal.py: elapsed share of the period or the included credits used, whichever is larger
    assert phrase in _text(legal_pages.render("/terms", lang))


@pytest.mark.parametrize("path", ["/terms", "/privacy", "/cookies"])
def test_scrolling_tables_can_be_reached_with_the_keyboard(path):
    """WCAG 2.1.1 (axe scrollable-region-focusable): the sideways-scrolling wrapper is a
    labelled, focusable region."""
    html = legal_pages.render(path, "en")
    wraps = re.findall(r'<div class="ps-tablewrap"[^>]*>', html)
    assert wraps
    for w in wraps:
        assert 'role="region"' in w and 'tabindex="0"' in w and re.search(r'aria-label="[^"]+"', w)



@pytest.mark.parametrize("lang", LANGS)
def test_trial_paragraph_only_while_a_trial_is_offered(lang, monkeypatch):
    monkeypatch.setenv("STRIPE_TRIAL_DAYS", "0")
    t = _text(legal_pages.render("/terms", lang))
    from adpilot.payments import stripe_billing as sb

    assert sb._trial_days() == 0
    words = {"en": "tried free of charge", "ro": "încercate gratuit", "el": "δοκιμάσετε δωρεάν",
             "fr": "essayées gratuitement", "de": "kostenlos testen"}[lang]
    assert words not in t
    monkeypatch.setenv("STRIPE_TRIAL_DAYS", "14")
    assert words in _text(legal_pages.render("/terms", lang))


@pytest.mark.parametrize("lang", LANGS)
def test_custom_plan_limits_are_by_contract_in_the_terms(lang):
    """Enterprise limits are set by contract (pricing page), not copied from Agency Pro."""
    from adpilot import entitlements as ent
    from adpilot.payments import pricing_html

    custom = [p for p in ent.PLANS.values() if p.get("custom") and not p.get("internal")]
    assert custom
    html = legal_pages.plans_table(lang, "CY")
    for p in custom:
        row = re.search(r"<tr><th scope=\"row\">" + re.escape(p["name"]) + r"</th>(.*?)</tr>", html).group(1)
        assert row.count(pricing_html.t(lang, "by_contract")) == 5
        assert f"{p['credits']:,}".replace(",", " ") not in row and f"{p['credits']:,}" not in row


@pytest.mark.parametrize("lang", LANGS)
def test_privacy_covers_paid_ads_and_every_networks_scopes(lang):
    """GDPR Art. 13(1)(c): the Meta Ads connection (scopes, ad-account data, campaign
    figures, purposes) and each connected network's scopes, read from the code."""
    from adpilot import kb
    from adpilot.ads import accounts as ad_accounts

    html = legal_pages.render("/privacy", lang)
    assert 'id="ads"' in html and 'id="scopes"' in html
    ads = _text(html.split('id="ads"', 1)[1].split("</section>", 1)[0])
    assert ", ".join(ad_accounts.NETWORKS["meta"]["scopes"]) in ads
    table = html.split('id="scopes"', 1)[1].split("</section>", 1)[0]
    for r in kb.network_rows():
        assert escape(r["name"]) in table and all(escape(sc) in table for sc in r["scopes"])
    assert "Meta Ads" in table


@pytest.mark.parametrize("lang,wrong", [("en", "meant for businesses"), ("ro", "se adresează întreprinderilor"),
                                        ("el", "απευθύνεται σε επιχειρήσεις"), ("fr", "s'adresse aux entreprises"),
                                        ("de", "richtet sich an Unternehmen")])
def test_privacy_children_clause_does_not_exclude_consumers(lang, wrong):
    t = _text(legal_pages.render("/privacy", lang))
    assert wrong not in t and "18" in t
