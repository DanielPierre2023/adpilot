"""Organic publishing connectors for every major network beyond Meta.

Importing this package registers, in the connector registry of ``publish/base.py``:

=================  =========================  ===============================
name               network                    target (one connection each)
=================  =========================  ===============================
``linkedin``       LinkedIn company pages     organization URN
``tiktok``         TikTok (video + photo)     creator open_id
``x``              X                          user id
``pinterest``      Pinterest                  board id
``youtube``        YouTube (Shorts + video)   channel id
``threads``        Threads                    Threads user id
``google_business`` Google Business Profile   ``accounts/{a}/locations/{l}``
=================  =========================  ===============================

Each module documents the API version and endpoints it was checked against. Shared
plumbing: ``_common.py`` (host-pinned HTTP, error classes, the OAuth 2.0 base),
``_media.py`` (bytes for upload-based networks), ``tokens.py`` (refresh at the point
of use). A network appears in ``GET /connect/networks`` always; ``configured`` is
true once its platform app credentials are set in the environment.
"""
from __future__ import annotations

from . import google_business, linkedin, pinterest, threads, tiktok, x, youtube  # noqa: F401  (register)

NETWORKS = ("linkedin", "tiktok", "x", "pinterest", "youtube", "threads", "google_business")
