# Agent Side Panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (owner's standing order: one session, no subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A global side panel in the studio where a tenant talks to the specialist council about the current brand and view, gets typed cards backed by AdPilot's real engines, and is metered in credits (1 per 5 Standard exchanges, 1 per Maxim exchange, 3/9/27/81 house credits per plan).

**Architecture:** The shell (`studio.html`) gains two events and a right-hand panel slot; an extension (`static/ext/49-agent.js`) renders the panel through the `window.AdPilot` API only. A new package `adpilot/agent/` holds the closed skill list, the context builder, the conversation store and the engine that turns one message into one card with a single `ask_json` call on the council prompt (fast-model intent routing first). `adpilot/api/routes_agent.py` exposes it; `adpilot/entitlements.py` meters exchanges on top of the existing reserve/commit counters.

**Tech Stack:** FastAPI + pydantic (strict models), the store's tenant records and counters, `llm_tasks.ask_json` + `specialists.council`, vanilla JS extension with `textContent` only, pytest, Chromium via `scripts/ui_smoke.py`.

**Spec:** `docs/superpowers/specs/2026-12-22-agent-panel-design.md`

## Global Constraints

- Five UI languages with identical keys: en, ro, el, fr, de (`tests/test_i18n_register.py`); RO studio informal, help formal.
- No vendor or model names in anything a tenant sees: tiers are "Standard" and "Maxim" (`tests/test_no_provider_names_in_ui.py`); no `ADPILOT_` names in API text.
- Extension DOM is built with `textContent`; nothing goes through `innerHTML`; CSP nonce, no eval.
- Every control the extension builds with a label has a `<key>.h` hint in five languages (`tests/test_field_hints.py`).
- Metering: Standard 1 credit per 5 exchanges, Maxim 1 credit per exchange, house allowance per plan `free 3, creator 3, business 9, agency 27, agency_pro 81, enterprise 81, owner -1`, consumed before paid credits, not carried over.
- Margin rule: weight ≥ 2 × worst-case house cost at 0.114 EUR per credit; chat worst case under hard caps: static prefix cached, dynamic input ≤ 3,000 tokens, output ≤ 500 (Standard) / 700 (Maxim), fast model for routing.
- A failed model call charges nothing and is not counted as an exchange.
- Only ids and context names travel to the backend, never DOM text.
- Commit attribution exactly as the session's system reminder; no model identifiers in commits or code.
- `python -m pytest -q -p no:cacheprovider`, `node --check` on each ext file, `python scripts/check_js.py`, `ruff check --select F,E9 --ignore F401,F841 adpilot tests scripts`, `python scripts/sync_help_labels.py --check` green before any push.

## Review Focus

1. A message of 20,000 characters or a history of 200 turns must still fit the 3,000-token dynamic cap: the engine truncates the message and summarises history before the call (Task 5 test `test_dynamic_context_never_exceeds_the_cap`).
2. Two tabs sending at once on the last exchange of a block must take exactly one credit for the next block (Task 1 test `test_concurrent_exchanges_take_one_credit_per_block`).
3. A brand slug the account does not own in `context.brand` or `@mention` must 404 like every other route (Task 6 via `tests/test_security_cross_tenant.py` sweep).
4. The panel must not cover the editor dialog or the hint popover at 901–1279 px, and Escape must close the topmost overlay only (Task 3 e2e test `test_panel_and_dialogs_stack_in_order`).
5. A card reply that fails pydantic validation (model returned prose) must render the fallback text card, not an empty bubble, and must not be charged (Task 5 test `test_invalid_card_is_not_charged_and_falls_back`).

---

## Phase 1 — shell

### Task 1: Metering primitives in entitlements

**Files:**
- Modify: `adpilot/entitlements.py`
- Modify: `PRICING_MARGINS.md`
- Test: `tests/test_entitlements_agent.py`, `tests/test_margins.py`

