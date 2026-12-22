# AdPilot pricing margins (internal — never served to tenants)

Cost model behind the credit weights. Numbers come from the code's own cost tables
(`adpilot/providers/images.py` IMAGE_COSTS, `adpilot/providers/video_router.py` per-second
and WaveSpeed list prices, `adpilot/providers/costs.py` LLM prices) and from
`adpilot/entitlements.py` CREDIT_WEIGHTS / PLANS / TRIAL_CAP. `tests/test_margins.py`
re-derives the table from those tables on every run; this file is the written copy
(Dec 2026). Vendor names appear here on purpose — this file is for the owner only.

Conventions

- FX: 1 USD = 0.92 EUR (`billing.USD_TO_EUR`).
- Revenue per credit: cheapest price a credit sells for = Agency Pro annual, fully
  used: 399 / 3500 = **0.114 EUR**. Top-up packs sell at 0.15 EUR (100 / 500) and
  0.1495 EUR (2000) per credit.
- Rule (owner): price >= 2 x worst-case provider cost for every metered action
  (= at least 100% net margin on billed credits). "Worst case" = the dearest provider
  the house chain can fall back to for that quality; "first choice" = the chain's head.
- Video weights are per started 15 s block. A provider may render a 16 s clip for a
  15 s block (clip rounding); the per-second tables are applied to 15 s here, the
  rounding is covered by the >= 2x rule's slack.
- "Margin" below = (revenue - provider cost) / revenue at 0.114 EUR/credit. LLM text
  (un-metered) is NOT in the table; it is costed separately in section 3.

## 1. Metered actions

