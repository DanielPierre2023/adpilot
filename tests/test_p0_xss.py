"""Output encoding: the studio's URL/HTML sinks, the server-side angle clamp and the
creative template's autoescaping."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

STUDIO = Path(__file__).resolve().parents[1] / "adpilot" / "api" / "studio.html"


# --------------------------------------------------------------------------- #
# studio.html helpers, executed in node
# --------------------------------------------------------------------------- #
def _fn(src: str, name: str) -> str:
    m = re.search(r"^function " + name + r"\(.*?^}\n", src, re.S | re.M)
    if not m:  # one-line helper
        m = re.search(r"^function " + name + r"\(.*$", src, re.M)
    assert m, name
    return m.group(0)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_safe_url_and_esc_in_node(tmp_path):
    html = STUDIO.read_text()
    code = "const location={origin:'https://app.example'};\n" + _fn(html, "esc") + "\n" + _fn(html, "safeUrl")
    cases = {
        "javascript:alert(1)": "", " JaVaScRiPt:alert(1)": "", "vbscript:x": "",
        "data:text/html;base64,PHNjcmlwdD4=": "", "data:image/svg+xml;base64,PHN2Zz4=": "",
        "https://ok.example/a?b=1": "https://ok.example/a?b=1",
        "/gallery/abc.png": "https://app.example/gallery/abc.png",
        "": "",
    }
    code += "\nconst out={};\n"
    for k in cases:
        code += f"out[{json.dumps(k)}]=safeUrl({json.dumps(k)});\n"
    code += "out.__img=safeUrl('data:image/png;base64,iVBORw0KGgo=','img');\n"
    code += "out.__imgNotForLinks=safeUrl('data:image/png;base64,iVBORw0KGgo=');\n"
    code += "out.__esc=esc('<img src=x onerror=\"a\">\\'');\n"
    code += "console.log(JSON.stringify(out));\n"
    f = tmp_path / "t.js"
    f.write_text(code)
    res = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    for k, v in cases.items():
        assert out[k] == v, (k, out[k])
    assert out["__img"].startswith("data:image/png;base64,")
    assert out["__imgNotForLinks"] == ""
    assert "<" not in out["__esc"] and '"' not in out["__esc"] and "'" not in out["__esc"]


def test_studio_sinks_use_esc_and_safe_url():
    html = STUDIO.read_text()
    # the angle label and the creative image in renderResults
    assert "${esc(ANG[x.angle]||x.angle)}" in html
    assert "const img=safeUrl(x.image||x.image_url||'','img');" in html
    assert '<img src="${img}">' not in html
    # links / media only through safeUrl
    assert 'href="${u}"' not in html
    assert "const vurl=safeUrl(r.video_url);" in html
    # no inline JS built from server data for campaign rows / edited creatives
    assert "onclick=\"openCampaign(" not in html
    assert "onclick=\"openEditor('${" not in html
    # brand palette swatches only accept hex colours
    assert "/^#[0-9a-f]{3,8}$/i.test(byRole[r]||'')" in html


# --------------------------------------------------------------------------- #
# server-side: director angle clamp
# --------------------------------------------------------------------------- #
def test_director_clamps_model_supplied_angle():
    from adpilot.generate.director import FUNNEL_ROLE, direct_campaign
    from adpilot.models import BrandProfile, Objective, Platform

    class R:
        def chat_json(self, system, user, max_tokens=1200):
            return {"concepts": [
                {"angle": "<img src=x onerror=alert(1)>", "headline": "H", "primary_text": "P", "cta": "Learn More"},
                {"angle": "How-To", "headline": "H2", "primary_text": "P2", "cta": "Learn More"},
            ]}

    b = BrandProfile(slug="demo", name="Demo", url="https://demo.example")
    out = direct_campaign(b, Platform.meta, Objective.traffic, 2, "en", router=R())
    assert [c["angle"] for c in out][1] == "how"
    assert all(c["angle"] in FUNNEL_ROLE for c in out)


# --------------------------------------------------------------------------- #
# server-side: the ad template is autoescaped; CSS values are validated
# --------------------------------------------------------------------------- #
def _render(**brand_kw):
    from adpilot.generate import creative
    from adpilot.models import BrandProfile, CreativeFormat

    b = BrandProfile(slug="demo", name=brand_kw.pop("name", "Demo"), url="https://demo.example", **brand_kw)
    ctx = creative.build_context(b, CreativeFormat.square, 1080, 1080,
                                 "<script>alert(1)</script>", "sub <b>x</b>", "Go\"><svg onload=1>")
    return creative._env.get_template("ad.html.j2").render(**ctx)


def test_ad_template_escapes_text():
    html = _render(name="<i>Brand</i>")
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert "<svg onload" not in html
    assert "<i>Brand</i>" not in html


def test_ad_template_rejects_css_injection():
    from adpilot.models import BrandColor

    html = _render(fonts=["x'; } </style><script>alert(1)</script>"],
                   colors=[BrandColor(hex="red;}</style><script>alert(2)</script>", role="primary")])
    assert "<script>alert" not in html
    assert "'Inter'" in html                      # font fell back to the constant stack