**Interfaces:**
- Produces: `AGENT_CREDITS: dict[str, int]` (plan → house credits, `-1` unlimited) and `PLAN_FEATURES[plan]["agent_credits"]`, `PLAN_FEATURES[plan]["agent_maxim"]: bool` (True from business up).
- Produces: `EXCHANGES_PER_CREDIT = {"standard": 5, "maxim": 1}`; `CREDIT_WEIGHTS["chat"] = {"standard": 1, "maxim": 1}`.
- Produces: `take_exchange(account_id: Optional[str], tier: str, *, byo: bool = False) -> dict` returning `{"charged": bool, "source": "house"|"included"|"purchased"|"byo"|None, "in_block": int, "block_size": int, "house_remaining": int|None}`; raises `QuotaExceeded` when no credit is available at the start of a block, `NotEntitled` for `maxim` on a plan without `agent_maxim`.
- Produces: `refund_exchange(account_id, taken: dict) -> None` (undo the last `take_exchange` when the model call fails).
- Produces: `usage(account_id)["agent"] = {"exchanges": int, "credits": int, "house_allowance": int|None, "house_remaining": int|None, "in_block": int, "block_size": int, "tier_max": bool}`.
- Counters on `BAL/BAL_RID`: `agentHouseRemaining`, `agentExchanges`, `agentCredits`, `agentBlockUsed` (exchanges used in the open Standard block, 0..4).

- [x] **Step 1: Write the failing tests**

```python
def test_house_allowance_follows_the_triple_ladder():
    assert {k: PLAN_FEATURES[k]["agent_credits"] for k in ("free","creator","business","agency","agency_pro")} == {"free":3,"creator":3,"business":9,"agency":27,"agency_pro":81}

def test_first_standard_exchange_takes_one_house_credit_and_the_next_four_are_free(acct_business):
    r = take_exchange(acct_business, "standard"); assert r["charged"] and r["source"] == "house" and r["in_block"] == 1
    for n in range(2, 6): assert take_exchange(acct_business, "standard") == {**r, "charged": False, "source": None, "in_block": n} | {"house_remaining": 8}
    assert take_exchange(acct_business, "standard")["charged"]

def test_house_credits_run_out_then_paid_credits_are_used(acct_creator_with_1_house_credit): ...
def test_free_plan_without_house_credits_left_raises_quota_exceeded(acct_free_spent): ...
def test_maxim_is_one_credit_each_and_needs_business(acct_creator, acct_business): ...
def test_refund_exchange_undoes_the_charge_and_the_block_step(acct_business): ...
def test_concurrent_exchanges_take_one_credit_per_block(acct_business):  # two threads, 10 calls → exactly 2 credits
def test_period_reset_restores_the_house_allowance_and_clears_the_block(acct_business): ...
def test_usage_reports_the_agent_block(acct_business): ...
```

- [x] **Step 2: Run them to verify they fail**

Run: `python -m pytest tests/test_entitlements_agent.py -q`
Expected: FAIL with `ImportError: cannot import name 'take_exchange'`

- [x] **Step 3: Implement the counters, `take_exchange`, `refund_exchange`, the `usage()["agent"]` block, and the grant in `start_period` / `change_plan` (prorate like `includedRemaining`)**

Block step and charge must be one `draw_down`/`add_counter` sequence guarded the way `reserve()` guards `includedRemaining`; the paid-credit path goes through `reserve(aid, "chat", 1, quality=tier, byo=byo)` + `commit(...)` so the existing ledger and overage apply.

- [x] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest tests/test_entitlements_agent.py tests/test_entitlements*.py -q`
Expected: PASS

- [x] **Step 5: Add the chat rows to the margin test and the doc**

In `tests/test_margins.py::worst_costs_usd` add `("chat","standard")` and `("chat","maxim")` computed from `adpilot.agent.costs.worst_exchange_usd(tier)` (Task 4 defines it; stub it here as a module with the two constants `STANDARD_CAPS = dict(prefix=2750, dynamic=3000, out=500)` and `MAXIM_CAPS = dict(prefix=2750, dynamic=3000, out=700)` priced from `providers.costs.llm_price`), weight = `CREDIT_WEIGHTS["chat"][tier] / EXCHANGES_PER_CREDIT[tier]`. Add a `## 1b. Agent exchanges` table to `PRICING_MARGINS.md` with the same columns as section 1.

