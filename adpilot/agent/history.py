"""Conversations with the Agent: tenant-scoped records in the ``agent_chats`` collection,
one per brand and account. A record keeps the last turns verbatim and a summary of the
older ones; ``window`` renders what fits a token cap, newest turns first."""
from __future__ import annotations

import re
import secrets
import time
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from ..llm_tasks import clean
from .cards import Card
from .costs import estimate_tokens

COLL = "agent_chats"
CHAT_ID = re.compile(r"^chat[a-f0-9]{24}$")
KEEP_TURNS = 40           # stored verbatim; older ones live on in the summary
SUMMARISE_AFTER = 10      # turns since the last summary before a new one is written
SUMMARY_TOKENS = 300
_TITLE_CAP = 80


def _store():
    from ..store import get_store

    return get_store()


def _acct(aid: Optional[str]) -> str:
    from ..store.records import norm_account

    return norm_account(aid)


def _cid(chat_id: str) -> str:
    if not isinstance(chat_id, str) or not CHAT_ID.match(chat_id):
        raise ValueError("invalid chat id")
    return chat_id


def _now() -> float:
    return time.time()


def start(aid: Optional[str], brand: str, first_message: str) -> dict:
    cid = "chat" + secrets.token_hex(12)
    title = clean(first_message, _TITLE_CAP).strip() or "Conversation"
    rec = {"id": cid, "brand": brand, "title": title, "turns": [], "summary": "", "summarisedAt": 0,
           "updated": _now()}
    return _store().put_record(COLL, cid, rec, _acct(aid))


def get(aid: Optional[str], chat_id: str) -> Optional[dict]:
    return _store().get_record(COLL, _cid(chat_id), _acct(aid))


def list_for(aid: Optional[str], brand: str, limit: int = 50) -> list[dict]:
    rows = _store().list_records(COLL, _acct(aid), where={"brand": brand}, limit=max(1, min(int(limit), 200)))
    out = []
    for r in rows:
        out.append({"id": r.get("id"), "brand": r.get("brand"), "title": r.get("title"),
                    "turnCount": len(r.get("turns") or []), "updated": r.get("updated"),
                    "updatedAt": r.get("updatedAt")})
    return out


def append(aid: Optional[str], chat_id: str, user_text: str, card: Optional[dict]) -> dict:
    """Add the user's turn and, when ``card`` is given, the Agent's reply."""
    chat = get(aid, chat_id)
    if not chat:
        raise KeyError(chat_id)
    turns = list(chat.get("turns") or [])
    now = _now()
    turns.append({"role": "user", "text": clean(user_text, 4000), "at": now})
    if card is not None:
        turns.append({"role": "agent", "card": card, "at": now})
    if len(turns) > KEEP_TURNS:
        turns = turns[-KEEP_TURNS:]
    chat.update({"turns": turns, "updated": now})
    return _store().put_record(COLL, _cid(chat_id), chat, _acct(aid))


def set_summary(aid: Optional[str], chat_id: str, summary: str) -> Optional[dict]:
    chat = get(aid, chat_id)
    if not chat:
        return None
    chat.update({"summary": clean(summary, 1600), "summarisedAt": len(chat.get("turns") or [])})
    return _store().put_record(COLL, _cid(chat_id), chat, _acct(aid))


def delete(aid: Optional[str], chat_id: str) -> bool:
    cid = _cid(chat_id)
    a = _acct(aid)
    s = _store()
    if not s.get_record(COLL, cid, a):
        return False
    s.delete_record(COLL, cid, a)
    return True


def card_text(card: Optional[dict]) -> str:
    """One card as plain text for the history window."""
    if not isinstance(card, dict):
        return ""
    t = card.get("type")
    if t == "text":
        return str(card.get("text") or "")
    if t == "list":
        return str(card.get("title") or "") + ": " + " | ".join(str(i) for i in (card.get("items") or []))
    if t == "draft":
        return str(card.get("title") or "") + " — " + str(card.get("body") or "")
    if t == "action":
        return "(proposed " + str(card.get("action") or "") + ": " + str(card.get("title") or "") + ")"
    if t == "error":
        return "(no answer: " + str(card.get("code") or "") + ")"
    return ""


def window(chat: dict, cap_tokens: int = 1500) -> str:
    """The last turns verbatim within ``cap_tokens``, the summary of older ones first."""
    turns = list((chat or {}).get("turns") or [])
    summary = clean((chat or {}).get("summary") or "", 1600).strip()
    lines: list[str] = []
    used = 0
    if summary:
        head = "SUMMARY OF EARLIER TURNS: " + summary
        used += estimate_tokens(head) + 1
    for t in reversed(turns):
        if t.get("role") == "user":
            line = "USER: " + clean(t.get("text"), 1200)
        else:
            line = "AGENT: " + clean(card_text(t.get("card")), 1200)
        cost = estimate_tokens(line) + 1
        if used + cost > cap_tokens:
            break
        lines.append(line)
        used += cost
    lines.reverse()
    if summary:
        lines.insert(0, "SUMMARY OF EARLIER TURNS: " + summary)
    return "\n".join(lines)


class _Summary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    summary: str = Field(min_length=1, max_length=1600)


_SUM_SYSTEM = ("Summarise this conversation between a brand's team and AdPilot's Agent in at most "
               "120 words: what was asked, what was decided, the names, figures and preferences "
               "to remember. Reply as JSON {\"summary\": \"...\"}.")


def summarise(router, chat: dict) -> str:
    """A fresh summary of the whole chat on the fast model ('' when it cannot be made)."""
    if router is None:
        return ""
    from .engine import ask

    text = window({"turns": chat.get("turns") or [], "summary": chat.get("summary") or ""}, cap_tokens=2500)
    got = ask(router, _SUM_SYSTEM, text, _Summary, max_tokens=SUMMARY_TOKENS, fast=True)
    return got.summary.strip() if got else ""


def needs_summary(chat: dict) -> bool:
    turns = len(chat.get("turns") or [])
    return turns > SUMMARISE_AFTER and turns - int(chat.get("summarisedAt") or 0) >= SUMMARISE_AFTER


__all__ = ["Card", "start", "get", "list_for", "append", "delete", "window", "summarise", "set_summary",
           "needs_summary", "card_text", "COLL", "CHAT_ID"]
