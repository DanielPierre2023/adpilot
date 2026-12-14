"""Native copy and visual direction for one target market.

One structured LLM call per market transcreates (not translates) the base ad: idiom,
register and references a native copywriter would use, the price in the local format,
the market's mandatory disclaimers, and a visual prompt adapted to local settings and
the season. The brand memory leads the system prompt (the caller passes a router from
``brand_memory.wrap_router``). Without an LLM the base copy is kept and marked
``needs_translation`` (when the language differs) so nothing ships untranslated
silently.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from ..llm_tasks import ask_json, clean, fence
from ..shield import rules
from . import holidays, locales


class Native(BaseModel):
    model_config = ConfigDict(extra="ignore")
    headline: str = Field(min_length=1, max_length=120)
    primary_text: str = Field(min_length=1, max_length=1500)
    description: str = Field("", max_length=300)
    cta: str = Field("", max_length=40)
    visual_prompt: str = Field("", max_length=1200)
    cultural_notes: str = Field("", max_length=600)


SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["headline", "primary_text", "description", "cta", "visual_prompt", "cultural_notes"],
    "properties": {k: {"type": "string"} for k in
                   ("headline", "primary_text", "description", "cta", "visual_prompt", "cultural_notes")},
}

def system_for(language: str) -> str:
    """The council for a market variant: linguist of ``language``, market analyst, copy chief, art."""
    from ..specialists import council

    return council(
        "market", "copy", "linguist", "art", "critic", language=language, story="copy",
        task=("Transcreate the ad for this market as a native senior copywriter and art director would: "
              "write as a native (idiom, register, local references), never word by word; keep every "
              "factual claim, number and offer true to the original; use the local price format given. "
              "Mention a local occasion only if it fits naturally. Write a visual prompt for the image "
              "generator that adapts the original visual to the market (local settings, people, season, "
              "architecture, light) without stereotypes or flags. Add short cultural notes for the brand "
              "team (in English). "
              'Reply with JSON: {"headline","primary_text","description","cta","visual_prompt","cultural_notes"}.'))


SYSTEM = system_for("en")


def _season(d: date) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring", 6: "summer",
            7: "summer", 8: "summer"}.get(d.month, "autumn")


def adapt_visual(base_prompt: str, lc: locales.Locale, today: date) -> str:
    base = clean(base_prompt, 800) or "the product in use"
    return (f"{base}. Setting adapted to {lc.name}: local everyday surroundings and people as found in "
            f"{lc.name}, {_season(today)} season and light; no flags or national stereotypes; any visible text "
            f"in {locales.LANGUAGE_NAMES.get(lc.language, lc.language)}.")


def localise(base: dict, market: str, *, router=None, base_language: str = "en", price: Optional[float] = None,
             price_currency: str = "", categories=(), brand_disclaimers=(), today: Optional[date] = None) -> dict:
    lc = locales.get(market)
    if lc is None:
        raise ValueError("unknown market")
    today = today or date.today()
    soon = holidays.upcoming(lc.market, start=today, days=90)[:6]
    # the price keeps its own currency (no FX conversion): default is the market's currency
    cur = (price_currency or lc.currency).upper()
    price_text = locales.format_money(price, lc.market, currency=cur) if price is not None else ""
    copy = {k: clean(base.get(k), 1500) for k in ("headline", "primary_text", "description", "cta")}
    out: dict = {}
    source = "heuristic"
    if router is not None:
        user = "\n".join([
            f"Target market: {lc.name} ({lc.market}); language: {locales.LANGUAGE_NAMES.get(lc.language)} "
            f"({lc.language}); currency {lc.currency}"
            + (f"; the price reads exactly: {price_text} (write it as given; never convert it to another "
               "currency)" if price_text else ""),
            "Upcoming local occasions: " + (", ".join(f"{h['name']} {h['date']}" for h in soon) or "none"),
            f"Original language: {base_language}. Original ad and visual:",
            fence("ORIGINAL_AD", "\n".join(f"{k}: {v}" for k, v in copy.items() if v) +
                  "\nvisual: " + clean(base.get("visual_prompt"), 800), 5000),
        ])
        reply = ask_json(router, system_for(lc.language), user, Native, max_tokens=1500, schema=SCHEMA)
        if reply is not None:
            out = reply.model_dump()
            source = "llm"
    if not out:
        out = {**copy, "visual_prompt": adapt_visual(base.get("visual_prompt", ""), lc, today), "cultural_notes": ""}
    needs = source != "llm" and (base_language or "en").split("-")[0].lower() != lc.language
    chk = rules.check("\n".join([out.get("headline", ""), out.get("primary_text", "")]), categories=categories,
                      market=lc.market, language=lc.language, extra_disclaimers=brand_disclaimers)
    out["primary_text"] = rules.apply_disclaimers(out.get("primary_text", ""), [d for d in chk["disclaimers"]
                                                                                  if not d["present"]])
    issues = [i for i in chk["issues"] if i.get("fix") != "add_disclaimer"]
    if price_text and cur != lc.currency:
        issues.append({"id": "expand.price_currency", "severity": "medium", "category": "price",
                       "message": f"The price is in {cur}; {lc.name} pays in {lc.currency}. Prices are not "
                                  f"converted: give a {lc.currency} price for this market, or keep {cur} on purpose."})
    return {"market": lc.market, "country": lc.name, "language": lc.language, "currency": lc.currency,
            "price_text": price_text, "price_currency": cur if price_text else "", "copy": out, "holidays": soon,
            "source": source, "needs_translation": needs, "blocked": chk["blocked"], "issues": issues}


def brief_for(result: dict) -> str:
    c = result["copy"]
    lines = [f"Market variant for {result['country']} ({result['market']}), written natively in "
             f"{locales.LANGUAGE_NAMES.get(result['language'], result['language'])}.",
             "Reference copy: " + clean(c.get("headline"), 120) + " — " + clean(c.get("primary_text"), 600)]
    if result.get("price_text"):
        lines.append("Price format: " + result["price_text"])
    if c.get("visual_prompt"):
        lines.append("Visual direction: " + clean(c["visual_prompt"], 800))
    if result.get("holidays"):
        lines.append("Local occasions in the next 90 days: "
                     + ", ".join(f"{h['name']} ({h['date']})" for h in result["holidays"]))
    return "\n".join(lines)