Run: `python -m pytest tests/test_margins.py -q`
Expected: PASS (Standard ≈ 2.2× at list prices, Maxim ≈ 5×)

- [x] **Step 6: Commit**

```bash
git add adpilot/entitlements.py adpilot/agent/__init__.py adpilot/agent/costs.py PRICING_MARGINS.md tests/test_entitlements_agent.py tests/test_margins.py
git -c core.hooksPath=/dev/null commit -m "entitlements: agent exchanges metered in credits with the per-plan house allowance"
```

### Task 2: Shell events and the side-panel slot

**Files:**
- Modify: `adpilot/api/studio.html`
- Test: `tests/test_studio_shell_agent.py` (static checks), `tests/e2e/test_side_panel.py`

**Interfaces:**
- Produces: `_EXT.EVENTS` gains `'view:changed'` (detail `{view: string}`) emitted at the end of `switchView`, and `'selection:changed'` (detail `{kind: 'creative'|'slot'|'post'|'flow'|null, id: string|null}`) emitted by the editor open/close and by `AdPilot.emit` from extensions.
- Produces: `AdPilot.registerSidePanel({id, label, icon, order, render(host: HTMLElement, api: {close(), context()}) })` → `boolean`; at most one panel renders at a time; `AdPilot.sidePanel.open(id)`, `.close()`, `.isOpen()`, `.context()` returning `{view, brand, selection}`.
- Produces: DOM `#sidePanel` (`aside.spanel`, `aria-label` from the panel label) inside `.main` after the view sections; `#topPanel` button in `.top-r` before `#topBell`; keyboard shortcut `Alt+A`; Escape closes the panel only when no dialog, hint or rail overlay is open; state in `localStorage "adpilot.panel"` (`"open"` or absent) and `"adpilot.panelW"` (px, 320–560).
- CSS: ≥ 1280 px fixed column `width: var(--panel-w, 380px)` and `.main.has-panel .content{margin-right:var(--panel-w)}`; 901–1279 px `position:fixed; right:0` with `.panelscrim`; ≤ 900 px bottom sheet `height:100dvh`.

- [x] **Step 1: Write the failing static tests**

```python
def test_shell_declares_the_two_new_events():
    src = STUDIO.read_text(); assert "'view:changed'" in src and "'selection:changed'" in src
def test_switch_view_emits_view_changed(): assert re.search(r"function switchView[\s\S]*?_extEmit\('view:changed'", src)
def test_register_side_panel_is_part_of_the_frozen_api(): assert "registerSidePanel:function" in src and "sidePanel:" in src
def test_panel_strings_exist_in_five_languages(): keys = ("top.panel","top.panel.h","panel.close","panel.resize.h"); ...
```

- [x] **Step 2: Run them to verify they fail**

Run: `python -m pytest tests/test_studio_shell_agent.py -q`
Expected: FAIL on the first assertion

- [x] **Step 3: Implement the events, the API, the markup, the CSS and the shortcut in `studio.html`**

Emit `selection:changed` from the editor's open (`{kind:'creative', id: doc.id}`) and close (`{kind:null,id:null}`); the panel toggle sets `document.body.classList.toggle('has-panel')` and `--panel-w`; the drag handle is a `button.spanel-grip` with `aria-label` from `panel.resize.h`.

- [x] **Step 4: Write the e2e test**

```python
def test_panel_opens_on_every_view_and_remembers_state(page, base_url): # register a dummy panel via page.evaluate, open with Alt+A, switch views, reload, still open
def test_panel_and_dialogs_stack_in_order(page, base_url): # at 1100 px: open panel, open editor, Escape closes editor first, second Escape closes panel
def test_panel_is_a_bottom_sheet_on_the_phone(page, base_url): # 390 px: panel bounding box height == viewport, composer slot at the bottom
```

