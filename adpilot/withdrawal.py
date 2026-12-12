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
  ``amount paid × (1 − used share)``, rounded down to the cent — then cancel it
  immediately without proration. The service was requested to start at once, so the
  consumer pays for what was supplied until they withdrew (Art. 14(3)), as the
  checkout consent and the terms state: "the period used and the credits consumed".
  The used share is the elapsed share of the invoice's period
  ``(submission − period start) / (period end − period start)`` or, for the plan's
  current period, the share of the period's included credits already consumed when
  the statement was made, whichever is larger (credits are granted up front, so a
  month's allowance used on day one is a month's service supplied). The ``customer.subscription.deleted``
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
address from cancelling another person's subscription. The operator is told of every
such statement when it arrives, and again if its link expires unconfirmed
(:func:`sweep_expired_requests`, run by the scheduler tick): the statement stays valid
either way (Art. 11a(5)). A statement only covers contracts concluded before it, and the
confirmation page pre-ticks only the contracts its reference names.

An attempt that stalls in ``processing`` (the process died between Stripe calls) can be
resumed after :data:`PROCESSING_LEASE_S`; before refunding a step again, the refunds
already made for the withdrawal are looked up by their metadata.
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
# A withdrawal left "processing" longer than this (the process died between the Stripe
# calls) is resumable like a failed one: same plan, same idempotency keys.
PROCESSING_LEASE_S = 600
# Tolerance between Stripe's clock (a contract's ``created``) and ours for a statement
# made while signed in, which can only name contracts that already exist.
SIGNED_IN_SKEW_S = 120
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


def _stale(rec: dict, now: Optional[float] = None) -> bool:
    """A "processing" record whose attempt is older than the lease: the process that
    started it is gone (restart, timeout) and it may be resumed."""
    started = max(float(rec.get("startedAt") or 0), float(rec.get("retriedAt") or 0))
    if rec.get("status") != "processing" or not started:       # no attempt time recorded: never guess
        return False
    return (now or time.time()) - started > PROCESSING_LEASE_S


def _resumable(rec: dict) -> bool:
    return rec.get("status") == "failed" or _stale(rec)


def _in_window(at: float, concluded: float, skew: float = 0.0) -> bool:
    """A statement made at ``at`` covers a contract concluded at ``concluded`` only if
    the contract already existed then and the 14 days had not run out (Art. 9). A
    statement can never cover a contract concluded after it."""
    return concluded - skew <= at <= concluded + WINDOW_S


def _state(aid: str, cid: str, at: float, concluded: int, skew: float = 0.0) -> tuple[bool, bool]:
    """``(withdrawn, timely)``: a statement already recorded (done or in progress), and
    whether a statement made at ``at`` is in time. A statement whose processing failed
    (or stalled past the lease) stays timely by its own submission time, so carrying it
    out can be retried."""
    rec = withdrawal_record(aid, cid) or {}
    st = rec.get("status")
    if st == "done" or (st == "processing" and not _stale(rec)):
        return True, False
    if _resumable(rec):
        return False, _in_window(float(rec.get("submittedEpoch") or at), concluded, SIGNED_IN_SKEW_S)
    return False, _in_window(at, concluded, skew)


def list_contracts(account_id: str, *, at: Optional[float] = None, lang: str = "en",
                   skew: float = 0.0) -> list[dict]:
    """The account's Stripe contracts, newest first: ``{id, type, label, concluded,
    deadline, eligible, withdrawn}`` (epoch seconds). ``eligible`` is judged at ``at``
    (the statement's submission time; now by default): the contract must have been
    concluded by then (``skew`` seconds of clock tolerance) and no more than 14 days
    before."""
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
        w, timely = _state(aid, sid, at, concluded, skew)
        live = r.get("status") in sb.LIVE_STATUSES
        out.append({"id": sid, "type": "subscription", "kind": kind, "label": _label(lang, r, kind),
                    "concluded": concluded,
                    "deadline": concluded + WINDOW_S, "withdrawn": w, "eligible": bool(live and not w and timely)})
    for r in s.list_records(sb.PAYMENTS, aid, limit=200):
        pi = str(r.get("id") or "")
        concluded = int(r.get("created") or 0)
        if not _ID_RE.match(pi) or not concluded:
            continue
        w, timely = _state(aid, pi, at, concluded, skew)
        rec = withdrawal_record(aid, pi) or {}
        left = int(r.get("units") or 0) - int(r.get("clawedBack") or 0)
        resumable = _resumable(rec) and rec.get("clawedBack")                  # units taken, refund pending
        out.append({"id": pi, "type": "purchase", "label": _label(lang, r, "pack"), "concluded": concluded,
                    "deadline": concluded + WINDOW_S, "withdrawn": w,
                    "eligible": bool((left > 0 or resumable) and not w and timely)})
    out.sort(key=lambda c: -c["concluded"])
    return out


