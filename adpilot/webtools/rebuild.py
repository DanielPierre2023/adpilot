"""Recompose approved text, never replay a site's source code."""

import os
import re
import secrets
import time
from html import escape
from typing import Literal
from bs4 import BeautifulSoup
from fastapi import HTTPException
from pydantic import Field, field_validator, StrictBool
from ..brand.structured import _text
from ..intelligence import design
from ..intelligence.features import Strict, enabled
from ..store import get_store
from .common import commit, read_page

PRIVATE = re.compile(
    r"(?i)(?:https?://|www\.|[<>]|[\w.+-]+@[\w.-]+\.|\b(?:password|passwd|secret|api[-_ ]?key|token|authorization|cookie|bearer|private key)\b|\b(?:sk[-_]|gh[pousr]_|AKIA)|[a-zA-Z0-9_+-]{28,})"
)
LABELS = {
    "en": ("Skip to content", "Back to top"),
    "ro": ("Sari la conținut", "Înapoi sus"),
    "el": ("Μετάβαση στο περιεχόμενο", "Αρχή"),
    "de": ("Zum Inhalt", "Nach oben"),
    "fr": ("Aller au contenu", "Haut de page"),
}


def clean(value):
    value = " ".join(value.split())
    if not value or PRIVATE.search(value):
        raise ValueError(
            "use public plain text without links, credentials or contact details"
        )
    return value


class Block(Strict):
    heading: str = Field(max_length=100)
    text: str = Field(max_length=900)
    check = field_validator("heading", "text")(clean)


class Model(Strict):
    title: str = Field(max_length=140)
    intro: str = Field(max_length=600)
    language: Literal["en", "ro", "el", "de", "fr"]
    layout: Literal["cards", "stack"] = "cards"
    sections: list[Block] = Field(max_length=6)
    check = field_validator("title", "intro")(clean)


class Revision(Strict):
    version: int = Field(ge=1)


class Edit(Revision):
    model: Model


class Approval(Revision):
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    rights_confirmed: StrictBool

    @field_validator("rights_confirmed")
    @classmethod
    def must_review(cls, value):
        if not value:
            raise ValueError("review rights before approval")
        return value


def extract(page, brand):
    soup = BeautifulSoup(page, "html.parser")
    for node in soup.select(
        "script,style,svg,template,noscript,button,form,input,textarea,select,iframe,object,embed,nav,footer,aside,code,pre,[hidden],[aria-hidden=true]"
    ):
        node.decompose()
    root = soup.select_one("main") or soup.body or soup
    title = None
    intro = None
    heading = None
    blocks = []
    for node in root.find_all(["h1", "h2", "h3", "p"], limit=120):
        raw = node.get_text(" ", strip=True)
        if not raw or PRIVATE.search(raw):
            continue
        if node.name == "h1":
            if not title:
                title = _text(raw, 140)
        elif node.name in ("h2", "h3"):
            heading = _text(raw, 100)
        elif heading and len(blocks) < 6:
            blocks.append({"heading": heading, "text": _text(raw, 900)})
            heading = None
        elif not intro:
            intro = _text(raw, 600)
    if not intro and blocks:
        intro = blocks.pop(0)["text"]
    # Some single-page sites expose only public metadata before JavaScript runs.
    # Never execute scripts or substitute arbitrary text from the page.
    if not intro and soup.head:
        for selector in ('meta[name="description" i]', 'meta[property="og:description" i]'):
            meta = soup.head.select_one(selector)
            raw = (meta.get("content") or "").strip() if meta else ""
            if raw and not PRIVATE.search(raw):
                intro = _text(raw, 600)
                if intro:
                    break
    if not intro:
        raise HTTPException(422, "no usable public paragraphs found")
    lang = str(soup.html.get("lang", "") if soup.html else "").split("-")[0].lower()
    if lang not in LABELS:
        lang = (brand.languages or ["en"])[0].split("-")[0].lower()
    try:
        return Model(
            title=title or brand.name,
            intro=intro,
            language=lang if lang in LABELS else "en",
            sections=blocks,
        )
    except ValueError:
        raise HTTPException(422, "source text needs review") from None


CSS = """
*{box-sizing:border-box}body{margin:0;font:1.125rem/1.65 system-ui,sans-serif;overflow-wrap:anywhere}
main,footer{max-width:72rem;margin:auto;padding:clamp(1rem,5vw,4rem)}
h1,h2{line-height:1.12;text-wrap:balance}h1{font-size:clamp(2rem,6vw,4.6rem);max-width:22ch}
p{max-width:64ch}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(18rem,100%),1fr));gap:1rem}
section{padding:1.3rem;border:1px solid currentColor;border-radius:1rem;margin-block:1rem}
a{color:inherit;display:inline-block;padding:1rem}a:focus-visible{outline:3px solid currentColor;outline-offset:-4px}
"""


