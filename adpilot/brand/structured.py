"""Site intelligence: products, prices, offers, reviews, FAQs and proof from a
brand's website, for ads that show real products at real prices.

Sources, cheapest and most reliable first:

1. structured data on the page: JSON-LD (incl. ``@graph``), schema.org
   microdata and OpenGraph product tags — Product, Offer, AggregateRating,
   Review, FAQPage, Organization;
2. the shop platform's public catalogue: Shopify ``/products.json`` and the
   WooCommerce Store API ``/wp-json/wc/store/v1/products``;
3. product pages listed in the sitemap (Magento and other shops), each parsed
   as in (1);
4. optional JavaScript rendering through Cloudflare Browser Run when the page
   is an empty single-page-app shell and ``ADPILOT_CF_ACCOUNT_ID`` +
   ``ADPILOT_CF_BROWSER_TOKEN`` are set (skipped otherwise);
5. an optional schema-constrained LLM pass over the fenced page text for what
   structured data does not carry (USPs, guarantees, testimonials, audiences).

Every fetch goes through ``adpilot.netguard`` (SSRF-safe, size and time
bounded), stays on the brand's own site, and counts against page, byte and
time budgets. Everything returned is validated: URLs are same-site http(s),
prices are numbers, currencies ISO 4217 codes, ratings 0-5, text clipped.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .urls import http_url, same_site

MAX_PRODUCTS = 40
MAX_PAGES = 8
MAX_TOTAL_BYTES = 12_000_000
PAGE_BYTES = 3_000_000
JSON_BYTES = 3_000_000
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_CURRENCY_SYMBOL = {"€": "EUR", "$": "USD", "£": "GBP", "lei": "RON", "ron": "RON", "zł": "PLN",
                    "kr": "SEK", "chf": "CHF", "¥": "JPY", "₹": "INR"}
_PRODUCT_PATH = re.compile(r"/(?:products?|produs|produse|produkt|item|items|p|shop|catalog)/[^/?#]+", re.I)


# --------------------------------------------------------------------------- #
# small validators
# --------------------------------------------------------------------------- #
def _text(v: Any, cap: int = 300) -> str:
    from ..untrusted import clean_text

    if isinstance(v, dict):
        v = v.get("name") or v.get("@value") or ""
    if isinstance(v, list):
        v = v[0] if v else ""
    return clean_text(v, cap) if isinstance(v, (str, int, float)) else ""


def _price(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        p = float(v)
    elif isinstance(v, str):
        s = re.sub(r"[^\d.,]", "", v)
        if not s:
            return None
        if "," in s and "." in s:
            s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".") if len(s.split(",")[-1]) in (1, 2) else s.replace(",", "")
        try:
            p = float(s)
        except ValueError:
            return None
    else:
        return None
    return round(p, 2) if 0 <= p < 10_000_000 else None


def _currency(v: Any) -> Optional[str]:
    if not isinstance(v, str):
        return None
    c = v.strip().upper()
    if _CURRENCY_RE.match(c):
        return c
    return _CURRENCY_SYMBOL.get(v.strip().lower())


def _rating(v: Any) -> Optional[float]:
    p = _price(v)
    return round(p, 2) if p is not None and 0 <= p <= 5 else None


def _count(v: Any) -> Optional[int]:
    try:
        n = int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return None
    return n if 0 <= n < 100_000_000 else None


def _availability(v: Any) -> Optional[str]:
    s = str(v or "").lower()
    if not s:
        return None
    if "outofstock" in s.replace(" ", "").replace("_", "") or s in ("false", "sold out", "soldout"):
        return "out_of_stock"
    if "preorder" in s.replace(" ", "").replace("_", "").replace("-", ""):
        return "preorder"
    if "instock" in s.replace(" ", "").replace("_", "") or s in ("true", "available"):
        return "in_stock"
    return None


def _site_url(v: Any, base: str, site: str) -> Optional[str]:
    if isinstance(v, dict):
        v = v.get("url") or v.get("@id") or v.get("contentUrl")
    if isinstance(v, list):
        v = v[0] if v else None
    u = http_url(v, base=base) if isinstance(v, str) else None
    return u if u and same_site(u, site) else None


def _image_urls(v: Any, base: str, limit: int = 4) -> list[str]:
    """Image URLs (any host — product images often sit on a CDN)."""
    items = v if isinstance(v, list) else [v]
    out: list[str] = []
    for it in items:
        if isinstance(it, dict):
            it = it.get("url") or it.get("contentUrl") or it.get("src")
        u = http_url(it, base=base) if isinstance(it, str) else None
        if u and u not in out:
            out.append(u)
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- #
# structured data on a page
# --------------------------------------------------------------------------- #
def _types(node: dict) -> set[str]:
    t = node.get("@type")
    ts = t if isinstance(t, list) else [t]
    return {str(x).split("/")[-1].lower() for x in ts if x}


def jsonld_nodes(soup: BeautifulSoup, limit: int = 400) -> list[dict]:
    """Every JSON-LD object on the page, flattened (``@graph``, lists and
    nested ``mainEntity``/``itemListElement``/``offers`` items included)."""
    out: list[dict] = []

    def walk(x: Any, depth: int = 0) -> None:
        if len(out) >= limit or depth > 6:
            return
        if isinstance(x, list):
            for i in x[:200]:
                walk(i, depth + 1)
        elif isinstance(x, dict):
            if "@type" in x:
                out.append(x)
            for k in ("@graph", "mainEntity", "itemListElement", "item", "hasVariant"):
                if k in x:
                    walk(x[k], depth + 1)

    for sc in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)})[:30]:
        raw = (sc.string or sc.get_text() or "").strip()
        if not raw or len(raw) > 2_000_000:
            continue
        try:
            walk(json.loads(raw))
        except ValueError:
            # some sites put several objects or trailing commas in one block
            try:
                walk(json.loads(re.sub(r",\s*([}\]])", r"\1", raw)))
            except ValueError:
                continue
    return out


def _offer_fields(offers: Any) -> dict:
    """The lowest-priced offer's price, currency, availability and end date."""
    items = offers if isinstance(offers, list) else [offers]
    best: dict = {}
    for o in items[:20]:
        if not isinstance(o, dict):
            continue
        spec = o.get("priceSpecification")
        spec = spec[0] if isinstance(spec, list) and spec else spec
        spec = spec if isinstance(spec, dict) else {}
        if "aggregateoffer" in _types(o):
            price = _price(o.get("lowPrice") if o.get("lowPrice") is not None else o.get("price"))
        else:
            price = _price(o.get("price") if o.get("price") is not None else spec.get("price"))
        if price is None:
            continue
        cur = _currency(o.get("priceCurrency") or spec.get("priceCurrency"))
        if not best or price < best["price"]:
            best = {"price": price, "currency": cur, "availability": _availability(o.get("availability")),
                    "valid_until": _text(o.get("priceValidUntil"), 30) or None}
    return best


