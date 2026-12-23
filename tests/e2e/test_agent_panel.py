"""Browser check of the Agent panel's conversation (49-agent.js over the /agent routes):
a message becomes a card, the credit counter follows the Standard block of five, the
Maxim toggle shows only with the plan, and the composer stays reachable on a phone.
The model call is replaced in-process (the server runs in this process), so the
metering, the chats and the routes are real. Skipped without Playwright/Chromium."""
from __future__ import annotations

import json

import pytest

from tests.e2e.test_studio_boot import READY, _ctx, _seed, base_url  # noqa: F401  (fixture)

pw = pytest.importorskip("playwright.sync_api")
PANEL = "#sidePanelBody .ag2-chips"
EMAIL2, PW2 = "panel@example.com", "panel-pass-12345"
PICTURE: dict = {"id": "x" * 20}           # the second account's gallery picture, set by the action test


@pytest.fixture
def fake_model(monkeypatch):
    """The engine's model call answers with cards; the routing call picks 'copy'."""
    from adpilot.agent import cards, engine

    calls = []

    def ask(router, system, user, model, *, max_tokens, fast=False, schema=None):
        calls.append({"fast": fast, "user": user, "model": model.__name__})
        if model.__name__ == "IntentPick":
            return model(skill="variator" if "variant" in user.lower() else "copy")
        if model.__name__ == "Note":
            return model(note="Finish the kit and start the first campaign today. The rest follows.")
        if model.__name__ == "Answer":
            n = sum(1 for c in calls if c["model"] == "Answer")
            user = user.split("USER:")[-1]          # the newest turn decides, not the history
            if "draft please" in user:
                return cards.Answer(cards=[cards.DraftCard(title="Headline", body="Coffee that wakes the street",
                                                          copy_key="headline")])
            if "break please" in user:
                return None
            if "variant" in user.lower():
                return cards.Answer(cards=[cards.TextCard(text="One variant keeps the kit and moves the cup."),
                                           cards.ActionCard(title="Street at dawn", action="remix_static",
                                                            args={"image_id": PICTURE["id"], "prompt": "the cup on a wet street at dawn"},
                                                            estimate_credits=77)])
            return cards.Answer(cards=[cards.ListCard(title=f"Angles {n}", items=["Proof", "Price", "Place"]),
                                       cards.TextCard(text="Test the proof angle first.")])
        return None

    monkeypatch.setattr(engine, "ask", ask)
    monkeypatch.setattr("adpilot.llm_tasks.account_router", _fake_router_ctx)
    return calls


class _R:
    name = "fake"
    configs = []

    def chat_json(self, *a, **k):
        raise AssertionError("the engine's ask() is patched")


def _fake_router_ctx(account):
    from contextlib import contextmanager

    @contextmanager
    def cm():
        yield _R()
    return cm()


def _second_account(ctx_admin, base, plan):
    """A second, non-admin account on ``plan`` with its own brand; returns its browser context."""
    h = {"Content-Type": "application/json", "Origin": base}
    ctx = ctx_admin.browser.new_context(viewport={"width": 1366, "height": 900})
    ctx.add_init_script("window.__cspv=[];document.addEventListener('securitypolicyviolation',"
                        "e=>window.__cspv.push(e.violatedDirective+' '+e.blockedURI));")
    r = ctx.request.post(base + "/auth/signup", data=json.dumps({"email": EMAIL2, "password": PW2, "name": "Rae",
                                                                 "consent": True}), headers=h)
    assert r.status == 200, r.text()
    aid = r.json()["accountId"]
    r = ctx_admin.request.post(base + f"/admin/api/accounts/{aid}/plan", data=json.dumps({"plan": plan}), headers=h)
    assert r.status == 200, r.text()
    r = ctx.request.post(base + "/brands", data=json.dumps({"name": "Northwind Coffee", "slug": "northwind",
                                                            "url": "https://northwind.example"}), headers=h)
    assert r.status == 200, r.text()
    return ctx


