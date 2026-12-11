# AdPilot — project guide for Claude

This file makes a set of external Claude capabilities part of the project: any agent
working in this repo (Claude Code) should use them. It also encodes how we build and
ship AdPilot. Read it before non-trivial work.

## What AdPilot is

An AI advertising studio (multi-tenant SaaS): add a brand by URL, the system maps it,
understands each product/section, and generates agency-grade copy, images and video —
ready to download or publish. Ad production runs through **skills** (`skills/`, see the
section below): playbooks the runtime follows step by step with the media tools. Stack: **FastAPI + Convex on Cloudflare** (Workers +
Containers), a single-page studio UI (`adpilot/api/studio.html`), multi-provider LLM /
image / video with failover, stdlib auth (PBKDF2 + HS256), credit-based billing.

## Capabilities wired into this project

Lightweight skill packs are **vendored** under `.claude/skills/` (work with no install).
The ten agent-side source repos are referenced in `.claude-plugin/marketplace.json`; add the
marketplace and install the heavier ones on demand:

```
/plugin marketplace add .
/plugin install gstack            # (or any plugin from the marketplace)
```

Use them by task — don't reinvent these:

| When you're… | Use the skill |
| --- | --- |
| Starting a feature / unsure of scope | `brainstorming`, `writing-plans` |
| Writing code | `test-driven-development`, `verification-before-completion` |
| Reviewing / being reviewed | `requesting-code-review`, `receiving-code-review` |
| Debugging | `systematic-debugging` |
| A security audit | `security-audit` (Cloudflare method) + `SECURITY_AUDIT.md` |
| Building/touching the **frontend** | `frontend-design`, `canvas-design`, `theme-factory`, `brand-guidelines`, `web-artifacts-builder` |
| Testing the web app | `webapp-testing` |
| Large multi-step work | `subagent-driven-development`, `dispatching-parallel-agents` |
| Making a new skill / MCP | `skill-creator`, `writing-skills`, `mcp-builder` |
| Understanding a brand / product from its site or photo | `skills/analyzing-brand`, `skills/analyzing-products`, `skills/onboarding-user` (product skills, run via `POST /skills/run`) |
| Competitor and own-ad research, deciding what to make next | product skills `skills/identifying-competitors`, `researching-competitor-ads`, `analyzing-own-ads`, `planning-campaigns` |
| Writing ad copy / scripts / model prompts | product skills `skills/writing-ad-copy`, `writing-video-scripts`, `writing-video-prompts` |
| Producing creatives (stills, product photos, image ads) | product skills `skills/generating-images`, `generating-product-photos`, `generating-image-ads`, `adapting-formats` |
| Producing video / audio (UGC, commercial, cartoon, clone, storyboard, voiceover) | product skills `skills/generating-ugc-videos`, `generating-ad-videos`, `generating-cartoon-videos`, `cloning-video-ads`, `generating-storyboards`, `generating-videos`, `generating-ai-actors`, `generating-audio` |
| First use of the ad-production skills / media keys missing | `skills/setting-up-media` (via `GET /media/status`) |

Attribution + licenses: `.claude/licenses/` and `.claude/THIRD_PARTY_NOTICES.md`.

### Ad-production skills (product feature — `skills/` + `adpilot/skills/` + `adpilot/media/`)

AdPilot generates ads by running **skills**: the 23 playbooks in the repo-root `skills/`
folder (ported from github.com/SupercmoHQ/superCMO-skills, Apache-2.0 — see `skills/README.md`).
The runtime (`adpilot/skills/runtime.py`) has the LLM follow a playbook step by step and
call the media tools in `adpilot/media/` (`image_generate`, `video_generate`,
`audio_generate`, `url_extraction`, `image_analysis`, `social_research`, `video_stitch`,
`caption_video`, `video_overlay`, …) plus workspace tools (`workspace_*`, `fetch_file`,
`run_script`). API: `GET /skills`, `POST /skills/run`, `GET /skills/jobs/{id}`,
`POST /skills/jobs/{id}/reply`, `GET /media/status`, `POST /media/tools/{name}`. Rules:

