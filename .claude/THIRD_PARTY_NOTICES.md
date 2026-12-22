# Third-party notices — vendored Claude skills

The skill packs under `.claude/skills/` are copies of open-source skills, kept in this
repository so they work with no install and at a version we control. They are
agent-side tooling only: nothing under `.claude/` is shipped in the container image
(the Dockerfile copies `adpilot/` and the brand files only).

Each copy keeps its upstream `SKILL.md` and support files unchanged, except where the
"Changes" column says otherwise. The full license texts are in `.claude/licenses/`.

| Skill | Source | Pinned commit | License | Changes |
| --- | --- | --- | --- | --- |
| brainstorming, writing-plans, test-driven-development, verification-before-completion, requesting-code-review, receiving-code-review, systematic-debugging, subagent-driven-development, dispatching-parallel-agents, writing-skills | https://github.com/obra/superpowers (`skills/<name>`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (2026-12-11) | MIT, Copyright (c) Jesse Vincent — `.claude/licenses/obra_superpowers_LICENSE` | none |
| frontend-design, canvas-design, theme-factory, brand-guidelines, web-artifacts-builder, webapp-testing, skill-creator, mcp-builder | https://github.com/anthropics/skills (`skills/<name>`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` (2026-12-04) | Apache-2.0, Copyright Anthropic, PBC — `.claude/licenses/anthropics_skills_LICENSE-Apache-2.0.txt` (each skill folder also keeps its own `LICENSE.txt`) | `canvas-design/canvas-fonts/` (5.5 MB of fonts) left out; a README in that folder says where to get them |
| security-audit | https://github.com/cloudflare/security-audit-skill (`skills/security-audit`) | `b76cf16b6b6b9d386f37ca15dbc8b4d292c9a7f6` (2026-12-09) | MIT, Copyright (c) Cloudflare, Inc. — `.claude/licenses/cloudflare_security-audit-skill_LICENSE` | none |
| craft-anything-workflow, craft-anything-builder | This account's own Claude plugins of the same names (no upstream repository; the skill text describes the Craft Anything loop of https://github.com/storytold/craft-anything, forked as ADD Craft at https://github.com/DanielPierre2023/craft-anything, MIT OR Apache-2.0, `bcbabbd3d5585234626a46a8e1a18530ffe5fd68`, 2026-12-21, v0.7.0) | SKILL.md sha256 `6a35666c…` (workflow), `2ce06b58…` (builder), copied 2026-12-22 | the project's own; no third-party license applies | none (the fork's CLI is `add-craft-cli`; the skill text says `craft-anything-cli`) |

The other repositories listed in `.claude-plugin/marketplace.json` (claude-code-security-review,
impeccable, hallmark, gstack, claude-mem, OpenMausBot, awesome-claude-code) are **not**
vendored: install them through the marketplace when needed. `awesome-claude-code` is
CC BY-NC-ND 4.0 and must not be copied into this repository.

`tests/test_vendored_skills.py` checks that every skill `CLAUDE.md` names exists here
with its `SKILL.md`, that the three license files are present, and that this table
lists every vendored skill (twenty-one), so the project guide cannot drift from the
repository again.

Updating a pack: clone the source at the commit you want, replace the skill folder,
update the pinned commit above, run the test.
