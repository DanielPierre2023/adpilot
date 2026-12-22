"""Versioned, evidence-constrained campaign worksheets. No publishing or model calls."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from .. import accounts, brand_memory, clients, specialists, users
from ..campaign_os import team
from ..store import get_store
from .features import Strict

VERSION = 1
TASKS = {
    "audience-hypotheses": "List three possible audiences with one interview question each. Label every assumption.",
    "job-story": "Write two when / I want / so I can stories and identify what would disprove each.",
    "positioning": "Write one positioning sentence for a customer and another for a local. Compare their assumptions.",
    "objection-map": "List four likely objections, evidence available and what still needs research.",
    "interview-guide": "Draft five neutral discovery questions and a follow-up for each.",
    "value-proposition": "Connect two approved details to possible benefits. Separate evidence from inference.",
    "message-map": "Give one core message, two supporting points and the source ID for each.",
    "persona-review": "Critique the brief from two customer perspectives. Flag stereotypes and revise.",
    "headline-pair": "Write two headlines under nine words each, one curiosity-led and one literal. Keep facts identical.",
    "landing-intro": "Draft a 35-word introduction naming the selected product and one link label.",
    "cta-options": "Give five verb-first button labels under 22 characters. Rank by clarity and print lengths.",
    "faq-draft": "Write four Q&A pairs. Explicitly mark missing hours and prices unknown.",
    "microcopy": "Draft loading, no results, error and reset text under twelve words each.",
    "storyboard": "Plan four scenes with visuals, narration and a final action. Use no external logos.",
    "voice-script": "Write a 20-second script including synthetic disclosure. Estimate duration at 140 words per minute.",
    "plain-language": "Rewrite the brief for a first-time customer and list three simplifications.",
    "search-intent": "Group eight hypothetical queries into three intent groups. Do not invent search volume.",
    "seo-title": "Write three page titles under 60 characters and print their lengths.",
    "meta-description": "Write two distinct descriptions under 155 characters and show counts.",
    "content-calendar": "Plan five posts over a week with audience, hook and goal per post.",
    "social-post": "Write one short social post under 250 characters with one verified detail and a CTA.",
    "newsletter": "Draft a subject, preheader and 80-word opt-in newsletter. Keep as draft.",
    "partner-pitch": "Draft a 90-word collaboration proposal for a fictional partner. State the ask and unknowns.",
    "video-hook": "Write three five-second openings and suggest a visual for each.",
    "claim-audit": "Audit the latest draft or brief sentence by sentence. Give source IDs, unsupported wording and corrections.",
    "accessibility-review": "Check the landing page for link clarity, heading sequence and keyboard use. Separate observed and pending tests.",
    "funnel-map": "Map visit, filter and guide click to events with a drop-off hypothesis per transition.",
    "ab-plan": "Specify one variable, control, variant, primary metric and a predeclared stopping rule.",
    "metric-sheet": "Define clicks per impression and empty searches per search. Show zero-denominator handling and one fictional example.",
    "utm-plan": "Create three consistent example.invalid campaign URLs without personal data. Explain the naming convention.",
    "launch-check": "Give a readiness checklist with owner, evidence and stop condition for each item.",
    "retrospective": "Create a review worksheet for expectations, results, unknowns and next experiment. Leave actual results blank.",
}
LOCALES = {
    "en": (
        "Discover",
        "Learn more",
        "See details",
        "View options",
        "Explore",
        "Read more",
        "What matters to you?",
        "Compare the details before you decide.",
        "Synthetic voice.",
    ),
    "ro": (
        "Descoperă",
        "Află mai multe",
        "Vezi detalii",
        "Vezi opțiunile",
        "Explorează",
        "Citește mai mult",
        "Ce contează pentru tine?",
        "Compară detaliile înainte de a decide.",
        "Voce sintetică.",
    ),
    "el": (
        "Ανακαλύψτε",
        "Μάθετε περισσότερα",
        "Δείτε λεπτομέρειες",
        "Δείτε επιλογές",
        "Εξερευνήστε",
        "Διαβάστε",
        "Τι έχει σημασία για εσάς;",
        "Συγκρίνετε τις λεπτομέρειες πριν αποφασίσετε.",
        "Συνθετική φωνή.",
    ),
    "de": (
        "Entdecken Sie",
        "Mehr erfahren",
        "Details ansehen",
        "Optionen ansehen",
        "Entdecken",
        "Weiterlesen",
        "Was ist Ihnen wichtig?",
        "Vergleichen Sie die Details vor Ihrer Entscheidung.",
        "Synthetische Stimme.",
    ),
    "fr": (
        "Découvrez",
        "En savoir plus",
        "Voir les détails",
        "Voir les options",
        "Explorer",
        "Lire la suite",
        "Qu’est-ce qui compte pour vous ?",
        "Comparez les détails avant de décider.",
        "Voix synthétique.",
    ),
}
GROUPS = ("Research", "Writing", "Distribution", "Measurement")


class Run(Strict):
    brand: str = Field(min_length=1, max_length=200)
    reviewer: str = Field(min_length=1, max_length=128)
    locale: Literal["en", "ro", "el", "fr", "de"] = "en"
    market: str = Field("", pattern="^([A-Z]{2})?$")
    product: str = Field("", max_length=120)
    source_text: str = Field("", max_length=2000)
    version: int = Field(1, ge=1, le=1)
    request_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,96}$")


def catalog():
    return [
        dict(id=k, version=VERSION, group=GROUPS[i // 8], instruction=v)
        for i, (k, v) in enumerate(TASKS.items())
    ]


def products(brand, memory):
    refs = [r["name"] for r in memory["product_refs"]]
    return list(
        dict.fromkeys(refs or [x for x in brand.products if 0 < len(x) <= 120])
    )[:50]


def _bounded(lines, limit):
    return [s if len(s) <= limit else s[: limit - 1].rstrip() + "…" for s in lines]


def worksheet(task, name, subject, facts, req, context):
    intro, cta, details, options, explore, read, question, compare, synthetic = LOCALES[
        req.locale
    ]
    claim = facts[0] if facts else ""
    lead = f"{intro} {subject} · {name}" if subject != name else f"{intro} {name}"
    line = " ".join(x for x in (lead + ".", claim, compare, cta + ".") if x)
    angles = [
        "first-time buyers",
        "returning customers",
        "people comparing alternatives",
    ]
    questions = [
        "How did you start looking?",
        "What did you compare?",
        "What was hard to understand?",
        "Who helped you decide?",
        "What happened after that?",
    ]
    if task == "claim-audit":
        sentences = [
            x.strip()
            for x in re.split(r"(?<=[.!?])\s+|\n", req.source_text or claim or name)
            if x.strip()
        ]
        return [
            f"Sentence {i + 1} · "
            + (
                "supported by approved_claims[" + str(facts.index(s)) + "]"
                if s in facts
                else "unverified · remove or provide an exact approved claim"
            )
            for i, s in enumerate(sentences)
        ]
    if task == "plain-language":
        return [
            lead + ". " + cta + ".",
            "Edits · name the subject first, use a short verb, keep one action.",
        ]
    if task == "cta-options":
        return [
            f"{i + 1}. {v} ({len(v)})"
            for i, v in enumerate((details, cta, options, explore, read))
        ]
    if task == "headline-pair":
        return [question, " ".join(lead.split()[:8])]
    if task == "social-post":
        return [line]
    if task == "voice-script":
        speech = f"{synthetic} {question} {line} {details}."
        return [
            speech,
            f"Estimated speech time {round(len(speech.split()) * 60 / 140)} seconds at 140 wpm. Time the final recording.",
        ]
    if task == "seo-title":
        return [
            f"{s} ({len(s)})"
            for s in _bounded(
                [lead, subject + " | " + name, details + " · " + subject], 59
            )
        ]
    if task == "meta-description":
        return [
            f"{s} ({len(s)})"
            for s in _bounded([line, question + " " + lead + ". " + details + "."], 154)
        ]
    if task == "newsletter":
        body = (
            "Choosing between options starts with a question. What do you actually need to do? "
            "Write down the one detail that matters most, then check it against the information on the product page. "
            "If anything is unclear, ask before you decide. Consider where you will use it, who else will use it "
            "and what would make it a good fit. Take the time to compare the details, save the page for later "
            "and come back when you are ready to choose."
        )
        return [
            lead,
            question,
            body if req.locale == "en" else line,
            cta,
            "Review consent and unsubscribe link before any send.",
        ]
    if task == "utm-plan":
        return [
            f"https://example.invalid/{req.brand}?utm_source={a}&utm_medium={b}&utm_campaign=launch_v1"
            for a, b in (
                ("newsletter", "email"),
                ("instagram", "organic"),
                ("search", "cpc"),
            )
        ] + [
            "Use lowercase channel labels, a shared campaign and no personal identifiers."
        ]
    if task == "landing-intro":
        return [line]
    if task == "video-hook":
        return [
            question + " · show the product",
            lead + " · open on a close-up",
            details + " · reveal one approved detail",
        ]
    if task == "interview-guide":
        return [
            q + " Follow up · Can you describe a specific example?" for q in questions
        ]
    if task == "audience-hypotheses":
        return [
            f"Hypothesis · {a} may consider {subject}. {q}"
            for a, q in zip(angles, questions)
        ]
    if task == "content-calendar":
        return [
            f"Day {i + 1} · {angles[i % 3]} · {hook} · {goal}"
            for i, (hook, goal) in enumerate(
                zip(
                    [question, lead, compare, details, cta],
                    ["comments", "visits", "saves", "detail views", "qualified clicks"],
                )
            )
        ]
    if task == "search-intent":
        return [
            f"Discovery · what is {subject}, {subject} guide, {subject} basics",
            f"Comparison · {subject} options, compare {subject}, {subject} alternatives",
            f"Navigation · {name} details, {name} contact",
            "Hypotheses only. Validate with first-party search data.",
        ]
    if task == "message-map":
        return [lead] + [
            f"Support {i + 1} · "
            + (facts[i] + f" [C{i + 1}]" if i < len(facts) else "evidence needed")
            for i in range(2)
        ]
    if task == "value-proposition":
        return [
            f"{fact} · hypothesis · {outcome}"
            for fact, outcome in zip(
                [subject, claim or name],
                [
                    "helps customers identify the relevant option",
                    "reduces uncertainty before contacting the brand",
                ],
            )
        ]
    if task == "storyboard":
        return [
            f"1. Detail shot · {question}",
            f"2. Product reveal · {lead}",
            f"3. Slow pan · {compare}",
            f"4. Brand card · {cta}",
        ]
    if task == "positioning":
        return [
            f"New customer · {lead}. Assumes discovery matters.",
            f"Returning customer · {subject}. {details}. Assumes prior familiarity.",
            f"Test the buying occasion · {context}",
        ]
    if task == "objection-map":
        return [
            f"{issue} · {evidence} · {check}"
            for issue, evidence, check in [
                ("Fit", subject, "Interview two target customers"),
                ("Trust", claim or "unknown", "Verify primary evidence"),
                ("Price", "unknown", "Request approved pricing"),
                ("Availability", "unknown", "Confirm with operations"),
            ]
        ]
    if task == "job-story":
        return [
            f"When comparing {subject}, I want evidence so I can decide. Disprove if interviews favor speed.",
            f"When returning to {name}, I want direct navigation so I can resume. Disprove if most journeys restart.",
        ]
    if task == "persona-review":
        return [
            f"First visit · avoid assuming familiarity with {subject}. Start with {lead}.",
            f"Repeat visit · test rather than assume loyalty. Use {details}.",
        ]
    if task == "faq-draft":
        return [
            f"What is featured? {subject}",
            f"Which brand? {name}",
            "Opening hours? Unknown.",
            "Price? Unknown.",
        ]
    if task == "microcopy":
        return [
            f"Loading {name}…",
            "Nothing matched. Try another filter.",
            "Unable to load. Try again.",
            "Reset filters",
        ]
    if task == "partner-pitch":
        return [
            f"Sample editorial partner · {name} / {subject}",
            "Hello, would you consider a small editorial collaboration on the topic above? "
            "We propose a single post that answers a practical reader question and links to the product details. "
            "We can draft the copy and share supporting material for your review. Could you tell us which question "
            "your readers ask most often and which format you prefer? The publication date, fees, usage rights "
            "and distribution channels remain open. We would agree on evidence, attribution, disclosure and final "
            "approvals together before either team publishes anything. Would a short planning call work?",
        ]
    if task == "accessibility-review":
        return [
            f"Proposed link · {details} — {subject}. Verify its destination.",
            "Pending · inspect heading order and landmarks.",
            "Pending · Tab through every control and confirm visible focus.",
        ]
    if task == "funnel-map":
        return [
            f"{subject} · page_view → filter_change → detail_click",
            "Hypothesis · unclear filter names deter selection. Measure selection / visits.",
            "Hypothesis · weak labels reduce clicks. Measure detail clicks / selections.",
        ]
    if task == "ab-plan":
        return [
            f"Vary only button copy · control {cta}, variant {details}.",
            "Metric · unique clicks / exposed visitors. Assign each visitor once.",
            "Set sample size from baseline and minimum effect before launch. Stop at that size after at least one full week. No interim winner.",
        ]
    if task == "metric-sheet":
        return [
            "CTR = clicks / impressions. Fictional example 12 / 300 = 4%.",
            "Empty-search rate = empty searches / searches. Fictional example 3 / 60 = 5%.",
            "Report unavailable for zero denominators.",
        ]
    if task == "launch-check":
        return [
            f"Editor · {subject} → approved evidence or stop.",
            "Reviewer · signed proof or stop.",
            "Operations · tested link and quota or stop.",
            "Owner · explicit release decision or stop.",
        ]
    if task == "retrospective":
        return [
            f"Campaign · {name} / {subject}",
            "Expected result ____",
            "Observed result ____",
            "Unknowns ____",
            "Next experiment ____",
        ]
    raise HTTPException(404, "unknown skill")


def run(task, req, brand, user, aid):
    if task not in TASKS:
        raise HTTPException(404, "unknown skill")
    reviewer = users.get_user_by_id(req.reviewer)
    if (
        not reviewer
        or accounts.current_account_id(reviewer) != aid
        or reviewer.get("role") != "owner"
        or not clients.brand_allowed(reviewer, req.brand)
    ):
        raise HTTPException(403, "assign an eligible owner")
    mem = brand_memory.get(req.brand, aid)
    if req.product and req.product not in products(brand, mem):
        raise HTTPException(422, "select an approved product")
    if (mem["markets"] and req.market not in mem["markets"]) or (
        req.market and not mem["markets"]
    ):
        raise HTTPException(422, "select an approved market")
    if req.locale not in [
        str(lang).split("-")[0].lower() for lang in brand.languages or ["en"]
    ]:
        raise HTTPException(422, "enable this language on the brand first")
    subject = req.product or brand.name
    # Brand-level claims lack a product foreign key. Never attach one product's
    # claim to another product solely because both belong to the same brand.
    evidence = [
        c
        for c in mem["approved_claims"]
        if c.get("evidence", "").strip()
        and (not req.product or req.product.casefold() in c["text"].casefold())
    ]
    disclaimers = [
        d["text"]
        for d in mem["disclaimers"]
        if not req.market or not d["markets"] or req.market in d["markets"]
    ]
    assignment = GROUPS[list(TASKS).index(task) // 8]
    role = {
        "Research": "strategy",
        "Writing": "copy",
        "Distribution": "social",
        "Measurement": "budget",
    }[assignment]
    staff = specialists.roles_in(specialists.council(role, language=req.locale))
    occasions = team.entry_points(
        brand.model_copy(update={"products": [subject], "value_props": []}), {}
    )
    lines = worksheet(
        task,
        brand.name,
        subject,
        [c["text"] for c in evidence],
        req,
        occasions[0] if occasions else subject,
    )
    output = "\n".join(lines + disclaimers)
    if any(w.casefold() in output.casefold() for w in mem["banned_words"] if w):
        raise HTTPException(422, "draft conflicts with a banned term")
    if task == "social-post" and len(output) > 249:
        raise HTTPException(422, "shorten approved copy or disclaimers")
    inputs = req.model_dump(exclude={"source_text"})
    if task == "claim-audit":
        inputs["source_text"] = req.source_text
    inputs["source_hash"] = hashlib.sha256(req.source_text.encode()).hexdigest()
    data = dict(
        skill=task,
        version=VERSION,
        brand=req.brand,
        inputs=inputs,
        author=user["id"],
        reviewer=req.reviewer,
        status="draft",
        output=output,
        disclaimers=disclaimers,
        evidence={
            "brand": brand.name,
            "product": req.product,
            "approved_claims": evidence,
            "memory_version": mem["version"],
        },
        specialists=staff,
        locale=req.locale,
    )
    stable = lambda x: hashlib.sha256(
        json.dumps(x, ensure_ascii=True, sort_keys=True).encode()
    ).hexdigest()
    rid = "draft" + stable([aid, req.brand, user["id"], req.request_id])
    data["fingerprint"] = stable(data)
    store = get_store()
    prior = store.control_read(aid, rid)
    if not prior:
        if store.control_commit(aid, [{"rid": rid, "expected": 0, "value": data}]):
            return {"id": rid, **data}
        prior = store.control_read(aid, rid)
    if prior.get("fingerprint") != data["fingerprint"]:
        raise HTTPException(409, "draft inputs changed, use a new request ID")
    return {"id": rid, **{k: prior[k] for k in data}}
