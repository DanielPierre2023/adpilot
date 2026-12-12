"""Integration of the intelligence track's AI provenance marking (EU AI Act Art. 50)
with the render track's layout engine: every creative drawn on an AI-generated
background carries the IPTC "compositeSynthetic" marking, whichever route renders it."""
from __future__ import annotations

import io

import pytest
from PIL import Image


@pytest.fixture()
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users

    users.invalidate()
    accounts.invalidate()
    return tmp_path


def _photo() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (640, 800), (40, 90, 120)).save(buf, "PNG")
    return buf.getvalue()


def _doc(bg_id: str, provider: str):
    from adpilot import creative_doc as cd

    return cd.CreativeDoc(id="d1", width=540, height=675,
                          background=cd.Background(asset_id=bg_id, provider=provider),
                          layers=[cd.TextLayer(id="h", text="Hello", x=.1, y=.1, w=.8, h=.2)])


def test_creatives_on_an_ai_background_are_marked(env):
    from adpilot import creative_doc as cd
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    bg = gallery.save(_photo(), account_id="acme")[0]
    png = cd.render_png(_doc(bg, "openai"), "acme")
    assert digital_source_type(png) == "compositeSynthetic"
    Image.open(io.BytesIO(png)).verify()                     # still a valid PNG


def test_creatives_on_an_own_photo_are_not_marked(env):
    from adpilot import creative_doc as cd
    from adpilot import gallery
    from adpilot.shield.provenance import digital_source_type

    bg = gallery.save(_photo(), account_id="acme")[0]
    assert digital_source_type(cd.render_png(_doc(bg, ""), "acme")) is None
    assert digital_source_type(cd.render_png(_doc(bg, "upload"), "acme")) is None
