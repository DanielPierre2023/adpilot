# Plan: the Agent's daily card (phase 4)

Spec: `docs/superpowers/specs/2026-12-22-agent-daily-card-design.md`. TDD, one commit per task.

### Task 1: Entitlement flag and margin row
- [x] `agent_daily` in PLAN_FEATURES/FEATURE_KEYS (Business+), label, pricing row ×5, Stripe text, kb fact.
- [x] `costs.DAILY_CAPS` + `daily_usd()`; margin test for a Business account at the refresh limit.

### Task 2: `adpilot/agent/daily.py`
- [x] `signals()` priority and cap; `today()` cached per brand per day; note on Business+ only, fast model, failure keeps the steps; `mark()`, `dismiss()`, refresh limit.
- [x] `tests/test_agent_daily.py`.

### Task 3: Routes
- [x] `GET /agent/daily`, `POST /agent/daily`; error code `agent_daily_limit` ×5; cross-tenant entry; route tests.

### Task 4: Dashboard card
- [x] `49-agent.js`: the card under the brand card, steps with Open/Ask/Done, note, refresh, dismiss; strings ×5; hints; CSS.
- [x] `tests/e2e/test_agent_panel.py::test_dashboard_daily_card`.

### Task 5: Help, docs, architecture, ship
- [x] Help article step ×5, docs paragraph ×5, ARCHITECTURE §14, labels sync, full suite, e2e, lints, CLAUDE.md count, push, merge, live check.
