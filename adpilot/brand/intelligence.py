"""Brand Intelligence — map a whole website into advertisable targets (Phase 3).

When you add a brand, this reads the site the way a senior strategist would and
produces a **brand map**: every real section, service and offer, each one already
wired with its OWN destination URL, purpose, objective, CTA, voice, proof points
and language. From then on a user picks a target and clicks Generate — no more
configuring, and no more "Newsletter button pointing at the homepage".

The pipeline (balanced depth):
  1. discover the real sections from the site's nav + footer;
  2. for each, read its own page and its key action link;
  3. turn it into one target row — via the top-tier TARGET-INTELLIGENCE prompt
     when an LLM is available, else a deterministic heuristic.

Everything here is best-effort and never raises: a miss returns fewer/rougher
targets, generation still works, and the one-time review screen lets you fix
anything the crawler got wrong.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ..models import BrandProfile, slugify
from ..providers.llm import chat_fast
from ..providers.base import extract_json  # noqa: F401  (kept for callers/tests)
from .extractor import _get, _visible_text

# --------------------------------------------------------------------------- #
# Objective / CTA heuristics — the offline brain, and the sanity net over the LLM
# --------------------------------------------------------------------------- #
# (token-regex, objective, default CTA). First match wins; order = priority.
_INTENT_RULES: list[tuple[str, str, str]] = [
    (r"news\s*letter|subscrib|sign[\s-]?up|abonea|buletin|newsletter|mailing|inscrie", "subscriptions", "Subscribe"),
    (r"donat|doneaz|sprijin|sus[tțţ]in|sustin|support\s+us|reader\s+support|\bgive\b|spenden|fundrais", "donations", "Donate"),
    (r"member|abonament|premium|upgrade|pricing|price|plan|pret|tarif|checkout|cart|buy|shop|store|magazin|cumpar|order", "sales", "Shop now"),
    (r"quote|offer(?!s\b)|oferta|cerere|request|demo|consult|contact|kontakt|contatti|get\s+in\s+touch", "leads", "Get quote"),
    (r"download|install|app\s*store|google\s*play|get\s+the\s+app", "app_installs", "Install"),
    (r"about|story|despre|team|mission|who\s+we\s+are", "awareness", "Learn more"),
]

# sections that are never ad targets (legal / account / utility)
_SKIP = re.compile(
    r"privacy|datenschutz|terms|conditions|\bagb\b|cookie|imprint|impressum|legal|"
    r"login|log[\s-]?in|signin|sign[\s-]?in|account|cart|checkout\b|basket|search|"
    r"sitemap|rss|feed|careers?|jobs|press|investor",
    re.I,
)

_ACTION_WORDS = re.compile(
    r"subscrib|sign[\s-]?up|abonea|join|donat|doneaz|give|buy|shop|order|get\s+started|"
    r"start|try|download|install|contact|request|book|register|inscrie|cumpar|comanda",
    re.I,
)

_UTC = timezone.utc


def _now_iso() -> str:
    return datetime.now(_UTC).isoformat(timespec="seconds")


def _intent_for(text: str) -> tuple[str, str]:
    """(objective, default_cta) from a label / url / page text."""
    low = (text or "").lower()
    for pat, obj, cta in _INTENT_RULES:
        if re.search(pat, low):
            return obj, cta
    return "traffic", "Learn more"


def _same_site(a: str, b: str) -> bool:
    try:
        ha, hb = urlparse(a).netloc.lower(), urlparse(b).netloc.lower()
        return ha.lstrip("www.") == hb.lstrip("www.") if ha and hb else False
    except Exception:
        return False


def _clean_url(href: str, base: str) -> Optional[str]:
    if not href:
        return None
    h = href.strip()
    if h.lower().startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    full = urljoin(base, h)
    full = full.split("#")[0].rstrip("/")
    return full or None


# --------------------------------------------------------------------------- #
# Section discovery — the real nav + footer links, deduped
# --------------------------------------------------------------------------- #
def discover_sections(soup: BeautifulSoup, base_url: str, *, limit: int = 10) -> list[dict]:
    """Candidate {label, url} targets from the site's own navigation and footer.

    Internal links only, policy/account pages skipped, deduped by path. The link
    text is the label; the resolved absolute URL is where the ad will point."""
    found: dict[str, dict] = {}
    # nav + header + footer first (these are the brand's own curated sections),
    # then any remaining in-page links as a weaker source.
    zones = soup.find_all(["nav", "header", "footer"]) or [soup]
    ordered_links = []
    for z in zones:
        ordered_links.extend(z.find_all("a", href=True))
    ordered_links.extend(soup.find_all("a", href=True))

    for a in ordered_links:
        label = a.get_text(" ", strip=True)
        href = a.get("href", "")
        url = _clean_url(href, base_url)
        if not url or not label or not (2 <= len(label) <= 32):
            continue
        if not _same_site(url, base_url):
            continue
        path = urlparse(url).path.strip("/")
        if not path:                       # the homepage itself — not a sub-section
            continue
        if _SKIP.search(label) or _SKIP.search(url):
            continue
        key = path.lower()
        if key in found:
            continue
        found[key] = {"label": label.strip(), "url": url}
        if len(found) >= limit:
            break
    return list(found.values())


_LABEL_SEP = re.compile(r"[-_]+")


def _label_from_path(url: str) -> str:
    """A readable section label from a URL path (e.g. /ai-engineering -> 'Ai engineering'),
    used when a page is discovered from the sitemap and has no nav link text."""
    path = urlparse(url).path.strip("/")
    if not path:
        return ""
    seg = path.split("/")[-1] or path.split("/")[0]
    seg = re.sub(r"\.\w{1,5}$", "", seg)                 # drop .html / .php etc.
    words = _LABEL_SEP.sub(" ", seg).strip()
    if not words:
        return ""
    return " ".join(w if w.isupper() else w.capitalize() for w in words.split())[:40]


def sitemap_sections(base_url: str, *, fetch=_get, limit: int = 40, timeout: int = 8) -> list[dict]:
    """Discover sections from the site's sitemap(s). This finds EVERY page even when the
    navigation is JavaScript-rendered and has no static <a> links (the common reason a
    crawl of a modern site returns nothing). Reads robots.txt's Sitemap: directives, then
    /sitemap.xml and /sitemap_index.xml, follows one level of sitemap-index, and returns
    deduped internal {label, url}. Never raises."""
    pu = urlparse(base_url if "://" in base_url else "https://" + base_url)
    origin = f"{pu.scheme}://{pu.netloc}"
    candidates: list[str] = []
    try:
        r = fetch(origin + "/robots.txt", timeout=timeout)
        if getattr(r, "ok", False):
            for line in (r.text or "").splitlines():
                if line.lower().startswith("sitemap:"):
                    candidates.append(line.split(":", 1)[1].strip())
    except Exception:
        pass
    candidates += [origin + "/sitemap.xml", origin + "/sitemap_index.xml"]

    locs: list[str] = []
    seen_sm: set[str] = set()

    def _collect(sm_url: str, depth: int = 0) -> None:
        if not sm_url or sm_url in seen_sm or depth > 1 or len(locs) > 500:
            return
        seen_sm.add(sm_url)
        try:
            r = fetch(sm_url, timeout=timeout)
            if not getattr(r, "ok", False):
                return
            for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", r.text or "", re.I):
                u = u.strip()
                if u.lower().endswith(".xml") and depth < 1:
                    _collect(u, depth + 1)          # sitemap index -> child sitemaps
                elif u:
                    locs.append(u)
        except Exception:
            return

    for sm in candidates:
        _collect(sm)
        if len(locs) >= 60:
            break

    out: dict[str, dict] = {}
    for u in locs:
        if not _same_site(u, base_url):
            continue
        path = urlparse(u).path.strip("/")
        if not path or _SKIP.search(u):
            continue
        key = path.lower()
        if key in out:
            continue
        label = _label_from_path(u)
        if not label or _SKIP.search(label):
            continue
        out[key] = {"label": label, "url": u.rstrip("/")}
        if len(out) >= limit:
            break
    return list(out.values())


def _action_link(soup: BeautifulSoup, base_url: str) -> Optional[str]:
    """The best on-page action link (the signup form, the donate/buy button) so a
    target points at where the user should ACT, not just the section page."""
    best = None
    for a in soup.find_all("a", href=True):
        txt = a.get_text(" ", strip=True) or ""
        if not _ACTION_WORDS.search(txt + " " + a.get("href", "")):
            continue
        url = _clean_url(a["href"], base_url)
        if url and _same_site(url, base_url):
            best = url
            break
    return best


# --------------------------------------------------------------------------- #
# The top-tier TARGET-INTELLIGENCE prompt (doc prompt 1)
# --------------------------------------------------------------------------- #
TARGET_INTEL_SYSTEM = (
    "You are a world-class brand strategist and conversion researcher. You read "
    "one section of a company's website and decide what it is FOR as an advertising "
    "target and how an ad for it must behave. You use only the page and the brand — "
    "you invent nothing. You never default to the homepage for a subscription, "
    "donation or purchase: the destination must be the real action page."
)

_VALID_OBJECTIVES = {
    "subscriptions", "leads", "sales", "traffic", "awareness", "donations", "app_installs",
}


def _target_intel_prompt(brand: BrandProfile, label: str, url: str, page_text: str,
                         action_links: list[str]) -> str:
    links = "\n".join(f"- {u}" for u in action_links[:8]) or "(none found)"
    langs = ", ".join(brand.languages) or "en"
    return f"""Analyse ONE section of this brand's site and return it as an advertising target.

