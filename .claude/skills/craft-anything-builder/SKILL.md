---
name: "craft-anything-builder"
description: "Build or rebuild apps, websites, games and programs with Craft Anything (rebuild_* tools / craft-anything-cli rebuild): plan, start, steer, check and finish a project."
---

# Craft Anything: building your own apps and programs

Craft Anything (github.com/storytold/craft-anything, Rust, MIT/Apache-2.0, **early alpha**) runs a
local coding agent (Claude Code first) through four steps: **Study → Build → Check → Ready**. It
can build something new from a description, recreate a website/app/game you own or may examine,
or edit an existing codebase. This skill covers the *building* side. The bundled
`craft-anything` skill (installed by `craft-anything-cli setup`) covers evidence-first
investigation; use that one when the job is "find out how X works", not "make X".

## Working rules

- **Plan first, then get an explicit yes before `rebuild_start`.** A build runs a coding agent that
  writes files, installs packages and spends the user's Claude usage. Show the plan (table below),
  challenge weak choices with reasons, and wait for approval.
- **Run things yourself.** If the tools or the CLI are available, call them; don't hand the user
  commands. The only hand-offs are what only they can do: installing the app/CLI, `claude auth
  login`, approving cards in the desktop app, and anything that needs their secret keys.
- **Trust the live tool list over this file.** The project moves fast; check the schema
  (`craft-anything-cli <tool> --help` or the MCP schema) before relying on a parameter.
- **Never claim a build works until a check or a run says so.** Report the check's numbers and its
  mismatch list, not an impression.

## 0. Make sure it can run

It must run on the machine where the CLI and `claude` are installed (the user's computer, via
Claude Code or the desktop app), not in a cloud sandbox without them.

1. If `rebuild_start` and the `project_*` tools are in the tool list, skip to step 1.
2. Otherwise run `craft-anything-cli doctor`. It reports the install, coding agents, engines and
   the MCP registration. If Claude Code isn't signed in, ask the user to run `claude auth login`
   (Craft Anything never handles credentials).
3. To register the MCP server: `craft-anything-cli setup --dry-run`, show the plan, apply only
   after the user agrees. **If the existing entry's args already end in `--all-tools`, don't run
   `setup --yes`.** It would drop that flag. The app needs a restart after setup.
4. The rebuild tools are in the `projects` toolset. If they're missing over MCP, call
   `list_toolsets` / `enable_toolset`, or the CLI fallback `craft-anything-cli rebuild …`.

## 1. Plan the build (show this, get a yes)

