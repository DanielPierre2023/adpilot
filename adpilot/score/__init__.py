"""Pre-flight Creative Score: a 0-100 score with a breakdown and one-click fixes.

* ``metrics.py``  — WCAG contrast, text density, legibility, safe zones, brand visibility
* ``saliency.py`` — spectral-residual saliency (numpy) and attention share per box
* ``policy.py``   — platform-policy and regulated-claims risk (uses shield/rules.py)
* ``judge.py``    — hook strength and offer clarity: LLM judge with a validated
  structured reply, deterministic heuristic when no LLM is available
* ``fixes.py``    — fixes as CreativeDoc patches, and the patch applier
* ``engine.py``   — combines everything: ``score_doc`` and ``score_variant``
"""
