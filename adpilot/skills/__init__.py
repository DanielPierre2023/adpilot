"""The skill runtime — AdPilot's creative production studio.

``skills/`` (repo root) holds 23 playbooks ported from SupercmoHQ/superCMO-skills
(Apache-2.0): how to analyze a brand or a product, research competitor ads, plan a campaign,
write copy and scripts, cast an AI actor, storyboard, and produce image ads, product photos,
UGC / commercial / cartoon videos with voiceover. A playbook is Markdown an LLM follows; the
tools it calls (``image_generate``, ``video_generate``, …) are in :mod:`adpilot.media`.

This package makes them run *inside* AdPilot:

* :mod:`loader`  — reads ``skills/<name>/SKILL.md`` (+ references, scripts) into a registry;
* :mod:`tools`   — the tool surface a run can use: the media tools, a sandboxed workspace
  (``company/`` for the brand's profile, ``files/`` and ``media/`` for the job), ``fetch_file``,
  ``run_script`` for a skill's own scripts, and ``load_skill`` / ``read_reference``;
* :mod:`runtime` — the agent loop: AdPilot's LLM chain reads the brief + the loaded playbooks
  and returns one JSON action per step (call a tool, load a skill, ask the user, deliver);
  the run pauses at the approval checkpoints the playbooks prescribe and meters credits;
* :mod:`jobs`    — persistent job records + the background executor behind the API.
"""
