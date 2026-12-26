"""Verify playback with AdPilot's real content policy, no external traffic."""

import base64
import io
from pathlib import Path
import wave
import pytest
from adpilot import csp

pw = pytest.importorskip("playwright.sync_api")


@pytest.mark.parametrize("replay", [False, True])
def test_preview_audio_csp(replay):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(bytes(32000))
    audio = buf.getvalue()
    source = (
        Path(__file__).resolve().parents[2] / "adpilot/api/static/ext/47-twin.js"
    ).read_text()
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page()
        page.set_default_timeout(5500)
        origin = "https://studio.invalid"

        def route(r):
            if r.request.url == origin + "/":
                r.fulfill(
                    body="<main></main>",
                    content_type="text/html",
                    headers={"Content-Security-Policy": csp.DEFAULT},
                )
            elif replay and r.request.url == origin + "/twins/t1/scene-audio":
                r.fulfill(body=audio, content_type="audio/wav")
            else:
                r.abort()

        page.route("**/*", route)
        page.goto(origin)
        page.evaluate(
            """({audio,replay})=>{
        const labels={};
        window.AdPilot={i18n:{add(l,d){if(l==='en')Object.assign(labels,d)}}, t:k=>labels[k]||k,
          registerView(v){window.panel=v}, safeUrl:u=>u, api:async path=>{
          if(path==='/twins')return {available:true,limit:2,owner_preview:replay?'replay':'provider',
            twins:[{id:'t1',name:'Sample',status:'ready',voice:{rung:'economy',status:'ready'},consent:{}}]};
          if(path.startsWith('/twins/scripts'))return {scripts:[]};
          if(!replay&&path==='/twins/t1/economy-preview')return {mp3:audio};
          throw Error('unexpected request');
        }};
        }""",
            dict(audio=base64.b64encode(audio).decode(), replay=replay),
        )
        page.evaluate("()=>{" + source + "\n}")
        page.evaluate("()=>window.panel.render(document.querySelector('main'))")
        page.get_by_text("Sample", exact=True).click()
        page.get_by_text(
            "Play existing scene audio" if replay else "One AI audio preview"
        ).click()
        page.wait_for_function("()=>document.querySelector('audio')?.duration===1")
        assert page.locator("audio").evaluate("a=>a.readyState>0 && !a.error")
        browser.close()


def test_reload_recovers_saved_script_and_retries_reads_only():
    source = (Path(__file__).resolve().parents[2] / "adpilot/api/static/ext/47-twin.js").read_text()
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page()
        page.set_default_timeout(5500)
        page.route("**/*", lambda r: r.fulfill(body="<main></main>", content_type="text/html"))
        page.goto("https://studio.invalid")
        stub = """()=>{
          const d={};window.calls=[];window.scope='one';
          window.AdPilot={i18n:{add(l,o){if(l==='en')Object.assign(d,o)}}, t:k=>d[k]||k,
            safeUrl:u=>u, registerView:v=>window.panel=v, api:async (path,opts)=>{
              calls.push([path,opts.method||'GET']);
              if(path==='/twins')return {studio_scope:scope,twins:[{id:'t1',name:'Sample',status:'ready',
                voice:{rung:'economy',status:'ready'},consent:{}}]};
              if(window.broken)return {};
              return {scripts:[{id:'s1',twin_id:'t1',title:'Private script',status:'failed',
                can_assemble:true,language:'en',scenes:[{text:'Private words'}],aspects:['9:16']}]};
            }};
        }"""

        def start():
            page.evaluate(stub)
            page.evaluate("()=>{" + source + "\n}")
            page.evaluate("()=>panel.render(document.querySelector('main'))")

        start()
        page.get_by_text("Sample", exact=True).click()
        page.get_by_text("Private script", exact=True).click()
        assert "Private" not in page.evaluate("()=>JSON.stringify(sessionStorage)")
        page.reload()
        page.evaluate("()=>window.broken=true")
        start()
        assert page.get_by_role("alert").is_visible()
        assert "No scripts yet" not in page.locator("main").inner_text()
        page.evaluate("()=>window.broken=false")
        page.get_by_text("Retry", exact=True).click()
        page.get_by_text("Finish saved footage · 0 credits").wait_for()
        assert page.locator("h1").inner_text() == "Private script"
        assert all(m == "GET" for _, m in page.evaluate("()=>calls"))
        page.evaluate("()=>{scope='two';return panel.render(document.querySelector('main'))}")
        assert page.get_by_text("Sample", exact=True).is_visible()
        assert "Private script" not in page.locator("main").inner_text()
        browser.close()


