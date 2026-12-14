"""The technical documentation (``GET /docs``), English.

``adpilot/api/docs.html`` is the page shell (``{{key}}`` tokens, ``<!--D:name-->``
blocks); the sections are built here. As on the help center (:mod:`adpilot.help_center`),
nothing the page states is typed as a number or a list: plan allowances, credit costs,
networks, permissions, statuses, API routes and scopes, MCP tools, limits and the
overage offer all come from the modules that enforce them (:mod:`adpilot.kb`), and
studio labels are quoted by their key (double square brackets) from the studio's own string table.
``tests/test_kb_pages.py`` checks the REST and MCP lists against the router and the
MCP server, and the scopes against the service functions.
"""
from __future__ import annotations

import inspect
import re
from html import escape
from pathlib import Path
from typing import Optional

from . import company, kb, public_site

TEMPLATE = Path(__file__).resolve().parent / "api" / "docs.html"
LANG = "en"

# REST routes of the public API: (method, path, service function in api/agency_api.py).
# The scope each one needs is read from that function (``need(p, "<scope>")``).
API_ROUTES: tuple[tuple[str, str, str], ...] = (
    ("GET", "/api/v1/brands", "list_brands"),
    ("POST", "/api/v1/campaign-kits", "create_campaign_kit"),
    ("GET", "/api/v1/jobs/{job_id}", "get_job"),
    ("GET", "/api/v1/creatives", "list_creatives"),
    ("POST", "/api/v1/approvals", "request_approval"),
    ("POST", "/api/v1/posts", "schedule_post"),
)
API_PURPOSE = {
    "list_brands": "The brands the key can use.",
    "create_campaign_kit": "Start generating a campaign kit (copy and images) for a brand; returns a job (202).",
    "get_job": "Status and result of a campaign-kit job.",
    "list_creatives": "Recent creatives (copy and image URLs), optionally for one brand.",
    "request_approval": "Ask the client to approve items; returns the approval and a signed review link.",
    "schedule_post": "Schedule an organic post (held for approval when the client requires sign-off).",
}
# MCP tools: (tool name, service function). The tool list is checked against the server.
MCP_TOOLS: tuple[tuple[str, str], ...] = (
    ("list_brands", "list_brands"), ("create_campaign_kit", "create_campaign_kit"), ("get_job", "get_job"),
    ("list_creatives", "list_creatives"), ("request_approval", "request_approval"),
    ("schedule_post", "schedule_post"),
)
KEY_ROUTES: tuple[tuple[str, str], ...] = (
    ("GET", "/account/api-keys"), ("POST", "/account/api-keys"), ("DELETE", "/account/api-keys/{kid}"),
)

# what each permission unlocks (the permission keys themselves come from auth.PERMISSIONS;
# a test fails if one is added without a line here)
PERM_SCOPE = {
    "campaigns.manage": "Generate and edit campaigns, brands and creatives; schedule and publish posts.",
    "campaigns.view": "View campaigns and creatives.",
    "tokens.add": "Buy credit packs and add-ons.",
    "billing.plan": "Change, cancel or withdraw from the plan; switch overage on or off when offered.",
    "members.manage": "Invite, add and remove members and change their permissions (only the owner grants it).",
    "keys.manage": "Create and revoke API keys; set own AI provider keys (engines).",
    "ads.spend": "Connect ad accounts, set spend caps, launch and activate paid campaigns.",
    "clients.manage": "Client workspaces, approvals, review links and white-label settings.",
}
STATUS_NOTE = {
    "pending": "Created, waiting for its time.",
    "scheduled": "Planned in AdPilot's scheduler.",
    "retrying": "A temporary error; the next attempt is planned.",
    "processing": "The network is still processing the media (Instagram containers).",
    "publishing": "Being sent right now.",
    "posted": "Live on the network.",
    "scheduled_remote": "Handed to Facebook's own scheduler.",
    "failed": "Permanent error, out of retries, or interrupted mid-send (check and retry).",
    "needs_reconnect": "The network rejected the access token; reconnect the account.",
    "awaiting_approval": "Held until the client approves.",
    "canceled": "Cancelled before it went live.",
}


