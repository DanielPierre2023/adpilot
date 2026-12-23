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


def _profile(brand_obj) -> str:
    """The brand's own profile as the person set it: tagline, description, audience,
    value propositions, products, tone, currency, markets."""
    g = lambda k: getattr(brand_obj, k, None)   # noqa: E731
    lines = []
    for key, label in (("tagline", "tagline"), ("description", "description"), ("audience", "audience")):
        v = _text(g(key), 300)
        if v:
            lines.append(f"{label}: {v}")
    for key, label in (("value_props", "value propositions"), ("products", "products"), ("tone", "tone")):
        vals = [_text(v, 80) for v in (g(key) or [])[:8] if v]
        if vals:
            lines.append(f"{label}: " + "; ".join(v for v in vals if v))
    cur = _text(g("currency"), 8)
    if cur:
        lines.append(f"currency: {cur}")
    markets = []
    for t in (g("targets") or [])[:12]:
        if isinstance(t, dict):
            m = _text(t.get("market") or t.get("country"), 12)
            lang = _text(t.get("language"), 12)
            if m or lang:
                markets.append(m + (f" ({lang})" if lang and m else lang))
    if markets:
        lines.append("markets (from the brand map): " + ", ".join(dict.fromkeys(x for x in markets if x)))
    if not lines:
        return ""
    return "PROFILE (set by the person in the brand kit):\n" + fence("PROFILE", "\n".join(lines), 1400)


def _site(brand_obj) -> str:
    """The brand's site read (structured.site_facts_text): real products and prices, offers,
    positioning, audiences, proof points, objections, hooks. Empty until the site is read."""
    try:
        from ..brand.structured import site_facts_text
        text = site_facts_text(getattr(brand_obj, "site_intel", None), limit=1800)
    except Exception:
        text = ""
    if not text:
        return ""
    return ("SITE FACTS (read from the brand's own site; the only prices and offers to use):\n"
            + fence("SITE_FACTS", text, 2000))


def _known(brand_obj, aid: str, brand: str, radar_ok: bool, memory_ok: bool) -> str:
    """One line each of what AdPilot already holds and what it does not, with the view that
    gathers the missing piece: the Agent must never ask the person for held data."""
    intel = getattr(brand_obj, "site_intel", None) or {}
    known, unknown = [], []
    if isinstance(intel, dict) and intel:
        n = intel.get("product_count")
        known.append("site read" + (f" ({n} products" + (f", prices in {intel['currency']}" if intel.get("currency") else "") + ")"
                                     if isinstance(n, int) else ""))
    else:
        unknown.append("site read (Brand kit > Site intelligence reads it; never ask the person to describe the site)")
    langs = [str(x) for x in (getattr(brand_obj, "languages", None) or []) if x]
    if langs:
        known.append("languages " + ", ".join(langs[:6]))
    if getattr(brand_obj, "targets", None):
        known.append("brand map with markets")
    else:
        unknown.append("markets (the Markets view)")
    if radar_ok:
        known.append("radar scan")
    else:
        unknown.append("competitor radar scan (the Competitor radar view)")
    if memory_ok:
        known.append("brand memory")
    else:
        unknown.append("brand memory (the Brand memory view)")
    try:
        from ..publish import connections
        conns = [c.get("platform") for c in connections.for_brand(brand, aid) if (connections.public(c) or {}).get("connected")]
    except Exception:
        conns = []
    if conns:
        known.append("connected: " + ", ".join(sorted({str(c) for c in conns if c})))
    else:
        unknown.append("connected social account (Settings > Connections)")
    out = "KNOWN: " + ", ".join(k for k in known if k)
    if unknown:
        out += "\nUNKNOWN: " + "; ".join(unknown)
    return out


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
    """The context block: header (ids and names), what is known and unknown, the site facts,
    the profile, the brand memory, the selection, the last radar scan and the scorecard, within
    ``cap_tokens`` (the first parts first)."""
    name = _text(getattr(brand_obj, "name", "") or ctx.brand, 80)
    url = _text(getattr(brand_obj, "url", "") or "", 120)
    langs = list(getattr(brand_obj, "languages", None) or ["en"])
    market = str(langs[0] or "en")
    head = (f"CONTEXT\nview: {ctx.view}\nbrand: {ctx.brand} ({name}{', ' + url if url else ''}; "
            f"language {market})")
    if ctx.mentions:
        head += "\nmentions: " + ", ".join(_text(m, 60) for m in ctx.mentions)
    memory, radar = _memory(aid, ctx.brand, market), _radar(aid, ctx.brand)
    parts = [head, _known(brand_obj, aid, ctx.brand, bool(radar), bool(memory)), _site(brand_obj),
             _profile(brand_obj), memory, _selection(ctx, aid), radar, _scorecard(aid, ctx.brand)]
    return _fit(parts, cap_tokens)
