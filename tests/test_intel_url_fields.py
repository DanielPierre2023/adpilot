"""URL fields on brand / extract / map requests accept only http(s), and the
site-reading endpoints are rate limited per account. Offline."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from adpilot.api.schemas import BrandUpsert, ExtractRequest, MapSaveRequest


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "data:text/html,hi", "file:///etc/passwd",
                                 "https://u:p@x.com/", "https://x.com/" + "a" * 3000, "/relative"])
def test_brand_asset_urls_rejected(bad):
    with pytest.raises(ValidationError):
        BrandUpsert(name="A", logo_url=bad)
    with pytest.raises(ValidationError):
        BrandUpsert(name="A", default_landing_url=bad)


def test_brand_urls_accept_bare_domain_and_clear():
    b = BrandUpsert(name="A", url="example.com", default_landing_url="example.com/join", logo_url="")
    assert b.url == "example.com"
    assert b.default_landing_url == "https://example.com/join"
    assert b.logo_url == ""


def test_extract_request_rejects_bad_scheme():
    with pytest.raises(ValidationError):
        ExtractRequest(url="gopher://x")
    assert ExtractRequest(url="https://x.com").url == "https://x.com"


def test_map_save_drops_unsafe_destination():
    r = MapSaveRequest(targets=[{"label": "X", "destination_url": "javascript:alert(1)",
                                 "screenshot": "javascript:x"}])
    t = r.targets[0]
    assert t["destination_url"] == "" and "destination_invalid" in t["risk_flags"]
    assert t["screenshot"] is None


def test_map_save_caps_target_count():
    with pytest.raises(ValidationError):
        MapSaveRequest(targets=[{"label": str(i)} for i in range(61)])


def test_scrape_endpoints_rate_limited(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_RATE_SCRAPE_PER_MIN", "2")
    from adpilot import ratelimit
    from adpilot.brand import extractor

    ratelimit.reset()
    monkeypatch.setattr(extractor, "extract_business", lambda url: {"ok": True})
    c = _client(monkeypatch, tmp_path)
    codes = [c.post("/brands/extract-business", json={"url": "https://x.test"}).status_code
             for _ in range(4)]
    assert codes[:2] == [200, 200]
    assert 429 in codes[2:]
