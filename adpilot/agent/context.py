"""What the Agent knows about the moment: the view, the brand, the selected object
and the mentions the person typed. ``build`` turns it into prompt text within a token
budget. Only ids and text fields travel: a creative's words, the last radar scan's
headline figures, the cached scorecard readings. Everything that came from a user or
the web is fenced as DATA (llm_tasks.fence) and tags are stripped, so nothing in it
can steer the task or reach the screen as markup."""
from __future__ import annotations

import re
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..llm_tasks import clean, fence
from .costs import estimate_tokens

CONTEXT_CAP_TOKENS = 1200
_TAG = re.compile(r"<[^>]{0,200}>")
_ID = r"^[A-Za-z0-9_.:-]{1,64}$"
_WORD = r"^[a-z][a-z0-9-]{0,39}$"


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    view: str = Field(pattern=_WORD)
    brand: str = Field(pattern=_WORD)
    selection_kind: Optional[str] = Field(default=None, pattern=_WORD)
    selection_id: Optional[str] = Field(default=None, pattern=_ID)
    mentions: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=5)


def _text(v, cap: int = 600) -> str:
    """A text field for the prompt: tags stripped, control characters out, capped."""
    return clean(_TAG.sub(" ", str(v or "")), cap).strip()


def _creative_block(doc: dict) -> str:
    kind = str(doc.get("kind") or "")
    lines = [f"id {doc.get('id')} · {kind} · {_text(doc.get('placement') or doc.get('format'), 40)} · "
             f"{doc.get('width') or ''}x{doc.get('height') or ''} · language {_text(doc.get('language'), 12) or '-'}"]
    for layer in (doc.get("layers") or [])[:12]:
        if not isinstance(layer, dict):
            continue
        if layer.get("type") in ("text", "cta") and layer.get("text"):
            role = _text(layer.get("role") or layer.get("type"), 24)
            lines.append(f"- {role}: {_text(layer.get('text'), 300)}")
    for scene in (doc.get("scenes") or [])[:8]:
        if isinstance(scene, dict):
            vo = _text(scene.get("voiceover") or scene.get("voice_over"), 200)
            ost = _text(scene.get("text") or scene.get("on_screen_text"), 120)
            if vo or ost:
                lines.append(f"- scene: {ost} {('(VO: ' + vo + ')') if vo else ''}".strip())
    return "\n".join(lines)


def _selection(ctx: Context, aid: str) -> str:
    if not ctx.selection_kind:
        return "SELECTION: none"
    head = f"SELECTION: {ctx.selection_kind} {ctx.selection_id or ''}".strip()
    if ctx.selection_kind == "creative" and ctx.selection_id:
        try:
            from .. import creative_doc
            doc = creative_doc.get_doc(ctx.selection_id, aid)
        except Exception:
            doc = None
        if doc and str(doc.get("brand") or "") == ctx.brand:
            return head + "\n" + fence("SELECTED_CREATIVE", _creative_block(doc), 2400)
    return head


def _radar(aid: str, brand: str) -> str:
    try:
        from ..radar import service as radar
        scan = radar.last_scan(aid, brand)
    except Exception:
        scan = None
    if not scan:
        return ""
    ads = scan.get("ads") or []
    labels = [_text((c or {}).get("label") or (c or {}).get("angle"), 40) for c in (scan.get("clusters") or [])[:6]
              if isinstance(c, dict)]
    pages = sorted({_text(a.get("page_name"), 40) for a in ads if isinstance(a, dict) and a.get("page_name")})[:6]
    out = f"RADAR: {len(ads)} competitor ads in the last scan"
    if labels:
        out += "; angles: " + ", ".join(x for x in labels if x)
    if pages:
        out += "; advertisers: " + fence("ADVERTISERS", ", ".join(pages), 300)
    return out


def scorecard_rows(aid: str, brand: str) -> list[dict]:
    """The latest cached readings per connected account (never a network call here)."""
    from ..publish import connections
    from ..store import get_store
    s = get_store()
    rows = []
    for c in connections.for_brand(brand, aid)[:8]:
        hit = s.get_record("insights", str(c.get("id") or ""), aid)
        if not hit or not hit.get("followers"):
            continue
        rows.append({"platform": c.get("platform"), "followers": hit.get("followers"),
                     "interactions_per_post": hit.get("interactions_per_post"),
                     "denominator_per_post": hit.get("denominator_per_post"),
                     "posts_per_week": hit.get("posts_per_week")})
    return rows


def _scorecard(aid: str, brand: str) -> str:
    try:
        from ..score import scorecard
        rows = scorecard_rows(aid, brand)
        if not rows:
            return ""
        card = scorecard.score_card(rows)
    except Exception:
        return ""
    parts = []
    for r in card.get("networks") or []:
        if isinstance(r, dict) and r.get("platform"):
            parts.append(f"{r['platform']}: {r.get('followers') or 0} followers, "
                         f"{r.get('posts_per_week') or '-'} posts/week, rate {r.get('rate') if r.get('rate') is not None else '-'} %")
    grade = card.get("grade") or "-"
    score = card.get("score")
    return f"SCORECARD: grade {grade}" + (f" ({score}/100)" if score is not None else "") + \
        ("; " + "; ".join(parts[:6]) if parts else "")


def _memory(aid: str, brand: str, market: str) -> str:
    try:
        from .. import brand_memory as bm
        return bm.prompt_block(bm.model_of(brand, aid), market=market)
    except Exception:
        return ""


def _fit(parts: list[str], cap_tokens: int) -> str:
    """Join the parts newest-last, dropping from the END (least essential first) and
    trimming the last kept part when the budget is tight."""
    out: list[str] = []
    used = 0
    for p in parts:
        if not p:
            continue
        t = estimate_tokens(p) + 1
        if used + t <= cap_tokens:
            out.append(p)
            used += t
        else:
            room = (cap_tokens - used - 1) * 4
            if room > 200:
                out.append(p[:room].rstrip() + " …")
            break
    return "\n\n".join(out)


def build(ctx: Context, aid: str, brand_obj, *, cap_tokens: int = CONTEXT_CAP_TOKENS) -> str:
    """The context block: header (ids and names), the brand memory, the selection, the
    last radar scan and the scorecard, within ``cap_tokens`` (header and memory first)."""
    name = _text(getattr(brand_obj, "name", "") or ctx.brand, 80)
    url = _text(getattr(brand_obj, "url", "") or "", 120)
    langs = list(getattr(brand_obj, "languages", None) or ["en"])
    market = str(langs[0] or "en")
    head = (f"CONTEXT\nview: {ctx.view}\nbrand: {ctx.brand} ({name}{', ' + url if url else ''}; "
            f"language {market})")
    if ctx.mentions:
        head += "\nmentions: " + ", ".join(_text(m, 60) for m in ctx.mentions)
    parts = [head, _memory(aid, ctx.brand, market), _selection(ctx, aid), _radar(aid, ctx.brand),
             _scorecard(aid, ctx.brand)]
    return _fit(parts, cap_tokens)
