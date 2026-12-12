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
``reddit``         Reddit (profile/subreddit) ``u_<name>`` (post option ``subreddit``)
``snapchat``       Snapchat Public Profile    profile UUID (partner-gated)
=================  =========================  ===============================

Each module documents the API version and endpoints it was checked against. Shared
plumbing: ``_common.py`` (host-pinned HTTP, error classes, the OAuth 2.0 base),
``_media.py`` (bytes for upload-based networks), ``tokens.py`` (refresh at the point
of use). A network appears in ``GET /connect/networks`` always; ``configured`` is
true once its platform app credentials are set in the environment. Reddit and Snapchat
are partner-gated (``approval_env``): ``availability`` stays ``approval_required`` until
the owner confirms the network approved AdPilot's app.
"""
from __future__ import annotations

from . import (google_business, linkedin, pinterest, reddit, snapchat, threads, tiktok,  # noqa: F401
               x, youtube)  # (register)

NETWORKS = ("linkedin", "tiktok", "x", "pinterest", "youtube", "threads", "google_business", "reddit",
            "snapchat")
