"""The feature routers mounted on the app — ONE list, so a track adds exactly one line.

Each router lives in its own module ``adpilot/api/routes_<name>.py``, is built with
``deps.new_router(...)`` (deny-by-default: routes without an explicit guard need the
editor role) and registers any public paths at import time with
``deps.register_public_path``. ``app.py`` includes every router listed here, in
order, after its own routes.
"""
from __future__ import annotations

from . import (  # one module per line keeps track merges conflict-free
    routes_agency,
    routes_agent,
    routes_billing,
    routes_connect,
    routes_creatives,
    routes_help,
    routes_workspace,
    routes_webtools,
    routes_private_tools,
    routes_intel,
    routes_intelligence,
    routes_localization,
    routes_jobs,
    routes_media,
    routes_networks,
    routes_ops,
    routes_planner,
    routes_presenters,
    routes_twin,
    routes_public,
    routes_product,
    routes_publish,
    routes_remix,
    routes_cartoon,
    routes_render,
    routes_seo,
    routes_static,
    routes_studio,
    routes_team,
    routes_video,
)

ROUTERS: list = [
    routes_workspace.router,
    routes_webtools.router,
    routes_private_tools.router,
    routes_media.router,          # GET /m/{kind}/{id} signed public media URLs
    routes_jobs.router,           # POST /jobs/run (cron), GET /jobs/{id}
    routes_creatives.router,      # /creatives/{id} documents, versions, render
    routes_connect.router,        # /connect/{network}/start|callback, /connect/networks
    routes_publish.router,        # /publish*, calendar, destinations, run-due, Meta callbacks
    routes_public.router,         # public legal pages: /legal /terms /privacy /cookies /accessibility /withdraw /report
    routes_seo.router,            # /robots.txt, /sitemap.xml (public pages x languages)
    routes_intel.router,          # /brands/{slug}/intel, /intel/product-lock|router|llm-usage
    routes_localization.router,  # editable language versions and captioned MP4s
    routes_video.router,          # POST /video (async), /videos/{id} editor + render, /video/file (Range)
    routes_static.router,         # /static/*, /app/extensions.js (studio extension bundle)
    routes_billing.router,        # /billing/checkout|portal|webhook|summary, email verification
    routes_networks.router,       # /networks status, target choice, disconnect (LinkedIn, TikTok, X ...)
    routes_render.router,         # /render/placements, /creatives/concepts/{id}, /creatives/{concept}/apply
    routes_studio.router,         # /studio/defaults|background|copy, /creatives/{id}/versions/{n}
    routes_product.router,        # /product-studio/shots (job), /product-studio/runs
    routes_ops.router,            # auth lifecycle, invites, GDPR export/erase, ops metrics, maintenance
    routes_intelligence.router,   # /score/*, /memory/*, /shield/*, /radar/*, /expand/* (intelligence)
    routes_planner.router,        # /plans: campaign planner (dated creative slots for the Calendar)
    routes_team.router,           # /team: Campaign OS — the marketing team that plans unasked
    routes_agent.router,          # /agent: the side-panel Agent (messages, chats, suggestions, usage)
    routes_presenters.router,     # /presenters: cast synthetic presenters per brand (job), list, patch, delete
    routes_twin.router,           # /twins: Twin Studio — own face + voice with consent, looks, scripts (jobs)
    routes_remix.router,          # /remix/static|clone|restyle (jobs), /remix/runs, /media/upload-video
    routes_cartoon.router,        # /cartoon/stills (job), /cartoon/runs, /mascots/cast (job), /mascots
    routes_agency.router,         # agency: clients, approvals + /review, ads, API keys, /mcp
    routes_help.router,           # GET /help/api/articles (public): the help center as JSON for the studio
]
