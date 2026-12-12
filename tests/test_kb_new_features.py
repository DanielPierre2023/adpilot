"""/docs and the help center describe the features merged after the AI marking (product
photo studio, Animate, presenter spots, the usage panel, own keys limited to four
vendors) with numbers read from the code, say that their output is AI-marked, and the
landing FAQ names the vendors the server accepts own keys for."""
from __future__ import annotations

import re
from html import unescape

from adpilot import docs_page, help_center, kb, landing
from adpilot.help_center import LANGS


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


def test_media_facts_are_read_from_the_code():
    from adpilot.api.routes_product import MAX_SCENES
    from adpilot.api.routes_video import AnimateCreate
    from adpilot.video import presenter

    fx = kb.facts("en")
    assert fx["px_scenes"] == MAX_SCENES
    assert fx["pr_chars"] == presenter.MAX_SCRIPT and fx["pr_max_s"] == presenter.MAX_S
    assert fx["pr_min_s"] == presenter.MIN_S
    assert AnimateCreate(brand="b", image_id="x" * 16, duration=fx["animate_min"]).duration == fx["animate_min"]
    assert AnimateCreate(brand="b", image_id="x" * 16, duration=fx["animate_max"]).duration == fx["animate_max"]
    js = (kb.Path(kb.__file__).resolve().parent / "api/static/ext/30-video.js").read_text(encoding="utf-8")
    assert f"image_id: imageId, duration: {fx['animate_card_s']}," in js       # the card's clip length


def test_docs_describe_the_new_features_and_their_marking():
    t = _text(docs_page.render())
    for s in ("Product photo studio", "Presenter", "Animate", "Own-key generations",
              "OpenAI or Gemini (pictures), ElevenLabs (voice-over) and fal.ai (video)",
              "Presenter spots never use an own key", "trainedAlgorithmicMedia", "compositeSynthetic",
              "deep_fake: true", "presenter form says whether the chosen brand has the label on"):
        assert s in t, s
    fx = kb.facts("en")
    assert f"1 to {fx['px_scenes']} scenes" in t and f"up to {fx['pr_chars']} characters" in t


def test_help_has_the_product_article_and_the_new_video_steps_in_every_language():
    assert "product" in help_center.ARTICLES
    for lang in LANGS:
        c = help_center.CONTENT[lang]["articles"]
        t = _text(help_center.render(lang))
        assert c["product"]["title"] in t, lang
        assert "compositeSynthetic" in t, lang                                  # product pictures marked
        assert "fal.ai" in t and "ElevenLabs" in t, lang                        # the four own-key vendors
        assert kb.label(lang, "vx.animate") in t and kb.label(lang, "vx.pr") in t, lang
        assert kb.label(lang, "usage.saved") in t, lang
        assert kb.label(lang, "kit.aiLabel") in t, lang
        assert {"en": "deep fake", "ro": "deepfake", "el": "deepfake", "fr": "hypertrucage",
                "de": "Deepfake"}[lang] in t, lang


def test_landing_faq_names_the_vendors_own_keys_are_accepted_for():
    from adpilot.api.app import BYO_KEY_PROVIDERS

    assert BYO_KEY_PROVIDERS == {"openai", "google", "elevenlabs", "fal"}
    for lang in LANGS:
        a = landing.STRINGS[lang]["a_byo"]
        for vendor in ("OpenAI", "Gemini", "ElevenLabs", "fal.ai"):
            assert vendor in a, (lang, vendor)
