"""Pre-flight Creative Score: 0-100 with a weighted breakdown and one-click fixes.

``score_doc`` scores a CreativeDoc (layout + copy); ``score_variant`` scores a generated
ad card (its CreativeDoc when it has one, else its image and copy). Every component is
0-100; the total is the weighted mean, capped when the policy check finds a blocker
(20) or a high-severity issue (59) — a pretty ad that will be rejected is not "good".
"""
from __future__ import annotations

import io
import math
import time
from typing import Optional

import numpy as np

from .. import creative_doc as cd
from . import fixes as fx
from . import judge as jg
from . import metrics as m
from . import policy as pol
from . import saliency as sal

SCORES = "creative_scores"

WEIGHTS = {
    "hook": 0.14, "contrast": 0.14, "offer": 0.10, "safe_zone": 0.10, "attention": 0.10,
    "policy": 0.10, "text_density": 0.08, "legibility": 0.08, "brand_visibility": 0.08, "cta": 0.08,
}
GRADES = ((85, "excellent"), (70, "good"), (50, "fair"), (0, "weak"))


def grade(score: float) -> str:
    return next(g for lim, g in GRADES if score >= lim)


def _clip(v: float) -> int:
    return int(round(max(0.0, min(100.0, v))))


def _issue(component: str, severity: str, message: str, **kw) -> dict:
    return {"component": component, "severity": severity, "message": message, **kw}


# --------------------------------------------------------------------------- #
# Components
# --------------------------------------------------------------------------- #
def text_density(doc) -> tuple[int, dict, list]:
    ta = m.text_area(doc)
    score = 100.0 if ta <= 0.20 else 100.0 * (0.60 - ta) / 0.40
    issues = [] if ta <= 0.20 else [_issue("text_density", "medium" if ta < 0.4 else "high",
                                           f"Text covers about {ta:.0%} of the image (aim for under 20%).")]
    return _clip(score), {"text_share": round(ta, 3)}, issues


def contrast(doc, base_img) -> tuple[int, dict, list, list]:
    rows, issues, fixes = [], [], []
    for la in m.text_layers(doc):
        need = m.AA_LARGE if m.is_large(la.font_size, la.font_weight, doc.width) else m.AA_NORMAL
        ratio = m.layer_contrast(la, base_img)["ratio"]
        ok = ratio >= need
        rows.append({"layer": la.id, "ratio": ratio, "required": need, "pass": ok})
        if not ok:
            issues.append(_issue("contrast", "high" if ratio < 3.0 else "medium",
                                 f"Low contrast on '{la.id}': {ratio:g}:1 (needs {need:g}:1).", layer=la.id))
            f = fx.contrast_fix(doc, la, base_img, ratio, need)
            if f:
                fixes.append(f)
    if not rows:
        return 100, {"layers": []}, [], []
    per = [100.0 * min(1.0, r["ratio"] / r["required"]) ** 2 for r in rows]
    return _clip(0.5 * min(per) + 0.5 * float(np.mean(per))), {"layers": rows}, issues, fixes


def legibility(doc) -> tuple[int, dict, list, list]:
    rows, issues, fixes, per = [], [], [], []
    for la in m.text_layers(doc):
        px = m.display_px(la.font_size, doc.width)
        rows.append({"layer": la.id, "px": round(px, 1)})
        if px < m.MIN_PX:
            per.append(max(0.0, 100.0 * px / m.MIN_PX - 40))
            issues.append(_issue("legibility", "medium", f"'{la.id}' is {px:.0f}px on a phone: too small to read.",
                                 layer=la.id))
            fixes.append(fx.text_size_fix(doc, la))
        elif px < fx.MIN_READ_PX:
            per.append(80.0)
        else:
            per.append(100.0)
    return (_clip(float(np.mean(per))) if per else 100), {"layers": rows}, issues, fixes


def safe_zone(doc) -> tuple[int, dict, list, list]:
    zone = m.safe_zone(doc)
    issues, fixes, worst = [], [], 0.0
    if not any(zone):
        return 100, {"zone": list(zone)}, [], []
    for la in doc.layers:
        if not isinstance(la, (cd.TextLayer, cd.CtaLayer, cd.LogoLayer)):
            continue
        if isinstance(la, (cd.TextLayer, cd.CtaLayer)) and not (la.text or "").strip():
            continue
        frac = m.unsafe_overlap(la, zone)
        if frac > 0.05:
            worst = max(worst, frac)
            issues.append(_issue("safe_zone", "high" if frac > 0.4 else "medium",
                                 f"'{la.id}' is {frac:.0%} under the app's UI (caption / buttons).", layer=la.id))
            fixes.append(fx.safe_zone_fix(doc, la, zone))
    score = 100.0 - 60.0 * len(issues) ** 0.5 * worst - 15.0 * min(len(issues), 3)
    return _clip(score if issues else 100), {"zone": list(zone), "violations": len(issues)}, issues, fixes


