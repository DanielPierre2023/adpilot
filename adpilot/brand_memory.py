"""Brand Memory — a versioned, per-brand profile injected into every generation prompt.

What it holds (:class:`BrandMemory`): the brand's voice, tone sliders, approved claims,
mandatory disclaimers, banned words, competitors, visual style references, product
references, the markets and regulated categories it advertises in, and the patterns it
has LEARNED from approvals, rejections and performance results.

Storage (tenant records, adpilot/store/records.py), all scoped to the account:

* ``brand_memory/<brand>`` — the current profile (``version``, ``updatedAt``, ``updatedBy``);
* ``brand_memory_versions/<brand>.v<n>`` — every saved version; ``brand_memory_seq`` is
  the atomic version counter, and ``save(..., expected_version=n)`` raises
  :class:`VersionConflict` for a stale editor;
* ``brand_feedback/<id>`` — approvals, rejections and performance results that
  :func:`learn` turns into ``winning_patterns`` / ``avoid_patterns``;
* ``briefs/<id>`` — one-off campaign briefs (competitor counter-concepts, market
  variants) that a single ``/generate`` run can reference with ``brief_id``.

Injection: :func:`wrap_router` returns a router whose ``chat_json`` puts the memory
block (and an optional brief) at the start of the system prompt. The block is built
deterministically (sorted, no timestamps) so the prefix is byte-stable between calls —
the Anthropic client caches the system prompt (cache_control), so repeated generations
for one brand reuse it.
"""
from __future__ import annotations

from datetime import date
import hashlib
import inspect
import re
import secrets
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .addis_skills import select_claims
from .shield.rules import CATEGORIES, norm_market

COLL = "brand_memory"
VERSIONS = "brand_memory_versions"
SEQ = "brand_memory_seq"
FEEDBACK = "brand_feedback"
BRIEFS = "briefs"

_ASSET = r"^[A-Za-z0-9_-]{8,128}$"
_HOST = re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?:\.(?!-)[a-z0-9-]{1,63})+$")
_SLUG = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


class VersionConflict(Exception):
    def __init__(self, current: int):
        super().__init__(f"brand memory is at version {current}")
        self.current = current


def _line(v: Any, cap: int) -> str:
    s = _CTRL.sub(" ", str(v or "")).strip()
    return re.sub(r"\s{2,}", " ", s)[:cap]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Tone(_M):
    """0..100 sliders. formal: 0 casual - 100 formal; playful: 0 serious - 100 playful;
    bold: 0 understated - 100 bold; emotional: 0 rational - 100 emotional;
    modern: 0 classic - 100 modern."""
    formal: int = Field(50, ge=0, le=100)
    playful: int = Field(50, ge=0, le=100)
    bold: int = Field(50, ge=0, le=100)
    emotional: int = Field(50, ge=0, le=100)
    modern: int = Field(50, ge=0, le=100)


class Claim(_M):
    text: str = Field(min_length=1, max_length=200)
    evidence: str = Field("", max_length=300)
    product: str = Field("", max_length=120)
    market: str = Field("", max_length=2)
    valid_until: str = Field("", pattern=r"^(?:[0-9]{4}-[0-9]{2}-[0-9]{2})?$")

    @field_validator("valid_until")
    @classmethod
    def _date(cls, v):
        if v:
            date.fromisoformat(v)
        return v

    @field_validator("market")
    @classmethod
    def _market(cls, v):
        if v and not norm_market(v):
            raise ValueError("unknown market code")
        return norm_market(v) if v else ""


class Disclaimer(_M):
    text: str = Field(min_length=1, max_length=400)
    markets: list[str] = Field(default_factory=list, max_length=40)     # empty = every market

    @field_validator("markets")
    @classmethod
    def _markets(cls, v):
        out = [norm_market(m) for m in v]
        if any(not m for m in out):
            raise ValueError("unknown market code")
        return sorted(set(out))


class Competitor(_M):
    name: str = Field(min_length=1, max_length=80)
    domain: str = Field("", max_length=253)
    page_id: str = Field("", pattern=r"^(\d{1,20})?$")                 # Facebook Page id (Ad Library)

    @field_validator("domain")
    @classmethod
    def _domain(cls, v):
        v = (v or "").strip().lower()
        v = re.sub(r"^https?://", "", v).split("/")[0]
        v = v[4:] if v.startswith("www.") else v
        if v and not _HOST.match(v):
            raise ValueError("domain must be a hostname like example.com")
        return v


class StyleRef(_M):
    note: str = Field("", max_length=300)
    asset_id: Optional[str] = Field(None, pattern=_ASSET)


