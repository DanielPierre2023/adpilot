"""One tenant rollout switch and independent service switches."""

import os

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict


DEFAULT_TOOLS = "docs,design,skills,assistant,agent"


def tool_on(name):
    """The service switch alone: ``name`` is in ADPILOT_INTELLIGENCE_TOOLS (the Agent is
    on for every tenant unless an operator removes it from the list)."""
    tools = {v.strip() for v in os.getenv("ADPILOT_INTELLIGENCE_TOOLS", DEFAULT_TOOLS).split(",")}
    return name in tools


def enabled(aid, name):
    targets = {
        v.strip() for v in os.getenv("ADPILOT_INTELLIGENCE", "").split(",") if v.strip()
    }
    return tool_on(name) and ("*" in targets or (aid or "default") in targets)


def require(aid, name):
    if not enabled(aid, name):
        raise HTTPException(404, "service disabled")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
