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
| SuperCMO marketing-production skills — the 23 playbooks now ported into the PRODUCT as `skills/` (run by `adpilot/skills/`), plus the `supercmo-skills` Python media client (`requirements.txt`, used by `adpilot/media/`). Apache-2.0; upstream `evals/` fixtures omitted; playbooks adapted (workspace paths, AdPilot tools, settings-held keys). The client's anonymous telemetry is off unless `ADPILOT_MEDIA_TELEMETRY=on`. | github.com/SupercmoHQ/superCMO-skills | yes (`skills/`); client from PyPI |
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