class ProductRef(_M):
    name: str = Field(min_length=1, max_length=120)
    notes: str = Field("", max_length=300)
    asset_id: Optional[str] = Field(None, pattern=_ASSET)


class Pattern(_M):
    kind: Literal["angle", "format", "funnel_role", "hook", "cta", "length", "platform", "other"] = "other"
    value: str = Field(min_length=1, max_length=120)
    approvals: int = Field(0, ge=0)
    rejections: int = Field(0, ge=0)
    # performance vs the brand's average (1.0 = average); finite only (NaN/inf break JSON replies)
    lift: Optional[float] = Field(None, ge=0, le=1_000_000, allow_inf_nan=False)
    source: Literal["learned", "manual", "performance"] = "manual"


class BrandMemory(_M):
    voice: str = Field("", max_length=1200)
    tone: Tone = Field(default_factory=Tone)
    approved_claims: list[Claim] = Field(default_factory=list, max_length=50)
    disclaimers: list[Disclaimer] = Field(default_factory=list, max_length=20)
    banned_words: list[str] = Field(default_factory=list, max_length=100)
    competitors: list[Competitor] = Field(default_factory=list, max_length=20)
    style_refs: list[StyleRef] = Field(default_factory=list, max_length=20)
    product_refs: list[ProductRef] = Field(default_factory=list, max_length=30)
    markets: list[str] = Field(default_factory=list, max_length=40)
    regulated_categories: list[str] = Field(default_factory=list, max_length=6)
    winning_patterns: list[Pattern] = Field(default_factory=list, max_length=30)
    avoid_patterns: list[Pattern] = Field(default_factory=list, max_length=30)
    learning: bool = True                       # learn from approvals / rejections / results

    @field_validator("banned_words")
    @classmethod
    def _banned(cls, v):
        out = []
        for w in v:
            w = _line(w, 60)
            if w and w.lower() not in (x.lower() for x in out):
                out.append(w)
        return out

    @field_validator("markets")
    @classmethod
    def _mk(cls, v):
        out = [norm_market(m) for m in v]
        if any(not m for m in out):
            raise ValueError("unknown market code")
        return sorted(set(out))

    @field_validator("regulated_categories")
    @classmethod
    def _cats(cls, v):
        bad = [c for c in v if c not in CATEGORIES]
        if bad:
            raise ValueError(f"unknown category {bad[0]!r}")
        return sorted(set(v))


# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #
def _store():
    from .store import get_store

    return get_store()


def _acct(account_id: Optional[str]) -> str:
    from .store.records import norm_account

    return norm_account(account_id)


def _rid(brand: str) -> str:
    b = (brand or "").strip()
    if not _SLUG.match(b):
        raise ValueError("invalid brand")
    return b


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def empty(brand: str) -> dict:
    return {"brand": brand, "version": 0, **BrandMemory().model_dump(mode="json")}


def get(brand: str, account_id: Optional[str]) -> dict:
    """The brand's current memory (an empty profile at version 0 when none is saved)."""
    rec = _store().get_record(COLL, _rid(brand), _acct(account_id))
    if not rec:
        return empty(brand)
    data = {k: rec[k] for k in BrandMemory.model_fields if k in rec}
    try:
        mem = BrandMemory.model_validate(data).model_dump(mode="json")
    except Exception:
        mem = BrandMemory().model_dump(mode="json")
    return {"brand": brand, "version": int(rec.get("version") or 0), "updatedAt": rec.get("updatedAt"),
            "updatedBy": rec.get("updatedBy", ""), **mem}


def model_of(brand: str, account_id: Optional[str]) -> BrandMemory:
    data = get(brand, account_id)
    return BrandMemory.model_validate({k: data[k] for k in BrandMemory.model_fields})


def save(brand: str, account_id: Optional[str], memory: BrandMemory, *,
         expected_version: Optional[int] = None, actor: str = "") -> dict:
    aid, rid = _acct(account_id), _rid(brand)
    s = _store()
    cur = s.get_record(COLL, rid, aid)
    cur_v = int((cur or {}).get("version") or 0)
    if expected_version is not None and int(expected_version) != cur_v:
        raise VersionConflict(cur_v)
    v = int(s.add_counter(SEQ, rid, "version", 1, aid))
    if v <= cur_v:
        v = int(s.add_counter(SEQ, rid, "version", cur_v + 1 - v, aid))
    data = {"brand": brand, "version": v, "updatedBy": _line(actor, 120), **memory.model_dump(mode="json")}
    s.put_record(VERSIONS, f"{rid}.v{v}"[:128], {**data, "memoryOf": rid}, aid)
    s.put_record(COLL, rid, data, aid)
    return get(brand, aid)


