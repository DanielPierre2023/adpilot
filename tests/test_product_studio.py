"""Product photo studio: one uploaded product photo -> packshot / lifestyle scenes through
Product Lock, run as the ``product.shots`` job, metered as images (reserve -> commit),
pictures in the gallery, account scoping, own-key runs on the account's keys only. The
image router is replaced with a fake: no network."""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _png(color=(200, 30, 30), size=(64, 64)) -> bytes:
    img = Image.new("RGBA", size, (255, 255, 255, 0))
    for x in range(16, 48):
        for y in range(8, 56):
            img.putpixel((x, y), color + (255,))
    b = io.BytesIO()
    img.save(b, format="PNG")
    return b.getvalue()


def _scene_png(w=1024, h=1280) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (w, h), (230, 230, 220)).save(b, format="PNG")
    return b.getvalue()


@pytest.fixture
def studio(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_GALLERY_DIR", str(tmp_path / "gallery"))
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "FAL_KEY", "FAL_API_KEY",
              "IDEOGRAM_API_KEY", "RECRAFT_API_KEY", "ADPILOT_ACCOUNT_SPEND_CAP_USD", "ADPILOT_MONTHLY_CAP"):
        monkeypatch.delenv(k, raising=False)
    import adpilot.config as cfg
    from adpilot import accounts, ratelimit, users

    ratelimit.reset()
    cfg._settings = cfg.Settings()
    users.invalidate()
    accounts.invalidate()
    from adpilot.api.app import app

    def signup(email):
        c = TestClient(app, base_url="https://testserver")
        r = c.post("/auth/signup", json={"email": email, "password": "password1"})
        assert r.status_code == 200, r.text
        return c, r.json()["accountId"]

    admin, _ = signup("admin@x.com")
    acme, acme_id = signup("a@acme.com")
    globex, _ = signup("b@globex.com")
    assert acme.post("/brands", json={"name": "Shop", "slug": "shop", "url": "https://shop.example"}).status_code == 200
    calls = {"run": []}

    def fake_run(task, prompt, w, h, **kw):
        from adpilot.providers import router as R

        calls["run"].append({"task": task, "prompt": prompt, "w": w, "h": h, "adapters": kw.get("adapters")})
        return R.RouteResult(image=_scene_png(w, h), provider="fal", usd=0.03, quality=kw.get("quality", "medium"),
                             attempts=[{"provider": "fal", "ok": True}])

    from adpilot.providers import router as R

    monkeypatch.setattr(R, "available", lambda task, need_reference=False: ["fal"])
    monkeypatch.setattr(R, "run", fake_run)
    return {"admin": admin, "acme": acme, "acme_id": acme_id, "globex": globex, "calls": calls}


def _upload(c) -> str:
    r = c.post("/media/upload", json={"image": "data:image/png;base64," + base64.b64encode(_png()).decode()})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _run_jobs():
    from adpilot import jobs

    for _ in range(5):
        if jobs.run_pending(limit=10)["ran"] == 0:
            break


def test_shots_run_as_a_job_and_are_metered_as_images(studio):
    from adpilot import entitlements as ent

    acme, aid = studio["acme"], studio["acme_id"]
    iid = _upload(acme)
    before = ent.available(aid)
    r = acme.post("/product-studio/shots", json={"image_id": iid, "brand": "shop", "aspect": "4:5",
                                                 "scenes": ["packshot", "on a marble counter next to basil"]})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["credits_reserved"] == 6 and out["byo"] is False and out["status_url"] == f"/jobs/{out['job_id']}"
    assert ent.available(aid) == before - 6                          # reserved before any provider call (2 x 3)
    assert acme.get(f"/jobs/{out['job_id']}").json()["status"] == "queued"
    _run_jobs()
    job = acme.get(f"/jobs/{out['job_id']}").json()
    assert job["status"] == "succeeded", job
    res = job["result"]
    assert res["status"] == "succeeded" and res["credits_used"] == 6 and len(res["images"]) == 2
    assert [i["scene"] for i in res["images"]] == ["packshot", "on a marble counter next to basil"]
    for img in res["images"]:
        assert img["mode"] == "composite" and img["fidelity"] in ("pass", "review") and "original_product_pixels" in img["flags"]
        assert img["engine"] == "i3" and "fal" not in json.dumps(img)       # engines stay opaque
        assert acme.get(img["url"]).status_code == 200                      # in the gallery, owner can load it
        assert studio["globex"].get(img["url"]).status_code in (403, 404)   # another account cannot
    assert ent.available(aid) == before - 6                          # two standard pictures x 3 credits
    prompts = [c["prompt"] for c in studio["calls"]["run"]]
    assert len(prompts) == 2 and "packshot" in prompts[0].lower() and "basil" in prompts[1]
    assert all(c["w"] == 1024 and c["h"] == 1280 and c["adapters"] is None for c in studio["calls"]["run"])
    runs = acme.get("/product-studio/runs").json()
    assert [x["run_id"] for x in runs["runs"]] == [out["run_id"]] and runs["presets"][0] == "packshot"
    assert studio["globex"].get("/product-studio/runs").json()["runs"] == []