def brand_visibility(doc) -> tuple[int, dict, list]:
    zone = m.safe_zone(doc)
    logos = [la for la in doc.layers if isinstance(la, cd.LogoLayer) and la.opacity > 0.2]
    products = [la for la in doc.layers if isinstance(la, cd.ImageLayer) and la.opacity > 0.2]
    has_bg = bool(doc.background.asset_id or doc.background.url)
    score, issues = 0.0, []
    if logos:
        lg = max(logos, key=lambda la: la.w * la.h)
        score += 35
        if lg.w * lg.h >= 0.004:
            score += 15
        else:
            issues.append(_issue("brand_visibility", "low", "The logo is very small."))
        if not any(zone) or m.unsafe_overlap(lg, zone) <= 0.05:
            score += 10
    else:
        issues.append(_issue("brand_visibility", "medium", "No logo: add one so the ad is attributed to the brand."))
    if products:
        area = max(la.w * la.h for la in products)
        score += 40 if area >= 0.08 else 25
    elif has_bg:
        score += 30
    else:
        issues.append(_issue("brand_visibility", "medium", "No product or photo is visible."))
    return _clip(score), {"logo": bool(logos), "product_layers": len(products), "background_image": has_bg}, issues


def attention(img, targets: list[tuple]) -> tuple[int, dict, list]:
    """Spectral-residual saliency: does the eye land on the CTA / product / logo?"""
    smap = sal.saliency_map(img)
    conc = sal.concentration(smap)
    conc_score = 100.0 * min(1.0, max(0.0, (conc - 0.12) / 0.38))
    detail = {"concentration": round(conc, 3), "peak": [round(v, 3) for v in sal.peak(smap)]}
    issues = []
    if targets:
        lifts = [sal.lift(smap, b) for b in targets]
        lift = max(lifts)
        lift_score = 40.0 + 30.0 * math.log2(max(lift, 1e-3))
        detail["target_lift"] = round(lift, 2)
        score = 0.7 * max(0.0, min(100.0, lift_score)) + 0.3 * conc_score
        if lift < 1.0:
            issues.append(_issue("attention", "medium",
                                 "The eye is drawn away from the product and CTA (predicted saliency)."))
    else:
        score = conc_score
    if conc < 0.18:
        issues.append(_issue("attention", "low", "No clear focal point: attention is spread over the whole image."))
    return _clip(score), detail, issues


def cta(doc, copy: dict) -> tuple[int, dict, list, list]:
    ctas = [la for la in doc.layers if isinstance(la, cd.CtaLayer) and (la.text or "").strip()] if doc else []
    label = (copy or {}).get("cta") or ""
    texts = " ".join([la.text for la in ctas] + [label])
    score, issues, fixes = 0.0, [], []
    if ctas or label.strip():
        score += 60
    else:
        issues.append(_issue("cta", "high", "No call to action."))
    if jg.CTA_VERBS.search(texts):
        score += 25
    elif ctas or label:
        issues.append(_issue("cta", "low", "The call to action has no action verb."))
    zone = m.safe_zone(doc) if doc else (0, 0, 0, 0)
    if ctas and (not any(zone) or all(m.unsafe_overlap(la, zone) <= 0.05 for la in ctas)):
        score += 15
    elif not ctas and label.strip():
        score += 15
    if doc is not None and not ctas:
        fixes.append(fx.cta_fix(doc, zone, label or "Learn more"))
    return _clip(score), {"buttons": len(ctas), "label": label}, issues, fixes


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _memory_bits(memory) -> dict:
    if memory is None:
        return {"banned": [], "categories": [], "brand_name": ""}
    return {"banned": list(memory.banned_words or []), "categories": list(memory.regulated_categories or []),
            "brand_name": ""}