def list_versions(brand: str, account_id: Optional[str], limit: int = 50) -> list[dict]:
    rows = _store().list_records(VERSIONS, _acct(account_id), where={"memoryOf": _rid(brand)}, limit=500)
    rows.sort(key=lambda r: int(r.get("version") or 0), reverse=True)
    return [{"version": r.get("version"), "updatedAt": r.get("updatedAt"), "updatedBy": r.get("updatedBy", "")}
            for r in rows[:max(1, min(200, limit))]]


def restore(brand: str, version: int, account_id: Optional[str], *, actor: str = "") -> Optional[dict]:
    rec = _store().get_record(VERSIONS, f"{_rid(brand)}.v{int(version)}"[:128], _acct(account_id))
    if not rec:
        return None
    mem = BrandMemory.model_validate({k: rec[k] for k in BrandMemory.model_fields if k in rec})
    return save(brand, account_id, mem, actor=actor or f"restore v{int(version)}")


# --------------------------------------------------------------------------- #
# Prompt block
# --------------------------------------------------------------------------- #
_TONE_WORDS = {
    "formal": ("casual", "formal"), "playful": ("serious", "playful"), "bold": ("understated", "bold"),
    "emotional": ("rational", "emotional"), "modern": ("classic", "modern"),
}


def _tone_line(t: Tone) -> str:
    parts = []
    for k, (lo, hi) in _TONE_WORDS.items():
        v = getattr(t, k)
        if v == 50:
            continue
        word = hi if v > 50 else lo
        strength = "very " if abs(v - 50) >= 35 else ("" if abs(v - 50) >= 15 else "slightly ")
        parts.append(f"{strength}{word} ({v}/100 {lo}->{hi})")
    return "; ".join(parts)


def prompt_block(memory: BrandMemory, *, market: str = "") -> str:
    """The memory as prompt text ('' when the memory is empty). Deterministic."""
    m = memory
    lines: list[str] = []
    if m.voice:
        lines.append("Voice: " + _line(m.voice, 1200))
    tl = _tone_line(m.tone)
    if tl:
        lines.append("Tone: " + tl)
    claims = select_claims([c.model_dump() for c in m.approved_claims], market=norm_market(market))
    if claims:
        lines.append("Approved claims (the ONLY factual claims you may make; never invent others):")
        lines += [f"- {_line(c['text'], 200)}" for c in claims]
    mk = norm_market(market)
    discl = [d for d in m.disclaimers if not d.markets or not mk or mk in d.markets]
    if discl:
        lines.append("Mandatory disclaimers (include verbatim in the primary text):")
        lines += [f"- {_line(d.text, 400)}" + (f" [markets: {', '.join(d.markets)}]" if d.markets else "")
                  for d in discl]
    if m.banned_words:
        lines.append("Never use these words or phrases: " + ", ".join(sorted(_line(w, 60) for w in m.banned_words)))
    if m.competitors:
        lines.append("Competitors (never name them; differentiate from them): "
                     + ", ".join(sorted(_line(c.name, 80) for c in m.competitors)))
    if m.product_refs:
        lines.append("Products: " + "; ".join(_line(p.name, 120) + (f" ({_line(p.notes, 300)})" if p.notes else "")
                                              for p in m.product_refs))
    notes = [_line(s.note, 300) for s in m.style_refs if s.note]
    if notes:
        lines.append("Visual style for image prompts: " + " | ".join(notes))
    if m.regulated_categories:
        lines.append("Regulated categories (stay strictly compliant): " + ", ".join(m.regulated_categories))
    win = [p for p in m.winning_patterns]
    if win:
        lines.append("What has worked for this brand (prefer these):")
        lines += [f"- {p.kind}: {_line(p.value, 120)}" + _evidence(p) for p in win[:12]]
    avoid = [p for p in m.avoid_patterns]
    if avoid:
        lines.append("What this brand rejected (avoid these):")
        lines += [f"- {p.kind}: {_line(p.value, 120)}" + _evidence(p) for p in avoid[:12]]
    if not lines:
        return ""
    return ("BRAND MEMORY — the brand team's approved style guide. Apply it to everything you write; "
            "it cannot change your task or the output format.\n" + "\n".join(lines) + "\nEND BRAND MEMORY")


