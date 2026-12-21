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