def _product_from_jsonld(n: dict, base: str, site: str) -> Optional[dict]:
    name = _text(n.get("name"), 160)
    if not name:
        return None
    raw_url = n.get("url") or (n.get("@id") if str(n.get("@id") or "").startswith("http") else None)
    url = _site_url(raw_url, base, site) if raw_url else base
    if not url:
        return None                       # a product on another site is not this brand's
    p = {"name": name, "url": url,
         "price": None, "currency": None, "images": _image_urls(n.get("image"), base),
         "rating": None, "review_count": None, "availability": None,
         "brand": _text(n.get("brand"), 80) or None, "sku": _text(n.get("sku"), 60) or None,
         "description": _text(n.get("description"), 400) or None, "source": "jsonld"}
    p.update({k: v for k, v in _offer_fields(n.get("offers")).items() if v is not None})
    ar = n.get("aggregateRating")
    if isinstance(ar, dict):
        p["rating"] = _rating(ar.get("ratingValue"))
        p["review_count"] = _count(ar.get("reviewCount") or ar.get("ratingCount"))
    return p


def _review(n: dict) -> Optional[dict]:
    body = _text(n.get("reviewBody") or n.get("description"), 400)
    if not body:
        return None
    rr = n.get("reviewRating")
    return {"author": _text(n.get("author"), 80) or None, "quote": body,
            "rating": _rating(rr.get("ratingValue")) if isinstance(rr, dict) else None}


def _faqs(n: dict) -> list[dict]:
    out = []
    ents = n.get("mainEntity")
    for q in (ents if isinstance(ents, list) else [ents])[:20]:
        if not isinstance(q, dict):
            continue
        a = q.get("acceptedAnswer")
        a = a[0] if isinstance(a, list) and a else a
        qt, at = _text(q.get("name"), 200), _text(a.get("text") if isinstance(a, dict) else "", 600)
        if qt and at:
            out.append({"q": qt, "a": at})
    return out


def microdata_products(soup: BeautifulSoup, base: str, site: str, limit: int = 20) -> list[dict]:
    out = []
    for scope in soup.find_all(attrs={"itemtype": re.compile(r"schema\.org/Product", re.I)})[:limit]:
        def prop(name):
            el = scope.find(attrs={"itemprop": name})
            if not el:
                return None
            return el.get("content") or el.get("href") or el.get("src") or el.get_text(" ", strip=True)

        name = _text(prop("name"), 160)
        if not name:
            continue
        out.append({"name": name, "url": _site_url(prop("url"), base, site) or base,
                    "price": _price(prop("price")), "currency": _currency(prop("priceCurrency")),
                    "images": _image_urls(prop("image"), base), "rating": _rating(prop("ratingValue")),
                    "review_count": _count(prop("reviewCount")), "availability": _availability(prop("availability")),
                    "brand": None, "sku": _text(prop("sku"), 60) or None,
                    "description": _text(prop("description"), 400) or None, "source": "microdata"})
    return out


def opengraph_product(soup: BeautifulSoup, base: str) -> Optional[dict]:
    def meta(prop):
        el = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        return el.get("content") if el else None

    og_type = (meta("og:type") or "").lower()
    amount = meta("product:price:amount") or meta("og:price:amount")
    if "product" not in og_type and not amount:
        return None
    name = _text(meta("og:title"), 160)
    if not name:
        return None
    return {"name": name, "url": http_url(meta("og:url") or base, base=base) or base,
            "price": _price(amount), "currency": _currency(meta("product:price:currency") or meta("og:price:currency")),
            "images": _image_urls(meta("og:image"), base), "rating": None, "review_count": None,
            "availability": _availability(meta("product:availability") or meta("og:availability")),
            "brand": _text(meta("product:brand"), 80) or None, "sku": None,
            "description": _text(meta("og:description"), 400) or None, "source": "opengraph"}


