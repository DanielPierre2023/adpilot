"""Brand Intelligence — site mapping into wired targets (Phase 3)."""
from __future__ import annotations

from bs4 import BeautifulSoup

from adpilot.brand import intelligence as I
from adpilot.models import BrandProfile


def _brand():
    return BrandProfile(
        slug="tt", name="Transilvania Times", url="https://transilvaniatimes.com",
        languages=["ro", "en"], tone=["trusted", "local", "warm"],
        audience="Transylvanians who want local news",
        value_props=["Daily edition", "Independent", "Free"],
    )


HOME = """<html><body><nav>
<a href="/newsletter">Buletin informativ</a>
<a href="/doneaza">Doneaza</a>
<a href="/abonament">Abonament premium</a>
<a href="/contact">Contact</a>
<a href="/privacy">Confidentialitate</a>
<a href="/login">Autentificare</a>
<a href="/despre">Despre noi</a>
</nav></body></html>"""


class _Resp:
    def __init__(self, text, url, ok=True):
        self.text, self.url, self.ok = text, url, ok

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("bad")


def test_discover_sections_skips_policy_and_account():
    soup = BeautifulSoup(HOME, "html.parser")
    secs = I.discover_sections(soup, "https://transilvaniatimes.com")
    labels = {s["label"] for s in secs}
    assert "Buletin informativ" in labels and "Doneaza" in labels
    # policy + account pages are not ad targets
    assert "Confidentialitate" not in labels
    assert "Autentificare" not in labels


def test_offline_target_intents():
    b = _brand()
    t = I._offline_target(b, "Buletin informativ", "https://transilvaniatimes.com/newsletter")
    assert t["objective"] == "subscriptions" and t["cta"] == "Subscribe"
    assert t["destination_url"].endswith("/newsletter")
    d = I._offline_target(b, "Doneaza", "https://transilvaniatimes.com/doneaza")
    assert d["objective"] == "donations" and d["cta"] == "Donate"
    c = I._offline_target(b, "Contact", "https://transilvaniatimes.com/contact")
    assert c["objective"] == "leads"


def test_build_brand_map_offline(monkeypatch):
    b = _brand()

    def fake_get(url, timeout=12, tries=3):
        if url.rstrip("/").endswith("transilvaniatimes.com"):
            return _Resp(HOME, "https://transilvaniatimes.com/")
        return _Resp("<html><body><p>section page</p></body></html>", url)

    monkeypatch.setattr(I, "_get", fake_get)
    targets = I.build_brand_map(b, router=None, depth="balanced", max_targets=8)
    keys = {t["key"] for t in targets}
    assert "brand" in keys                       # always a brand-overview target
    # the newsletter section became a subscriptions target pointing at its own page
    news = [t for t in targets if "newsletter" in (t["destination_url"] or "")]
    assert news and news[0]["objective"] == "subscriptions"
    # every target carries the required wiring fields
    for t in targets:
        for f in ("key", "label", "destination_url", "objective", "cta", "languages"):
            assert f in t


def test_build_brand_map_no_url_returns_overview():
    b = _brand()
    b.url = ""
    targets = I.build_brand_map(b, router=None)
    assert len(targets) == 1 and targets[0]["key"] == "brand"


def test_find_target_by_label_and_key():
    b = _brand()
    b.targets = [
        I._brand_overview_target(b),
        I._offline_target(b, "Buletin informativ", "https://transilvaniatimes.com/newsletter"),
    ]
    assert I.find_target(b, "brand")["key"] == "brand"
    t = I.find_target(b, "Buletin informativ")
    assert t and t["objective"] == "subscriptions"
    assert I.find_target(b, "nope") is None


def test_build_brand_map_time_budget_stops_fetching(monkeypatch):
    """With the time budget spent, sections are added from label+URL only — no
    per-section fetch — so a serverless/worker request can't time out."""
    b = _brand()
    calls = []

    def fake_get(url, timeout=12, tries=3):
        calls.append(url)
        if url.rstrip("/").endswith("transilvaniatimes.com"):
            return _Resp(HOME, "https://transilvaniatimes.com/")
        return _Resp("<html><body><p>x</p></body></html>", url)

    monkeypatch.setattr(I, "_get", fake_get)
    targets = I.build_brand_map(b, router=None, depth="balanced", budget_s=0.0)
    # only the homepage was fetched; every section came from label + URL
    assert len(calls) == 1
    assert len(targets) >= 2
    # and the sections are still wired with real destination URLs
    assert any("newsletter" in (t["destination_url"] or "") for t in targets)


def test_analyze_link_offline(monkeypatch):
    b = _brand()

    def fake_get(url, timeout=12, tries=3):
        return _Resp("<html><head><title>Doneaza | TT</title></head><body><a href='/doneaza/form'>Doneaza acum</a></body></html>", url)

    monkeypatch.setattr(I, "_get", fake_get)
    t = I.analyze_link(b, "https://transilvaniatimes.com/doneaza", router=None)
    assert t["objective"] == "donations"
    assert t["added"] == "manual"


def test_build_brand_map_renders_a_javascript_shell(monkeypatch):
    """A site whose HTML is an empty app shell (the menu exists only after the
    scripts run) maps to nothing from the static page: the mapper renders the DOM
    the way the brand extractor does and reads the menu from it."""
    b = _brand()
    shell = ('<html><head><script src="/app.js"></script><script src="/vendor.js"></script></head>'
             '<body><div id="root"></div></body></html>')
    rendered = ('<html><body><nav><a href="/services">Services</a><a href="/pricing">Pricing</a>'
                '<a href="/contact">Contact</a></nav><main><p>Custom software from plain words.</p></main>'
                '</body></html>')
    calls: list[str] = []

    def fake_get(url, timeout=12, tries=3):
        calls.append(url)
        if url.rstrip("/").endswith("transilvaniatimes.com"):
            return _Resp(shell, "https://transilvaniatimes.com/")
        return _Resp("<html><body><p>section page</p></body></html>", url)

    from adpilot.brand import extractor as ex
    monkeypatch.setattr(I, "_get", fake_get)
    monkeypatch.setattr(I, "sitemap_sections", lambda *a, **k: [])
    monkeypatch.setattr(ex, "_render_dom", lambda url, html, timeout=20: rendered)
    targets = I.build_brand_map(b, router=None, depth="shallow", max_targets=8)
    labels = {t["label"] for t in targets}
    assert {"Services", "Pricing", "Contact"} <= labels, labels

    # no renderer: the map still returns, with the brand overview only
    monkeypatch.setattr(ex, "_render_dom", lambda url, html, timeout=20: None)
    targets = I.build_brand_map(b, router=None, depth="shallow", max_targets=8)
    assert [t["key"] for t in targets] == ["brand"]
