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

Twenty-one skill packs are **vendored** under `.claude/skills/` (work with no install;
pinned commits, licenses and the one omission are in `.claude/THIRD_PARTY_NOTICES.md`,
and `tests/test_vendored_skills.py` fails if this table and that folder drift apart).
Nineteen come from three repos: obra/superpowers (workflow), anthropics/skills
(frontend, design, testing, skill/MCP authoring) and cloudflare/security-audit-skill.
Two are the ADD Craft skills (Daniel's fork of Craft Anything,
https://github.com/DanielPierre2023/craft-anything: a pure-Rust engine that studies a
website, app or game with inspection tools, has a coding agent rebuild it and checks the
result against the original at three screen widths). The workflow skill runs the same
Study → Build → Check → Ready loop with Claude's own tools (Playwright/Chromium here); the
builder skill drives the engine's rebuild tools where its CLI is installed. In the fork the
CLI is named add-craft-cli (upstream: craft-anything-cli) and the MCP tools are the same.
All ten source repos are referenced in `.claude-plugin/marketplace.json`; add the
marketplace and install the heavier, non-vendored ones on demand:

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
| Recreating or building a website, web app or game from a target (ADD Craft) | `craft-anything-workflow` (no engine installed), `craft-anything-builder` (engine CLI/MCP available) |
| Large multi-step work | `subagent-driven-development`, `dispatching-parallel-agents` |
| Making a new skill / MCP | `skill-creator`, `writing-skills`, `mcp-builder` |

Attribution + licenses: `.claude/licenses/` and `.claude/THIRD_PARTY_NOTICES.md`.

## Engineering standards (non-negotiable)

**Verify, never suppose.** Don't say something works until you've run it and confirmed.
`python -m pytest -q` must be green before shipping (currently 2855 tests). For anything
user-visible, verify LIVE on the deployed app (`python scripts/live_check.py <origin>`
and the real endpoint; there is no public `/openapi.json`) — not from a cached GitHub
listing. Browser check of every Studio view: `scripts/ui_smoke.py`. Deploy status is confirmed by the running service,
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
   AND the backend (required — the store is open until set), `STRIPE_SECRET_KEY` +
   `STRIPE_WEBHOOK_SECRET` (before public signups; run `scripts/stripe_bootstrap.py`
   with a test key for the price env lines), optionally `ADPILOT_CRON_SECRET` (scheduler),
   `ADPILOT_SETUP_TOKEN`, `ADPILOT_OPEN_SIGNUP`.
4. Verify live: `/health`, `/diag` (owner), a generation, a publish dry-run.

## Attribution lines for commits/PRs

```
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01GtDjLtzAJMmZpinYtCDm3E
```
