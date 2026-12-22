"""Source-bound search. Only fixed public pages are fetched. Query text stays local."""

import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote

from bs4 import BeautifulSoup
from .. import netguard

SOURCES = {
    "google": (
        "Places API (New)",
        "https://developers.google.com/maps/documentation/places/web-service/text-search",
    ),
    "openai": ("Codex skills · rolling", "https://developers.openai.com/codex/skills/"),
    "anthropic": (
        "Claude Code plugins · rolling",
        "https://code.claude.com/docs/en/plugins",
    ),
    "python": ("Python 3.12", "https://docs.python.org/3.12/library/html.parser.html"),
    "playwright": (
        "Playwright Python · rolling",
        "https://playwright.dev/python/docs/intro",
    ),
}
# Fixed aliases accommodate canonical URL moves. Never follow a server-supplied URL.
CANONICAL = {
    "openai": ["https://learn.chatgpt.com/docs/build-skills"],
    "anthropic": ["https://code.claude.com/docs/en/plugins/overview"],
}


def search(provider, query):
    version, origin = SOURCES[provider]
    now = datetime.now(timezone.utc)
    result = {
        "provider": provider,
        "provider_version": version,
        "source": origin,
        "retrieved_at": None,
        "status": "unverified",
        "freshness": "unknown",
        "warning": "Source unavailable",
        "results": [],
        "content_type": "untrusted_reference",
    }
    try:
        deadline = time.monotonic() + 6
        for url in [origin, *CANONICAL.get(provider, [])]:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return result
            response = netguard.safe_get(
                url,
                follow_redirects=False,
                timeout=min(4, remaining),
                deadline=remaining,
                max_bytes=2500000,
            )
            if response.status_code not in (301, 302, 307, 308):
                break
        if response.status_code != 200 or "text/html" not in response.headers.get(
            "content-type", ""
        ):
            return result
        soup = BeautifulSoup(response.text, "html.parser")
        article = (
            soup.select_one("article")
            or soup.select_one("main")
            or soup.select_one('[role="main"]')
        )
        if not article:
            return result
        for elem in article.select(
            "script,style,form,nav,aside,button,template,[hidden]"
        ):
            elem.decompose()
        terms = set(re.findall(r"\w+", query.casefold()))
        hits = []
        heading = ""
        anchor = ""
        for tag in article.find_all(["h1", "h2", "h3", "h4", "p", "li", "dd"]):
            line = " ".join(tag.stripped_strings)
            if tag.name.startswith("h"):
                heading = line[:130]
                parent = tag.find_parent("section")
                anchor = tag.get("id") or (parent.get("id") if parent else "") or ""
                continue
            if len(line) < 20 or (tag.name == "li" and tag.find("p")):
                continue
            score = len(
                terms.intersection(
                    re.findall(r"\w+", (heading + " " + line).casefold())
                )
            )
            if score and anchor:
                hits.append(
                    (score, heading, url + "#" + quote(anchor, safe="-_."), line[:440])
                )
        seen = set()
        for score, title, link, excerpt in sorted(hits, key=lambda x: -x[0]):
            if excerpt not in seen:
                result["results"].append(
                    {"section": title, "section_url": link, "excerpt": excerpt}
                )
                seen.add(excerpt)
            if len(seen) == 5:
                break
        result.update(
            source=url, retrieved_at=now.isoformat(), warning="Publication date unknown"
        )
        if seen:
            result["status"] = "source_matched"
        else:
            result["warning"] = "No matching anchored section"
        modified = response.headers.get("last-modified")
        if modified and seen:
            try:
                date = parsedate_to_datetime(modified)
                age = (now - date).days
                if age >= 0:
                    result.update(
                        last_modified=date.isoformat(),
                        freshness="stale" if age > 90 else "recent",
                        warning="Source older than 90 days" if age > 90 else None,
                    )
            except (TypeError, ValueError, OverflowError):
                pass
        return result
    except Exception:
        return {
            **result,
            "results": [],
            "status": "unverified",
            "warning": "Source unavailable",
        }
