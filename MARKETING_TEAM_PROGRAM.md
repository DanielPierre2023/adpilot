# AdPilot — the AI marketing team program

Status: proposal, 14 Dec 2026. Based on three research sheets compiled the same day
(WaveSpeed catalogue with per-model prices, Blotato + HeyGen feature and complaint
inventory, and how the ten best-performing marketing organisations and creators work,
with the published numbers). Every number here is from a dated public source; the
sheets carry the URLs. Items a source could not confirm are marked "unverified".

The brief: use the whole WaveSpeed catalogue (cheapest model for simple work, best model
for hard work, for text, pictures and video); avatars, voice and voice cloning, an own
avatar reading a script; a marketing team that proposes the best campaign and a
fact-based publishing plan without being asked; a strategy for private persons who want
to become influencers; better than Blotato; no one left out.

## 1. Where we stand

| Capability | Today | Gap |
| --- | --- | --- |
| Picture models | fal, OpenAI, Gemini, Ideogram, Recraft, by task | WaveSpeed's 1,228 endpoints unused for stills; no economy tier (Z-Image at $0.005) and no product-consistency tier (Nano Banana 3) |
| Video models | WaveSpeed chain: MiniMax H3 draft, Seedance 2.5 Flash standard, Veo 3.1 Fast premium | no true 1080p tier (Flash upscales 720p); no 30 s WAN 3.0 standard tier at $0.09/s; no video edit ladder |
| Text models | Claude Sonnet 5.5 standard, Haiku 5.5 "fast", OpenAI and Gemini failover | no complexity routing: strategy work and keyword extraction use the same tier; WaveSpeed's LLM gateway (130+ models) unused |
| Presenters | portrait + script via HeyGen Avatar 6 Turbo, OmniHuman 2.0, Seedance talking avatar | only generated faces (casting); no **own** face, no economy tier (InfiniteTalk Fast $0.015/s) |
| Voice | ElevenLabs then OpenAI TTS, preset voices | no voice cloning; no per-language economy tier (HeyGen Voice Turbo $0.005 per 1,000 characters covers EN/RO/EL/FR/DE) |
| Planning | planner builds a dated plan from goal + budget; council of specialists in every prompt | nothing runs **unasked**; no benchmarks-based cadence; no measurement loop feeding next week |
| Creators | none | no creator profile, no growth plan, no media kit, no rate card |
| Publishing | Meta, TikTok, LinkedIn, YouTube, X, Pinterest…; calendar; approvals; client review | no boost rule, no reply loop, no fatigue guard |

Blotato and HeyGen, each alone, cannot do the first line of the brief: Blotato has no
likeness avatar or voice clone (its help centre says so) and its API is excluded from
the trial; HeyGen cannot publish or plan and its users' main complaint is credit opacity
and renders stuck at "97%". The sheet lists fifteen testable criteria for "clearly
better than both"; this program covers thirteen of them (not covered: DM automations on
TikTok/LinkedIn/YouTube comments, CSV bulk import).

## 2. The six phases

### Phase 1 — Right model for the job (the ladder)

*Who the best specialist model is for each rubric, with evidence and prices, lives in `MODEL_RESEARCH.md` (checked 15 Dec 2026); the ladder below is what the code runs.*

A catalogue module (`adpilot/providers/catalog.py`) lists, per category, three rungs
with exact WaveSpeed model ids and list prices, and a `pick(category, complexity)`
function. All prices are WaveSpeed list prices on 15 Dec 2026 (promotional discounts of
5 to 50 percent ignored, as the sheet advises).