def scope_of(fn_name: str) -> str:
    """The API-key scope a service function requires (``need(p, "<scope>")``)."""
    from .api import agency_api

    src = inspect.getsource(getattr(agency_api, fn_name))
    m = re.search(r'need\(p,\s*"([a-z_]+)"\)', src)
    return m.group(1) if m else ""


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _r(text: str, fx: dict) -> str:
    return kb.render(text, LANG, fx)


def _ps(fx: dict, *texts: str) -> str:
    return "".join(f"<p>{_r(t, fx)}</p>" for t in texts)


def _ul(fx: dict, *items: str) -> str:
    return '<ul class="kb-list">' + "".join(f"<li>{_r(t, fx)}</li>" for t in items) + "</ul>"


def _table(caption: str, head: list[str], rows: list[list[str]]) -> str:
    """``rows`` cells are already-safe HTML."""
    th = "".join(f'<th scope="col">{escape(h)}</th>' for h in head)
    body = "".join("<tr>" + f'<th scope="row">{r[0]}</th>' + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>"
                   for r in rows)
    return (f'<div class="kb-tw" role="region" aria-label="{escape(caption)}" tabindex="0"><table class="kb-table">'
            f'<caption class="sr">{escape(caption)}</caption><thead><tr>{th}</tr></thead><tbody>{body}</tbody>'
            "</table></div>")


def _code(s: str) -> str:
    return f"<code>{escape(s)}</code>"


# --------------------------------------------------------------------------- #
# sections
# --------------------------------------------------------------------------- #
def s_overview(fx):
    return _ps(
        fx,
        "AdPilot is a multi-tenant AI advertising studio: a workspace adds a brand by its website address, AdPilot "
        "reads the site, saves a brand kit, and generates ad copy, images and video that can be edited, downloaded, "
        "scheduled and published to the connected social networks.",
        "The service is a FastAPI application running in Cloudflare Containers behind Cloudflare Workers; workspace "
        "data is stored by {host_provider} in the EU ({host_location}, {host_region}). Text, image and video "
        "generation use several AI providers with automatic failover; some of them process data outside the EU "
        "(see [privacy](/privacy)).",
        "This page describes what the code does. Step-by-step guides in five languages are in the "
        "[help center](/help).",
    )


def s_accounts(fx):
    return _ps(
        fx,
        "The very first account created on a fresh installation becomes the platform administrator (the operator). "
        "When ADPILOT_SETUP_TOKEN is set, that first sign-up must present the token. The platform administrator has "
        "no subscription and is the only user who can open /admin; in production the admin console additionally "
        "requires a session that passed two-factor sign-in (ADPILOT_REQUIRE_ADMIN_MFA can override this).",
        "Every later sign-up creates a new, separate workspace with the new user as its owner, on the Free plan. "
        "Public sign-up can be closed with ADPILOT_OPEN_SIGNUP=false. Passwords need at least 8 characters, and the "
        "terms and privacy acceptance is recorded with the account.",
        "Colleagues join an existing workspace only by invitation (roles member or viewer; the link is valid for "
        "{invite_days} days and pending invitations count against the seat limit) or by being added by someone who "
        "holds [[perm.members.manage]]. An email address that already has a login cannot be invited into another "
        "workspace.",
        "On the Free plan, the email address may have to be confirmed with a {code_digits}-digit code (valid for "
        "{code_min} minutes) before the first generation. Password-reset links are valid for {reset_min} minutes.",
    )


def s_roles(fx):
    from . import auth

    roles = [
        ["owner", escape(kb.label(LANG, "role.owner")), escape("Every permission in the workspace.")],
        ["member", escape(kb.label(LANG, "role.member")),
         escape("Can change data, limited to the permissions granted explicitly.")],
        ["viewer", escape(kb.label(LANG, "role.viewer")),
         escape("Read-only: write endpoints need at least the member rank.")],
    ]
    roles = [[_code(r[0])] + r[1:] for r in roles]
    perms = [[_code(p), escape(kb.label(LANG, "perm." + p)), escape(PERM_SCOPE.get(p, ""))] for p in auth.PERMISSIONS]
    return (
        _ps(fx, "A workspace has {roles} role values; editor is a legacy value treated like member. Owners hold every "
                "permission; every other user holds only the permissions ticked for them. Nobody can grant a "
                "permission they do not hold or change their own, only the owner grants "
                "[[perm.members.manage]], and every change is written to the workspace's audit log.")
        + _table("Roles", ["Role", "Studio label", "Can do"], roles)
        + _table("Permissions", ["Permission", "Studio label", "Unlocks"], perms)
    )


