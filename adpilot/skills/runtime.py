"""The agent loop that runs a skill: prompt -> one JSON action -> execute -> repeat.

Per step the LLM (AdPilot's failover router) sees the system prompt (role, action shapes,
rules, skill and tool indexes), the loaded playbooks in full, the brief, the brand, and the
transcript so far, and returns one action. The runtime executes it, appends the result to the
transcript and loops, until the agent delivers, fails, asks the user (job sleeps), hits the
step limit, or is cancelled.

Money is gated here, not in the prompt: every paid tool call is estimated against the job's
``max_credits`` budget before it runs, the trial's video block is enforced, and what a call
actually consumed is metered on the account. ``dry_run`` jobs preview every generation for
free and still walk the whole playbook — the way to test a skill end to end without a key.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

from .. import accounts, media
from ..config import load_brands
from ..providers.llm import get_llm
from . import jobs
from .loader import SkillError, get_skill, read_reference, skill_index
from .prompts import SYSTEM, USER_TEMPLATE
from .tools import TOOL_NAMES, Workspace, brand_markdown, run_tool, tool_index

_log = logging.getLogger("adpilot.skills")

MAX_RESULT_CHARS = 6_000        # a tool result as the agent sees it in the transcript
MAX_REFERENCE_CHARS = 16_000
RECENT_FULL = 14                # transcript entries kept in full; older ones are summarised
MAX_AUTO_APPROVALS = 12
MAX_MALFORMED = 3
AUTO_REPLY = ("[auto-approved] The user asked not to be interrupted: treat this as approval of your "
              "recommendation and continue with the skill's next step.")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.M)


class Runtime:
    def __init__(self, rec: dict, *, router=None):
        self.rec = rec
        self.job_id = rec["id"]
        self.account = rec["account"]
        self.mode = rec.get("mode") or {}
        self.router = router
        self.brand = self._load_brand()
        self.ws = Workspace(jobs.job_root(self.job_id), jobs.brand_dir(self.account, rec.get("brand"))).ensure()
        self._seed_company()
        self._system: Optional[str] = None

    # --- setup ---------------------------------------------------------------- #
    def _load_brand(self):
        slug = self.rec.get("brand")
        if not slug:
            return None
        try:
            return load_brands(account_id=self.account).get(slug)
        except Exception:
            return None

    def _seed_company(self) -> None:
        """``company/brand.md`` from the AdPilot profile, written once (skills may enrich it)."""
        p = self.ws.company / "brand.md" if self.ws.company else None
        if p is not None and not p.exists():
            try:
                p.write_text(brand_markdown(self.brand), encoding="utf-8")
            except OSError:
                pass

    def system_prompt(self) -> str:
        if self._system is None:
            self._system = SYSTEM.replace("{skill_index}", skill_index()).replace("{tool_index}", tool_index())
        return self._system

    # --- prompt --------------------------------------------------------------- #
    def _skills_block(self) -> str:
        parts = []
        for name in self.rec.get("loaded_skills") or []:
            try:
                s = get_skill(name)
            except SkillError:
                continue
            parts.append(f"### Skill `{s.name}`\n(references: {', '.join(s.references) or 'none'}; "
                         f"scripts: {', '.join(s.scripts) or 'none'})\n\n{s.body}")
        return "\n\n".join(parts) or "(none loaded)"

    def _transcript_block(self) -> str:
        entries = self.rec.get("transcript") or []
        if not entries:
            return "(nothing yet — this is the first step)"
        cut = max(0, len(entries) - RECENT_FULL)
        rows = []
        for i, e in enumerate(entries):
            role, content = e.get("role"), e.get("content")
            text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            if i < cut and len(text) > 400:
                text = text[:400] + f" … [{len(text) - 400} more chars; re-read the file if you need it]"
            rows.append(f"**{role}** ({e.get('kind', '')}):\n{text}")
        return "\n\n".join(rows)

    def _inputs_block(self) -> str:
        rows = [f"- {k}: {v}" for k, v in (self.rec.get("inputs") or {}).items() if v not in (None, "")]
        files = self.ws.list_files("inputs").get("files") or []
        rows += [f"- attached file: `{f['path']}` ({f['size_bytes']} bytes)" for f in files]
        return "\n".join(rows) or "(none)"

    def user_prompt(self) -> str:
        mode = []
        if self.mode.get("dry_run"):
            mode.append("DRY-RUN MODE: every generation is a free preview (dry_run) — still follow every step.")
        if self.mode.get("auto_approve"):
            mode.append("The user does not want to be interrupted: at each approval point state your choice "
                        "in one line and carry on (ask_user is answered automatically).")
        if self.rec.get("language"):
            mode.append(f"Write for the user in: {self.rec['language']}.")
        brand_md = brand_markdown(self.brand) if self.brand is not None else "(no brand selected — ask the user or work from the brief)"
        return USER_TEMPLATE.format(
            skill=self.rec["skill"], mode=" ".join(mode), max_credits=self.mode.get("max_credits", 0),
            credits_used=self.rec.get("credits_used", 0), step=self.rec.get("step", 0) + 1,
            max_steps=self.mode.get("max_steps", 60), brief=self.rec.get("brief") or "(empty)",
            inputs=self._inputs_block(), brand=brand_md, skills=self._skills_block(),
            transcript=self._transcript_block())

    # --- transcript ----------------------------------------------------------- #
    def _add(self, role: str, kind: str, content: Any) -> None:
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        if len(content) > MAX_RESULT_CHARS and kind not in ("reference", "user"):
            content = content[:MAX_RESULT_CHARS] + f" … [truncated {len(content) - MAX_RESULT_CHARS} chars]"
        self.rec.setdefault("transcript", []).append({"role": role, "kind": kind, "content": content, "at": jobs._now()})

    # --- LLM ------------------------------------------------------------------ #
    def next_action(self) -> dict:
        if self.router is None:
            raise RuntimeError("no LLM provider is configured (set ADPILOT_LLM_CHAIN and a key)")
        raw = self.router.chat_json(self.system_prompt(), self.user_prompt(), max_tokens=3000)
        return self._coerce(raw)

    @staticmethod
    def _coerce(raw: Any) -> dict:
        if isinstance(raw, str):
            raw = json.loads(_FENCE.sub("", raw.strip()))
        if isinstance(raw, list) and raw and isinstance(raw[0], dict):
            raw = raw[0]
        if not isinstance(raw, dict) or not isinstance(raw.get("action"), str):
            raise ValueError("the reply was not a JSON object with an \"action\" field")
        return raw

    # --- actions -------------------------------------------------------------- #
    def _budget_check(self, tool: str, args: dict) -> Optional[dict]:
        est = media.estimate(tool, args) if tool in media.PAID_TOOLS and not self.mode.get("dry_run") else 0
        budget = int(self.mode.get("max_credits") or 0)
        used = int(self.rec.get("credits_used") or 0)
        if est and used + est > budget:
            return {"ok": False, "error": "budget_exceeded",
                    "hint": f"this call could cost {est} credits; {budget - used} of the job's {budget} remain. "
                            "Ask the user to raise the budget or make fewer / shorter assets."}
        acct = accounts.get_or_create(self.account)
        if tool == "video_generate" and not self.mode.get("dry_run") and not accounts.video_allowed(acct):
            return {"ok": False, "error": "video_not_allowed",
                    "hint": "video isn't available on this account's plan (trial). Deliver the stills and script, "
                            "and tell the user video needs a paid plan."}
        if est and accounts.hard_capped(acct):
            rem = accounts.remaining_credits(acct)
            if rem is not None and est > rem:
                return {"ok": False, "error": "insufficient_credits",
                        "hint": f"the account has {rem} credits left and this call needs {est}. Tell the user."}
        return None

    def do_tool(self, action: dict) -> None:
        tool = str(action.get("tool") or "")
        args = action.get("args") if isinstance(action.get("args"), dict) else {}
        call = {"tool": tool, "args": _compact(args)}
        if tool not in TOOL_NAMES:
            self._add("tool", tool or "?", {"call": call, "result": {
                "ok": False, "error": "unknown_tool", "hint": f"{tool!r} is not a tool. Tools: {', '.join(TOOL_NAMES)}"}})
            return
        blocked = self._budget_check(tool, args)
        if blocked:
            self._add("tool", tool, {"call": call, "result": blocked})
            return
        res = run_tool(tool, args, self.ws, brand=self.brand, dry_run=bool(self.mode.get("dry_run")))
        cost = media.charge_for(tool, args, res) if tool in media.PAID_TOOLS else 0
        if cost:
            self.rec["credits_used"] = int(self.rec.get("credits_used") or 0) + cost
            try:
                accounts.meter(self.account, cost, note=f"skill {self.rec['skill']} {tool}")
            except Exception:
                pass
            if isinstance(res, dict):
                res = {**res, "_credits": cost}
        self._add("tool", tool, {"call": call, "result": res})

    def do_load_skill(self, action: dict) -> None:
        name = str(action.get("name") or "")
        try:
            s = get_skill(name)
        except SkillError as e:
            self._add("system", "load_skill", {"ok": False, "error": str(e)})
            return
        if s.name not in self.rec["loaded_skills"]:
            self.rec["loaded_skills"].append(s.name)
        self._add("system", "load_skill", {"ok": True, "loaded": s.name,
                                           "hint": "its playbook is now in 'Loaded skills' above — follow it"})

    def do_read_reference(self, action: dict) -> None:
        try:
            s = get_skill(str(action.get("skill") or self.rec["skill"]))
            text = read_reference(s, str(action.get("path") or ""))
        except SkillError as e:
            self._add("system", "reference", {"ok": False, "error": str(e)})
            return
        if len(text) > MAX_REFERENCE_CHARS:
            text = text[:MAX_REFERENCE_CHARS] + " … [truncated]"
        self._add("system", "reference", f"## {s.name}/{action.get('path')}\n\n{text}")

    def do_ask_user(self, action: dict) -> bool:
        """True when the job must pause."""
        msg = str(action.get("message") or "").strip() or "The producer needs your input."
        options = [str(o)[:120] for o in (action.get("options") or []) if o][:6]
        self._add("assistant", "question", msg)
        if self.mode.get("auto_approve") and int(self.rec.get("auto_approvals") or 0) < MAX_AUTO_APPROVALS:
            self.rec["auto_approvals"] = int(self.rec.get("auto_approvals") or 0) + 1
            self._add("user", "auto_reply", AUTO_REPLY)
            return False
        self.rec["pending_question"] = {"message": msg, "options": options, "at": jobs._now()}
        self.rec["status"] = "awaiting_input"
        return True

    def do_deliver(self, action: dict) -> None:
        assets, missing = [], []
        for a in (action.get("assets") or []):
            if not isinstance(a, str) or not a.strip():
                continue
            a = a.strip()
            if a.startswith(("http://", "https://")):
                assets.append(a)
            elif self.ws.exists(a):
                assets.append(a.replace("\\", "/").lstrip("./"))
            else:
                missing.append(a)
        self.rec["assets"] = assets
        self.rec["result"] = {"summary": str(action.get("summary") or "").strip(),
                              "next_steps": [str(x) for x in (action.get("next_steps") or [])][:10],
                              "missing_assets": missing}
        self.rec["status"] = "done"
        self.rec["finished_at"] = jobs._now()
        self._add("assistant", "deliver", self.rec["result"]["summary"])

    def do_fail(self, action: dict) -> None:
        self.rec["status"] = "failed"
        self.rec["error"] = str(action.get("reason") or "the skill could not continue")[:600]
        self.rec["finished_at"] = jobs._now()
        self._add("assistant", "fail", self.rec["error"])

    # --- loop ----------------------------------------------------------------- #
    def step(self) -> bool:
        """One agent turn. Returns False when the loop must stop (done/failed/paused)."""
        try:
            action = self.next_action()
        except (ValueError, json.JSONDecodeError) as e:
            self.rec["malformed"] = int(self.rec.get("malformed") or 0) + 1
            if self.rec["malformed"] >= MAX_MALFORMED:
                self.rec["status"], self.rec["error"] = "failed", f"the model kept returning invalid actions: {e}"
                self.rec["finished_at"] = jobs._now()
                return False
            self._add("system", "format_error", f"Your last reply was not a valid action ({e}). Return exactly one JSON object.")
            return True
        kind = action.get("action")
        if action.get("thought"):
            self._add("assistant", "thought", str(action["thought"])[:1500])
        if kind == "tool":
            self.do_tool(action)
        elif kind == "load_skill":
            self.do_load_skill(action)
        elif kind == "read_reference":
            self.do_read_reference(action)
        elif kind == "ask_user":
            return not self.do_ask_user(action)
        elif kind == "deliver":
            self.do_deliver(action)
            return False
        elif kind == "fail":
            self.do_fail(action)
            return False
        else:
            self._add("system", "format_error", f"unknown action {kind!r}; use tool / load_skill / read_reference / ask_user / deliver / fail")
        return True


def _compact(args: dict, limit: int = 1500) -> Any:
    """The call's args as logged in the transcript — whole when short, else a cut string."""
    s = json.dumps(args, ensure_ascii=False)
    return args if len(s) <= limit else s[:limit] + "…"


