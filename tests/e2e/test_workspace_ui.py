"""Offline keyboard and text-safety checks with real Chromium."""

from pathlib import Path
import pytest

pw = pytest.importorskip("playwright.sync_api")
EXT = Path(__file__).resolve().parents[2] / "adpilot/api/static/ext"


def test_workspace_keyboard():
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium for Studio tests")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 850})
        page.set_default_timeout(4000)
        page.route("**/*", lambda route: route.abort())
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content('<section id="workspace"></section>')
        page.add_style_tag(path=str(EXT / "55-workspace.css"))
        page.evaluate("""() => {
          const labels={},tokens={background:'#102d3a',foreground:'#ffffff',accent:'#a7efce',family:'Inter',margin_percent:7};
          window.AdPilot={
            safeUrl:url=>url,registerView:v=>window.view=v,on:(k,f)=>window.changeBrand=f,
            i18n:{add:(l,d)=>{if(l==='en')Object.assign(labels,d)}},t:k=>labels[k],
            api:async(path,o={})=>{
              if(path==='/intelligence/capabilities')return {role:'owner',actor:'a',tools:['docs','design','skills','assistant'],providers:['python']};
              if(path==='/docs/search')return {results:[{excerpt:'<img onerror=alert(1)>',section:'Details',section_url:'https://docs.python.org/#a'}]};
              if(path.endsWith('/design-tokens'))return {version:o.method==='PUT'?1:0,tokens,license:'OFL',license_file:'Inter'};
              if(path.endsWith('/preview')&&path.includes('design-tokens'))return {issues:[],can_promote:true,previews:[],contrast:13,accent_contrast:10};
              if(path.startsWith('/marketing-skills?'))return {skills:[{id:'social-post',instruction:'Write'}],locales:['en'],markets:[],products:[]};
              if(path.endsWith('/draft'))return {output:o.body.brand+' copy',status:'draft',id:'abc',version:1};
              if(path==='/assistant/preview')return {units:0,executed_actions:0};
              throw Error(path);
            }
          };
          if(!crypto.randomUUID)Object.defineProperty(crypto,'randomUUID',{value:()=> 'example-001'});
        }""")
        page.add_script_tag(path=str(EXT / "55-workspace.js"))
        page.evaluate(
            "()=>{changeBrand({slug:'acme'});return view.render(document.querySelector('section'));}"
        )
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.textContent") == "Official sources"
        page.keyboard.press("Enter")
        page.get_by_label("Search", exact=True).fill("parser")
        page.get_by_text("Run", exact=True).click()
        assert page.locator("blockquote").inner_text() == "<img onerror=alert(1)>"
        assert not page.locator("img").count()
        page.get_by_text("Brand design", exact=True).click()
        activate = page.get_by_role("button", name="Activate design")
        assert activate.is_disabled()
        page.get_by_role("button", name="Preview").focus()
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.textContent") == "Activate design"
        page.keyboard.press("Enter")
        page.get_by_text("✓ v1").wait_for()
        page.get_by_text("Marketing drafts", exact=True).first.click()
        page.get_by_role("button", name="Create draft").click()
        page.get_by_text("acme copy").wait_for()
        page.get_by_text("Action planner", exact=True).click()
        page.get_by_role("button", name="Preview").last.click()
        page.get_by_text("executed_actions").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        page.evaluate("changeBrand({slug:'second'})")
        assert not page.get_by_text("acme copy").count()
        assert not errors
        browser.close()