def s_create(fx):
    return _ps(
        fx,
        "The two-click flow ([[nav.studio]] → [[qc.urlLabel]] → [[qc.go]]) reads the site, saves or reuses the "
        "brand and generates the campaign. Defaults: the objective inferred from the site, up to two connected "
        "networks (Meta when none is connected), the site's first language and up to three variants per network, "
        "never more AI images than the remaining credits cover. Advanced options allow 1 to {max_variants} variants.",
        "Each variant appears as soon as it is ready; a failed slot can be retried on its own. When no credits are "
        "left, copy is still written and branded graphics replace AI images. Copy is never charged.",
        "Workspaces on paid plans can add their own AI provider keys ([[perm.keys.manage]]) in [[nav.settings]], "
        "for four vendors only: OpenAI or Gemini (pictures), ElevenLabs (voice-over) and fal.ai (video); any other "
        "vendor is refused. Generations with an own key count against the plan's own-key allowance instead of "
        "credits (see the plan table). Presenter spots never use an own key. The usage panel in [[nav.settings]] "
        "shows [[usage.credits]], [[usage.own]] with [[usage.saved]] (what those generations would have cost in "
        "credits) and [[usage.publishes]] for the current period.",
    ) + _h3("Editor") + _ps(
        fx,
        "Every creative has four sizes (Feed 4:5, Square 1:1, Story 9:16, Landscape 1.91:1), each with its own layer "
        "document and version history. Layers: text, button, logo, shape and image; per-network safe zones; apply a "
        "layout to all sizes; per-network character counters; a brand-rule check on [[ed.saveCopy]]; background "
        "upload, original picture, brand colour or [[ed.bgGenerate]] (an AI background without text, {img_std} "
        "credit). Exports are PNG. Legacy creatives with baked-in text can be rebuilt as layers ([[ed.rebuild]]).",
    ) + _h3("Product photo studio") + _ps(
        fx,
        "[[px.nav]] turns one product photo into 1 to {px_scenes} scenes per run: presets (packshot, lifestyle, "
        "outdoor, flat lay, luxury, seasonal) or a scene described in words. [[px.modeComposite]] keeps the real "
        "product pixels on a generated scene; [[px.modeEdit]] lets an image-edit model render the scene around the "
        "product and is checked for drift (a rejected edit falls back to a generated scene). Runs as a job and is "
        "metered as AI pictures at the chosen quality: the units a run may need are reserved first (two per edit "
        "scene) and every AI picture actually generated is charged, so a rejected edit counts as one picture plus "
        "the generated scene that replaces it; the rest is released. With an own OpenAI or Gemini key on a plan "
        "that allows it, the run uses only that key and the own-key allowance.",
    ) + _h3("Video") + _ps(
        fx,
        "Spots of {min_s} to {max_s} seconds with voice-over, music, captions and an end card, edited on a "
        "timeline. Credits per started {block_s} seconds: motion graphic {w_motion} (stills and text, no AI "
        "footage), draft {w_draft}, standard {w_standard}, premium {w_premium}, 4K {w_4k}. Re-rendering charges only "
        "the shots that changed; a shot no engine could produce falls back to a brand colour and is not charged, and "
        "a failed render is refunded. Video is not available on Free.",
        "Captions are drawn by AdPilot's own composer in five styles ([[vx.capStyle]]: [[vx.cs.box]], "
        "[[vx.cs.highlight]], [[vx.cs.oneword]], [[vx.cs.slam]], [[vx.cs.topline]]), timed word by word from the "
        "house voice-over when there is one and estimated from the text otherwise. Before the final pass every "
        "caption is checked against the platform's safe zone, a minimum size, a minimum contrast and the logo, "
        "headline, watermark and end card; a failing caption is moved to the next clear spot or enlarged, never "
        "dropped, and the render result reports how many were moved.",
        "[[vx.animate]] on a creative card turns its saved picture into one {animate_card_s}-second image-to-video "
        "clip without end card or sound (POST /videos/animate accepts {animate_min} to {animate_max} seconds and a "
        "quality; the card asks for standard when it is available). It is billed as one {block_s}-second block at "
        "that quality, on the account's own fal.ai key when the plan allows it, and edited like any spot.",
        "[[vx.pr]] (presenter spot): a person's photo says a script of up to {pr_chars} characters through a "
        "talking-avatar model with a house voice, {pr_min_s} to {pr_max_s} seconds of speech. It runs on AdPilot's "
        "engines only, never on an own key, and is billed as standard video ({w_standard} credits) per started "
        "{block_s} seconds of speech produced. The result shows a realistic person saying words they never said, "
        "so the studio shows the Article 50(4) disclosure note next to it (see Legal). Two tiers: standard and, "
        "from the Business plan, premium ({w_premium} credits per block) on a higher-fidelity engine; the standard "
        "chain has two engines in failover order. Cast presenters (POST /presenters/cast, GET /presenters) are "
        "synthetic people a brand keeps: four AI-marked portraits for a one-time {cast_credits}-credit fee, a "
        "per-brand number set by the plan, then filmed with presenter_id instead of a photo.",
        "[[rx.nav]] (ad remix, house engines only): POST /remix/static edits one of the account's own pictures from "
        "a prompt (+ up to {remix_refs} own reference pictures), {remix_credits} image credits; POST /remix/clone "
        "makes a new ad in the format of an uploaded reference video (POST /media/upload-video, MP4 up to "
        "{video_upload_mb} MB; 8 to {clone_max_s} seconds; prompt and/or script; up to {clone_refs} product pictures), "
        "{clone_credits} video credits per started {block_s}-second block ({clone_hd_credits} in 1080p); "
        "POST /remix/restyle gives the account's own clip (up to {restyle_max_s} seconds) a new look, "
        "{restyle_credits} credits ({restyle_hd_credits} in 1080p), source audio kept unless keep_audio is false. "
        "Clone and restyle need rights_confirmed: true (422 rights_required otherwise); every prompt and script first "
        "passes the Compliance shield with the brand's rules (422 compliance_blocked with the issues; nothing is "
        "reserved). GET /remix/runs lists the runs with the catalog (what the plan includes, availability, credits); "
        "a clone is marked trainedAlgorithmicMedia, a static remix or restyle compositeSynthetic.",
        "[[ct.nav]] (cartoon style pack, house engines only): POST /cartoon/stills redraws one of the account's own "
        "pictures in one of {cartoon_styles} looks (style, an optional note, format, optionally one of the brand's "
        "mascots), {cartoon_credits} image credits, two edit engines in failover order; the Free plan has "
        "{cartoon_trial} watermarked stills to try (402 cartoon_trial after that). POST /mascots/cast makes a brand "
        "mascot from a name and a brief (or the brand's own drawing as image_id): a base picture plus {mascot_poses} "
        "poses of the same character on the house character model, {mascot_credits} credits once, a number per "
        "brand set by the plan (402 cast_limit); GET /mascots, PATCH /mascots/{{id}} (name, chosen_image_id), "
        "DELETE /mascots/{{id}}. Notes and briefs pass the Compliance shield (422 compliance_blocked). "
        "GET /cartoon/runs lists the stills with the catalog (plan, availability, credits, styles, trial) and the "
        "brand's ready mascots; a still is marked compositeSynthetic, a mascot sheet trainedAlgorithmicMedia.",
    ) + _h3("Intelligence") + _ul(
        fx,
        "[[ip.scoreTitle]]: a 0–100 score with a breakdown and one-click fixes; approvals and rejections feed the "
        "brand memory.",
        "[[ip.nav.memory]]: versioned voice, tone, approved claims, mandatory disclaimers, banned words, "
        "competitors, products and markets, read by every generation for the brand.",
        "[[ip.nav.radar]]: reads the Meta Ad Library (when the platform has connected it) and competitor sites, "
        "clusters their messages and suggests open angles; [[ip.r.beat]] saves a counter-brief.",
        "[[ip.nav.markets]]: localized campaigns for {markets} European markets in {languages} languages with local "
        "holidays; prices keep their own currency and are never converted.",
        "[[ip.nav.compliance]]: per-market claim checks and each network's AI-content labels. [[intel.view]] reads "
        "real products, prices, offers and reviews from the brand's site.",
    )