| action | credits | first-choice provider | first USD | worst-case provider | worst USD | worst EUR | revenue EUR @0.114 | revenue EUR @0.15 top-up | margin best | margin worst | price / worst cost | >= 2x |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| image/standard (medium quality) | 3 | openai gpt-image medium (house ladder failover: seedream 0.020) | 0.070 | google medium | 0.130 | 0.120 | 0.342 | 0.450 | 81% | 65% | 2.86x | yes |
| image/premium (high) | 4 | openai high | 0.190 | openai / google high | 0.190 | 0.175 | 0.456 | 0.600 | 62% | 62% | 2.61x | yes |
| image/4k (high) | 5 | openai high | 0.190 | openai / google high | 0.190 | 0.175 | 0.570 | 0.750 | 69% | 69% | 3.26x | yes |
| image/cartoon (2k edit + base ref) | 2 | fal image-edit 2k + 1 ref | 0.080 | same (fallback engine 0.038) | 0.080 | 0.074 | 0.228 | 0.300 | 68% | 68% | 3.10x | yes |
| image/remix (2k edit, up to 6 refs) | 3 | fal image-edit 2k + 1 ref | 0.080 | fal image-edit 2k + 7 pictures | 0.105 | 0.097 | 0.342 | 0.450 | 78% | 72% | 3.54x | yes |
| video/draft (15 s) | 30 | wavespeed minimax 480p | 0.300 | seedance / runway 0.12 per s | 1.800 | 1.656 | 3.420 | 4.500 | 92% | 52% | 2.07x | yes |
| video/standard (15 s) | 59 | wavespeed seedance 720p | 3.240 | seedance (fal) 0.24 per s | 3.600 | 3.312 | 6.726 | 8.850 | 56% | 51% | 2.03x | yes |
| video/premium (15 s) | 130 | wavespeed veo 1080p | 1.500 | veo direct 0.40 per s | 6.000 | 5.520 | 14.820 | 19.500 | 91% | 63% | 2.68x | yes |
| video/4k (15 s) | 200 | wavespeed veo 4k | 3.750 | veo direct 0.60 per s | 9.000 | 8.280 | 22.800 | 30.000 | 85% | 64% | 2.75x | yes |
| video/motion (template render) | 2 | none (house render) | 0.000 | none | 0.000 | 0.000 | 0.228 | 0.300 | 100% | 100% | n/a | yes |
| video/clone (15 s, 720p) | 55 | fal clone 720p | 2.200 | same | 2.200 | 2.024 | 6.270 | 8.250 | 68% | 68% | 3.10x | yes |
| video/clone_hd (15 s, 1080p) | 80 | fal clone 1080p | 3.700 | same | 3.700 | 3.404 | 9.120 | 12.000 | 63% | 63% | 2.68x | yes |
| video/restyle (15 s in + 15 s out, 720p) | 65 | fal restyle 0.10 per billed s | 3.000 | same | 3.000 | 2.760 | 7.410 | 9.750 | 63% | 63% | 2.68x | yes |
| video/restyle_hd (1080p) | 130 | fal restyle 0.20 per billed s | 6.000 | same | 6.000 | 5.520 | 14.820 | 19.500 | 63% | 63% | 2.68x | yes |
| presenter standard (15 s; bills as video/standard) | 59 | heygen avatar-6 turbo 0.06 per s | 0.900 | omni-human 0.10 per s | 1.500 | 1.380 | 6.726 | 8.850 | 88% | 79% | 4.87x | yes |
| presenter premium (15 s; bills as video/premium) | 130 | seedance talking-avatar 0.30 per s | 4.500 | same | 4.500 | 4.140 | 14.820 | 19.500 | 72% | 72% | 3.58x | yes |
| cast/mascot (portrait + 4 poses, Default speed) | 11 | fal portrait 0.07 + 4 x 0.15 | 0.670 | same | 0.670 | 0.616 | 1.254 | 1.650 | 51% | 51% | 2.03x | yes |
| cast/presenter (4 portraits) | 12 | fal 4 x portrait 0.07 | 0.280 | same | 0.280 | 0.258 | 1.368 | 1.800 | 81% | 81% | 5.31x | yes |
| image/look (twin look: 2k edit + portrait ref) | 3 | wavespeed image-edit 2k + 1 ref | 0.080 | same | 0.080 | 0.074 | 0.342 | 0.450 | 78% | 78% | 4.65x | yes |
| video/broll (5 s cutaway, economy video rung) | 10 | wavespeed minimax 0.02 per s | 0.100 | same | 0.100 | 0.092 | 1.140 | 1.500 | 92% | 92% | 12.39x | yes |
| avatar/economy (twin footage, 15 s block) | 4 | wavespeed infinitetalk-fast 0.015 per s | 0.225 | same | 0.225 | 0.207 | 0.456 | 0.600 | 55% | 55% | 2.20x | yes |
| avatar/standard (twin footage, 15 s block) | 11 | heygen avatar-iv 0.045 per s | 0.675 | same | 0.675 | 0.621 | 1.254 | 1.650 | 50% | 50% | 2.02x | yes |
| avatar/premium (twin footage, 15 s block) | 25 | omni-human 2.0 0.10 per s | 1.500 | same | 1.500 | 1.380 | 2.850 | 3.750 | 52% | 52% | 2.07x | yes |
| speech/economy (twin voice, per started 1k chars) | 1 | heygen voice turbo 0.005 per 1k | 0.005 | same | 0.005 | 0.005 | 0.114 | 0.150 | 96% | 96% | 24.8x | yes |
| speech/premium (HD cloned voice, per 1k chars) | 2 | minimax speech-2.8-hd 0.10 per 1k | 0.100 | same | 0.100 | 0.092 | 0.228 | 0.300 | 60% | 60% | 2.48x | yes |
| clone/economy (instant clone from the consent recording) | 3 | heygen voice turbo (reference audio) | 0.000 | same | 0.000 | 0.000 | 0.342 | 0.450 | 100% | 100% | n/a | yes |
| clone/premium (one-time HD voice clone) | 30 | minimax voice-clone 1.60 once | 1.600 | same | 1.600 | 1.472 | 3.420 | 4.500 | 57% | 57% | 2.32x | yes |
| copy/standard (text only) | 0 | LLM, see section 3 | — | — | — | — | 0 | 0 | — | — | — | un-metered |

Weight changes made by the Dec 2026 review (raised to the smallest passing integer;
no price was lowered):

| weight | before | after | why |
|---|---|---|---|
| image/standard | 1 | 3 | 1 credit = 0.114 EUR vs google medium 0.120 EUR: 0.95x (loss). 2 credits = 1.91x, still short. |
| image/premium | 3 | 4 | 0.342 EUR vs 0.175 EUR: 1.96x. |
| video/draft | 25 | 30 | 2.85 EUR vs seedance/runway 1.656 EUR: 1.72x. |
| video/standard | 55 | 59 | 6.27 EUR vs seedance 3.312 EUR: 1.89x. |
| cast/mascot | 4 | 11 | 0.456 EUR vs 0.616 EUR: 0.74x (loss). |

Notes

- image/standard is the sensitive one. `billing.py` records a verified live cost of
  0.041 USD for the first-choice medium picture, but IMAGE_COSTS (what the spend cap
  and this table use) says 0.070, and the google fallback is 0.130. Alternatives to a
  3-credit standard picture, for the owner to decide: (a) send `low` quality to the
  fallback engine (0.03 USD) — 2 credits would pass; (b) drop google from the standard
  chain; (c) keep 3. The code and this table assume (c).
- cast/mascot at 11 credits is the weight the real cost forces (five pictures). The
  "Quality" rendering speed (0.20 per pose) is never sent by the code; if it ever is,
  the worst case becomes 0.87 USD and the weight must be 15.
