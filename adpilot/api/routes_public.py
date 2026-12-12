"""Public legal pages: ``/legal``, ``/terms``, ``/privacy``, ``/cookies``,
``/accessibility``, ``/withdraw`` and ``/report``.

Each answers in the visitor's language (``?lang=`` or ``Accept-Language``) through
:func:`adpilot.public_site.respond`: per-response CSP nonce, canonical and hreflang
links, and the shared footer. ``/legal``, ``/terms``, ``/privacy``, ``/cookies`` and
``/accessibility`` are rendered by :mod:`adpilot.legal_pages` (facts filled in from the
code).

``/withdraw`` (withdrawal function, :mod:`adpilot.withdrawal`) and ``/report`` (notice
of illegal content, :mod:`adpilot.dsa_notices`) are plain HTML forms posting back to
their own path (no JavaScript needed). They are public; ``/withdraw`` reads the signed-in
user's own contracts when there is a session. POSTs are rate-limited per IP (and per
email for withdrawal statements) and pass the app's same-origin check like any other
POST. ``/withdraw/verify`` is the single-use confirmation link emailed for statements
made without signing in: its signed reference sits in the query string, so the page is
served ``Referrer-Policy: same-origin`` (never sent to another site; ``no-referrer`` would
make browsers send ``Origin: null`` with the form's POST, which the CSRF check refuses) and
``Cache-Control: no-store`` (the access log never records query strings).
"""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Optional
from urllib.parse import parse_qs

from fastapi import Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse

from .. import public_site
from .deps import new_router, optional_user, register_public_path

router = new_router(tags=["public"])
_log = logging.getLogger("adpilot.api.public")
MAX_FORM_BYTES = 32 * 1024

for _p in public_site.LEGAL_PATHS:
    register_public_path(_p)
register_public_path("/withdraw/verify")


def _legal_page(request: Request, path: str):
    """A legal content page (adpilot/legal_pages) in the visitor's language, with
    VAT-inclusive prices for the visitor's country where prices are shown."""
    from .. import legal_pages, vat_rates

    lang = public_site.content_lang(path, public_site.pick_lang(request)[0])
    inner = legal_pages.render(path, lang, country=vat_rates.visitor_country(request))
    return public_site.respond(request, path, public_site.shell(path, lang, inner))


@router.get("/terms", response_class=HTMLResponse)
def terms_page(request: Request, _u=Depends(optional_user)):
    """Terms of service (with the withdrawal instructions and the model form)."""
    return _legal_page(request, "/terms")


@router.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request, _u=Depends(optional_user)):
    """Privacy policy (GDPR Art. 13)."""
    return _legal_page(request, "/privacy")


@router.get("/legal", response_class=HTMLResponse)
def legal_notice_page(request: Request, _u=Depends(optional_user)):
    """Legal notice (imprint): e-Commerce Directive Art. 5, Cyprus Cap. 113 s. 103(1A),
    DSA Art. 11/12 points of contact."""
    return _legal_page(request, "/legal")


@router.get("/cookies", response_class=HTMLResponse)
def cookies_page(request: Request, _u=Depends(optional_user)):
    return _legal_page(request, "/cookies")


@router.get("/accessibility", response_class=HTMLResponse)
def accessibility_page(request: Request, _u=Depends(optional_user)):
    return _legal_page(request, "/accessibility")


# --------------------------------------------------------------------------- #
# forms: shared helpers
# --------------------------------------------------------------------------- #
async def _form(request: Request) -> Optional[dict]:
    """The urlencoded form body as ``{name: [values]}``; None when too large."""
    body = await request.body()
    if len(body) > MAX_FORM_BYTES:
        return None
    try:
        return parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True, max_num_fields=60)
    except ValueError:
        return None


def _one(form: dict, key: str) -> str:
    v = (form or {}).get(key) or [""]
    return v[0]


def _ip(request: Request) -> str:
    from .. import request_ctx

    return request_ctx.client_ip(request.headers, request.client.host if request.client else None)