def _h3(t: str) -> str:
    return f"<h3>{escape(t)}</h3>"


def s_publishing(fx):
    rows = []
    for r in kb.network_rows():
        gate = (_code(r["approval_env"]) + (" (not approved yet)" if r["gated"] else " (approved)")) \
            if r["approval_env"] else "—"
        rows.append([escape(r["name"]), escape(r["target"]), escape(", ".join(r["formats"])),
                     " ".join(_code(s) for s in r["scopes"]), gate,
                     "yes" if r["ai_label"] else "—"])
    return _ps(
        fx,
        "Tenants connect their accounts with OAuth on each network's own site; they never create a developer app. "
        "The platform operator registers one app per network and sets its credentials on the backend. Access "
        "tokens are stored encrypted (AES-256-GCM). Only the workspace owner can connect networks.",
    ) + _table("Publishing networks", ["Network", "Posts to", "Formats", "OAuth scopes", "Partner approval",
                                       "AI label set"], rows) + _ps(
        fx,
        "A network with a partner-approval switch refuses connections and posts (before a publish is reserved) "
        "until the network has approved the app and the operator has set that switch.",
    ) + _h3("Publish all, slots and Undo") + _ps(
        fx,
        "[[res.publishAll]] schedules every variant only on the connected accounts of its own network. The first "
        "post is at least {lead} minutes ahead; then at most one post every {spacing} hours per account, only "
        "between {win_start} and {win_end} in the brand's time zone (or the browser's), with networks staggered by "
        "{stagger} minutes. [[pub.undo]] cancels what is not live yet and releases the publishes; posts already "
        "live or being sent are kept and reported.",
    ) + _h3("Publish sheet") + _ps(
        fx,
        "[[card.publish]] / [[res.publishMore]] opens the sheet: destinations, per-network caption with length and "
        "hashtag checks, format (post, carousel, reel, story where supported), now or scheduled with a time zone, "
        "all variants, and a preflight check ([[pub.check]]) with per-network previews.",
    ) + _h3("Scheduler and publishes") + _ps(
        fx,
        "Each destination is one post and one publish. A publish is reserved when the post is scheduled, in the "
        "billing period in which the post goes live; cancelling, deleting or Undo before it goes live, and a failed "
        "attempt, release it. Posts held for client approval also hold their publish. Moving a post in the calendar "
        "to another period moves its reservation, or is refused when that period is full.",
        "Temporary and rate-limit errors are retried with a doubling back-off from 60 seconds (capped at one hour) "
        "up to {retries} attempts; authentication errors stop at needs_reconnect. A post interrupted mid-send is "
        "never re-sent automatically, so a network that already has it does not get it twice. Facebook posts "
        "planned {fb_min} minutes to {fb_max_days} days ahead are handed to Facebook's own scheduler "
        "(ADPILOT_FB_NATIVE_SCHEDULE, on by default) and fall back to AdPilot's scheduler if Facebook refuses.",
    ) + _table("Post statuses", ["Status", "Studio label", "Meaning"],
               [[_code(s), escape(kb.label(LANG, "pub.status." + s)), escape(STATUS_NOTE.get(s, ""))]
                for s in _statuses()]) + _ps(
        fx,
        "The content calendar ([[pub.calendar]]) shows every post by month or week, filters by status and brand, "
        "supports drag-to-reschedule and offers retry, reschedule and delete per post.",
    )