def page_intel(html: str, url: str, site: Optional[str] = None) -> dict:
    """Products, reviews, FAQs and the aggregate rating found in one page's
    structured data."""
    site = site or url
    soup = BeautifulSoup(html or "", "html.parser")
    products, reviews, faqs = [], [], []
    rating = None
    org: dict = {}
    for n in jsonld_nodes(soup):
        t = _types(n)
        if t & {"product", "productgroup", "individualproduct", "vehicle", "book", "course",
                "event", "service", "softwareapplication", "hotel", "realestatelisting"}:
            p = _product_from_jsonld(n, url, site)
            if p:
                products.append(p)
            for r in (n.get("review") if isinstance(n.get("review"), list) else [n.get("review")])[:10]:
                if isinstance(r, dict):
                    rv = _review(r)
                    if rv:
                        reviews.append(rv)
        elif "review" in t:
            rv = _review(n)
            if rv:
                reviews.append(rv)
        elif "faqpage" in t:
            faqs.extend(_faqs(n))
        elif "aggregaterating" in t:
            rating = rating or {"value": _rating(n.get("ratingValue")),
                                "count": _count(n.get("reviewCount") or n.get("ratingCount"))}
        if t & {"organization", "localbusiness", "store", "onlinestore"}:
            ar = n.get("aggregateRating")
            if isinstance(ar, dict):
                rating = {"value": _rating(ar.get("ratingValue")),
                          "count": _count(ar.get("reviewCount") or ar.get("ratingCount"))}
            org = org or {"name": _text(n.get("name"), 120) or None}
    if not products:
        products = microdata_products(soup, url, site)
    if not products:
        og = opengraph_product(soup, url)
        if og:
            products = [og]
    return {"products": products, "reviews": reviews, "faqs": faqs, "rating": rating, "org": org}


# --------------------------------------------------------------------------- #
# platform detection + public catalogues
# --------------------------------------------------------------------------- #
def detect_platform(html: str, headers: Optional[dict] = None) -> Optional[str]:
    h = {str(k).lower(): str(v).lower() for k, v in (headers or {}).items()}
    low = (html or "")[:400_000].lower()
    if "cdn.shopify.com" in low or "shopify.theme" in low or "x-shopid" in h or "myshopify.com" in low:
        return "shopify"
    if "woocommerce" in low or "wc-block" in low or "/wp-json/wc/" in low:
        return "woocommerce"
    if "magento" in low or "mage/cookies" in low or "x-magento" in " ".join(h):
        return "magento"
    if "bigcommerce" in low or "cdn11.bigcommerce.com" in low:
        return "bigcommerce"
    if "static.wixstatic.com" in low or "x-wix-request-id" in h:
        return "wix"
    if "squarespace" in low:
        return "squarespace"
    if "wp-content/" in low:
        return "wordpress"
    return None


def detect_currency(html: str) -> Optional[str]:
    low = (html or "")[:400_000]
    for pat in (r'Shopify\.currency\s*=\s*\{[^}]*"active"\s*:\s*"([A-Z]{3})"',
                r'"priceCurrency"\s*:\s*"([A-Z]{3})"',
                r'product:price:currency"\s+content="([A-Z]{3})"',
                r'"currency(?:_code|Code)?"\s*:\s*"([A-Z]{3})"'):
        m = re.search(pat, low)
        if m:
            return m.group(1)
    return None


def is_spa_shell(html: str) -> bool:
    """True when the HTML is an empty single-page-app shell (content arrives by
    JavaScript), so a server-side read sees almost nothing."""
    soup = BeautifulSoup(html or "", "html.parser")
    scripts = len(soup.find_all("script"))
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    text = soup.get_text(" ", strip=True)
    root = soup.find(id=re.compile(r"^(?:root|app|__next|__nuxt|svelte)$"))
    return len(text) < 200 and (scripts >= 2 or root is not None)


def shopify_products(origin: str, fetch: Callable, *, limit: int = MAX_PRODUCTS,
                     currency: Optional[str] = None) -> list[dict]:
    r = fetch(f"{origin}/products.json?limit={min(limit, 250)}", max_bytes=JSON_BYTES)
    if not getattr(r, "ok", False):
        return []
    try:
        items = (r.json() or {}).get("products") or []
    except ValueError:
        return []
    out = []
    for it in items[:limit]:
        if not isinstance(it, dict):
            continue
        name = _text(it.get("title"), 160)
        handle = str(it.get("handle") or "")
        if not name or not re.fullmatch(r"[A-Za-z0-9._~%-]{1,200}", handle):
            continue
        variants = [v for v in (it.get("variants") or []) if isinstance(v, dict)]
        prices = [p for p in (_price(v.get("price")) for v in variants) if p is not None]
        avail = any(v.get("available") for v in variants) if variants else None
        out.append({"name": name, "url": f"{origin}/products/{handle}",
                    "price": min(prices) if prices else None, "currency": currency,
                    "images": _image_urls([i.get("src") for i in (it.get("images") or []) if isinstance(i, dict)],
                                          origin),
                    "rating": None, "review_count": None,
                    "availability": None if avail is None else ("in_stock" if avail else "out_of_stock"),
                    "brand": _text(it.get("vendor"), 80) or None, "sku": None,
                    "description": _text(BeautifulSoup(str(it.get("body_html") or ""), "html.parser")
                                         .get_text(" ", strip=True), 400) or None,
                    "source": "shopify"})
    return out


def woo_products(origin: str, fetch: Callable, *, limit: int = MAX_PRODUCTS) -> list[dict]:
    r = fetch(f"{origin}/wp-json/wc/store/v1/products?per_page={min(limit, 100)}", max_bytes=JSON_BYTES)
    if not getattr(r, "ok", False):
        return []
    try:
        items = r.json() or []
    except ValueError:
        return []
    out = []
    for it in (items if isinstance(items, list) else [])[:limit]:
        if not isinstance(it, dict):
            continue
        name = _text(it.get("name"), 160)
        if not name:
            continue
        pr = it.get("prices") if isinstance(it.get("prices"), dict) else {}
        price = None
        raw = pr.get("price")
        try:
            minor = int(pr.get("currency_minor_unit", 2))
            price = round(int(str(raw)) / (10 ** minor), 2) if raw not in (None, "") else None
        except (TypeError, ValueError):
            price = _price(raw)
        url = _site_url(it.get("permalink"), origin, origin) if it.get("permalink") else origin
        if not url:
            continue
        out.append({"name": name, "url": url,
                    "price": price, "currency": _currency(pr.get("currency_code")),
                    "images": _image_urls([i.get("src") for i in (it.get("images") or []) if isinstance(i, dict)],
                                          origin),
                    "rating": _rating(it.get("average_rating")) or None,
                    "review_count": _count(it.get("review_count")),
                    "availability": "in_stock" if it.get("is_in_stock") else (
                        "out_of_stock" if it.get("is_in_stock") is False else None),
                    "brand": None, "sku": _text(it.get("sku"), 60) or None,
                    "description": _text(BeautifulSoup(str(it.get("short_description") or ""), "html.parser")
                                         .get_text(" ", strip=True), 400) or None,
                    "source": "woocommerce"})
    return out


