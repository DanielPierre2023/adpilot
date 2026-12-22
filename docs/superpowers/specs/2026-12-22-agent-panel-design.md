# Agent side panel — design decisions (brainstorm of 22 Dec 2026)

Decisions taken with the owner, in order. The implementation plan argues from this file.

## What it is

A conversational front door over the engines AdPilot already has (the specialist
council, Radar, Markets, Brand memory, Score, Remix, Campaign OS, Calendar and
publishing). It is **not** a new chatbot: every reply is a typed card with a real
result and action buttons; the skill list is closed; the model never executes free
tools.

## Where it lives

A **global side panel** of the studio shell, open from every view.

- ≥ 1280 px: a fixed right column (≈ 380 px, on the 44 px grid); the view narrows,
  nothing is covered; width can be dragged and is remembered.
- 901–1279 px: an overlay drawer with a scrim.
- ≤ 900 px: a full-screen bottom sheet, composer anchored at the bottom.
- Opened from a button in the top bar's right group and a keyboard shortcut; Escape
  closes it; open/closed state is remembered per browser.
- Machine design system: panel header on the rail slate, Space Mono labels, Hanken
  Grotesk body, teal accent only on a card's primary action.

## Context the panel knows without being asked

Active view, chosen brand, selected object (creative, plan slot, calendar post,
DM flow). Shown as chips above the composer; a chip can be removed. The shell emits
`view:changed` and `selection:changed` so extensions learn these (today it emits only
`creative:updated`, `brand:changed`, `adset:generated`, `locale:changed`,
`theme:changed`, `calendar:goto`). Only ids and context names travel to the backend,
never DOM content.

Suggestions when a conversation is empty, per view: Dashboard (what to do today),
Studio with a creative selected (score and fix, 10 angles, resize), Video (alternative
hooks, script per concept, translate per market), Calendar (fill the empty week, best
time per network), Radar (what competitor X launched, recreate for us), Clients
(summary for the client, approval mail), Engagement (why the rate fell, a
comment-to-DM flow for post Y). Suggestions are deterministic and free.

## Skills (closed list) and the engine behind each

| Skill (tenant-facing) | Engine | Phase |
| --- | --- | --- |
| Market research | site intel + Workspace worksheets + Markets, LLM synthesis | 2 |
| Competitor analysis | Radar last scan / scan | 2 |
| Audience | audience-hypotheses, persona-review, Brand memory | 2 |
| Ad copy | copy generation with council copy + linguist | 2 |
| Image variator | Remix static + Score variant | 3 |
| Recreate an ad | Remix clone / restyle with the Compliance gate | 3 |
| Instagram & TikTok analysis | Scorecard + insights | 2 (read) |
| Virality analysis | council social + virality rules + Score | 2 |
| Creative brief | Campaign OS intent + slot brief | 3 |

Composer: `/` opens the skill menu, `@` mentions brand, product, creative or market.
Files dropped into the chat become brand assets. Conversations are per brand and per
account, stored tenant-scoped, listable and deletable.

What is **not** copied from Zeely: a model picker with vendor names (we show quality
tiers "Standard" / "Maxim"), a Slack banner, a canned "Got it" reply. When the Agent
cannot do something it says what is missing and offers the fix button.

## Metering (owner decisions)

- Unit: the **exchange** = one user message + one reply. Opening the panel, context
  chips, suggestions and cards that only read existing data cost nothing. A failed
  model call is not counted.
- **Standard**: 1 credit per 5 exchanges. The credit is taken at the first exchange of
  a block; the panel shows "exchange n of 5 on the current credit"; an unfinished
  block stays valid until the end of the billing period.
- **Maxim**: 1 credit per exchange; Business and up; only on explicit request.
- **House credits for the Agent, triple ladder per plan, per billing period, not
  carried over, used before paid credits**: Free 3, Creator 3, Business 9, Agency 27,
  Agency Pro 81 (Enterprise 81, Owner unlimited). Free has only these (15 Standard
  exchanges a month) and no paid actions. Prorated on a mid-period plan change like
  the other allowances. Maxim draws from the same allowance.
- Card actions (variants, recreate, video, publish) keep their existing weights; the
  chat adds nothing on top; the card shows the estimate before the action runs.
- Own API keys: 0 credits, counted under BYO usage as today. Teams draw from the
  account pool, not per seat. The proactive daily card (phase 4) is a house cost,
  Business and up.
- Margin rule (owner, Dec 2026): weight ≥ 2 × worst-case house cost at 0.114 EUR per
  credit. For chat the worst case is defined by hard caps: the static prefix
  (council, memory, skill instructions) is always sent as a cached prefix; dynamic
  context (history summary + context + message) ≤ 3,000 tokens; reply ≤ 500 tokens
  (Standard) / 700 (Maxim); intent routing on the fast model. With Sonnet 5.5 list
  prices this gives ≈ 0.010 EUR per Standard exchange (5 per credit → 0.10 EUR ≤
  0.114 after 2×) and ≈ 0.023 EUR per Maxim exchange. The Standard chain may not fall
  back to a dearer model; `tests/test_margins.py` gets chat rows.
- Billing view: a "Conversations" row (exchanges, credits, house credits remaining,
  marked separately). Pricing page and Help state the 3/9/27/81 ladder and that
  actions cost no more than using the views directly.

## Delivery phases

1. Shell: new events, the panel container with three widths, button and shortcut,
   remembered state, Chromium check on every view. No LLM.
2. Conversational MVP: read-and-draft skills (market, competitors, audience, copy,
   analysis, virality), suggestions per view, text/list/draft cards, metering, Help
   article ×5, docs ×5.
3. Actions: variator, recreate, brief, and planning/publishing through the existing
   governed planner with reviewer; credit estimates in cards.
4. Proactive: the daily "today I would do this" card on the Dashboard from Scorecard
   and Radar, tied to the first-run guide.

This spec covers phases 1 to 3. Phase 4 gets its own spec and plan.