- **Keys are house keys** from the settings store / env (`WAVESPEED_API_KEY` or `FAL_KEY`,
  `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, `FIRECRAWL_API_KEY`, `SCRAPECREATORS_API_KEY`).
  A tenant's own BYOK key is never copied into the process env (`media.sync_keys`). Keys are
  never returned, logged or put in a transcript; `/media/status` reports names + booleans only.
- **Sandbox.** Every file a skill reads, writes or passes to a media tool must be inside the
  job workspace (`data/skills/jobs/<id>/`) or the brand's `company/` folder. Downloads go
  through `netguard.safe_get`. Scripts run `python -I` in a scrubbed env with a timeout.
- **Money.** Paid tool calls are estimated against the job's `max_credits` before they run,
  the trial's video block is enforced, and what a call actually produced is metered on the
  account (`billing.media_credits`). `dry_run` jobs preview every generation for free.
- **Approval points stay.** Playbooks pause with `ask_user` (concept, script, storyboards,
  casting); `auto_approve` is an explicit opt-in capped at 12 auto-answers.
- Tests: `tests/test_skills_loader.py`, `test_media_adapter.py`, `test_skill_runtime.py`,
  `test_skills_api.py` (scripted fake LLM; no media keys needed).
- To refresh the playbooks from upstream: re-copy `skills/*` (drop `evals/`), re-apply the
  AdPilot adaptations (workspace paths, `fetch_file`/`run_script`, `setting-up-media`), bump
  `supercmo-skills` in `requirements.txt`, run the four test files above.

## Engineering standards (non-negotiable)

**Verify, never suppose.** Don't say something works until you've run it and confirmed.
`python -m pytest -q` must be green before shipping (currently 198 tests). For anything
user-visible, verify LIVE on the deployed app (hit `/openapi.json` or the real endpoint)
— not from a cached GitHub listing. Deploy status is confirmed by the running service,
not by a commit list.

**Security.** Every change is reviewed against the taxonomy in `SECURITY_AUDIT.md`
(input validation incl. path traversal, authn/z, crypto/secrets, injection/RCE/XSS,
data exposure, SSRF). Principles (Cloudflare): severity = likelihood × impact; the
reviewer is never the author; defense-in-depth gaps are hardening notes, not vulns.
Never log secrets; never put tokens in URLs; sanitise anything that reaches a file path,
an HTML sink, or an outbound URL (`adpilot/netguard.py` for fetches).

**Frontend / design.** Use the `frontend-design` + `theme-factory` + `brand-guidelines`
skills. The studio UI must: escape every value rendered into `innerHTML` (use `esc()`),
work at phone width, keep the i18n string table (EN/RO/EL/FR/DE) in sync, and match the
**Machine design system** (cool blueprint light; Archivo display + Space Mono labels +
Hanken Grotesk body; teal accent `--accent`; 44px blueprint grid; dark slate rail
`--side`). No inline secrets; CSP-friendly (no eval).

**Testing.** TDD where practical; add a regression test for every bug fixed (see the
security tests in `tests/`). Run the suite and the studio JS check
(`node --check`) before delivering.

## Deploy runbook

1. Upload `adpilot/` + `tests/` + `convex/` to GitHub → Cloudflare builds the container.
2. `npx convex deploy` for the Convex function changes.
3. Set env (see `.env.example`, `CONVEX_SECURITY.md`): **`ADPILOT_BACKEND_KEY`** on Convex
   AND the backend (required — the store is open until set), optionally
   `ADPILOT_BILLING_SECRET` (before public signups), `ADPILOT_CRON_SECRET` (scheduler),
   `ADPILOT_SETUP_TOKEN`, `ADPILOT_OPEN_SIGNUP`.
4. Verify live: `/health`, `/diag` (owner), a generation, a publish dry-run.

## Attribution lines for commits/PRs

```
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01GtDjLtzAJMmZpinYtCDm3E
```
