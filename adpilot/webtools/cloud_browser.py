"""Opt-in pilot for the default workspace owner. No scheduled tasks or retries."""

import json
import os
import re
import time
import secrets
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

from . import browser, common

LIMIT = 10
_ORIGIN = "https://api.cloudflare.com/client/v4/accounts/"
_SCRIPT = """async ({browser}) => {
 const results = [];
 for(const [width,height] of [[390,844],[1440,900]]) {
   const ctx = await browser.newContext({viewport:{width,height},javaScriptEnabled:false,
       serviceWorkers:'block',acceptDownloads:false,offline:true});
   try {
     await ctx.route('**/*', route => route.abort());
     const page = await ctx.newPage();
     await page.setContent(DOCUMENT_LITERAL,{waitUntil:'domcontentloaded',timeout:4500});
     results.push(await page.evaluate(()=>({
       width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth+1,
       headings:document.querySelectorAll('h1').length, main:!!document.querySelector('main'),
       title:!!document.title.trim(),missing_alt:document.querySelectorAll('img:not([alt])').length
     })));
   } finally {await ctx.close();}
 }
 return results;
}"""


def config(aid, user):
    if (
        aid != "default"
        or user.get("role") != "owner"
        or browser.worker_key(aid)
        or os.getenv("ADPILOT_CF_LAYOUT_PILOT") != "1"
        or not common.enabled(aid, "browser")
    ):
        return None
    account = os.getenv("ADPILOT_CF_LAYOUT_ACCOUNT", "")
    token = os.getenv("ADPILOT_CF_LAYOUT_TOKEN", "")
    if re.fullmatch("[a-f0-9]{32}", account) and re.fullmatch(
        r"[A-Za-z0-9_-]{30,256}", token
    ):
        return account, token


def reservation(aid, now):
    from ..api.tool_control import row

    key = "web.browser.pilot.v1"
    old = common.get_store().control_read(aid, key)
    month = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m")
    used = old.get("used", 0) if old.get("month") == month else 0
    if used >= LIMIT or now < old.get("next", 0):
        raise HTTPException(429, "Browser pilot allowance exhausted or cooling down")
    return row(key, old, {"month": month, "used": used + 1, "next": now + 90})


def script(html):
    from .recipe import static_document

    literal = json.dumps(static_document(html), ensure_ascii=True)
    if len(literal) > 180000:
        raise ValueError("pilot document too large")
    return _SCRIPT.replace("DOCUMENT_LITERAL", literal)


def execute(aid, user, item, rec, items):
    """Run only the submitting owner's job, once, in the request process."""
    from ..api.tool_control import row

    cfg = config(aid, user)
    if not cfg:
        raise HTTPException(503, "pilot unavailable")
    rid = item["id"]
    if item["actor"] != user["id"]:
        raise HTTPException(403, "wrong actor")
    if item["status"] != "queued":
        return browser.public(item)
    lease = browser.Lease(id=rid, token=secrets.token_hex(32))
    from ..api.tool_control import digest

    now = time.time()
    deadline = min(item["expires"], now + 75)
    item.update(status="running", lease=digest(lease.token), expires=deadline)
    common.commit(
        aid,
        [row(browser.QUEUE, rec, {"items": items}), reservation(aid, now)],
        expires=deadline,
    )
    result = browser.Finish(**lease.model_dump())
    try:
        html = common.read_page(
            aid, browser.eligible(aid, item), browser.Run(**item["source"])
        )
        if len(html.encode()) > 1500000:
            raise ValueError()
        body = {"code": script(html), "library": "playwright", "timeout": 15000}
        browser.check_lease(aid, lease)
        if config(aid, user) != cfg or deadline - time.time() < 30:
            raise ValueError()
        account, token = cfg
        with httpx.Client(
            trust_env=False, follow_redirects=False, timeout=22
        ) as client:
            response = client.post(
                _ORIGIN + account + "/browser-run/script?keep_alive=10000",
                headers={"Authorization": "Bearer " + token},
                json=body,
            )
        if response.status_code != 200 or len(response.content) > 4096:
            raise ValueError()
        data = response.json()
        if not isinstance(data, dict) or data.get("success") is not True:
            raise ValueError()
        metrics = browser.Finish.model_validate(
            {**lease.model_dump(), "checks": data.get("result")}, strict=True
        )
        if not metrics.checks or [x.width for x in metrics.checks] != [390, 1440]:
            raise ValueError()
        browser.check_lease(aid, lease)
        result = metrics
    except (ValueError, httpx.HTTPError, HTTPException, RecursionError):
        pass
    return browser.finish(aid, result)