def _allowed(*keys_limits: tuple[str, int, float]) -> bool:
    from .. import ratelimit

    ok = True
    for key, limit, window in keys_limits:
        ok = ratelimit.allow(key, limit, window) and ok
    return ok


def _lang(request: Request, form: Optional[dict] = None) -> str:
    from ..legal_texts import norm_lang

    q = (_one(form, "lang") if form else "") or ""
    if q.strip().lower() in public_site.LOCALES:
        return q.strip().lower()
    lang, _ = public_site.pick_lang(request)
    return norm_lang(lang)


def _page(request: Request, path: str, lang: str, inner: str, *, status: int = 200, title: Optional[str] = None,
          private: bool = False):
    resp = public_site.respond(request, path, public_site.shell(path, lang, inner, title=title,
                                                                 noindex=private))
    resp.status_code = status
    if private:
        resp.headers["Cache-Control"] = "no-store"
        # same-origin, not no-referrer: these pages hold forms that POST back here, and
        # under "no-referrer" browsers send "Origin: null" with a form submission, which
        # the app's CSRF check refuses (the withdrawal could not be confirmed in a real
        # browser). "same-origin" still sends nothing to any other site; our own access
        # log never records query strings or the Referer.
        resp.headers["Referrer-Policy"] = "same-origin"
    return resp


def _hash(v: str) -> str:
    return hashlib.sha256(("adpilot-rl:" + (v or "")).encode()).hexdigest()[:24]


# --------------------------------------------------------------------------- #
# /withdraw — Consumer Rights Directive Art. 11a
# --------------------------------------------------------------------------- #
_W_ERRORS = {"unknown_contract": "unknown", "already_withdrawn": "already", "not_eligible": "not_eligible",
             "no_contract": "need_one", "bad_link": "bad_link", "link_used": "link_used",
             "link_expired": "bad_link"}


def _withdraw_ctx(user: Optional[dict], lang: str) -> dict:
    """Who is asking: the signed-in user's email, whether they may withdraw for the
    account, and the account's contracts that can be withdrawn from now."""
    from .. import accounts, auth, withdrawal

    if not user or not user.get("email"):
        return {"user_email": "", "may_withdraw": False, "contracts": [], "account": None}
    may = auth.has_permission(user, "billing.plan")
    aid = accounts.current_account_id(user)
    contracts = withdrawal.eligible_contracts(aid, lang=lang) if may else []
    return {"user_email": str(user["email"]), "may_withdraw": may, "contracts": contracts, "account": aid}


@router.get("/withdraw", response_class=HTMLResponse)
def withdraw_page(request: Request, user=Depends(optional_user)):
    """The withdrawal function (Consumer Rights Directive Art. 11a): the statement form,
    pre-filled with the signed-in account's contracts that are still within 14 days."""
    from .. import legal_forms

    lang = _lang(request)
    ctx = _withdraw_ctx(user, lang)
    body = legal_forms.withdraw_form(lang, user_email=ctx["user_email"], may_withdraw=ctx["may_withdraw"],
                                     contracts=ctx["contracts"], values={"name": (user or {}).get("name") or ""})
    return _page(request, "/withdraw", lang, body, private=bool(user))


