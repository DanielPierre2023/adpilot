"""The schema as the model providers accept it (adpilot/agent/wire.py).

Pydantic's ``model_json_schema()`` carries keywords the providers' structured output
rejects outright with a 400 (the model's own list: ``oneOf``, ``discriminator``, string
and numeric constraints, ``pattern``, ``maxItems``, any ``additionalProperties`` but
``false``), and a rejected schema used to cost the Agent its answer. ``wire_schema``
turns a pydantic schema into the accepted subset: unions become ``anyOf``, constraints
move into the description, every object closes with ``additionalProperties: false``,
and an object with arbitrary keys (a ``dict`` field) is sent as an array of key/value
pairs; ``unpair`` turns such arrays back into dicts before pydantic validates the reply
against the original model, so every constraint is still enforced in our code."""
from __future__ import annotations

import copy
from typing import Any

# keywords the providers reject; the constraint is appended to the description instead
_CONSTRAINTS = ("minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
                "multipleOf", "pattern", "maxItems", "minItems")
_DROP = ("discriminator",)
_FORMATS = {"date-time", "time", "date", "duration", "email", "hostname", "uri", "ipv4", "ipv6", "uuid"}
PAIRS: dict = {
    "type": "array",
    "items": {"type": "object", "properties": {"key": {"type": "string"}, "value": {"type": "string"}},
              "required": ["key", "value"], "additionalProperties": False},
}
PAIRS_NOTE = "key/value pairs; a value that is not text is written as JSON"


def _is_free_object(s: dict) -> bool:
    """An object schema with no fixed properties: pydantic's rendering of a ``dict``."""
    return s.get("type") == "object" and not s.get("properties") and not isinstance(s.get("additionalProperties"), dict)


def wire_schema(schema: dict) -> dict:
    """The provider-safe copy of ``schema``; the original is left as it is."""
    return _wire(copy.deepcopy(schema))


def _wire(s: Any) -> Any:
    if isinstance(s, list):
        return [_wire(x) for x in s]
    if not isinstance(s, dict):
        return s
    if _is_free_object(s):
        out = copy.deepcopy(PAIRS)
        desc = (s.get("description") or "").strip()
        out["description"] = (desc + " — " if desc else "") + PAIRS_NOTE
        if "title" in s:
            out["title"] = s["title"]
        return out
    notes = []
    out: dict = {}
    for k, v in s.items():
        if k in _DROP:
            continue
        if k in _CONSTRAINTS:
            if k == "minItems" and v in (0, 1):
                out[k] = v
            else:
                notes.append(f"{k}: {v}")
            continue
        if k == "oneOf":
            out["anyOf"] = _wire(v)
            continue
        if k == "format" and v not in _FORMATS:
            notes.append(f"format: {v}")
            continue
        if k in ("properties", "$defs", "definitions", "patternProperties"):
            out[k] = {name: _wire(sub) for name, sub in v.items()}
            continue
        if k in ("items", "anyOf", "allOf", "prefixItems", "additionalProperties", "not"):
            out[k] = _wire(v)
            continue
        out[k] = v
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
    if notes:
        desc = (out.get("description") or "").strip()
        out["description"] = (desc + " " if desc else "") + "(" + ", ".join(notes) + ")"
    return out


def unpair(data: Any, schema: dict) -> Any:
    """``data`` as the original ``schema`` expects it: key/value arrays sent for free
    objects become dicts again (a value that parses as JSON keeps its parsed form)."""
    return _unpair(data, schema, schema.get("$defs") or schema.get("definitions") or {})


def _resolve(s: dict, defs: dict) -> dict:
    ref = s.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/"):
        name = ref.rsplit("/", 1)[-1]
        return defs.get(name) or {}
    return s


def _fits(branch: dict, data: Any, defs: dict) -> bool:
    b = _resolve(branch, defs)
    t = b.get("type")
    if isinstance(data, dict):
        if t not in (None, "object"):
            return False
        for name, sub in (b.get("properties") or {}).items():
            if "const" in sub and name in data and data[name] != sub["const"]:
                return False
        return True
    if isinstance(data, list):
        return t in (None, "array")
    if data is None:
        return t in (None, "null")
    return t not in ("object", "array", "null")


def _unpair(data: Any, s: dict, defs: dict) -> Any:
    s = _resolve(s, defs)
    union = s.get("oneOf") or s.get("anyOf")
    if union and isinstance(union, list):
        for branch in union:
            if _fits(branch, data, defs):
                return _unpair(data, branch, defs)
        return data
    if _is_free_object(s):
        if isinstance(data, list) and all(isinstance(p, dict) and "key" in p for p in data):
            out = {}
            for p in data:
                out[str(p.get("key"))] = _loose(p.get("value"))
            return out
        return data
    if isinstance(data, dict) and s.get("properties"):
        return {k: (_unpair(v, s["properties"][k], defs) if k in s["properties"] else v) for k, v in data.items()}
    if isinstance(data, list) and isinstance(s.get("items"), dict):
        return [_unpair(x, s["items"], defs) for x in data]
    return data


def _loose(v: Any) -> Any:
    """A pair value: JSON text becomes the value it encodes, anything else stays text."""
    if isinstance(v, str):
        t = v.strip()
        if t[:1] in "[{" or t in ("true", "false", "null") or (t[:1].isdigit() or t[:1] == "-") and len(t) < 40:
            try:
                import json

                return json.loads(t)
            except Exception:
                return v
    return v


__all__ = ["wire_schema", "unpair", "PAIRS"]
