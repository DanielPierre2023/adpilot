"""GET /help/api/articles: the help center as JSON for the studio. Public, cached,
labels substituted, and the same text as the public /help page (the blocks are built
from the same renderer). Plus the new articles' facts stay in step with the code."""
from __future__ import annotations

import html
import json
import re

import pytest
from fastapi.testclient import TestClient

from adpilot import help_center, kb
from adpilot.help_center import CONTENT, LANGS, STRUCTURE

PATH = "/help/api/articles"
NEW = ("dashboard", "memory", "radar", "markets", "compliance", "settings", "quality", "clients", "twin")
VENDORS = ("openai", "gemini", "anthropic", "wavespeed", "kling", "seedance", "runway", "veo", "minimax",
           "heygen", "elevenlabs", "ideogram")


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADPILOT_DATA_DIR", str(tmp_path / "data"))
    import adpilot.config as cfg

    cfg._settings = cfg.Settings()
    from adpilot.api.app import app

    return TestClient(app)


def _text(runs) -> str:
    return "".join(r.get("t", r.get("ui", r.get("a", ""))) for r in runs)


def _all_runs(block):
    if block["type"] in ("p",):
        yield block["runs"]
    elif block["type"] in ("steps", "list"):
        for it in block["items"]:
            yield it
    elif block["type"] == "table":
        for c in block["head"]:
            yield c
        for row in block["rows"]:
            for c in row:
                yield c


@pytest.mark.parametrize("lang", LANGS)
def test_public_endpoint_returns_every_article_with_cache_headers(client, lang):
    r = client.get(PATH, params={"lang": lang})                       # no session at all
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=300"
    assert r.headers["content-type"].startswith("application/json")
    assert r.headers.get("x-content-type-options") == "nosniff"
    d = r.json()
    assert d["lang"] == lang and d["public"].startswith("/help")
    ids = [a["id"] for a in d["articles"]]
    assert ids == [aid for _g, aids in STRUCTURE for aid in aids]
    assert [g["id"] for g in d["groups"]] == [g for g, _ in STRUCTURE]
    for g in d["groups"]:
        assert g["title"] and g["articles"] == [aid for gid, aids in STRUCTURE if gid == g["id"] for aid in aids]
    for a in d["articles"]:
        assert a["title"] and a["summary"] and a["url"].startswith("/help")
        assert a["blocks"] and a["blocks"][0]["type"] == "p" and a["blocks"][0]["cls"] == "intro"
        if a["id"] != "overage":                                          # the one article without steps
            assert any(b["type"] == "steps" and b["items"] for b in a["blocks"]), a["id"]
    flat = " ".join(_text(x) for a in d["articles"] for b in a["blocks"] for x in _all_runs(b))
    flat += " ".join(a["title"] + " " + a["summary"] for a in d["articles"]) + " ".join(g["title"] for g in d["groups"])
    # every label and fact substituted ({cur} is the studio's own runtime variable inside the pl.budget label)
    assert "[[" not in flat and not re.search(r"\{(?!cur\})[a-z_0-9]+\}", flat)
    assert "ADPILOT_" not in r.text                                    # no env names (cookie names are lowercase)
    # the new articles name no vendor (the pre-existing bring-your-own-key note lists the key types a tenant may add)
    low = json.dumps([a for a in d["articles"] if a["id"] in NEW], ensure_ascii=False).lower()
    for v in VENDORS:
        assert not re.search(rf"\b{v}\b", low), v


def test_language_comes_from_the_query_then_the_header_then_english(client):
    assert client.get(PATH, params={"lang": "zz"}).json()["lang"] == "en"
    assert client.get(PATH, headers={"Accept-Language": "fr-FR,fr;q=0.9"}).json()["lang"] == "fr"
    assert client.get(PATH, params={"lang": "el"}, headers={"Accept-Language": "de"}).json()["lang"] == "el"
    assert client.get(PATH).headers.get("vary") == "Accept-Language"


def test_blocks_carry_the_same_text_as_the_public_page():
    # the runs of every string are the public renderer's output with the tags stripped
    for lang in LANGS:
        fx = help_center.facts(lang)
        for aid in [a for _g, aids in STRUCTURE for a in aids]:
            art = help_center.article_blocks(aid, lang, fx)
            src = CONTENT[lang]["articles"][aid]
            strings = [help_center._variant(src, "intro", fx), *(help_center._variant(src, "steps", fx) or [])]
            strings += list(src.get("notes", [])) + ([src["trial"]] if src.get("trial") else [])
            got = [_text(x) for b in art["blocks"] if b["type"] in ("p", "steps") for x in _all_runs(b)]
            for s in strings:
                want = html.unescape(re.sub(r"<[^>]+>", "", kb.render(s, lang, fx)))
                assert want in got, (lang, aid, want)
            # ui labels are real studio labels, links are root-relative
            for b in art["blocks"]:
                for runs in _all_runs(b):
                    for r in runs:
                        if "ui" in r:
                            assert r["ui"] and "[[" not in r["ui"]
                        if "a" in r:
                            assert r["href"].startswith("/"), r


