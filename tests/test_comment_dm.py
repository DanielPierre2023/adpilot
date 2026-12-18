"""Comment-to-DM flows (``publish/comment_dm.py``): keyword matching and copy in five
languages, the permission capabilities, the flow routes, and the runner against a fake
Graph API (nothing is sent for real)."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests.graph_fake import FakeGraph
from tests.test_agency_portal import _brand, env  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def test_keywords_fold_accents_and_case_and_are_capped():
    from adpilot.publish import comment_dm as d

    assert d.fold("ĞHÍD ") == "ghid"
    assert d.parse_keywords("GUIDE, guide ,Ghid\n ghíd, a, b, c, d") == ["GUIDE", "Ghid", "a", "b", "c"]
    assert d.parse_keywords(["x", "", "X"]) == ["x"]
    assert d.matches("Vreau și eu GHÍD te rog", ["ghid"]) == "ghid"
    assert d.matches("lovely picture", ["GUIDE"]) is None
    assert d.matches("anything", []) == "*" and d.matches("   ", []) is None
    assert d.reply_length("Sent {{mention}} ✓") == len("Sent  ✓") + 31
    notes = d.keyword_notes(["go", "guide", "guidebook", "!!"])
    assert {"level": "warn", "code": "keyword_short", "keyword": "go"} in notes
    assert {"level": "error", "code": "keyword_symbols", "keyword": "!!"} in notes
    assert {"level": "info", "code": "keyword_contains", "keyword": "guidebook", "other": "guide"} in notes
    assert d.keyword_notes([]) == [{"level": "info", "code": "no_keyword"}]


def test_draft_copy_in_five_languages_and_checks():
    from adpilot.publish import comment_dm as d

    for lang in d.LANGS:
        for offer in d.OFFERS:
            c = d.draft({"offer": offer, "name": "", "keywords": "GUIDE", "url": "https://x.example/g", "code": "SAVE10",
                         "link_mode": "button"}, lang)
            assert len(c["replies"]) == 3 and all("{{mention}}" in r for r in c["replies"])
            assert 0 < len(c["dm_button"]) <= d.LIMITS["button"] and len(c["dm_message"]) <= d.LIMITS["message"]
            assert "GUIDE" in c["name"] and c["language"] == lang
            t = d.draft({"offer": offer, "keywords": [], "url": "https://x.example/g", "link_mode": "text"}, lang)
            assert "https://x.example/g" in t["dm_message"] and "GUIDE" not in t["name"]
    ro = d.draft({"offer": "code", "name": "Ghidul Mouflon", "code": "mouflon10", "link_mode": "text", "url": "https://mouflon.top"}, "ro")
    assert "MOUFLON10" in ro["dm_message"] and "https://mouflon.top" in ro["dm_message"]
    assert d.draft({}, "xx")["language"] == "en"
    # checks
    ok = {"platform": "meta", "keywords": ["GUIDE"], "replies": ["Sent {{mention}}"], "dm_message": "Here", "url": "https://a.b/c",
          "dm_button": "Open", "link_mode": "button"}
    assert [n for n in d.check(ok) if n["level"] == "error"] == []
    bad = {**ok, "platform": "instagram", "replies": ["x" * 2300, "Hi {{name}}"], "dm_message": "", "url": "mouflon.top",
           "dm_button": "A button title that is far too long"}
    codes = {n["code"] for n in d.check(bad)}
    assert {"reply_long", "reply_placeholder", "dm_empty", "url_bad", "button_long", "ig_text_link"} <= codes
    assert {n["code"] for n in d.check({**ok, "link_mode": "button", "url": ""})} >= {"url_missing"}
    assert {n["code"] for n in d.check({**ok, "link_mode": "text", "url": "https://a.b/c", "dm_message": "no link here"})} >= {"url_not_in_text"}
    assert {n["code"] for n in d.check({**ok, "offer": "code"})} >= {"code_missing"}


def test_capabilities_read_the_granted_scopes_and_the_platform_switch(monkeypatch):
    from adpilot.publish import comment_dm as d

    monkeypatch.delenv("META_DM_SCOPES", raising=False)
    conn = {"id": "meta:1", "platform": "meta", "token": "T", "status": "connected",
            "scopes": ["pages_show_list", "pages_manage_posts", "pages_read_engagement"]}
    c = d.capabilities(conn)
    assert c["can_read"] is False and c["can_reply"] is False and c["can_dm"] is False
    assert c["missing"] == ["pages_read_user_content", "pages_manage_engagement", "pages_messaging"]
    assert c["platform_ready"] is False and c["usable"] is False and c["reason"] == "platform"
    monkeypatch.setenv("META_DM_SCOPES", "1")
    assert d.capabilities(conn)["reason"] == "reconnect"
    full = {**conn, "scopes": conn["scopes"] + ["pages_read_user_content", "pages_manage_engagement", "pages_messaging"]}
    f = d.capabilities(full)
    assert f["usable"] and f["missing"] == [] and f["reason"] is None
    ig = d.capabilities({"id": "instagram:2", "platform": "instagram", "token": "T",
                         "scopes": ["instagram_basic", "instagram_manage_comments", "instagram_manage_messages", "pages_messaging"]})
    assert ig["usable"] and ig["can_reply"]
    assert d.capabilities({**full, "token": ""})["reason"] == "not_connected"
    assert d.capabilities({"id": "x:1", "platform": "x"})["reason"] == "network"


def test_meta_login_asks_for_the_messaging_scopes_only_with_the_switch(monkeypatch):
    from adpilot.publish import base, meta

    monkeypatch.setenv("META_APP_ID", "123")
    monkeypatch.setenv("META_APP_SECRET", "s3cret")
    monkeypatch.delenv("META_LOGIN_CONFIG_ID", raising=False)
    monkeypatch.delenv("META_COMMENT_SCOPES", raising=False)
    monkeypatch.delenv("META_DM_SCOPES", raising=False)
    c = base.get("meta")
    url = c.auth_url("st", "https://studio.example/connect/meta/callback")
    for s in meta.DM_SCOPES + meta.COMMENT_SCOPES:
        assert s not in url
    monkeypatch.setenv("META_DM_SCOPES", "1")
    url = c.auth_url("st", "https://studio.example/connect/meta/callback")
    for s in meta.DM_SCOPES + meta.COMMENT_SCOPES:
        assert s in url
    assert url.count("pages_manage_engagement") == 1          # deduplicated with the comment switch
    assert not set(meta.DM_SCOPES) & set(meta.REQUIRED_SCOPES)


def _seed(aid, scopes=None):
    from adpilot.publish import connections, scheduler

    connections.save_connection({"platform": "instagram", "token": "PT", "target": "1784", "name": "@acme",
                                 "kind": "ig_business", "parent": "meta:111", "scopes": scopes or []}, aid)
    connections.invalidate()
    scheduler.save_post({"id": "p_live", "accountId": aid, "brand": "acme", "platform": "instagram",
                         "connection_id": "instagram:1784", "status": "posted", "remote_id": "M1",
                         "posted_at": NOW.isoformat(), "caption": "Comment GUIDE"})
    scheduler.save_post({"id": "p_old", "accountId": aid, "brand": "acme", "platform": "instagram",
                         "connection_id": "instagram:1784", "status": "posted", "remote_id": "M0",
                         "posted_at": "2026-10-01T10:00:00+00:00", "caption": "old"})


def test_flow_routes_create_preview_update_run_and_delete(env, monkeypatch):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    _seed(aid, ["instagram_basic", "instagram_manage_comments", "instagram_manage_messages", "pages_messaging"])
    monkeypatch.setenv("META_DM_SCOPES", "1")

    r = owner.get("/publish/dm-flows?brand=acme")
    assert r.status_code == 200, r.text
    caps = {c["connection_id"]: c for c in r.json()["capabilities"]}
    assert caps["instagram:1784"]["usable"] is True and caps["meta:111"]["usable"] is False
    assert caps["meta:111"]["missing"] == ["pages_read_user_content", "pages_manage_engagement", "pages_messaging"]
    assert r.json()["flows"] == [] and r.json()["max_keywords"] == 5

    # preview: default copy in the brand's language (en) + keyword test on sample comments
    r = owner.post("/publish/dm-flows/preview", json={"brand": "acme", "connection_id": "instagram:1784",
                                                       "keywords": "GUIDE", "offer": "guide", "url": "https://acme.example.com/guide",
                                                       "samples": ["Guide please!", "love it", "GUÍDE 🙏"]})
    assert r.status_code == 200, r.text
    pv = r.json()
    assert pv["draft"]["dm_button"] == "Get the guide" and "{{mention}}" in pv["draft"]["replies"][0]
    assert [m["keyword"] for m in pv["matches"]] == ["GUIDE", None, "GUIDE"]
    assert all(n["level"] != "error" for n in pv["notes"])

    # a flow with errors is refused with its notes
    r = owner.post("/publish/dm-flows", json={"brand": "acme", "connection_id": "instagram:1784", "keywords": "GUIDE",
                                               "url": "not a link", "dm_button": "x" * 30})
    assert r.status_code == 422 and r.json()["code"] == "dm_flow_invalid"
    assert {n["code"] for n in r.json()["detail"]["notes"]} >= {"url_bad", "button_long"}
    assert owner.post("/publish/dm-flows", json={"brand": "acme", "connection_id": "meta:111", "post_id": "nope",
                                                  "url": "https://a.example/x"}).status_code == 404
    assert owner.post("/publish/dm-flows", json={"brand": "zzz", "connection_id": "meta:111"}).status_code == 404

    r = owner.post("/publish/dm-flows", json={"brand": "acme", "connection_id": "instagram:1784", "keywords": "GUIDE, ghid",
                                               "offer": "guide", "url": "https://acme.example.com/guide", "offer_name": "Acme guide"})
    assert r.status_code == 200, r.text
    flow = r.json()["flow"]
    fid = flow["id"]
    assert flow["keywords"] == ["GUIDE", "ghid"] and flow["enabled"] and flow["status"] == "active"
    assert flow["replies"] and flow["dm_message"].startswith("Here's the Acme guide") and flow["name"] == "Comment GUIDE: Acme guide"
    assert "seen" not in flow and flow["stats"]["matched"] == 0

    # the run: new comments on the live post (the old one is outside the watch window)
    fake = FakeGraph(monkeypatch)
    fake.on("GET", "M1/comments", {"data": [
        {"id": "c1", "text": "GUIDE please 🙏", "username": "ana", "from": {"id": "u1"}, "timestamp": "2026-12-18T11:00:00+0000"},
        {"id": "c2", "text": "so pretty", "username": "bo", "from": {"id": "u2"}, "timestamp": "2026-12-18T11:01:00+0000"},
        {"id": "c3", "text": "Sent! Check your DMs", "username": "acme", "from": {"id": "1784"}, "timestamp": "2026-12-18T11:02:00+0000"},
        {"id": "c4", "text": "Ghíd și mie", "username": "cri", "from": {"id": "u3"}, "timestamp": "2026-12-18T11:03:00+0000"},
    ]})
    fake.on("POST", "c1/replies", {"id": "r1"})
    fake.on("POST", "c4/replies", {"id": "r4"})
    fake.on("POST", "1784/messages", {"recipient_id": "u", "message_id": "m"})
    r = owner.post(f"/publish/dm-flows/{fid}/run")
    assert r.status_code == 200, r.text
    assert r.json()["run"] == {"comments": 3, "matched": 2, "replied": 2, "messaged": 2, "failed": 0}
    assert "M0/comments" not in fake.paths()
    sent = fake.sent("POST", "c1/replies")[0]["message"]
    assert "@ana" in sent and "{{" not in sent
    dm = fake.sent("POST", "1784/messages")[0]
    assert '"comment_id": "c1"' in dm["recipient"] and "https://acme.example.com/guide" in dm["message"]
    assert dm["messaging_type"] == "RESPONSE" and dm["access_token"] == "PT"
    # a second run answers nothing twice
    r = owner.post(f"/publish/dm-flows/{fid}/run")
    assert r.json()["run"]["messaged"] == 0 and r.json()["flow"]["stats"]["messaged"] == 2
    assert r.json()["flow"]["seen_count"] == 3

    # update: pause, change the keywords; the copy the user typed is kept
    r = owner.put(f"/publish/dm-flows/{fid}", json={"brand": "acme", "connection_id": "instagram:1784", "keywords": ["LINK"],
                                                     "enabled": False, "dm_message": "Custom text https://acme.example.com/guide"})
    assert r.status_code == 200, r.text
    assert r.json()["flow"]["keywords"] == ["LINK"] and r.json()["flow"]["status"] == "paused"
    assert r.json()["flow"]["dm_message"].startswith("Custom text") and r.json()["flow"]["url"] == "https://acme.example.com/guide"
    assert r.json()["flow"]["offer_name"] == "Acme guide" and r.json()["flow"]["name"] == "Comment GUIDE: Acme guide"
    assert owner.get("/publish/dm-flows?brand=acme").json()["flows"][0]["id"] == fid
    # a viewer may read, not write
    assert owner.delete(f"/publish/dm-flows/{fid}").status_code == 200
    assert owner.delete(f"/publish/dm-flows/{fid}").status_code == 404
    assert owner.put(f"/publish/dm-flows/{fid}", json={"brand": "acme", "connection_id": "instagram:1784"}).status_code == 404


def test_runner_pauses_a_flow_on_a_permission_error_and_the_cron_picks_up_due_flows(env, monkeypatch):
    app, admin, owner, aid = env
    _brand(owner, "acme")
    _seed(aid, ["instagram_basic"])
    from adpilot.publish import comment_dm as d

    flow = d.save_flow(d.normalize({"brand": "acme", "keywords": "GUIDE", "url": "https://a.example/g"},
                                   {"id": "instagram:1784", "platform": "instagram"}, "en"), aid)
    fake = FakeGraph(monkeypatch)
    fake.on("GET", "M1/comments", (400, {"error": {"message": "(#10) This endpoint requires the 'instagram_manage_comments' permission",
                                                   "code": 10}}))
    out = d.run_flow(flow, aid, now=NOW)
    assert out["status"] == "needs_permission" and out["missing_permission"] == "instagram_manage_comments"
    assert "instagram_manage_comments" in out["last_error"]
    # the cron skips paused flows and checks the active ones once per interval
    other = d.save_flow(d.normalize({"brand": "acme", "keywords": "X", "url": "https://a.example/g"},
                                    {"id": "instagram:1784", "platform": "instagram"}, "en"), aid)
    fake.on("GET", "M1/comments", {"data": []})
    res = d.run_due(now=NOW)
    assert res["checked"] == 1 and res["paused"] == 1
    assert d.run_due(now=NOW)["checked"] == 0                 # checked a moment ago: not again
    saved = d.get_flow(other["id"], aid)
    assert saved["last_checked"] and saved["stats"]["checked"] == 1
    # re-enabling after the permission arrives puts the flow back to work
    r = owner.put(f"/publish/dm-flows/{out['id']}", json={"brand": "acme", "connection_id": "instagram:1784", "enabled": True})
    assert r.status_code == 200 and r.json()["flow"]["status"] == "active"
    # the public record never carries the memory of seen comments or a token
    assert "seen" not in d.public(out) and "PT" not in str(d.public(out))


def test_private_reply_shapes_the_button_template_for_facebook(monkeypatch):
    import json

    from adpilot.publish import comment_dm as d

    fake = FakeGraph(monkeypatch)
    fake.on("POST", "111/messages", {"message_id": "m1"})
    fake.on("POST", "1784/messages", {"message_id": "m2"})
    flow = {"dm_message": "Here it is", "url": "https://a.example/g", "dm_button": "Open the guide", "link_mode": "button"}
    d._private_reply("meta", "111", "c9", "T", flow)
    msg = json.loads(fake.sent("POST", "111/messages")[0]["message"])
    assert msg["attachment"]["payload"]["template_type"] == "button"
    assert msg["attachment"]["payload"]["buttons"][0] == {"type": "web_url", "url": "https://a.example/g", "title": "Open the guide"}
    d._private_reply("instagram", "1784", "c9", "T", flow)
    msg = json.loads(fake.sent("POST", "1784/messages")[0]["message"])
    assert msg == {"text": "Here it is\n\nhttps://a.example/g"}         # Instagram: the link in the text
    d._private_reply("meta", "111", "c9", "T", {**flow, "link_mode": "text", "dm_message": "Go https://a.example/g"})
    assert json.loads(fake.sent("POST", "111/messages")[1]["message"]) == {"text": "Go https://a.example/g"}