def eligible_contracts(account_id: str, *, at: Optional[float] = None, lang: str = "en",
                       skew: float = 0.0) -> list[dict]:
    return [c for c in list_contracts(account_id, at=at, lang=lang, skew=skew) if c["eligible"]]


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
    at = min(max(float(at), start), end)        # a statement before the period: nothing of it used
    return max(0.0, min(1.0, (end - at) / (end - start)))


MONTH_S = 30.4375 * 86400


def included_credits_used(aid: str) -> Optional[dict]:
    """``{used, allowance}``: the plan's included credits consumed in the current
    monthly allowance window, or None when the plan has no finite allowance."""
    from . import entitlements as ent

    try:
        p = ent.plan(ent.plan_of(aid))
        allowance = int(p.get("credits") or 0)
        if allowance <= 0 or p.get("credits_one_time"):
            return None
        left = int(ent._counters(aid).get("includedRemaining", allowance) or 0)
    except Exception as e:                       # store down: time share only (consumer's favour)
        _log.warning("credit usage unavailable for withdrawal: %s", type(e).__name__)
        return None
    return {"used": max(0, min(allowance, allowance - left)), "allowance": allowance}


def plan_subscription_refund(aid: str, sid: str, at: float, *, credits: Optional[dict] = None) -> list[dict]:
    """``[{invoice, paymentIntent, amountPaid, refund, currency, usedShare}]`` for a
    subscription withdrawn at ``at``. ``credits`` (``{used, allowance}`` from
    :func:`included_credits_used`, taken when the statement was made) counts for the
    invoice whose period contains ``at``: that period's included credits are
    ``allowance × months`` (one window per month of the period)."""
    sb = _sb()
    invs = [i for i in _store().list_records(sb.INVOICES, aid, where={"subscription": sid}, limit=50)
            if int(i.get("amountPaid") or 0) > 0]
    current = None
    for inv in invs:
        try:
            st, en = float(inv.get("periodStart")), float(inv.get("periodEnd"))
        except (TypeError, ValueError):
            continue
        if st <= at < en and (current is None or st > current[1]):
            current = (inv["id"], st, en)
    out = []
    for inv in invs:
        paid = int(inv.get("amountPaid") or 0)
        used = 1.0 - _unused_share(inv.get("periodStart"), inv.get("periodEnd"), at)
        if credits and current and inv["id"] == current[0] and int(credits.get("allowance") or 0) > 0:
            months = max(1, round((current[2] - current[1]) / MONTH_S))
            used = max(used, min(1.0, int(credits.get("used") or 0) / (int(credits["allowance"]) * months)))
        refund = int(math.floor(paid * (1.0 - used) + 1e-9))
        out.append({"invoice": inv["id"], "paymentIntent": inv.get("paymentIntent"), "amountPaid": paid,
                    "refund": max(0, min(paid, refund)), "currency": inv.get("currency") or "eur",
                    "usedShare": round(used, 6)})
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


def _refund(aid: str, cid: str, pi: str, amount: int, key: str, invoice: str = "") -> str:
    sb = _sb()
    meta = {"accountId": aid, "withdrawal": cid, **({"invoice": invoice} if invoice else {})}
    r = sb._call(sb._client().v1.refunds.create,
                 params={"payment_intent": pi, "amount": int(amount), "reason": "requested_by_customer",
                         "metadata": meta},
                 options={"idempotency_key": key})
    return str((r or {}).get("id") or "")


def _existing_refund(cid: str, pi: str, invoice: str = "") -> str:
    """The id of a refund this withdrawal already made on ``pi`` (found by its
    metadata), or "". Used before refunding again when resuming an attempt whose refund
    id was never saved: Stripe idempotency keys expire after 24 hours, the metadata
    does not."""
    sb = _sb()
    res = sb._call(sb._client().v1.refunds.list, params={"payment_intent": pi, "limit": 100})
    for r in (res or {}).get("data") or []:
        md = r.get("metadata") or {}
        if md.get("withdrawal") != cid or r.get("status") in ("failed", "canceled"):
            continue
        if invoice and md.get("invoice") not in (None, "", invoice):
            continue
        return str(r.get("id") or "")
    return ""


def _save(aid: str, cid: str, rec: dict) -> dict:
    data = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    return _store().put_record(WITHDRAWALS, cid, data, aid)


