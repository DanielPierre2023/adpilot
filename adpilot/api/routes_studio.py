"""Studio support routes: the 2-click campaign defaults, the layered editor's
version restore and background regeneration, and per-creative copy edits.

* ``GET  /studio/defaults?brand=``          smart defaults for a one-click campaign
  (objective from the brand's intent, platforms from the connected networks, the
  site's language, a variant count the balance can cover — the BYO allowance when
  pictures run on the account's own key) — viewer+.
* ``GET  /creatives/{id}/versions/{n}``     one saved version of a creative document,
  so the editor can show and restore it — viewer+.
* ``POST /studio/background``               a new AI background for the editor (no text
  in the picture). Metered like one standard image: reserve 1 before the provider is
  called, commit on success, release on failure; BYO keys count against the plan's
  BYO allowance instead of credits — editor+, active account.
* ``PUT  /studio/copy/{key}``               save edits for one generated creative, merged
  into what was saved before: ad copy (headline, primary text, description, CTA,
  hashtags) and the edited picture (``image_url`` /gallery path, ``doc_id``). ``key``
  is the creative's ``image_id``. The compliance gate re-checks edited copy — editor+.
* ``GET  /studio/copy?keys=a,b``            the saved edits for those creatives — viewer+.
* ``GET  /studio/fonts/{name}``             the renderer's Inter / Poppins files, so the
  editor preview matches the export — viewer+, whitelisted names only.

Everything is scoped to the caller's account (tenant records); another account's
data is never visible.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator

from .. import creative_doc as cd
from .deps import check_brand_access, current_account_id, new_router, require_active_account, require_role

_log = logging.getLogger("adpilot.studio")

router = new_router(tags=["studio"])

COPY = "variant_copy"
_KEY = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_LANG = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$")

# Words on a site that reveal what the brand wants people to do, in priority order.
_INTENT = [
    ("sales", r"\b(shop|store|buy|cart|checkout|order now|add to bag|price|sale|discount|free shipping)\b"),
    ("subscriptions", r"\b(subscribe|subscription|newsletter|membership|member|sign up|signup|join)\b"),
    ("leads", r"\b(book|booking|appointment|quote|demo|consultation|contact us|get in touch|enquire|inquire)\b"),
    ("app_installs", r"\b(app store|google play|download the app|get the app)\b"),
]
# Connected networks -> the generator's platform families.
_NET_TO_PLATFORM = {
    "meta": "meta", "facebook": "meta", "instagram": "meta", "threads": "meta",
    "linkedin": "linkedin", "tiktok": "tiktok", "x": "x", "twitter": "x",
    "google": "google", "youtube": "google", "google_business": "google",
}
_PLATFORM_ORDER = ["meta", "linkedin", "tiktok", "google", "x"]


def _brand(slug: str, user: Optional[dict]):
    """The brand, or 404 (also for a member whose clients don't include it: routes
    check here themselves rather than rely on the auth middleware seeing the body)."""
    from ..config import load_brands

    check_brand_access(user, slug, "brand")
    b = load_brands().get(slug or "")
    if not b:
        raise HTTPException(404, "unknown brand")
    return b


def _intent_objective(b) -> tuple[str, str]:
    """(objective, why) from the brand map's brand target, else from the site's words."""
    for t in b.targets or []:
        if isinstance(t, dict) and t.get("key") == "brand" and t.get("objective"):
            return str(t["objective"]), "map"
    text = " ".join([b.description or "", b.tagline or "", b.default_cta or "", b.notes or ""]
                    + list(b.products or []) + list(b.keywords or []) + list(b.value_props or [])).lower()
    for obj, pat in _INTENT:
        if re.search(pat, text):
            return obj, "site"
    return "traffic", "default"


def _connected_platforms(aid: str) -> list[str]:
    try:
        from ..publish import connections

        rows = connections.list_connections(aid) or []
    except Exception:
        rows = []
    found = set()
    for r in rows:
        if not isinstance(r, dict) or r.get("connected") is False:
            continue
        # a connection that was started but never finished (no token yet), or that needs
        # to be reconnected, cannot publish, so it does not steer the one-click platforms
        if str(r.get("status") or "connected").lower() not in ("connected", "active"):
            continue
        net = str(r.get("platform") or r.get("network") or "").lower()
        p = _NET_TO_PLATFORM.get(net)
        if p:
            found.add(p)
    return [p for p in _PLATFORM_ORDER if p in found]


@router.get("/studio/defaults")
def studio_defaults(brand: str, _r=Depends(require_role("viewer")), aid=Depends(current_account_id)):
    from .. import accounts
    from .. import entitlements as ent

    b = _brand(brand, _r)
    objective, why = _intent_objective(b)
    connected = _connected_platforms(aid)
    platforms = connected[:2] or ["meta"]
    lang = (b.languages or ["en"])[0]
    try:
        acct = accounts.get_or_create(aid)
        byo = ent.uses_byo(acct, accounts.provider_for(acct, "image"))
    except Exception:
        byo = False
    per_image = ent.credits_for("image", 1)
    try:
        left = ent.available(aid)
        # pictures on the account's own key draw from the plan's BYO allowance instead
        pool = ent.available(aid, byo=True) if byo else left
        # the run is sized in pictures the balance still covers, not in credits
        pictures = ent.affordable(aid, "image", byo=byo)
    except Exception:
        left = pool = pictures = None
    per_platform = 3
    if pictures is not None and pictures >= 0:
        # never plan more AI photos than the balance covers; at 0 the run still makes
        # copy plus free branded graphics
        per_platform = max(1, min(3, pictures // max(1, len(platforms)))) if pictures else 3
    try:
        p = ent.plan(ent.plan_of(aid))
        video = bool(p.get("video"))
    except Exception:
        video = False
    return {
        "brand": b.slug, "objective": objective, "objective_source": why,
        "platforms": platforms, "connected": connected, "language": lang,
        "n_variants": per_platform, "credits_left": left, "image_credits": per_image,
        "estimated_credits": 0 if byo or left == 0 else per_platform * len(platforms) * per_image,
        "byo": byo, "byo_left": pool if byo else None,
        "video": video,
    }


@router.get("/creatives/{doc_id}/versions/{version}")
def creative_version(doc_id: str, version: int, _r=Depends(require_role("viewer")),
                     aid=Depends(current_account_id)):
    cur = cd.get_doc(doc_id, aid)
    if not cur:
        raise HTTPException(404, "unknown creative")
    check_brand_access(_r, cur.get("brand"))
    rec = cd.get_version(doc_id, version, aid)
    if not rec:
        raise HTTPException(404, "unknown version")
    out = {k: v for k, v in rec.items() if k != "docId"}
    out["id"] = doc_id
    return out


_FONT_TYPES = {".otf": "font/otf", ".ttf": "font/ttf"}


@router.get("/studio/fonts/{name}")
def editor_font(name: str, _r=Depends(require_role("viewer"))):
    """The renderer's own font files, so the editor previews text exactly as the
    export draws it. Only names the renderer uses are served (no path handling)."""
    from pathlib import Path

    from fastapi.responses import FileResponse

    if name not in set(cd._FONT_FILES.values()):
        raise HTTPException(404, "unknown font")
    path = Path(cd.__file__).parent / "assets" / "fonts" / name
    if not path.is_file():
        raise HTTPException(404, "unknown font")
    return FileResponse(path, media_type=_FONT_TYPES.get(path.suffix, "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=604800"})


class BackgroundRequest(BaseModel):
    brand: str = Field(max_length=200)
    prompt: str = Field("", max_length=1000)
    width: int = Field(1080, ge=16, le=cd.MAX_SIDE)
    height: int = Field(1350, ge=16, le=cd.MAX_SIDE)


def _provider_size(w: int, h: int) -> tuple[int, int]:
    r = w / float(h or 1)
    if r > 1.2:
        return 1536, 1024
    if r < 0.85:
        return 1024, 1536
    return 1024, 1024


@router.post("/studio/background")
def studio_background(req: BackgroundRequest, request: Request, _r=Depends(require_role("editor")),
                      _a=Depends(require_active_account), aid=Depends(current_account_id)):
    from .. import accounts, gallery
    from .. import entitlements as ent
    from .. import secrets as _secrets
    from ..providers.images import estimate_image_cost, get_image_providers
    from ..usage import NOMINAL_IMAGE_COST, add_usage, budget_images
    from .app import _account_rate_limit

    b = _brand(req.brand, _r)
    _account_rate_limit(request, "generate")
    acct = accounts.get_or_create(aid)
    engine = accounts.provider_for(acct, "image")
    byo = ent.uses_byo(acct, engine)
    # The account's own keys must be in place BEFORE the engines are built: a provider
    # reads its key when it is constructed, so building first would run a BYO account's
    # work on the house key while billing it to the BYO allowance.
    token = _secrets.set_key_overrides(accounts.env_key_overrides(acct) if ent.plan(acct.get("plan"))["byo"] else {})
    res = None
    try:
        try:
            providers = [p for p in get_image_providers(engine=engine) if p.name != "none"]
        except Exception:
            providers = []
        if not providers:
            raise HTTPException(503, "no image engine is configured — upload your own background instead")
        if not byo and min(budget_images(1), ent.house_budget_units(aid, 1, NOMINAL_IMAGE_COST)) < 1:
            raise ent.QuotaExceeded("The monthly image spend cap is reached — upload your own background "
                                    "or try again next period.")
        # entitlement errors propagate to the app's handler: {detail, code} + X-AdPilot-Code
        res = ent.reserve(aid, "image", 1, byo=byo, meta={"route": "studio/background", "brand": b.slug})
        raw, used, errors = _generate_background(providers, b, req)
    except BaseException:
        ent.release(res, note="background failed")
        raise
    finally:
        _secrets.reset_key_overrides(token)
    try:
        if raw:
            # EU AI Act Art. 50(2): the raw generated background is retrievable by URL on
            # its own, so it carries the machine-readable marking too (IPTC XMP "created
            # by a generative model"; C2PA as well when a certificate is configured)
            from ..shield import provenance

            raw = provenance.mark_bytes(raw, source="trainedAlgorithmicMedia")
        saved = gallery.save(raw, account_id=aid) if raw else None
    except BaseException:
        ent.release(res, note="background could not be stored")
        raise
    if not saved:
        ent.release(res, note="background failed")
        _log.warning("studio background failed for %s: %s", aid, ",".join(errors) or "no image")
        raise HTTPException(502, "the image engine did not return a picture — try again or upload one")
    ent.commit(res, used_units=1, ref=f"background:{saved[0]}")
    if not byo:
        cost = round(estimate_image_cost(used, "medium"), 3)
        try:
            add_usage(cost, 1)
        except Exception:
            pass
        ent.record_house_spend(aid, cost)
    from ..shield import provenance

    return {"asset_id": saved[0], "url": saved[1], "credits_used": 0 if byo else int(round(res.per_unit)),
            "byo": byo, "prompt": _scene(b, req),
            "provenance": provenance.media_record("image", source="trainedAlgorithmicMedia")}


def _scene(b, req: BackgroundRequest) -> str:
    return (req.prompt or "").strip() or (
        f"An evocative scene for {b.name}" + (f": {b.description}" if b.description else ""))


def _generate_background(providers, b, req: BackgroundRequest):
    """Try each engine in order; (raw bytes or None, engine used, error class names)."""
    prompt = (f"Professional, photorealistic advertising photograph. {_scene(b, req)}. High-end commercial "
              "photography, natural lighting, clean composition with generous negative space for "
              "a headline. Absolutely no text, words, letters, logos or watermarks in the image.")
    pw, ph = _provider_size(req.width, req.height)
    raw, used, errors = None, None, []
    for prov in providers:
        try:
            raw = prov.generate(prompt, pw, ph)
            if raw:
                used = prov.name
                break
        except Exception as e:
            errors.append(type(e).__name__)
    return raw, used, errors


_FIELDS = ("headline", "primary_text", "description", "cta", "hashtags", "image_url", "doc_id")
_GALLERY = re.compile(r"^/gallery/([A-Za-z0-9_-]{8,128})(\.(?:png|jpe?g|webp))?$")
_DOC_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class CopyEdit(BaseModel):
    """A partial edit: only the fields sent change; the rest of the saved edit stays."""
    brand: str = Field("", max_length=200)
    platform: str = Field("meta", max_length=20)
    headline: Optional[str] = Field(None, max_length=300)
    primary_text: Optional[str] = Field(None, max_length=3000)
    description: Optional[str] = Field(None, max_length=500)
    cta: Optional[str] = Field(None, max_length=80)
    hashtags: Optional[list[str]] = Field(None, max_length=30)
    link: Optional[str] = Field(None, max_length=2048)
    language: str = Field("", max_length=20)
    # the edited picture (a render of the creative's document) and that document's id
    image_url: Optional[str] = Field(None, max_length=200)
    doc_id: Optional[str] = Field(None, max_length=64)

    @field_validator("hashtags")
    @classmethod
    def _tags(cls, v):
        if v is None:
            return v
        out = []
        for t in v:
            t = re.sub(r"\s+", "", str(t or ""))[:60]
            if t:
                out.append(t if t.startswith("#") else "#" + t)
        return out

    @field_validator("language")
    @classmethod
    def _lang(cls, v):
        v = (v or "").strip()
        if v and not _LANG.match(v):
            raise ValueError("invalid language")
        return v

    @field_validator("image_url")
    @classmethod
    def _img(cls, v):
        if v is not None and not _GALLERY.match(v):
            raise ValueError("image_url must be a /gallery/<id> path")
        return v

    @field_validator("doc_id")
    @classmethod
    def _doc(cls, v):
        if v is not None and not _DOC_ID.match(v):
            raise ValueError("invalid document id")
        return v


_BANNED = re.compile(r"^Banned words:\s*(.*)$", re.I | re.M)   # the brand kit's line in notes


def _banned_hits(b, data: dict) -> list[str]:
    """The brand kit's banned words (kept as one 'Banned words: a, b' line of the
    brand notes) that appear in the edited copy, matched as whole words."""
    m = _BANNED.search(b.notes or "")
    words = [w.strip() for w in (m.group(1).split(",") if m else []) if w.strip()][:100]
    text = " ".join(str(data.get(f) or "") for f in ("headline", "primary_text", "description", "cta"))
    text += " " + " ".join(str(t) for t in (data.get("hashtags") or []))
    return [w for w in words
            if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text, re.I | re.U)]


def _key(key: str) -> str:
    if not _KEY.match(key or ""):
        raise HTTPException(400, "invalid creative key")
    return key


@router.put("/studio/copy/{key}")
def save_copy(key: str, body: CopyEdit, _r=Depends(require_role("editor")), aid=Depends(current_account_id)):
    from .. import clients, gallery
    from ..store import get_store

    _key(key)
    if body.image_url and not gallery.can_access(_GALLERY.match(body.image_url).group(1), aid):
        raise HTTPException(404, "unknown image")
    s = get_store()
    prev = s.get_record(COPY, key, aid) or {}
    restricted = clients.allowed_brands(_r) is not None
    if prev.get("brand"):
        check_brand_access(_r, prev["brand"], "creative")
    elif prev and restricted:
        # an edit saved before records carried a brand: a member restricted to some
        # clients can't tell whose it is, so it is out of reach (owners/admins unaffected)
        raise HTTPException(404, "unknown creative")
    if body.brand:
        check_brand_access(_r, body.brand, "brand")
    elif restricted and not prev:
        raise HTTPException(400, "choose the brand this copy belongs to")
    data = {f: prev.get(f) for f in _FIELDS}
    data["brand"] = prev.get("brand") or (body.brand or None)
    data.update({f: getattr(body, f) for f in _FIELDS if getattr(body, f) is not None})
    qa = None
    if body.brand and any(getattr(body, f) is not None for f in ("headline", "primary_text", "description", "cta")):
        b = _brand(body.brand, _r)
        try:
            from ..generate.compliance import gate
            from ..models import AdCopy, Platform

            try:
                plat = Platform(body.platform)
            except ValueError:
                plat = Platform.meta
            c = AdCopy(platform=plat, headline=data.get("headline") or "", primary_text=data.get("primary_text") or "",
                       description=data.get("description") or None, cta=data.get("cta") or "Learn more",
                       language=body.language or "en", extra={})
            qa = gate(b, c, link=body.link or None, language=body.language or None)
        except Exception as e:                       # the check is advisory here
            _log.info("copy gate skipped: %s", type(e).__name__)
        hits = _banned_hits(b, data)
        if hits:
            qa = dict(qa or {"verdict": "pass", "blocks": [], "issues": []})
            qa["issues"] = list(qa.get("issues") or []) + [f"Uses a banned word: {w}" for w in hits]
            if qa.get("verdict") == "pass":
                qa["verdict"] = "revise"
    data["qa"] = qa if qa is not None else prev.get("qa")
    rec = s.put_record(COPY, key, data, aid)
    return {"key": key, "copy": {f: rec.get(f) for f in _FIELDS}, "qa": data["qa"], "updatedAt": rec.get("updatedAt")}


@router.get("/studio/copy")
def get_copy(keys: str = Query("", max_length=4000), _r=Depends(require_role("viewer")),
             aid=Depends(current_account_id)):
    from .. import clients
    from ..store import get_store

    out = {}
    s = get_store()
    # A member restricted to some clients sees only edits of those clients' brands;
    # edits saved before records carried a brand belong to nobody they can name.
    unrestricted = clients.allowed_brands(_r) is None
    for k in [k for k in (keys or "").split(",") if k][:60]:
        if not _KEY.match(k):
            continue
        rec = s.get_record(COPY, k, aid)
        if rec and (clients.brand_allowed(_r, str(rec["brand"])) if rec.get("brand") else unrestricted):
            out[k] = {f: rec.get(f) for f in _FIELDS + ("qa", "updatedAt")}
    return {"copy": out}
