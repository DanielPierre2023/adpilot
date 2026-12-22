"""UI tests use local documents with all network requests denied."""

from pathlib import Path
import os
import time
import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[2] / "adpilot"


@pytest.fixture
def page():
    with pw.sync_playwright() as runtime:
        try:
            headed = os.getenv("ADPILOT_TEST_HEADED") == "1"
            browser = runtime.chromium.launch(headless=not headed, chromium_sandbox=headed)
        except pw.Error as exc:
            if not headed and "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.route("**/*", lambda r: r.abort())
        page.set_default_timeout(4000)
        yield page
        browser.close()


def offer(page, expires=60):
    job = dict(
        text="<script>ignored</script>",
        job="ab",
        app="adpilot-private-pad",
        expires=time.time() + expires,
    )
    page.evaluate("job=>pad.preview(job)", job)
    return job


def test_local_consent_and_undo(page):
    page.set_content((ROOT / "private_tools/pad.html").read_text())
    box = page.locator("#pad")
    box.fill("Previous text")
    job = offer(page)
    assert page.locator("#preview").inner_text() == job["text"]
    assert box.input_value() == "Previous text"
    assert not page.evaluate("job=>pad.apply(job)", job)
    offer(page)
    page.get_by_text("Append once").click()
    assert page.evaluate("pad.take()") == "accept"
    assert page.evaluate("job=>pad.apply(job)", job)
    assert not page.evaluate("job=>pad.apply(job)", job)
    assert box.input_value() == "Previous text" + job["text"]
    page.get_by_text("Undo insertion").click()
    assert box.input_value() == "Previous text"
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


def test_cancel_blur_stop_and_stale(page):
    page.set_content((ROOT / "private_tools/pad.html").read_text())
    offer(page, -1)
    assert page.evaluate("pad.take()") == "decline"
    job = offer(page)
    page.get_by_text("Append once").click()
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    assert page.evaluate("pad.take()") == "decline"
    assert not page.evaluate("job=>pad.apply(job)", job)
    job = offer(page)
    page.get_by_text("Append once").click()
    page.get_by_text("Emergency stop").click()
    assert not page.evaluate("job=>pad.apply(job)", job)
    assert page.evaluate("pad.take()") == "stop"
    offer(page)
    assert page.get_by_text("Append once").is_disabled()
    assert page.locator("#pad").input_value() == ""


def test_studio_owner_controls(page):
    page.set_content("<section></section>")
    ext = ROOT / "api/static/ext"
    page.add_style_tag(path=str(ext / "57-private.css"))
    page.evaluate("""()=>{
      const labels={},voice={enabled:true,device:'xyz',expires:Date.now()/1000+120,name:'Test',app:'chatterbox-turbo-en'};
      window.sent=[];
      if(!crypto.randomUUID)Object.defineProperty(crypto,'randomUUID',{value:()=> 'example-001'});
      window.AdPilot={
        registerView:v=>window.view=v,safeUrl:u=>u,i18n:{add:(l,d)=>{if(l==='en')Object.assign(labels,d)}},t:k=>labels[k],
        api:async(path,o={})=>{
          if(path==='/devices')return {desktop:{enabled:true},voice};
          if(path==='/devices/pair')return {account:'demo',code:'temporary',expires:Date.now()/1000+60};
          if(path==='/twins')return {twins:[{name:'Twin 1',id:'t1',language:'en',status:'ready',consent:{encrypted:true,checks:{code_heard:true}}}]};
          if(path.endsWith('/consent')){voice.grant={id:'g1',...o.body,expires:Date.now()/1000+90};return {};}
          if(path==='/local-voice'){sent.push(o.body);return {};}
          if(path.endsWith('/consent/g1')){voice.grant=null;return {};}
          throw Error(path);
        }
      };
    }""")
    page.add_script_tag(path=str(ext / "57-private.js"))
    page.evaluate("view.render(document.querySelector('section'))")
    page.get_by_label("Device name").fill("Home")
    page.get_by_role("button", name="Pair device").click()
    page.get_by_text("temporary").wait_for()
    grant = page.get_by_role("button", name="Grant consent")
    assert grant.is_disabled()
    page.get_by_role("checkbox").check()
    page.get_by_label("Minutes").fill("5")
    assert grant.is_disabled()
    page.get_by_role("checkbox").check()
    grant.click()
    page.get_by_role("textbox", name="Text", exact=True).fill("Speech")
    page.get_by_text("Send task").click()
    assert page.evaluate("sent[0].grant") == "g1"
    page.get_by_text("Revoke consent").click()
    assert grant.is_disabled()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


@pytest.mark.parametrize("authorized", [True, False])
def test_device_loop_checks_live_grant_before_insert(page, authorized):
    from adpilot.private_tools.device import desktop

    job = dict(
        text="Approved line",
        job="job1",
        app="adpilot-private-pad",
        expires=time.time() + 60,
    )
    events = []

    class Endpoint:
        def poll(self):
            events.append("offer")
            return job

        def authorize(self, task):
            assert task == job
            events.append("approved")

        def active(self, task):
            events.append("checked")
            return authorized

        def finish(self, task, status):
            events.append(status)

    class Window:
        ticks = 0

        def __getattr__(self, key):
            return getattr(page, key)

        def wait_for_timeout(self, ms):
            self.ticks += 1
            if self.ticks == 1:
                page.get_by_text("Append once").click()
            elif self.ticks == 2:
                page.get_by_text("Emergency stop").click()
            else:
                pytest.fail("stop ignored")

    desktop(Window(), Endpoint())
    assert events == ["offer", "approved", "checked"] + (
        ["completed"] if authorized else []
    )
    assert page.locator("#pad").input_value() == ("Approved line" if authorized else "")
    assert not page.locator("#preview").inner_text()
