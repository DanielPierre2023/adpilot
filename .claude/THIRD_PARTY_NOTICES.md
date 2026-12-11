# Third-party capabilities — attribution

AdPilot wires in external Claude capabilities. The lightweight skill packs below are
**vendored** under `.claude/skills/` (license files in `.claude/licenses/`); all eleven
repos are also referenced in `.claude-plugin/marketplace.json` for on-demand install.
Each remains under its own upstream license — see the repo for the authoritative terms.

| Capability | Source | Vendored |
| --- | --- | --- |
| Workflow skills (brainstorming, plans, TDD, debugging, code-review, verification, subagent-dev) | github.com/obra/superpowers | yes |
| Frontend/design/testing/creation skills (frontend-design, canvas-design, theme-factory, brand-guidelines, web-artifacts-builder, webapp-testing, skill-creator, mcp-builder, …) | github.com/anthropics/skills | yes (subset) |
| Security-audit methodology | github.com/cloudflare/security-audit-skill | yes |
| SuperCMO marketing-production skills (23 skills: analyzing-brand, analyzing-products, researching-competitor-ads, planning-campaigns, writing-ad-copy, generating-image-ads, generating-product-photos, generating-ugc-videos, generating-ad-videos, generating-storyboards, generating-audio, adapting-formats, …) + the `supercmo` MCP server (`uvx supercmo-skills@0.1.27`, registered in `.mcp.json`). Apache-2.0; upstream `evals/` fixtures omitted. The server sends anonymous opt-out telemetry (see upstream TELEMETRY.md; `SUPERCMO_TELEMETRY=false` disables it). | github.com/SupercmoHQ/superCMO-skills | yes (skills); MCP server fetched from PyPI on demand |
| PR security-review action + taxonomy | github.com/anthropics/claude-code-security-review | referenced |
| Design/quality tooling | github.com/pbakaus/impeccable | referenced |
| Content/design tooling | github.com/nutlope/hallmark | referenced |
| Full-stack boilerplate + skills | github.com/garrytan/gstack | referenced |
| Persistent memory | github.com/thedotmack/claude-mem | referenced |
| Bot framework | github.com/milind-soni/OpenMausBot | referenced |
| Curated capability index | github.com/hesreallyhim/awesome-claude-code | referenced |

The heavy repos (gstack, OpenMausBot, hallmark, impeccable, claude-mem — tens to hundreds
of MB each, and several are full applications) are intentionally referenced rather than
copied into this repo; install them from the marketplace when needed.
