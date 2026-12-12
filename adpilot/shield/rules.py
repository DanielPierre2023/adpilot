"""Regulated-claims rule packs per category and EU market, plus disclaimer injection.

Categories: ``health``, ``finance``, ``real_estate``, ``alcohol``, ``gambling``,
``crypto``. A rule applies EU-wide (``markets=("EU",)``) or to listed countries
(ISO 3166-1 alpha-2, e.g. ``FR``). Rule kinds:

* ``claim``    — a phrase that regulators or the networks treat as a prohibited or
  high-risk claim (matched case-insensitively on the ad text);
* ``require``  — information the ad must carry when a trigger matches (e.g. an APR
  when a consumer-credit ad quotes a rate); flagged when the ``satisfied_by`` pattern
  is absent;
* ``block``    — the category may not be advertised in that market at all;
* ``disclaimer`` — mandated text, injected by :func:`apply_disclaimers` when absent.

``check(text, categories=..., market=..., language=...)`` returns
``{"issues": [...], "disclaimers": [...], "blocked": bool, "categories": [...]}``;
each issue has ``id, category, severity (high|medium|low), message, basis``.

The packs encode well-known rules (sources in each ``basis``); they are a safety net,
not legal advice, and national rules change. Mandatory wording is only included where
the law fixes the wording; elsewhere the issue explains what to add.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, Optional

CATEGORIES = ("health", "finance", "real_estate", "alcohol", "gambling", "crypto")

EU27 = ("AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT",
        "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE")
MARKETS = EU27 + ("IS", "LI", "NO", "CH", "GB")
_ALIASES = {"EL": "GR", "UK": "GB"}


def norm_market(m: Optional[str]) -> str:
    m = (m or "").strip().upper()[:2]
    m = _ALIASES.get(m, m)
    return m if m in MARKETS else ""


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    kind: str                                   # claim | require | block | disclaimer
    message: str
    basis: str
    severity: str = "high"
    markets: tuple = ("EU",)
    pattern: Optional[str] = None               # claim / require trigger
    satisfied_by: Optional[str] = None          # require: info that must be present
    text: dict = field(default_factory=dict)    # disclaimer: {lang: text}
    when: Optional[str] = None                  # disclaimer: only when this matches

    def applies(self, market: str) -> bool:
        if not market:
            return "EU" in self.markets
        return market in self.markets or ("EU" in self.markets and market in EU27)


# --------------------------------------------------------------------------- #
# Category detection (keywords in the main EU languages)
# --------------------------------------------------------------------------- #
_DETECT = {
    "health": r"\b(supplement\w*|vitamin\w*|immun\w*|detox\w*|weight[- ]?loss|slimming|diet pill|"
              r"probiotic\w*|collagen|medic\w*|therap\w*|clinic\w*|pharma\w*|nutrition\w*|"
              r"nahrungserg\w*|complément\w* alimentaire\w*|integrator\w*|supliment\w*)\b",
    "finance": r"\b(loan\w*|credit\w*|mortgage\w*|apr|interest rate\w*|borrow\w*|invest\w*|"
               r"savings|insurance|\w*kredit\w*|\w*darlehen|prêt\w*|crédit\w*|credit\w* rapid|"
               r"împrumut\w*|prestito|préstamo\w*|δάνει\w*)\b",
    "real_estate": r"\b(apartment\w*|flat for (sale|rent)|house for (sale|rent)|property|properties|"
                   r"real estate|realtor|condo\w*|villa\w*|wohnung\w*|immobili\w*|appartement\w*|"
                   r"apartament\w*|imobil\w*|inmobiliari\w*|piso\w* en venta|ακίνητ\w*)\b",
    "alcohol": r"\b(beer\w*|wine\w*|vodka|whisk(e)?y|gin|rum|liqueur\w*|spirits|cocktail\w*|"
               r"prosecco|champagne|bier|biere?s?|wein|weine|vins?|vino|bière\w*|vinuri|cerveza\w*|"
               r"birra|κρασ\w*|μπύρα)\b",
    "gambling": r"\b(casino\w*|betting|bets?|odds|jackpot\w*|poker|slots?|roulette|lottery|"
                r"sportsbook|wett\w*|pariu\w*|scommess\w*|apuesta\w*|paris sportifs|στοίχημα)\b",
    "crypto": r"\b(crypto\w*|bitcoin|btc|ethereum|eth|token\w*|altcoin\w*|nft\w*|defi|"
              r"stablecoin\w*|blockchain|web3|kripto\w*|criptomonede|κρυπτο\w*)\b",
}


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower()


def detect_categories(text: str, declared: Iterable[str] = ()) -> list[str]:
    """Regulated categories this ad (or brand) touches: the declared ones plus any
    whose keywords appear in ``text``."""
    out = [c for c in (declared or ()) if c in CATEGORIES]
    low = _fold(text)
    for cat, pat in _DETECT.items():
        if cat not in out and re.search(pat, low, re.I):
            out.append(cat)
    return out


# --------------------------------------------------------------------------- #
# The packs
# --------------------------------------------------------------------------- #
RULES: tuple[Rule, ...] = (
    # ---- health (Reg. (EC) 1924/2006; Dir. 2001/83/EC) --------------------------- #
    Rule("health.cure", "health", "claim",
         "Claims that a food or supplement prevents, treats or cures a disease are prohibited.",
         "Reg. (EC) 1924/2006 Art. 14 & Dir. 2000/13 / Reg. 1169/2011 Art. 7(3)",
         pattern=r"\b(cures?|cured|heals?|treats?|prevents?|reverses?)\b.{0,40}\b(disease|cancer|diabetes|"
                 r"depression|anxiety|arthritis|covid|flu|infection|illness|alzheimer\w*|hypertension)\b"),
    Rule("health.weight_rate", "health", "claim",
         "Claims about the rate or amount of weight loss are not allowed for foods/supplements.",
         "Reg. (EC) 1924/2006 Art. 12(b)",
         pattern=r"\b(lose|drop|shed|burn)\b.{0,20}\b\d+\s*(kg|kilos?|lbs?|pounds?)\b|"
                 r"\b\d+\s*(kg|kilos?|lbs?|pounds?)\b.{0,20}\b(in|within)\s+\d+\s*(days?|weeks?)\b"),
    Rule("health.clinically", "health", "claim",
         "'Clinically proven' needs evidence you can produce on request; prefer an authorised claim.",
         "Unfair Commercial Practices Dir. 2005/29/EC Art. 6-7", severity="medium",
         pattern=r"\bclinically\s+(proven|tested)\b|\bdoctor[s]?\s+recommend"),
    Rule("health.immunity", "health", "claim",
         "Immune-system claims must use the exact wording of an authorised EU health claim.",
         "Reg. (EU) 432/2012 (list of permitted health claims)", severity="medium",
         pattern=r"\b(boosts?|supercharges?|strengthens?)\b.{0,15}\bimmun\w*"),
    Rule("health.detox", "health", "claim",
         "'Detox' and similar non-specific benefit claims need an authorised specific claim next to them.",
         "Reg. (EC) 1924/2006 Art. 10(3)", severity="low", pattern=r"\bdetox\w*\b"),
    # ---- consumer credit / finance (Dir. (EU) 2023/2225 - CCD2) ------------------- #
    Rule("finance.rep_example", "finance", "require",
         "A credit ad that quotes an interest rate or cost must give a representative example "
         "with the APR (annual percentage rate), total amount and duration.",
         "Dir. (EU) 2023/2225 Art. 8",
         pattern=r"\b\d+([.,]\d+)?\s*%|\binterest\b|\bmonthly payments?\b|\b0\s*%",
         satisfied_by=r"\b(apr|taeg|dae|rrso|thm|jkp|representative example|exemple représentatif|"
                      r"repräsentatives beispiel|effektiver jahreszins)\b"),
    Rule("finance.warning", "finance", "disclaimer",
         "Consumer-credit ads must carry the 'borrowing money costs money' warning (national wording may differ).",
         "Dir. (EU) 2023/2225 Art. 8", severity="medium",
         when=r"\b(loan\w*|credit\w*|borrow\w*|\w*kredit\w*|\w*darlehen|prêt\w*|crédit\w*|împrumut\w*|"
              r"prestito|préstamo\w*)\b",
         text={"en": "Attention! Borrowing money costs money.",
               "fr": "Attention, emprunter de l'argent coûte aussi de l'argent.",
               "de": "Achtung! Geldleihen kostet Geld.",
               "ro": "Atenție! Împrumutul de bani costă bani.",
               "el": "Προσοχή! Ο δανεισμός χρημάτων κοστίζει χρήματα."}),
    Rule("finance.returns", "finance", "claim",
         "Promises of guaranteed or risk-free returns are misleading for investment products.",
         "Dir. 2014/65/EU (MiFID II) Art. 24(3); Dir. 2005/29/EC",
         pattern=r"\b(guaranteed|risk[- ]?free|sure)\s+(returns?|profits?|income|gains?)\b|"
                 r"\bdouble your money\b|\bget rich\b"),
    # ---- crypto (Reg. (EU) 2023/1114 - MiCA) --------------------------------------- #
    Rule("crypto.mica_statement", "crypto", "disclaimer",
         "Crypto-asset marketing communications must carry the MiCA statement.",
         "Reg. (EU) 2023/1114 (MiCA) Art. 7(1)",
         when=r"\b(token\w*|coin\w*|crypto\w*|airdrop|presale|ico|ido)\b",
         text={"en": "This crypto-asset marketing communication has not been reviewed or approved by any "
                     "competent authority in any Member State of the European Union. The offeror of the "
                     "crypto-asset is solely responsible for the content of this crypto-asset marketing "
                     "communication."}),
    Rule("crypto.whitepaper", "crypto", "require",
         "A crypto-asset offer ad must say a white paper was published and give the offeror's website, "
         "phone and email.", "Reg. (EU) 2023/1114 (MiCA) Art. 7(1)(d)", severity="medium",
         pattern=r"\b(presale|ico|ido|token sale|airdrop|buy (our|the) token)\b",
         satisfied_by=r"white\s?paper"),
    Rule("crypto.returns", "crypto", "claim",
         "Crypto ads must be fair, clear and not misleading: no promised gains or 'safe' crypto.",
         "Reg. (EU) 2023/1114 (MiCA) Art. 7(1)(b), Art. 66",
         pattern=r"\b(guaranteed|risk[- ]?free|safe)\b.{0,20}\b(profit|returns?|gains?|investment)\b|"
                 r"\b(\d+x|moon|to the moon|100x)\b"),
    # ---- alcohol --------------------------------------------------------------- #
    Rule("alcohol.performance", "alcohol", "claim",
         "Alcohol ads must not link drinking to driving, better performance, social or sexual success, "
         "or health benefits.", "Dir. 2010/13/EU (AVMSD) Art. 22; national codes",
         pattern=r"\b(drive|driving|perform(ance)?|energy|confidence|sexy|seduc\w*|healthy|healthier|"
                 r"relax(es|ing)? you|win (her|him)|party starter)\b"),
    Rule("alcohol.minors", "alcohol", "claim",
         "Alcohol ads must not target or appeal to minors.", "Dir. 2010/13/EU (AVMSD) Art. 22(a)",
         pattern=r"\b(kids?|teens?|students?|school|back to school|under 18)\b"),
    Rule("alcohol.fr_evin", "alcohol", "disclaimer",
         "France (Loi Évin) requires the health message on every alcohol ad.",
         "Code de la santé publique L3323-4", markets=("FR",),
         text={"fr": "L'abus d'alcool est dangereux pour la santé, à consommer avec modération.",
               "en": "L'abus d'alcool est dangereux pour la santé, à consommer avec modération."}),
    # ---- gambling ---------------------------------------------------------------- #
    Rule("gambling.it_ban", "gambling", "block",
         "Italy bans advertising of games and bets with cash prizes.",
         "Decreto-legge 87/2018 ('Decreto Dignità') Art. 9", markets=("IT",)),
    Rule("gambling.claims", "gambling", "claim",
         "Gambling ads must not present gambling as a way to earn money or as risk-free.",
         "National gambling codes (e.g. ES RD 958/2020; FR ANJ rules); networks' gambling policies",
         pattern=r"\b(guaranteed win\w*|risk[- ]?free bet\w*|easy money|can't lose|cannot lose|"
                 r"get rich|solve your (money|financial) problems)\b"),
    Rule("gambling.age", "gambling", "require",
         "Gambling ads need an 18+ (or local legal age) notice and a responsible-gambling message.",
         "National gambling codes; networks' gambling policies", severity="medium",
         pattern=r".", satisfied_by=r"\b(18\+|\+18|21\+|play responsibly|joue[zr]? responsable|"
                                     r"spiel verantwortungsbewusst|joc responsabil|juega con responsabilidad)\b"),
    # ---- real estate (Dir. (EU) 2024/1275 - EPBD recast) ------------------------------ #
    Rule("real_estate.epc", "real_estate", "require",
         "Sale or rental ads must state the energy performance class when the property has a certificate.",
         "Dir. (EU) 2024/1275 (EPBD) Art. 17; Dir. 2010/31/EU Art. 12(4)", severity="medium",
         pattern=r"\b(for sale|for rent|to let|zu verkaufen|zu vermieten|à vendre|à louer|de vânzare|"
                 r"de închiriat|en venta|en alquiler|in vendita|in affitto|πωλείται|ενοικιάζεται)\b",
         satisfied_by=r"\b(energy (class|rating|performance)|epc|dpe|energieklasse|energieausweis|"
                      r"clas[aă] energetic[aă]|classe énergie|certificado energético|classe energetica|"
                      r"ενεργειακ\w* κλάσ\w*)\b"),
    Rule("real_estate.returns", "real_estate", "claim",
         "Investment-property ads must not promise guaranteed yields or price growth.",
         "Dir. 2005/29/EC Art. 6", severity="medium",
         pattern=r"\b(guaranteed|assured)\s+(yield|rental income|returns?|appreciation)\b"),
)


def rules_for(category: str, market: str = "") -> list[Rule]:
    m = norm_market(market)
    return [r for r in RULES if r.category == category and r.applies(m)]


def _lang(language: Optional[str]) -> str:
    return (language or "en").split("-")[0].lower()


def disclaimer_text(rule: Rule, language: Optional[str]) -> str:
    lang = _lang(language)
    return rule.text.get(lang) or rule.text.get("en") or next(iter(rule.text.values()), "")


def check(text: str, *, categories: Iterable[str] = (), market: str = "", language: str = "en",
          extra_disclaimers: Iterable[str] = ()) -> dict:
    """Run the packs for ``categories`` (detected from ``text`` too) in ``market``."""
    cats = detect_categories(text, categories)
    low = _fold(text)
    m = norm_market(market)
    issues: list[dict] = []
    disclaimers: list[dict] = []
    blocked = False
    for cat in cats:
        for r in rules_for(cat, m):
            if r.kind == "block":
                blocked = True
                issues.append(_issue(r))
            elif r.kind == "claim" and r.pattern and re.search(r.pattern, low, re.I):
                issues.append(_issue(r))
            elif r.kind == "require" and r.pattern and re.search(r.pattern, low, re.I) \
                    and not (r.satisfied_by and re.search(r.satisfied_by, low, re.I)):
                issues.append(_issue(r))
            elif r.kind == "disclaimer" and (not r.when or re.search(r.when, low, re.I)):
                txt = disclaimer_text(r, language)
                if txt:
                    present = _fold(txt)[:40] in low
                    disclaimers.append({"id": r.id, "text": txt, "basis": r.basis, "present": present})
                    if not present:
                        issues.append({**_issue(r), "fix": "add_disclaimer"})
    for i, d in enumerate(extra_disclaimers or ()):
        d = str(d or "").strip()
        if d:
            present = _fold(d)[:40] in low
            disclaimers.append({"id": f"brand.{i}", "text": d, "basis": "brand memory", "present": present})
            if not present:
                issues.append({"id": f"brand.disclaimer.{i}", "category": "brand", "severity": "medium",
                               "message": "A mandatory brand disclaimer is missing.", "basis": "brand memory",
                               "fix": "add_disclaimer"})
    return {"categories": cats, "market": m, "issues": issues, "disclaimers": disclaimers, "blocked": blocked}


def _issue(r: Rule) -> dict:
    return {"id": r.id, "category": r.category, "severity": "high" if r.kind == "block" else r.severity,
            "message": r.message, "basis": r.basis, "kind": r.kind}


def apply_disclaimers(text: str, disclaimers: Iterable[dict]) -> str:
    """``text`` with every missing disclaimer appended (each once, in order)."""
    out = (text or "").rstrip()
    low = _fold(out)
    for d in disclaimers or ():
        t = str((d or {}).get("text") or "").strip()
        if t and _fold(t)[:40] not in low:
            out = (out + "\n\n" + t) if out else t
            low = _fold(out)
    return out
