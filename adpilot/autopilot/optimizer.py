"""Budget optimiser: campaigns + metrics -> recommended actions.

Transparent, rules-based decisions you can audit line by line:

* **pause** a campaign that has spent past a floor with no conversions and a
  poor CTR (it's burning money);
* **scale** the best performer's budget up (capped by the spend guard);
* **trim** clear underperformers;
* otherwise **keep**.

Pure function — no I/O — so it is trivially testable and safe to run in dry-run.
The orchestrator decides whether to *apply* the actions.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..models import Campaign
from ..platforms.base import SpendGuard


@dataclass
class Action:
    campaign_id: str
    action: str          # "pause" | "scale" | "trim" | "keep"
    new_daily_budget: float
    reason: str


def _score(c: Campaign) -> float:
    """Higher is better. Prefer ROAS; fall back to conversions-per-spend, then CTR."""
    m = c.metrics
    if m.revenue > 0 and m.spend > 0:
        return m.roas
    if m.conversions > 0 and m.spend > 0:
        return m.conversions / m.spend
    return m.ctr


def optimize(
    campaigns: list[Campaign],
    guard: SpendGuard,
    *,
    min_spend_to_judge: float = 20.0,
    min_ctr: float = 0.005,
    scale_step: float = 0.25,
    trim_step: float = 0.30,
) -> list[Action]:
    actions: list[Action] = []
    judged = [c for c in campaigns if c.metrics.spend >= min_spend_to_judge]
    if not judged:
        return [Action(c.id, "keep", c.daily_budget, "not enough spend to judge yet") for c in campaigns]

    best = max(judged, key=_score)
    scores = {c.id: _score(c) for c in judged}
    avg = sum(scores.values()) / len(scores)

    for c in campaigns:
        m = c.metrics
        if c.metrics.spend < min_spend_to_judge:
            actions.append(Action(c.id, "keep", c.daily_budget, "still gathering data"))
            continue
        # kill obvious money-burners
        if m.spend >= min_spend_to_judge and m.conversions == 0 and m.ctr < min_ctr:
            actions.append(Action(c.id, "pause", 0.0,
                                  f"spent {m.spend:.0f} with 0 conversions and CTR {m.ctr:.2%}"))
            continue
        # scale the winner
        if c.id == best.id and scores[c.id] >= avg:
            new_budget = min(round(c.daily_budget * (1 + scale_step), 2), guard.max_daily_budget)
            verb = "scale" if new_budget > c.daily_budget else "keep"
            actions.append(Action(c.id, verb, new_budget,
                                  f"top performer (score {scores[c.id]:.2f} vs avg {avg:.2f})"))
            continue
        # trim clear laggards
        if scores[c.id] < avg * 0.5:
            actions.append(Action(c.id, "trim", round(c.daily_budget * (1 - trim_step), 2),
                                  f"below half of average (score {scores[c.id]:.2f} vs avg {avg:.2f})"))
            continue
        actions.append(Action(c.id, "keep", c.daily_budget, "performing around average"))
    return actions