def run_job(job_id: str, *, router=None) -> dict:
    """Drive a job until it pauses or ends. Safe to call again on a resumed job."""
    from .. import secrets as _secrets

    rec = jobs.load(job_id)
    if rec.get("status") not in ("queued", "running"):
        return rec
    if jobs.cancel_requested(job_id):
        rec["status"], rec["finished_at"] = "cancelled", jobs._now()
        jobs.forget(job_id)
        return jobs.save(rec)
    rec["status"] = "running"
    rec["error"] = None
    jobs.save(rec)
    acct = accounts.get_or_create(rec["account"])
    # The tenant's own LLM key (BYOK) serves their copy/decisions — per thread, reset after.
    tok = _secrets.set_key_overrides(accounts.env_key_overrides(acct))
    try:
        router = router or get_llm(configs=jobs.take_llm_configs(job_id))
        rt = Runtime(rec, router=router)
        max_steps = int(rec.get("mode", {}).get("max_steps") or 60)
        while True:
            if jobs.cancel_requested(job_id):
                rec["status"], rec["finished_at"] = "cancelled", jobs._now()
                rec["pending_question"] = None
                break
            if int(rec.get("step") or 0) >= max_steps:
                rec["status"], rec["error"] = "failed", f"stopped after {max_steps} steps without delivering"
                rec["finished_at"] = jobs._now()
                break
            rec["step"] = int(rec.get("step") or 0) + 1
            try:
                go_on = rt.step()
            except Exception as e:     # LLM outage etc.
                _log.warning("skill job %s step %s failed: %s", job_id, rec["step"], e)
                rec["status"], rec["error"] = "failed", f"{type(e).__name__}: {str(e)[:300]}"
                rec["finished_at"] = jobs._now()
                break
            jobs.save(rec)
            if not go_on:
                break
    finally:
        _secrets.reset_key_overrides(tok)
        if rec.get("status") not in ("running", "queued", "awaiting_input"):
            jobs.forget(job_id)          # finished: drop its in-memory LLM configs and cancel flag
        jobs.save(rec)
    return rec
