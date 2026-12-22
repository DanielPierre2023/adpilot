"""Chromium tests with fully local fixtures and denied browser egress."""

from pathlib import Path
import pytest
from adpilot.webtools import rebuild, recipe
from adpilot.intelligence.design import Tokens

pw = pytest.importorskip("playwright.sync_api")
EXT = Path(__file__).resolve().parents[2] / "adpilot/api/static/ext"
DOC = """<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Island</title></head><body><main><h1>Island studio</h1><p>Visit a class.</p>
<h2>Printing</h2><p>Use a press.</p><img src="https://blocked.invalid/tracker" alt="Workshop">
<script>document.body.innerHTML='broken'</script></main></body></html>"""


def test_two_viewports_and_oversize():
    try:
        results = recipe.inspect(DOC, {"headless": True})
        bad = recipe.inspect(
            DOC.replace("<main>", '<main style="width:700px">'), {"headless": True}
        )
    except pw.Error as exc:
        if "Executable doesn't exist" in str(exc):
            pytest.skip("install chromium")
        raise
    assert [r["width"] for r in results] == [390, 1440]
    assert all(
        r["main"]
        and r["title"]
        and r["headings"] == 1
        and not r["overflow"]
        and r["missing_alt"] == 0
        for r in results
    )
    assert bad[0]["overflow"] and not bad[1]["overflow"]
    assert "Island" not in str(results)


@pytest.fixture
def page():
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install chromium")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.route("**/*", lambda r: r.abort())
        page.set_default_timeout(3500)
        yield page
        browser.close()


def exported():
    return rebuild.render(
        rebuild.extract(DOC, None).model_dump(), Tokens().model_dump()
    )


def test_offline_export(page):
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    page.set_content(exported())
    assert page.get_by_role("heading", level=1).inner_text() == "Island studio"
    assert page.locator("main section").count() == 1
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "Skip to content"
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id") == "content"
    for width in (320, 390, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not requests


def test_studio_controls(page):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_content('<section id="app"></section>')
    page.add_style_tag(path=str(EXT / "56-webtools.css"))
    page.evaluate(
        """html=>{
        const labels={},rid="site"+"a".repeat(32);
        const site={brand:"acme",html,id:rid,version:1,model:{title:"Island studio",intro:"Visit a class.",sections:[],layout:"cards",language:"en"},expires:2000000000};
        const run={brand:"acme",id:"br"+"b".repeat(32),status:"queued",checks:[]};
        if(!crypto.randomUUID)Object.defineProperty(crypto,'randomUUID',{value:()=> 'example-001'});
        window.AdPilot={
          registerView:v=>window.view=v,safeUrl:u=>u,on:(k,f)=>window.changeBrand=f,
          i18n:{add:(l,d)=>{if(l==='en')Object.assign(labels,d)}},t:k=>labels[k],
          api:async(path,o={})=>{
             if(path.startsWith('/web-tools'))return {origin:"https://acme.example",browser:true,rebuild:true,places:5,owner:true};
             if(path==='/browser-runs')return run;
             if(path.endsWith('/cancel'))return {...run,status:'cancelled'};
             if(path==='/site-rebuilds')return site;
             if(path.endsWith('/approve')&&o.body.rights_confirmed)return {...site,approved:true,version:2};
             if(path.startsWith('/places/'))return {attribution:'Google Maps',results:[{place_id:'abc',name:'<img onerror=alert(1)>',address:'Sample',attributions:[{provider:'Data source'}]}]};
             throw Error(path);
          }
        };
    }""",
        exported(),
    )
    page.add_script_tag(path=str(EXT / "56-webtools.js"))
    page.evaluate(
        "()=>{ changeBrand({slug:'acme'});return view.render(document.querySelector('section')); }"
    )
    page.get_by_text("Browser checks", exact=True).click()
    start = page.get_by_role("button", name="Start", exact=True).first
    assert start.is_disabled()
    page.get_by_role("checkbox").first.check()
    start.click()
    page.get_by_role("button", name="Cancel").click()
    page.get_by_text("cancelled", exact=True).wait_for()
    page.get_by_text("Website rebuild", exact=True).click()
    page.get_by_role("checkbox").last.check()
    page.get_by_role("button", name="Start", exact=True).last.click()
    frame = page.frame_locator("iframe")
    assert frame.locator("h1").inner_text() == "Island studio"
    assert page.locator("iframe").get_attribute("sandbox") == ""
    assert page.evaluate("document.querySelector('iframe').contentDocument===null")
    approve = page.get_by_role("button", name="Approve version")
    assert approve.is_disabled()
    page.get_by_role("checkbox").last.check()
    approve.click()
    page.get_by_text("Download HTML", exact=True).wait_for()
    page.get_by_label("H1", exact=True).fill("Changed")
    assert not page.get_by_text("Download HTML", exact=True).count()
    page.get_by_text("Places research", exact=True).click()
    page.get_by_label("Business or location").fill("coffee")
    page.get_by_role("button", name="Search", exact=True).click()
    page.get_by_text("Google Maps", exact=True).wait_for()
    page.get_by_text("Data source", exact=True).wait_for()
    assert not page.locator("img").count()
    page.get_by_role("button", name="Clear").click()
    assert not page.get_by_text("Data source", exact=True).count()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors


def test_places_byok_and_sample(page):
    page.set_content('<section id="app"></section>')
    page.add_style_tag(path=str(EXT / "56-webtools.css"))
    page.evaluate("""()=>{
      let connected=false,revision=0;
      const labels={};
      window.AdPilot={registerView:v=>window.view=v,safeUrl:u=>u,on:()=>{},
        i18n:{add:(l,d)=>{if(l==='en')Object.assign(labels,d)}},t:k=>labels[k],
        api:async(path,{body}={})=>{
          if(path==='/web-tools')return {places_key:{configured:connected,revision,eligible:true},places_sample:true,places:connected?25:0};
          if(path==='/places/sample')return {attribution:'Offline test',results:[]};
          if(path!=='/places/key'||body.revision!==revision||(!body.remove&&!body.accept_billing))throw Error(path);
          connected=!body.remove;revision++;
        }};
    }""")
    page.add_script_tag(path=str(EXT / "56-webtools.js"))
    page.evaluate("()=>view.render(document.querySelector('section'))")
    page.get_by_text("Places research", exact=True).click()
    page.get_by_role("button", name="Search", exact=True).click()
    page.get_by_text("Offline test").wait_for()
    key = page.locator("summary").first
    key.click()
    field = page.locator("input[type=password]")
    field.fill("AIza" + "x" * 35)
    save = page.get_by_role("button", name="Connect key", exact=True)
    assert save.is_disabled()
    page.get_by_role("checkbox").check()
    save.click()
    key.click()
    assert field.input_value() == ""
    page.get_by_role("button", name="Disconnect key").click()
    page.get_by_text("Places research", exact=True).click()
    page.get_by_text("Offline sample", exact=False).wait_for()