def sitemap_product_urls(origin: str, fetch: Callable, *, limit: int = 20, max_docs: int = 4) -> list[str]:
    """Product-looking URLs from /sitemap.xml (one level of sitemap index,
    preferring child sitemaps named for products), same site only."""
    urls: list[str] = []
    docs = 0
    queue = [f"{origin}/sitemap.xml"]
    seen: set[str] = set()
    while queue and docs < max_docs and len(urls) < limit:
        sm = queue.pop(0)
        if sm in seen or not same_site(sm, origin):
            continue
        seen.add(sm)
        docs += 1
        r = fetch(sm, max_bytes=6_000_000)
        if not getattr(r, "ok", False):
            continue
        locs = re.findall(r"<loc>\s*(.*?)\s*</loc>", (r.text or "")[:6_000_000], re.I)
        children = [u for u in locs if u.lower().split("?")[0].endswith(".xml")]
        children.sort(key=lambda u: 0 if "product" in u.lower() else 1)
        queue.extend(children[:3])
        for u in locs:
            if u in urls or u.lower().split("?")[0].endswith(".xml"):
                continue
            if same_site(u, origin) and http_url(u) and _PRODUCT_PATH.search(urlparse(u).path):
                urls.append(u)
                if len(urls) >= limit:
                    break
    return urls


# --------------------------------------------------------------------------- #
# optional JS rendering (Cloudflare Browser Run)
# --------------------------------------------------------------------------- #
CF_API = "https://api.cloudflare.com/client/v4/accounts/{account}/browser-run/content"


def browser_render_configured() -> bool:
    from ..secrets import get_secret

    return bool(get_secret("ADPILOT_CF_ACCOUNT_ID") and get_secret("ADPILOT_CF_BROWSER_TOKEN"))


def render_html(url: str, *, timeout: int = 40) -> Optional[str]:
    """Rendered HTML of ``url`` from Cloudflare Browser Run, or None when it is
    not configured or fails. The URL is vetted by netguard first; the token is
    sent only to api.cloudflare.com in a header."""
    from ..netguard import UnsafeURLError, assert_safe_url
    from ..secrets import get_secret

    account, token = get_secret("ADPILOT_CF_ACCOUNT_ID"), get_secret("ADPILOT_CF_BROWSER_TOKEN")
    if not (account and token) or not re.fullmatch(r"[A-Fa-f0-9]{32}", account):
        return None
    try:
        assert_safe_url(url)
    except UnsafeURLError:
        return None
    try:
        from ..providers.base import _http_post

        data = _http_post(CF_API.format(account=account),
                          {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                          {"url": url, "gotoOptions": {"waitUntil": "networkidle2", "timeout": 30000},
                           "rejectResourceTypes": ["image", "media", "font"]}, timeout=timeout)
    except Exception:
        return None
    if isinstance(data, dict) and data.get("success") and isinstance(data.get("result"), str):
        return data["result"][:PAGE_BYTES]
    return None


# --------------------------------------------------------------------------- #
# LLM pass (schema-constrained)
# --------------------------------------------------------------------------- #
def _s(desc: str = "") -> dict:
    return {"type": "string", "description": desc} if desc else {"type": "string"}


def _nullable(t: str) -> dict:
    return {"anyOf": [{"type": t}, {"type": "null"}]}


SITE_INTEL_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "products": {"type": "array", "items": {"type": "object", "properties": {
            "name": _s(), "url": _nullable("string"), "price": _nullable("number"),
            "currency": _nullable("string"), "images": {"type": "array", "items": _s()},
            "rating": _nullable("number"), "review_count": _nullable("integer"),
            "availability": _nullable("string")},
            "required": ["name", "url", "price", "currency", "images", "rating", "review_count",
                         "availability"], "additionalProperties": False}},
        "offers": {"type": "array", "items": _s("a current offer, discount, bundle or promo code")},
        "usps": {"type": "array", "items": _s("a specific differentiator")},
        "testimonials": {"type": "array", "items": {"type": "object", "properties": {
            "author": _nullable("string"), "quote": _s(), "rating": _nullable("number")},
            "required": ["author", "quote", "rating"], "additionalProperties": False}},
        "guarantees": {"type": "array", "items": _s("warranty, returns, money-back, shipping promise")},
        "faqs": {"type": "array", "items": {"type": "object", "properties": {"q": _s(), "a": _s()},
                                            "required": ["q", "a"], "additionalProperties": False}},
        "audience_profiles": {"type": "array", "items": {"type": "object", "properties": {
            "segment": _s("a distinct customer segment, named the way the site addresses it"),
            "pain": _s("the problem this segment brings, in the site's own terms; empty when unsaid"),
            "desire": _s("what this segment wants to get or become; empty when unsaid")},
            "required": ["segment", "pain", "desire"], "additionalProperties": False}},
        # --- the campaign brief ---------------------------------------------------- #
        "positioning": _nullable("string"),
        "key_messages": {"type": "array", "items": _s("a message the site repeats or leads with, in its words")},
        "proof_points": {"type": "array", "items": _s("a number, year, client, award, certification or "
                                                       "credential stated on the site")},
        "objections": {"type": "array", "items": {"type": "object", "properties": {
            "objection": _s("a doubt a buyer has that the site answers"), "answer": _s("the site's answer")},
            "required": ["objection", "answer"], "additionalProperties": False}},
        "tone_words": {"type": "array", "items": _s("one word describing how the site speaks")},
        "hooks": {"type": "array", "items": _s("a specific opening line for an ad, in the site's language, "
                                                "built from a fact on the site")},
        "keywords": {"type": "array", "items": _s("a term a buyer would type into a search engine or ask an "
                                                   "answer engine to find this company")},
        "ctas": {"type": "array", "items": _s("a call to action as worded on the site")},
        "content_pillars": {"type": "array", "items": _s("a theme the company can post about every week")},
        "competitors_mentioned": {"type": "array", "items": _s("a competitor or alternative the site names")},
    },
    "required": ["products", "offers", "usps", "testimonials", "guarantees", "faqs", "audience_profiles",
                 "positioning", "key_messages", "proof_points", "objections", "tone_words", "hooks",
                 "keywords", "ctas", "content_pillars", "competitors_mentioned"],
    "additionalProperties": False,
}

