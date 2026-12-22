"""Opt-in pilot for the default workspace owner. No scheduled tasks or retries."""

import json
import os
import time
import secrets
from datetime import datetime, timezone


from fastapi import HTTPException

from . import browser, common

LIMIT = 10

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
    return bool(os.getenv("ADPILOT_CRON_SECRET", "").strip())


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


def enqueue(aid, user, item, rec, items):
    from ..api.tool_control import row

    if not config(aid, user) or item["actor"] != user["id"]:
        raise HTTPException(403, "layout pilot unavailable")
    item["pilot"] = True
    common.commit(
        aid,
        [row(browser.QUEUE, rec, {"items": items}), reservation(aid, time.time())],
        expires=item["expires"],
    )
    return {**browser.public(item), "dispatch_layout": True}


def authorize(aid, user, item):
    if (
        not config(aid, user)
        or item.get("pilot") is not True
        or item["actor"] != user["id"]
    ):
        raise HTTPException(403, "layout pilot unavailable")


def claim(aid, user, rid):
    from ..api.tool_control import digest

    rec, items = browser.load(aid)
    item = browser.find(items, rid)
    authorize(aid, user, item)
    if item["status"] != "queued":
        raise HTTPException(409, "already claimed")
    lease = browser.Lease(id=rid, token=secrets.token_hex(32))
    deadline = min(item["expires"], time.time() + 75)
    item.update(status="running", lease=digest(lease.token), expires=deadline)
    browser.save(aid, rec, items, expires=deadline)
    try:
        html = common.read_page(
            aid, browser.eligible(aid, item), browser.Run(**item["source"])
        )
        if len(html.encode()) > 1500000:
            raise ValueError()
        code = script(html)
        browser.check_lease(aid, lease)
        if deadline - time.time() < 30:
            raise ValueError()
        return {"lease": lease.model_dump(), "code": code}
    except Exception:
        browser.finish(aid, browser.Finish(**lease.model_dump()))
        raise HTTPException(422, "layout preparation failed") from None
