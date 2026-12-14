"""Creative director: the static-creative design fields (badge, highlight,
composition) — schema, prompt, validation of model output, offline defaults and the
hand-over to the layout engine (render/pipeline.py)."""
from __future__ import annotations

from adpilot.generate import director as D
from adpilot.models import BrandProfile, Objective, Platform


def _brand(**kw):
    return BrandProfile(slug="acme", name="Acme", url="https://acme.test",
                        value_props=["Production-grade LLM, ML & GenAI systems", "Senior engineers only"],
                        tagline="AI that ships", **kw)


def _concept(h="Stop guessing. Start compounding.", **over):
    c = {"angle": "offer", "funnel_role": "convert", "format": "single_image", "composition": "poster",
         "headline": h, "primary_text": f"{h} body.", "description": "d", "cta": "Learn More",
         "overlay_lines": {"kicker": "Free guide", "headline": h, "subhead": "s"},
         "badge": "FREE · 29 PAGES", "highlight": "compounding.",
         "scene": "a scene", "image_prompt": "a photo", "hashtags": ["#ai"]}
    c.update(over)
    return c


class _Router:
    def __init__(self, concepts):
        self.concepts = concepts

    def chat_json(self, system, user, max_tokens=1200, fast=False, schema=None):
        return {"concepts": self.concepts}


def test_schema_has_the_design_fields_and_stays_strict():
    item = D.DIRECTOR_SCHEMA["properties"]["concepts"]["items"]
    assert item["properties"]["composition"]["enum"] == ["photo_hero", "poster", "typographic"]
    assert item["properties"]["badge"]["type"] == "string" and item["properties"]["highlight"]["type"] == "string"
    assert {"composition", "badge", "highlight"} <= set(item["required"])
    assert item["additionalProperties"] is False
    assert set(item["required"]) == set(item["properties"])          # strict structured output
    for k in ("minLength", "maxLength", "pattern"):
        assert k not in item["properties"]["badge"]


def test_prompt_asks_for_composition_badge_and_highlight():
    spec = D.get_spec(Platform.meta)
    p = D._director_user_prompt(_brand(), spec, Objective.leads, 3, "ro", None, None)
    assert "'composition'" in p and "photo_hero" in p and "poster" in p and "typographic" in p
    assert "'badge'" in p and str(D.BADGE_MAX) in p and "ALWAYS give one when the brief has a concrete offer" in p
    assert "'highlight'" in p and "EXACTLY" in p
    assert '"composition":"poster"' in p and '"badge":""' in p and '"highlight":""' in p


def test_llm_design_fields_pass_through(monkeypatch):
    monkeypatch.setenv("ADPILOT_DIRECTOR_CRITIQUE", "0")
    out = D.direct_campaign(_brand(), Platform.meta, Objective.leads, 1, "en", router=_Router([_concept()]))
    c = out[0]
    assert c["composition"] == "poster" and c["badge"] == "FREE · 29 PAGES" and c["highlight"] == "compounding."
    ov = c["overlay_lines"]
    assert ov["badge"] == "FREE · 29 PAGES" and ov["highlight"] == "compounding." and ov["composition"] == "poster"
    assert {"kicker", "headline", "subhead"} <= set(ov)


def test_highlight_must_be_an_exact_substring_of_the_overlay_headline(monkeypatch):
    monkeypatch.setenv("ADPILOT_DIRECTOR_CRITIQUE", "0")
    rows = [_concept(highlight="Compounding"),                       # case differs: dropped
            _concept(highlight="Stop guessing. Start compounding."),  # the whole headline: dropped
            _concept(highlight="  Start compounding.  "),             # whitespace only: kept, trimmed
            _concept(highlight="")]
    out = D.direct_campaign(_brand(), Platform.meta, Objective.leads, 4, "en", router=_Router(rows))
    assert [c["highlight"] for c in out] == ["", "", "Start compounding.", ""]


def test_badge_is_trimmed_cleaned_and_never_a_link(monkeypatch):
    monkeypatch.setenv("ADPILOT_DIRECTOR_CRITIQUE", "0")
    rows = [_concept(badge="FREE GUIDE WITH TWENTY NINE PAGES INSIDE"),
            _concept(badge="<b>-30%</b> this week"),
            _concept(badge="see scam.xyz"),
            _concept(badge=None)]
    out = D.direct_campaign(_brand(), Platform.meta, Objective.leads, 4, "en", router=_Router(rows))
    b = [c["badge"] for c in out]
    assert len(b[0]) <= D.BADGE_MAX and b[0].startswith("FREE GUIDE")
    assert b[1] == "-30% this week"
    assert b[2] == "" and b[3] == ""


def test_composition_is_normalised_and_defaults_to_photo_hero(monkeypatch):
    monkeypatch.setenv("ADPILOT_DIRECTOR_CRITIQUE", "0")
    rows = [_concept(composition="Photo Hero"), _concept(composition="typo"), _concept(composition="banana"),
            {k: v for k, v in _concept().items() if k not in ("composition", "badge", "highlight")}]
    out = D.direct_campaign(_brand(), Platform.meta, Objective.leads, 4, "en", router=_Router(rows))
    assert [c["composition"] for c in out] == ["photo_hero", "typographic", "photo_hero", "photo_hero"]
    assert out[3]["badge"] == "" and out[3]["highlight"] == ""        # older output without the fields


def test_offline_concepts_carry_the_fields_without_inventing_an_offer():
    out = D.direct_campaign(_brand(), Platform.meta, Objective.traffic, 4, "en", router=None)
    for c in out:
        assert c["composition"] in D._COMPOSITIONS and c["badge"] == "" and c["highlight"] == ""
        assert c["overlay_lines"]["composition"] == c["composition"]
    assert len({c["composition"] for c in out}) >= 2                 # the offline set is not monotonous


def test_pipeline_hands_the_design_to_the_concept():
    from adpilot.models import AdCopy
    from adpilot.render.pipeline import build_concept, overlay_design

    copy = AdCopy(platform=Platform.meta, headline="Stop guessing. Start compounding.", primary_text="p",
                  description=None, cta="Learn more", language="en",
                  extra={"overlay_lines": {"kicker": "Free guide", "headline": "Stop guessing. Start compounding.",
                                           "subhead": "s", "badge": " FREE · 29 PAGES ", "highlight": "compounding.",
                                           "composition": "poster"}})
    assert overlay_design(copy) == ("FREE · 29 PAGES", "compounding.", "poster")
    c = build_concept(_brand(), copy, concept_id="k1", language="en", link=None, background_id=None, logo_id=None)
    assert (c.badge, c.highlight, c.composition) == ("FREE · 29 PAGES", "compounding.", "poster")
    copy.extra["overlay_lines"]["highlight"] = "elsewhere"
    copy.extra["overlay_lines"]["composition"] = "nope"
    c = build_concept(_brand(), copy, concept_id="k1", language="en", link=None, background_id=None, logo_id=None)
    assert c.highlight == "" and c.composition == "photo_hero"
    plain = AdCopy(platform=Platform.meta, headline="h", primary_text="p", description=None, cta="Learn more",
                   language="en")
    assert overlay_design(plain) == ("", "", "photo_hero")