- The restyle worst case assumes the longest allowed input (15 s); shorter inputs
  cost less (billed seconds = input + output).

## 2. Un-metered LLM text per action (house model: Claude Sonnet 5.5 at 2 / 10 USD per
1M tokens in / out; fast model Claude Haiku 5.5 at 0.10 / 0.50)

Estimated from the real system-prompt sizes (director 6.7k chars, critic 3.7k, planner
5.0k, site intel 5.2k, extractor 4.1k, judge 4.3k, video director 6.3k), typical user
prompt sizes and the configured max_tokens, at 3.8 chars per token. A full
cost-weighted generation is in `adpilot/providers/costs.py`; these are the typical, not
the maximum, outputs.

| stage (model) | tokens in / out | USD | EUR |
|---|---|---|---|
| director — concepts + image prompts (main, max 3000) | 2.5k / 1.5k | 0.020 | 0.019 |
| critic (fast, max 1500) | 1.6k / 0.7k | 0.0005 | 0.0005 |
| copy variants (main) | 2.0k / 0.9k | 0.013 | 0.012 |
| judge / score (main, max 700) | 1.3k / 0.4k | 0.007 | 0.006 |
| **per image/copy generation run (director + critic + copy + judge)** | | **≈ 0.040** | **≈ 0.037** |
| video director one-shot (main, max 2600) — per video on top | 2.5k / 1.8k | 0.023 | 0.021 |
| site intel (main, max 2500) | 4.5k / 1.8k | 0.027 | 0.025 |
| brand extractor (fast, max 1500) | 4.2k / 1.0k | 0.001 | 0.001 |
| brand intelligence x2 (main, max 700) | 3.2k / 1.0k | 0.016 | 0.015 |
| planner (main, max 4000) | 2.4k / 2.5k | 0.030 | 0.027 |
| **per brand onboarding (site intel + extractor + intelligence + planner)** | | **≈ 0.074** | **≈ 0.068** |

So a generation run that produces three standard pictures (9 credits = 1.03 EUR
revenue) carries ≈ 0.04 EUR of text cost on top of ≤ 0.36 EUR of pictures: the >= 2x
rule still holds with text included (1.03 / 0.40 = 2.6x). A video run (59 credits =
6.73 EUR) carries ≈ 0.06 EUR of text. Text is material only on the Free plan
(section 4) and for brand onboarding without any generation (0.07 EUR per brand).

## 2b. The Agent: exchanges metered in credits

The studio's Agent (adpilot/agent) is the one LLM feature that is metered. One exchange
= one message and its card. Standard: 1 credit per block of 5 exchanges, taken at the
block's first exchange, on the main model. Maxim (Business and up): 1 credit per
exchange on `ADPILOT_AGENT_MAXIM_MODEL` (a dearer model, larger caps). Every plan brings
house Agent credits per period, used before the plan's credits and not carried over:
Free 3, Creator 3, Business 9, Agency 27, Agency Pro 81 (`PLAN_FEATURES.agent_credits`);
fully consumed they cost the house at most 0.17 / 0.17 / 0.50 / 1.50 / 4.49 EUR a month.
An exchange on the tenant's own model key costs 0 credits.

The worst case below fills every cap (`adpilot/agent/costs.py`: static prefix / dynamic
context / reply, in tokens) at list price with the cached prefix WRITTEN (1.25x) rather
than read, plus the intent-routing call on the fast model. The engine enforces the caps
(message truncated, history summarised, reply stopped), so no exchange can cost more.

| action | credits | caps prefix / dynamic / out | model | USD cached | USD worst | worst EUR per credit | revenue EUR @0.114 | price / worst cost | >= 2x |
|---|---|---|---|---|---|---|---|---|---|
| chat/standard (5 exchanges per credit) | 1 | 1500 / 2000 / 400 | claude-sonnet-5-5 | 0.0084 | 0.0120 | 0.055 | 0.114 | 2.06x | yes |
| chat/maxim (1 exchange per credit) | 1 | 2000 / 3000 / 900 | claude-opus-5-6 | 0.0312 | 0.0404 | 0.037 | 0.114 | 3.07x | yes |

## 3. Per-plan exposure if a user burns the full allowance

Worst EUR per credit over every metered action = video/standard on the seedance
fallback: 3.312 / 59 = **0.0561 EUR**. Blended first-choice cost
(`billing.COST_PER_CREDIT_EUR`) = 0.046 EUR per credit.

