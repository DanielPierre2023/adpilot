"""Help center text, English. Markup: ``{fact}``, ``[[studio.label.key]]``, ``[text](/path)``
(see :mod:`adpilot.kb`). Every language module has exactly the same keys."""

C = {
    "ui": {
        "title": "Help center",
        "description": ("AdPilot help: step-by-step guides for creating, editing and publishing campaigns, teams and "
                        "clients, billing and VAT, and your account and data."),
        "kick": "Help center",
        "lead": ("Short, step-by-step guides to the studio. Button and menu names are written exactly as they appear "
                 "in the studio in your language."),
        "toc": "On this page",
        "nav_label": "Help sections",
        "nav_home": "Home", "nav_docs": "Documentation", "nav_pricing": "Pricing", "nav_studio": "Open the studio",
        "lang_label": "Language",
        "steps": "Steps",
        "skip": "Skip to content",
        "networks_h": "Networks you can publish to",
        "partner_note": "after the network approves AdPilot",
        "perms_h": "Permissions you can grant",
        "statuses_h": "Post statuses",
        "storage_h": "What AdPilot stores in your browser",
        "addons_h": "Credit packs and add-ons",
        "addons_note": ("Prices with VAT for your country are on the [pricing page](/#pricing). An extra brand or seat "
                        "needs a paid plan."),
        "more_docs": "Technical details: [documentation](/docs).",
        "top": "Back to top",
    },
    "groups": {
        "start": "Getting started",
        "create": "Creating ads",
        "publish": "Publishing",
        "team": "Team and clients",
        "billing": "Plans and billing",
        "account": "Account, privacy and safety",
    },
    "articles": {
        "account": {
            "title": "Create an account and sign in",
            "intro": ("Every new account gets its own private workspace on the Free plan, with you as its owner. "
                      "Colleagues join your workspace by invitation."),
            "steps": [
                "Open the [studio](/app) and choose [[auth.createOne]].",
                ("Enter your name, email and a password of at least 8 characters, tick the box to accept the terms "
                 "and the privacy policy, and press [[auth.signupBtn]]."),
                ("On the Free plan you may be asked to confirm your email with a {code_digits}-digit code before your "
                 "first campaign. The code is valid for {code_min} minutes."),
                ("Next time, sign in with [[auth.loginBtn]]. If you forgot your password, choose [[ops.forgot]]: we "
                 "email you a link that is valid for {reset_min} minutes."),
                "If two-factor sign-in is on, enter the code from your authenticator app in [[ops.mfaCode]].",
            ],
            "notes": [
                ("Invited by a colleague? Open the link in the invitation email (valid for {invite_days} days), "
                 "choose your name and password and press [[ops.join]]. An email address that already has an "
                 "AdPilot login cannot be invited to another workspace."),
            ],
        },
        "first": {
            "title": "Your first campaign in two clicks",
            "intro": ("Paste your website address and press one button. AdPilot reads the site, saves your brand and "
                      "writes and designs the ads."),
            "steps": [
                "Open [[nav.studio]] in the menu.",
                "Paste your address into [[qc.urlLabel]] and press [[qc.go]].",
                ("A progress panel shows each stage: [[run.stage.read]], [[run.stage.save]], [[run.stage.plan]] and "
                 "[[run.stage.write]]. [[run.stop]] cancels the requests that have not finished."),
                ("AdPilot chooses the objective from your site, up to two of your connected networks (Meta if none "
                 "is connected), your site's first language and up to three variants per network, never more AI "
                 "pictures than your credits cover."),
                ("Each ad appears as soon as it is ready. If one fails, press [[slot.retry]] on it. "
                 "[[card.regen]] replaces an ad with a new one and uses up to one credit."),
            ],
            "notes": [
                ("When you have no credits left, AdPilot still writes the copy and makes free branded graphics "
                 "instead of AI pictures. Copy never costs credits."),
                ("If the address already belongs to one of your brands, that brand is reused. You can still set the "
                 "objective, networks, 1 to {max_variants} variants and the language by hand before you generate."),
            ],
        },
        "publishall": {
            "title": "Publish all and Undo",
            "intro": "One click schedules every variant on the accounts of its own network, at well-spaced times.",
            "steps": [
                "When the ads are ready, press [[res.publishAll]] above the results.",
                ("Each variant goes only to the connected accounts of its own network: a Meta variant to your "
                 "Facebook Page and Instagram account, a LinkedIn variant only to LinkedIn."),
                ("The first post is at least {lead} minutes ahead, then at most one post every {spacing} hours per "
                 "account, only between {win_start} and {win_end} in your brand's time zone (or your browser's), "
                 "with networks {stagger} minutes apart."),
                ("A message tells you how many posts were scheduled and when the first one goes out, with "
                 "[[pub.undo]] and [[pub.viewCalendar]]."),
                ("[[pub.undo]] cancels everything that is not live yet and gives the publishes back. Posts that are "
                 "already live or on their way are kept, and the message says so."),
            ],
            "notes": [
                ("Variants are skipped when no account is connected for their network, when the network still has "
                 "to approve AdPilot, or when your plan's publishing limit is reached; the message names the reason. "
                 "You need the permission [[perm.campaigns.manage]]."),
            ],
        },
        "brandkit": {
            "title": "Brand kit",
            "intro": "Everything AdPilot uses to sound and look like you. Changes apply to the next campaign.",
            "steps": [
                "Open [[nav.brandkit]] in the menu.",
                "[[kit.identity]]: name, website, tagline, description and audience.",
                ("[[kit.voice]]: tone of voice, [[kit.valueProps]], [[kit.products]], [[kit.banned]] and "
                 "[[kit.notes]]."),
                ("[[kit.look]]: the primary, accent, background and text colours, the headline and body fonts, and "
                 "your logo ([[kit.uploadLogo]])."),
                "Press [[kit.save]].",
            ],
            "notes": [
                ("The writer avoids the words in [[kit.banned]], and the editor warns you when a text uses one."),
            ],
        },
        "editor": {
            "title": "Edit an ad: layers, sizes, copy and background",
            "intro": ("Every ad comes in four sizes: Feed 4:5, Square 1:1, Story 9:16 and Landscape 1.91:1. Each "
                      "size is saved separately, with its own version history."),
            "steps": [
                "Press [[card.edit]] on an ad.",
                ("[[ed.design]]: move and edit text, button, logo, shape and picture layers. [[ed.safe]] shows where "
                 "each network may cover the picture, and [[ed.applyAll]] copies the layout to every other size."),
                ("[[ed.copy]]: headline, primary text, description, button and hashtags, with each network's "
                 "character counters. [[ed.saveCopy]] checks the text again against your brand rules."),
                ("[[ed.background]]: [[ed.bgUpload]], [[ed.bgOriginal]], a brand colour, or [[ed.bgGenerate]] for a "
                 "new AI background without text ({img_std} credit, or your own key's allowance)."),
                ("[[ed.history]] lists the saved versions so you can go back. Press [[ed.save]], then "
                 "[[ed.export]] to download the picture."),
            ],
            "notes": [
                ("On the ad itself: [[xpl.action]] edits every size at once, [[ext.copyCaption]] copies the text, "
                 "and [[ip.scoreTitle]] scores the ad from 0 to 100 with [[ip.fixes]]. An older ad whose words are "
                 "part of the picture can be turned into layers with [[ed.rebuild]]."),
            ],
        },
        "product": {
            "title": "Product photo studio",
            "intro": ("One product photo becomes packshots and lifestyle scenes for your ads, with the "
                      "real product kept."),
            "steps": [
                "Open [[px.nav]] and, optionally, choose the brand.",
                "[[px.photo]]: press [[px.pick]] and upload a clear photo of the product.",
                "[[px.scenes]]: choose up to {px_scenes} presets, or describe a scene in [[px.custom]].",
                ("[[px.mode]]: [[px.modeComposite]] keeps the real product pixels on a generated scene; "
                 "[[px.modeEdit]] lets an image model paint the scene around the product, and a result "
                 "that changes the product is replaced by a generated scene."),
                ("Press [[px.make]]. The pictures appear under [[px.results]] and in your media; "
                 "[[px.download]] saves one."),
            ],
            "notes": [
                ("Each AI picture a run makes is billed like an AI picture at the chosen quality; a scene "
                 "that fails costs nothing. In [[px.modeEdit]], an edit rejected for changing the product "
                 "is charged as one picture plus the generated scene that replaces it (two pictures for "
                 "that scene). What a run does not use is given back. With your own OpenAI or Gemini key on a paid plan, the "
                 "run uses only your key and your own-key allowance."),
                ("Pictures with a generated scene carry the machine-readable AI marker in the file (the "
                 "IPTC digital source type compositeSynthetic)."),
            ],
        },
        "remix": {
            "title": "Ad remix",
            "intro": ("A new ad from one you already have: restyle one of your pictures, clone the format of a "
                      "reference video with your own product, or give your own clip a new look. Remixes always run "
                      "on AdPilot credits, never on your own keys."),
            "steps": [
                "Open [[rx.nav]] and choose [[rx.tab.static]], [[rx.tab.clone]] or [[rx.tab.restyle]].",
                ("[[rx.tab.static]]: upload one of your pictures, describe what should change and optionally add up "
                 "to {remix_refs} product pictures the engine must keep true. {remix_credits} credits per picture."),
                ("[[rx.tab.clone]]: upload a reference video (MP4, up to {video_upload_mb} MB), describe the new ad "
                 "or write its script, choose the length (up to {clone_max_s} seconds) and tick the rights "
                 "confirmation. {clone_credits} credits per started {block_s} seconds, {clone_hd_credits} in HD."),
                ("[[rx.tab.restyle]]: upload your own clip (up to {restyle_max_s} seconds are used), describe the new "
                 "look and tick the rights confirmation. {restyle_credits} credits, {restyle_hd_credits} in HD; the "
                 "original sound stays unless you turn [[rx.keepAudio]] off."),
                ("Press the button. The prompt and script first pass the Compliance shield with the brand's own "
                 "rules: a text it blocks is refused before any credit moves, with the reasons listed. The result "
                 "appears under [[rx.recent]] and in your gallery or videos; a failed remix is refunded."),
            ],
            "notes": [
                ("Clone only ads you own or hold a licence for; the confirmation is stored with the remix. A clone "
                 "is new AI footage and carries the machine-readable AI marker in the file (trainedAlgorithmicMedia); "
                 "a restyled clip or a remixed picture is marked as an edit of your own media (compositeSynthetic). "
                 "When you publish a clone, disclose that it is AI-generated."),
                "Picture remix is included from the Creator plan, cloning and restyling from the Business plan.",
            ],
        },
        "cartoon": {
            "title": "Cartoon style and mascots",
            "intro": ("Any of your pictures redrawn as a cartoon — {cartoon_styles} looks, your product and text kept as "
                      "they are — and an original mascot your brand keeps and can place into every picture. Both run "
                      "on AdPilot credits, never on your own keys."),
            "steps": [
                "Open [[ct.nav]] and choose [[ct.tab.still]] or [[ct.tab.mascots]].",
                ("[[ct.tab.still]]: upload one of your pictures, pick a look, optionally add a short note and a "
                 "format, and choose a mascot under [[ct.mascot]] if the brand has one. {cartoon_credits} credits "
                 "per picture; the result appears under [[ct.recent]] and in your gallery."),
                ("[[ct.tab.mascots]]: give the mascot a name, describe it (or upload a drawing you already have) "
                 "and press the button. The engine draws a base picture and {mascot_poses} more poses of the same "
                 "character — {mascot_credits} credits once per mascot. Click a picture of the sheet to make it the "
                 "one every still copies ([[ct.m.useRef]])."),
                ("Your note and the mascot's description first pass the Compliance shield with the brand's own "
                 "rules: a text it blocks is refused before any credit moves, with the reasons listed. A failed "
                 "picture or mascot is refunded."),
            ],
            "notes": [
                ("The Free plan includes {cartoon_trial} cartoon stills to try; like its other pictures they carry a "
                 "watermark. Mascots are included from the Creator plan, with a number per brand set by the plan."),
                ("Two house engines draw the stills in failover order; a mascot sheet is new synthetic artwork and "
                 "carries the machine-readable AI marker in every file (trainedAlgorithmicMedia), a cartoon still is "
                 "marked as an edit of your own picture (compositeSynthetic)."),
            ],
        },
        "video": {
            "title": "Video spots",
            "intro": ("Videos of {min_s} to {max_s} seconds with voice-over, music, captions and an end card, edited "
                      "on a timeline. Video is included in the paid plans, not in Free."),
            "steps": [
                "Open [[vx.nav]] and press [[vx.new]].",
                ("Choose the brand, platform, length, format and quality, and optionally voice-over, music and a "
                 "short brief, then press [[vx.direct]] to review the storyboard first, or [[vx.create]] to "
                 "render straight away."),
                ("In [[vx.sb.title]] nothing is rendered or billed yet: change the on-screen text, the voice-over "
                 "and the shot prompts of every scene, reorder or remove scenes, then press [[vx.render]]. The "
                 "footer shows what the first render will cost."),
                ("Credits per started {block_s} seconds: motion graphic {w_motion} (brand pictures and text, no AI "
                 "footage), draft {w_draft}, standard {w_standard}, premium {w_premium}, 4K {w_4k}."),
                ("In the editor's [[vx.timeline]], drag scenes to reorder them and change each scene's text, "
                 "voice-over line, shot prompt and length; add [[vx.captions]] and set the [[vx.endCard]]."),
                ("[[vx.capStyle]] under [[vx.captions]] picks how they are drawn: [[vx.cs.box]] (whole phrases on a "
                 "dark box), [[vx.cs.highlight]] (the word being spoken lights up in the accent colour), "
                 "[[vx.cs.oneword]] (one big word at a time), [[vx.cs.slam]] (two huge capitalised words, centred) "
                 "and [[vx.cs.topline]] (a quiet line near the top with the key word in the accent colour). With a "
                 "house voice-over the words follow the speech; otherwise their timing is estimated from the text."),
                ("[[vx.saveRender]] makes only the shots you changed again and charges only for those. Changes to "
                 "text or order are free."),
                ("[[vx.animate]] on an ad turns its picture into a {animate_card_s}-second clip without "
                 "end card or sound, billed as one {block_s}-second video block, at standard quality "
                 "({w_standard} credits) when available. The clip opens under [[vx.nav]]."),
                ("[[vx.pr]]: a person from your photo says your script (up to {pr_chars} characters) in a "
                 "house voice. Presenter spots always run on AdPilot credits, never on your own keys: "
                 "standard quality, {w_standard} credits per started {block_s} seconds of speech."),
                ("[[vx.cast.tab]]: instead of a photo, describe a presenter and AdPilot casts a synthetic "
                 "person for the brand (four portraits, {cast_credits} credits once); the brand keeps as many "
                 "presenters as its plan allows and films them again and again. The premium tier "
                 "({w_premium} credits per started {block_s} seconds) is included from the Business plan."),
            ],
            "notes": [
                ("Before the final pass every caption is checked: it stays inside the platform's safe zone (where "
                 "the app's buttons and description sit on a reel), keeps a readable size and contrast, never covers "
                 "the logo, headline or watermark and never runs over the end card. A caption that would fail is "
                 "moved to the next clear spot or enlarged, never dropped; the preview says how many were moved."),
                ("A shot that no video engine could make is replaced by a brand colour and is not charged; if the "
                 "whole render fails, the credits are given back."),
                ("Every generated video carries the machine-readable AI marker in the MP4 file. A "
                 "presenter spot shows a realistic person saying words they never said, so it counts as a "
                 "deep fake: when you publish it, you must disclose that it is AI-generated (Article 50(4) "
                 "of the EU AI Act), for example with [[kit.aiLabel]] in [[nav.brandkit]]. The presenter "
                 "form shows whether the label is on for the brand."),
            ],
        },
        "intel": {
            "title": "Score, brand memory, radar, markets and compliance",
            "intro": "Tools that check your ads and learn what works for each brand.",
            "steps": [
                ("[[ip.scoreTitle]]: a score from 0 to 100 with a breakdown and [[ip.fixes]]. Approving or "
                 "rejecting an ad feeds the brand memory."),
                ("[[ip.nav.memory]]: voice, tone, approved claims, mandatory disclaimers, banned words, "
                 "competitors, products and markets. Every generation for the brand reads it; "
                 "[[ip.m.versions]] lets you restore an earlier version and [[ip.m.preview]] shows what the "
                 "writer reads."),
                ("[[ip.nav.radar]]: [[ip.r.scan]] reads the Meta Ad Library (when the platform has connected it) "
                 "and your competitors' websites, groups their messages and shows open angles. [[ip.r.beat]] "
                 "saves a counter-brief you can generate from."),
                ("[[ip.nav.markets]]: localized campaigns for {markets} European markets in {languages} "
                 "languages, with local holidays. Prices stay in their own currency; nothing is converted."),
                ("[[ip.nav.compliance]]: checks claims per market and shows each network's AI-content labels. "
                 "[[intel.view]] reads real products, prices, offers and reviews from your site "
                 "([[intel.read]])."),
            ],
            "notes": [],
        },
        "plan": {
            "title": "Plan a campaign: objective, budget, period and markets",
            "intro": ("[[cp.nav]] turns a goal into a dated plan of creatives. You give an objective, a budget, a period, "
                      "the networks and the markets; AdPilot lays out the slots in three phases (launch, build, push), "
                      "puts a creative two days before each local holiday, and splits the budget across the slots."),
            "steps": [
                ("Open [[cp.nav]], press [[cp.new]], choose the brand and fill in [[cp.objective]], [[cp.budget]], "
                 "the period, [[cp.cadence]], the networks and up to eight markets. Press [[cp.make]]."),
                ("Review the slots: each has a day, a network, a format, a theme and a hook. Change any of them "
                 "inline; moving a date keeps the plan sorted. [[cp.skip]] drops a slot without deleting it."),
                ("When a slot's day comes close, press [[cp.generate]]: the slot becomes a brief and the creatives "
                 "are generated for that network and market, in the brand's language. [[cp.openCreate]] shows them "
                 "in Create for editing, scheduling or publishing."),
                ("Every planned slot also appears in [[pub.calendar]] as a dashed chip. Drag it to another day to "
                 "move it; click it to open the plan at that slot."),
            ],
            "notes": [
                ("Planning uses one text generation; the creatives are billed when you generate them, one slot at a "
                 "time, so a plan never spends your allowance in advance. Budgets are shown in the brand's currency "
                 "and are a split for your media spend; AdPilot does not spend them."),
            ],
        },
        "connect": {
            "title": "Connect your social accounts",
            "intro": ("You sign in on each network's own site; AdPilot never sees your password and stores the access "
                      "tokens encrypted. You do not need to create any developer app: the platform provides it."),
            "steps": [
                ("Facebook and Instagram: open [[nav.settings]], then [[pub.connections]], and press "
                 "[[pub.connect]]. Your Page and its linked Instagram professional account connect together."),
                ("Assign each account to the brands that use it (an account without brands serves every brand), "
                 "choose [[pub.makeDefault]], and use [[pub.checkConn]] to test the connection."),
                ("Other networks: open [[net.title]] in [[nav.settings]], press [[net.connect]] next to the "
                 "network, sign in there, then choose the page, board, channel or location to post to."),
                "[[pub.disconnect]] or [[net.disconnect]] removes a connection.",
            ],
            "notes": [
                ("{gated_networks} first have to approve AdPilot. Until then the panel shows that approval is needed "
                 "instead of [[net.connect]], and posts to them are refused before they use a publish. "
                 "[[net.unavailable]] means the platform has not switched the network on yet. Only the account "
                 "owner can connect networks."),
            ],
        },
        "sheet": {
            "title": "Publish sheet: destinations, captions and times",
            "intro": "For full control over one ad or a whole set: where it goes, with which caption, and when.",
            "steps": [
                "Press [[card.publish]] on an ad, or [[res.publishMore]] above the results.",
                ("[[pub.destinations]]: tick the connected accounts. An account that needs reconnecting or "
                 "partner approval shows the reason instead of a tick box."),
                ("Adjust the [[pub.caption]] per network (length and hashtags are checked) and pick the "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] or "
                 "[[pub.fmt.story]], as the network allows."),
                ("Choose [[pub.now]] or [[pub.schedule]] with a date, time and [[pub.timezone]]. "
                 "[[pub.allVariants]] sends every variant of the set."),
                ("[[pub.check]] shows a preview per network, problems with the media and the planned times. "
                 "Then press [[pub.publish]]."),
            ],
            "notes": [
                ("Each destination is one post and uses one publish. Facebook posts planned {fb_min} minutes to "
                 "{fb_max_days} days ahead are normally handed to Facebook's own scheduler ([[pub.status.scheduled_remote]]); "
                 "AdPilot's scheduler sends the others."),
            ],
        },
        "calendar": {
            "title": "Content calendar",
            "intro": "Everything planned and published, by month or week.",
            "steps": [
                ("Open [[pub.calendar]]. Switch between [[pub.month]] and [[pub.week]], and filter by status or by "
                 "[[pub.thisBrand]] / [[pub.allBrandsFilter]]."),
                ("Drag a post to another day to reschedule it. If the new day is in another billing period, its "
                 "publish moves with it, or the move is refused when that period is full."),
                ("Click a post to see its status and attempts, open it with [[pub.viewPost]], or use "
                 "[[pub.retry]], [[pub.reschedule]] and [[pub.delete]]."),
            ],
            "notes": [
                ("A send that fails for a temporary reason is retried automatically, up to {retries} attempts with "
                 "growing pauses. A post scheduled on Facebook is removed only once Facebook confirms."),
            ],
        },
        "holds": {
            "title": "How publishes are counted",
            "intro": "A publish is one post to one destination. Your plan includes a number of publishes per period.",
            "steps": [
                ("A publish is reserved when you schedule a post, in the billing period in which the post goes live. "
                 "Posts planned for next month do not use this month's publishes."),
                ("Undo, cancelling or deleting a post before it goes live gives its publish back, and so does a "
                 "failed attempt."),
                ("Posts waiting for a client's approval also hold their publish until they are approved or "
                 "cancelled."),
                ("[[bill.nav]] shows how many publishes are used and how many are already scheduled in this and "
                 "later periods."),
            ],
            "notes": [
                ("The Free plan includes {free_publishes} publishes a month. Plan publishes renew each period; a "
                 "purchased pack of 100 publishes carries over."),
            ],
        },
        "ads": {
            "title": "Paid ads on Meta",
            "intro": ("Paid campaigns can be launched on {paid_networks} today. Every campaign is created paused, "
                      "and nothing is spent until you activate it."),
            "steps": [
                ("Open [[nav.settings]], then [[ag.adAccounts]]: connect your Meta ad account and choose the ad "
                 "account, Page and pixel."),
                ("Set the spend caps in your ad account's currency: per launch per day, all campaigns per day and "
                 "per month. A launch is refused until the caps are set."),
                ("In [[ag.ads]], press [[ag.launch]], fill in the brand, objective, daily budget, countries, "
                 "landing page and copy, and check the preview."),
                ("Confirm with the typed phrase shown and your password ([[ag.confirmLaunch]]). [[ag.activate]] "
                 "asks for your password again and checks the caps."),
            ],
            "notes": [
                ("[[ag.mode]]: [[ag.modeOff]], [[ag.modeAsk]], or [[ag.modeAuto]] on {auto_plans} (the owner "
                 "confirms with a password). When the monthly cap is reached, active campaigns are paused. Meta "
                 "charges the ad spend to your own ad account. You need the permission [[perm.ads.spend]]."),
            ],
        },
        "team": {
            "title": "Team members and permissions",
            "intro": ("A workspace has an owner and, on plans with more than one seat, members and viewers. Seats per "
                      "plan are in the plan table under [[bill.nav]]."),
            "steps": [
                ("Invite by email: open [[nav.settings]], then [[ops.invites]], enter [[ops.inviteEmail]] and press "
                 "[[ops.sendInvite]]. The link is valid for {invite_days} days; pending invitations count as seats "
                 "and can be revoked with [[ops.revoke]]."),
                ("Or add someone directly in [[set.team]] with [[team.invite]] and a first password that they "
                 "change after signing in."),
                ("Tick the permissions each member gets. [[role.owner]]: everything. [[role.member]]: works in the "
                 "studio with the permissions you tick. [[role.viewer]]: can look, not change."),
            ],
            "notes": [
                ("You can only grant permissions you hold yourself, nobody changes their own, and only the owner "
                 "grants [[perm.members.manage]]. Every change is recorded in the workspace's audit log."),
            ],
        },
        "clients": {
            "title": "Clients, approvals and review links",
            "intro": ("On {agency_plans}: a workspace per client (up to your brand limit), with sign-off by the "
                      "client before anything is posted."),
            "steps": [
                ("Open [[ag.clients]], press [[ag.newClient]], attach the client's brands and, if you want, tick "
                 "[[ag.needsApproval]]."),
                ("Posts for that client's brands are then created on hold ([[pub.status.awaiting_approval]]) and "
                 "are never sent before approval."),
                ("Under [[ag.approvals]], press [[ag.reviewLink]]: the signed link is valid from {link_min} hour to "
                 "{link_max} days and can be revoked."),
                ("The client opens the link without an account, pins comments to a spot of a picture or a moment of "
                 "a video, and chooses [[ag.approve]] or [[ag.requestChanges]]. Approval releases the posts to "
                 "their schedule."),
            ],
            "notes": [
                ("The review page is available in five languages and shows your white-label branding. "
                 "[[ag.usageCsv]] exports credits, publishes and ad spend per client and month. Managing clients "
                 "needs the permission [[perm.clients.manage]]."),
            ],
        },
        "whitelabel": {
            "title": "White-label and review domains",
            "intro": "On {agency_plans}: your own name, colours and domain on the client review page.",
            "steps": [
                ("Open [[nav.settings]], then [[ag.whitelabel]]: set [[ag.wlName]], colours, logo, "
                 "[[ag.support]] and, if you want, [[ag.hidePowered]]."),
                ("[[ag.domain]]: enter a hostname and add the DNS records the panel shows. Number of domains: "
                 "{domains}."),
                "Review links open on your domain once it is verified.",
            ],
            "notes": [],
        },
        "api": {
            "title": "API keys and MCP",
            "intro": ("On {api_plans}: a REST API and an MCP server for AI assistants, with keys limited to what each "
                      "integration may do."),
            "steps": [
                ("Open [[nav.settings]], then [[ag.apiKeys]]. Give the key a name, choose its scopes ({scopes}) "
                 "and create it."),
                "Copy the key at once: it is shown only once.",
                ("Send it only in the Authorization: Bearer header, never in a URL. Each key may make {api_rate} "
                 "requests per minute; a workspace can have up to {max_keys} keys."),
            ],
            "notes": [
                ("A key acts as the person who created it, never beyond their current permissions and client "
                 "access, and it stops working when that person leaves the workspace. Creating keys needs the "
                 "permission [[perm.keys.manage]]. Endpoints and tools: [documentation](/docs#api)."),
            ],
        },
        "billing": {
            "title": "Plans, credits and the Billing view",
            "intro": ("Credits pay for AI pictures and video; copy is free. A publish is one post to one "
                      "destination."),
            "steps": [
                ("Open [[bill.nav]]: [[bill.current]] with its status and next date, and [[bill.usage]] for "
                 "credits, publishes, own-key generations, brands and seats."),
                ("[[bill.plans]] with [[bill.monthly]] or [[bill.annual]] billing (up to {save_pct}% less per "
                 "year), and [[bill.addons]] for credit packs, publishes, extra brands and seats."),
                ("Payment runs through Stripe. Your plan or credits change once Stripe has confirmed the payment, "
                 "usually within seconds."),
                ("[[bill.invoices]] lists your invoices. [[bill.manage]] opens the Stripe customer portal for the "
                 "payment method, invoices, tax ID and plan changes."),
            ],
            "notes": [
                ("Plan credits and publishes renew every period, and unused ones expire. Annual plans are paid once "
                 "a year and the allowance renews every month. Purchased credits carry over. On the Free plan the "
                 "{free_credits} credits are given once, and the {free_publishes} publishes renew every month."),
                ("When credits run out, copy and branded graphics keep working; AI pictures and video wait for the "
                 "next period or a credit pack. Changing the plan needs the permission [[perm.billing.plan]], "
                 "buying credits [[perm.tokens.add]]."),
                ("[[nav.settings]] shows the usage of the current period: [[usage.credits]], "
                 "[[usage.own]], [[usage.saved]] (what those generations would have cost in credits) and "
                 "[[usage.publishes]]. Own keys are accepted for OpenAI or Gemini (pictures), ElevenLabs "
                 "(voice-over) and fal.ai (video) only."),
            ],
            "trial": ("{trial_plans} start with a {trial_days}-day trial, once per workspace and only if it never had "
                      "a subscription. A card is required; if none is on file when the trial ends, the trial is "
                      "cancelled."),
        },
        "vat": {
            "title": "Prices and VAT",
            "intro": ("Plan prices are set without VAT; the VAT of your country is added. Consumers always see the "
                      "total including VAT before paying."),
            "steps": [
                ("The [pricing page](/#pricing) shows prices including the VAT of the country you choose (the "
                 "Cyprus rate, {cy_rate}%, when your country cannot be detected)."),
                ("Buying for a business? Tick “{biz_toggle}”. With a valid VAT ID from another EU country the "
                 "reverse charge applies; businesses in Cyprus pay {cy_rate}% VAT."),
                ("At checkout, Stripe calculates the final amount from your billing address and VAT ID, and your "
                 "invoice shows the VAT."),
            ],
            "notes": [
                ("The plan list in the studio's [[bill.nav]] view also shows prices including the VAT of your "
                 "detected country; tick the same “{biz_toggle}” box there to see prices without VAT."),
            ],
        },
        "overage": {
            "title": "Overage",
            "intro_off": ("Overage is not offered at the moment. When your allowance is used up, AI pictures, video "
                          "and publishing stop until the next period or until you buy a pack, so you are never "
                          "charged more than your plan and the packs you buy."),
            "intro_on": ("Overage lets you keep generating and publishing past your allowance, charged per extra "
                         "unit up to a monthly cap you set. It is off until you turn it on."),
            "steps_on": [
                ("In [[bill.nav]], the owner or a member with [[perm.billing.plan]] turns on [[bill.ov.toggle]] "
                 "and sets [[bill.ov.cap]] between {cap_min} and {cap_max}."),
                "Past your allowance, extra units are charged per unit at the prices shown in Billing, excluding VAT.",
                "At the cap, requests stop with a message that the monthly overage cap is reached.",
            ],
            "steps_off": [],
            "notes": [
                ("If overage is offered later, it stays off for every workspace until its owner turns it on, always "
                 "with a monthly cap between {cap_min} and {cap_max}. It is never available on the Free plan."),
            ],
        },
        "cancel": {
            "title": "Cancel or withdraw",
            "intro": "You can end a subscription at any time, and as a consumer you can withdraw within 14 days.",
            "steps": [
                ("Cancel: in [[bill.nav]], choose [[bill.cancelSub]]. The plan stays active until the end of the "
                 "paid period and is then not renewed. You can also cancel in [[bill.manage]]."),
                ("Withdraw (consumers, within 14 days of the purchase): use [[bill.withdraw]] in [[bill.nav]] or "
                 "the “{withdraw_label}” button at the bottom of every page ([withdrawal page](/withdraw))."),
                ("If you asked us to start at once, you pay the share of the period you used and of the credits "
                 "you consumed; the rest is refunded to your payment method. After withdrawing from a "
                 "subscription, the workspace moves to the Free plan."),
            ],
            "notes": [],
        },
        "security": {
            "title": "Password and two-factor sign-in",
            "intro": "Protect your account with an authenticator app as a second step.",
            "steps": [
                "Open [[nav.settings]], then [[ops.security]].",
                "[[ops.changePw]] needs your current password. [[ops.signOutAll]] ends every session, including this one.",
                ("[[ops.mfaSetup]]: add the key to your authenticator app, enter the {mfa_digits}-digit code, and "
                 "keep the {recovery} recovery codes somewhere safe; each one works once."),
                "From then on, sign-in asks for the code after your password.",
            ],
            "notes": [
                ("A session lasts {session_days} days. Passwords are stored only as PBKDF2-SHA256 hashes with "
                 "{pbkdf2} iterations. Two-factor sign-in is required for platform administrators."),
            ],
        },
        "data": {
            "title": "Export or delete your data",
            "intro": "You can take your data with you, or erase the workspace, yourself.",
            "steps": [
                "Open [[nav.settings]], then [[ops.data]] (owner only).",
                "[[ops.export]] downloads a ZIP file with your brands, campaigns, posts and media.",
                ("[[ops.delete]] asks for your password, the word DELETE and, if it is on, your two-factor code. "
                 "It deletes the members, brands, media and connections and cancels the subscription. This "
                 "cannot be undone."),
            ],
            "notes": [
                ("Workspace data is stored by {host_provider} in the EU ({host_location}, {host_region}). To "
                 "create copy, images and video, prompts and brand material are sent to AI providers, some of them "
                 "outside the EU. Details and your rights: [privacy policy](/privacy)."),
            ],
        },
        "ai": {
            "title": "AI-generated content: what to check",
            "intro": ("Copy, images and video in AdPilot are made by AI models. Check them before you publish: AI can "
                      "get facts, prices or details wrong."),
            "steps": [
                "Read every claim, price and date, and compare it with your offer.",
                ("Creatives with an AI-generated picture carry a machine-readable marker in the file (the IPTC "
                 "digital source type, in XMP metadata)."),
                ("Generated videos (with AI footage, a generated picture or a synthetic voice-over) carry the same "
                 "marker in the MP4 file. Generated copy has no file of its own, so API and MCP responses and exports "
                 "carry a machine-readable provenance record (ai_generated, digitalSourceType)."),
                ("A visible label is optional: switch on [[kit.aiLabel]] in [[nav.brandkit]] and AdPilot adds it to "
                 "every caption it publishes for that brand. It is off by default, and captions are not changed while "
                 "it is off."),
                ("When you publish, AdPilot sets the network's own AI-content label where its API offers one: "
                 "{ai_label_networks}."),
                ("Under Article 50(4) of the EU AI Act, content that shows realistic people, places or events that "
                 "could be taken as real must be disclosed as AI-generated or manipulated. That duty is yours as "
                 "the publisher."),
                ("Product studio pictures with a generated scene, animated clips and presenter spots carry "
                 "the same marker. Their records in the API also say what was generated, and a presenter "
                 "spot's record marks it as a deep fake."),
            ],
            "notes": [
                "Pictures made on the Free plan carry a watermark.",
            ],
        },
        "cookies": {
            "title": "Cookies and local storage",
            "intro": ("AdPilot uses only what it needs to work: no tracking, analytics or advertising cookies, so "
                      "there is nothing to consent to."),
            "steps": [
                "The sign-in cookie keeps you signed in for up to {session_days} days.",
                ("A short cookie ({consent_min} minutes) carries your acceptance of the terms through sign-up."),
                ("Local storage remembers your language, your last brand, whether you finished the introduction "
                 "and whether you closed the cookie notice. On the client review page, the browser tab also keeps "
                 "the reviewer's name and link until it is closed."),
            ],
            "notes": [
                "The full list, with lifetimes, is on the [cookies page](/cookies).",
            ],
        },
        "problems": {
            "title": "Report a problem or illegal content",
            "intro": "Two different channels: one for faults in the studio, one for unlawful content.",
            "steps": [
                ("Something does not work? Press [[bug.link]] in the menu, describe what happened, pick a severity "
                 "and press [[bug.send]]. The report goes straight to the AdPilot team."),
                ("Illegal content made with or published through AdPilot can be reported by anyone, without an "
                 "account, on the [report page](/report) (EU Digital Services Act)."),
                "Other questions: write to {email}.",
            ],
            "notes": [],
        },
    },
}
