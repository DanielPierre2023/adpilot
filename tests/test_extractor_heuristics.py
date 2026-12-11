"""Offline brand extraction (no LLM): section labels such as "Why Verdana" are not value
props, benefit bullets are, and site-chrome nav entries ("Home") are not products."""
from __future__ import annotations

from adpilot.brand import extractor as E

PAGE = """<!doctype html><html lang="en"><head><title>Verdana Groves — Cretan olive oil</title>
<meta name="description" content="Family-grown, cold-pressed olive oil from Crete."></head><body>
<header><nav><a href="/">Home</a> <a href="/p/early.html">Early Harvest Oil</a> <a href="/about">About us</a>
<a href="/cart">Cart</a></nav></header>
<main><h1>Cold-pressed olive oil from our family groves in Crete</h1>
<h2>Pressed within four hours of picking</h2>
<section><h2>Why Verdana</h2><ul><li>Single-estate, traceable to the tree</li><li>Acidity below 0.2%</li>
<li>Free EU shipping over €50</li></ul></section>
<ul><li><a href="/p/early.html">Early Harvest Oil</a></li></ul>
<h2>About us</h2></main><footer><ul><li>© 2026 Verdana Groves Ltd</li></ul></footer></body></html>"""


class _Resp:
    def __init__(self, text, url="https://verdana.example/", ok=True):
        self.text, self.url, self.ok, self.status_code = text, url, ok, 200 if ok else 404
        self.headers = {"content-type": "text/html"}
        self.content = text.encode()

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("bad")


def _extract(monkeypatch):
    monkeypatch.setattr(E, "_get", lambda url, *a, **k: _Resp(PAGE) if url.rstrip("/").endswith("verdana.example")
                        else _Resp("", url=url, ok=False))
    monkeypatch.setattr(E, "_fetch_css", lambda *a, **k: "")
    return E.extract_brand("https://verdana.example/", sample_image=False, use_llm=False)


def test_section_labels_are_not_value_props(monkeypatch):
    b = _extract(monkeypatch)
    vp = [v.lower() for v in b.value_props]
    assert "why verdana" not in vp and "about us" not in vp
    assert b.tagline == "Cold-pressed olive oil from our family groves in Crete"
    assert b.tagline.lower() not in vp                      # not repeated as a benefit
    assert "Pressed within four hours of picking" in b.value_props
    assert "Acidity below 0.2%" in b.value_props and "Single-estate, traceable to the tree" in b.value_props
    assert not any("©" in v for v in b.value_props)       # footer is not a benefit
    assert "Early Harvest Oil" not in b.value_props         # a link list is not a benefit


def test_site_chrome_nav_is_not_a_product(monkeypatch):
    b = _extract(monkeypatch)
    assert b.products == ["Early Harvest Oil"]
