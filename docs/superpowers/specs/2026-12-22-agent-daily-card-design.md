# The Agent, phase 4: the daily card on the Dashboard

Decided with the owner on 2026-12-22 (continues `2026-12-22-agent-panel-design.md`,
phase 4: "the daily 'today I would do this' card on the Dashboard from Scorecard and
Radar, tied to the first-run guide").

## What it is

A full-width band on the Dashboard, under the brand and campaigns cards, headed "Today the Agent would…". It
lists at most three steps side by side (stacked on a phone) for the selected brand, each with an "Open" button (the view
that does it) and an "Ask" button (opens the panel with the question prefilled and the
matching skill chosen), a tick to mark it done, and a date line. On Business and up the
card also carries a two-sentence note from the council: why these steps today, in the
brand's language.

## Where the steps come from (deterministic, no network call)

Read from cached data only, in this priority, capped at three:

1. **First-run guide**: no logo or no colours → brand kit; no campaign yet → studio;
   no connected network → settings. (Same conditions as the Dashboard's four-step strip.)
2. **Radar**: never scanned → scan the competitors; last scan older than 14 days → rescan.
3. **Calendar**: nothing scheduled in the next seven days → plan the week.
4. **Scorecard**: the weakest scored network under its benchmark average → read the
   analysis; cadence under the network's floor → post more often.
5. **Credits**: under a tenth of the plan's monthly credits left (paid plans) → billing.

Nothing to do → the card says so and offers the Agent.

## Cost and plan

- Steps are free on every plan. The note is written by the fast model (≤ 1,200 prompt
  tokens, ≤ 160 out), once per brand per day, cached in the store; it is a house cost
  on **Business and up** (`PLAN_FEATURES["agent_daily"]`). Free and Creator see the
  steps and a one-line mention that Business adds the note.
- "Refresh" (editors, plans with the note) rebuilds the card at most three times a day
  per brand; the limit answers 429 `agent_daily_limit`.
- Margin: a Business account with every brand refreshed to the limit every day stays
  under 2 % of the plan's monthly price (`tests/test_margins.py`).
- No new browser storage: done ticks and the dismissal live in the day's record.

## Routes

- `GET /agent/daily?brand=` (viewer): the day's record (built on first read).
- `POST /agent/daily {brand, op: refresh|done|undo|dismiss, step?}` (editor).
Both go through `brand_or_404` (client-restricted members), the Agent switch and the
agent rate limit.