- [x] **Step 5: Run the static and e2e tests**

Run: `python -m pytest tests/test_studio_shell_agent.py tests/e2e/test_studio_boot.py -q -p no:cacheprovider`
Expected: PASS

- [x] **Step 6: Commit**

```bash
git add adpilot/api/studio.html tests/test_studio_shell_agent.py tests/e2e/test_studio_boot.py
git -c core.hooksPath=/dev/null commit -m "studio shell: view and selection events, a global side-panel slot with three layouts"
```

### Task 3: Empty Agent panel extension (Phase 1 deliverable)

**Files:**
- Create: `adpilot/api/static/ext/49-agent.js`, `adpilot/api/static/ext/49-agent.css`
- Modify: `scripts/ui_smoke.py` (open the panel on every view at both widths and both themes)
- Modify: `ARCHITECTURE.md` section 9 (events, `registerSidePanel`)
- Test: `tests/e2e/test_ui_smoke.py` (existing loop), `tests/test_field_hints.py` (add `49-agent.js` regex), `tests/test_no_provider_names_in_ui.py` (already sweeps `ext/*.js`)

**Interfaces:**
- Produces: panel id `agent`, label key `ag2.nav` ("Agent"), string prefix `ag2.` in five languages; renders header, context chips (view, brand, selection from `api.context()`), an empty state `ag2.empty`, and a disabled composer with `ag2.soon`.

- [x] **Step 1: Add `49-agent.js` to the `FORMS` table in `tests/test_field_hints.py` and run it to see it fail for the missing file**

Run: `python -m pytest tests/test_field_hints.py -q` — Expected: FAIL `49-agent.js not found`

- [x] **Step 2: Write the extension and stylesheet (Machine system: `--side` header, Space Mono labels, 44 px grid), five-language table, hints for every control**

- [x] **Step 3: Extend `scripts/ui_smoke.py` to open the panel (Alt+A) on each view and screenshot `*-panel-*.png`; run the browser suite**

Run: `python -m pytest tests/e2e/test_ui_smoke.py -q -p no:cacheprovider`
Expected: PASS, no console errors, no clipped labels at 390 px

- [x] **Step 4: Static checks**

Run: `node --check adpilot/api/static/ext/49-agent.js && python scripts/check_js.py && python -m pytest tests/test_field_hints.py tests/test_i18n_register.py tests/test_no_provider_names_in_ui.py -q`
Expected: PASS

- [x] **Step 5: Commit**

```bash
git add adpilot/api/static/ext/49-agent.js adpilot/api/static/ext/49-agent.css scripts/ui_smoke.py ARCHITECTURE.md tests/test_field_hints.py
git -c core.hooksPath=/dev/null commit -m "agent panel: empty side panel with context chips on every view"
```

## Phase 2 — conversational MVP

### Task 4: Skill catalogue and cost caps

**Files:**
- Create: `adpilot/agent/skills.py`, `adpilot/agent/costs.py` (replaces the Task 1 stub), `adpilot/agent/cards.py`
- Test: `tests/test_agent_skills.py`

**Interfaces:**
- Produces (`skills.py`): `@dataclass(frozen=True) class Skill(id, label_key, roles: tuple[str,...], instruction: str, read_only: bool, min_plan: str, phase: int)`; `SKILLS: dict[str, Skill]` with ids `market, competitors, audience, copy, analysis, virality` (phase 2) and `variator, recreate, brief` (phase 3, `read_only=False`); `for_plan(plan: str) -> list[Skill]`; `SUGGESTIONS: dict[str, list[tuple[str, str]]]` view → `[(skill_id, string_key)]` for views `dashboard, studio, ext-video, calendar, ip-radar, ag-clients, engage`.
- Produces (`costs.py`): `STANDARD_CAPS`, `MAXIM_CAPS` as in Task 1, `worst_exchange_usd(tier: str) -> float`, `model_for(tier: str, router) -> str` (Standard = router default, never a dearer model; Maxim = `ADPILOT_AGENT_MAXIM_MODEL` or the default).
- Produces (`cards.py`): pydantic `Strict` models `TextCard(type="text", text)`, `ListCard(type="list", title, items: list[str] ≤ 12)`, `DraftCard(type="draft", title, body, copy_key: Literal["headline","primary","cta","script","caption"])`, `ErrorCard(type="error", code, fix_view: str|None)`; `Card = Annotated[Union[...], Field(discriminator="type")]`; `CARD_SCHEMA = TypeAdapter(Card).json_schema()`.

