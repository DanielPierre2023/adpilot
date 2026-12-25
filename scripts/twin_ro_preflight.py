"""Read-only, staging-only inventory. Never return account records or media."""
import json
import os
import re
import urllib.request
from decimal import Decimal

MODEL = "bytedance/omni-human-2.0"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def query(endpoint, key, **filters):
    if endpoint not in ("predictions", "billings/search"):
        raise ValueError
    client = urllib.request.build_opener(NoRedirect)
    for page in range(1, 11):
        body = json.dumps(dict(filters, page=page, page_size=100)).encode()
        request = urllib.request.Request("https://api.wavespeed.ai/api/v3/" + endpoint, body,
                                         {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        with client.open(request, timeout=15) as result:
            data = json.loads(result.read(8*1024*1024), parse_float=Decimal)
        if data.get("code") != 200 or type(data["data"]["has_more"]) is not bool:
            raise ValueError
        yield from data["data"]["items"]
        if not data["data"]["has_more"]:
            return
    raise ValueError


def inventory(rows):
    outputs, pairs = set(), set()
    for row in rows:
        if row.get("model") != MODEL or row.get("status") != "completed" or not row.get("outputs"):
            continue
        outputs.add(row["id"])
        for name in ("input", "inputs", "request", "request_body"):
            obj = row.get(name)
            if isinstance(obj, str):
                try:
                    obj = json.loads(obj)
                except ValueError:
                    continue
            if isinstance(obj, dict) and all(str(obj.get(k, "")).startswith("https://") for k in ("image", "audio")):
                pairs.add(obj["image"])
    return len(outputs) >= 5, len(pairs) >= 5


def budget(rows):
    total = Decimal(0)
    count = 0
    for row in rows:
        if row["billing_type"] == "refund":
            continue
        price = Decimal(str(row["price"]))
        if row["billing_type"] != "deduct" or not price.is_finite() or price < 0:
            raise ValueError
        total += price
        count += 1
    # Conservative screening only. No permission to spend.
    return count > 0 and Decimal("5.56") <= total <= Decimal("15")


def main():
    key = os.environ.get("STAGING_WAVESPEED_API_KEY")
    if not key or not re.fullmatch(r"[a-f0-9]{40}", os.environ.get("GITHUB_SHA","")):
        raise SystemExit("Missing staging prerequisites")
    try:
        clips, inputs = inventory(query("predictions", key, model_uuid=MODEL, status="completed",
                                       start_time="2026-12-22", end_time="2026-12-24"))
        print("Five reference candidates:", clips, "Five reusable input candidates:", inputs)
    except Exception:
        raise SystemExit("History unavailable") from None
    try:
        print("Budget screening passed:", budget(query("billings/search", key, start_time="2026-12-20")))
    except Exception:
        print("Billing inconclusive")


if __name__ == "__main__":
    main()