def _statuses():
    from .publish import scheduler

    return scheduler.STATUSES


def s_clients(fx):
    return _ps(
        fx,
        "On {agency_plans}: client workspaces (within the brand limit), per-client approval requirement, signed "
        "review links, white-label branding and custom review domains ({domains}). Managing them needs "
        "[[perm.clients.manage]].",
        "When a client requires approval ([[ag.needsApproval]]), posts for that client's brands are created as "
        "awaiting_approval and are never sent before approval. A review link is HMAC-signed, valid from {link_min} "
        "hour to {link_max} days (default {link_default_days} days), revocable, and needs no account; the reviewer "
        "can pin comments to a point of an image or a moment of a video and approve or request changes. Approval "
        "releases the held posts to their schedule. The review page is available in five languages.",
        "[[ag.usageCsv]] exports credits, publishes and ad spend per client and month.",
    )


def s_ads(fx):
    return _ps(
        fx,
        "Paid campaigns can be launched on {paid_networks}. The workspace connects its own Meta ad account; Meta "
        "bills the ad spend to that account. A launch needs [[perm.ads.spend]], spend caps set in the ad account's "
        "currency (per launch per day, all campaigns per day, all campaigns per month), the typed confirmation "
        "phrase and the user's password. Every campaign is created paused; activation asks for the password again "
        "and re-checks the caps. Reaching the monthly cap pauses active campaigns.",
        "Creative fatigue handling ([[ag.mode]]) is off, ask (queue new variants for approval) or, on {auto_plans}, "
        "autopilot (swap automatically; the owner confirms with a password).",
    )