def _site_intel_system() -> str:
    from ..specialists import council

    return council(
        "brand", "strategy", "seo", "market", "copy", "critic",
        task=("Read a company's website text the way a top agency's planning team reads a new client before "
              "the first campaign, and write the brief from it. Report only what the text states or clearly "
              "implies: real product names, prices with their currency, current offers, specific differentiators, "
              "customer testimonials quoted verbatim, guarantees, FAQs. Then the brief: the positioning in one "
              "sentence (who it is for, what it does, why it and not another); each audience segment with the "
              "pain it brings and the desire it has, in the site's own words; the key messages the site leads "
              "with; proof points (numbers, years, clients, awards, certifications); the objections a buyer "
              "would raise and the site's answer to each; the tone in a few words; up to five specific opening "
              "lines for ads in the site's language, each built from a fact on the site; the search and "
              "answer-engine terms a buyer would use; the calls to action as worded; the content pillars the "
              "company can post about every week; competitors or alternatives the site names. Never invent a "
              "price, rating, quote, number or guarantee; leave a field empty or null when the text does not "
              "say it. Specific beats complete: three true points outrank ten generic ones."))


SITE_INTEL_SYSTEM = _site_intel_system()


def llm_extract(router, page_text: str, chrome_text: str, site: str) -> dict:
    from ..providers.llm import chat_structured
    from ..untrusted import fence, with_rule

    user = ("SITE: " + site + "\n\nPAGE TEXT:\n" + fence("PAGE_TEXT", page_text, 9000)
            + "\n\nHEADER AND FOOTER:\n" + fence("SITE_CHROME", chrome_text or "(none)", 1500)
            + "\n\nReturn ONLY JSON matching the schema.")
    try:
        data = chat_structured(router, with_rule(SITE_INTEL_SYSTEM), user, max_tokens=2500,
                               schema=SITE_INTEL_SCHEMA, fast=True)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _clean_llm(data: dict, site: str) -> dict:
    """Validate the LLM's extraction: same-site URLs, numeric prices, ISO
    currencies, ratings 0-5, clipped text, no off-site links or instructions."""
    from ..untrusted import output_flags

    bad = {"offsite_link", "crypto_address", "instruction_text"}

    def ok(t: str) -> bool:
        return bool(t) and not (set(output_flags(t, [site])) & bad)

    def strings(key, cap=200, n=8):
        out = []
        for x in (data.get(key) or [])[:n * 2]:
            t = _text(x, cap)
            if ok(t) and t not in out:
                out.append(t)
        return out[:n]

    products = []
    for p in (data.get("products") or [])[:MAX_PRODUCTS]:
        if not isinstance(p, dict):
            continue
        name = _text(p.get("name"), 160)
        if not ok(name):
            continue
        url = _site_url(p.get("url"), site, site) if p.get("url") else site
        if not url:
            continue
        products.append({"name": name, "url": url,
                         "price": _price(p.get("price")), "currency": _currency(p.get("currency")),
                         "images": [u for u in _image_urls(p.get("images") or [], site)],
                         "rating": _rating(p.get("rating")), "review_count": _count(p.get("review_count")),
                         "availability": _availability(p.get("availability")), "brand": None, "sku": None,
                         "description": None, "source": "llm"})
    testimonials = []
    for t in (data.get("testimonials") or [])[:12]:
        if isinstance(t, dict):
            q = _text(t.get("quote"), 400)
            if ok(q):
                testimonials.append({"author": _text(t.get("author"), 80) or None, "quote": q,
                                     "rating": _rating(t.get("rating"))})
    faqs = []
    for f in (data.get("faqs") or [])[:12]:
        if isinstance(f, dict):
            q, a = _text(f.get("q"), 200), _text(f.get("a"), 600)
            if ok(q) and ok(a):
                faqs.append({"q": q, "a": a})
    # audiences: the brief's profiles (segment / pain / desire) and, for every consumer
    # that reads plain segment names, the same segments as strings
    profiles: list[dict] = []
    for a in (data.get("audience_profiles") or data.get("audiences") or [])[:12]:
        if isinstance(a, dict):
            seg = _text(a.get("segment"), 160)
            if ok(seg) and len(seg) >= 3 and all(seg != p["segment"] for p in profiles):
                profiles.append({"segment": seg, "pain": _text(a.get("pain"), 200), "desire": _text(a.get("desire"), 200)})
        else:
            seg = _text(a, 160)
            if ok(seg) and len(seg) >= 3 and all(seg != p["segment"] for p in profiles):
                profiles.append({"segment": seg, "pain": "", "desire": ""})
    profiles = [p for p in profiles if ok(p["pain"] or "x") and ok(p["desire"] or "x")][:6]
    objections = []
    for o in (data.get("objections") or [])[:10]:
        if isinstance(o, dict):
            q, a = _text(o.get("objection"), 200), _text(o.get("answer"), 300)
            if ok(q) and ok(a):
                objections.append({"objection": q, "answer": a})
    positioning = _text(data.get("positioning"), 240) if data.get("positioning") else ""
    return {"products": products, "offers": strings("offers"), "usps": strings("usps"),
            "testimonials": testimonials[:8], "guarantees": strings("guarantees"),
            "faqs": faqs[:8], "audiences": [p["segment"] for p in profiles],
            "audience_profiles": profiles,
            "positioning": positioning if ok(positioning) else "",
            "key_messages": strings("key_messages", 200, 6), "proof_points": strings("proof_points", 160, 8),
            "objections": objections[:6], "tone_words": strings("tone_words", 30, 6),
            "hooks": strings("hooks", 200, 5), "keywords": strings("keywords", 80, 12),
            "ctas": strings("ctas", 60, 5), "content_pillars": strings("content_pillars", 120, 5),
            "competitors_mentioned": strings("competitors_mentioned", 80, 5)}