def _carry_out(aid: str, contract: dict, rec: dict, *, resume: bool = False) -> dict:
    """Refund and cancel one contract, resuming from ``rec`` (a previous attempt; with
    ``resume`` a refund whose id was not saved is first looked up in Stripe)."""
    sb = _sb()
    if not sb.configured():
        raise sb.NotConfigured("payments are not configured")
    cid = contract["id"]
    at = float(rec["submittedEpoch"])
    if contract["type"] == "subscription":
        plan = rec.get("plan")
        if plan is None:
            plan = rec["plan"] = plan_subscription_refund(aid, cid, at, credits=rec.get("creditsAtStatement"))
            _save(aid, cid, rec)
        for step in plan:
            if step.get("refundId") or step["refund"] <= 0:
                continue
            pi = step.get("paymentIntent") or _payment_intent_for(step["invoice"])
            if not pi:
                raise sb.ProviderError(f"no payment found for invoice {step['invoice']}")
            step["paymentIntent"] = pi
            step["refundId"] = ((resume and _existing_refund(cid, pi, step["invoice"]))
                                or _refund(aid, cid, pi, step["refund"], f"adpilot-withdraw-{cid}-{step['invoice']}",
                                           invoice=step["invoice"]))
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
        rec["refundId"] = ((resume and _existing_refund(cid, cid))
                           or _refund(aid, cid, cid, plan["refund"], f"adpilot-withdraw-{cid}"))
    rec["cancelled"] = True
    rec["refundCents"] = int(plan["refund"])
    rec["currency"] = plan.get("currency") or "eur"
    return rec


def execute(account_id: str, contract_ids: Iterable[str], *, name: str, email: str, submitted_at: float,
            lang: str = "en", via: str = "account", reference: str = "", send_ack: bool = True,
            credits_at_statement: Optional[dict] = None) -> dict:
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
    # Signed in, the statement can only name contracts that exist now: a little clock
    # tolerance. Through the emailed link it is judged strictly at its submission time.
    skew = SIGNED_IN_SKEW_S if via == "account" else 0.0
    known = {c["id"]: c for c in list_contracts(aid, at=submitted_at, lang=lang, skew=skew)}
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
            if not _resumable(prev):
                for cc in claimed:              # give back what this call claimed
                    s.set_counter(CLAIMS, cc["id"], "n", 0, aid)
                raise WithdrawalError("already_withdrawn", 409)
        claimed.append(c)
    iso = legal_mail.when(submitted_at)
    # the plan's credit usage when the statement was made (the emailed flow recorded it
    # then; signed in, the statement is being made now)
    credits_now = credits_at_statement if credits_at_statement is not None else (
        included_credits_used(aid) if any(c.get("kind") == "plan" for c in claimed) else None)
    recs, resumed = {}, set()
    for c in claimed:
        prev = s.get_record(WITHDRAWALS, c["id"], aid) or {}
        rec = {k: v for k, v in prev.items() if k not in ("id", "accountId", "updatedAt")}
        if _resumable(prev):                        # a retry: the first statement's time stands
            resumed.add(c["id"])
            rec.update({"status": "processing", "retriedAt": time.time()})
        else:
            rec.update({"contract": c["id"], "type": c["type"], "label": c["label"], "name": name,
                        "email": email, "reference": reference, "submittedAt": iso,
                        "submittedEpoch": float(submitted_at), "concluded": c["concluded"], "via": via,
                        "lang": lang, "status": "processing", "startedAt": time.time(),
                        **({"creditsAtStatement": credits_now} if c.get("kind") == "plan" and credits_now
                           else {})})
        recs[c["id"]] = _save(aid, c["id"], rec)
    if send_ack:
        subj, text = legal_mail.withdrawal_ack(lang, name=name, email=email, contracts=[c["label"] for c in claimed],
                                               submitted_at=submitted_at, reference=reference)
        _mail(email, subj, text, f"adpilot-withdraw-ack-{aid}-{int(submitted_at)}")
    results, errors = [], []
    for c in claimed:
        rec = recs[c["id"]]
        try:
            rec = _carry_out(aid, c, rec, resume=c["id"] in resumed)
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
    owner = account_for_email(email.lower())
    used = included_credits_used(owner) if owner else None
    if used:                        # what had been supplied when the statement was made
        rec["creditsAtStatement"] = used
    origin = (origin or "").rstrip("/")
    if not origin.startswith("https://") and not origin.startswith("http://"):
        origin = ""
    if not origin:                  # no public origin to link to: the operator handles it by hand
        rec["status"] = "needs_review"
    _store().put_record(REQUESTS, rid, rec, _platform())
    # The signed reference is the one token this app puts in a URL: it only confirms a
    # statement already recorded, works once, expires after VERIFY_HOURS, and the page it
    # opens is served no-store with Referrer-Policy same-origin, so the link never reaches
    # another site (the access log never records queries).
    url = f"{origin}/withdraw/verify?r={rid}&s={sign(rid)}&lang={lang}" if origin else ""
    subj, text = legal_mail.withdrawal_ack(lang, name=name, email=email, contracts=[], submitted_at=now,
                                           reference=reference, verify_url=url, verify_hours=VERIFY_HOURS)
    sent = _mail(email, subj, text, f"adpilot-withdraw-req-{rid}")
    if origin and not sent:         # the link never went out: the operator handles it by hand
        rec["status"] = "needs_review"
        _store().put_record(REQUESTS, rid, rec, _platform())
    facts = (f"Submitted {rec['submittedAt']} by {name} <{email}> (language {lang}). Contract reference: "
             f"{reference or '-'}. Request {rid}.")
    if rec["status"] == "needs_review":
        why = ("ADPILOT_PUBLIC_ORIGIN is not set, so no confirmation link could be sent" if not origin
               else "the confirmation email could not be sent")
        _notify_operator("withdrawal statement to handle by hand",
                         f"{facts} {why}: verify the sender and carry out the withdrawal in Stripe.")
    else:
        # Art. 11a(5): the statement is timely when submitted, whether or not the link is
        # ever opened. The operator always learns of it, so it cannot be lost in a spam folder.
        _notify_operator("withdrawal statement received (awaiting the consumer's confirmation)",
                         f"{facts} A confirmation link valid for {VERIFY_HOURS} hours was emailed. If it is not "
                         "confirmed by then you will be told again; the statement stays valid and must then "
                         "be carried out by hand.")
    rec["id"] = rid
    return rec