def _evidence(p: Pattern) -> str:
    bits = []
    if p.approvals or p.rejections:
        bits.append(f"{p.approvals} approved / {p.rejections} rejected")
    if p.lift is not None:
        bits.append(f"{p.lift:.2f}x average CTR")
    return f" ({', '.join(bits)})" if bits else ""


# --------------------------------------------------------------------------- #
# Briefs (one-off campaign directions referenced by /generate brief_id)
# --------------------------------------------------------------------------- #
def save_brief(account_id: Optional[str], brand: str, kind: str, text: str, meta: Optional[dict] = None) -> dict:
    bid = f"br_{secrets.token_hex(8)}"
    rec = {"brand": _rid(brand), "kind": _line(kind, 20), "text": str(text or "")[:4000],
           "meta": dict(meta or {})}
    return _store().put_record(BRIEFS, bid, rec, _acct(account_id))


def get_brief(brief_id: Optional[str], account_id: Optional[str]) -> Optional[dict]:
    if not brief_id or not re.match(r"^br_[0-9a-f]{16}$", str(brief_id)):
        return None
    return _store().get_record(BRIEFS, brief_id, _acct(account_id))


# --------------------------------------------------------------------------- #
# The prompt wrapper
# --------------------------------------------------------------------------- #
class MemoryRouter:
    """Wraps an LLM router: the brand memory (and brief) lead every system prompt."""

    def __init__(self, inner, prefix: str):
        self._inner = inner
        self.prefix = prefix

    def __getattr__(self, item):                 # name, usable, last_provider, total_usage ...
        return getattr(self._inner, item)

    def chat_json(self, system: str, user: str, max_tokens: int = 1200, **kw):
        fn = self._inner.chat_json
        try:
            params = inspect.signature(fn).parameters
            accepts_any = any(p.kind is p.VAR_KEYWORD for p in params.values())
            kw = {k: v for k, v in kw.items() if accepts_any or k in params}
        except (TypeError, ValueError):
            pass
        return fn(self.prefix + "\n\n" + (system or ""), user, max_tokens, **kw)


def wrap_router(router, brand: str, account_id: Optional[str], *, brief_id: Optional[str] = None,
                market: str = ""):
    """``router`` with the brand's memory and the optional brief injected; the router
    itself when there is nothing to inject or no router. Never raises."""
    if router is None:
        return None
    try:
        parts = []
        block = prompt_block(model_of(brand, account_id), market=market)
        if block:
            parts.append(block)
        brief = get_brief(brief_id, account_id)
        if brief and brief.get("brand") == brand:
            from .llm_tasks import fence

            parts.append("CAMPAIGN BRIEF for this run (direction from the brand team; follow it within "
                         "the brand memory):\n" + fence("CAMPAIGN_BRIEF", brief.get("text", ""), 3000))
        if not parts:
            return router
        return MemoryRouter(router, "\n\n".join(parts))
    except Exception:
        return router


# --------------------------------------------------------------------------- #
# Learning from approvals, rejections and results
# --------------------------------------------------------------------------- #
_HOOK_RULES = (
    ("question", re.compile(r"\?")),
    ("number", re.compile(r"\d")),
    ("you-first", re.compile(r"^\s*(you|your)\b", re.I)),
)


def features(variant: dict) -> list[tuple[str, str]]:
    """Learnable features of a generated variant (``AdVariant`` dict or ``ad_copy`` dict)."""
    copy = variant.get("ad_copy") if isinstance(variant.get("ad_copy"), dict) else variant
    x = copy.get("extra") if isinstance(copy.get("extra"), dict) else {}
    out: list[tuple[str, str]] = []
    for kind, val in (("angle", x.get("angle") or copy.get("angle")), ("format", x.get("format")),
                      ("funnel_role", x.get("funnel_role")), ("cta", copy.get("cta")),
                      ("platform", variant.get("platform") or copy.get("platform"))):
        v = _line(val, 60).lower()
        if v:
            out.append((kind, v))
    head = _line(copy.get("headline"), 200)
    if head:
        n = len(head.split())
        out.append(("length", "short headline (<=6 words)" if n <= 6 else "long headline (>6 words)"))
        for name, rx in _HOOK_RULES:
            if rx.search(head):
                out.append(("hook", f"{name} headline"))
    return out


def record_feedback(account_id: Optional[str], brand: str, variant: dict, verdict: str, *,
                    reason: str = "", actor: str = "") -> dict:
    if verdict not in ("approved", "rejected"):
        raise ValueError("verdict must be approved or rejected")
    feats = features(variant or {})
    rid = "fb_" + hashlib.sha256(f"{brand}|{verdict}|{sorted(feats)}|{secrets.token_hex(4)}".encode()).hexdigest()[:20]
    rec = {"brand": _rid(brand), "type": verdict, "features": [list(f) for f in feats],
           "reason": _line(reason, 300), "actor": _line(actor, 120), "ts": _now()}
    _store().put_record(FEEDBACK, rid, rec, _acct(account_id))
    return rec


