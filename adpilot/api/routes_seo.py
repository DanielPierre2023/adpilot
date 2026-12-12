"""Crawler files: ``/robots.txt`` and ``/sitemap.xml``.

The sitemap lists every public page in every language its body exists in
(:data:`adpilot.public_site.PAGES`), each with its ``hreflang`` alternates and an
``x-default``. Placeholder pages (:data:`adpilot.public_site.STUB_PATHS`, served
``noindex``) stay out until they are written. Sitemap URLs must be absolute, so the
sitemap needs ``ADPILOT_PUBLIC_ORIGIN``; without it ``/sitemap.xml`` answers 404 and
``robots.txt`` names no sitemap. Neither route reads account data.
"""
from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from fastapi import Depends
from fastapi.responses import PlainTextResponse, Response

from .. import public_site
from ..media_urls import public_origin
from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["public"])
register_public_path("/robots.txt")
register_public_path("/sitemap.xml")

# app surfaces and one-off links: never useful in a search index
DISALLOW: tuple[str, ...] = ("/app", "/admin", "/api/", "/auth/", "/m/", "/review", "/gallery/")
_CACHE = {"Cache-Control": "public, max-age=3600"}


def sitemap_paths() -> list[str]:
    """Public, indexable pages in a stable order (landing first)."""
    paths = [p for p in public_site.PAGES if p not in public_site.STUB_PATHS]
    return sorted(paths, key=lambda p: (p != "/", p))


def robots_txt(origin: str = "") -> str:
    lines = ["User-agent: *", "Allow: /"]
    lines += [f"Disallow: {p}" for p in DISALLOW]
    if origin:
        lines += ["", f"Sitemap: {origin}/sitemap.xml"]
    return "\n".join(lines) + "\n"


def sitemap_xml(origin: str) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path in sitemap_paths():
        langs = public_site.PAGES[path]
        alternates = [f'    <xhtml:link rel="alternate" hreflang="{code}" '
                      f'href={quoteattr(origin + public_site.page_url(path, code))}/>' for code in langs]
        alternates.append(f'    <xhtml:link rel="alternate" hreflang="x-default" '
                          f'href={quoteattr(origin + public_site.page_url(path))}/>')
        for code in langs:
            out.append("  <url>")
            out.append(f"    <loc>{escape(origin + public_site.page_url(path, code))}</loc>")
            out.extend(alternates)
            out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots(_u=Depends(optional_user)):
    return PlainTextResponse(robots_txt(public_origin()), headers=_CACHE)


@router.get("/sitemap.xml")
def sitemap(_u=Depends(optional_user)):
    origin = public_origin()
    if not origin:
        return Response("sitemap needs ADPILOT_PUBLIC_ORIGIN\n", status_code=404, media_type="text/plain")
    return Response(sitemap_xml(origin), media_type="application/xml", headers=_CACHE)
