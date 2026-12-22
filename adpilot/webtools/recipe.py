"""Networkless browser entrypoint. Only numeric and boolean findings leave the process."""

import json
import sys


def static_document(html):
    # The worker receives a static document, never a URL, cookie, credential or script.
    from bs4 import BeautifulSoup

    doc = BeautifulSoup(html, "html.parser")
    for tag in doc.select(
        "script,iframe,frame,object,embed,base,meta[http-equiv],link,form input[type=hidden]"
    ):
        tag.decompose()
    policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">"""
    return "<!doctype html>" + policy + str(doc)


def inspect(html, launch=None):
    from playwright.sync_api import sync_playwright
    from ..netguard import chromium_args, guard_browser_context

    content = static_document(html)
    checks = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            **(launch or {"args": chromium_args(), "chromium_sandbox": True})
        )
        try:
            for width, height in [(390, 844), (1440, 900)]:
                ctx = browser.new_context(
                    viewport={"width": width, "height": height},
                    service_workers="block",
                    java_script_enabled=False,
                    accept_downloads=False,
                )
                try:
                    guard_browser_context(ctx)
                    ctx.route("**/*", lambda r: r.abort())
                    page = ctx.new_page()
                    page.set_default_timeout(4500)
                    page.set_content(content, wait_until="domcontentloaded")
                    checks.append(
                        page.evaluate("""() => ({
                      width:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth+1,
                      headings:document.querySelectorAll('h1').length, main:!!document.querySelector('main'),
                      title:!!document.title.trim(),missing_alt:document.querySelectorAll('img:not([alt])').length
                    })""")
                    )
                finally:
                    ctx.close()
        finally:
            browser.close()
    return checks


if __name__ == "__main__":
    page = sys.stdin.buffer.read(1500001)
    if len(page) > 1500000:
        raise SystemExit(2)
    print(json.dumps(inspect(page.decode())))