BRAND: {brand.name}
BRAND VOICE: {', '.join(brand.tone) or 'infer from the brand'}
BRAND LANGUAGES (BCP-47): {langs}
SECTION LABEL (from the nav): {label}
SECTION URL: {url}

ACTION LINKS found on the section page (pick the real destination from these if one fits):
{links}

SECTION PAGE CONTENT:
\"\"\"
{(page_text or '')[:2600]}
\"\"\"

Return ONLY JSON:
{{
  "purpose": "one sentence — what this section exists to do",
  "objective": "one of: subscriptions | leads | sales | traffic | awareness | donations | app_installs",
  "destination_url": "the exact page a click should go to — the ACTION page (signup/donate/buy), never the homepage",
  "cta": "the button verb in the section's own language (e.g. Subscribe, Donate, Get quote)",
  "audience": "who this is for, one line",
  "voice": {{"adjectives": ["3 adjectives for how THIS section speaks"], "do": "one guidance line", "dont": "one thing to avoid"}},
  "proof_points": ["up to 4 concrete, verifiable specifics from the page"],
  "languages": ["BCP-47 codes this section is in, primary first"],
  "risk_flags": ["regulated claims, prices, guarantees — anything a compliance check must watch"]
}}
RULES: destination_url must be a real URL from the links above or the section URL. If you cannot verify the true action page, use the section URL and add "destination_unverified" to risk_flags."""


def _offline_target(brand: BrandProfile, label: str, url: str,
                    action_url: Optional[str] = None) -> dict:
    objective, cta = _intent_for(f"{label} {url}")
    dest = action_url or url
    voice_adj = (brand.tone[:3] or ["clear", "trustworthy", "specific"])
    return {
        "key": slugify(label) or slugify(urlparse(url).path) or "section",
        "label": label.strip(),
        "destination_url": dest,
        "purpose": f"Advertise the {label} section of {brand.name}.",
        "objective": objective,
        "cta": cta,
        "audience": brand.audience or "",
        "voice": {"adjectives": voice_adj, "do": "", "dont": ""},
        "proof_points": [],
        "languages": list(brand.languages) or ["en"],
        "risk_flags": [] if action_url else (["destination_unverified"] if objective in
                      ("subscriptions", "donations", "sales") else []),
        "status": "auto",
        "source": "offline",
        "screenshot": None,
    }


def _coerce_llm_target(brand: BrandProfile, label: str, url: str, data: dict,
                       action_url: Optional[str]) -> dict:
    """Validate the LLM's target JSON, filling gaps and sanitising the destination."""
    base = _offline_target(brand, label, url, action_url)
    if not isinstance(data, dict):
        return base
    obj = str(data.get("objective", "")).strip().lower()
    if obj in _VALID_OBJECTIVES:
        base["objective"] = obj
    dest = str(data.get("destination_url", "")).strip()
    if dest and _same_site(urljoin(url, dest), brand.url or url):
        base["destination_url"] = urljoin(url, dest).rstrip("/")
    for k in ("purpose", "cta", "audience"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            base[k] = v.strip()
    v = data.get("voice")
    if isinstance(v, dict):
        adj = [str(x).strip() for x in (v.get("adjectives") or []) if str(x).strip()][:3]
        base["voice"] = {
            "adjectives": adj or base["voice"]["adjectives"],
            "do": str(v.get("do", "")).strip(),
            "dont": str(v.get("dont", "")).strip(),
        }
    for k in ("proof_points", "languages", "risk_flags"):
        v = data.get(k)
        if isinstance(v, list):
            base[k] = [str(x).strip() for x in v if str(x).strip()][:6]
    if not base["languages"]:
        base["languages"] = list(brand.languages) or ["en"]
    # sanity net: a conversion target still pointing at the homepage is the bug —
    # flag it so the review screen and the compliance gate catch it.
    if base["objective"] in ("subscriptions", "donations", "sales", "leads"):
        if _is_homepage(base["destination_url"], brand.url):
            if "destination_unverified" not in base["risk_flags"]:
                base["risk_flags"].append("destination_unverified")
    base["source"] = "llm"
    return base


def _is_homepage(url: Optional[str], brand_url: Optional[str]) -> bool:
    if not url:
        return True
    try:
        p = urlparse(url)
        path = p.path.strip("/")
        if not path:
            return True
        if brand_url:
            bp = urlparse(brand_url)
            if p.netloc.lower().lstrip("www.") == bp.netloc.lower().lstrip("www.") and not path:
                return True
    except Exception:
        return False
    return False


# --------------------------------------------------------------------------- #
# Build the map
# --------------------------------------------------------------------------- #
def _brand_overview_target(brand: BrandProfile) -> dict:
    return {
        "key": "brand",
        "label": "Brand overview",
        "destination_url": brand.default_landing_url or brand.url,
        "purpose": f"Awareness for {brand.name} as a whole.",
        "objective": "awareness",
        "cta": brand.default_cta or "Learn more",
        "audience": brand.audience or "",
        "voice": {"adjectives": (brand.tone[:3] or ["clear", "trustworthy", "specific"]),
                  "do": "", "dont": ""},
        "proof_points": list(brand.value_props[:4]),
        "languages": list(brand.languages) or ["en"],
        "risk_flags": [],
        "status": "auto",
        "source": "brand",
        "screenshot": None,
    }


def build_brand_map(
    brand: BrandProfile,
    *,
    router=None,
    depth: str = "balanced",
    max_targets: int = 12,
    timeout: int = 12,
    budget_s: float = 16.0,
    capture_screens: bool = False,
) -> list[dict]:
    """Return the brand map: a list of target dicts (see module docstring).

    depth: "balanced" (default) reads each section's own page; "shallow" uses the
    nav labels + resolved URLs only (fast, no per-section fetch).

    A wall-clock budget (budget_s) bounds the whole crawl so a serverless/worker
    request never times out: once it is spent, the remaining sections are added
    from their nav label + URL alone (fast, no fetch, no LLM). Never raises."""
    url = brand.url
    if not url:
        return [_brand_overview_target(brand)]
    if not urlparse(url).scheme:
        url = "https://" + url

    start = time.monotonic()
    targets: list[dict] = [_brand_overview_target(brand)]
    try:
        resp = _get(url, timeout=min(timeout, 10))
        resp.raise_for_status()
        home = BeautifulSoup(resp.text, "html.parser")
        base = str(resp.url)
    except Exception:
        return targets

    sections = discover_sections(home, base, limit=max_targets)
    # Supplement from the sitemap so JS-rendered sites (whose nav has no static <a> links)
    # still map every page — the fix for "Map site found nothing". Skipped once the time
    # budget is spent, so a tight/serverless request never adds the extra sitemap fetches.
    if len(sections) < max_targets and (time.monotonic() - start) <= budget_s:
        have = {urlparse(s["url"]).path.strip("/").lower() for s in sections}
        try:
            for s in sitemap_sections(base, limit=max_targets * 3, fetch=_get):
                k = urlparse(s["url"]).path.strip("/").lower()
                if k and k not in have:
                    sections.append(s)
                    have.add(k)
                    if len(sections) >= max_targets:
                        break
        except Exception:
            pass
    sec_timeout = min(timeout, 6)
    seen_keys = {"brand"}
    for sec in sections:
        label, sec_url = sec["label"], sec["url"]
        # once the time budget is spent, finish the rest from label + URL only,
        # so the request returns instead of exceeding a worker/edge time limit.
        over_budget = (time.monotonic() - start) > budget_s
        page_text, action_url = "", None
        if depth != "shallow" and not over_budget:
            try:
                r = _get(sec_url, timeout=sec_timeout)
                if r.ok:
                    ssoup = BeautifulSoup(r.text, "html.parser")
                    page_text = _visible_text(ssoup, limit=2800)
                    action_url = _action_link(ssoup, str(r.url))
            except Exception:
                page_text, action_url = "", None

        target: Optional[dict] = None
        if router is not None and not over_budget and (page_text or depth != "shallow"):
            try:
                links = [action_url] if action_url else []
                data = chat_fast(
                    router,
                    TARGET_INTEL_SYSTEM,
                    _target_intel_prompt(brand, label, sec_url, page_text, links),
                    max_tokens=700,
                )
                if isinstance(data, dict):
                    target = _coerce_llm_target(brand, label, sec_url, data, action_url)
            except Exception:
                target = None
        if target is None:
            target = _offline_target(brand, label, sec_url, action_url)

        key = target["key"]
        if key in seen_keys:
            key = f"{key}-{len(targets)}"
            target["key"] = key
        seen_keys.add(key)
        targets.append(target)

    if capture_screens:
        try:
            capture_screenshots(targets, timeout=timeout)
        except Exception:
            pass
    return targets


def analyze_link(brand: BrandProfile, link: str, *, router=None, timeout: int = 12) -> dict:
    """Analyse ONE pasted URL the same way a mapped section is analysed, and return
    a target ready to advertise. Used by the 'add any link' feature."""
    if not link:
        raise ValueError("no link provided")
    if not urlparse(link).scheme:
        link = "https://" + link
    label = ""
    page_text, action_url = "", None
    try:
        r = _get(link, timeout=timeout)
        r.raise_for_status()
        link = str(r.url)
        ssoup = BeautifulSoup(r.text, "html.parser")
        if ssoup.title and ssoup.title.string:
            label = re.split(r"[|\-–—:]", ssoup.title.string.strip())[0].strip()
        page_text = _visible_text(ssoup, limit=2800)
        action_url = _action_link(ssoup, link)
    except Exception:
        pass
    if not label:
        label = (urlparse(link).path.strip("/").split("/")[-1] or "Link").replace("-", " ").title()[:32]

    target = None
    if router is not None and page_text:
        try:
            links = [action_url] if action_url else []
            data = chat_fast(
                router,
                TARGET_INTEL_SYSTEM,
                _target_intel_prompt(brand, label, link, page_text, links),
                max_tokens=700,
            )
            if isinstance(data, dict):
                target = _coerce_llm_target(brand, label, link, data, action_url)
        except Exception:
            target = None
    if target is None:
        target = _offline_target(brand, label, link, action_url)
    target["status"] = "auto"
    target["added"] = "manual"
    return target


# --------------------------------------------------------------------------- #
# Screenshots — capture the look of each section (best-effort, optional)
# --------------------------------------------------------------------------- #
def capture_screenshot(url: str, *, timeout: int = 12, width: int = 1280, height: int = 800) -> Optional[bytes]:
    """A PNG screenshot of a page via Playwright, or None if a browser isn't
    available here. Never raises."""
    try:
        from playwright.sync_api import sync_playwright

        from ..netguard import assert_safe_url, chromium_args, guard_browser_context
    except Exception:
        return None
    try:
        assert_safe_url(url)   # SSRF: don't let the headless browser hit internal URLs
    except Exception:
        return None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=chromium_args())
            # every request, redirect hop and subresource is checked, not just the first URL
            ctx = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
            guard_browser_context(ctx)
            page = ctx.new_page()
            page.goto(url, timeout=timeout * 1000, wait_until="networkidle")
            png = page.screenshot(type="png")
            browser.close()
            return png
    except Exception:
        return None


def capture_screenshots(targets: list[dict], *, timeout: int = 12, limit: int = 8) -> None:
    """Attach a base64 PNG screenshot to each target in place (best-effort). Stored
    as a data URI on target['screenshot']; skipped silently when no browser."""
    import base64

    done = 0
    for t in targets:
        if done >= limit:
            break
        u = t.get("destination_url")
        if not u:
            continue
        png = capture_screenshot(u, timeout=timeout)
        if png:
            t["screenshot"] = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
            done += 1


# --------------------------------------------------------------------------- #
# Lookup helpers used by generation
# --------------------------------------------------------------------------- #
def find_target(brand: BrandProfile, focus: Optional[str]) -> Optional[dict]:
    """Resolve a focus string (a target key OR its label) to a target in the brand
    map. 'brand'/'' -> the brand-overview target if present, else None."""
    if not brand.targets:
        return None
    f = (focus or "").strip().lower()
    if not f or f == "brand":
        for t in brand.targets:
            if t.get("key") == "brand":
                return t
        return None
    for t in brand.targets:
        if t.get("key", "").lower() == f or (t.get("label", "").lower() == f):
            return t
    # loose contains match on label
    for t in brand.targets:
        if f in t.get("label", "").lower():
            return t
    return None
