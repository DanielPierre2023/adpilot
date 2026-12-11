---
name: setting-up-media
description: Diagnoses which media capabilities (image, video, voice, vision, web extraction, ad research) are ready or blocked in this AdPilot workspace, explains which key unblocks each, then sets up the brand. Use when the user asks to "set me up," "setup," "get started," "what can you do," or to configure media generation, or on a no_provider_configured error from any tool.
license: Apache-2.0
metadata:
  version: "0.2.0"
  category: creative
  related-skills: "onboarding-user"
  summary: "Gets a workspace from installed to generating: checks which media keys are set, says exactly which key unblocks which capability, then sets up the brand."
  upstream: "ported from SupercmoHQ/superCMO-skills `supercmo-setup`; the key-management steps were rewritten for AdPilot, where keys live in the workspace settings rather than a local file"
---

# Setting up media generation

Make sure the media tools can generate, then set up the brand.

## Workflow

### Step 1: Check what's set up

Call `setup_status` with `check: true` to see which capabilities already work. It validates any keys
that are set and never generates. Where everything the task needs is ready, skip to Step 3.

### Step 2: Say which key unblocks what

Keys are **not** entered in this conversation. The account owner pastes them once in **AdPilot →
Settings → API keys**; every later run reads them from there. Tell the user, in one short list, only
the keys the capabilities they actually want need:

| Key | Enables | Get it at |
| --- | --- | --- |
| `WAVESPEED_API_KEY` | generate images + video (recommended, one key for both) | https://wavespeed.ai/dashboard |
| `FAL_KEY` | generate images + video (also supported; same models) | https://fal.ai/dashboard/keys |
| `ELEVENLABS_API_KEY` | voiceover + narration | https://elevenlabs.io/app/settings/api-keys |
| `GEMINI_API_KEY` | analyze a photo or video (vision) | https://aistudio.google.com/app/apikey |
| `FIRECRAWL_API_KEY` | read product pages and websites | https://www.firecrawl.dev/app/api-keys |
| `SCRAPECREATORS_API_KEY` | competitor-ad and social research | https://scrapecreators.com |

An image + video key is enough to start generating; the others can be added when a task calls for
them. With both image keys set, WaveSpeed is used. Never ask the user to paste a key into the chat,
and never echo a key value.

After the owner saves a key, call `setup_status` with `check: true` again and say what changed —
which capabilities went from blocked to ready. Don't declare success from the fact that a key was
saved; the probe decides.

### Step 3: Set up the brand

Offer it — "media is ready; want me to set up your brand from your website?" — and on yes, trigger
the `onboarding-user` skill. Where the workspace already carries a brand profile (`company/brand.md`
exists), say so instead and skip to Step 4.

### Step 4: Suggest what to do next

Skip this step where `onboarding-user` ran in Step 3: it already closed with the same list.

Close with this list:

- **Create a UGC video** — a creator-style video for your product.
- **Create a product ad video** — a produced ad or commercial for your product.
- **Generate image ads** — static ads in every placement ratio from one product photo.
- **Generate product photos** — packshots and lifestyle shots from one product photo.
- **Research competitor ads** — what's working in your category, and what nobody runs.

## Edge cases

- **A probe fails on a key that is set** → the vendor rejected it: expired, revoked, or from the wrong
  product. Name the vendor and ask the owner to re-issue it in Settings; don't retry.
- **The user only wants one capability** — just voiceover, just images → name that key alone and say
  plainly which capabilities stay blocked.
- **The user asks about costs** → every generation tool accepts `dry_run: true` for a free preview of
  the exact request, and each run is metered in AdPilot credits; the plan and credit balance live in
  Settings → Plan & credits.
