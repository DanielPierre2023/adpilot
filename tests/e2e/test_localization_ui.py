"""The isolated media view in a real browser, without credentials or network access."""
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
EXT = Path(__file__).resolve().parents[2] / "adpilot/api/static/ext"


def test_localization_review_and_edit():
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium for Studio tests")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 850})
        page.set_default_timeout(5000)
        page.route("**/*", lambda route: route.abort())
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content('<main id="media"></main>')
        page.add_style_tag(path=str(EXT / "31-localization.css"))
        page.evaluate("""() => {
          window.AdPilot = {
            registerView: v => window.view=v, on:()=>{}, confirm:async()=>true,
            i18n:{add(){},locale:()=>'en'},
            api:async(path,o={})=>{
              if(path==='/brands')return [{name:'Demo',slug:'demo'}];
              if(path.startsWith('/videos?'))return {videos:[{brand:'demo',docId:'v1',title:'Demo',videoId:'video_123'}]};
              if(path.endsWith('/versions'))return o.body?{id:'sample1',approved:o.body.approved}:{versions:[],credits:2};
              if(path.endsWith('/import'))return {cues:[{source:'Prețul nu include TVA.',start:0,end:2300,text:''}]};
              if(path.endsWith('/analyze'))return {issues:[o.body.cues[0].text.includes('not')?[]:['negative']],clips:[]};
              if(path.includes('/subtitles?'))return {data:'1\\n00:00:00,000 --> 00:00:02,300\\nPrice does not include VAT.\\n'};
              if(path.endsWith('/render'))return {job_id:'fixture'};
              if(path==='/jobs/fixture')return {status:'succeeded',result:{video_id:'result_123',aspect:'9:16',language:'en'}};
              throw Error(path);
            }
          };
        }""")
        page.add_script_tag(path=str(EXT / "31-localization.js"))
        page.evaluate("()=>view.render(document.querySelector('main'))")
        page.locator(".lc-side select").first.select_option("v1")
        page.get_by_label("I have the rights").check()
        page.locator("input[type=file]").last.set_input_files(
            dict(name="sample.srt", mimeType="text/plain", buffer=b"example"))
        page.locator("textarea").last.fill("Price includes VAT.")
        page.get_by_text("Check offer", exact=True).click()
        page.locator(".lc-error").wait_for()
        assert not page.get_by_text("Export SRT", exact=True).is_visible()
        page.locator("textarea").last.fill("Price does not include VAT.")
        page.get_by_text("Approve version", exact=True).click()
        with page.expect_download() as downloaded:
            page.get_by_text("Export SRT", exact=True).click()
        assert "Price does not include VAT." in downloaded.value.path().read_text()
        page.get_by_text("Create MP4", exact=True).click()
        page.locator(".lc-main a").wait_for()
        for width in [390, 1200]:
            page.set_viewport_size(dict(width=width, height=950))
            assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.locator("textarea").last.fill("Changed.")
        assert not page.get_by_text("Export SRT", exact=True).is_visible()
        assert not errors, errors
        browser.close()
