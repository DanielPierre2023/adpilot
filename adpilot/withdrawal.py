"""The withdrawal function (Consumer Rights Directive 2011/83/EU Art. 11a, inserted by
Directive (EU) 2023/2673): withdraw from a contract online within 14 days.

Contracts (:func:`list_contracts`) are what an account bought through Stripe Checkout:

* each subscription (a plan, or a recurring extra brand / seat) — concluded when Stripe
  created it (``stripe_subscriptions`` record ``created``);
* each one-time purchase (credit or publish pack) — concluded at the Checkout Session
  (``stripe_payments`` record ``created``).

A contract can be withdrawn from while it is live and the statement is submitted no
later than 14 days after it was concluded (Art. 9). The statement's submission time is
what counts (Art. 11a(5)): an emailed confirmation step later does not move it.

What a withdrawal does (:func:`execute`), once per contract (a store counter claims
it; the record ``withdrawals``/<contract> is the durable proof):

* subscription: refund the UNUSED share of every paid invoice of that subscription —
  ``amount paid × (period end − submission) / (period end − period start)``, rounded
  down to the cent — then cancel it immediately without proration. The service was
  requested to start at once, so the consumer pays for the share of the period that
  had elapsed when they withdrew (Art. 14(3)). The ``customer.subscription.deleted``
  webhook then moves the account to Free (and ends its recurring add-ons), exactly as
  for any other cancellation;
* credit / publish pack: the unused share is ``min(units not yet clawed back, the
  account's purchased balance)``. Those units are taken back (ledger kind
  ``chargeback``, idempotent per reference) and ``amount × unused / units`` is
  refunded. ``clawedBack`` on the payment record is raised to match, so the
  ``charge.refunded`` webhook claws back nothing more.

Refunds go through Stripe with deterministic idempotency keys, and the computed plan is
stored before anything is changed, so a retry after a failure repeats the same amounts
and never refunds twice. Nothing here trusts the browser for amounts or account ids.

Statements sent without signing in (:func:`start_request`) are recorded at once under
the platform account (``withdrawal_requests``) and acknowledged by email with a signed,
single-use link (72 hours) to the address given. Opening it and confirming carries out
the withdrawal for the account whose OWNER has that email address; without such an
account, or without an eligible contract, the statement is forwarded to the operator
(``company.EMAIL``) to handle by hand. This keeps someone who only knows an email
address from cancelling another person's subscription.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import math
import re
import secrets
import time
from typing import Iterable, Optional

from . import company

_log = logging.getLogger("adpilot.withdrawal")

WINDOW_DAYS = 14
WINDOW_S = WINDOW_DAYS * 86400
VERIFY_HOURS = 72
WITHDRAWALS = "withdrawals"
CLAIMS = "withdrawal_claims"
REQUESTS = "withdrawal_requests"
MAX_NAME, MAX_EMAIL, MAX_REF = 120, 200, 300
_EMAIL_RE = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")
_ID_RE = re.compile(r"^[A-Za-z0-9_]{3,128}$")
_RID_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


class WithdrawalError(Exception):
    def __init__(self, code: str, status_code: int = 400, detail: str = ""):
        super().__init__(detail or code)
        self.code, self.status_code, self.detail = code, status_code, detail or code


def _store():
    from .store import get_store

    return get_store()


def _sb():
    from .payments import stripe_billing

    return stripe_billing


def _platform() -> str:
    from .store.records import PLATFORM

    return PLATFORM


# --------------------------------------------------------------------------- #
# input checks
# --------------------------------------------------------------------------- #
def clean_text(v, limit: int) -> str:
    """One line of plain text: control characters removed, whitespace collapsed."""
    s = "".join(ch if (ch.isprintable() or ch == " ") else " " for ch in str(v or ""))
    return " ".join(s.split())[:limit]


def valid_email(v: str) -> bool:
    return bool(_EMAIL_RE.match(v or "")) and len(v) <= MAX_EMAIL


# --------------------------------------------------------------------------- #
# contracts
# --------------------------------------------------------------------------- #
def _label(lang: str, rec: dict, kind: str) -> str:
    from . import entitlements as ent
    from .legal_mail import item_label

    if kind == "plan":
        p = ent.PLANS.get(rec.get("plan") or "", {})
        return item_label(lang, kind="plan", plan_name=p.get("name") or str(rec.get("plan") or ""),
                          interval=rec.get("interval") or "month")
    if kind == "addon_sub":
        names = []
        for it in rec.get("items") or []:
            a = (it.get("item") or "").split(":", 1)
            if a[0] == "addon" and a[1] in ent.ADDONS:
                names.append(item_label(lang, kind="addon", grants=ent.ADDONS[a[1]]["grants"],
                                        quantity=int(it.get("quantity") or 1)))
        return ", ".join(names) or "AdPilot"
    a = ent.ADDONS.get(rec.get("addon") or "", {})
    return item_label(lang, kind="addon", grants=a.get("grants", ""), units=int(rec.get("units") or 0),
                      quantity=int(rec.get("quantity") or 1))


def withdrawal_record(aid: str, contract_id: str) -> Optional[dict]:
    return _store().get_record(WITHDRAWALS, contract_id, aid) or None


def _state(aid: str, cid: str, at: float, deadline: int) -> tuple[bool, bool]:
    """``(withdrawn, timely)``: a statement already recorded (done or in progress), and
    whether a statement made at ``at`` is in time. A statement whose processing failed
    stays timely by its own submission time, so carrying it out can be retried."""
    rec = withdrawal_record(aid, cid) or {}
    st = rec.get("status")
    if st in ("done", "processing"):
        return True, False
    if st == "failed":
        return False, float(rec.get("submittedEpoch") or at) <= deadline
    return False, at <= deadline


def list_contracts(account_id: str, *, at: Optional[float] = None, lang: str = "en") -> list[dict]:
    """The account's Stripe contracts, newest first: ``{id, type, label, concluded,
    deadline, eligible, withdrawn}`` (epoch seconds). ``eligible`` is judged at ``at``
    (the statement's submission time; now by default)."""
    sb = _sb()
    aid = sb._norm(account_id)
    at = float(at if at is not None else time.time())
    s = _store()
    out: list[dict] = []
    for r in s.list_records(sb.SUBS, aid, limit=200):
        sid = str(r.get("id") or "")
        concluded = int(r.get("created") or r.get("firstSeen") or 0)
        if not _ID_RE.match(sid) or not concluded:
            continue
        kind = "plan" if r.get("kind") == "plan" else "addon_sub"
        w, timely = _state(aid, sid, at, concluded + WINDOW_S)
        live = r.get("status") in sb.LIVE_STATUSES
        out.append({"id": sid, "type": "subscription", "label": _label(lang, r, kind), "concluded": concluded,
                    "deadline": concluded + WINDOW_S, "withdrawn": w, "eligible": bool(live and not w and timely)})
    for r in s.list_records(sb.PAYMENTS, aid, limit=200):
        pi = str(r.get("id") or "")
        concluded = int(r.get("created") or 0)
        if not _ID_RE.match(pi) or not concluded:
            continue
        w, timely = _state(aid, pi, at, concluded + WINDOW_S)
        rec = withdrawal_record(aid, pi) or {}
        left = int(r.get("units") or 0) - int(r.get("clawedBack") or 0)
        resumable = rec.get("status") == "failed" and rec.get("clawedBack")      # units taken, refund pending
        out.append({"id": pi, "type": "purchase", "label": _label(lang, r, "pack"), "concluded": concluded,
                    "deadline": concluded + WINDOW_S, "withdrawn": w,
                    "eligible": bool((left > 0 or resumable) and not w and timely)})
    out.sort(key=lambda c: -c["concluded"])
    return out


def eligible_contracts(account_id: str, *, at: Optional[float] = None, lang: str = "en") -> list[dict]:
    return [c for c in list_contracts(account_id, at=at, lang=lang) if c["eligible"]]


# --------------------------------------------------------------------------- #
# refund plans
# --------------------------------------------------------------------------- #
def _unused_share(start, end, at: float) -> float:
    try:
        start, end = float(start), float(end)
    except (TypeError, ValueError):
        return 1.0                              # period unknown: refund in full (in the consumer's favour)
    if end <= start:
        return 1.0
    return max(0.0, min(1.0, (end - at) / (end - start)))


def plan_subscription_refund(aid: str, sid: str, at: float) -> list[dict]:
    """``[{invoice, paymentIntent, amountPaid, refund, currency}]`` for a subscription
    withdrawn at ``at``."""
    sb = _sb()
    out = []
    for inv in _store().list_records(sb.INVOICES, aid, where={"subscription": sid}, limit=50):
        paid = int(inv.get("amountPaid") or 0)
        if paid <= 0:
            continue
        refund = int(math.floor(paid * _unused_share(inv.get("periodStart"), inv.get("periodEnd"), at) + 1e-9))
        out.append({"invoice": inv["id"], "paymentIntent": inv.get("paymentIntent"), "amountPaid": paid,
                    "refund": max(0, min(paid, refund)), "currency": inv.get("currency") or "eur"})
    return out


def plan_purchase_refund(aid: str, pi: str) -> dict:
    """``{units, unused, refund, grants, currency}`` for a one-time purchase."""
    sb = _sb()
    from . import entitlements as ent

    pay = _store().get_record(sb.PAYMENTS, pi, aid) or {}
    units = int(pay.get("units") or 0)
    left = max(0, units - int(pay.get("clawedBack") or 0))
    fld = {"credits": "purchasedRemaining", "publishes": "publishesPurchasedRemaining"}.get(pay.get("grants"))
    have = int(_store().get_counters(ent.BAL, ent.BAL_RID, aid).get(fld, 0) or 0) if fld else 0
    unused = max(0, min(left, have))
    amount = int(pay.get("amountTotal") or 0)
    refund = int(math.floor(amount * unused / units)) if units and amount > 0 else 0
    return {"units": units, "unused": unused, "refund": max(0, min(amount, refund)),
            "grants": pay.get("grants"), "currency": "eur", "amountTotal": amount}


# --------------------------------------------------------------------------- #
# carrying it out
# --------------------------------------------------------------------------- #
def _payment_intent_for(inv_id: str) -> Optional[str]:
    """The PaymentIntent that paid an invoice, looked up when the webhook payload
    didn't carry it (InvoicePayment, API 2025-03-31.basil and later)."""
    sb = _sb()
    res = sb._call(sb._client().v1.invoice_payments.list, params={"invoice": inv_id, "limit": 10})
    for p in (res or {}).get("data") or []:
        if p.get("status") not in (None, "paid"):
            continue
        pi = (p.get("payment") or {}).get("payment_intent")
        if isinstance(pi, dict):
            pi = pi.get("id")
        if pi and _ID_RE.match(str(pi)):
            return pi
    return None


def _refund(aid: str, cid: str, pi: str, amount: int, key: str) -> str:
    sb = _sb()
    r = sb._call(sb._client().v1.refunds.create,
                 params={"payment_intent": pi, "amount": int(amount), "reason": "requested_by_customer",
                         "metadata": {"accountId": aid, "withdrawal": cid}},
                 options={"idempotency_key": key})
    return str((r or {}).get("id") or "")


def _save(aid: str, cid: str, rec: dict) -> dict:
    data = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(WITHDRAWALS, cid, data, aid)


def _carry_out(aid: str, contract: dict, rec: dict) -> dict:
    """Refund and cancel one contract, resuming from ``rec`` (a previous attempt)."""
    sb = _sb()
    if not sb.configured():
        raise sb.NotConfigured("payments are not configured")
    cid = contract["id"]
    at = float(rec["submittedEpoch"])
    if contract["type"] == "subscription":
        plan = rec.get("plan")
        if plan is None:
            plan = rec["plan"] = plan_subscription_refund(aid, cid, at)
            _save(aid, cid, rec)
        for step in plan:
            if step.get("refundId") or step["refund"] <= 0:
                continue
            pi = step.get("paymentIntent") or _payment_intent_for(step["invoice"])
            if not pi:
                raise sb.ProviderError(f"no payment found for invoice {step['invoice']}")
            step["paymentIntent"] = pi
            step["refundId"] = _refund(aid, cid, pi, step["refund"], f"adpilot-withdraw-{cid}-{step['invoice']}")
            _save(aid, cid, rec)
        if not rec.get("cancelled"):
            sb._call(sb._client().v1.subscriptions.cancel, cid, params={"prorate": False},
                     options={"idempotency_key": f"adpilot-withdraw-cancel-{cid}"})
            rec["cancelled"] = True
        rec["refundCents"] = sum(int(s["refund"]) for s in plan)
        rec["currency"] = (plan[0]["currency"] if plan else "eur")
        return rec
    # one-time purchase
    from . import entitlements as ent

    plan = rec.get("plan")
    if plan is None:
        plan = rec["plan"] = plan_purchase_refund(aid, cid)
        _save(aid, cid, rec)
    if plan["unused"] and not rec.get("clawedBack"):
        ent.grant(aid, plan["grants"], -int(plan["unused"]), kind="chargeback", ref=f"withdraw:{cid}",
                  actor="withdrawal", note="withdrawal: unused units of the purchase")
        pay = _store().get_record(sb.PAYMENTS, cid, aid) or {}
        pay["clawedBack"] = int(pay.get("clawedBack") or 0) + int(plan["unused"])
        pay["withdrawn"] = True
        for k in ("id", "accountId", "updatedAt"):
            pay.pop(k, None)
        _store().put_record(sb.PAYMENTS, cid, pay, aid)
        rec["clawedBack"] = True
        _save(aid, cid, rec)
    if plan["refund"] > 0 and not rec.get("refundId"):
        rec["refundId"] = _refund(aid, cid, cid, plan["refund"], f"adpilot-withdraw-{cid}")
    rec["cancelled"] = True
    rec["refundCents"] = int(plan["refund"])
    rec["currency"] = plan.get("currency") or "eur"
    return rec


def execute(account_id: str, contract_ids: Iterable[str], *, name: str, email: str, submitted_at: float,
            lang: str = "en", via: str = "account", reference: str = "", send_ack: bool = True) -> dict:
    """Withdraw from ``contract_ids`` of ``account_id`` (each must be one of the
    account's contracts and eligible at ``submitted_at``). Records every statement,
    acknowledges it by email (unless ``send_ack`` is False: the email flow already
    did), carries it out and emails the result. Returns ``{results: [...], errors}``.
    Raises WithdrawalError when nothing can be withdrawn."""
    from . import legal_mail

    sb = _sb()
    aid = sb._norm(account_id)
    ids = [str(c) for c in contract_ids if c]
    if not ids:
        raise WithdrawalError("no_contract", 400)
    known = {c["id"]: c for c in list_contracts(aid, at=submitted_at, lang=lang)}
    chosen = []
    for cid in dict.fromkeys(ids):
        c = known.get(cid)
        if not c:
            raise WithdrawalError("unknown_contract", 404)
        if c["withdrawn"]:
            raise WithdrawalError("already_withdrawn", 409)
        if not c["eligible"]:
            raise WithdrawalError("not_eligible", 410)
        chosen.append(c)
    s = _store()
    claimed = []
    for c in chosen:
        n = int(s.add_counter(CLAIMS, c["id"], "n", 1, aid))
        if n != 1:
            prev = s.get_record(WITHDRAWALS, c["id"], aid) or {}
            if prev.get("status") != "failed":
                for cc in claimed:              # give back what this call claimed
                    s.set_counter(CLAIMS, cc["id"], "n", 0, aid)
                raise WithdrawalError("already_withdrawn", 409)
        claimed.append(c)
    iso = legal_mail.when(submitted_at)
    recs = {}
    for c in claimed:
        prev = s.get_record(WITHDRAWALS, c["id"], aid) or {}
        rec = {k: v for k, v in prev.items() if k not in ("id", "accountId", "updatedAt")}
        if prev.get("status") == "failed":          # a retry: the first statement's time stands
            rec.update({"status": "processing", "retriedAt": time.time()})
        else:
            rec.update({"contract": c["id"], "type": c["type"], "label": c["label"], "name": name,
                        "email": email, "reference": reference, "submittedAt": iso,
                        "submittedEpoch": float(submitted_at), "concluded": c["concluded"], "via": via,
                        "lang": lang, "status": "processing", "startedAt": time.time()})
        recs[c["id"]] = _save(aid, c["id"], rec)
    if send_ack:
        subj, text = legal_mail.withdrawal_ack(lang, name=name, email=email, contracts=[c["label"] for c in claimed],
                                               submitted_at=submitted_at, reference=reference)
        _mail(email, subj, text, f"adpilot-withdraw-ack-{aid}-{int(submitted_at)}")
    results, errors = [], []
    for c in claimed:
        rec = recs[c["id"]]
        try:
            rec = _carry_out(aid, c, rec)
            rec.update({"status": "done", "completedAt": time.time()})
            _save(aid, c["id"], rec)
            results.append({"contract": c["label"], "id": c["id"], "refund_cents": rec.get("refundCents", 0),
                            "currency": rec.get("currency") or "eur"})
        except Exception as e:
            detail = getattr(e, "detail", None) or type(e).__name__
            _log.error("withdrawal %s of %s failed: %s", c["id"], aid, str(detail)[:200])
            rec.update({"status": "failed", "error": str(detail)[:300]})
            _save(aid, c["id"], rec)
            s.set_counter(CLAIMS, c["id"], "n", 0, aid)          # a retry may resume it
            errors.append(c["id"])
    if results:
        subj, text = legal_mail.withdrawal_result(lang, submitted_at=submitted_at, outcomes=results)
        _mail(email, subj, text, f"adpilot-withdraw-done-{aid}-{int(submitted_at)}")
    if errors:
        _notify_operator(f"withdrawal needs attention: account {aid}, contracts {', '.join(errors)}",
                         f"Submitted {iso} by {name} <{email}>. Automatic processing failed; finish the "
                         "refund and cancellation in Stripe within 14 days of the statement.")
    return {"results": results, "errors": errors, "submittedAt": iso, "email": email}


def _mail(to: str, subject: str, text: str, key: str) -> bool:
    try:
        from . import email

        return bool(email.send(to, subject, text, idempotency_key=key))
    except Exception as e:
        _log.warning("withdrawal email failed: %s", type(e).__name__)
        return False


def _notify_operator(subject: str, text: str) -> None:
    _mail(company.EMAIL, "[AdPilot] " + subject, text, "adpilot-op-" + hashlib.sha256(
        (subject + text).encode()).hexdigest()[:32])


# --------------------------------------------------------------------------- #
# statements sent without signing in
# --------------------------------------------------------------------------- #
def _key() -> bytes:
    from .auth import _secret

    return hashlib.sha256(b"adpilot-withdrawal:" + _secret()).digest()


def sign(rid: str) -> str:
    return hmac.new(_key(), f"withdraw:{rid}".encode(), hashlib.sha256).hexdigest()[:40]


def start_request(*, name: str, email: str, reference: str, lang: str, origin: str) -> dict:
    """Record a statement made without signing in and email its acknowledgement with
    the confirmation link. Returns the request record (``submittedAt`` = now)."""
    from . import legal_mail

    now = time.time()
    rid = secrets.token_urlsafe(24)
    rec = {"name": name, "email": email.lower(), "reference": reference, "lang": lang,
           "submittedEpoch": now, "submittedAt": legal_mail.when(now), "status": "pending_email",
           "expires": now + VERIFY_HOURS * 3600}
    origin = (origin or "").rstrip("/")
    if not origin.startswith("https://") and not origin.startswith("http://"):
        origin = ""
    if not origin:                  # no public origin to link to: the operator handles it by hand
        rec["status"] = "needs_review"
    _store().put_record(REQUESTS, rid, rec, _platform())
    # The signed reference is the one token this app puts in a URL: it only confirms a
    # statement already recorded, works once, expires after VERIFY_HOURS, and the page it
    # opens is served no-store / no-referrer (the access log never records queries).
    url = f"{origin}/withdraw/verify?r={rid}&s={sign(rid)}&lang={lang}" if origin else ""
    subj, text = legal_mail.withdrawal_ack(lang, name=name, email=email, contracts=[], submitted_at=now,
                                           reference=reference, verify_url=url, verify_hours=VERIFY_HOURS)
    _mail(email, subj, text, f"adpilot-withdraw-req-{rid}")
    if not origin:
        _notify_operator("withdrawal statement to handle by hand",
                         f"Submitted {rec['submittedAt']} by {name} <{email}> (language {lang}). Contract "
                         f"reference: {reference or '-'}. ADPILOT_PUBLIC_ORIGIN is not set, so no confirmation "
                         "link could be sent: verify the sender and carry out the withdrawal in Stripe.")
    rec["id"] = rid
    return rec


def load_request(rid: str, sig: str) -> dict:
    """The pending request behind a confirmation link; WithdrawalError when the link is
    forged, used or expired."""
    if not _RID_RE.match(rid or "") or not hmac.compare_digest(sign(rid), str(sig or "")[:64]):
        raise WithdrawalError("bad_link", 404)
    rec = _store().get_record(REQUESTS, rid, _platform())
    if not rec:
        raise WithdrawalError("bad_link", 404)
    if rec.get("status") != "pending_email":
        raise WithdrawalError("link_used", 410)
    if time.time() > float(rec.get("expires") or 0):
        raise WithdrawalError("link_expired", 410)
    return rec


def account_for_email(email: str) -> Optional[str]:
    """The account whose OWNER signs in with ``email`` (never a member's)."""
    from .users import get_user

    u = get_user(email) or {}
    if u.get("role") != "owner" or not u.get("accountId"):
        return None
    return str(u["accountId"]).strip().lower()


def request_contracts(rec: dict) -> list[dict]:
    aid = account_for_email(rec.get("email") or "")
    if not aid:
        return []
    return eligible_contracts(aid, at=float(rec["submittedEpoch"]), lang=rec.get("lang") or "en")


def confirm_request(rid: str, sig: str, contract_ids: Iterable[str]) -> dict:
    """Carry out a statement made without signing in, once its link is confirmed.
    Single use. Without a matching owner account or eligible contract the statement
    goes to the operator (``needs_review``)."""
    from . import legal_mail

    rec = load_request(rid, sig)
    s = _store()
    if int(s.add_counter(CLAIMS, f"req:{rid}", "n", 1, _platform())) != 1:
        raise WithdrawalError("link_used", 410)
    lang = rec.get("lang") or "en"
    aid = account_for_email(rec["email"])
    eligible = {c["id"] for c in request_contracts(rec)}
    ids = [c for c in contract_ids if c in eligible]
    base = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    if not aid or not ids:
        base.update({"status": "needs_review", "confirmedAt": time.time(), "account": aid})
        s.put_record(REQUESTS, rid, base, _platform())
        _notify_operator("withdrawal statement to handle by hand",
                         f"Submitted {rec['submittedAt']} by {rec['name']} <{rec['email']}> "
                         f"(language {lang}). Contract reference: {rec.get('reference') or '-'}. "
                         f"Account: {aid or 'no owner account with this email'}. No eligible contract was "
                         "selected or found automatically. The statement is timely if it was submitted "
                         "within 14 days of the contract; reply on a durable medium.")
        subj, text = legal_mail.withdrawal_result(lang, submitted_at=rec["submittedEpoch"], outcomes=[],
                                                  needs_review=True)
        _mail(rec["email"], subj, text, f"adpilot-withdraw-review-{rid}")
        return {"results": [], "errors": [], "needs_review": True, "submittedAt": rec["submittedAt"],
                "email": rec["email"]}
    base.update({"status": "confirmed", "confirmedAt": time.time(), "account": aid, "contracts": ids})
    s.put_record(REQUESTS, rid, base, _platform())
    out = execute(aid, ids, name=rec["name"], email=rec["email"], submitted_at=float(rec["submittedEpoch"]),
                  lang=lang, via="email_link", reference=rec.get("reference") or "", send_ack=False)
    out["needs_review"] = False
    return out