def render(data, theme):
    model = Model.model_validate(data)
    colors = design.Tokens.model_validate(theme)
    skip, top = LABELS[model.language]
    sections = "".join(
        f"<section><h2>{escape(b.heading)}</h2><p>{escape(b.text)}</p></section>"
        for b in model.sections
    )
    title = escape(model.title)
    return f"""<!doctype html>
<html lang="{model.language}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<style>{CSS}body{{background:{colors.background};color:{colors.foreground}}}</style></head>
<body id="top"><a href="#content">{skip}</a><main id="content" tabindex="-1">
<h1>{title}</h1><p>{escape(model.intro)}</p><div class="{model.layout}">{sections}</div>
</main><footer><a href="#top">{top}</a></footer></body></html>"""


def current_reviewer(aid, rec):
    from .. import accounts, clients, users

    actor = rec["approval"].get("actor")
    if not actor or not aid:
        return False
    if os.getenv("ADPILOT_SITE_TWO_PERSON") == "1" and actor in (
        rec["author"],
        rec["editor"],
    ):
        return False
    reviewer = users.get_user_by_id(actor)
    return bool(
        reviewer
        and reviewer.get("role") == "owner"
        and accounts.current_account_id(reviewer) == aid
        and clients.brand_allowed(reviewer, rec["brand"])
    )


def preview(rec, aid=None):
    from ..api.tool_control import digest

    html = render(rec["model"], rec["theme"])
    fp = digest([html, rec["source"], rec["seq"]])
    return dict(
        id=rec["id"],
        brand=rec["brand"],
        version=rec["seq"],
        model=rec["model"],
        html=html,
        fingerprint=fp,
        approved=rec.get("approval", {}).get("fingerprint") == fp
        and current_reviewer(aid, rec),
        expires=rec["expires"],
    )


def create(aid, brand, actor, req):
    from ..api.tool_control import row

    model = extract(read_page(aid, brand, req), brand).model_dump()
    theme = (
        design.active(aid, req.brand)["tokens"]
        if enabled(aid, "design")
        else design.Tokens().model_dump()
    )
    rid = "site" + secrets.token_hex(16)
    rec = dict(
        source=req.model_dump(),
        brand=req.brand,
        author=actor,
        editor=actor,
        theme=theme,
        original=model,
        model=model,
        expires=time.time() + 86400,
    )
    commit(aid, [row(rid, {}, rec)])
    return preview({**rec, "id": rid, "seq": 1})


def load(aid, rid):
    rec = (
        get_store().control_read(aid, rid)
        if re.fullmatch(r"site[a-f0-9]{32}", rid)
        else None
    )
    if not rec:
        raise HTTPException(404, "unknown rebuild")
    if rec["expires"] <= time.time():
        if "model" in rec:
            from ..api.tool_control import row

            get_store().control_commit(
                aid, [row(rid, rec, {"expires": rec["expires"]})]
            )
        raise HTTPException(410, "rebuild expired")
    return rec


def update(aid, rec, actor, req):
    from ..api.tool_control import row

    if rec["expires"] <= time.time():
        raise HTTPException(410, "rebuild expired")
    if rec["seq"] != req.version:
        raise HTTPException(409, "reload the reviewed version")
    data = {
        k: rec[k]
        for k in (
            "brand",
            "source",
            "author",
            "editor",
            "model",
            "original",
            "theme",
            "expires",
        )
    }
    if isinstance(req, Approval):
        if preview(rec)["fingerprint"] != req.fingerprint:
            raise HTTPException(409, "review mismatch")
        if os.getenv("ADPILOT_SITE_TWO_PERSON") == "1" and actor in (
            rec["author"],
            rec["editor"],
        ):
            raise HTTPException(403, "independent owner required")
        data["approval"] = {
            "actor": actor,
            "at": time.time(),
            "fingerprint": preview({**rec, "seq": rec["seq"] + 1})["fingerprint"],
        }
    else:
        data.update(
            editor=actor,
            model=req.model.model_dump() if isinstance(req, Edit) else rec["original"],
        )
    commit(aid, [row(rec["id"], rec, data)], expires=rec["expires"])
    return preview({**data, "id": rec["id"], "seq": rec["seq"] + 1}, aid)
