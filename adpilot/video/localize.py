"""Timed text, commercial checks and clip selection. No network or provider access."""
from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Language = Literal["en", "ro", "de", "el", "fr"]
MAX_CUES = 300
MAX_MS = 30 * 60 * 1000


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def plain(s):
    if any(unicodedata.category(c) in {"Cc", "Cs"} and c not in "\n\t" for c in s):
        raise ValueError("Invalid control character")
    return " ".join(unicodedata.normalize("NFC", s).split())


class Cue(Strict):
    start: int = Field(ge=0, lt=MAX_MS, strict=True)
    end: int = Field(gt=0, le=MAX_MS, strict=True)
    source: str = Field(min_length=1, max_length=400)
    text: str = Field(max_length=400, default="")
    spoken: str = Field(max_length=400, default="")

    @model_validator(mode="after")
    def clean(self):
        if self.end - self.start < 200:
            raise ValueError("Each line needs at least 200 ms")
        self.source, self.text, self.spoken = map(plain, (self.source, self.text, self.spoken))
        if not self.source:
            raise ValueError("Missing source")
        return self


class Track(Strict):
    language: Language
    target: Language
    cues: list[Cue] = Field(min_length=1, max_length=MAX_CUES)

    @model_validator(mode="after")
    def timeline(self):
        if any(a.end > b.start for a, b in zip(self.cues, self.cues[1:])):
            raise ValueError("Lines must be ordered and cannot overlap")
        if sum(len(c.source + c.text + c.spoken) for c in self.cues) > 90000:
            raise ValueError("Split this transcript into smaller sections")
        return self


_STAMP = r"(?:(?:\d{2}):)?[0-5]\d:[0-5]\d[.,]\d{3}"


def millis(value):
    h, m, s, ms = ([0] + list(map(int, re.split("[:,.]", value))))[-4:]
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def parse(raw):
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw:
        raise ValueError("Empty subtitle file")
    parts = re.split(r"\n[ \t]*\n+", raw)
    if re.fullmatch(r"WEBVTT(?:[ \t][^\n]*)?", parts[0]):
        parts.pop(0)
    if not 1 <= len(parts) <= MAX_CUES:
        raise ValueError("Import 1–300 plain SRT or WebVTT cues")
    cues = []
    for i, block in enumerate(parts, 1):
        lines = block.splitlines()
        if lines and "-->" not in lines[0]:
            lines.pop(0)
        match = re.fullmatch(fr"({_STAMP})\s+-->\s+({_STAMP})", lines[0].strip()) if lines else None
        if not match or len(lines) < 2:
            raise ValueError(f"Check the timestamp and text of line {i}")
        text = plain(html.unescape(re.sub(r"</?(?:b|i|u)>", "", " ".join(lines[1:]))))
        cues.append(Cue(start=millis(match[1]), end=millis(match[2]), source=text))
    return Track(language="en", target="en", cues=cues).cues


def stamp(ms, vtt):
    sec, frac = divmod(ms, 1000)
    return f"{sec//3600:02}:{sec//60%60:02}:{sec%60:02}{'.' if vtt else ','}{frac:03}"


def subtitles(cues, vtt=False, bilingual=False, offset=0):
    out = ["WEBVTT\n\n"] if vtt else []
    for i, c in enumerate(cues, 1):
        line = html.escape(c.text, quote=False)
        if bilingual and c.source != c.text:
            line = html.escape(c.source, quote=False) + "\n" + line
        out.append(f"{i}\n{stamp(c.start-offset, vtt)} --> {stamp(c.end-offset, vtt)}\n{line}\n\n")
    return "".join(out)