def test_shots_validation_and_scoping(studio):
    acme, globex = studio["acme"], studio["globex"]
    iid = _upload(acme)
    assert globex.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"]}).status_code == 404
    assert acme.post("/product-studio/shots", json={"image_id": iid, "scenes": []}).status_code == 422
    assert acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["a"] * 5}).status_code == 422
    assert acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["ab"]}).status_code == 422
    assert acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"], "brand": "nope"}).status_code == 404
    assert acme.post("/product-studio/shots", json={"image_id": "zzzzzzzzzzzzzzzz", "scenes": ["packshot"]}).status_code == 404


def test_own_key_run_uses_only_the_accounts_keys_and_the_byo_allowance(studio):
    from adpilot import entitlements as ent

    admin, acme, aid = studio["admin"], studio["acme"], studio["acme_id"]
    assert admin.post(f"/admin/api/accounts/{aid}/plan", json={"plan": "business"}).status_code == 200
    assert acme.post("/account/keys", json={"provider": "i1", "key": "sk-own-key"}).status_code == 200
    iid = _upload(acme)
    credits0, byo0 = ent.available(aid), ent.available(aid, byo=True)
    r = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["lifestyle"], "mode": "edit"})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["byo"] is True and out["credits_reserved"] == 6            # edit may fall back to a scene (2 x 3)
    assert ent.available(aid) == credits0 and ent.available(aid, byo=True) == byo0 - 6
    _run_jobs()
    job = acme.get(f"/jobs/{out['job_id']}").json()
    assert job["status"] == "succeeded", job
    img = job["result"]["images"][0]
    assert job["result"]["byo"] is True and img["mode"] in ("edit", "composite")
    # the router was handed adapters built from the account's own key only — never house keys
    for c in studio["calls"]["run"]:
        assert c["adapters"] is not None and set(c["adapters"]) == {"openai"}
    assert ent.available(aid) == credits0                                   # credits untouched


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_product_studio_extension_registers_with_all_languages(tmp_path):
    from pathlib import Path

    src = (Path("adpilot/api/static/ext/35-product.js")).read_text(encoding="utf-8")
    assert ".innerHTML" not in src and "eval(" not in src and "new Function" not in src
    stub = r"""
const rec={i18n:{},views:[],links:[]};
global.console={error:(...a)=>{rec.err=a.map(String).join(' ');}};
function el(tag){return {tag,children:[],style:{},attrs:{},classList:{add(){},remove(){}},
  setAttribute(k,v){this.attrs[k]=v;},appendChild(c){this.children.push(c);return c;},
  addEventListener(){},querySelector(){return null;},querySelectorAll(){return [];}};}
global.document={readyState:'complete',head:el('head'),body:el('body'),getElementById:()=>null,
  createElement:el,createTextNode:(t)=>({text:t}),addEventListener(){},querySelector:()=>null};
document.head.appendChild=(c)=>{rec.links.push(c.rel+' '+c.href);return c;};
global.window={AdPilot:{
  i18n:{add:(l,d)=>{rec.i18n[l]=Object.assign(rec.i18n[l]||{},d);}},
  t:(k)=>(rec.i18n.en||{})[k]||k, toast(){}, safeUrl:(u)=>u, api:async()=>({}),
  registerView:(v)=>{rec.views.push({id:v.id,label:v.label,icon:v.icon});return true;},
}};
"""
    f = tmp_path / "run.js"
    f.write_text(stub + src + "\nprocess.stdout.write(JSON.stringify(rec));")
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert rec.get("err") is None
    assert rec["views"] == [{"id": "product", "label": "px.nav", "icon": "image"}]
    assert rec["links"] == ["stylesheet /static/product-studio.css"]
    langs = rec["i18n"]
    assert sorted(langs) == ["de", "el", "en", "fr", "ro"]
    keys = set(langs["en"])
    for lang, d in langs.items():
        assert set(d) == keys, (lang, keys ^ set(d))
        for k in keys:                                     # placeholders agree with English
            assert sorted(re.findall(r"\{\w+\}", d[k])) == sorted(re.findall(r"\{\w+\}", langs["en"][k])), (lang, k)
    used = {k for k in re.findall(r"T\('(px\.[a-zA-Z.]+)'", src) if not k.endswith('.')} | {"px.nav"}
    used |= {f"px.s.{s}" for s in ("packshot", "lifestyle", "outdoor", "flatlay", "luxury", "seasonal")}
    used |= {f"px.st.{s}" for s in ("queued", "running", "succeeded", "failed")}
    used |= {"px.fPass", "px.fReview", "px.fReject"}
    assert used <= keys, used - keys
    from adpilot.api.routes_product import SCENES

    assert set(SCENES) == {"packshot", "lifestyle", "outdoor", "flatlay", "luxury", "seasonal"}