def test_saved_look_preflight_and_romanian_hint():
    source = (Path(__file__).resolve().parents[2] / "adpilot/api/static/ext/47-twin.js").read_text()
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.route("**/*", lambda r: r.fulfill(body="<main></main>", content_type="text/html"))
        page.goto("https://studio.invalid")
        page.evaluate("""()=>{
          const d={};window.calls=[];
          const t={id:'t1',name:'Sample',status:'ready',language:'ro',portrait:{url:'/original'},
            looks:[{status:'ready',url:'/blazer',image_id:'look1',prompt:'Navy blazer',auto_direction:'desk'}],
            consent:{},voice:{status:'ready',rung:'economy'}};
          window.AdPilot={i18n:{add(l,o){if(l==='en')Object.assign(d,o)}}, t:k=>d[k]||k,toast:()=>{},
            safeUrl:u=>u,registerView:v=>window.panel=v, api:async (path,opts)=>{
              if(opts.method==='POST')calls.push([path,opts.body]);
              if(path==='/twins')return {premium_in_plan:true,premium_voice:true,twins:[t]};
              if(path==='/twins/t1/hd-check')return {eligible:true,audible_seconds:12};
              if(path==='/twins/scripts')return {...opts.body,id:'s1'};
              return {scripts:[]};
            }};
        }""")
        page.evaluate("()=>{" + source + "\n}")
        page.evaluate("()=>panel.render(document.querySelector('main'))")
        page.get_by_text("Sample", exact=True).click()
        page.get_by_text("Check HD recording · 0 credits").click()
        page.get_by_text("12 audible seconds.", exact=False).wait_for()
        page.get_by_text("New script",exact=True).click()
        assert page.locator("select:has(option[value=look1])").input_value() == "look1"
        assert page.locator("img[alt='Navy blazer']").get_attribute("src") == "/blazer"
        page.locator("textarea").fill("Micro în România.")
        page.get_by_text("Spoken in Romanian as mi-cro. Subtitles keep Micro.", exact=True).wait_for()
        page.locator("textarea").fill("În Micro 3.")
        page.get_by_text("Spoken in Romanian as micro trei. Subtitles keep Micro 3.", exact=True).wait_for()
        page.get_by_text("Add a scene",exact=True).click()
        movement = page.locator("select:has(option[value=podcast])")
        assert movement.count() == 2
        assert movement.last.input_value() == "default"
        assert movement.first.locator('option[value=default]').text_content() == "Automatic · News desk"
        saved = page.locator("select:has(option[value=look1])").first
        saved.select_option("?")
        assert movement.first.locator('option[value=default]').text_content() == "Automatic"
        saved.select_option("look1")
        assert movement.first.locator('option[value=default]').text_content() == "Automatic · News desk"
        movement.first.select_option("wide")
        movement.last.select_option("close")
        page.locator("textarea").last.fill("Micro")
        page.get_by_text("Save",exact=True).click()
        requests = page.evaluate("()=>calls")
        assert [x[0] for x in requests] == ["/twins/t1/hd-check","/twins/scripts"]
        assert [s["direction"] for s in requests[-1][1]["scenes"]] == ["wide","close"]
        assert [s["look_id"] for s in requests[-1][1]["scenes"]] == ["look1","look1"]
        assert requests[-1][1]["scenes"][0]["text"] == "În Micro 3."
        browser.close()


