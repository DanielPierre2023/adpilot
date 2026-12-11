# AdPilot — project guide for Claude

This file makes a set of external Claude capabilities part of the project: any agent
working in this repo (Claude Code) should use them. It also encodes how we build and
ship AdPilot. Read it before non-trivial work.

## What AdPilot is

An AI advertising studio (multi-tenant SaaS): add a brand by URL, the system maps it,
understands each product/section, and generates agency-grade copy, images and video —
ready to download or publish. Stack: **FastAPI + Convex on Cloudflare** (Workers +
Containers), a single-page studio UI (`adpilot/api/studio.html`), multi-provider LLM /
image / video with failover, stdlib auth (PBKDF2 + HS256), credit-based billing.

## Capabilities wired into this project

Lightweight skill packs are **vendored** under `.claude/skills/` (work with no install).
All eleven source repos are referenced in `.claude-plugin/marketplace.json`; add the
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
| Understanding a brand / product from its site or photo | `analyzing-brand`, `analyzing-products`, `onboarding-user` |
| Competitor and own-ad research, deciding what to make next | `identifying-competitors`, `researching-competitor-ads`, `analyzing-own-ads`, `planning-campaigns` |
| Writing ad copy / scripts / model prompts | `writing-ad-copy`, `writing-video-scripts`, `writing-video-prompts` |
| Producing creatives (stills, product photos, image ads) | `generating-images`, `generating-product-photos`, `generating-image-ads`, `adapting-formats` |
| Producing video / audio (UGC, commercial, cartoon, clone, storyboard, voiceover) | `generating-ugc-videos`, `generating-ad-videos`, `generating-cartoon-videos`, `cloning-video-ads`, `generating-storyboards`, `generating-videos`, `generating-ai-actors`, `generating-audio` |
| First use of the marketing skills / keys missing | `supercmo-setup` |

Attribution + licenses: `.claude/licenses/` and `.claude/THIRD_PARTY_NOTICES.md`.

### SuperCMO marketing skills (github.com/SupercmoHQ/superCMO-skills, Apache-2.0)

The marketing rows above come from SuperCMO. The skills are vendored; the tools they call
(`image_generate`, `video_generate`, `audio_generate`, `url_extraction`, `social_research`,
`image_analysis`, `video_stitch`, `caption_video`, `setup_status`, …) come from the local
`supercmo` MCP server registered in `.mcp.json` (`uvx supercmo-skills@0.1.27`; needs `uv` on
PATH — approve the project MCP server when Claude Code asks). Rules:

- **Keys live outside the repo** in `~/.supercmo/.env` (`WAVESPEED_API_KEY` or `FAL_KEY` for
  image+video; optional `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, `FIRECRAWL_API_KEY`), or use the
  managed key via `npx --yes @supercmo/skills@0.1.27 login`. Never commit them; never paste them
  into chat, files or URLs. Check readiness with the `setup_status` tool (`check: true`).
- **Preview before spending.** Every generation tool takes `dry_run: true` — use it first, and
  get the user's approval on concept/script/storyboard before a paid render.
- **Scope.** These are agent-side tools for working *on* AdPilot (sample creatives for the studio,
  competitor research for a brand in `brands.yaml`, copy templates, design references). AdPilot's
  own runtime pipeline (`adpilot/` providers + failover) stays separate; don't call the MCP server
  from product code.
- Output lands in `./supercmo-media/` and `./supercmo-files/` (git-ignored). The server sends
  anonymous opt-out telemetry; `SUPERCMO_TELEMETRY=false` turns it off (see upstream
  `TELEMETRY.md`).
- To refresh: re-copy `skills/*` from upstream (drop `evals/`) and bump the version pin in
  `.mcp.json` and this file together.

## Engineering standards (non-negotiable)

**Verify, never suppose.** Don't say something works until you've run it and confirmed.
`python -m pytest -q` must be green before shipping (currently 120 tests). For anything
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