| Decision | Options | Default / guidance |
|---|---|---|
| **Target** | a URL, an absolute path to an app/game/file, or `-` for none | `-` for an original app built from a description. Recreating needs software the user owns or may examine. |
| **Request** | plain words: what to make and how it should behave | Be specific: pages, features, data, behaviour, what "done" means. |
| **Folder** | new project in the projects folder (`Documents/Craft Anything`), `projects_dir`, `project_folder` (with `existing: edit` or `start_from` if it has files), or `project` to continue one | Use `existing: edit` to work on an existing codebase in place. |
| **Stack** (`build_with`) | an engine id (`unity`, `unreal`, `godot`, `rust`) or a stack's full name: React + TypeScript (Vite), Next.js + TypeScript, Plain HTML and CSS, Electron, Python, Go, C# (.NET), Java, Rust (console), Rust + macroquad, Rust + egui (eframe), Bevy, Phaser, Godot, Unity, Unreal Engine, Builder's choice | Name the stack the result has to live in. Otherwise it's picked from the request and target. New projects only. |
| **Mode** | Clean room (default: works only from what's visible, like screenshots, layout, colours and text) or Deep (`--deep`: reads code, files and page JS) | Clean room for anything third-party. Deep only for the user's own software. It's a policy, not an OS sandbox. |
| **Rounds** | refinement rounds after the first build | CLI default 2, app up to 6. More rounds use more of the user's Claude plan. |
| **Reference pictures** | `pictures`: absolute image paths, copied to `reference/` | Use these for mockups or a look the user wants. |
| **Assets** | `generate_assets` (games; needs the user's fal.ai key, uses the project budget) | Off unless asked. |
| **Backend** | `backend`: an enabled backend from `ai list`, or e.g. `Claude Code` | Claude Code is the only builder verified live. Others (Codex, Copilot, Grok, Kimi, ACP agents) are partial or untested. |
| **Approvals** | per kind via `project_approvals_set`: `web`, `commands`, `outside_files`, `publish`, `delete_outside`, `system`, `other_tools` → `allow` / `ask` / `refuse` | Set `publish` and `delete_outside` to `refuse` and `commands` to `ask` unless the user wants otherwise. |
| **Questions** | `project_questions_set`: `ask` (shown to the person) or `decide` | `ask` when the user is present. |

Push back on a vague request, a stack that doesn't fit the deployment target, or Deep mode on
software the user doesn't own.

## 2. Start

MCP: `rebuild_start` with `request`, `target`, and the options above. If it returns
`consent_required`, explain what it will do and ask. Never work around it.

CLI equivalents (run them yourself):

```sh
craft-anything-cli rebuild - "A snake game in Rust" --build-with rust --rounds 1
craft-anything-cli rebuild https://example.com "Recreate this website" --clean-room
craft-anything-cli rebuild - "Add a contact form" --project-folder "<folder>" --existing edit
craft-anything-cli rebuild - "Make the header blue" --continue-in "<project folder>"
craft-anything-cli rebuild - "" --continue-in "<project folder>" --resume   # carry on a paused run
```

`--unattended` answers questions with the first choice and **refuses** approvals. Use it only when
the user asked for a hands-off run. Up to `build.parallel` (default 2) builds run at once and the
rest queue.

## 3. Follow and steer

- `rebuild_status`: running/queued, status, latest check, waiting questions.
- `project_show`: steps, plan, inbox items with their ids.
- `rebuild_activity_show`: line-by-line log of commands, files and output (`limit`, `offset`).
- `project_inbox_answer`: answer a waiting question or approval by id. Bring each one to the user
  in plain words unless they said to decide. Never approve a `publish`, a delete outside the project
  or a system change on your own.
- `rebuild_note`: add something to a running build (picked up at its next step).
  `rebuild_note_withdraw` takes back an unread note.
- `rebuild_question_ask`: ask about the build without changing anything ("why this engine?").
- `rebuild_stop`: pause, keeping the work. To change things after a run ends, start a follow-up
  with `rebuild_start` + `project` instead of a note.

## 4. Check and finish

- `rebuild_check`: compare the build with the original (websites at three screen widths; games by
  their self-test; apps by their runs). Report how alike it is and what still doesn't match.
- With no target (`-`), check against the request: run or preview it and go through each
  requirement.
- `project_preview` (website), `project_play` (game), `project_open_folder`.
- `project_pin_create`: keep a known-good build before risky follow-ups. `project_pins_list` /
  `project_pin_open` to go back.
- `project_build_finish`: call it done when the user agrees.

Project folder layout: `craft.json` (request, target, status, history), `capture/` (what was
recorded from the target), `reference/` (pictures), `app/` (**the generated project, the
deliverable**), `checks/`, `investigation.cany/` (evidence), `inbox/` (open questions).

When handing over, give the path of `app/`, the stack, how to run it, the last check's result, and
what's still open.

## Safety and limits

- **Responsible use:** only software the user owns or may examine. It never bypasses DRM, logins or
  anti-cheat. Don't copy logos, photos or text unless the user owns them or has permission.
- **Installing dependencies runs code.** npm install scripts, Rust build scripts and Python source
  packages run on the user's machine. Don't choose "always allow" for `npm` unless the user trusts
  the dependencies. Suggest `npm install --ignore-scripts` where it fits.
- The approver allows edits inside `app/` and a fixed list of build commands, and refuses dev
  servers (they never exit). Use `project_preview` instead of `npm run dev`.
- With "commands: allow" (Auto mode's default) the builder runs with the user's permissions. The
  approval rules raise the bar but aren't a wall.
- The Flatpak build can't open a browser, so it can't study websites. Use another package for
  website targets.
- Building with API-key backends (instead of a local coding agent) isn't finished yet. Those
  backends answer questions and analyse targets.
- Alpha software: if a tool errors, read its `remediation`, check `rebuild_activity_show`, and tell
  the user plainly what failed. Don't retry the same call blindly.