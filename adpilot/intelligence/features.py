"""One tenant rollout switch and independent service switches."""

import os

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict


def enabled(aid, name):
    targets = {
        v.strip() for v in os.getenv("ADPILOT_INTELLIGENCE", "").split(",") if v.strip()
    }
    tools = {
        v.strip()
        for v in os.getenv(
            "ADPILOT_INTELLIGENCE_TOOLS", "docs,design,skills,assistant"
        ).split(",")
    }
    return name in tools and ("*" in targets or (aid or "default") in targets)


def require(aid, name):
    if not enabled(aid, name):
        raise HTTPException(404, "service disabled")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