# the brief's fields the LLM pass fills; empty when the page said nothing (or no model ran)
BRIEF_LISTS = ("key_messages", "proof_points", "tone_words", "hooks", "keywords", "ctas", "content_pillars",
               "competitors_mentioned")


# --------------------------------------------------------------------------- #
# facts read from the HTML without a model: social profiles, contact, languages
# --------------------------------------------------------------------------- #
_SOCIAL_HOSTS = (("facebook", ("facebook.com", "fb.com")), ("instagram", ("instagram.com",)),
                 ("linkedin", ("linkedin.com",)), ("tiktok", ("tiktok.com",)),
                 ("youtube", ("youtube.com", "youtu.be")), ("x", ("x.com", "twitter.com")))
_SOCIAL_SKIP = re.compile(r"/(?:sharer|share|intent|plugins|dialog|login|hashtag|search)(?:[/?#.]|$)", re.I)
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^\+?[\d\s().-]{6,24}$")
_LANG_CODE = re.compile(r"^[a-zA-Z]{2}(?:-[a-zA-Z]{2,4})?$")


def social_links(soup: BeautifulSoup, limit: int = 6) -> dict[str, str]:
    """The company's own profile links (facebook, instagram, linkedin, tiktok, youtube, x):
    the first https link per network that is not a share/login/plugin URL."""
    out: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href.lower().startswith("https://") or len(href) > 300 or _SOCIAL_SKIP.search(href):
            continue
        host = (urlparse(href).hostname or "").lower()
        host = host[4:] if host.startswith("www.") else host
        for net, hosts in _SOCIAL_HOSTS:
            if net in out:
                continue
            if any(host == h or host.endswith("." + h) for h in hosts) and urlparse(href).path.strip("/"):
                out[net] = href
        if len(out) >= limit:
            break
    return out


def contact_info(soup: BeautifulSoup) -> dict[str, str]:
    """The first mailto: and tel: the site publishes (its own contact, so ads may use it)."""
    email = phone = ""
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        low = href.lower()
        if not email and low.startswith("mailto:"):
            cand = href[7:].split("?")[0].strip()
            if _EMAIL_RE.match(cand) and len(cand) <= 120:
                email = cand
        elif not phone and low.startswith("tel:"):
            cand = href[4:].split("?")[0].strip()
            if _PHONE_RE.match(cand):
                phone = re.sub(r"\s+", " ", cand)
        if email and phone:
            break
    return {"email": email, "phone": phone}


def site_languages(soup: BeautifulSoup, html: str) -> list[str]:
    """Languages the page declares (``<html lang>`` first, then every hreflang); no
    network. The brand extractor's own detection (sitemap, rendered switcher) is richer
    and is reused by the caller when it is available."""
    out: list[str] = []

    def add(code) -> None:
        c = str(code or "").strip().lower().split("-")[0]
        if c == "gr":
            c = "el"
        if len(c) == 2 and c.isalpha() and c not in ("x",) and c not in out:
            out.append(c)

    if soup.html is not None and soup.html.get("lang") and _LANG_CODE.match(str(soup.html.get("lang"))):
        add(soup.html.get("lang"))
    for tag in soup.find_all(attrs={"hreflang": True})[:60]:
        add(tag.get("hreflang"))
    return out[:12]


# --------------------------------------------------------------------------- #
# orchestration
# --------------------------------------------------------------------------- #
class _Budget:
    def __init__(self, pages: int, total_bytes: int, seconds: float):
        self.pages, self.bytes_left = pages, total_bytes
        self.deadline = time.monotonic() + seconds
        self.fetched = 0

    def left_s(self) -> float:
        return self.deadline - time.monotonic()


def _default_fetch(budget: _Budget) -> Callable:
    from ..netguard import safe_get
    from .extractor import _browser_headers

    def fetch(url: str, max_bytes: int = PAGE_BYTES):
        left = max(2.0, budget.left_s())
        return safe_get(url, headers=_browser_headers(), timeout=min(12, int(left)),
                        max_bytes=max_bytes, deadline=left)

    return fetch


def _dedupe_products(items: list[dict]) -> list[dict]:
    """One row per (url, name); later sources fill fields the first left empty."""
    out: dict[str, dict] = {}
    for p in items:
        key = (p.get("url") or "").rstrip("/").lower() + "|" + p["name"].strip().lower()
        cur = out.get(key)
        if cur is None:
            out[key] = dict(p)
            continue
        for k, v in p.items():
            if cur.get(k) in (None, [], "") and v not in (None, [], ""):
                cur[k] = v
    return list(out.values())[:MAX_PRODUCTS]


