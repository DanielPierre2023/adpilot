"""One-click auto-fixes as CreativeDoc patches.

A fix is ``{"id", "kind", "label", "layer", "ops"}``; ``ops`` is a list of

* ``{"op": "set", "layer": <id>, "fields": {...}}`` — change fields of one layer
  (``id`` and ``type`` cannot change);
* ``{"op": "add", "layer": {...}}`` — add a layer (a unique id is required).

``apply_patch(doc_dict, ops)`` returns the patched document dict; the result is
validated by ``creative_doc.parse_doc`` so a patch can never produce an invalid
document. The routes save it as a new version through ``creative_doc.save_doc``.
"""
from __future__ import annotations

import copy
from typing import Iterable, Optional

from .. import creative_doc as cd
from . import metrics as m
from .judge import shorten
from .policy import remove_words

SCRIM = "#000000a6"            # 65% black: white text on it passes AA over any photo
MIN_READ_PX = 14.0             # display px a fix raises small text to
_PROTECTED = {"id", "type"}


class PatchError(ValueError):
    pass


def apply_patch(doc: dict, ops: Iterable[dict]) -> dict:
    data = copy.deepcopy(dict(doc or {}))
    layers = data.setdefault("layers", [])
    for op in ops or ():
        kind = (op or {}).get("op")
        if kind == "set":
            lid = op.get("layer")
            target = next((la for la in layers if la.get("id") == lid), None)
            if target is None:
                raise PatchError(f"unknown layer {lid!r}")
            fields = dict(op.get("fields") or {})
            if _PROTECTED & set(fields):
                raise PatchError("a patch cannot change a layer's id or type")
            target.update(fields)
        elif kind == "add":
            layer = dict(op.get("layer") or {})
            if any(la.get("id") == layer.get("id") for la in layers):
                raise PatchError(f"layer {layer.get('id')!r} already exists")
            layers.append(layer)
        else:
            raise PatchError(f"unknown op {kind!r}")
    return cd.parse_doc(data).model_dump(mode="json")


def _uid(doc: cd.CreativeDoc, base: str) -> str:
    ids = {la.id for la in doc.layers}
    lid, n = base[:60], 2
    while lid in ids:
        lid, n = f"{base[:56]}-{n}", n + 1
    return lid


def _safe_rect(zone) -> tuple[float, float, float, float]:
    t, r, b, left = zone
    return left, t, max(0.05, 1 - left - r), max(0.05, 1 - t - b)


# --------------------------------------------------------------------------- #
# Individual fixes
# --------------------------------------------------------------------------- #
def contrast_fix(doc: cd.CreativeDoc, layer, base_img, ratio: float, need: float) -> Optional[dict]:
    if isinstance(layer, cd.CtaLayer):
        bg = layer.background[:7]
        color = max(("#ffffff", "#111111"), key=lambda c: m.contrast_hex(c, bg))
        if m.contrast_hex(color, bg) >= need:
            fields = {"color": color, "background": bg, "opacity": 1.0}
        else:
            fields = {"color": "#ffffff", "background": "#111111", "opacity": 1.0}
        return {"id": f"contrast:{layer.id}", "kind": "raise_contrast", "layer": layer.id,
                "label": f"Raise button contrast to {need:g}:1",
                "ops": [{"op": "set", "layer": layer.id, "fields": fields}]}
    color, best = m.best_text_color(m.region(base_img, m.box(layer)))
    if best >= need:
        return {"id": f"contrast:{layer.id}", "kind": "raise_contrast", "layer": layer.id,
                "label": f"Change text colour to {color} ({best:g}:1)",
                "ops": [{"op": "set", "layer": layer.id, "fields": {"color": color}}]}
    pad = 0.015
    scrim = {"type": "shape", "id": _uid(doc, f"scrim-{layer.id}"), "shape": "rect", "fill": SCRIM,
             "radius": 0.08, "z": max(-1000, layer.z - 1),
             "x": max(0.0, layer.x - pad), "y": max(0.0, layer.y - pad),
             "w": min(1.0 - max(0.0, layer.x - pad), layer.w + 2 * pad),
             "h": min(1.0 - max(0.0, layer.y - pad), layer.h + 2 * pad)}
    return {"id": f"contrast:{layer.id}", "kind": "raise_contrast", "layer": layer.id,
            "label": "Add a dark backing panel behind the text",
            "ops": [{"op": "add", "layer": scrim},
                    {"op": "set", "layer": layer.id, "fields": {"color": "#ffffff"}}]}


def safe_zone_fix(doc: cd.CreativeDoc, layer, zone) -> dict:
    sx, sy, sw, sh = _safe_rect(zone)
    w, h = min(layer.w, sw), min(layer.h, sh)
    x = min(max(layer.x, sx), sx + sw - w)
    y = min(max(layer.y, sy), sy + sh - h)
    fields = {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}
    shrink = min(w / max(layer.w, 1e-9), h / max(layer.h, 1e-9))
    if shrink < 0.999 and hasattr(layer, "font_size"):
        fields["font_size"] = round(max(4.0, layer.font_size * shrink), 1)
    return {"id": f"safe_zone:{layer.id}", "kind": "move_to_safe_zone", "layer": layer.id,
            "label": "Move out of the area the app's UI covers",
            "ops": [{"op": "set", "layer": layer.id, "fields": fields}]}


