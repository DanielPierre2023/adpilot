"""Documentation text (``GET /docs``), English — the reference every other language follows.

Markup: ``{fact}``, a studio label key in double square brackets and ``[text](/path)``
(see :mod:`adpilot.kb`).
Every language module has exactly the same keys, and every list the same length. Code
that the page shows (routes, scopes, MCP tool names, permission and status keys, env
variable names in tables) is not here: it is built in :mod:`adpilot.docs_page`. Names
that appear inside a sentence (env variables, ``/api/v1``, ``awaiting_approval``,
product names) stay exactly as written in every language.
"""

C = {
    "ui": {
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
        "lang_label": "Language",
        "skip": "Skip to content",
        "top": "Back to top",
    },
    # table captions (also the accessible name of the scroll region) and column headers
    "tables": {
        "roles": {"caption": "Roles", "cols": ["Role", "Studio label", "Can do"]},
        "perms": {"caption": "Permissions", "cols": ["Permission", "Studio label", "Unlocks"]},
        "networks": {"caption": "Publishing networks",
                     "cols": ["Network", "Posts to", "Formats", "OAuth scopes", "Partner approval", "AI label set"]},
        "statuses": {"caption": "Post statuses", "cols": ["Status", "Studio label", "Meaning"]},
        "rest": {"caption": "REST endpoints", "cols": ["Endpoint", "Scope", "Purpose"]},
        "mcp": {"caption": "MCP tools", "cols": ["Tool", "Scope", "Purpose"]},
        "keys": {"caption": "Key management (studio session)", "cols": ["Endpoint", "Permission", "Purpose"]},
    },
    # what each role can do (role keys: auth.ROLES)
    "roles": {
        "owner": "Every permission in the workspace.",
        "member": "Can change data, limited to the permissions granted explicitly.",
        "viewer": "Read-only: write endpoints need at least the member rank.",
    },
    # what each permission unlocks (keys: auth.PERMISSIONS; a test fails if one is missing)
    "perms": {
        "campaigns.manage": "Generate and edit campaigns, brands and creatives; schedule and publish posts.",
        "campaigns.view": "View campaigns and creatives.",
        "tokens.add": "Buy credit packs and add-ons.",
        "billing.plan": "Change, cancel or withdraw from the plan; switch overage on or off when offered.",
        "members.manage": "Invite, add and remove members and change their permissions (only the owner grants it).",
        "keys.manage": "Create and revoke API keys; set own AI provider keys (engines).",
        "ads.spend": "Connect ad accounts, set spend caps, launch and activate paid campaigns.",
        "clients.manage": "Client workspaces, approvals, review links and white-label settings.",
    },
    # what each post status means (keys: publish.scheduler.STATUSES)
    "statuses": {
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
    },
    # what each REST route / MCP tool does (keys: the service function in api/agency_api.py)
    "api": {
        "list_brands": "The brands the key can use.",
        "create_campaign_kit": "Start generating a campaign kit (copy and images) for a brand; returns a job (202).",
        "get_job": "Status and result of a campaign-kit job.",
        "list_localizations": "List up to 30 approved video translations for one brand. Supply the brand slug in brand. Results contain metadata only.",
        "list_creatives": "Recent creatives (copy and image URLs), optionally for one brand.",
        "request_approval": "Ask the client to approve items; returns the approval and a signed review link.",
        "schedule_post": "Schedule an organic post (held for approval when the client requires sign-off).",
    },
    # key management routes, by HTTP method
    "keys": {
        "GET": "List keys and scopes.",
        "POST": "Create a key (the secret is shown once).",
        "DELETE": "Revoke a key.",
    },
    # what a network connection posts to (keys: the network key; English equals the connector's target_label)
    "targets": {
        "meta": "Facebook Page, Instagram professional account",
        "linkedin": "Company page",
        "tiktok": "Creator account",
        "x": "Profile",
        "pinterest": "Board",
        "youtube": "Channel",
        "threads": "Profile",
        "google_business": "Business location",
        "reddit": "Profile",
        "snapchat": "Public Profile",
    },
    # post formats (keys: kb.FORMATS labels)
    "formats": {"image": "image", "video": "video", "carousel": "carousel", "story": "story", "reel": "reel"},
    "sections": {
        "overview": {
            "title": "Overview",
            "p": [
                ("AdPilot is a multi-tenant AI advertising studio: a workspace adds a brand by its website address, "
                 "AdPilot reads the site, saves a brand kit, and generates ad copy, images and video that can be "
                 "edited, downloaded, scheduled and published to the connected social networks."),
                ("The service is a FastAPI application running in Cloudflare Containers behind Cloudflare Workers; "
                 "workspace data is stored by {host_provider} in the EU ({host_location}, {host_region}). Text, image "
                 "and video generation use several AI providers with automatic failover; some of them process data "
                 "outside the EU (see [privacy](/privacy))."),
                ("This page describes what the code does. Step-by-step guides in five languages are in the "
                 "[help center](/help)."),
            ],
        },
        "accounts": {
            "title": "Accounts and workspaces",
            "p": [
                ("The very first account created on a fresh installation becomes the platform administrator (the "
                 "operator). When ADPILOT_SETUP_TOKEN is set, that first sign-up must present the token. The platform "
                 "administrator has no subscription and is the only user who can open /admin; in production the admin "
                 "console additionally requires a session that passed two-factor sign-in (ADPILOT_REQUIRE_ADMIN_MFA "
                 "can override this)."),
                ("Every later sign-up creates a new, separate workspace with the new user as its owner, on the Free "
                 "plan. Public sign-up can be closed with ADPILOT_OPEN_SIGNUP=false. Passwords need at least 8 "
                 "characters, and the terms and privacy acceptance is recorded with the account."),
                ("Colleagues join an existing workspace only by invitation (roles member or viewer; the link is valid "
                 "for {invite_days} days and pending invitations count against the seat limit) or by being added by "
                 "someone who holds [[perm.members.manage]]. An email address that already has a login cannot be "
                 "invited into another workspace."),
                ("On the Free plan, the email address may have to be confirmed with a {code_digits}-digit code (valid "
                 "for {code_min} minutes) before the first generation. Password-reset links are valid for {reset_min} "
                 "minutes."),
            ],
        },
        "roles": {
            "title": "Roles and permissions",
            "p": [
                ("A workspace has {roles} role values; editor is a legacy value treated like member. Owners hold every "
                 "permission; every other user holds only the permissions ticked for them. Nobody can grant a "
                 "permission they do not hold or change their own, only the owner grants [[perm.members.manage]], and "
                 "every change is written to the workspace's audit log."),
            ],
        },
        "create": {
            "title": "Creating: campaigns, editor, video, intelligence",
            "p": [
                ("Behind every generation sits AdPilot's creative council: a brand strategist, a marketing strategist, an SEO and GEO specialist, a social and virality specialist, a media budget specialist, a copy chief, a market and competitor analyst, a native linguist for every offered language, an art director and photographer, a film director, a comedy writer and character designer, a presenter coach and a creative review board. They share one bar — nothing common, a story with a relief, specific and true, native in the target language, fit for the network — and the review board rewrites anything a competent human agency could have written."),
                ("The two-click flow ([[nav.studio]] → [[qc.urlLabel]] → [[qc.go]]) reads the site, saves or reuses "
                 "the brand and generates the campaign. Defaults: the objective inferred from the site, up to two "
                 "connected networks (Meta when none is connected), the site's first language and up to three "
                 "variants per network, never more AI images than the remaining credits cover. Advanced options allow "
                 "1 to {max_variants} variants."),
                ("Each variant appears as soon as it is ready; a failed slot can be retried on its own. When no "
                 "credits are left, copy is still written and branded graphics replace AI images. Copy is never "
                 "charged."),
                ("Workspaces on paid plans can add their own AI provider keys ([[perm.keys.manage]]) in "
                 "[[nav.settings]], for four vendors only: OpenAI or Gemini (pictures), ElevenLabs (voice-over) and "
                 "fal.ai (video); any other vendor is refused. Generations with an own key count against the plan's "
                 "own-key allowance instead of credits (see the plan table). Presenter spots never use an own key. The "
                 "usage panel in [[nav.settings]] shows [[usage.credits]], [[usage.own]] with [[usage.saved]] (what "
                 "those generations would have cost in credits) and [[usage.publishes]] for the current period."),
            ],
            "editor_h": "Editor",
            "editor": [
                ("Every creative has four sizes (Feed 4:5, Square 1:1, Story 9:16, Landscape 1.91:1), each with its "
                 "own layer document and version history. Layers: text, button, logo, shape and image; per-network "
                 "safe zones; apply a layout to all sizes; per-network character counters; a brand-rule check on "
                 "[[ed.saveCopy]]; background upload, original picture, brand colour or [[ed.bgGenerate]] (an AI "
                 "background without text, {img_std} credit). Exports are PNG. Legacy creatives with baked-in text "
                 "can be rebuilt as layers ([[ed.rebuild]])."),
            ],
            "photo_h": "Product photo studio",
            "photo": [
                ("[[px.nav]] turns one product photo into 1 to {px_scenes} scenes per run: presets (packshot, "
                 "lifestyle, outdoor, flat lay, luxury, seasonal) or a scene described in words. [[px.modeComposite]] "
                 "keeps the real product pixels on a generated scene; [[px.modeEdit]] lets an image-edit model render "
                 "the scene around the product and is checked for drift (a rejected edit falls back to a generated "
                 "scene). Runs as a job and is metered as AI pictures at the chosen quality: the units a run may need "
                 "are reserved first (two per edit scene) and every AI picture actually generated is charged, so a "
                 "rejected edit counts as one picture plus the generated scene that replaces it; the rest is "
                 "released. With an own OpenAI or Gemini key on a plan that allows it, the run uses only that key and "
                 "the own-key allowance."),
            ],
            "video_h": "Video",
            "video": [
                ("Spots of {min_s} to {max_s} seconds with voice-over, music, captions and an end card, edited on a "
                 "timeline. Credits per started {block_s} seconds: motion graphic {w_motion} (stills and text, no AI "
                 "footage), draft {w_draft}, standard {w_standard}, premium {w_premium}, 4K {w_4k}. Re-rendering "
                 "charges only the shots that changed; a shot no engine could produce falls back to a brand colour "
                 "and is not charged, and a failed render is refunded. Video is not available on Free."),
                ("Captions are drawn by AdPilot's own composer in five styles ([[vx.capStyle]]: [[vx.cs.box]], "
                 "[[vx.cs.highlight]], [[vx.cs.oneword]], [[vx.cs.slam]], [[vx.cs.topline]]), timed word by word "
                 "from the house voice-over when there is one and estimated from the text otherwise. Before the "
                 "final pass every caption is checked against the platform's safe zone, a minimum size, a minimum "
                 "contrast and the logo, headline, watermark and end card; a failing caption is moved to the next "
                 "clear spot or enlarged, never dropped, and the render result reports how many were moved. The "
                 "on-screen title is placed per scene from a sample frame of the footage: above a detected face when "
                 "there is headroom, else below it; the title band and the face are passed to the caption planner as "
                 "regions to avoid. The end card's closing line is cleaned of the button label and the link, which the "
                 "card draws on its own, so neither appears twice."),
                ("[[vx.animate]] on a creative card turns its saved picture into one {animate_card_s}-second "
                 "image-to-video clip without end card or sound (POST /videos/animate accepts {animate_min} to "
                 "{animate_max} seconds and a quality; the card asks for standard when it is available). It is billed "
                 "as one {block_s}-second block at that quality, on the account's own fal.ai key when the plan allows "
                 "it, and edited like any spot."),
                ("[[vx.pr]] (presenter spot): a person's photo says a script of up to {pr_chars} characters through a "
                 "talking-avatar model with a house voice, {pr_min_s} to {pr_max_s} seconds of speech. It runs on "
                 "AdPilot's engines only, never on an own key, and is billed as standard video ({w_standard} credits) "
                 "per started {block_s} seconds of speech produced. The result shows a realistic person saying words "
                 "they never said, so the studio shows the Article 50(4) disclosure note next to it (see Legal). Two "
                 "tiers: standard and, from the Business plan, premium ({w_premium} credits per block) on a "
                 "higher-fidelity engine; the standard chain has two engines in failover order. Cast presenters (POST "
                 "/presenters/cast, GET /presenters) are synthetic people a brand keeps: four AI-marked portraits for "
                 "a one-time {cast_credits}-credit fee, a per-brand number set by the plan, then filmed with "
                 "presenter_id instead of a photo. GET /presenters also returns house: the platform's six default "
                 "presenters (seeded once on the house engines, no credits), which every account may film but not "
                 "rename or delete."),
                ("[[rx.nav]] (ad remix, house engines only): POST /remix/static edits one of the account's own "
                 "pictures from a prompt (+ up to {remix_refs} own reference pictures), {remix_credits} image credits; "
                 "POST /remix/clone makes a new ad in the format of an uploaded reference video (POST "
                 "/media/upload-video, MP4 up to {video_upload_mb} MB; 8 to {clone_max_s} seconds; prompt and/or "
                 "script; up to {clone_refs} product pictures), {clone_credits} video credits per started "
                 "{block_s}-second block ({clone_hd_credits} in 1080p); POST /remix/restyle gives the account's own "
                 "clip (up to {restyle_max_s} seconds) a new look, {restyle_credits} credits ({restyle_hd_credits} in "
                 "1080p), source audio kept unless keep_audio is false. Clone and restyle need rights_confirmed: true "
                 "(422 rights_required otherwise); every prompt and script first passes the Compliance shield with the "
                 "brand's rules (422 compliance_blocked with the issues; nothing is reserved). GET /remix/runs lists "
                 "the runs with the catalog (what the plan includes, availability, credits); a clone is marked "
                 "trainedAlgorithmicMedia, a static remix or restyle compositeSynthetic."),
                ("[[ct.nav]] (cartoon style pack, house engines only): POST /cartoon/stills redraws one of the "
                 "account's own pictures in one of {cartoon_styles} looks (style, an optional note, format, optionally "
                 "one of the brand's mascots), {cartoon_credits} image credits, two edit engines in failover order; "
                 "the Free plan has {cartoon_trial} watermarked stills to try (402 cartoon_trial after that). POST "
                 "/mascots/cast makes a brand mascot from a name and a brief (or the brand's own drawing as "
                 "image_id): a base picture plus {mascot_poses} poses of the same character on the house character "
                 "model, {mascot_credits} credits once, a number per brand set by the plan (402 cast_limit); GET "
                 "/mascots, PATCH /mascots/<id> (name, chosen_image_id), DELETE /mascots/<id>. Notes and briefs pass "
                 "the Compliance shield (422 compliance_blocked). GET /cartoon/runs lists the stills with the catalog "
                 "(plan, availability, credits, styles, trial) and the brand's ready mascots; a still is marked "
                 "compositeSynthetic, a mascot sheet trainedAlgorithmicMedia."),
            ],
            "intel_h": "Intelligence",
            "intel": [
                ("[[ip.scoreTitle]]: a 0–100 score with a breakdown and one-click fixes; approvals and rejections "
                 "feed the brand memory."),
                ("[[ip.nav.memory]]: versioned voice, tone, approved claims, mandatory disclaimers, banned words, "
                 "competitors, products and markets, read by every generation for the brand."),
                ("[[ip.nav.radar]]: reads the Meta Ad Library (when the platform has connected it) and competitor "
                 "sites, clusters their messages and suggests open angles; [[ip.r.beat]] saves a counter-brief."),
                ("[[ip.nav.markets]]: localized campaigns for {markets} European markets in {languages} languages "
                 "with local holidays; prices keep their own currency and are never converted."),
                ("[[ip.nav.compliance]]: per-market claim checks and each network's AI-content labels. "
                 "[[intel.view]] reads real products, prices, offers and reviews from the brand's site."),
            ],
        },
        "agent": {
            "title": "The Agent (side panel)",
            "p": [
                ("The Agent is the studio's global side panel (adpilot/agent/, adpilot/api/routes_agent.py). POST "
                 "/agent/messages takes the brand, the message (up to 4,000 characters), the tier (standard or maxim), an "
                 "optional skill and conversation id, and the panel's context: the view, the selected object's kind and "
                 "id and up to five mentions, as ids only. The backend reads the data itself (the selected creative "
                 "document, the brand memory, the last radar scan, the cached scorecard), strips any markup and fits it "
                 "into a token cap; the browser never sends page text. GET /agent/chats?brand=, GET and DELETE "
                 "/agent/chats/ID, GET /agent/suggestions?brand=&view= and GET /agent/usage complete the API; every call "
                 "checks the brand the way the other brand routes do (an unknown or foreign brand is 404)."),
                ("One exchange is one model call with a closed catalogue of skills (market research, competitor "
                 "analysis, audience, ad copy, Instagram and TikTok analysis, virality analysis; the image variator, "
                 "ad recreation and the creative brief follow), each a council of the specialists from the creative "
                 "pipeline. Without a skill a small routing call picks one from the message. The answer must be typed "
                 "cards (text, list, draft with a copy key, error); prose or an invalid card is refused, refunded and "
                 "answered with the error card agent_no_answer. Conversations are stored per brand and account "
                 "(agent_chats), keep the last 40 turns and are summarised after ten; summaries, not transcripts, feed "
                 "the next prompt."),
                ("Metering (entitlements.take_exchange): Standard costs one credit per {agent_per_credit} exchanges and "
                 "Maxim one credit per exchange; the first exchange of a block takes the credit, the rest of the block "
                 "is free. Each plan brings Agent credits from the house per period ({agent_ladder}), used before the "
                 "plan's own credits and never carried over; Maxim needs a plan that includes it ({agent_maxim_plans}). "
                 "Workspaces on a plan with own keys that hold a text-model key are counted but not charged. Prompt "
                 "caps: Standard 1,500 tokens of stable prefix, 2,000 of context and history and 400 of answer; Maxim "
                 "2,000, 3,000 and 900. The Standard tier runs on the house's everyday text model, never a dearer one; "
                 "the Maxim model is set by the operator."),
                ("Actions (phase 3): a phase-3 skill (variator, recreate, brief) may answer with action cards "
                 "with the fields type, title, action, args and estimate_credits. The server recomputes the estimate from the "
                 "same credit weights the views use, fills the source picture from the selected creative and drops "
                 "proposals the skill may not make. POST /agent/actions with brand, action, args and an optional chat_id runs one: "
                 "remix_static through the remix route (plan feature, media ownership, Compliance shield, credit "
                 "reservation as in the Remix view; 202 with the job), score_variant through the scorer, team_intent "
                 "through the team run, plan_preview through the governed planner with issue=false (at most three "
                 "steps; executed_actions is always 0, publishing stays with the Calendar and the reviewer). Editors "
                 "only; a brand the account cannot see is 404; the Free plan gets the view's own 402 code."),
                ("Context (every message): the prompt carries what AdPilot already holds about the brand, each part fenced "
                 "as data: a KNOWN/UNKNOWN line (site read with product count and currency, languages, brand map, radar, "
                 "memory, connected accounts; a missing piece is named with the view that gathers it), the SITE FACTS "
                 "(products with real prices, offers, positioning, audiences, proof points, objections), the PROFILE from "
                 "the brand kit (tagline, description, audience, value propositions, tone, currency, markets), the brand "
                 "memory, the selection, the last radar scan and the scorecard, within the token budget in that order. "
                 "The rules forbid asking the person for held data or for a scan of a site already read; a model-written "
                 "error card is dropped, so the engine alone raises errors. A failed answer carries diag, the reason, to "
                 "the platform admin only (stripped for every other user)."),
                ("Daily card (phase 4): GET /agent/daily with the brand returns today's card, built on the first read "
                 "and kept per brand per day in the store; every read re-reads the free signals, so a step whose "
                 "cause is gone leaves at once (the note is then rewritten where the plan has it): up to three steps from cached data only (first-run guide, "
                 "radar age, next seven days of the calendar, scorecard, credit balance; never a network call), with the "
                 "view and the panel skill each step maps to. On plans with agent_daily (Business and up) a note from the "
                 "council is written once on the fast model within fixed caps, a house cost; a failed note keeps the "
                 "steps. POST /agent/daily with brand and op (refresh, done, undo, dismiss, plus step for the ticks) is "
                 "for editors; refresh is limited to three a day per brand and answers 429 agent_daily_limit beyond it."),
                ("The operator can pause the Agent for every workspace by removing agent from the intelligence tools "
                 "list; the routes then answer 404 with the code agent_disabled and the panel says the Agent is paused. "
                 "Requests are rate-limited per account."),
            ],
        },
        "publishing": {
            "title": "Publishing",
            "p": [
                ("Tenants connect their accounts with OAuth on each network's own site; they never create a developer "
                 "app. The platform operator registers one app per network and sets its credentials on the backend. "
                 "Access tokens are stored encrypted (AES-256-GCM). Only the workspace owner can connect networks."),
                ("POST /publish/all takes timing \"spaced\" (default: the next free, spaced slots in the general 09:00-21:00 window) or "
                 "\"best\": every post lands inside its network's best engagement window on the audience's clock "
                 "(publish/best_times.py: days and local hours per network from a 2026 engagement study, e.g. Facebook Pages "
                 "Tue-Thu 9-11, Instagram Tue-Thu 11-18, LinkedIn Tue-Thu 9-11), still spaced two hours apart per destination; "
                 "the summary echoes timing. GET /publish/best-times?brand=SLUG&timezone=ZONE lists, per usable destination, "
                 "the window (days with Monday = 0, from, to, why, source), the next opening and the first slot inside it. "
                 "GET /publish/specs carries fold (where the feed hides the caption behind \"more\"), hashtags_best (the "
                 "recommended count; Instagram enforces five per post since December 2025, so more is the warning "
                 "hashtags_many) and weighted (X: links 23, emoji 2, as the validator counts them). Captions lose zero-width and "
                 "other invisible characters before they are checked or sent."),
                ("A photo or video post shows no link card, so the website link travels twice: in the caption behind "
                 "a short call to action in the brand's language (publish/link_line.py), and as the post's FIRST "
                 "COMMENT behind the ad's button label or an objective phrase (publish/first_comment.py: "
                 "subscriptions → sign up, sales → buy now, leads → get in touch, else find out more), posted through "
                 "POST ../comments on the post right after the post is live. POST /publish and /publish/all take the ad's "
                 "cta and objective for that; the preview returns the planned first_comment per destination. The "
                 "comment needs pages_manage_engagement / instagram_manage_comments (requested at connect time only "
                 "when the platform's Meta app has been granted them, never required to publish): without it the post goes out and its result records first_comment.ok=false. "
                 "A post handed to Facebook's native scheduler gets no comment."),
                ("The LINK POST (publish/link_card.py, format \"link\", Facebook only): one picture plus a link is published with POST /PAGE-ID/feed as a link page post, the picture as the card's picture with name (headline), description and a call_to_action button (type from the ad's label in EN/RO/EL/FR/DE or the objective: SIGN_UP, SHOP_NOW, SUBSCRIBE, DOWNLOAD, BOOK_TRAVEL, GET_QUOTE, WATCH_MORE, else LEARN_MORE); the caption carries no link line then. Facebook honours a custom picture/name/description only when the Page owns the link (domain verified for the Page's business in Business Manager); the connector reads GET /?id=LINK&fields=ownership_permissions, field can_customize_link_posts, before every link post (the pre-scrape the reference requires) and the plan (preview, cached an hour per Page and domain) returns link_card (domain, name, description, cta_type, verified, format). The plan always makes one picture plus a link a link post, with link_card.fallback 'photo' (a 'post' asked for) or 'card' (format 'link' asked for) and photo_caption (the photo post's caption with the link line); an unverified pre-check only adds the warning domain_unverified with Facebook's reason. The connector asks again at publish time (a 'no' makes it re-scrape the URL once, POST /?id=LINK&scrape=true, and ask again), ALWAYS sends the custom card first and lets Facebook decide: refused with fallback 'photo' it publishes POST /PAGE-ID/photos with photo_caption; refused with fallback 'card' it re-sends the link post without the custom fields (the card shows the site's own preview). A refused button is retried without it. The result's raw.link_card says what went out: format ('link' or 'post'), custom_picture, verified, button, reason, refused (Facebook's message) and note. Instagram has no link posts. GET /publish/connections/CID/link-ownership?brand=SLUG (owner; or link=URL) is the self-diagnosis: with the Page token it reads GET /me (the Page the token posts as), GET /PAGE-ID?fields=business, GET /BUSINESS-ID/owned_domains and the URL node's ownership_permissions (with one re-scrape on a no), and returns page, business, domains, owned, reason, errors, a diagnosis code (ok, unknown, page_mismatch, no_business, domain_not_in_business, page_not_connected, not_owned) and an English summary naming the missing step."),
            
                ("ENGAGEMENT (score/scorecard.py, publish/insights.py, publish/comment_dm.py). GET "
                 "/publish/scorecard?brand=SLUG reads, per usable destination and with the connection's own token, followers, "
                 "posts of the last 28 days and interactions per post (Facebook Page: followers_count and the posts' "
                 "reactions, comments and shares; Instagram: followers_count, like_count and comments_count; YouTube Data API "
                 "statistics; LinkedIn networkSizes and organizationalEntityShareStatistics; Pinterest user_account analytics; "
                 "Threads insights; X public_metrics), caches the reading an hour (refresh=true reads again) and grades each "
                 "network against its published 2026 benchmark (engagement rate by followers, views or impressions; posts per "
                 "week against the recommended range); the card weighs engagement 55, cadence 30, spread 15 and names the next "
                 "lever. A network that cannot be read answers with reason permission, plan, no_insights, no_token or error "
                 "and the missing permission; PUT /publish/scorecard/manual stores typed figures per brand and connection, "
                 "merged under figures read from the network. Comment-to-DM flows (/publish/dm-flows, dm_flows collection; "
                 "preview, /publish/dm-flows/ID/run, PUT, DELETE) watch the comments of posts published through AdPilot on a "
                 "Facebook Page or Instagram account for up to five folded keywords, post one public reply (rotated) and one "
                 "private reply per comment (POST /TARGET-ID/messages with recipient comment_id; a button template on "
                 "Facebook, the link in the text on Instagram), polled by /publish/run-due every 15 minutes for 14 days per "
                 "post, each comment answered once. Capabilities per connection come from the scopes recorded at connect time "
                 "(pages_read_user_content, pages_manage_engagement, pages_messaging, instagram_manage_comments, "
                 "instagram_manage_messages); a flow that meets a permission error pauses itself as needs_permission. The "
                 "operator switch META_DM_SCOPES=1 adds the messaging scopes to the Facebook sign-in once Meta has granted "
                 "them to the app."),
],
            "gate_pending": "not approved yet",
            "gate_ok": "approved",
            "ai_yes": "yes",
            "gate": [
                ("A network with a partner-approval switch refuses connections and posts (before a publish is "
                 "reserved) until the network has approved the app and the operator has set that switch."),
            ],
            "all_h": "Publish all, slots and Undo",
            "all": [
                ("[[res.publishAll]] schedules every variant only on the connected accounts of its own network. The "
                 "first post is at least {lead} minutes ahead; then at most one post every {spacing} hours per "
                 "account, only between {win_start} and {win_end} in the brand's time zone (or the browser's), with "
                 "networks staggered by {stagger} minutes. [[pub.undo]] cancels what is not live yet and releases the "
                 "publishes; posts already live or being sent are kept and reported."),
            ],
            "sheet_h": "Publish sheet",
            "sheet": [
                ("[[card.publish]] / [[res.publishMore]] opens the sheet: destinations, per-network caption with "
                 "length and hashtag checks, format (post, carousel, reel, story where supported), now or scheduled "
                 "with a time zone, all variants, and a preflight check ([[pub.check]]) with per-network previews."),
            ],
            "sched_h": "Scheduler and publishes",
            "sched": [
                ("Each destination is one post and one publish. A publish is reserved when the post is scheduled, in "
                 "the billing period in which the post goes live; cancelling, deleting or Undo before it goes live, "
                 "and a failed attempt, release it. Posts held for client approval also hold their publish. Moving a "
                 "post in the calendar to another period moves its reservation, or is refused when that period is "
                 "full."),
                ("Temporary and rate-limit errors are retried with a doubling back-off from 60 seconds (capped at one "
                 "hour) up to {retries} attempts; authentication errors stop at needs_reconnect. A post interrupted "
                 "mid-send is never re-sent automatically, so a network that already has it does not get it twice. "
                 "Facebook posts planned {fb_min} minutes to {fb_max_days} days ahead are handed to Facebook's own "
                 "scheduler (ADPILOT_FB_NATIVE_SCHEDULE, on by default) and fall back to AdPilot's scheduler if "
                 "Facebook refuses."),
            ],
            "calendar": [
                ("The content calendar ([[pub.calendar]]) shows every post by month or week, filters by status and "
                 "brand, supports drag-to-reschedule and offers retry, reschedule and delete per post."),
            ],
        },
        "clients": {
            "title": "Clients, approvals and white-label",
            "p": [
                ("On {agency_plans}: client workspaces (within the brand limit), per-client approval requirement, "
                 "signed review links, white-label branding and custom review domains ({domains}). Managing them "
                 "needs [[perm.clients.manage]]."),
                ("When a client requires approval ([[ag.needsApproval]]), posts for that client's brands are created "
                 "as awaiting_approval and are never sent before approval. A review link is HMAC-signed, valid from "
                 "{link_min} hour to {link_max} days (default {link_default_days} days), revocable, and needs no "
                 "account; the reviewer can pin comments to a point of an image or a moment of a video and approve or "
                 "request changes. Approval releases the held posts to their schedule. The review page is available "
                 "in five languages."),
                "[[ag.usageCsv]] exports credits, publishes and ad spend per client and month.",
            ],
        },
        "ads": {
            "title": "Paid ads",
            "p": [
                ("Paid campaigns can be launched on {paid_networks}. The workspace connects its own Meta ad account; "
                 "Meta bills the ad spend to that account. A launch needs [[perm.ads.spend]], spend caps set in the ad "
                 "account's currency (per launch per day, all campaigns per day, all campaigns per month), the typed "
                 "confirmation phrase and the user's password. Every campaign is created paused; activation asks for "
                 "the password again and re-checks the caps. Reaching the monthly cap pauses active campaigns."),
                ("Creative fatigue handling ([[ag.mode]]) is off, ask (queue new variants for approval) or, on "
                 "{auto_plans}, autopilot (swap automatically; the owner confirms with a password)."),
            ],
        },
        "plans": {
            "title": "Plans, credits and billing",
            "p": [
                ("Plan allowances renew every billing period and unused ones expire; annual plans are paid once a "
                 "year with a monthly allowance (up to {save_pct}% less than twelve monthly payments). Purchased "
                 "credits and publish packs carry over. On Free, the {free_credits} credits are granted once and the "
                 "{free_publishes} publishes renew monthly; pictures made on Free carry a burned-in watermark. Prices: "
                 "[pricing](/#pricing)."),
            ],
            "trial": ("{trial_plans} include a {trial_days}-day trial, once per workspace and only if it never had a "
                      "subscription. A card is required; without one on file at the end, the trial is cancelled."),
            "ov_h": "Overage",
            "ov_on": ("Overage is offered. It is off for every workspace until its owner (or a member with "
                      "[[perm.billing.plan]]) switches it on in [[bill.nav]] with a monthly cap between {cap_min} and "
                      "{cap_max}; past the allowance, extra units are charged per unit, excluding VAT, and requests "
                      "stop at the cap. It is never available on Free."),
            "ov_off": ("Overage is not offered at the moment: when an allowance is used up, AI images, video and "
                       "publishing stop until the next period or a purchased pack, so a workspace is never charged "
                       "more than its plan and the packs it buys. If overage is offered later it stays off for every "
                       "workspace until the owner switches it on, always with a monthly cap between {cap_min} and "
                       "{cap_max}, and never on Free."),
            "vat_h": "Prices and VAT",
            "vat": [
                ("Prices are set net of VAT in Stripe. The public pricing page shows consumers the total including the "
                 "VAT of their country (Cyprus, {cy_rate}%, when the country is unknown); businesses can switch to net "
                 "prices (“{biz_toggle}”). At checkout Stripe calculates the final amount from the billing address and "
                 "VAT ID: a valid VAT ID from another EU country gets the reverse charge, businesses in Cyprus pay "
                 "{cy_rate}% VAT. The plan list in the studio's [[bill.nav]] view works the same way: prices including "
                 "the VAT of the detected country by default, net prices with the same “{biz_toggle}” box."),
                ("Payments, invoices and the customer portal ([[bill.manage]]) are handled by Stripe; a plan or credit "
                 "change takes effect when Stripe's signed webhook confirms the payment."),
            ],
        },
        "api": {
            "title": "API and MCP",
            "p": [
                ("On {api_plans}: a REST API under /api/v1 and an MCP server at /mcp (Streamable HTTP) for AI "
                 "assistants. Keys are created in [[ag.apiKeys]] by users with [[perm.keys.manage]] (studio session), "
                 "with one or more scopes ({scopes}); a workspace can have up to {max_keys} keys. A key acts as the "
                 "user who created it, never beyond that user's current permissions and client access, and stops "
                 "working when the user leaves."),
                ("Send the key only in the Authorization: Bearer header, never in a URL. Each key may make {api_rate} "
                 "requests per minute; repeated failed attempts are rate limited per client IP."),
            ],
        },
        "security": {
            "title": "Security",
            "li": [
                "Passwords: PBKDF2-SHA256 with {pbkdf2} iterations and a per-password salt; at least 8 characters.",
                ("Sessions: an HS256-signed token in an HttpOnly, SameSite=Lax cookie (Secure over HTTPS) for "
                 "{session_days} days; [[ops.signOutAll]], a password change or reset and a role change invalidate "
                 "every older session."),
                ("Two-factor sign-in: TOTP with {mfa_digits}-digit codes and {recovery} single-use recovery codes "
                 "([[ops.mfaSetup]]); required for the platform administrator's console in production."),
                ("Stored secrets (network access tokens, own provider keys) are encrypted with AES-256-GCM; API keys "
                 "are stored only as hashes and shown once."),
                ("Server-side fetches of user-supplied URLs go through an SSRF guard: public addresses only, the "
                 "vetted IP is connected directly (no DNS rebinding), every redirect is re-checked, with size and "
                 "time budgets."),
                ("Pages send a Content-Security-Policy with a per-response script nonce; studio values rendered as "
                 "HTML are escaped."),
            ],
        },
        "privacy": {
            "title": "Privacy, data and cookies",
            "p": [
                ("Workspace data is stored by {host_provider} in the EU ({host_location}, {host_region}). Prompts and "
                 "brand material are sent to AI providers to generate copy, images and video; some of them are "
                 "outside the EU. Details, processors and rights: [privacy policy](/privacy)."),
                ("The owner can export the workspace ([[ops.export]], a ZIP with brands, campaigns, posts and media) "
                 "or erase it ([[ops.delete]]: password, the word DELETE and, if enabled, the two-factor code; "
                 "members, brands, media and connections are deleted and the subscription is cancelled)."),
                ("AdPilot sets no tracking, analytics or advertising cookies, so no consent is asked for; a short "
                 "notice says so. What it stores in the browser:"),
            ],
        },
        "legal": {
            "title": "Withdrawal, reports and AI transparency",
            "li": [
                ("Withdrawal (EU consumers, 14 days): the “{withdraw_label}” button in the footer of every page and "
                 "[[bill.withdraw]] in [[bill.nav]] open the [withdrawal page](/withdraw). When the consumer asked for "
                 "an immediate start, the used share of the period and the consumed credits are kept and the rest is "
                 "refunded; the workspace then moves to Free."),
                ("Illegal content (EU Digital Services Act): anyone can report it without an account on the "
                 "[report page](/report)."),
                ("AI transparency (EU AI Act Article 50(2)): creatives with an AI-generated picture, generated "
                 "backgrounds and every rendered video with AI footage, a generated picture or a synthetic voice-over "
                 "carry the IPTC digital source type in XMP metadata: trainedAlgorithmicMedia for raw model output "
                 "(backgrounds, generated video clips, the Animate clip, presenter spots) and compositeSynthetic for "
                 "composites with a generated part (creatives, product photo studio pictures with a generated scene, "
                 "assembled spots). A picture or spot with nothing generated is not marked. Generated copy carries a "
                 "provenance record (ai_generated, digitalSourceType, generator, created) in REST and MCP responses, "
                 "the studio's ZIP download (copy.csv and provenance.json) and the data export; product photo studio "
                 "pictures and rendered videos carry the same record in their job results, and a presenter spot's "
                 "record also says deep_fake: true. Publishing sets the network's own AI-content label where its API "
                 "offers one ({ai_label_networks})."),
                ("Visible label (Article 50(4)): disclosing realistic synthetic content is the publisher's duty. "
                 "[[kit.aiLabel]] in [[nav.brandkit]] (off by default) appends a label to every caption AdPilot "
                 "queues for that brand, in the brand's first language or the brand's own text; captions are "
                 "unchanged while it is off. The presenter form says whether the chosen brand has the label on."),
                "Provider: {company}, {email}. Full details: [legal notice](/legal), [terms](/terms).",
            ],
        },
    },
}