def test_new_articles_exist_in_every_language_with_the_same_shape():
    en = CONTENT["en"]["articles"]
    for aid in NEW:
        assert aid in en
        for lang in LANGS:
            a = CONTENT[lang]["articles"][aid]
            assert len(a["steps"]) == len(en[aid]["steps"]) >= 5, (lang, aid)
            assert len(a.get("notes", [])) == len(en[aid].get("notes", [])), (lang, aid)
            assert ("table" in a) == ("table" in en[aid])
            labels = lambda art: sorted(re.findall(r"\[\[([a-zA-Z0-9_.]+)\]\]", json.dumps(art, ensure_ascii=False)))
            assert labels(a) == labels(en[aid]), (lang, aid)
            facts = lambda art: sorted(re.findall(r"\{([a-z_0-9]+)\}", json.dumps(art, ensure_ascii=False)))
            assert facts(a) == facts(en[aid]), (lang, aid)
    assert len(en["clients"]["steps"]) >= 7                            # the whole review pipeline


def test_quality_article_compares_720p_and_4k_with_the_catalog_weights():
    for lang in LANGS:
        art = help_center.article_blocks("quality", lang, help_center.facts(lang))
        tables = [b for b in art["blocks"] if b["type"] == "table" and len(b["head"]) == 3]   # the weights block is 2 columns
        assert len(tables) == 1
        t = tables[0]
        assert t["caption"] and len(t["head"]) == 3 and len(t["rows"]) >= 4
        assert "720p" in _text(t["head"][1]) and _text(t["head"][2]) == "4K"
        for row in t["rows"]:
            assert len(row) == 3 and _text(row[0])
        txt = " ".join(_text(x) for b in art["blocks"] for x in _all_runs(b))
        fx = help_center.facts(lang)
        assert fx["res_std"] == "720p" and fx["res_prem"] == "1080p" and fx["res_4k"] == "4K"
        assert str(fx["ratio4k"]) in txt and str(fx["w_4k"]) in txt and str(fx["w_standard"]) in txt
        assert sum(1 for b in art["blocks"] if b["type"] == "table") == 2             # plus the credit-weight data block


def test_facts_follow_the_code():
    from pathlib import Path

    from adpilot import approvals
    from adpilot.radar import service as radar_service

    fx = help_center.facts("en")
    assert fx["remind_h"] == approvals.REMIND_AFTER_S // 3600 == 48
    assert fx["send_per_hour"] == approvals.SEND_PER_HOUR
    assert fx["review_items"] == approvals.MAX_ITEMS
    assert fx["radar_sites"] == radar_service.MAX_SITES
    src = Path(help_center.__file__).resolve().parents[1].joinpath("providers", "video_router.py").read_text(encoding="utf-8")
    assert '{"premium": "1080p", "4k": "4k"}.get(spec.quality, "720p")' in src     # VIDEO_RES mirrors this line
    assert help_center.VIDEO_RES == {"draft": "720p", "standard": "720p", "premium": "1080p", "4k": "4K"}


def test_clients_article_tells_the_whole_review_pipeline():
    for lang in LANGS:
        art = help_center.article_blocks("clients", lang, help_center.facts(lang))
        txt = " ".join(_text(x) for b in art["blocks"] for x in _all_runs(b))
        fx = help_center.facts(lang)
        assert str(fx["remind_h"]) in txt and str(fx["review_items"]) in txt and str(fx["send_per_hour"]) in txt
        uis = [r["ui"] for b in art["blocks"] for x in _all_runs(b) for r in x if "ui" in r]
        assert len(set(uis)) >= 8, (lang, uis)
        hrefs = [r["href"] for b in art["blocks"] for x in _all_runs(b) for r in x if "href" in r]
        assert any(h.startswith("/docs") and h.endswith("#api") for h in hrefs), hrefs


def test_payload_is_not_served_to_a_bad_language_or_method(client):
    assert client.post(PATH).status_code == 405
    assert client.get(PATH, params={"lang": "../en"}).json()["lang"] == "en"
