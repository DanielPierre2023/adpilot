"""Public legal pages: ``/legal``, ``/terms``, ``/privacy``, ``/cookies``,
``/accessibility``, ``/withdraw`` and ``/report``.

Each answers in the visitor's language (``?lang=`` or ``Accept-Language``) through
:func:`adpilot.public_site.respond`: per-response CSP nonce, canonical and hreflang
links, and the shared footer. ``/terms`` and ``/privacy`` serve their HTML files;
the others are :func:`adpilot.public_site.stub_page` until their own pages exist.
All of them are public and read no account data.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse

from .. import public_site
from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["public"])
_HERE = Path(__file__).parent

for _p in public_site.LEGAL_PATHS:
    register_public_path(_p)


def _file(name: str) -> str:
    try:
        return (_HERE / name).read_text(encoding="utf-8")
    except Exception:
        return "<!doctype html><html lang=\"en\"><head><title>AdPilot</title></head><body><h1>AdPilot</h1></body></html>"


@router.get("/terms", response_class=HTMLResponse)
def terms_page(request: Request, _u=Depends(optional_user)):
    return public_site.respond(request, "/terms", _file("terms.html"))


@router.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request, _u=Depends(optional_user)):
    return public_site.respond(request, "/privacy", _file("privacy.html"))


@router.get("/legal", response_class=HTMLResponse)
def legal_notice_page(request: Request, _u=Depends(optional_user)):
    """Legal notice (imprint): e-Commerce Directive Art. 5, Cyprus Cap. 113 s. 103(1A)."""
    return public_site.stub_response(request, "/legal")


@router.get("/cookies", response_class=HTMLResponse)
def cookies_page(request: Request, _u=Depends(optional_user)):
    return public_site.stub_response(request, "/cookies")


@router.get("/accessibility", response_class=HTMLResponse)
def accessibility_page(request: Request, _u=Depends(optional_user)):
    return public_site.stub_response(request, "/accessibility")


@router.get("/withdraw", response_class=HTMLResponse)
def withdraw_page(request: Request, _u=Depends(optional_user)):
    """The withdrawal function (Consumer Rights Directive Art. 11a)."""
    return public_site.stub_response(request, "/withdraw")


@router.get("/report", response_class=HTMLResponse)
def report_page(request: Request, _u=Depends(optional_user)):
    """Notice of illegal content (Digital Services Act Art. 16)."""
    return public_site.stub_response(request, "/report")