# Compare concepts across languages. Unknown/ambiguous terms still need a human review.
_GROUPS = {
    "negative": r"nu|niciodată|fără|not|doesn't|don't|never|no|without|kein(?:e|en|er|em|es)?|nicht|ohne|δεν|δε|χωρίς|μην|όχι|pas|sans|hors|zzgl|exclude[ds]?|excluding|excl|exclus(?:ă)?|exklusive|εκτός",
    "vat": r"tva|vat|mwst|mehrwertsteuer|φπα|ust",
    "monthly": r"monthly|(?:per|a|each)\s+month|pe lună|lunar(?:ă)?|monatlich|pro monat|im monat|τον μήνα|ανά μήνα|μηνιαίως|par mois|mensuel",
    "yearly": r"annually|yearly|(?:per|a|each)\s+year|pe an|anual(?:ă)?|jährlich|pro jahr|im jahr|τον χρόνο|ανά έτος|ετησίως|par an|annuel",
    "day": r"days?|zil[eă]|zi|tag(?:e|en)?|ημέρ(?:α|ες)|jours?",
    "free": r"free|gratuit(?:ă|e)?|gratis|kostenlos|δωρεάν|offert",
    "until": r"until|expires?|până|expiră|bis|λήγει|έως|jusqu['’]au|expire",
    "only": r"only|doar|numai|nur|ausschließlich|μόνο|seulement|uniquement",
    "discount": r"reducere|discount|rabatt|έκπτωση|remise",
}
_MONEY = {"€": "eur", "$": "usd", "£": "gbp", "lei": "ron", "euro": "eur", "euros": "eur"}


_NUMBER = r"\d+(?:[.,]\d+)?"
_UNIT = r"[€$£%]|(?<![^\W\d])(?:eur|euros?|lei|ron|usd|gbp)(?![^\W\d])"
_PRICE = re.compile(fr"({_UNIT})\s*({_NUMBER})|({_NUMBER})\s*({_UNIT})")


def facts(text):
    folded = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    numbers = Counter(Decimal(x.replace(",", ".")) for x in re.findall(_NUMBER, folded))
    units = Counter(_MONEY.get(x, x) for x in re.findall(_UNIT, folded))
    amounts = Counter()
    for prefix, after, before, suffix in _PRICE.findall(folded):
        unit = prefix or suffix
        amounts[_MONEY.get(unit, unit), Decimal((before or after).replace(",", "."))] += 1
    return {"amount": numbers, "currency / %": units, "price / discount": amounts,
            **{name: len(re.findall(r"\b(?:" + pat.casefold() + r")\b", folded)) for name, pat in _GROUPS.items()}}


def audit(cue):
    if not cue.text:
        return ["translation required"]
    original = facts(cue.source)
    result = set()
    for line in {cue.text, cue.spoken or cue.text}:
        current = facts(line)
        result.update(k for k in original if original[k] != current[k])
    return sorted(result)


def candidates(cues):
    """Choose complete sentences, preserving the adjacent text for human review."""
    ranked = []
    # Each cue appears in many overlapping windows. Check it once per request.
    has_terms = [any(facts(c.source).values()) for c in cues]
    invalid = [bool(audit(c)) for c in cues]
    for i, first in enumerate(cues):
        if i and not re.search(r"[.!?…]$", cues[i-1].source):
            continue
        for j in range(i, min(i + 60, len(cues))):
            if invalid[j]:
                break  # Every longer candidate from this start also contains this line.
            last = cues[j]
            length = last.end - first.start
            if length > 30000:
                break
            if length < 15000 or not re.search(r"[.!?…]$", last.source):
                continue
            # Keep qualifying price or offer terms beside the claim they qualify.
            if (i and has_terms[i-1]) or (j+1 < len(cues) and has_terms[j+1]):
                continue
            hook = "?" in first.source
            score = 5 * hook + min(j-i+1, 6) - abs(22000-length)/4000
            ranked.append((score, i, j, hook))
    selected = []
    for _, i, j, hook in sorted(ranked, reverse=True):
        if any(i <= c["last"] and j >= c["first"] for c in selected):
            continue
        selected.append(dict(first=i, last=j, start=cues[i].start, end=cues[j].end,
                             hook=hook, before=cues[i-1].source if i else "",
                             after=cues[j+1].source if j+1 < len(cues) else ""))
        if len(selected) == 3:
            break
    return sorted(selected, key=lambda x: x["start"])


def fit(duration_ms, slot_ms, silence_ms=0):
    if duration_ms <= 0 or slot_ms <= 0:
        raise ValueError("Missing duration")
    window = slot_ms + max(0, min(250, silence_ms-120))
    if duration_ms > window * 1.10:
        raise ValueError("Shorten this spoken line or extend its time window")
    return max(.90, min(1.10, duration_ms / (window if duration_ms > slot_ms else slot_ms))) \
        if duration_ms < slot_ms or duration_ms > window else 1.0