def _open(ctx, base, width, height=900):
    page = ctx.new_page()
    page.set_viewport_size({"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/app")
    page.wait_for_function(READY, timeout=20000)
    page.keyboard.press("Alt+KeyA")
    page.wait_for_selector(PANEL, state="visible")
    page.wait_for_selector("#ag2Ask:not([disabled])", timeout=10000)
    return page, errors


def _send(page, text):
    page.fill("#ag2Ask", text)
    page.keyboard.press("Enter")


def test_send_a_message_and_see_a_card(base_url, fake_model):
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        page, errors = _open(ctx, base_url, 1366)
        # suggestions show while the conversation is empty, and fill the composer
        page.wait_for_selector(".ag2-sug")
        assert page.locator(".ag2-sug").count() >= 1
        page.click(".ag2-sug >> nth=0")
        assert page.input_value("#ag2Ask") != ""
        _send(page, "Give me three angles for the spring launch")
        page.wait_for_selector(".ag2-card.list")
        assert page.locator(".ag2-msg.user p").inner_text().strip() == "Give me three angles for the spring launch"
        assert page.locator(".ag2-card.list li").count() == 3
        assert "Test the proof angle first." in page.locator(".ag2-card.text").inner_text()
        assert page.locator(".ag2-sug").count() == 0
        # a draft card copies its body
        _send(page, "draft please")
        page.wait_for_selector(".ag2-card.draft")
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        page.click(".ag2-card.draft .ag2-copy")
        assert page.evaluate("() => navigator.clipboard.readText()") == "Coffee that wakes the street"
        # the chat is listed for the brand and can be started afresh and deleted
        page.wait_for_function("() => document.querySelectorAll('#ag2Chats option').length >= 2")
        titles = page.evaluate("() => [...document.querySelectorAll('#ag2Chats option')].map(o => o.textContent)")
        assert any("Give me three angles" in t for t in titles)
        page.click("#ag2New")
        assert page.locator(".ag2-card").count() == 0 and page.locator(".ag2-sug").count() >= 1
        page.select_option("#ag2Chats", index=1)
        page.wait_for_selector(".ag2-card.list")
        page.click("#ag2Del")
        page.click("#cfYes")
        page.wait_for_function("() => document.querySelectorAll('.ag2-card').length === 0")
        assert page.evaluate("() => document.querySelectorAll('#ag2Chats option').length") == 1
        # a model failure shows the error card and charges nothing
        _send(page, "break please")
        page.wait_for_selector(".ag2-card.error")
        assert "could not answer" in page.locator(".ag2-card.error").inner_text()
        # the / menu: Esc closes the menu, not the panel; picking a skill pins it as a chip
        page.fill("#ag2Ask", "")
        page.keyboard.type("/")
        page.wait_for_selector(".ag2-menu")
        page.keyboard.press("Escape")
        assert page.locator(".ag2-menu").count() == 0 and page.evaluate("() => AdPilot.sidePanel.isOpen()") is True
        page.keyboard.type("/")
        page.wait_for_selector(".ag2-menu")
        page.click(".ag2-menu-item >> text=Market research")
        assert page.locator(".ag2-skillrow .ag2-chip > span").inner_text() == "Market research"
        assert page.input_value("#ag2Ask") == ""
        page.keyboard.press("Escape")
        assert page.evaluate("() => AdPilot.sidePanel.isOpen()") is False
        page.keyboard.press("Alt+KeyA")
        page.wait_for_selector("#ag2Ask:not([disabled])")
        assert page.evaluate("() => window.__cspv") == [] and not errors, errors
        assert page.evaluate("() => document.body.innerText.toLowerCase().includes('anthropic')") is False
        browser.close()


def test_block_counter_advances_and_resets_after_five(base_url, fake_model):
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        page, errors = _open(ctx, base_url, 1366)
        meter = page.locator("#ag2Meter")
        assert "3" in meter.inner_text()                              # three house credits on Creator
        for n in range(1, 7):
            _send(page, f"message {n}")
            page.wait_for_function(f"() => document.querySelectorAll('.ag2-card.list').length === {n}")
            want = ((n - 1) % 5) + 1
            page.wait_for_function(f"() => document.getElementById('ag2Meter').dataset.inBlock === '{want}'")
        # the sixth exchange opened the second credit: 2 house credits left
        assert meter.get_attribute("data-house") == "1"
        assert meter.get_attribute("data-block-size") == "5"
        assert not errors, errors
        browser.close()


def test_maxim_toggle_hidden_on_creator(base_url, fake_model):
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        page, errors = _open(ctx, base_url, 1366)
        assert page.locator("#ag2Tier").count() == 0
        h = {"Content-Type": "application/json", "Origin": base_url}
        aid = ctx.request.get(base_url + "/auth/me").json()["accountId"]
        assert admin.request.post(base_url + f"/admin/api/accounts/{aid}/plan", data=json.dumps({"plan": "business"}),
                                  headers=h).status == 200
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#ag2Tier", timeout=10000)
        page.click("#ag2Tier [data-tier='maxim']")
        _send(page, "a maxim question")
        page.wait_for_selector(".ag2-card.list")
        assert page.locator(".ag2-msg.agent").last.get_attribute("data-tier") == "maxim"
        assert not errors, errors
        browser.close()


def test_phone_width_composer_stays_above_keyboard_area(base_url, fake_model):
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        page, errors = _open(ctx, base_url, 390, 844)
        for n in range(1, 4):
            _send(page, f"message {n}")
            page.wait_for_function(f"() => document.querySelectorAll('.ag2-card.list').length === {n}")
        box = page.evaluate("() => document.querySelector('.ag2-composer').getBoundingClientRect().toJSON()")
        assert box["bottom"] <= 844 and box["top"] > 400 and box["width"] <= 390
        # the thread scrolls, the composer does not move
        page.focus("#ag2Ask")
        box2 = page.evaluate("() => document.querySelector('.ag2-composer').getBoundingClientRect().toJSON()")
        assert abs(box2["top"] - box["top"]) < 2
        # the thread is scrolled to its newest turn, which sits above the composer
        page.wait_for_function("() => { const t=document.getElementById('ag2Thread'); return t.scrollTop + t.clientHeight >= t.scrollHeight - 2; }")
        last = page.evaluate("() => { const l=[...document.querySelectorAll('.ag2-msg')].pop(); return l.getBoundingClientRect().bottom; }")
        assert last <= box["top"] + 1
        assert not errors, errors
        browser.close()


def test_action_card_shows_the_estimate_before_running(base_url, fake_model, monkeypatch):
    """A variator proposal shows the server's estimate (3 credits, not the model's 77), asks
    before spending, runs through the remix route and shows the result; on Free the same
    button gives the plan's upgrade message, not a failure."""
    import io

    from PIL import Image

    from adpilot import gallery
    from adpilot.video import remix

    monkeypatch.setattr(remix, "available", lambda mode: True)
    started = []

    def fake_start(**kw):
        from adpilot import entitlements as ent

        ent.require_feature(kw["account_id"], "remix")       # the real start's first gate: the plan feature
        started.append(kw)
        return {"job_id": "j" + "1" * 23, "id": "x" + "b" * 20, "status": "queued"}
    monkeypatch.setattr(remix, "start", fake_start)
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        aid = ctx.request.get(base_url + "/auth/me").json()["accountId"]
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), (20, 120, 200)).save(buf, format="PNG")
        PICTURE["id"], _ = gallery.save(buf.getvalue(), account_id=aid)
        page, errors = _open(ctx, base_url, 1366)
        _send(page, "Give me a variant of this ad")
        page.wait_for_selector(".ag2-card.action")
        est = page.locator(".ag2-card.action .ag2-est")
        assert est.get_attribute("data-credits") == "3" and "3" in est.inner_text() and "77" not in page.locator(".ag2-card.action").inner_text()
        assert "the cup on a wet street" in page.locator(".ag2-card.action .ag2-act-arg").inner_text()
        page.click(".ag2-card.action .ag2-run")
        page.wait_for_selector("#cfYes")
        assert "3" in page.locator("#cfMsg").inner_text()
        assert not started
        page.click("#cfYes")
        page.wait_for_selector(".ag2-card.result")
        assert started and started[0]["source_id"] == PICTURE["id"] and started[0]["mode"] == "static"
        assert "Started" in page.locator(".ag2-card.result").inner_text()
        # Free: the same proposal answers with the plan message, nothing starts
        h = {"Content-Type": "application/json", "Origin": base_url}
        assert admin.request.post(base_url + f"/admin/api/accounts/{aid}/plan", data=json.dumps({"plan": "free"}), headers=h).status == 200
        page.click(".ag2-card.action .ag2-run")
        page.wait_for_selector("#cfYes")
        page.click("#cfYes")
        page.wait_for_selector(".toast")
        assert "Upgrade" in page.locator(".toast").last.inner_text()
        assert len(started) == 1
        assert page.evaluate("() => window.__cspv") == [] and not errors, errors
        browser.close()