def _total(breakdown: dict, policy_result: dict) -> int:
    used = {k: v for k, v in breakdown.items() if v.get("score") is not None}
    wsum = sum(WEIGHTS[k] for k in used) or 1.0
    total = sum(WEIGHTS[k] * used[k]["score"] for k in used) / wsum
    if policy_result.get("blocked"):
        total = min(total, 20)
    elif any(i.get("severity") == "high" for i in policy_result.get("issues", [])):
        total = min(total, 59)
    return _clip(total)


def _doc_copy(doc) -> dict:
    layers = fx.headline_layers(doc)
    ctas = [la.text for la in doc.layers if isinstance(la, cd.CtaLayer)]
    return {"headline": layers[0].text if layers else "",
            "primary_text": " ".join(la.text for la in layers[1:]),
            "cta": ctas[0] if ctas else ""}


def score_doc(doc: cd.CreativeDoc, account_id: Optional[str], *, copy: Optional[dict] = None, memory=None,
              market: str = "", language: str = "en", router=None, brand_name: str = "") -> dict:
    if not isinstance(doc, cd.CreativeDoc):
        raise ValueError("only image creatives can be scored")
    copy = dict(copy or {}) or _doc_copy(doc)
    bits = _memory_bits(memory)
    base = m.render(doc, account_id, without_text=True)
    full = m.render(doc, account_id)

    breakdown, issues, fixes = {}, [], []

    def put(key, score, detail, iss, fxs=()):
        breakdown[key] = {"score": score, "weight": WEIGHTS[key], **detail}
        issues.extend(iss)
        fixes.extend(fxs)

    s, d, i = text_density(doc)
    put("text_density", s, d, i)
    put("contrast", *contrast(doc, base))
    put("legibility", *legibility(doc))
    put("safe_zone", *safe_zone(doc))
    put("brand_visibility", *brand_visibility(doc))
    targets = [m.box(la) for la in doc.layers if isinstance(la, (cd.CtaLayer, cd.ImageLayer, cd.LogoLayer))]
    put("attention", *attention(full, targets))

    j = jg.judge(copy.get("headline", ""), copy.get("primary_text", ""), copy.get("cta", ""),
                 language=language, brand_name=brand_name, router=router)
    put("hook", j["hook"] * 10, {"note": j.get("hook_note", "")},
        [] if j["hook"] >= 6 else [_issue("hook", "medium", j.get("hook_note") or "The opening line is weak.")])
    put("offer", j["offer"] * 10, {"note": j.get("offer_note", "")},
        [] if j["offer"] >= 6 else [_issue("offer", "medium", j.get("offer_note") or "The offer is unclear.")])
    put("cta", *cta(doc, copy))

    all_text = "\n".join([la.text for la in m.text_layers(doc)] + [copy.get("primary_text", "")])
    pr = pol.assess(all_text, banned_words=bits["banned"], disclaimers=pol.market_disclaimers(memory, market),
                    categories=bits["categories"], market=market, language=language)
    put("policy", pr["score"], {"blocked": pr["blocked"], "categories": pr["categories"]},
        [_issue("policy", x.get("severity", "medium"), x["message"], rule=x.get("id"), basis=x.get("basis"))
         for x in pr["issues"]])
    missing = [d["text"] for d in pr["disclaimers"] if not d["present"]]
    if missing:
        f = fx.disclaimer_fix(doc, m.safe_zone(doc), missing, base)
        if f:
            fixes.append(f)
    banned = next((x for x in pr["issues"] if x.get("fix") == "remove_banned"), None)
    if banned:
        f = fx.banned_fix(doc, banned.get("words") or [])
        if f:
            fixes.append(f)
    if breakdown["text_density"]["score"] < 100 or j["hook"] < 6:
        fixes.extend(fx.density_fixes(doc, j))

    seen, uniq = set(), []
    for f in fixes:
        if f["id"] not in seen:
            seen.add(f["id"])
            uniq.append(f)
    total = _total(breakdown, pr)
    return {"score": total, "grade": grade(total), "breakdown": breakdown, "issues": issues, "fixes": uniq,
            "judge": j.get("source"), "doc_id": doc.id, "version": doc.version, "market": pr["market"],
            "disclaimers": pr["disclaimers"], "scored_at": int(time.time())}


