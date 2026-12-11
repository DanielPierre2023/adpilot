"""One Meta Graph / Marketing API version for every Meta call, plus the sunset warning."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from adpilot import meta_graph

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("META_GRAPH_VERSION", raising=False)
    monkeypatch.delenv("META_API_VERSION", raising=False)


def test_default_is_current_version():
    assert meta_graph.graph_version() == "v27.0"
    assert meta_graph.graph_base() == "https://graph.facebook.com/v27.0"
    assert meta_graph.graph_version_warning(today=date(2026, 12, 11)) is None


def test_env_override_and_legacy_alias(monkeypatch):
    monkeypatch.setenv("META_API_VERSION", "v26.0")
    assert meta_graph.graph_version() == "v26.0"
    monkeypatch.setenv("META_GRAPH_VERSION", "v25.0")
    assert meta_graph.graph_version() == "v25.0"


@pytest.mark.parametrize("bad", ["v27", "27.0", "v27.0/../x", "v27.0?a=b", "https://evil", " "])
def test_malformed_version_falls_back(monkeypatch, bad):
    monkeypatch.setenv("META_GRAPH_VERSION", bad)
    assert meta_graph.graph_version() == "v27.0"


def test_warning_uses_earlier_marketing_sunset():
    # v25.0: Marketing API retires 2027-02-23, Graph API 2028-07-29
    assert meta_graph.sunset("v25.0") == date(2027, 2, 23)
    msg = meta_graph.graph_version_warning(today=date(2026, 12, 11), version="v25.0")
    assert msg and "2027-02-23" in msg
    assert meta_graph.graph_version_warning(today=date(2026, 9, 1), version="v25.0") is None


def test_retired_version_warns():
    msg = meta_graph.graph_version_warning(today=date(2026, 12, 11), version="v21.0")
    assert msg and "retired" in msg


def test_no_hardcoded_graph_versions_in_code():
    offenders = []
    for path in (ROOT / "adpilot").rglob("*.py"):
        if path.name == "meta_graph.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "facebook.com/v" in text or '"v21.0"' in text:
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_page_publish_and_oauth_use_configured_version(monkeypatch):
    from adpilot.publish import oauth, publishers

    import httpx

    from adpilot.publish import graph

    monkeypatch.setenv("META_GRAPH_VERSION", "v26.0")
    seen = []

    def handler(request):
        seen.append((request.method, str(request.url).split("?")[0]))
        body = {"id": "1_2"} if request.method == "POST" else {"permalink_url": "https://www.facebook.com/1/posts/2"}
        return httpx.Response(200, json=body)

    monkeypatch.setattr(graph, "_transport", httpx.MockTransport(handler))
    res = publishers._publish_meta({"token": "tok", "target": "123"}, {"caption": "hello"})
    assert res["ok"] is True and res["permalink"] == "https://www.facebook.com/1/posts/2"
    assert seen == [("POST", "https://graph.facebook.com/v26.0/123/feed"),
                    ("GET", "https://graph.facebook.com/v26.0/1_2")]

    monkeypatch.setattr(oauth, "get_config", lambda: {"app_id": "app", "app_secret": "s",
                                                      "configured": True, "source": "env"})
    monkeypatch.setattr(oauth, "new_state", lambda **k: "state123")
    url = oauth.auth_url("https://example.test/cb")
    assert url.startswith("https://www.facebook.com/v26.0/dialog/oauth?")


def test_marketing_api_uses_configured_version_and_instagram_user_id(monkeypatch):
    from adpilot.models import AdCopy, AdVariant, Campaign, Objective, Platform
    from adpilot.platforms.meta import MetaPublisher

    monkeypatch.setenv("META_GRAPH_VERSION", "v26.0")
    pub = MetaPublisher(credentials={"access_token": "t", "ad_account_id": "act_1",
                                     "page_id": "p1", "instagram_id": "ig1"})
    assert pub.base == "https://graph.facebook.com/v26.0"
    camp = Campaign(id="c1", brand="acme", platform=Platform.meta, objective=Objective.traffic,
                    daily_budget=10, landing_url="https://acme.test")
    v = AdVariant(id="v1", platform=Platform.meta, objective=Objective.traffic,
                  ad_copy=AdCopy(platform=Platform.meta, headline="H", primary_text="P"))
    payload = pub._build_campaign_payload(camp, [v])
    spec = payload["creatives"][0]["object_story_spec"]
    assert spec["instagram_user_id"] == "ig1"
    assert "instagram_actor_id" not in spec
