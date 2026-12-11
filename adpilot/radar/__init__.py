"""Competitor radar.

* ``ad_library``  — competitors' running ads from the Meta Ad Library API (``ads_archive``).
* ``sites``       — competitor landing pages through the brand extraction pipeline (netguard).
* ``angles``      — angle / hook / offer classification (LLM clustering, heuristic fallback),
                    the angle-gap matrix vs the brand's own ads, and "beat this ad" briefs.
"""