def _expire(rid: str, rec: dict) -> bool:
    """A statement whose link ran out unconfirmed: still a timely statement, so it
    goes to the operator (``needs_review``), once. True if this call moved it."""
    s = _store()
    if rec.get("status") != "pending_email":
        return False
    if int(s.add_counter(CLAIMS, f"exp:{rid}", "n", 1, _platform())) != 1:
        return False
    base = {k: v for k, v in rec.items() if k not in ("id", "accountId", "updatedAt")}
    base.update({"status": "needs_review", "expiredAt": time.time()})
    s.put_record(REQUESTS, rid, base, _platform())
    _notify_operator("withdrawal statement to handle by hand (link not confirmed)",
                     f"Submitted {rec.get('submittedAt')} by {rec.get('name')} <{rec.get('email')}> (language "
                     f"{rec.get('lang')}). Contract reference: {rec.get('reference') or '-'}. Request {rid}. The "
                     f"confirmation link expired after {VERIFY_HOURS} hours without being used. The statement "
                     "was timely if submitted within 14 days of the contract: verify the sender, carry it out "
                     "in Stripe and reply on a durable medium.")
    return True


def sweep_expired_requests(now: Optional[float] = None, limit: int = 200) -> int:
    """Move every unconfirmed statement whose link has expired to the operator. Run by
    the scheduler tick; :func:`load_request` does the same for a link opened late."""
    now = float(now if now is not None else time.time())
    n = 0
    for rec in _store().list_records(REQUESTS, _platform(), where={"status": "pending_email"}, limit=limit):
        if now > float(rec.get("expires") or 0) and _expire(str(rec.get("id") or ""), rec):
            n += 1
    return n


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
        _expire(rid, rec)
        raise WithdrawalError("link_expired", 410)
    return rec


def account_for_email(email: str) -> Optional[str]:
    """The account whose OWNER signs in with ``email`` (never a member's)."""
    from .users import get_user

    u = get_user(email) or {}
    if u.get("role") != "owner" or not u.get("accountId"):
        return None
    return str(u["accountId"]).strip().lower()


def preselected(reference: str, contracts: list[dict]) -> list[str]:
    """The contracts a statement's free-text ``reference`` names (by id, or by label
    words), pre-ticked on the confirmation page. Nothing is ticked when it names none:
    the consumer chooses, so a confirmation never covers more than they meant."""
    ref = " ".join(str(reference or "").lower().split())
    if not ref:
        return []
    out = []
    for c in contracts:
        cid, label = str(c["id"]).lower(), str(c.get("label") or "").lower()
        if cid in ref or (label and (label in ref or ref in label)):
            out.append(c["id"])
    return out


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
    if eligible and not ids:
        # contracts were offered but none ticked: ask again, the link stays usable
        s.set_counter(CLAIMS, f"req:{rid}", "n", 0, _platform())
        raise WithdrawalError("need_one", 400)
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
                  lang=lang, via="email_link", reference=rec.get("reference") or "", send_ack=False,
                  credits_at_statement=rec.get("creditsAtStatement") or {})
    out["needs_review"] = False
    return out
