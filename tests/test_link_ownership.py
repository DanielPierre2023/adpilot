"""The link-ownership self-diagnosis (publish/link_ownership.py and
GET /publish/connections/{cid}/link-ownership): why Facebook refuses the creative on
the link card, named precisely from what the Page token can read.

Every Graph call goes to tests/graph_fake.py: nothing reaches Meta.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from graph_fake import FakeGraph, graph_error

ORIGIN = "https://studio.example"
LINK = "https://mouflon.top"
OWNED = {"id": LINK, "ownership_permissions": {"can_customize_link_posts": True}}
NOT_OWNED = {"id": LINK, "ownership_permissions": {"can_customize_link_posts": False}}
ME = {"id": "111", "name": "ADD Individual Solutions"}
BIZ = {"id": "111", "business": {"id": "1503237961763864", "name": "Add Individual Solutions Ltd"}}
NO_BIZ = {"id": "111"}


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ADPILOT_PUBLIC_ORIGIN", ORIGIN)
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot import accounts, users
    from adpilot.publish import link_card

    users.invalidate()
    accounts.invalidate()
    link_card.forget()
    fake = FakeGraph(monkeypatch)
    from adpilot.api.app import app

    cust = TestClient(app, base_url="https://testserver")
    aid = cust.post("/auth/signup", json={"email": "c@x.com", "password": "password1"}).json()["accountId"]
    assert cust.post("/brands", json={"name": "Mouflon", "slug": "mouflon", "url": LINK,
                                      "tagline": "Stories from the mountain", "languages": ["en"]}).status_code == 200
    from adpilot.publish import connections

    connections.save_connection({"platform": "meta", "token": "PT-111", "target": "111", "name": "Page One",
                                 "kind": "page"}, aid)
    connections.save_connection({"platform": "instagram", "token": "PT-111", "target": "1784", "name": "@demo",
                                 "kind": "ig_business", "parent": "meta:111"}, aid)
    connections.invalidate()
    return cust, aid, fake


def _own(cust, **params):
    r = cust.get("/publish/connections/meta:111/link-ownership", params=params or {"brand": "mouflon"})
    assert r.status_code == 200, r.text
    return r.json()


def test_owner_page_is_reported_ok_with_page_and_business(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", BIZ)
    fake.on("GET", "1503237961763864/owned_domains", {"data": [{"id": "d1", "domain_name": "mouflon.top"}]})
    fake.on("GET", "", OWNED)
    d = _own(cust)
    assert d["diagnosis"] == "ok" and d["owned"] is True
    assert d["page"] == {"id": "111", "name": "ADD Individual Solutions"}
    assert d["business"]["id"] == "1503237961763864"
    assert d["domains"] == ["mouflon.top"] and d["domain"] == "mouflon.top"
    assert "owns mouflon.top" in d["summary"]
    # the brand's website was asked about, with the Page token
    assert any(p == "" and q.get("id") == LINK for (_m, p, q) in fake.calls)


def test_domain_in_business_but_facebook_says_no_means_connect_assets_lacks_this_page(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", BIZ)
    fake.on("GET", "1503237961763864/owned_domains", {"data": [{"id": "d1", "domain_name": "mouflon.top"}]})
    fake.on("GET", "", NOT_OWNED)
    fake.on("POST", "", {"id": LINK})
    d = _own(cust)
    assert d["diagnosis"] == "page_not_connected" and d["owned"] is False
    assert "Connect assets" in d["summary"] and "111" in d["summary"]
    # a "no" is not taken at face value: the link is re-scraped once and asked again
    assert fake.sent("POST", "") and fake.sent("POST", "")[0].get("scrape") == "true"
    assert len([1 for (m, p, _q) in fake.calls if m == "GET" and p == ""]) == 2


def test_page_without_a_business_is_named(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", NO_BIZ).on("GET", "", NOT_OWNED).on("POST", "", {"id": LINK})
    d = _own(cust)
    assert d["diagnosis"] == "no_business" and d["business"] is None and d["domains"] is None
    assert "Accounts, Pages" in d["summary"]


def test_domain_verified_in_another_business_is_named_with_the_business_domains(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", BIZ)
    fake.on("GET", "1503237961763864/owned_domains", {"data": [{"id": "d2", "domain_name": "other.example"}]})
    fake.on("GET", "", NOT_OWNED).on("POST", "", {"id": LINK})
    d = _own(cust)
    assert d["diagnosis"] == "domain_not_in_business"
    assert d["domains"] == ["other.example"]
    assert "other.example" in d["summary"] and "verify mouflon.top" in d["summary"]


def test_business_domains_unreadable_falls_back_to_the_generic_steps(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", BIZ)
    fake.on("GET", "1503237961763864/owned_domains", graph_error(200, "(#200) Requires business_management"))
    fake.on("GET", "", NOT_OWNED).on("POST", "", {"id": LINK})
    d = _own(cust)
    assert d["diagnosis"] == "not_owned" and d["domains"] is None
    assert "business_management" in d["errors"]["domains"]
    assert "Connect assets" in d["summary"]


def test_token_posting_as_another_page_is_a_mismatch(env):
    cust, aid, fake = env
    fake.on("GET", "me", {"id": "999", "name": "Solutions Engineering Team"})
    d = _own(cust)
    assert d["diagnosis"] == "page_mismatch"
    assert "999" in d["summary"] and "111" in d["summary"]
    # nothing else is asked once the Page is wrong
    assert fake.paths() == ["me"]


def test_facebook_unreachable_is_unknown_not_a_verdict(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", BIZ)
    fake.on("GET", "1503237961763864/owned_domains", {"data": []})
    fake.on("GET", "", graph_error(190, "Invalid OAuth access token", status=401))
    d = _own(cust)
    assert d["diagnosis"] == "unknown" and d["owned"] is None
    assert "could not be asked" in d["summary"]


def test_link_parameter_overrides_the_brand_website_and_is_validated(env):
    cust, aid, fake = env
    fake.on("GET", "me", ME).on("GET", "111", NO_BIZ)
    fake.on("GET", "", {"id": "https://shop.mouflon.top/x", "ownership_permissions": {"can_customize_link_posts": True}})
    d = _own(cust, brand="mouflon", link="https://shop.mouflon.top/x")
    assert d["diagnosis"] == "ok" and d["domain"] == "shop.mouflon.top"
    r = cust.get("/publish/connections/meta:111/link-ownership", params={"link": "javascript:alert(1)"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "bad_link"


def test_instagram_connections_unknown_brands_and_other_roles_are_refused(env):
    cust, aid, fake = env
    r = cust.get("/publish/connections/instagram:1784/link-ownership", params={"brand": "mouflon"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "not_a_facebook_page"
    r = cust.get("/publish/connections/meta:111/link-ownership", params={"brand": "nope"})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "unknown_brand"
    r = cust.get("/publish/connections/meta:nope/link-ownership")
    assert r.status_code == 404
    assert fake.calls == []


def test_brand_without_website_and_no_link_is_explained(env):
    cust, aid, fake = env
    assert cust.post("/brands", json={"name": "Nolink", "slug": "nolink", "tagline": "x", "languages": ["en"]}).status_code == 200
    d = _own(cust, brand="nolink")
    assert d["diagnosis"] == "unknown" and d["errors"]["link"]
    assert fake.calls == []


def test_www_and_subdomains_match_the_verified_domain():
    from adpilot.publish.link_ownership import _matches

    assert _matches("www.mouflon.top", "mouflon.top")
    assert _matches("shop.mouflon.top", "mouflon.top")
    assert _matches("mouflon.top", "www.mouflon.top")
    assert not _matches("notmouflon.top", "mouflon.top")
    assert not _matches("", "mouflon.top")