def s_plans(fx):
    from .payments import pricing_html

    trial = (_ps(fx, "{trial_plans} include a {trial_days}-day trial, once per workspace and only if it never had a "
                     "subscription. A card is required; without one on file at the end, the trial is cancelled.")
             if fx.get("has_trial") else "")
    if fx.get("ov_available"):
        ov = _ps(fx, "Overage is offered. It is off for every workspace until its owner (or a member with "
                     "[[perm.billing.plan]]) switches it on in [[bill.nav]] with a monthly cap between {cap_min} and "
                     "{cap_max}; past the allowance, extra units are charged per unit, excluding VAT, and requests "
                     "stop at the cap. It is never available on Free.")
    else:
        ov = _ps(fx, "Overage is not offered at the moment: when an allowance is used up, AI images, video and "
                     "publishing stop until the next period or a purchased pack, so a workspace is never charged "
                     "more than its plan and the packs it buys. If overage is offered later it stays off for every "
                     "workspace until the owner switches it on, always with a monthly cap between {cap_min} and "
                     "{cap_max}, and never on Free.")
    return _ps(
        fx,
        "Plan allowances renew every billing period and unused ones expire; annual plans are paid once a year with a "
        "monthly allowance (up to {save_pct}% less than twelve monthly payments). Purchased credits and publish packs "
        "carry over. On Free, the {free_credits} credits are granted once and the {free_publishes} publishes renew "
        "monthly; pictures made on Free carry a burned-in watermark. Prices: [pricing](/#pricing).",
    ) + pricing_html.compare_table(LANG).replace('id="cmp-h"', 'id="kb-cmp-h"').replace(
        'aria-labelledby="cmp-h"', 'aria-labelledby="kb-cmp-h"') + pricing_html.weights_table(LANG) + trial + \
        _h3("Overage") + ov + _h3("Prices and VAT") + _ps(
        fx,
        "Prices are set net of VAT in Stripe. The public pricing page shows consumers the total including the VAT "
        "of their country (Cyprus, {cy_rate}%, when the country is unknown); businesses can switch to net prices "
        "(“{biz_toggle}”). At checkout Stripe calculates the final amount from the billing address and VAT ID: a "
        "valid VAT ID from another EU country gets the reverse charge, businesses in Cyprus pay {cy_rate}% VAT. The "
        "plan list in the studio's [[bill.nav]] view works the same way: prices including the VAT of the detected "
        "country by default, net prices with the same “{biz_toggle}” box.",
        "Payments, invoices and the customer portal ([[bill.manage]]) are handled by Stripe; a plan or credit change "
        "takes effect when Stripe's signed webhook confirms the payment.",
    )