def test_product_studio_stylesheet_is_served(studio):
    r = studio["acme"].get("/static/product-studio.css")
    assert r.status_code == 200 and "text/css" in r.headers["content-type"] and ".px-shot" in r.text
    # the drop zone is a <label> (inline by default): it must lay out as a block box with
    # the icon + hint centred, or the dashed rectangle breaks into pieces (seen live)
    drop = r.text[r.text.index(".px-drop{"):r.text.index("}", r.text.index(".px-drop{"))]
    assert "display:flex" in drop and "flex-direction:column" in drop and "min-height:" in drop


def test_a_run_whose_runner_died_releases_its_credits_on_read(studio):
    """The job has one attempt: when the runner dies mid-run, the stale lease marks the job
    failed without calling the handler again. Reading the runs then releases the held
    credits (once) and shows the run as failed, not 'working' forever."""
    from adpilot import entitlements as ent
    from adpilot import jobs
    from adpilot.api import routes_product as rp

    acme, aid = studio["acme"], studio["acme_id"]
    iid = _upload(acme)
    before = ent.available(aid)
    out = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot", "luxury"]}).json()
    assert ent.available(aid) == before - 6                          # two standard pictures x 3 credits
    # the runner picked the job up, marked the run running, then the container went away
    job = jobs.get(out["job_id"], aid)
    jobs._update(job, status="running", attempts=1, leaseUntil=1.0)
    rec = rp._store().get_record(rp.RUNS, out["run_id"], aid)
    rp._store().put_record(rp.RUNS, out["run_id"], {**rec, "status": "running"}, aid)
    _run_jobs()
    assert acme.get(f"/jobs/{out['job_id']}").json()["status"] == "failed"
    assert studio["calls"]["run"] == []                                # the handler never ran again
    run = acme.get("/product-studio/runs").json()["runs"][0]
    assert run["status"] == "failed" and run["credits_used"] == 0
    assert ent.available(aid) == before                                # the 2 credits came back
    acme.get("/product-studio/runs")
    assert ent.available(aid) == before                                # ... exactly once


def test_an_error_outside_the_scene_loop_releases_the_credits(studio, monkeypatch):
    from adpilot import accounts
    from adpilot import entitlements as ent

    acme, aid = studio["acme"], studio["acme_id"]
    iid = _upload(acme)
    before = ent.available(aid)
    out = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"]}).json()
    assert ent.available(aid) == before - 3                          # one standard picture = 3 credits
    real = accounts.get_or_create

    def boom(a, *k, **kw):
        if a == aid:
            raise RuntimeError("account store down")
        return real(a, *k, **kw)

    monkeypatch.setattr(accounts, "get_or_create", boom)
    _run_jobs()
    monkeypatch.setattr(accounts, "get_or_create", real)
    assert acme.get(f"/jobs/{out['job_id']}").json()["status"] == "failed"
    run = acme.get("/product-studio/runs").json()["runs"][0]
    assert run["status"] == "failed" and run["error"]
    assert ent.available(aid) == before