@router.post("/withdraw", response_class=HTMLResponse)
async def withdraw_submit(request: Request, user=Depends(optional_user)):
    """Make the withdrawal statement. Signed in (owner or billing permission): carried
    out at once for the selected contracts. Otherwise: recorded now and confirmed through
    a single-use link emailed to the account address."""
    from .. import legal_forms, withdrawal
    from ..legal_mail import when

    now = time.time()
    form = await _form(request)
    lang = _lang(request, form)
    if form is None:
        return _page(request, "/withdraw", lang, legal_forms.withdraw_form(lang, error=legal_forms.w(lang, "missing")),
                     status=413)
    mode = _one(form, "mode")
    name = withdrawal.clean_text(_one(form, "name"), withdrawal.MAX_NAME)
    ip = _ip(request)
    ctx = await run_in_threadpool(_withdraw_ctx, user, lang)
    values = {"name": name, "email": withdrawal.clean_text(_one(form, "email"), withdrawal.MAX_EMAIL),
              "reference": withdrawal.clean_text(_one(form, "reference"), withdrawal.MAX_REF),
              "contracts": [c for c in form.get("contract", []) if c][:20]}

    def again(key: str, status: int, **kw):
        body = legal_forms.withdraw_form(lang, user_email=ctx["user_email"], may_withdraw=ctx["may_withdraw"],
                                         contracts=ctx["contracts"], values=values,
                                         error=legal_forms.w(lang, key, **kw))
        return _page(request, "/withdraw", lang, body, status=status, private=bool(user))

    if not _allowed((f"withdraw:ip:{_hash(ip)}", 10, 3600.0)):
        return again("rate", 429)
    if mode == "account":
        if not (ctx["user_email"] and ctx["may_withdraw"]):
            return again("unknown", 403)
        if not name:
            return again("missing", 400)
        if not values["contracts"]:
            return again("need_one", 400)
        try:
            out = await run_in_threadpool(lambda: withdrawal.execute(
                ctx["account"], values["contracts"], name=name, email=ctx["user_email"], submitted_at=now,
                lang=lang, via="account"))
        except withdrawal.WithdrawalError as e:
            return again(_W_ERRORS.get(e.code, "unknown"), e.status_code)
        body = legal_forms.withdraw_done(lang, when=out["submittedAt"], email=ctx["user_email"],
                                         results=out["results"], errors=out["errors"])
        return _page(request, "/withdraw", lang, body, title=legal_forms.w(lang, "done_h"), private=True)
    # a statement without signing in (or without billing rights)
    email = values["email"].lower()
    if not name or not withdrawal.valid_email(email) or not values["reference"]:
        return again("missing", 400)
    if not _allowed((f"withdraw:email:{_hash(email)}", 3, 86400.0)):
        return again("rate", 429)
    from ..media_urls import public_origin

    origin = public_origin()
    rec = await run_in_threadpool(lambda: withdrawal.start_request(
        name=name, email=email, reference=values["reference"], lang=lang, origin=origin))
    body = legal_forms.withdraw_sent(lang, when=rec["submittedAt"] or when(now), email=email,
                                     hours=withdrawal.VERIFY_HOURS)
    return _page(request, "/withdraw", lang, body, title=legal_forms.w(lang, "sent_h"), private=True)


@router.get("/withdraw/verify", response_class=HTMLResponse)
def withdraw_verify_page(request: Request, r: str = "", s: str = "", _u=Depends(optional_user)):
    """The emailed confirmation link: shows the statement and the contracts it can
    cover, with the confirmation button. Changes nothing (a GET)."""
    from .. import legal_forms, withdrawal

    lang = _lang(request)
    title = legal_forms.w(lang, "verify_h")
    try:
        rec = withdrawal.load_request(r, s)
    except withdrawal.WithdrawalError as e:
        return _page(request, "/withdraw", lang, legal_forms.withdraw_message(lang, _W_ERRORS.get(e.code, "bad_link")),
                     status=e.status_code, title=title, private=True)
    lang = rec.get("lang") if rec.get("lang") in public_site.LOCALES else lang
    contracts = withdrawal.request_contracts(rec)
    body = legal_forms.withdraw_verify(lang, name=rec["name"], when=rec["submittedAt"], rid=r, sig=s,
                                       contracts=contracts,
                                       checked=withdrawal.preselected(rec.get("reference") or "", contracts))
    return _page(request, "/withdraw", lang, body, title=title, private=True)


