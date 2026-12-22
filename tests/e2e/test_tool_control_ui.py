"""Exercise the gated Studio controls in a real browser with no network."""

from pathlib import Path
import json

import pytest

pw = pytest.importorskip("playwright.sync_api")
EXT = Path(__file__).resolve().parents[2] / "adpilot/api/static/ext"


def test_tool_review_and_product_export():
    with pw.sync_playwright() as runtime:
        try:
            browser = runtime.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("install Chromium for Studio tests")
            raise
        page = browser.new_page(viewport={"width": 390, "height": 850})
        page.route("**/*", lambda route: route.abort())
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.set_content('<section id="keys"></section><section id="intel"></section>')
        page.evaluate("""() => {
          const panels = {}, views = {}, labels = {}, hooks = {};
          window.state = {panels, views, hooks, submissions:0};
          window.AdPilot = {
            registerView: v => views[v.id]=v, registerSettingsPanel: p => panels[p.id]=p,
            registerCardAction: () => true, on:(event,fn)=>hooks[event]=fn,
            i18n:{add:(lang,d)=>{if(lang==='en')Object.assign(labels,d)}},
            t:key=>labels[key]||key, toast:()=>{}, esc:x=>String(x), safeUrl:()=>"",
            api:async(path,opts={})=>{
              if(path==='/account/api-keys')return {control:true,catalog:true,scopes:[],keys:[]};
              if(path==='/actions/policy')return {version:1,used_units:0,reviewer_id:'owner'};
              if(path==='/actions/inspect')return {tool:'schedule_post',arguments:opts.body.arguments};
              if(path==='/actions/confirm'){state.submissions++;return {action_id:'approved-01'};}
              if(path==='/brands/shop/intel/export'){
                if(opts.method==='POST'){
                  if(!opts.body.rights_confirmed||opts.body.origin!=='https://shop.example')throw Error('missing rights');
                  return {schema_version:1,records:[{id:'one'}]};
                }
                return {enabled:true,origin:'https://shop.example'};
              }
              return {};
            }
          };
        }""")
        for file in ("40-agency.js", "40-intel.js"):
            page.add_script_tag(path=str(EXT / file))
        page.evaluate("""async () => {
          state.panels['ag-apikeys'].render(document.querySelector('#keys'));
          state.hooks['brand:changed']({slug:'shop',name:'Shop'});
          await state.views['site-intel'].render(document.querySelector('#intel'));
        }""")
        field = page.get_by_label("Review confirmation JSON")
        payload = json.dumps({"arguments": {"caption": "<img src=x>"}})
        field.fill(payload)
        inspect = page.get_by_role("button", name="Validate and inspect")
        approve = page.get_by_role("button", name="Approve and submit once")
        inspect.click()
        pw.expect(approve).to_be_visible()
        assert page.locator("#keys pre img").count() == 0
        field.fill("{}")
        pw.expect(approve).to_have_count(0)
        field.fill(payload)
        inspect.click()
        approve.click()
        pw.expect(page.get_by_text("Submitted · approved-01")).to_be_visible()
        assert page.evaluate("state.submissions") == 1
        export = page.get_by_role("button", name="Export product JSON")
        pw.expect(export).to_be_disabled()
        page.get_by_label("I have permission").check()
        with page.expect_download() as downloaded:
            export.click()
        assert json.loads(downloaded.value.path().read_text())["records"] == [
            {"id": "one"}
        ]
        pw.expect(export).to_be_disabled()
        assert not errors
        browser.close()