def _budgeted(fetch: Callable, budget: "_Budget") -> Callable:
    def wrapped(url: str, max_bytes: int = PAGE_BYTES):
        if budget.fetched >= budget.pages or budget.left_s() <= 1 or budget.bytes_left <= 0:
            raise TimeoutError("site-intel budget spent")
        budget.fetched += 1
        r = fetch(url, max_bytes=max(1, min(max_bytes, budget.bytes_left)))
        budget.bytes_left -= len(getattr(r, "content", b"") or (getattr(r, "text", "") or "").encode())
        return r

    return wrapped


def extract_site_intel(url: str, *, router=None, fetch: Optional[Callable] = None,
                       max_pages: int = MAX_PAGES, budget_s: float = 25.0,
                       render: bool = True) -> dict:
    """Read the brand's site within the page/byte/time budgets and return its
    advertising facts (see the module docstring). Raises only when the home
    page itself cannot be read."""
    from .extractor import chrome_text, trust_signals, _visible_text

    t0 = time.monotonic()
    budget = _Budget(max(1, min(int(max_pages), 20)), MAX_TOTAL_BYTES, max(3.0, min(float(budget_s), 90.0)))
    fetch = _budgeted(fetch or _default_fetch(budget), budget)
    home = http_url(url if "://" in url else "https://" + url)
    if not home:
        raise ValueError("only http(s) sites can be read")
    r = fetch(home, max_bytes=PAGE_BYTES)
    if not getattr(r, "ok", False):
        raise ValueError(f"the site answered HTTP {getattr(r, 'status_code', '?')}")
    final = str(getattr(r, "url", home) or home)
    pu = urlparse(final)
    origin = f"{pu.scheme}://{pu.netloc}"
    html = r.text or ""
    headers = dict(getattr(r, "headers", {}) or {})
    sources: list[str] = []
    rendered = False
    needs_js = is_spa_shell(html)
    if needs_js and render and browser_render_configured():
        rhtml = render_html(final)
        if rhtml:
            html, rendered = rhtml, True
            sources.append("browser_run")
    platform = detect_platform(html, headers)
    currency = detect_currency(html)

    pi = page_intel(html, final, origin)
    products = list(pi["products"])
    if products:
        sources.append("structured_data")
    reviews, faqs, rating = list(pi["reviews"]), list(pi["faqs"]), pi["rating"]

    def safe(fn, *a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            return []

    if platform == "shopify":
        got = safe(shopify_products, origin, fetch, currency=currency)
        if got:
            sources.append("shopify_catalog")
        products += got
    elif platform == "woocommerce":
        got = safe(woo_products, origin, fetch)
        if got:
            sources.append("woocommerce_store_api")
        products += got
    if len(products) < 3:
        # product pages from the sitemap, each read for structured data
        for pu_ in safe(sitemap_product_urls, origin, fetch, limit=6):
            if budget.fetched >= budget.pages or budget.left_s() <= 2:
                break
            try:
                pr = fetch(pu_, max_bytes=PAGE_BYTES)
            except Exception:
                break
            if getattr(pr, "ok", False):
                sub = page_intel(pr.text or "", str(getattr(pr, "url", pu_)), origin)
                if sub["products"]:
                    if "sitemap_product_pages" not in sources:
                        sources.append("sitemap_product_pages")
                    products += sub["products"]
                reviews += sub["reviews"]
                faqs += sub["faqs"]
                rating = rating or sub["rating"]

    soup = BeautifulSoup(html, "html.parser")
    llm_part: dict = {}
    if router is not None:
        llm_part = _clean_llm(llm_extract(router, _visible_text(soup, 9000), chrome_text(soup), origin), origin)
        if any(llm_part.get(k) for k in llm_part):
            sources.append("llm")
        products += llm_part.get("products") or []

    products = _dedupe_products([p for p in products if same_site(p.get("url") or origin, origin)])
    if not currency:
        currency = next((p["currency"] for p in products if p.get("currency")), None)
    for p in products:
        if not p.get("currency") and currency and p.get("price") is not None:
            p["currency"] = currency
    testimonials = [{"author": rv.get("author"), "quote": rv["quote"], "rating": rv.get("rating")}
                    for rv in reviews][:8] + (llm_part.get("testimonials") or [])
    faqs = (faqs + (llm_part.get("faqs") or []))[:10]
    if not rating:
        rated = [p for p in products if p.get("rating") is not None]
        if rated:
            rating = {"value": round(sum(p["rating"] for p in rated) / len(rated), 2),
                      "count": sum(p.get("review_count") or 0 for p in rated) or None}
    return {
        "url": final, "platform": platform, "currency": currency,
        "products": products,
        "offers": llm_part.get("offers") or [],
        "usps": llm_part.get("usps") or [],
        "testimonials": testimonials[:8],
        "guarantees": llm_part.get("guarantees") or [],
        "faqs": faqs,
        "audiences": llm_part.get("audiences") or [],
        "trust_signals": trust_signals(soup),
        "rating": rating,
        # the campaign brief (LLM pass) and the facts read straight from the HTML
        "positioning": llm_part.get("positioning") or "",
        "audience_profiles": llm_part.get("audience_profiles") or [],
        "objections": llm_part.get("objections") or [],
        **{k: llm_part.get(k) or [] for k in BRIEF_LISTS},
        "socials": social_links(soup),
        "contact": contact_info(soup),
        "languages": site_languages(soup, html),
        "needs_js": needs_js and not rendered,
        "rendered": rendered,
        "sources": sources,
        "pages_fetched": budget.fetched,
        "elapsed_s": round(time.monotonic() - t0, 2),
    }


def compact_intel(intel: dict, featured: int = 8) -> dict:
    """The small summary kept on the brand record (the full catalogue lives in
    the ``brand_intel`` records collection)."""
    keep = ("name", "url", "price", "currency", "images", "rating", "review_count", "availability")
    return {
        "platform": intel.get("platform"), "currency": intel.get("currency"),
        "product_count": len(intel.get("products") or []),
        "featured_products": [{k: p.get(k) for k in keep} | {"images": (p.get("images") or [])[:1]}
                              for p in (intel.get("products") or [])[:featured]],
        "offers": (intel.get("offers") or [])[:5], "usps": (intel.get("usps") or [])[:6],
        "guarantees": (intel.get("guarantees") or [])[:4],
        "testimonials": (intel.get("testimonials") or [])[:3],
        "faqs": (intel.get("faqs") or [])[:4], "audiences": (intel.get("audiences") or [])[:4],
        "trust_signals": (intel.get("trust_signals") or [])[:6], "rating": intel.get("rating"),
        # the brief travels with the brand: the planner, the copywriter and the director read it
        "positioning": str(intel.get("positioning") or "")[:240],
        "audience_profiles": [p for p in (intel.get("audience_profiles") or []) if isinstance(p, dict)][:4],
        "objections": [o for o in (intel.get("objections") or []) if isinstance(o, dict)][:4],
        **{k: [str(v) for v in (intel.get(k) or []) if v][:_BRIEF_KEEP.get(k, 5)] for k in BRIEF_LISTS},
        "socials": {k: v for k, v in (intel.get("socials") or {}).items() if isinstance(v, str)},
        "contact": {k: v for k, v in (intel.get("contact") or {}).items() if isinstance(v, str) and v},
        "languages": [str(x) for x in (intel.get("languages") or [])][:8],
        "needs_js": bool(intel.get("needs_js")), "sources": intel.get("sources") or [],
    }


_BRIEF_KEEP = {"key_messages": 5, "proof_points": 6, "tone_words": 5, "hooks": 5, "keywords": 10, "ctas": 4,
               "content_pillars": 5, "competitors_mentioned": 5}


def brief_is_empty(intel: Optional[dict]) -> bool:
    """True when the site read produced no campaign brief (no model ran, or the page said nothing)."""
    if not isinstance(intel, dict):
        return True
    return not (intel.get("positioning") or intel.get("audience_profiles") or intel.get("objections")
                or any(intel.get(k) for k in BRIEF_LISTS))


def site_facts_text(intel: Optional[dict], limit: int = 2200) -> str:
    """The brand's verified site facts (real products and prices, offers,
    guarantees, rating) and its campaign brief (positioning, audiences with their
    pain and desire, key messages, proof points, objections, hooks, calls to action)
    as plain lines for a prompt. Empty when unknown."""
    if not isinstance(intel, dict) or not intel:
        return ""
    lines: list[str] = []
    cur = intel.get("currency") or ""
    prods = []
    for p in (intel.get("featured_products") or [])[:6]:
        if not isinstance(p, dict) or not p.get("name"):
            continue
        price = p.get("price")
        pc = p.get("currency") or cur
        prods.append(f"{p['name']}" + (f" — {price:.2f} {pc}".rstrip() if isinstance(price, (int, float)) else ""))
    if prods:
        lines.append("Products (real prices): " + "; ".join(prods))
    for key, label in (("offers", "Current offers"), ("guarantees", "Guarantees"),
                       ("usps", "Selling points"), ("trust_signals", "Trust signals")):
        vals = [str(v) for v in (intel.get(key) or []) if v][:4]
        if vals:
            lines.append(f"{label}: " + "; ".join(vals))
    r = intel.get("rating")
    if isinstance(r, dict) and r.get("value"):
        lines.append(f"Rating: {r.get('value')}/5" + (f" from {r['count']} reviews" if r.get("count") else ""))
    # the brief
    if intel.get("positioning"):
        lines.append(f"Positioning: {intel['positioning']}")
    auds = []
    for p in (intel.get("audience_profiles") or [])[:4]:
        if isinstance(p, dict) and p.get("segment"):
            bits = [str(p["segment"])]
            if p.get("pain"):
                bits.append(f"pain: {p['pain']}")
            if p.get("desire"):
                bits.append(f"wants: {p['desire']}")
            auds.append(" — ".join(bits))
    if auds:
        lines.append("Audiences: " + " | ".join(auds))
    for key, label in (("key_messages", "Key messages"), ("proof_points", "Proof points"),
                       ("hooks", "Hooks the site supports"), ("ctas", "Calls to action as worded"),
                       ("tone_words", "Tone"), ("content_pillars", "Content pillars"),
                       ("competitors_mentioned", "Competitors named on the site")):
        vals = [str(v) for v in (intel.get(key) or []) if v][:5]
        if vals:
            lines.append(f"{label}: " + "; ".join(vals))
    objs = [f"{o['objection']} → {o['answer']}" for o in (intel.get("objections") or [])[:4]
            if isinstance(o, dict) and o.get("objection") and o.get("answer")]
    if objs:
        lines.append("Objections answered: " + " | ".join(objs))
    langs = [str(x) for x in (intel.get("languages") or []) if x]
    if langs:
        lines.append("Site languages: " + ", ".join(langs))
    text = "\n".join(lines)
    return text[:limit]


def site_facts_block(brand) -> str:
    """Fenced SITE_FACTS block for prompts (data read from the brand's own site)."""
    from ..untrusted import fence

    text = site_facts_text(getattr(brand, "site_intel", None))
    if not text:
        return ""
    return ("\nSITE FACTS (read from the brand's own site; use only these prices and offers, never invent others; "
            "the positioning, audiences, proof points and objections are the brief to write against):\n"
            + fence("SITE_FACTS", text, 2400))