def s_api(fx):
    from .api import routes_api  # noqa: F401  (the router the rows are checked against)

    rows = [[_code(f"{m} {p}"), _code(scope_of(fn)), escape(API_PURPOSE[fn])] for m, p, fn in API_ROUTES]
    tools = [[_code(t), _code(scope_of(fn)), escape(API_PURPOSE[fn])] for t, fn in MCP_TOOLS]
    keys = [[_code(f"{m} {p}"), _code("keys.manage"), escape({"GET": "List keys and scopes.",
                                                             "POST": "Create a key (the secret is shown once).",
                                                             "DELETE": "Revoke a key."}[m])] for m, p in KEY_ROUTES]
    return _ps(
        fx,
        "On {api_plans}: a REST API under /api/v1 and an MCP server at /mcp (Streamable HTTP) for AI assistants. "
        "Keys are created in [[ag.apiKeys]] by users with [[perm.keys.manage]] (studio session), with one or more "
        "scopes ({scopes}); a workspace can have up to {max_keys} keys. A key acts as the user who created it, "
        "never beyond that user's current permissions and client access, and stops working when the user leaves.",
        "Send the key only in the Authorization: Bearer header, never in a URL. Each key may make {api_rate} "
        "requests per minute; repeated failed attempts are rate limited per client IP.",
    ) + "<pre tabindex=\"0\"><code>curl -H 'Authorization: Bearer adp_…' " + escape(public_site.absolute("/api/v1/brands")) + \
        "</code></pre>" + _table("REST endpoints", ["Endpoint", "Scope", "Purpose"], rows) + \
        _table("MCP tools", ["Tool", "Scope", "Purpose"], tools) + \
        _table("Key management (studio session)", ["Endpoint", "Permission", "Purpose"], keys)


def s_security(fx):
    return _ul(
        fx,
        "Passwords: PBKDF2-SHA256 with {pbkdf2} iterations and a per-password salt; at least 8 characters.",
        "Sessions: an HS256-signed token in an HttpOnly, SameSite=Lax cookie (Secure over HTTPS) for "
        "{session_days} days; [[ops.signOutAll]], a password change or reset and a role change invalidate every "
        "older session.",
        "Two-factor sign-in: TOTP with {mfa_digits}-digit codes and {recovery} single-use recovery codes "
        "([[ops.mfaSetup]]); required for the platform administrator's console in production.",
        "Stored secrets (network access tokens, own provider keys) are encrypted with AES-256-GCM; API keys are "
        "stored only as hashes and shown once.",
        "Server-side fetches of user-supplied URLs go through an SSRF guard: public addresses only, the vetted IP is "
        "connected directly (no DNS rebinding), every redirect is re-checked, with size and time budgets.",
        "Pages send a Content-Security-Policy with a per-response script nonce; studio values rendered as HTML are "
        "escaped.",
    )


def s_privacy(fx):
    from . import legal_pages

    return _ps(
        fx,
        "Workspace data is stored by {host_provider} in the EU ({host_location}, {host_region}). Prompts and brand "
        "material are sent to AI providers to generate copy, images and video; some of them are outside the EU. "
        "Details, processors and rights: [privacy policy](/privacy).",
        "The owner can export the workspace ([[ops.export]], a ZIP with brands, campaigns, posts and media) or "
        "erase it ([[ops.delete]]: password, the word DELETE and, if enabled, the two-factor code; members, brands, "
        "media and connections are deleted and the subscription is cancelled).",
        "AdPilot sets no tracking, analytics or advertising cookies, so no consent is asked for; a short notice "
        "says so. What it "
        "stores in the browser:",
    ) + legal_pages.storage_table(LANG)


