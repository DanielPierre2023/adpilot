"""The Agent's schemas reach the providers in the subset they accept (adpilot/agent/wire.py):
no union as oneOf, no discriminator, no string or numeric constraint, every object closed,
free dicts as key/value pairs; the reply is turned back and validated against the original
pydantic model, so the constraints still hold."""
from __future__ import annotations

from adpilot.agent import cards, daily, wire
from adpilot.agent import engine
from tests.test_agent_engine import FakeRouter

UNSUPPORTED = {"oneOf", "discriminator", "minLength", "maxLength", "minimum", "maximum", "pattern", "maxItems",
               "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "not"}


def _walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield path + "/" + k, k, v
            yield from _walk(v, path + "/" + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _walk(v, f"{path}[{i}]")


def _check(schema):
    bad = [p for p, k, v in _walk(schema) if k in UNSUPPORTED and not p.endswith("/properties/" + k)]
    assert not bad, bad
    for p, k, v in _walk(schema):
        if k == "type" and v == "object":
            parent = p.rsplit("/", 1)[0]
            obj = _get(schema, parent)
            assert obj.get("additionalProperties") is False, parent
        if k == "minItems":
            assert v in (0, 1), p
        if k == "format":
            assert v in wire._FORMATS, p


def _get(schema, path):
    cur = schema
    for part in path.strip("/").split("/"):
        if not part:
            continue
        if "[" in part:
            name, idx = part[:-1].split("[")
            cur = cur[name][int(idx)] if name else cur[int(idx)]
        else:
            cur = cur[part]
    return cur


def test_the_cards_and_note_schemas_fit_the_providers():
    for original in (cards.CARDS_SCHEMA, daily.Note.model_json_schema()):
        sent = wire.wire_schema(original)
        _check(sent)
        assert sent is not original and "oneOf" not in str(sent)
    sent = wire.wire_schema(cards.CARDS_SCHEMA)
    union = sent["properties"]["cards"]["items"]
    assert "anyOf" in union and "discriminator" not in union
    args = sent["$defs"]["ActionCard"]["properties"]["args"]
    assert args["type"] == "array" and args["items"]["required"] == ["key", "value"]
    title = sent["$defs"]["DraftCard"]["properties"]["title"]
    assert "maxLength: 200" in title["description"] and "maxLength" not in title
    # the original is untouched: pydantic still validates every constraint
    assert "maxLength" in cards.CARDS_SCHEMA["$defs"]["DraftCard"]["properties"]["title"]


def test_pairs_come_back_as_dicts_and_the_original_model_validates():
    reply = {"cards": [
        {"type": "text", "text": "Two angles."},
        {"type": "action", "title": "Remix the hero", "action": "remix_static",
         "args": [{"key": "image_id", "value": "img_12345678"}, {"key": "prompt", "value": "warmer light"},
                  {"key": "aspect", "value": "4:5"}]},
        {"type": "action", "title": "Plan", "action": "plan_preview",
         "args": [{"key": "steps", "value": '[{"intent": "find", "arguments": {"q": "coffee"}}]'}]},
    ]}
    back = wire.unpair(reply, cards.CARDS_SCHEMA)
    assert back["cards"][1]["args"] == {"image_id": "img_12345678", "prompt": "warmer light", "aspect": "4:5"}
    assert back["cards"][2]["args"] == {"steps": [{"intent": "find", "arguments": {"q": "coffee"}}]}
    ans = cards.Answer.model_validate(back)
    assert ans.cards[1].args["aspect"] == "4:5"
    # a dict sent as a dict (a provider without structured output) is left alone
    plain = {"cards": [{"type": "action", "title": "x", "action": "score_variant", "args": {"headline": "h"}}]}
    assert wire.unpair(plain, cards.CARDS_SCHEMA) == plain


def test_ask_sends_the_wire_schema_and_validates_the_original():
    r = FakeRouter([{"cards": [{"type": "action", "title": "Remix", "action": "remix_static",
                                "args": [{"key": "image_id", "value": "img_12345678"}, {"key": "prompt", "value": "go"}]}]}])
    got = engine.ask(r, "sys", "user", cards.Answer, max_tokens=400, schema=cards.CARDS_SCHEMA)
    assert got is not None and got.cards[0].args["prompt"] == "go"
    sent = r.calls[0]["schema"]
    assert "oneOf" not in str(sent) and sent["$defs"]["ActionCard"]["properties"]["args"]["type"] == "array"
    # a reply that breaks a constraint of the original model is still refused
    r = FakeRouter([{"cards": [{"type": "draft", "title": "", "body": "b", "copy_key": "cta"}]}])
    assert engine.ask(r, "sys", "user", cards.Answer, max_tokens=400, schema=cards.CARDS_SCHEMA) is None
