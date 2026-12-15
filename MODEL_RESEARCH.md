# Model research — the best specialist for every rubric

*Checked 15 December 2026. Companion to `MARKETING_TEAM_PROGRAM.md` (the programme) and
`adpilot/providers/catalog.py` (the ladder the code runs).*

This document answers one question per rubric: **who is the highest-level specialist model
for this job today, what does it cost, and is that what AdPilot runs?** Where the answer is
"no", the gap is either closed in this round (marked **done**) or listed as a decision.

How to read the evidence column. **Primary** means a vendor's own pricing or model page read
on the date above (OpenAI pricing, Google Gemini pricing, the WaveSpeed model pages).
**Secondary** means comparative reviews and benchmark write-ups published between October and
December 2026; they agree with each other on the rankings below but they are not vendor
statements, and prices quoted from them are only used where a primary source was not read.

---

## 1. Finished ad pictures with copy on them (typography)

| Rank | Model | Why | Price (primary where marked) |
| --- | --- | --- | --- |
| 1 | **GPT Image 2.6 Sunburst** (OpenAI) | Arena #1 for finished ads with legible copy; every label and price readable; 15 aspect ratios; png/jpeg/webp/svg out | OpenAI direct: $8 per million image-input tokens, $30 per million image-output tokens (**primary**). On WaveSpeed, list price by quality × resolution: low $0.03 / $0.06 / $0.10, medium $0.05 / $0.10 / $0.18, high $0.06 / $0.12 / $0.21, xhigh $0.11 / $0.21 / $0.38, max $0.25 / $0.47 / $0.85 for 1k / 2k / 4k (**primary**) |
| 2 | Nano Banana 2.1 / Nano Banana 3 (Google) | Best value; strong layout, weaker on long copy | $0.0336 per 1K image, $0.0504 per 2K, $0.113 per 4K (**primary**, Gemini pricing); Nano Banana Pro $0.134 per 1K–2K, $0.24 per 4K |
| 3 | FLUX 3.1 / FLUX 3 Klein | Cheapest clean typography at small sizes | from $0.015 per image (secondary) |
| — | Recraft V4.1 | Vector output (logos, icons), not photographic ads | secondary |

**AdPilot runs:** typography economy and standard on FLUX 3.1; premium **now GPT Image 2.6
Sunburst at 1k medium ($0.05)** — **done** this round (`catalog.py`). The OpenAI direct image
default moved from `gpt-image-2` to `gpt-image-2.6-sunburst` — **done** (`config.py`,
`.env.example`), because OpenAI retires gpt-image-2 around February 2027 (**primary**).

## 2. Photographic pictures (no copy on the picture)

| Rank | Model | Why |
| --- | --- | --- |
| 1 | Nano Banana 3 | Best photographic realism and product fidelity per dollar; 4K |
| 2 | Seedream 5.5 | Close second, cheaper, strong on people and food |
| 3 | Z-Image Turbo | $0.005 drafts |

**AdPilot runs:** economy Z-Image Turbo, standard Seedream 5.5, premium Nano Banana 3 —
matches the research; no change. Product fidelity is protected by the Product Lock
(original pixels composited, AI edits checked for drift and rejected).

## 3. Picture editing (restyle, scene swap, mascot)

Seedream 5.5 edit (standard) and Nano Banana 3 edit (premium) are the right pair; Ideogram
Character for a consistent mascot across a series. **AdPilot runs** exactly that; no change.

## 4. Footage for spots (text / image → video)

| Rank | Model | Strength | Price per second (secondary unless marked) |
| --- | --- | --- | --- |
| 1 | **Seedance 2.5** (ByteDance) | Best overall; prompt adherence; multi-shot up to 30 s; up to 50 reference images | WaveSpeed: $0.108 (480p), $0.216 (720p), $0.54 (1080p), $1.08 (4K) — the router's own table |
| 1 | **Veo 3.1** (Google) | Best cinematic realism; native audio; 4, 6, 8 s clips | Google: $0.15 (fast) to $0.40 (standard) per second; on WaveSpeed Veo 3.1 Fast $0.08 (720p), $0.10 (1080p), $0.25 (4K) — the router's own table |
| 2 | Kling 4.0 | Best text rendered inside the video, best human motion, 4K | $0.157 (720p), $0.235 (1080p), $0.549 (4K) |
| 3 | Wan 3.0 | Cheapest 30-second single take | $0.09 |
| 4 | MiniMax H3 | Cheapest drafts | $0.04 |
| — | Sora | Discontinued; not a candidate | — |

