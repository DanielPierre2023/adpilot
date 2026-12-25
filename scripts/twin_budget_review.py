"""One-off WaveSpeed screening only. No account details or media in output."""
import json
import os
import urllib.request
from decimal import Decimal
from datetime import datetime, timezone

from scripts.twin_ro_preflight import NoRedirect, query

# Not an attribution rule. Include all organization costs in the strict check.
FAMILIES = ("avatar", "omni-human", "omnihuman", "infinitetalk", "lipsync",
            "lip-sync", "latentsync", "heygen", "voice", "speech", "tts", "talking")
RESERVE = Decimal("4")


def net(rows):
    charges, refunds, seen = {}, {}, set()
    for r in rows:
        ident = r["uuid"]
        if not ident or ident in seen:
            raise ValueError
        seen.add(ident)
        amount = Decimal(str(r["price"]))
        if not amount.is_finite() or amount < 0:
            raise ValueError
        p = r.get("prediction") or {}
        order = (r.get("order") or {}).get("uuid")
        model = p.get("model_uuid") or ""
        pair = (order, p.get("uuid"), model)
        if r["billing_type"] == "deduct":
            key = pair if all(pair) else (None, ident, model)
            if key in charges:
                raise ValueError
            charges[key] = amount
        elif r["billing_type"] == "refund":
            if all(pair):
                refunds[pair] = refunds.get(pair, Decimal(0)) + amount
        else:
            raise ValueError
    total = related = Decimal(0)
    for k, amount in charges.items():
        remaining = amount - refunds.get(k, 0)
        if remaining < 0:
            raise ValueError
        total += remaining
        if not k[2] or any(f in k[2].lower() for f in FAMILIES):
            related += remaining
    return total, related


def screen():
    token = os.environ["STAGING_WAVESPEED_API_KEY"]
    if not token:
        raise ValueError
    end = datetime.now(timezone.utc).isoformat(timespec="seconds")
    totals = net(query("billings/search", token, start_time="2026-12-20",
                       end_time=end, sort="created_at ASC"))
    req = urllib.request.Request("https://api.wavespeed.ai/api/v3/balance",
                                 headers={"Authorization": "Bearer " + token})
    with urllib.request.build_opener(NoRedirect).open(req, timeout=15) as result:
        response = json.loads(result.read(65536), parse_float=Decimal)
    balance = Decimal(str(response["data"]["balance"]))
    if response["code"] != 200 or not balance.is_finite():
        raise ValueError
    # Screening thresholds in USD only. No authority to submit a render.
    print("Provider reserve available:", balance >= RESERVE)
    for label, amount in zip(("All charges", "Possible voice and avatar charges"), totals):
        print(label, "within conservative range:", Decimal("5.56") <= amount <= Decimal("20"))


if __name__ == "__main__":
    try:
        screen()
    except Exception:
        raise SystemExit("Unable to validate billing evidence") from None