| Category | Economy (simple) | Standard | Premium (hero assets) |
| --- | --- | --- | --- |
| Picture, text-to-image | Z-Image Turbo $0.005 | Seedream 5.5 $0.02 (transparent PNG) | Nano Banana 3 2K $0.054; posters and finished ads with copy: GPT Image 2.6 Sunburst $0.05 (also the house OpenAI engine's default since 15 Dec 2026) |
| Picture, edit / product consistency | Seedream 5.0 Flash edit $0.027 | Seedream 5.5 edit $0.0266; FLUX 3.1 edit (masks, boxes) $0.03 | Nano Banana 3 edit $0.056 (14 references, identity kept) |
| Video, image-to-video | MiniMax H3 480p $0.04/s | WAN 3.0 720p $0.09/s (2–30 s, audio) | Seedance 2.5 720p $0.324/s; true 1080p: Kling 4.0 $0.2115/s |
| Video, edit / restyle | MiniMax H3 edit | WAN 3.0 edit 720p | Seedance 2.5 edit 720p $0.396/s |
| Talking avatar | InfiniteTalk Fast $0.015/s | HeyGen Avatar IV $0.045/s; Avatar 6 Turbo $0.06/s | OmniHuman 2.0 $0.10/s; Seedance 2.5 talking avatar $0.396/s |
| Lip-sync on existing video | LatentSync $0.01/s | ByteDance lipsync $0.03/s | Sync lipsync-2 pro $0.105/s |
| Speech (EN/RO/EL/FR/DE verified) | HeyGen Voice Turbo $0.005/1k chars | Seed Speech 3.0 $0.03/1k (emotion tags) | MiniMax Speech 2.8 HD $0.10/1k; ElevenLabs v4 $0.08/1k |
| Voice clone | HeyGen Voice Turbo with reference audio, same price | Chatterbox (5–20 s sample) $0.03/1k, languages unverified | MiniMax clone $1.60 once + HD speech |
| Text | GPT-6 Luna $0.10/$0.50 per 1M tokens or GLM 5.3 Flash | Claude Sonnet 5.5 | Claude Opus 5.5 |

Text routing by complexity: `simple` (extraction, classification, captions, hashtags,
translations of short strings) goes to the economy rung; `standard` (copy, briefs,
storyboards) to Sonnet; `complex` (positioning, big idea, 30-day plan, judge) to Opus.
The WaveSpeed LLM gateway becomes a fifth provider in the chain for failover.

Billing: the ladder does not change what a customer pays; it changes our cost. The
margin test (`tests/test_margins.py`) keeps every credit weight at two times or more the
dearest model on its rung. Economy rungs make Free and Creator cheaper to serve.

Operational fact to act on now: WaveSpeed Bronze accounts are limited to 5 predictions
per minute and 2 concurrent; any top-up under $1,000 moves the account to Silver
(500/min, 300 concurrent). Production needs Silver.

Deliverables: catalogue module + tests (done in this commit); image adapter for
WaveSpeed; video chain uses WAN 3.0 for standard and Kling 4.0 for 4K; LLM complexity
parameter on every task; admin "engines" panel shows the rung used.

### Phase 2 — Your face, your voice (Twin Studio)

> **Shipped (branch, 15 Dec 2026):** `adpilot/twin/` (twins per account with the consent sentence
> and code, the `twin.verify` job: audio extracted, transcribed on the house speech-to-text, code
> heard; looks via the premium image-edit rung; instant and HD voice; `scripts.py` with the
> estimate, per-kind reservations, the `twin.render` job with per-scene reuse, B-roll cutaways,
> captions and cuts per aspect, and transcreated dubbing), routes under `/twins/*`, the studio
> view `47-twin.js`, the help article, pricing/terms rows and `tests/test_twin_studio*.py`.
> Not yet: the face match of the consent clip (recorded as *not checked*), phone capture in the
> browser, lip-synced dubbing of finished footage (dubbing re-renders the scenes instead).

What HeyGen asks for (1 to 2 minutes of continuous video, a consent clip under 30 s with
a spoken two-digit code, 30 minutes on camera) versus what the WaveSpeed avatar models
need (one portrait photo + audio). We take the easy path and keep the consent bar:

1. **Twin creation.** One portrait (upload or phone capture) + a 20 s consent clip in
   which the person reads a shown sentence with a random code. The clip is checked
   (face match to the portrait, code heard in the audio), then stored with the
   provenance record the presenter pipeline already writes. Looks: up to 12 variants of
   the portrait (outfit, setting, lighting) made with Nano Banana 3 edit, identity kept.
2. **Voice clone.** 60 s of clean speech from the same consent session. Economy: HeyGen
   Voice Turbo with `reference_audio` (verified for all five languages, no setup fee).
   Premium: MiniMax clone ($1.60 once) + Speech 2.8 HD. The clone belongs to the
   account, is deletable in one click, and is never used for another account's content.
3. **Script studio.** A document-style editor: scenes with script, look, B-roll prompt,
   caption style; estimated seconds and credits shown before render (2.5 words per
   second, already in `presenter.py`). Render = speech (cloned voice) → talking avatar
   on the chosen rung → B-roll (WAN 3.0 image-to-video) → captions → 9:16, 1:1, 16:9
   cuts with safe zones. Only edited scenes re-render.
4. **Dubbing.** The same spot in another of the five languages: ElevenLabs dubbing
   $0.01/s or HeyGen video-translate with lip-sync $0.08/s.

Credits: new kinds `avatar` (per started 15 s, by rung), `speech` (per 1,000 characters),
`clone` (one-time). Plans: Creator 1 twin, Business 3, Agency 10, Agency Pro unlimited.
Legal: likeness consent text in the five languages, EU AI Act disclosure, platform AI
flags set on publish (`isAiGenerated`, `containsSyntheticMedia`), delete-on-request.

### Phase 3 — The team that works unasked (Campaign OS)

> **Shipped (branch, 15 Dec 2026):** `adpilot/campaign_os/` (benchmarks with sources, the nine-step
> team run as the `team.campaign` job, plan records, adoption into the planner), routes under
> `/team/*`, the studio view `46-team.js` (entry question, feed, editable sections, adopt), the
> help article `campaignos` in five languages, tests in `tests/test_campaign_os.py` and
> `tests/test_team_studio_ext.py`. Not yet: share-of-voice and listening baselines (step 0), the
> Stories cadence.
>
> **Production team shipped (branch, 15 Dec 2026):** `adpilot/campaign_os/production.py` — the
> adopted Calendar built unasked as the `team.produce` job: image/carousel/story slots through the
> Create run (`generate_core`) with a critic round (Creative Score; a still under 50 is rebuilt
> once with the critique in its brief, at most three rebuilds a run), video slots as directed
> spots at the chosen footage tier (draft/standard, the network's benchmark minimum capped at
> 30 s), or the account's consented twin presenting a one-to-three-line script when it is cast.
> The estimate is the credit ceiling shown before the run (plus the retry reserve); a slot the
> balance no longer covers is marked unfunded, a video slot on a plan without video is marked,
> compliance blocks are authored failures. Finished pieces wait in a weekly review reel
> (approve / approve the week / redo) and are written into their Calendar slot as generated.
> Routes `GET|POST /team/plans/{id}/production`, `…/items/{sid}`, `…/approve`; card in
> `46-team.js`; tests in `tests/test_production.py`.

> **Clip typography (branch, 15 Dec 2026):** captions, on-screen text, wordmark and end card
> are drawn by the stills' font engine (`adpilot/render/fonts.py` + `text.py`) through
> `assemble.Face`: the brand's declared web font (cached once, as for a still), the bundled Noto
> for any script it lacks, right-to-left paragraphs shaped — never an OS font. The clip's
> brand kit takes the brand's headline family (`pipeline.brand_font`); a caption style can
> still name its own. Tests in `tests/test_video_fonts.py`.

On first entry the studio asks one question: *Who is this for?* — my company / myself
as a creator / my clients (agency) / something else (an event, a cause, a product
launch). Everything after that runs as a job with a visible team feed ("Strategist:
positioning ready", "Media planner: 30-day calendar built", "Art director: 12 hooks
scored"). The person can stop, edit or delete any step; nothing publishes without
approval, and the first week's assets are capped by a credit budget shown up front.

The operating system, step by step, each with the thresholds from the research:

0. **Research**: site intelligence (exists), category entry points (8+), distinctive
   assets inventory, competitor set and share of voice (radar exists), listening
   baseline, current cadence versus the per-platform benchmarks.
1. **Positioning** on one page: job to be done, one tension, one promise, proof points,
   tone with a named human reference, the "show" format the brand will own.
2. **Big idea**: ten ideas scored on entertainment, brand fit, culture fit,
   repeatability, executability at small scale, earned-media potential; keep two; the
   stronger is piloted small first (the Duolingo "Sick Duo" → "Dead Duo" rule).
3. **Pillars** (4–5) with the 60:40 brand-to-activation split for consumer brands,
   roughly 50:50 for B2B.
4. **30-day calendar**: Instagram 4 feed posts a week (2 Reels 30–60 s, 1 carousel, 1
   still) + 10–14 Stories; TikTok 3–5 a week, 15–30 s for engagement or 90–180 s for
   views; YouTube 1 long + 2–3 Shorts cut from it; LinkedIn 3 a week; never under 3
   posts a week on an active platform; one planned arc a month (announce → escalate
   → pay off); posting windows as priors (Tue/Wed 12–7 pm local for Instagram, Tue–Fri
   2–6 pm TikTok, Tue–Thu 11 am–5 pm LinkedIn) that the account's own data overrides.
5. **Creative specs enforced on every asset**: hook in 3 s with the brand visible in
   2 s, the three hook archetypes rotated (value promise, statement of intent,
   question), safe zones (top 14 %, bottom 35 %, 6 % sides), caption 100–150
   characters organic and 125 sponsored, 5 hashtags at most, 3–5 variants per ad group
   diversified by angle × persona × format.
6. **Publishing**: staggered by platform, reply to every comment within an hour for the
   first six hours (Buffer: +21 % to +42 % engagement), boost any organic post whose
   24-hour engagement per reach is twice the account median.
7. **Measurement, weekly**: hook rate ≥30 %, engagement per reach targets per platform,
   paid frequency ≤2.5 top of funnel, cost per result ≤1.5× the two-week median, brand
   mentions versus baseline.
8. **Refresh**: rotate top-of-funnel creatives every 1–2 weeks, kill a pillar under the
   median for three weeks, keep the show format eight weeks before judging, harvest top
   comments as next week's hooks.

Every recommendation carries a one-line "why" with its source, so the plan is
fact-based and the person can argue with it.

### Phase 4 — Creator track (private persons to influencers)

Profile: handles, current followers per platform, niche, time per week, goal
(followers, income, a brand deal, a launch). The team detects the tier and runs the
stage plan from the research:

- **0 → 1k**: one niche × one repeatable format ("the show"), daily 15–30 s clips on one
  primary platform, cross-posted; reply to every comment; 10 comments a day on larger
  accounts; one collaboration a week; weekly scorecard (≥5 posts, hook rate ≥30 %,
  completion ≥50 %).
- **1k → 10k**: batch production (one long piece a week → 5–10 cuts), 3–4 pillars, first
  affiliate and nano deals ($134 median per deliverable), watch sends and saves.
- **10k → 100k**: second platform, newsletter or community, one tentpole series a
  quarter, monthly upward collaboration, media kit, package pricing to avoid the
  50–250k "dead zone".

Tools: Show Finder (format candidates scored on repeatability), Daily Queue, Reply Coach
(in-character replies), Media Kit generator (engagement per reach, views per follower,
audience geography), Rate Card from the tier benchmarks, Brand Pitch writer, Twin Studio
for faceless or avatar-led creators.

### Phase 5 — Tools that did not exist

1. **Hook Lab**: scores every hook before render on the three Meta archetypes, picture
   and sound hook presence, brand-in-2-s; scorecards persisted per draft (Blotato's
   coach scores after the fact and forgets).
2. **Show Builder**: turns a big idea into an episodic format with a season plan and a
   recognisable opening device.
3. **Rehearse-then-escalate**: pilot a post small; an automatic rule promotes it to a
   Spark or Advantage+ boost when the 24-hour engagement per reach is twice the median.
4. **Fatigue Guard**: watches frequency and cost per result on paid sets and rotates
   creatives before Meta flags fatigue.
5. **Share-of-voice meter**: excess share of voice versus the competitor set, with the
   +10 points ≈ +0.6 share rule of thumb, from radar data.
6. **Reply Studio**: drafts in-character replies for the first six hours after a post.
7. **Comment harvester**: top comments become next week's hooks.
8. **Entry-point map**: the category's buying situations as a content checklist.
9. **Arc planner**: monthly announce → escalate → pay-off threads in the calendar.
10. **Twin Looks**: outfit and setting variants of the own avatar, identity kept.
11. **Weekly board**: one page of what worked, with the next week's plan already built.

### Phase 6 — Agents and partners

Hosted MCP + REST with idempotent job ids and webhooks on render and publish (the REST
API and MCP exist; add webhooks and the trial), so n8n, Make and Claude users can run
AdPilot unattended; the trial includes the API (Blotato's excludes it).

## 3. Order and effort

| Phase | Depends on | Size | Why this order |
| --- | --- | --- | --- |
| 1 Ladder | nothing | 1 week | every later phase renders through it; lowers our cost today |
| 2 Twin Studio | 1 | 2–3 weeks | the "not set" items of the brief; the Blotato gap |
| 3 Campaign OS | 1 | 3–4 weeks | the heart of the brief; builds on planner, radar, site intel, council |
| 4 Creator track | 3 | 2 weeks | the same engine with a creator profile and stage plans |
| 5 New tools | 3 | rolling, 1 week each | each is a small module on the OS |
| 6 Agents | 3 | 1 week | distribution |

Phase 1's catalogue module ships with this commit. Phases 2 and 3 can run in parallel
if two tracks are wanted; the first product-visible result either way is in the second
week.

## 4. Risks and rules

- **Likeness and voice**: consent clip mandatory, stored with provenance; a twin can only
  be used by the account that made it; deletion removes portrait, looks, voice and
  renders. Disclosure flags set on publish. Terms updated in the five languages.
- **Costs**: everything metered through entitlements reserve/commit/release; the
  estimate is shown before every render; failed renders cost nothing (already the rule).
  Margin test enforced for every new weight.
- **WaveSpeed rate limits**: Bronze level would stall a team run; top up to Silver before
  Phase 3 ships.
- **Unverified items** (OmniVoice languages, Chatterbox languages, the text-driven
  "AI talking photos" model): tested with Romanian and Greek samples before any is put
  on a rung.
- **Benchmarks drift**: posting windows and cadences are priors; the account's own
  metrics override them after four weeks of data.