def test_dashboard_daily_card_lists_the_first_run_steps(base_url, fake_model):
    """The Dashboard carries "Today the Agent would…" under the brand card: the seeded
    brand has colours but no logo, no campaign and no connected network, so the three
    first-run steps show. Open goes to the view, Done persists across a reload, Ask opens
    the panel with the question prefilled, and a Business account gets the refresh button
    and the council's note on refresh."""
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        ctx = _second_account(admin, base_url, "creator")
        page = ctx.new_page()
        page.set_viewport_size({"width": 1366, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base_url + "/app")
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#dashAgent .ag2-day-step", timeout=15000)
        codes = page.evaluate("() => [...document.querySelectorAll('#dashAgent .ag2-day-step')].map(e => e.dataset.code)")
        assert codes == ["kit", "campaign", "connect"]
        assert page.locator("#dashAgent").evaluate("e => e.nextElementSibling && e.nextElementSibling.id") == "dashPlan"
        box = page.locator("#dashAgent").bounding_box(); camp = page.locator("#dashCamp").bounding_box()
        assert box["width"] > 900 and box["y"] >= camp["y"] + camp["height"] - 1      # a full-width band under the first row
        assert "0 of 3 done" in page.locator("#dashAgent .ag2-day-prog").text_content()
        assert page.locator("#dashAgent .ag2-day-up").count() == 1            # Creator: the note needs Business
        assert page.locator("#dashAgent .ag2-day-refresh").count() == 0
        # Done persists in the day's record
        page.click("#dashAgent .ag2-day-step[data-code='campaign'] .ag2-day-tick")
        page.wait_for_selector("#dashAgent .ag2-day-step[data-code='campaign'].done")
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#dashAgent .ag2-day-step[data-code='campaign'].done", timeout=15000)
        assert "1 of 3 done" in page.locator("#dashAgent .ag2-day-prog").text_content()
        # Ask opens the panel with the question written and the skill chosen
        page.click("#dashAgent .ag2-day-step[data-code='campaign'] .ag2-day-ask")
        page.wait_for_selector(PANEL, state="visible")
        page.wait_for_function("() => (document.getElementById('ag2Ask') || {}).value === 'Give me three angles for the first campaign'")
        # Open goes to the view that does it
        page.click("#dashAgent .ag2-day-step[data-code='kit'] .ag2-day-open")
        page.wait_for_function("() => location.hash === '#brandkit'")
        page.evaluate("() => { location.hash = '#dashboard'; }")
        page.wait_for_selector("#dashAgent .ag2-day-step", timeout=15000)
        # Business: Refresh rewrites the card and the note arrives from the (fake) council
        h = {"Content-Type": "application/json", "Origin": base_url}
        aid = ctx.request.get(base_url + "/auth/me").json()["accountId"]
        r = admin.request.post(base_url + f"/admin/api/accounts/{aid}/plan", data=json.dumps({"plan": "business"}), headers=h)
        assert r.status == 200, r.text()
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#dashAgent .ag2-day-refresh", timeout=15000)
        page.click("#dashAgent .ag2-day-refresh")
        page.wait_for_selector("#dashAgent .ag2-day-note:not(.muted)", timeout=15000)
        assert "first campaign" in page.locator("#dashAgent .ag2-day-note").inner_text()
        assert page.locator("#dashAgent .ag2-day-up").count() == 0
        # a connection made after the card was built clears the step on the next load; the step
        # that takes its place opens an extension view, named as in the rail
        from adpilot.publish import connections
        connections.save_connection({"platform": "instagram", "target": "@northwind", "token": "tok-e2e",
                                     "brands": ["northwind"]}, aid, cid="conn-e2e")
        page.reload()
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#dashAgent .ag2-day-step[data-code='radar_scan']", timeout=15000)
        assert page.locator("#dashAgent .ag2-day-step[data-code='connect']").count() == 0
        assert page.locator("#dashAgent .ag2-day-step[data-code='campaign'].done").count() == 1
        assert page.locator("#dashAgent .ag2-day-step[data-code='radar_scan'] .ag2-day-open").text_content() == "Open Competitor radar"
        # Hide for today keeps a one-line stub with Show
        page.click("#dashAgent .ag2-day-dismiss")
        page.wait_for_function("() => document.querySelectorAll('#dashAgent .ag2-day-step').length === 0")
        assert page.locator("#dashAgent .ag2-day-foot button").count() == 1   # only "Show" remains
        page.click("#dashAgent .ag2-day-foot button")
        page.wait_for_selector("#dashAgent .ag2-day-step")
        assert not errors and page.evaluate("() => window.__cspv") == []
        browser.close()


def test_panel_closes_from_its_header_and_dead_buttons_are_gone(base_url, fake_model):
    """The header × closes the panel at every width (on wide screens the top bar used to sit
    above the panel and swallow the click); an error card offers Open only for a view that
    exists; the empty Selected chip explains itself; the failure reason shows to the platform
    admin alone."""
    with pw.sync_playwright() as p:
        browser, admin = _ctx(p, base_url)
        _seed(admin, base_url)
        for width in (1366, 1000, 390):
            page, errors = _open(admin, base_url, width, 844 if width == 390 else 900)
            page.click("#sidePanel .spanel-head [data-act='closePanel']")
            page.wait_for_selector("#sidePanel", state="hidden")
            assert page.evaluate("() => document.body.classList.contains('has-panel')") is False
            assert errors == []
            page.close()
        page, errors = _open(admin, base_url, 1366)
        # the empty Selected chip carries its explanation and no dead × button
        chip = page.locator(".ag2-chip[data-ctx='sel']")
        assert chip.get_attribute("title")
        assert chip.locator(".ag2-x").count() == 0
        assert page.locator(".ag2-chip[data-ctx='brand'] .ag2-x").count() == 1
        # a failed answer: no Open button for a view that does not exist; the admin sees why
        _send(page, "break please")
        page.wait_for_selector(".ag2-card.error")
        assert page.locator(".ag2-card.error button").count() == 0
        assert page.locator(".ag2-card.error .ag2-diag").count() == 1
        assert "nothing usable" in page.locator(".ag2-card.error .ag2-diag").inner_text()
        assert errors == []
        # a plain editor on another account sees the message without the reason
        ctx = _second_account(admin, base_url, "creator")
        page2, errors2 = _open(ctx, base_url, 1366)
        _send(page2, "break please")
        page2.wait_for_selector(".ag2-card.error")
        assert page2.locator(".ag2-card.error .ag2-diag").count() == 0
        assert errors2 == []
        browser.close()