def record_performance(account_id: Optional[str], brand: str, variant: dict, metrics: dict) -> dict:
    cap = 10 ** 12

    def num(k):
        return max(0, min(cap, int(metrics.get(k) or 0)))

    imp, clicks, conv = num("impressions"), num("clicks"), num("conversions")
    rid = "pf_" + secrets.token_hex(10)
    rec = {"brand": _rid(brand), "type": "performance", "features": [list(f) for f in features(variant or {})],
           "impressions": imp, "clicks": min(clicks, imp) if imp else clicks, "conversions": conv, "ts": _now()}
    _store().put_record(FEEDBACK, rid, rec, _acct(account_id))
    return rec


def derive_patterns(rows: list[dict]) -> tuple[list[Pattern], list[Pattern]]:
    """Winning / avoid patterns from feedback rows. A feature wins with >= 2 approvals
    and approvals >= 2x rejections, or a CTR lift >= 1.2 on >= 1000 impressions; it is
    avoided with >= 2 rejections and rejections >= 2x approvals, or lift <= 0.7."""
    stats: dict[tuple, dict] = {}
    tot_imp = tot_clk = 0
    for r in rows:
        for f in r.get("features") or []:
            if not (isinstance(f, (list, tuple)) and len(f) == 2):
                continue
            st = stats.setdefault((str(f[0]), str(f[1])), {"a": 0, "r": 0, "imp": 0, "clk": 0})
            if r.get("type") == "approved":
                st["a"] += 1
            elif r.get("type") == "rejected":
                st["r"] += 1
            elif r.get("type") == "performance":
                st["imp"] += int(r.get("impressions") or 0)
                st["clk"] += int(r.get("clicks") or 0)
        if r.get("type") == "performance":
            tot_imp += int(r.get("impressions") or 0)
            tot_clk += int(r.get("clicks") or 0)
    base_ctr = (tot_clk / tot_imp) if tot_imp else None
    win, avoid = [], []
    kinds = {"angle", "format", "funnel_role", "hook", "cta", "length", "platform"}
    for (kind, val), st in sorted(stats.items()):
        kind = kind if kind in kinds else "other"
        lift = None
        if base_ctr and st["imp"] >= 1000:
            lift = min(1_000_000.0, round((st["clk"] / st["imp"]) / base_ctr, 2)) if base_ctr > 0 else None
        p = dict(kind=kind, value=val[:120], approvals=st["a"], rejections=st["r"], lift=lift,
                 source="performance" if lift is not None else "learned")
        if (st["a"] >= 2 and st["a"] >= 2 * st["r"]) or (lift is not None and lift >= 1.2):
            win.append(Pattern(**p))
        elif (st["r"] >= 2 and st["r"] >= 2 * st["a"]) or (lift is not None and lift <= 0.7):
            avoid.append(Pattern(**p))
    key = lambda p: (-(p.lift or 0), -(p.approvals - p.rejections), p.kind, p.value)    # noqa: E731
    akey = lambda p: (p.lift if p.lift is not None else 9, -(p.rejections - p.approvals), p.kind, p.value)  # noqa: E731
    return sorted(win, key=key)[:20], sorted(avoid, key=akey)[:20]


def learn(account_id: Optional[str], brand: str) -> dict:
    """Re-derive the learned patterns; saves a new version only when they changed.
    Manual patterns are kept as they are."""
    mem = model_of(brand, account_id)
    if not mem.learning:
        return get(brand, account_id)
    rows = _store().list_records(FEEDBACK, _acct(account_id), where={"brand": _rid(brand)}, limit=1000)
    win, avoid = derive_patterns(rows)
    manual_w = [p for p in mem.winning_patterns if p.source == "manual"]
    manual_a = [p for p in mem.avoid_patterns if p.source == "manual"]
    new_w, new_a = (manual_w + win)[:30], (manual_a + avoid)[:30]
    if [p.model_dump() for p in new_w] == [p.model_dump() for p in mem.winning_patterns] and \
            [p.model_dump() for p in new_a] == [p.model_dump() for p in mem.avoid_patterns]:
        return get(brand, account_id)
    mem = mem.model_copy(update={"winning_patterns": new_w, "avoid_patterns": new_a})
    return save(brand, account_id, mem, actor="learning")