**AdPilot runs** (`video_router.py`): draft MiniMax H3, standard Seedance 2.5 Flash, premium
and 4K Veo 3.1 Fast; the HD ladder (`catalog.py` `video_hd`) uses Kling 4.0 at 1080p and
4K where on-screen text or human motion matters. This is the right split: Seedance for
adherence and multi-shot, Veo for realism with sound, Kling for text and people. **No change
to the engines.** What was wrong with the spots the user saw was not the engine: it was the
assembly (fonts, title plate, aspect handling), fixed in 46dc69e (caption fonts) and 47cc4af
(Animate 2.0 and aspect fit: a picture that does not fit the frame is placed whole on a
blurred, darkened copy of itself, never cropped or zoomed).

## 5. Presenters, avatars, twins

| Rank | Model | Why | Price per second |
| --- | --- | --- | --- |
| 1 | **OmniHuman 2.0** (ByteDance) | Cleanest frames, body motion, no burned-in text | $0.105 (secondary) / $0.10 in the ladder |
| 2 | HeyGen Avatar 6 Turbo | Fast, reliable, 600 s clips, voice included | $0.06 in the router |
| 3 | Hedra Character-3 | From 2.5¢ per second; good value | secondary |
| 4 | InfiniteTalk fast / LatentSync | Cheap lip-sync for voice swaps | $0.015 / $0.01 |
| ✗ | Kling Avatar v2 | Burns gibberish captions into the frame; excluded | — |

**AdPilot runs:** avatar economy InfiniteTalk, standard HeyGen Avatar IV, premium OmniHuman
2.0; the presenter route tries HeyGen Avatar 6 Turbo first, then OmniHuman, Seedance,
InfiniteTalk (`video_router.py`). Lip-sync: LatentSync, ByteDance lipsync, Sync Lipsync 2 Pro.
Kling Avatar is deliberately absent. **No change.**

## 6. Voice and cloning

| Rung | Model | Price |
| --- | --- | --- |
| economy | HeyGen Voice Turbo (39 languages, instant clone) | $0.005 per 1k characters |
| standard | Seed-Speech TTS 3.0 | $0.03 per 1k characters |
| premium | MiniMax Speech 2.8 HD (40 languages) | $0.10 per 1k characters; clone $1.60 once |

Own-key users can plug ElevenLabs. **No change.**

## 7. Text (briefs, copy, storyboards, reviews)

Economy GPT-6 Luna for extraction and hashtags, standard Claude Sonnet 5.5 for copy and
storyboards, premium Claude Opus 5.5 for briefs and reviews, every prompt carrying the
specialist council (`adpilot/specialists.py`: brand, strategy, SEO, social, budget, copy,
market, linguist, art, film, cartoon, presenter, critic). **No change.**

---

## What "everything set before anything moves" means in the product

The user's rule for this round: nothing is rendered until every input that decides quality
is in place. In code that is a chain of gates, and each one now exists:

1. **Brand kit first.** Fonts (headline and body), palette, logo, voice, banned words and
   the default button are read by every writer, art director and film director. The Brand
   kit page explains every field with a "?" hint (this round) so the kit is filled properly.
2. **Storyboard before billing.** A spot is written as scenes (text, voice-over, prompt,
   duration, source, transition) and shown before a single second is rendered.
3. **Aspect fit, never crop.** Stills that do not fit the frame are placed whole on a
   blurred copy of themselves (`adpilot/video/fit.py`).
4. **Caption pack.** Captions use the brand fonts, four styles, word timing, a placement
   check against the platform's safe zones.
5. **Critic round.** Every creative passes the council's critic before it is shown;
   product pictures pass the drift check.
6. **Delete and redo.** Videos and generated campaigns can be erased from the dashboard
   (this round), so a wrong take never has to stay in the history.

## What was not possible in this session

No provider key (WaveSpeed, fal, OpenAI, Google, HeyGen) is present in this container, so
no live spot was rendered here. The assembly pipeline (fonts, plates, fit, captions,
transitions, end card) is covered by the test suite on synthetic footage, and the engines
themselves are the ones ranked above. The first live render after deploy is the examiner's
test: a 15-second product spot at standard quality, 9:16, with captions, judged against
the bar in `BUYER_REVIEW.md`.