def score_copy(copy: dict, *, image: Optional[bytes] = None, memory=None, market: str = "", language: str = "en",
               router=None, brand_name: str = "") -> dict:
    """Score an ad card without a CreativeDoc: copy components, plus attention from the
    image when there is one. Fixes are copy patches ``{"copy": {...}}``."""
    copy = dict(copy or {})
    bits = _memory_bits(memory)
    breakdown, issues, fixes = {}, [], []
    j = jg.judge(copy.get("headline", ""), copy.get("primary_text", ""), copy.get("cta", ""),
                 language=language, brand_name=brand_name, router=router)
    breakdown["hook"] = {"score": j["hook"] * 10, "weight": WEIGHTS["hook"], "note": j.get("hook_note", "")}
    breakdown["offer"] = {"score": j["offer"] * 10, "weight": WEIGHTS["offer"], "note": j.get("offer_note", "")}
    if j["hook"] < 6:
        issues.append(_issue("hook", "medium", j.get("hook_note") or "The opening line is weak."))
    if j["offer"] < 6:
        issues.append(_issue("offer", "medium", j.get("offer_note") or "The offer is unclear."))
    s, d, i, _ = cta(None, copy)
    breakdown["cta"] = {"score": s, "weight": WEIGHTS["cta"], **d}
    issues += i
    if image:
        from PIL import Image

        try:
            img = Image.open(io.BytesIO(image)).convert("RGB")
            img.thumbnail((m.RENDER_MAX_W, m.RENDER_MAX_W * 2))
            s, d, i = attention(img, [])
            breakdown["attention"] = {"score": s, "weight": WEIGHTS["attention"], **d}
            issues += i
        except Exception:
            pass
    text = "\n".join([copy.get("headline", ""), copy.get("primary_text", ""), copy.get("description", "")])
    pr = pol.assess(text, banned_words=bits["banned"], disclaimers=pol.market_disclaimers(memory, market),
                    categories=bits["categories"], market=market, language=language)
    breakdown["policy"] = {"score": pr["score"], "weight": WEIGHTS["policy"], "blocked": pr["blocked"],
                           "categories": pr["categories"]}
    issues += [_issue("policy", x.get("severity", "medium"), x["message"], rule=x.get("id"), basis=x.get("basis"))
               for x in pr["issues"]]

    head, body = copy.get("headline", ""), copy.get("primary_text", "")
    short_h = j.get("shorter_headline") or (jg.shorten(head, 40) if len(head) > 40 else "")
    short_b = j.get("shorter_primary") or (jg.shorten(body, 125) if len(body) > 125 else "")
    if short_h and short_h != head or short_b and short_b != body:
        patch = {}
        if short_h and short_h != head:
            patch["headline"] = short_h
        if short_b and short_b != body:
            patch["primary_text"] = short_b
        fixes.append({"id": "copy:shorten", "kind": "shorten_copy", "label": "Use the shorter copy", "copy": patch})
    banned = next((x for x in pr["issues"] if x.get("fix") == "remove_banned"), None)
    if banned:
        fixes.append({"id": "copy:banned", "kind": "remove_banned", "label": "Remove the brand's banned words",
                      "copy": {k: pol.remove_words(copy.get(k, ""), banned.get("words") or [])
                               for k in ("headline", "primary_text", "description") if copy.get(k)}})
    missing = [d for d in pr["disclaimers"] if not d["present"]]
    if missing:
        from ..shield import rules

        fixes.append({"id": "copy:disclaimer", "kind": "add_disclaimer", "label": "Add the mandatory disclaimer",
                      "copy": {"primary_text": rules.apply_disclaimers(body, missing)}})
    total = _total(breakdown, pr)
    return {"score": total, "grade": grade(total), "breakdown": breakdown, "issues": issues, "fixes": fixes,
            "judge": j.get("source"), "market": pr["market"], "disclaimers": pr["disclaimers"],
            "scored_at": int(time.time())}


# --------------------------------------------------------------------------- #
# Cache of the last score per document (records API, tenant-scoped)
# --------------------------------------------------------------------------- #
def _store():
    from ..store import get_store

    return get_store()


def save_score(doc_id: str, account_id: Optional[str], result: dict) -> None:
    from ..store.records import norm_account

    keep = {k: result.get(k) for k in ("score", "grade", "breakdown", "issues", "fixes", "doc_id", "version",
                                       "judge", "market", "scored_at")}
    try:
        _store().put_record(SCORES, doc_id, keep, norm_account(account_id))
    except Exception:
        pass


def cached_score(doc_id: str, account_id: Optional[str]) -> Optional[dict]:
    from ..store.records import norm_account

    try:
        return _store().get_record(SCORES, doc_id, norm_account(account_id))
    except Exception:
        return None