def test_import_set_default_and_remove():
    from PIL import Image
    image = io.BytesIO()
    Image.new("RGB", (380, 420), "navy").save(image, "PNG")
    source = (Path(__file__).resolve().parents[2] / "adpilot/api/static/ext/47-twin.js").read_text()
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(5000)
        page.route("**/*", lambda r: r.fulfill(body="<main></main>", content_type="text/html",
                                               headers={"Content-Security-Policy": csp.DEFAULT}))
        page.goto("https://studio.invalid")
        page.on("dialog", lambda dialog: dialog.accept())
        page.evaluate("""()=>{
          const d={};window.calls=[];
          const t={id:'t1',name:'Sample',status:'ready',language:'ro',portrait:{url:'/original',image_id:'p'},
            looks:[],consent:{},voice:{status:'ready',rung:'economy'}};
          window.AdPilot={i18n:{add(l,o){if(l==='en')Object.assign(d,o)}}, t:k=>d[k]||k,toast:()=>{},
            safeUrl:u=>u,registerView:v=>window.panel=v, api:async (path,opts)=>{
              if(path==='/twins')return {premium_in_plan:true,twins:[t]};
              if(path==='/twins/t1/appearance'){
                const b=opts.body;
                if(b.action==='import'&&b.authorized&&b.image.startsWith('data:image/png;base64,'))
                  t.looks.push({status:'ready',url:'/blazer',image_id:'new',prompt:'Navy'});
                if(b.action==='default')t.default_look_id=b.selected;
                if(b.action==='remove')t.portrait={};
                return t;
              }
              if(path==='/twins/scripts'){
                calls.push(opts.body); return {...opts.body,id:'s'+calls.length,status:'draft'};
              }
              if(path.startsWith('/twins/scripts?'))return {scripts:[]};
              throw Error('unexpected network request');
            }};
        }""")
        page.evaluate("()=>{" + source + "\n}")
        page.evaluate("()=>panel.render(document.querySelector('main'))")
        page.get_by_text("Sample", exact=True).click()
        page.locator("input[type=file]").first.set_input_files(
            {"name": "navy.png", "mimeType": "image/png", "buffer": image.getvalue()})
        page.wait_for_function("()=>[...document.images].some(i=>i.naturalWidth===380)")
        for label in ["Import appearance", "Make default", "Remove photo"]:
            page.get_by_text(label, exact=True).click()
        page.get_by_text("Remove photo", exact=True).wait_for(state="detached")
        page.get_by_text("New script", exact=True).click()
        assert page.locator("select:has(option[value=new])").input_value() == "new"
        browser.close()


def test_render_status_is_read_only_and_stage_aware():
    source = (Path(__file__).resolve().parents[2] / "adpilot/api/static/ext/47-twin.js").read_text()
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(6000)
        page.route("**/*", lambda r: r.fulfill(body="<main></main>", content_type="text/html"))
        page.goto("https://studio.invalid")
        page.evaluate("""()=>{
          const d={};window.calls=[];window.stage='filming scene 2 of 5';
          window.AdPilot={i18n:{add(l,o){if(l==='en')Object.assign(d,o)}},t:k=>d[k]||k,
            toast:()=>{},safeUrl:u=>u,registerView:v=>window.panel=v,api:async (path,opts)=>{
              calls.push([path,opts.method||'GET']);
              if(path==='/twins')return {studio_scope:'qa',twins:[{id:'t1',name:'Sample',status:'ready',
                voice:{rung:'economy',status:'ready'},consent:{}}]};
              if(path==='/jobs/j1')return {status:stage==='done'?'succeeded':'queued',
                createdAt:Date.now()/1000-110,progress:{pct:stage.startsWith('film')?30:92,message:stage}};
              return {scripts:[{id:'s1',twin_id:'t1',title:'Preview',status:stage==='done'?'ready':'rendering',
                credits_used:25,job_id:'j1',language:'ro',scenes:[{text:'Mâine',current:true}],aspects:['9:16']}]};
            }};
        }""")
        page.clock.install()
        page.evaluate("()=>{" + source + "\n}")
        page.evaluate("()=>panel.render(document.querySelector('main'))")
        page.get_by_text("Sample", exact=True).click()
        page.get_by_text("Preview", exact=True).click()
        page.clock.fast_forward(5000)
        page.get_by_text("Animating avatar · 2/5 · 30 %").wait_for()
        assert "Nothing to re-render" not in page.locator("main").inner_text()
        assert "Elapsed 1:5" in page.locator("main").inner_text()
        page.evaluate("()=>window.stage='twin.encode 9:16'")
        page.clock.fast_forward(5000)
        page.get_by_text("Encoding video and audio 9:16 · 92 %").wait_for()
        page.clock.fast_forward(95000)
        page.get_by_text("This step is taking longer", exact=False).wait_for()
        page.evaluate("()=>window.stage='done'")
        page.clock.fast_forward(5000)
        page.get_by_role("progressbar").wait_for(state="detached")
        assert "Rendered — 25 credits." in page.locator("main").inner_text()
        assert all(m == "GET" for _, m in page.evaluate("()=>calls"))
        browser.close()