def s_legal(fx):
    return _ul(
        fx,
        "Withdrawal (EU consumers, 14 days): the “{withdraw_label}” button in the footer of every page and "
        "[[bill.withdraw]] in [[bill.nav]] open the [withdrawal page](/withdraw). When the consumer asked for an "
        "immediate start, the used share of the period and the consumed credits are kept and the rest is refunded; "
        "the workspace then moves to Free.",
        "Illegal content (EU Digital Services Act): anyone can report it without an account on the "
        "[report page](/report).",
        "AI transparency (EU AI Act Article 50(2)): creatives with an AI-generated picture, generated backgrounds "
        "and every rendered video with AI footage, a generated picture or a synthetic voice-over carry the IPTC "
        "digital source type in XMP metadata: trainedAlgorithmicMedia for raw model output (backgrounds, "
        "generated video clips, the Animate clip, presenter spots) and compositeSynthetic for composites with a "
        "generated part (creatives, product photo studio pictures with a generated scene, assembled spots). A "
        "picture or spot with nothing generated is not marked. Generated copy carries a provenance record "
        "(ai_generated, digitalSourceType, generator, created) in REST and MCP responses, the studio's ZIP download "
        "(copy.csv and provenance.json) and the data export; product photo studio pictures and rendered videos "
        "carry the same record in their job results, and a presenter spot's record also says deep_fake: true. "
        "Publishing sets the network's own AI-content label where its API offers one ({ai_label_networks}).",
        "Visible label (Article 50(4)): disclosing realistic synthetic content is the publisher's duty. "
        "[[kit.aiLabel]] in [[nav.brandkit]] (off by default) appends a label to every caption AdPilot queues "
        "for that brand, in the brand's first language or the brand's own text; captions are unchanged while it is "
        "off. The presenter form says whether the chosen brand has the label on.",
        "Provider: {company}, {email}. Full details: [legal notice](/legal), [terms](/terms).",
    )


SECTIONS: tuple[tuple[str, str, object], ...] = (
    ("overview", "Overview", s_overview),
    ("accounts", "Accounts and workspaces", s_accounts),
    ("roles", "Roles and permissions", s_roles),
    ("create", "Creating: campaigns, editor, video, intelligence", s_create),
    ("publishing", "Publishing", s_publishing),
    ("clients", "Clients, approvals and white-label", s_clients),
    ("ads", "Paid ads", s_ads),
    ("plans", "Plans, credits and billing", s_plans),
    ("api", "API and MCP", s_api),
    ("security", "Security", s_security),
    ("privacy", "Privacy, data and cookies", s_privacy),
    ("legal", "Withdrawal, reports and AI transparency", s_legal),
)

UI = {
    "title": "Documentation",
    "description": ("AdPilot technical documentation: accounts and roles, the creation flow, publishing networks and "
                    "scheduling, approvals, paid ads, plans and billing, the REST API and MCP server, security and "
                    "privacy."),
    "kick": "Documentation",
    "lead": ("How AdPilot works, for administrators and developers. Numbers, lists and limits on this page are read "
             "from the code that enforces them."),
    "toc": "Contents",
    "nav_label": "Documentation sections",
    "nav_home": "Home", "nav_help": "Help center", "nav_pricing": "Pricing", "nav_studio": "Open the studio",
    "skip": "Skip to content",
    "top": "Back to top",
}


def section(sid: str, title: str, fn, fx: dict) -> str:
    return (f'<section class="kb-art" id="{sid}" aria-labelledby="{sid}-h"><h2 id="{sid}-h">{escape(title)}</h2>'
            f"{fn(fx)}"
            f'<p class="kb-totop"><a href="#main">{escape(UI["top"])}</a></p></section>')


def toc() -> str:
    return '<ul class="kb-tocl"><li class="kb-tg"><ul>' + "".join(
        f'<li><a href="#{sid}">{escape(t)}</a></li>' for sid, t, _ in SECTIONS) + "</ul></li></ul>"


_TOKEN = re.compile(r"\{\{([a-z0-9_]+)\}\}")
_BLOCK = re.compile(r"<!--D:([a-z_]+)-->")


def render(template: Optional[str] = None) -> str:
    fx = kb.facts(LANG)
    fx.setdefault("company", company.NAME)
    html = template if template is not None else TEMPLATE.read_text(encoding="utf-8")
    blocks = {"toc": toc, "sections": lambda: "".join(section(s, t, f, fx) for s, t, f in SECTIONS)}
    html = _TOKEN.sub(lambda m: escape(UI[m.group(1)], quote=True), html)
    return _BLOCK.sub(lambda m: blocks[m.group(1)]() if m.group(1) in blocks else "", html)


def respond(request):
    return public_site.respond(request, "/docs", render())