| plan | credits / month | price net EUR (monthly / annual per month) | provider cost, blended | provider cost, worst case | revenue left, worst case (annual) |
|---|---|---|---|---|---|
| Free | 10 (one-time) | 0 / 0 | 0.46 | 0.44 (pictures only, see 4) | -0.44 |
| Creator | 150 | 29 / 24 | 6.90 | 8.42 | 15.58 (65%) |
| Business | 500 | 79 / 65 | 23.00 | 28.07 | 36.93 (57%) |
| Agency | 1400 | 199 / 165 | 64.40 | 78.59 | 86.41 (52%) |
| Agency Pro | 3500 | 449 / 399 | 161.00 | 196.47 | 202.53 (51%) |

Every paid plan keeps > 50% gross margin even if every credit is spent on the dearest
fallback. Purchased packs: 0.15 EUR per credit vs 0.0561 worst = 2.67x.

## 4. Free plan: cost per sign-up

10 one-time credits, no video, cartoon limited to 2 watermarked stills. Dearest
picture per credit: premium (0.175 EUR / 4 = 0.0437). Worst case 10 x 0.0437 =
**0.44 EUR** of provider cost; realistic (standard pictures, first choice): 3 x 0.064 =
0.19 EUR. Plus un-metered text: one onboarding (0.07 EUR) and ≈ 3 generation runs
(0.11 EUR) ≈ 0.18 EUR. Total worst case per free sign-up ≈ 0.62 EUR, typical ≈ 0.35
EUR. `billing.FREE_SIGNUP_COST_CEILING_EUR = 0.50` bounds the metered part; e-mail
verification is required before the first generation, which is what keeps the
sign-up loop from being farmed.

## 5. The 14-day trial (Business and Agency; "trial Agency, burn everything, cancel on
day 13")

Before the cap: a trialing Agency account received the full 1400 credits and 400
publishes. Worst case 1400 x 0.0561 = **78.59 EUR** of provider cost (plus publishes
and text) for 0 EUR of revenue; a trialing Business account 28 EUR.

After the cap (`entitlements.TRIAL_CAP`): while the Stripe subscription status is
`trialing`, the included allowance is capped at **150 credits and 30 publishes**
whatever the plan, and the 4K tiers (image/4k, video/4k) are closed
(`entitlements.TRIAL_CLOSED`); overage is never used during the trial; purchased packs
are untouched. Worst case 150 x 0.0561 = **8.42 EUR** per trial (typical, first-choice
pictures: ≈ 2 EUR), plus ≈ 0.2 EUR of text. When Stripe moves the subscription to
`active` (the first real invoice is paid) the counters are topped up to the plan's full
allowance for the current period minus what was used (`lift_trial_cap`). A plan switch
during the trial keeps the cap. The studio shows one line ("Trial allowance: 150
credits and 30 publishes until your first payment") while `summary.trial.capped` is
true; `snapshot()["trial"]` = `{capped, credits_cap, publishes_cap, ends_at}`.

The trial detection reads the billing record's `subscriptionStatus` (written by the
Stripe webhooks), not the account status: a plan change marks a paid account "active"
even inside the trial.

## 6. VAT (B2B reverse charge)

Checkout collects the customer's tax id (Stripe Tax validates EU VAT numbers against
VIES). The webhooks `customer.tax_id.created / updated / deleted` and the
`customer_details.tax_ids` of `checkout.session.completed` store on the billing record
`taxId {type, value, country, verification}` with verification one of
`verified | unverified | pending | unavailable` (a number typed at checkout is
`pending` until Stripe reports the VIES result; a verified number is never downgraded
by a later checkout). The admin console's Accounts table shows a VAT badge
(verified / pending / none, with the country and the number) so reverse-charge invoices
can be checked by hand. VAT status never blocks a checkout — it is surfaced, not
enforced; Stripe Tax applies the right rate at invoice time either way.

## 7. How this is enforced

- `tests/test_margins.py`: every CREDIT_WEIGHTS key (except copy) must satisfy
  weight x 0.114 EUR >= 2 x worst-case EUR cost from the real tables; presenter chains
  must fit the video weights they bill as; the Agent's tiers at full caps (times the
  exchanges a credit buys, prefix written) fit the chat weight and Standard never runs
  on a dearer model than the main one; free-plan and trial exposure bounds; the top-up
  packs' price per credit; and this document must name every weight.
- `tests/test_entitlements_agent.py`: the house ladder, the block arithmetic under
  concurrency, refunds of unanswered exchanges, the period reset and the Free cap.
- `tests/test_entitlements_trial.py`, `tests/test_stripe_billing.py` (trial over the
  webhooks, VAT webhooks), `tests/test_billing_overage.py` (no overage on a trial),
  `tests/test_billing_studio_ext.py` (the studio line in five languages).
- Per-account money backstop regardless of credits: `entitlements.account_spend_cap_usd`
  (0.10 USD per credit of allowance per period) and the platform-wide monthly cap.