@router.post("/withdraw/verify", response_class=HTMLResponse)
async def withdraw_verify_submit(request: Request, _u=Depends(optional_user)):
    from .. import legal_forms, withdrawal

    form = await _form(request) or {}
    lang = _lang(request, form)
    title = legal_forms.w(lang, "verify_h")
    if not _allowed((f"withdraw:ip:{_hash(_ip(request))}", 10, 3600.0)):
        return _page(request, "/withdraw", lang, legal_forms.withdraw_message(lang, "rate"), status=429,
                     title=title, private=True)
    rid, sig = _one(form, "r"), _one(form, "s")
    ids = [c for c in form.get("contract", []) if c][:20]
    try:
        out = await run_in_threadpool(lambda: withdrawal.confirm_request(rid, sig, ids))
    except withdrawal.WithdrawalError as e:
        if e.code == "need_one":            # nothing ticked: the same page again, with the reason
            rec = await run_in_threadpool(lambda: withdrawal.load_request(rid, sig))
            lang = rec.get("lang") if rec.get("lang") in public_site.LOCALES else lang
            contracts = await run_in_threadpool(lambda: withdrawal.request_contracts(rec))
            body = legal_forms.withdraw_verify(lang, name=rec["name"], when=rec["submittedAt"], rid=rid, sig=sig,
                                               contracts=contracts, error=legal_forms.w(lang, "need_one"))
            return _page(request, "/withdraw", lang, body, status=400, title=title, private=True)
        return _page(request, "/withdraw", lang, legal_forms.withdraw_message(lang, _W_ERRORS.get(e.code, "bad_link")),
                     status=e.status_code, title=title, private=True)
    if out.get("needs_review"):
        return _page(request, "/withdraw", lang, legal_forms.withdraw_message(lang, "review_p", when=out["submittedAt"]),
                     title=legal_forms.w(lang, "review_h"), private=True)
    body = legal_forms.withdraw_done(lang, when=out["submittedAt"], email=out.get("email") or "",
                                     results=out["results"], errors=out["errors"])
    return _page(request, "/withdraw", lang, body, title=legal_forms.w(lang, "done_h"), private=True)


# --------------------------------------------------------------------------- #
# /report — Digital Services Act Art. 16
# --------------------------------------------------------------------------- #
@router.get("/report", response_class=HTMLResponse)
def report_page(request: Request, _u=Depends(optional_user)):
    """Notice of illegal content (Digital Services Act Art. 16)."""
    from .. import legal_forms

    lang = _lang(request)
    return _page(request, "/report", lang, legal_forms.report_form(lang))


@router.post("/report", response_class=HTMLResponse)
async def report_submit(request: Request, _u=Depends(optional_user)):
    from .. import dsa_notices, legal_forms

    form = await _form(request)
    lang = _lang(request, form)
    if form is None:
        return _page(request, "/report", lang, legal_forms.report_form(lang, error=legal_forms.r(lang, "missing")),
                     status=413)
    values = {k: _one(form, k) for k in ("url", "reason", "category", "name", "email")}
    values["good_faith"] = _one(form, "good_faith") in ("1", "on", "yes", "true")
    ip = _ip(request)
    if not _allowed((f"report:ip:{_hash(ip)}", 10, 3600.0)):
        return _page(request, "/report", lang, legal_forms.report_form(lang, values=values,
                                                                       error=legal_forms.r(lang, "rate")), status=429)
    try:
        rec = await run_in_threadpool(lambda: dsa_notices.submit(
            url=values["url"], reason=values["reason"], category=values["category"], name=values["name"],
            email=values["email"], good_faith=values["good_faith"], lang=lang, ip_hash=_hash(ip)))
    except dsa_notices.NoticeError as e:
        key = "good_faith_req" if e.code == "good_faith" else "missing"
        return _page(request, "/report", lang, legal_forms.report_form(lang, values=values,
                                                                       error=legal_forms.r(lang, key)), status=400)
    body = legal_forms.report_done(lang, ref=rec["id"], when=rec["submittedAt"], email=rec["email"])
    return _page(request, "/report", lang, body, title=legal_forms.r(lang, "done_h"), private=True)
