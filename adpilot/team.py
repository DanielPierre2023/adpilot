"""Team permission rules and the per-account audit log.

Delegation inside an account follows three rules (audit finding SEC1-09):

* A grantor may only grant permissions it holds itself (a subset of its own).
* Nobody edits their own permissions, and a non-owner may only change or remove a
  member whose current permissions are all held by the grantor (no demoting or
  removing someone more powerful).
* ``members.manage`` (delegating the team) is granted by the account owner only.

The account owner and a platform admin hold every permission. Every grant, change
and removal is written to the ``audit_log`` collection of the account.

    team.check_grant(actor, target_or_None, perms)   # raises TeamError (403)
    team.check_remove(actor, target)                 # raises TeamError (403)
    team.audit(account_id, actor, "member.permissions", target=uid, before=[..], after=[..])
    team.list_audit(account_id, limit=200)
"""
from __future__ import annotations

import secrets
import time
from typing import Iterable, Optional

AUDIT = "audit_log"
OWNER_ONLY_GRANTS = frozenset({"members.manage"})


class TeamError(Exception):
    status_code = 403

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def _all_perms() -> tuple:
    from .auth import PERMISSIONS

    return tuple(PERMISSIONS)


def is_owner(user: Optional[dict]) -> bool:
    u = user or {}
    return bool(u.get("platformAdmin") or u.get("role") == "owner" or u.get("bootstrap"))


def effective_perms(user: Optional[dict]) -> set:
    """The permissions a user actually holds (owner / admin: all of them)."""
    if is_owner(user):
        return set(_all_perms())
    return {p for p in ((user or {}).get("permissions") or []) if p in _all_perms()}


def clean_perms(perms: Optional[Iterable]) -> list:
    known = _all_perms()
    out: list = []
    for p in perms or []:
        if isinstance(p, str) and p in known and p not in out:
            out.append(p)
    return out


def check_grant(actor: Optional[dict], target: Optional[dict], perms: Iterable) -> list:
    """Validate that ``actor`` may give ``target`` (None = a new member) exactly
    ``perms``. Returns the cleaned list; raises TeamError otherwise."""
    wanted = clean_perms(perms)
    if target is not None and actor and target.get("id") and target.get("id") == actor.get("id") \
            and not (actor or {}).get("platformAdmin"):
        raise TeamError("you can't change your own permissions")
    if is_owner(actor):
        return wanted
    held = effective_perms(actor)
    owner_only = [p for p in wanted if p in OWNER_ONLY_GRANTS]
    if owner_only:
        raise TeamError("only the account owner can grant " + ", ".join(owner_only))
    beyond = [p for p in wanted if p not in held]
    if beyond:
        raise TeamError("you can only grant permissions you hold yourself (not " + ", ".join(beyond) + ")")
    if target is not None:
        current = set(clean_perms(target.get("permissions")))
        if not current <= held:
            raise TeamError("this member holds permissions you don't have; ask the account owner")
    return wanted


def check_remove(actor: Optional[dict], target: dict) -> None:
    if actor and target.get("id") == actor.get("id") and not is_owner(actor):
        raise TeamError("you can't remove yourself; ask the account owner")
    if is_owner(actor):
        return
    held = effective_perms(actor)
    if not set(clean_perms(target.get("permissions"))) <= held:
        raise TeamError("this member holds permissions you don't have; ask the account owner")


def _actor_ref(actor: Optional[dict]) -> dict:
    a = actor or {}
    return {"id": str(a.get("id") or "")[:64], "email": str(a.get("email") or "")[:200],
            "kind": str(a.get("kind") or "user")[:20]}


def audit(account_id: Optional[str], actor: Optional[dict], action: str, *, target: str = "",
          before=None, after=None, detail: str = "") -> Optional[dict]:
    """Append an audit entry (best effort: a failed write is logged, never raised)."""
    from .store import get_store

    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tsEpoch": time.time(),
           "action": action[:64], "actor": _actor_ref(actor), "target": str(target)[:128],
           "before": before, "after": after, "detail": str(detail)[:500]}
    try:
        return get_store().put_record(AUDIT, f"{int(time.time()*1000):013d}-{secrets.token_hex(4)}",
                                      rec, account_id or "default")
    except Exception as e:  # pragma: no cover - depends on the store
        import logging

        logging.getLogger("adpilot.team").error("audit write failed (%s): %s", action, e)
        return None


def list_audit(account_id: Optional[str], limit: int = 200) -> list:
    from .store import get_store

    try:
        rows = get_store().list_records(AUDIT, account_id or "default", limit=max(1, min(int(limit), 1000)))
    except Exception:
        return []
    return sorted(rows, key=lambda r: r.get("tsEpoch") or 0, reverse=True)
