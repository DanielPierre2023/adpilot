"""Convex HTTP encodes whole numbers as doubles even in nested documents."""

import pytest
from pydantic import ValidationError

from adpilot.api.tool_control import Update
from adpilot.intelligence import design
from adpilot.store.convex_store import ConvexStore


def test_convex_read_preserves_strict_integer_fields(monkeypatch):
    doc = {
        "seq": 2.0,
        "tokens": {"margin_percent": 7.0},
        "policy": {
            "brands": ["qa"],
            "roles": ["owner"],
            "tools": ["create_campaign_kit"],
            "data_classes": ["brand"],
            "daily_units": 4.0,
            "max_units": 3.0,
            "separate_reviewer": False,
        },
        "items": [{"width": 390.0, "title": True}],
        "expires": 2.125,
    }
    store = object.__new__(ConvexStore)
    monkeypatch.setattr(store, "get_record", lambda *args: doc)
    monkeypatch.setattr(design, "get_store", lambda: store)
    result = store.control_read("a", "policy")
    model = Update(expected_version=result["seq"], policy=result["policy"])
    assert model.expected_version == 2 and model.policy.daily_units == 4
    assert type(result["items"][0]["width"]) is int
    assert result["items"][0]["title"] is True
    assert result["expires"] == 2.125
    assert type(doc["seq"]) is float
    assert design.active("a", "qa")["tokens"]["margin_percent"] == 7


@pytest.mark.parametrize("invalid", [True, "7", 7.25, 2.0**53])
def test_invalid_design_numbers_still_rejected(invalid, monkeypatch):
    store = object.__new__(ConvexStore)
    monkeypatch.setattr(
        store, "get_record", lambda *args: {"tokens": {"margin_percent": invalid}}
    )
    monkeypatch.setattr(design, "get_store", lambda: store)
    with pytest.raises(ValidationError):
        design.active("a", "qa")