def text_size_fix(doc: cd.CreativeDoc, layer) -> dict:
    size = round(MIN_READ_PX * doc.width / m.DISPLAY_WIDTH, 1)
    return {"id": f"size:{layer.id}", "kind": "enlarge_text", "layer": layer.id,
            "label": f"Enlarge to {MIN_READ_PX:g}px on a phone",
            "ops": [{"op": "set", "layer": layer.id, "fields": {"font_size": size}}]}


def shorten_fix(layer, text: str, reason: str = "") -> Optional[dict]:
    text = (text or "").strip()
    if not text or text == layer.text.strip():
        return None
    return {"id": f"shorten:{layer.id}", "kind": "shorten_copy", "layer": layer.id,
            "label": "Shorten the copy" + (f" ({reason})" if reason else ""), "preview": text,
            "ops": [{"op": "set", "layer": layer.id, "fields": {"text": text[:1000]}}]}


def cta_fix(doc: cd.CreativeDoc, zone, label: str) -> dict:
    sx, sy, sw, sh = _safe_rect(zone)
    w, h = min(0.5, sw * 0.8), 0.07
    layer = {"type": "cta", "id": _uid(doc, "cta"), "text": (label or "Learn more")[:80],
             "x": round(sx + (sw - w) / 2, 4), "y": round(sy + sh - h - 0.04, 4), "w": round(w, 4), "h": h,
             "z": max([la.z for la in doc.layers] + [0]) + 1, "font_weight": 700, "align": "center",
             "font_size": round(16.0 * doc.width / m.DISPLAY_WIDTH, 1), "color": "#ffffff",
             "background": "#111111"}
    return {"id": "cta:add", "kind": "add_cta", "layer": layer["id"], "label": "Add a call-to-action button",
            "ops": [{"op": "add", "layer": layer}]}


def disclaimer_fix(doc: cd.CreativeDoc, zone, texts: list[str], base_img) -> Optional[dict]:
    text = " ".join(t.strip() for t in texts if t and t.strip())[:1000]
    if not text:
        return None
    sx, sy, sw, sh = _safe_rect(zone)
    h = 0.06
    box = (sx + 0.03, sy + sh - h - 0.01, sw - 0.06, h)
    color = m.best_text_color(m.region(base_img, box))[0] if base_img is not None else "#111111"
    layer = {"type": "text", "id": _uid(doc, "disclaimer"), "text": text,
             "x": round(box[0], 4), "y": round(box[1], 4), "w": round(box[2], 4), "h": h,
             "z": max([la.z for la in doc.layers] + [0]) + 1, "align": "center", "font_weight": 400,
             "font_size": round(11.5 * doc.width / m.DISPLAY_WIDTH, 1), "color": color}
    return {"id": "disclaimer:add", "kind": "add_disclaimer", "layer": layer["id"],
            "label": "Add the mandatory disclaimer", "preview": text, "ops": [{"op": "add", "layer": layer}]}


def banned_fix(doc: cd.CreativeDoc, words: list[str]) -> Optional[dict]:
    ops = []
    for la in m.text_layers(doc):
        new = remove_words(la.text, words)
        if new != la.text:
            ops.append({"op": "set", "layer": la.id, "fields": {"text": new or " "}})
    if not ops:
        return None
    return {"id": "banned:remove", "kind": "remove_banned", "layer": None,
            "label": "Remove the brand's banned words", "ops": ops}


def headline_layers(doc: cd.CreativeDoc) -> list:
    """Text layers, largest type first (the first is treated as the headline)."""
    return sorted([la for la in m.text_layers(doc) if isinstance(la, cd.TextLayer)],
                  key=lambda la: (-la.font_size, la.y))


def density_fixes(doc: cd.CreativeDoc, judge_reply: dict) -> list[dict]:
    """Shorten copy when text covers too much of the canvas: the headline layer takes
    the judge's shorter headline (or is cut), the longest other layer is cut."""
    out = []
    layers = headline_layers(doc)
    if not layers:
        return out
    head = layers[0]
    short = (judge_reply or {}).get("shorter_headline") or shorten(head.text, max(20, int(len(head.text) * 0.6)))
    f = shorten_fix(head, short, "too much text")
    if f:
        out.append(f)
    rest = sorted(layers[1:], key=lambda la: -len(la.text))
    if rest and len(rest[0].text) > 60:
        body = rest[0]
        short = (judge_reply or {}).get("shorter_primary") or shorten(body.text, max(40, int(len(body.text) * 0.6)))
        f = shorten_fix(body, short, "too much text")
        if f:
            out.append(f)
    return out