def test_commit_and_release_settle_a_run_only_once(studio, monkeypatch):
    """A put_record failure after the scenes (post-loop) must not leave credits held,
    and a release after the job already settled must not refund the billed credits."""
    from adpilot import entitlements as ent
    from adpilot.api import routes_product as rp

    acme, aid = studio["acme"], studio["acme_id"]
    iid = _upload(acme)
    before = ent.available(aid)
    out = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"]}).json()
    _run_jobs()
    assert acme.get(f"/jobs/{out['job_id']}").json()["status"] == "succeeded"
    assert ent.available(aid) == before - 3                          # one standard picture = 3 credits
    rp._fail_run(out["run_id"], aid, "late failure")                   # e.g. a racing reconcile
    assert ent.available(aid) == before - 3                          # one standard picture = 3 credits
    assert acme.get("/product-studio/runs").json()["runs"][0]["status"] == "succeeded"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_cost_note_matches_what_the_server_reserves(studio, tmp_path):
    """The studio's cost note multiplies the units by the quality's credit weight (Premium
    pictures are the premium tier) and follows quality changes; the weights come from the
    server, so the note equals the reservation."""
    from pathlib import Path

    acme = studio["acme"]
    assert studio["admin"].post(f"/admin/api/accounts/{studio['acme_id']}/plan",
                                json={"plan": "business"}).status_code == 200
    table = acme.get("/product-studio/runs").json()["credits_per_image"]
    assert table == {"low": 3, "medium": 3, "high": 4}            # Dec 2026 weights (standard 3, premium 4)
    iid = _upload(acme)
    src = Path("adpilot/api/static/ext/35-product.js").read_text(encoding="utf-8")
    assert "quality.addEventListener('change', costNote)" in src
    fn = re.search(r"function reserveCredits\(.*?\n  \}\n", src, re.S).group(0)
    cases = [(2, "composite", "high"), (4, "edit", "high"), (3, "composite", "medium"), (1, "edit", "low")]
    js = fn + "process.stdout.write(JSON.stringify(%s.map(function(c){return reserveCredits(c[0],c[1],c[2],%s);})));" % (
        json.dumps(cases), json.dumps(table))
    f = tmp_path / "cost.js"
    f.write_text(js)
    out = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    shown = json.loads(out.stdout)
    assert shown == [8, 32, 9, 6]
    for (n, mode, q), want in zip(cases, shown):
        scenes = ["packshot", "lifestyle", "outdoor", "flatlay"][:n]
        r = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": scenes, "mode": mode, "quality": q})
        assert r.status_code == 202, r.text
        assert r.json()["credits_reserved"] == want, (n, mode, q)


def test_a_rejected_edit_is_charged_as_one_picture_plus_its_fallback_and_the_help_says_so(studio, monkeypatch):
    """Edit mode: an edit rejected for drift is followed by a generated-scene fallback,
    and both AI pictures are billed (the reserved two units). The help (every language),
    the docs and the studio note say so rather than 'one picture per scene'."""
    from pathlib import Path

    from adpilot import docs_page
    from adpilot import entitlements as ent
    from adpilot.generate import product_lock
    from adpilot.help_center import CONTENT

    def fake_lock(product, prompt, **kw):
        return product_lock.LockResult(png=_scene_png(64, 80), mode="composite", provider="fal", usd=0.06,
                                       fidelity={"verdict": "pass"}, cutout_method="alpha",
                                       flags=["original_product_pixels", "ai_generated_scene"],
                                       attempts=[{"provider": "openai", "ok": True, "rejected": "drift"},
                                                 {"provider": "fal", "ok": True}])

    monkeypatch.setattr(product_lock, "lock", fake_lock)
    acme, aid = studio["acme"], studio["acme_id"]
    iid = _upload(acme)
    before = ent.available(aid)
    out = acme.post("/product-studio/shots", json={"image_id": iid, "scenes": ["packshot"], "mode": "edit"}).json()
    _run_jobs()
    res = acme.get(f"/jobs/{out['job_id']}").json()["result"]
    assert res["credits_used"] == 6 and len(res["images"]) == 1 and ent.available(aid) == before - 6
    for lang, c in CONTENT.items():
        note = next(v for k, v in _walk(c) if k == "product" and "notes" in v)["notes"][0]
        assert "[[px.modeEdit]]" in note, lang                   # the edit-mode charge is spelled out
    assert "rejected edit counts as one picture plus" in Path(docs_page.en.__file__).read_text(encoding="utf-8")
    src = Path("adpilot/api/static/ext/35-product.js").read_text(encoding="utf-8")
    assert "mode.value === 'edit' ? ' ' + T('px.costEdit')" in src


def _walk(d):
    for k, v in d.items():
        if isinstance(v, dict):
            yield k, v
            yield from _walk(v)