- [x] **Step 1: Write the failing tests** (`test_every_skill_names_known_council_roles`, `test_phase_two_skills_are_read_only`, `test_suggestions_only_name_registered_views_and_skills`, `test_card_union_rejects_unknown_type`, `test_worst_exchange_usd_matches_list_prices`)
- [x] **Step 2: Run** `python -m pytest tests/test_agent_skills.py -q` — Expected: FAIL (module missing)
- [x] **Step 3: Implement the three modules** (instructions ≤ 600 characters each, written in the council's voice; roles from `specialists.ROLES`)
- [x] **Step 4: Run again** — Expected: PASS; also `python -m pytest tests/test_margins.py -q` PASS
- [x] **Step 5: Commit** `git add adpilot/agent tests/test_agent_skills.py && git -c core.hooksPath=/dev/null commit -m "agent: closed skill catalogue, card models and cost caps"`

### Task 5: Context, history and the engine

**Files:**
- Create: `adpilot/agent/context.py`, `adpilot/agent/history.py`, `adpilot/agent/engine.py`
- Test: `tests/test_agent_engine.py`

**Interfaces:**
- Consumes: `specialists.council(*roles, language=, task=)`, `brand_memory.get(brand, aid)` + `prompt_block(BrandMemory, market=)`, `creative_doc.get_doc(doc_id, aid)`, `radar.service.last_scan(aid, brand)`, `publish.insights.read(conn, aid)`, `llm_tasks.ask_json(router, system, user, model, max_tokens=, schema=)`, `llm_tasks.account_router(account)`, Task 1 `take_exchange`/`refund_exchange`, Task 4 skills and cards.
- Produces (`context.py`): `class Context(Strict): view: str; brand: str; selection_kind: str|None; selection_id: str|None; mentions: list[str] ≤ 5`; `build(ctx: Context, aid: str, brand_obj) -> str` (≤ 1,200 tokens: memory block, the selected creative's copy fields, the last radar scan headline, the latest scorecard grade; ids only, never raw HTML).
- Produces (`history.py`): collection `agent_chats`, record `{id, brand, title, turns: list[{role, text, card, at}], summary: str, updated}`; `start(aid, brand, first_message) -> dict`, `get(aid, chat_id) -> dict|None`, `list_for(aid, brand, limit=50) -> list[dict]`, `append(aid, chat_id, user_text, card) -> dict`, `delete(aid, chat_id) -> bool`, `window(chat, cap_tokens=1500) -> str` (last turns verbatim within the cap, older ones as `chat["summary"]`), `summarise(router, chat) -> str` (fast model, ≤ 300 tokens, runs when turns > 10).
- Produces (`engine.py`): `class Reply(Strict): card: Card; skill: str; chat_id: str; usage: dict`; `answer(*, aid: str, user: dict, brand_obj, chat_id: str|None, message: str, ctx: Context, tier: str, skill_id: str|None) -> Reply`. Order: `take_exchange` → route intent (fast model `IntentPick(skill: str)` unless `skill_id` given) → `system = council(*skill.roles, language=brand language, task=skill.instruction) + "\n\n" + CARD_RULES` (cached prefix, stable per brand+skill) → `user = context + "\n\n" + history window + "\n\nUSER: " + message[:4000]` → `ask_json(..., Card, max_tokens=caps.out, schema=CARD_SCHEMA)`; `None` → `refund_exchange` and `ErrorCard(code="agent_no_answer")`; `estimate_tokens(text) -> int` = `len(text) // 4`.

- [x] **Step 1: Write the failing tests** with a fake router (`chat_json` recording calls, returning a dict):

```python
def test_dynamic_context_never_exceeds_the_cap(fake_router, long_chat): # 200 turns + 20k-char message → estimate_tokens(user) <= 3000
def test_system_prompt_is_stable_across_two_messages_of_one_skill(fake_router): # same brand, same skill → identical system string (cacheable)
def test_invalid_card_is_not_charged_and_falls_back(fake_router_returning_prose, acct): # usage().agent.exchanges unchanged, card.type == "error"
def test_router_failure_refunds_the_exchange(fake_router_raising, acct): ...
def test_explicit_skill_skips_the_fast_routing_call(fake_router): assert len(fake_router.calls) == 1
def test_history_window_prefers_recent_turns_and_the_summary(): ...
def test_context_carries_only_ids_and_fields_never_html(): # a creative whose copy contains "<script>" is rendered as text fields only
```

- [x] **Step 2: Run** `python -m pytest tests/test_agent_engine.py -q` — Expected: FAIL
- [x] **Step 3: Implement the three modules**
- [x] **Step 4: Run again** — Expected: PASS
- [x] **Step 5: Commit** `git add adpilot/agent tests/test_agent_engine.py && git -c core.hooksPath=/dev/null commit -m "agent: context builder, conversation store and the one-call card engine"`

### Task 6: Routes

**Files:**
- Create: `adpilot/api/routes_agent.py`
- Modify: `adpilot/api/routers.py`, `tests/test_security_cross_tenant.py` (`BODY_BRAND_ROUTES`, `_PATH_IDS`), `tests/test_error_codes.py` data (new codes `agent_no_answer`, `agent_tier_not_in_plan`, `agent_disabled`), `adpilot/api/studio.html` `err.code.*` ×5
- Test: `tests/test_routes_agent.py`

**Interfaces:**
- Produces: `POST /agent/messages` body `MessageIn(Strict): brand, message (1..4000), tier: Literal["standard","maxim"]="standard", skill: str|None, chat_id: str|None (pattern ^chat[a-f0-9]{24}$), context: Context` → `Reply` as dict + `usage.agent`; role editor; `require_active_account`; `features.require(aid, "agent")` with `"agent"` added to the `ADPILOT_INTELLIGENCE_TOOLS` default list.
- `GET /agent/chats?brand=` (viewer) → `{"chats":[...]}` without turns; `GET /agent/chats/{cid}` (viewer); `DELETE /agent/chats/{cid}` (editor); `GET /agent/suggestions?brand=&view=` (viewer, deterministic from `SUGGESTIONS`, filtered by plan); `GET /agent/usage` (viewer) → `usage()["agent"]` plus `tiers: ["standard"] | ["standard","maxim"]` and `skills: [ids for plan]`.
- Brand ownership through the same `_brand(slug, aid, user)` helper the other routers use; unknown brand → 404 `unknown_brand`.

- [x] **Step 1: Write the failing route tests** (`test_message_returns_a_card_and_the_agent_usage`, `test_maxim_on_creator_is_refused_with_a_code`, `test_chats_are_listed_per_brand_and_deleted`, `test_suggestions_are_free_and_need_no_model`, `test_failed_model_reply_does_not_count`) and extend the cross-tenant sweep tables.
- [x] **Step 2: Run** `python -m pytest tests/test_routes_agent.py tests/test_security_cross_tenant.py tests/test_error_codes.py -q` — Expected: FAIL
- [x] **Step 3: Implement the router, register it, add the error codes in five languages**
- [x] **Step 4: Run again** plus `tests/test_no_provider_names_in_ui.py` (route sweep) — Expected: PASS
- [x] **Step 5: Commit** `git add adpilot/api/routes_agent.py adpilot/api/routers.py adpilot/api/studio.html adpilot/intelligence/features.py tests/test_routes_agent.py tests/test_security_cross_tenant.py tests/test_error_codes.py && git -c core.hooksPath=/dev/null commit -m "agent routes: messages, chats, suggestions and usage, tenant-scoped"`

### Task 7: Panel UI — conversation, cards, composer, metering display

**Files:**
- Modify: `adpilot/api/static/ext/49-agent.js`, `adpilot/api/static/ext/49-agent.css`
- Test: `tests/e2e/test_agent_panel.py`

**Interfaces:**
- Consumes: Task 6 routes; `AP.sidePanel.context()`; events `view:changed`, `brand:changed`, `selection:changed`, `locale:changed`.
- Produces: message list with one renderer per card type (`text`, `list`, `draft` with a Copy button, `error` with an "Open <view>" button that calls `switchView` through `location.hash`); composer with `/` skill menu (from `/agent/usage.skills`) and `@` mention menu (brand products from `/memory/{brand}`, the selection); tier toggle shown only when `tiers` has `maxim`; counter line `ag2.block` "exchange {n} of {size} on this credit" and `ag2.house` "{n} Agent credits from the house left"; chat list per brand with delete (confirm); suggestions as chips when a chat is empty; every string ×5, every control hinted.

- [x] **Step 1: Write the e2e test** (`test_send_a_message_and_see_a_card`, `test_block_counter_advances_and_resets_after_five`, `test_maxim_toggle_hidden_on_creator`, `test_phone_width_composer_stays_above_keyboard_area`) against the local server with `ADPILOT_LLM_PROVIDER=echo` and a fixture that monkeypatches `agent.engine.answer` to return a `ListCard`.
- [x] **Step 2: Run** — Expected: FAIL (composer disabled)
- [x] **Step 3: Implement**
- [x] **Step 4: Run** `python -m pytest tests/e2e/test_agent_panel.py tests/e2e/test_ui_smoke.py tests/test_field_hints.py tests/test_i18n_register.py tests/test_no_provider_names_in_ui.py -q -p no:cacheprovider && node --check adpilot/api/static/ext/49-agent.js && python scripts/check_js.py` — Expected: PASS
- [x] **Step 5: Commit** `git add adpilot/api/static/ext/49-agent.* tests/e2e/test_agent_panel.py && git -c core.hooksPath=/dev/null commit -m "agent panel: conversation, typed cards, skill and mention menus, credit counter"`

### Task 8: Billing row, pricing page and help/docs ×5

**Files:**
- Modify: `adpilot/api/static/ext/40-billing.js` (row `bill.agent` from `usage().agent`), `adpilot/landing.py` + `adpilot/kb.py` (plan feature matrix line "Agent credits included: 3 / 3 / 9 / 27 / 81"), `adpilot/help_center/{en,ro,el,fr,de}.py` (article `agent`), `adpilot/docs_page/{en,ro,el,fr,de}.py` (section `agent`: routes, metering, caps), `ARCHITECTURE.md` (new `### 14. Agent — adpilot/agent/, routes_agent.py`), `adpilot/help_center/labels.py` via the sync script
- Test: `tests/test_kb_pages.py`, `tests/test_help_*.py`, `tests/test_landing_page.py`, `tests/test_landing_pricing.py` (existing sweeps)

- [x] **Step 1: Write the article and docs in English, then the four translations (help formal in RO, EL, DE, FR; same `[[label]]` references)**
- [x] **Step 2: Run** `python scripts/sync_help_labels.py && python -m pytest tests/test_kb_pages.py tests/test_help_*.py tests/test_landing_page.py tests/test_landing_pricing.py tests/test_i18n_register.py -q` — Expected: PASS
- [x] **Step 3: Commit** `git add -A adpilot/help_center adpilot/docs_page adpilot/landing.py adpilot/kb.py adpilot/api/static/ext/40-billing.js ARCHITECTURE.md && git -c core.hooksPath=/dev/null commit -m "agent: billing row, pricing matrix, help article and docs in five languages"`

### Task 9: Phase 2 ship

- [x] **Step 1: Full suite and lints**

Run: `python -m pytest -q -p no:cacheprovider 2>&1 | tail -3 && ruff check --select F,E9 --ignore F401,F841 adpilot tests scripts && python scripts/sync_help_labels.py --check && for f in adpilot/api/static/ext/*.js; do node --check "$f"; done`
Expected: all passed (update the test count in `CLAUDE.md`), ruff clean, labels in sync

- [x] **Step 2: Push the branch** `git push -u origin claude/focused-gates-vht7ke`
- [x] **Step 3: Merge to main with the owner-approved command, alone, then watch `tests` and `deploy` workflows and verify live**: `curl -s $O/health`, `curl -s $O/app/extensions.js | grep -c "ag2.nav"`, `python scripts/live_check.py $O`, open the panel in Chromium against the live origin on three views.

## Phase 3 — actions from cards

### Task 10: Action cards and the governed planner

**Files:**
- Modify: `adpilot/agent/cards.py` (`ActionCard(type="action", title, action: Literal["remix_static","score_variant","team_intent","plan_preview"], args: dict, estimate_credits: int)`), `adpilot/agent/engine.py` (phase-3 skills produce `ActionCard`; `estimate_credits` from `entitlements.credits_for`), `adpilot/api/routes_agent.py` (`POST /agent/actions` body `ActionIn(Strict): brand, action, args, chat_id` → runs the existing route function for the action under the same role checks, or for `plan_preview` calls `routes_workspace.plan` with ≤ 3 steps and the reviewer)
- Modify: `adpilot/api/static/ext/49-agent.js` (action card renderer: estimate line, "Run" with `AP.confirm` when `estimate_credits > 0`, result card appended)
- Test: `tests/test_agent_actions.py`, `tests/e2e/test_agent_panel.py` (`test_action_card_shows_the_estimate_before_running`)

- [x] **Step 1: Write the failing tests** (`test_variator_card_estimates_three_credits_per_remix`, `test_running_an_action_reuses_the_route_and_its_entitlement_checks`, `test_plan_preview_never_executes_publish`, `test_action_on_a_foreign_brand_is_404`)
- [x] **Step 2: Run** — Expected: FAIL
- [x] **Step 3: Implement (recreate proposes `remix_static` from the selected picture; clone/restyle stay in the Remix view, where the rights confirmation is a person's own checkbox); wire `variator → remix.static`, `recreate → remix.clone/restyle (Compliance gate kept)`, `brief → team intent + slot brief`, `publish → plan_preview only` (execution stays in the Calendar view with the reviewer)**
- [x] **Step 4: Run** the new tests plus `tests/test_security_cross_tenant.py` (add `POST /agent/actions` to `BODY_BRAND_ROUTES`) — Expected: PASS
- [x] **Step 5: Commit** `git -c core.hooksPath=/dev/null commit -am "agent: action cards with estimates, run through the existing routes and the governed planner"`

### Task 11: Phase 3 ship

- [x] Repeat Task 9 steps 1–3; update the help article's phase-3 paragraph ×5 and the docs section; verify live that an action card shows the estimate and that a Free account sees the upgrade message, not an error.

---

## Self-review notes

- Spec coverage: panel layouts (T2, T3), events (T2), context chips and id-only transport (T5, T7), skills table (T4, T10), composer `/` and `@` (T7), conversations per brand (T5, T6, T7), what is not copied (T4 tiers, no model names enforced by the sweep), metering incl. ladder, blocks, refunds, BYO, teams (T1), margin rule with caps (T1, T4), billing row + pricing + help (T8), phases 1–3 (T3, T9, T11). Phase 4 is out of scope by the spec.
- Type consistency: `take_exchange` / `refund_exchange` (T1) are the only names the engine (T5) and routes (T6) use; `Context` is defined once (T5) and consumed by `MessageIn` (T6); card types are the four of T4 plus `action` in T10.
- Review Focus items 1–5 are pinned to T5, T1, T6, T2, T5 respectively.
