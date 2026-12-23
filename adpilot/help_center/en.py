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
        "video": "Video",
        "intelligence": "Intelligence",
        "publish": "Publishing",
        "team": "Agency and team",
        "billing": "Account and billing",
        "account": "Trust and safety",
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
                 "[[card.regen]] replaces an ad with a new one and costs one AI picture."),
            ],
            "notes": [
                ("When you have no credits left, AdPilot still writes the copy and makes free branded graphics "
                 "instead of AI pictures. Copy never costs credits."),
                ("If the address already belongs to one of your brands, that brand is reused. You can still set the "
                 "objective, networks, 1 to {max_variants} variants and the language by hand before you generate."),
            'Every form field has a small ? button next to its label. It tells you what to put in the field, gives an example and says what the field changes; “Read more in Help” opens the article about that area. On a phone, tap it; a tap outside or Escape closes it. Free-text fields (briefs, scripts, descriptions) also show example chips under the field: one tap inserts a template you then adapt.',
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
                ("The logo in the kit goes on every picture and on the video end card. A logo found on your website is added to the kit when you add the brand; for a brand added earlier, press [[kit.useSiteLogo]] under the logo, or upload a PNG with a transparent background. The website logo is taken in any format it comes in (SVG, PNG, JPEG, WebP, ICO or GIF); an SVG badge is rendered sharp at any size. A brand without a usable logo asset is looked at again on its website the next time a picture or video is generated, and the logo found there is placed on the creative and kept in the kit."),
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
                            ("[[ed.deleteAd]] in the editor header, or [[card.delete]] on the ad, removes that one ad from the campaign and the dashboard; the run's last ad takes the whole campaign with it. Posts already scheduled keep their picture."),
                ("Poster and typographic ads sit on a full-size colour layer ([[ed.role.bg_gradient]] under [[ed.layers]]). When you choose a picture under [[ed.background]], the editor makes that layer see-through so the picture shows; for an older ad the pane offers [[ed.bgReveal]]. Delete the layer for the plain picture, or raise its opacity for a stronger tint."),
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
                ("[[vx.animate]] on an ad brings its picture to life: the clean AI photo (never the finished "
                 "creative, so nothing is cropped) moves for {animate_card_s} seconds with the headline as "
                 "on-screen text in the brand font, then a brand end card with the button and the link, "
                 "over a music bed. A picture of another shape is fitted whole into the reel over a soft "
                 "blur, never cut. Billed as one {block_s}-second video block at standard quality "
                 "({w_standard} credits) when available. The clip opens under [[vx.nav]], where every "
                 "text, the end card and the music can be changed before the next render."),
                ("[[vx.pr]]: a person from your photo says your script (up to {pr_chars} characters) in a "
                 "house voice. Presenter spots always run on AdPilot credits, never on your own keys: "
                 "standard quality, {w_standard} credits per started {block_s} seconds of speech."),
                ("[[vx.cast.tab]]: instead of a photo, describe a presenter and AdPilot casts a synthetic "
                 "person for the brand (four portraits, {cast_credits} credits once); the brand keeps as many "
                 "presenters as its plan allows and films them again and again. The premium tier "
                 "({w_premium} credits per started {block_s} seconds) is included from the Business plan."),
                ("Included presenters: six synthetic people (marked “[[vx.cast.houseTag]]”) are ready for every account, "
                 "no casting fee — pick one, write the script and film. They are shared by all accounts and cannot be "
                 "renamed or forgotten; cast your own for a face only your brand uses."),
            ],
            "notes": [
                ("Before the final pass every caption is checked: it stays inside the platform's safe zone (where "
                 "the app's buttons and description sit on a reel), keeps a readable size and contrast, never covers "
                 "the logo, headline or watermark and never runs over the end card. A caption that would fail is "
                 "moved to the next clear spot or enlarged, never dropped; the preview says how many were moved."),
                ("The on-screen title keeps off faces: AdPilot looks at each scene's footage and places the title above the person when there is room, otherwise below, and the captions keep clear of the face and the title. The end card shows the closing line, the button and the domain once each; a closing line that repeats the button label or the link is trimmed."),
                ("Captions, the on-screen text and the end card are set in the brand's own font from [[nav.brandkit]], "
                 "the same one the pictures use, so a clip looks like the brand's stills. Where that font has no "
                 "letters for the language (Arabic, Hebrew, Hindi, Thai, Chinese, Japanese, Korean), a matching "
                 "bundled typeface steps in and right-to-left lines are shaped correctly; a caption is never left "
                 "as empty boxes."),
                ("A shot that no video engine could make is replaced by a brand colour and is not charged; if the "
                 "whole render fails, the credits are given back."),
                ("Every generated video carries the machine-readable AI marker in the MP4 file. A "
                 "presenter spot shows a realistic person saying words they never said, so it counts as a "
                 "deep fake: when you publish it, you must disclose that it is AI-generated (Article 50(4) "
                 "of the EU AI Act), for example with [[kit.aiLabel]] in [[nav.brandkit]]. The presenter "
                 "form shows whether the label is on for the brand."),
            ('Delete a video with the × on its tile or [[vx.delete]] in the editor: the file, its poster and every '
             'saved version go after you confirm. A video that is still rendering cannot be deleted until it has '
             'finished (or failed).'),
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
        "campaignos": {
            "title": "Your marketing team: a month planned without a brief",
            "intro": ("[[tm.nav]] is a team of nine specialists that plans a month for a brand on its own: research, "
                      "a one-page positioning, ten scored ideas (two kept, one piloted small), content pillars with the "
                      "brand-to-activation split, a dated 30-day calendar at the published posting cadence of each network, "
                      "creative specs, publishing rules, measurement thresholds and a refresh loop. Every recommendation "
                      "quotes the study or guideline it rests on, so you can argue with it."),
            "steps": [
                ("Open [[tm.nav]] and answer the one question: who is this for — a company or brand, yourself as a "
                 "creator, an agency for its clients, or something else. Add the goal of the next 30 days if you have "
                 "one; creators also name their main network and its follower count. Press [[tm.saveWho]]."),
                ("Pick the brand, the objective, the networks and the first posting day, then press [[tm.go]]. The team "
                 "works in the background; each specialist's step appears in the feed as it finishes."),
                ("Read the positioning and the kept ideas. Edit any text inline, remove an idea you do not believe in, "
                 "or drop a pillar; the shares rebalance."),
                ("Review the calendar week by week: every post has a day inside the network's best window, a format "
                 "from the network's mix, a pillar, a hook archetype and a theme. Change a theme or a hook, skip a "
                 "slot or remove it."),
                ("Press [[tm.adopt]]: the slots become a campaign plan, visible in [[pub.calendar]] and in [[cp.nav]], "
                 "where each one is generated as a brief when its day comes."),
                ("Let the [[tm.prod.title]] build it: choose the footage tier (draft is the cheapest), cast your twin as the presenter if you have one, read the estimate in credits, then press [[tm.prod.build]]. Stills go through "
                 "the Create run with a critic round (a weak one is rebuilt once), videos become directed spots, and every "
                 "finished piece lands in the review reel, week by week: approve it, approve the week, or ask for a redo. "
                 "Approved pieces are already in their Calendar slot."),
                ("Keep the publishing rules and the measurement thresholds at hand: reply within the hour for the "
                 "first six hours, boost only posts that beat your median, rotate a creative when its cost per result "
                 "climbs, and give a pillar three weeks and the show format eight before judging them."),
            ],
            "notes": [
                ("The production team charges each piece as the studio would: one standard image per still, draft or standard "
                 "footage per 15 seconds of video, the twin's avatar and speech blocks when it presents. The estimate is the "
                 "ceiling; a slot the balance can no longer cover is marked and waits for a top-up. Video slots need a plan "
                 "with video."),
                ("A run uses one text generation and no credits; nothing is published and no picture is made until "
                 "you generate a slot. Without an AI writer the team still plans from the brand profile and the "
                 "benchmarks. Creators get a stage plan by follower count: daily short video on one network to start, "
                 "then batching, then a second network and collaborations."),
            ],
        },
        "twin": {
            "title": "Twin Studio: your own face and voice, with consent",
            "intro": ("[[tw.nav]] films you without a camera day: one portrait and a short consent clip make a twin "
                      "that says any script in any look, in the five studio languages, with your own voice. The "
                      "consent is recorded on camera and checked before the twin can be used; clips are marked as "
                      "AI-generated and the networks' AI flags are set when you publish them."),
            "steps": [
                ("Open [[tw.nav]], give the twin a name, choose the language of the consent clip and a sharp, "
                 "front-facing photo, then press [[tw.create]]. The twin shows its consent sentence with a "
                 "four-digit code."),
                ("Record a clip of 10 to 120 seconds: read the sentence aloud, the code digit by digit, then keep "
                 "talking naturally for about 30 seconds. Choose the file and press [[tw.consent.send]]. The clip is "
                 "checked: the code must be heard and the length must fit. The recording also becomes the voice "
                 "reference."),
                ("Add looks with [[tw.looks.add]]: an outfit, a setting or a lighting change, described in a few "
                 "words; the person stays the same. Each look costs a small image fee; a twin keeps up to twelve."),
                ("Choose a voice with [[tw.voice.use]]: the instant voice is cloned from the recording at every "
                 "render; the HD clone is made once and then speaks in studio quality (premium presenter plans)."),
                ("Press [[tw.scripts.new]], write up to eight scenes, pick a look per scene and, if you like, a "
                 "B-roll cutaway. Choose the footage tier, the cuts (9:16, 1:1, 16:9, 4:5) and the caption style. "
                 "The estimate shows the seconds and credits before you press [[tw.render]]."),
                ("Edit a scene and render again: only the edited scenes are filmed again, the rest keep their "
                 "footage. Press [[tw.translate.go]] to dub the script into another language with the same voice; "
                 "the clips land in the gallery, ready to publish or to drop into a spot."),
            ],
            "notes": [
                ("Footage is charged per started 15 seconds on the chosen tier, speech per started 1,000 characters "
                 "on the voice tier, and a cutaway once per scene; the looks and the voice set-up are one-time fees. "
                 "Nothing is charged for the consent check."),
                ("The spoken code and the clip length are checked; the face match is not checked yet. Deleting a twin "
                 "removes its looks, its voice and the reference recording; finished clips stay in the gallery. The "
                 "voice is never used for another account's content."),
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
        "fbproblems": {
            "title": "Facebook publishing problems and how to fix them",
            "intro": ("The most common reasons a Facebook post does not go out, or goes out without your creative on "
                      "the link card, and the one step that fixes each. [[pub.own.btn]] on the Page in "
                      "[[pub.connections]] asks Facebook and names the missing step for you."),
            "steps": [
                ("The card under the picture shows the website's own preview, not your creative. Facebook accepts "
                 "your picture, headline and description on a link card only when the Page owns the link's domain: "
                 "the domain is verified in a Meta business, the Page is an asset of that same business, and the "
                 "Page is ticked under the domain's Connect assets. Open [[nav.settings]], [[pub.connections]], "
                 "press [[pub.own.btn]] on the Page and read the one line it ends with."),
                ("The check says the Page belongs to no business: in Meta Business Manager (business.facebook.com), "
                 "Business settings, Accounts, Pages, Add, add the Page that posts to the business where the domain "
                 "is verified. A Page newly added to a business can show a 'review needed' notice for a few days; "
                 "it does not block posting."),
                ("The check says the domain is verified in another business, or in none: verify it in the business "
                 "that owns the posting Page (Business settings, Brand safety and suitability, Domains, Add; prove it "
                 "with the DNS record, the HTML file or the meta tag Meta offers, then press Verify)."),
                ("The check says Facebook still denies ownership although both are in place: open the domain, press "
                 "Connect assets and tick exactly the Page the check shows, with the same ID. Facebook keeps an old "
                 "reading of a link for a while: wait a few minutes and press the check again. Every link post also "
                 "asks Facebook to read the link afresh before it goes out."),
                ("The check says the verified domains could not be read: the sign-in has no business permission. "
                 "Press [[pub.disconnect]] on the Page, then [[pub.connect]] again, grant every permission Facebook "
                 "proposes and pick the Page that posts."),
                ("The connection shows an error, 'invalid scopes' or an expired token, or [[pub.checkConn]] fails: "
                 "Facebook ends a sign-in when the password changes, when the app's permissions change or when the "
                 "person loses their role on the Page. [[pub.disconnect]], [[pub.connect]] again, then "
                 "[[pub.checkConn]]."),
                ("The picture on the card is cut: the headline or the button is missing. Facebook shows a link card's picture at 1.91:1 (1200x628) and crops anything taller. Every creative generated for Facebook is therefore laid out a second time at the card size, with the headline, badge, button and logo inside, and the publish sends that version as the card picture; the 4:5 and 1:1 versions stay for photo posts and Instagram. The preview in the publish sheet shows the card-size picture and says so under the card. A creative made before this version gets its card-size picture the first time it is published. An uploaded picture has no layout to redo: Facebook crops its middle, so upload a 1200x628 version or publish it as a photo post."),
                ("A post went out as a photo post instead of a link post: open it in [[pub.calendar]]; its details "
                 "say what really went out and Facebook's reason word for word. Fix the step named above and "
                 "publish the next post; a post that is already out is not changed."),
                ("Instagram has no link cards: the link stays in the caption and the first comment. Publishing "
                 "there needs a professional (business or creator) Instagram account linked to the Page; link it "
                 "in the Page's settings on Facebook, then reconnect here."),
            ],
            "notes": [
                ("Adding a Page to a business changes no roles: the same people keep managing it. Only an admin of "
                 "the Page can connect it here, and only an admin of the business can add the Page or verify the "
                 "domain."),
                ("Facebook can refuse a post for its own reasons (a restricted Page, a link it flagged, a caption "
                 "its policies reject); the post's details show Facebook's message. A domain that is not verified "
                 "for the Page's business shows the website's own preview picture on the card, never a blank card."),
            ],
        },
        "sheet": {
            "title": "Publish sheet: destinations, captions and times",
            "intro": "For full control over one ad or a whole set: where it goes, with which caption, and when.",
            "steps": [
                "Press [[card.publish]] on an ad, or [[res.publishMore]] above the results.",
                ("[[pub.destinations]]: tick the connected accounts. An account that needs reconnecting or "
                 "partner approval shows the reason instead of a tick box."),
                ("Adjust the [[pub.caption]] per network. The counter under it checks the length the way the network counts it "
                 "(X charges a link 23 characters and an emoji 2), the hashtags against the recommended count (Instagram allows "
                 "five per post or Reel since December 2025; the extra ones may be dropped) and says when the caption runs past the "
                 "point where the feed hides the rest behind “… more” (Instagram 125, TikTok 100, LinkedIn 210, Facebook 477 "
                 "characters), so the hook goes first; the preview on the right shows the cut. Then pick the "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] or "
                 "[[pub.fmt.story]], as the network allows. [[pub.fmt.link]] (Facebook, one picture) is the unit an agency publishes: the picture with the link card under it (your domain, [[pub.headline]], [[pub.description]]) and a button that follows the ad's call to action; it is chosen on its own as soon as the domain is verified."),
                ("Choose [[pub.now]], [[pub.schedule]] with a date, time and [[pub.timezone]], or [[pub.best]]: it puts the first slot "
                 "inside the network's best engagement window on the audience's clock (Tuesday to Thursday 9–11 for Facebook Pages, "
                 "11–18 for Instagram, 9–11 for LinkedIn, 16–20 for TikTok, Wednesday and Thursday 15–18 for YouTube, evenings for "
                 "Pinterest) and lists each destination's window and next opening under the time. The windows come from a 2026 "
                 "engagement study of about a million posts and are a starting point: once an account has four weeks of its own "
                 "data, post when it shows the most engagement. "
                 "[[pub.allVariants]] sends every variant of the set."),
                ("[[pub.check]] shows a preview per network, problems with the media and the planned times. "
                 "Then press [[pub.publish]]."),
            ],
            "notes": [
                ("Each destination is one post and uses one publish. Facebook posts planned {fb_min} minutes to "
                 "{fb_max_days} days ahead are normally handed to Facebook's own scheduler ([[pub.status.scheduled_remote]]); "
                 "AdPilot's scheduler sends the others."),
                ("A post with a picture or video also gets the website link as its first comment, behind the ad's button label (or, without one, a phrase for the objective: “Sign up here”, “Buy now”, “Get in touch”, “Find out more”) in the brand's language, so the link sits right under the post, where readers look next; the preview shows it as [[pub.firstComment]]. The comment needs the comment permission on the platform's Facebook app; where it is not available, the post goes out without the comment and the post's details say so. Posts handed to Facebook's own scheduler get no comment, because nothing can be commented on before it is live."),
                ("The link card with the button, under the picture (Facebook only). A photo post never shows a card or a button, whatever its caption says; only a LINK POST does. With one picture and a link, Facebook destinations get [[pub.fmt.link]]: the picture is the card picture, with your domain, the [[pub.headline]] (the ad's headline, else the caption's first line), the [[pub.description]] and a button chosen from the ad's call to action (sign up, shop now, subscribe, download, book, get a quote, watch more, else learn more); the link is not repeated in the caption. Facebook accepts YOUR picture, headline and description on the card only when the link's domain is verified for the Page's business and the Page is connected to the domain. The publish always tries your creative on the card first and lets Facebook decide: when Facebook refuses it, a [[pub.fmt.post]] goes out as a photo post (picture, link in the caption and the first comment) and a [[pub.fmt.link]] you chose yourself goes out as a link post whose card shows the website's own preview picture, with the button either way. The preview warns beforehand with Facebook's own reason, and the post's details in the [[pub.calendar]] say what really went out and why. To verify the domain once: open Meta Business Manager (business.facebook.com), Settings, Brand Safety and Suitability, Domains, Add; enter the domain (mouflon.top, without www) and prove it with one of the three methods Meta offers: a DNS TXT record (facebook-domain-verification=…) at your domain registrar, an HTML file uploaded to the website's root, or the meta tag in the home page's head; then press Verify. Then press Connect assets on the domain and tick the Page that posts: Facebook reports link ownership only to a Page assigned to the domain. The Page must be an asset of the same business (Business Manager, Accounts, Pages), and the account connected here must be that Page (reconnect if you connected another). Facebook can take a while to notice a fresh connection: the publish re-scrapes the link and asks again. From the next post on, the card shows your creative with the button. When Facebook keeps refusing, press [[pub.own.btn]] on the Page in [[pub.connections]]: it asks Facebook which Page the sign-in really posts as (with its ID), which business owns that Page, which domains are verified in that business and whether Facebook lets the Page customise the link of your website, and it names the one step that is missing (the Page belongs to no business, the domain is verified in another business, or Connect assets lacks exactly this Page). Instagram has no link cards at all: there the link stays in the caption and the first comment."),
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
        "engage": {
            "title": "Engagement: the social media scorecard and comment-to-DM flows",
            "intro": ("[[eg.nav]] has two tools for the accounts you connected. The [[eg.tab.score]] reads the followers, "
                      "the posts of the last 28 days and the interactions per post of every connected account, with the "
                      "permission the account already has, and grades them against each network's published 2026 "
                      "benchmark. [[eg.tab.dm]] watches the comments on the posts you publish: a comment with your keyword "
                      "gets a public reply and a private message with the link, the code or the booking page."),
            "steps": [
                ("Open [[eg.nav]], choose the brand and read the card: the grade (A to F), the score out of 100 and the "
                 "three parts behind it. Engagement weighs 55, cadence 30 and spread 15; only what could be measured counts. "
                 "The \"Next move\" box names the single change that adds the most points."),
                ("Each account has its own card: followers and size tier, posts per week against the recommended range, "
                 "the engagement rate against the network's average, strong and excellent marks, and the source line "
                 "(read from the account or typed by hand). Press [[eg.sc.refresh]] to read the networks again; otherwise "
                 "the figures are kept for an hour."),
                ("Where a network cannot be read (a missing permission, a plan that returns no posts, or a network without "
                 "account figures), the card says so and offers [[eg.sc.manual]]: type the followers, the posts of the last "
                 "28 days, the average interactions per post and, for TikTok, Threads, LinkedIn and Pinterest, the average "
                 "views or impressions. Figures read from the account always win over typed ones."),
                ("Open [[eg.tab.dm]] and press [[eg.dm.new]]. Pick the Facebook Page or Instagram account, one published post "
                 "or every post of the last two weeks, up to five keywords, what the person gets and its name, the link or the "
                 "code. [[eg.dm.draft]] writes the public replies, the private message and the button in the brand's language; "
                 "edit them freely. Paste a few real comments and press [[eg.dm.test.go]] to see which ones the keywords answer."),
                ("Press [[eg.dm.save]]. Every 15 minutes the flow reads the new comments on the watched posts; a comment with a "
                 "keyword (any case, accents ignored) gets the next public reply in turn and the private message, your own "
                 "comments are skipped, and each comment is answered once. [[eg.dm.run]] checks right away; [[eg.dm.pause]] "
                 "stops the flow without deleting it."),
            ],
            "notes": [
                ("Flows need Meta's messaging permissions on the connection (reading comments, replying, and sending private "
                 "replies). The account's line in [[eg.tab.dm]] says whether it is ready, needs a reconnect to grant them, or "
                 "waits for the platform to receive them from Meta. A flow that hits a missing permission pauses itself and "
                 "names the permission."),
                ("Meta allows one private reply per comment, within seven days, only from the Page or account that owns the "
                 "post. On Facebook the link opens from a button; Instagram private replies carry no buttons, so the link is "
                 "added to the text and is tappable in the app. Multi-step conversations are not part of this."),
                ("Benchmarks come from the published 2026 industry studies named on each card (Socialinsider, Rival IQ, "
                 "Buffer, Hootsuite) and are refreshed with each release; they describe averages, not your audience's "
                 "ceiling."),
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
            "title": "Clients: from first contact to approved, scheduled posts",
            "intro": ("On {agency_plans}: a client record per customer (up to your brand limit) with the brands you "
                      "manage for them and, if you want, their sign-off before anything is posted. The pipeline runs "
                      "Draft, Sent, Viewed, Approved or Changes requested, Scheduled, Published — with one reminder "
                      "sent for you."),
            "steps": [
                ("Add the client: open [[ag.clients]], type the name in [[ag.newClient]], tick [[ag.needsApproval]] "
                 "when the client must approve before publishing, and press [[ag.add]]. Attach their brands with "
                 "[[ag.addBrand]]; a member restricted to this client sees only these brands."),
                ("Contact: give the client record a contact name, email address and language (one of the five "
                 "studio languages) so the review request can be emailed in their language. Fill them in the "
                 "[[ag.newClient]] row ([[ag.contactName]], [[ag.contactEmail]], [[ag.lang]]) or later with "
                 "[[ag.editContact]] on the client; the clients API ([documentation](/docs#api)) sets the same fields."),
                ("Prepare the drafts: generate the campaign for the client's brand in [[nav.studio]], edit, score and "
                 "keep the best variants, then schedule with [[res.publishAll]] or the publish sheet. For a client "
                 "with [[ag.needsApproval]] every post is created on hold ([[pub.status.awaiting_approval]]) and an "
                 "approval request with up to {review_items} items opens under [[ag.approvals]]."),
                ("Send for review: under [[ag.approvals]] press [[ag.sendReview]] — the request is emailed from your "
                 "agency name in the client's language, with the signed link (valid from {link_min} hour to "
                 "{link_max} days, revocable) in the body only; up to {send_per_hour} sends per hour. [[ag.copyLink]] "
                 "copies the same link to paste into your own email or chat."),
                ("The client reviews: the page opens without an account, in five languages and with your white-label "
                 "branding. The client sees each item exactly as submitted, pins comments to a spot of a picture or "
                 "a moment of a video, and chooses [[ag.approve]] or [[ag.requestChanges]]. The first visit marks "
                 "the request as viewed."),
                ("Approved: the held posts go to their schedule ([[pub.status.scheduled]]) and appear in "
                 "[[pub.calendar]]; they publish at the planned time, so leave a day or two of slack for the review. "
                 "Changes requested: read the comments, fix the drafts and resubmit — the request gets a new version "
                 "and the client reviews only that."),
                ("Reminders: a request still pending {remind_h} hours after it was sent gets one reminder email, "
                 "automatically. Pending items also show in the studio's bell ([[acct.bell]]) and on the dashboard; "
                 "[[ag.pending]], [[ag.approved]] and [[ag.changes]] filter the list."),
            ],
            "notes": [
                ("The review page shows your white-label branding ([[ag.whitelabel]]). [[ag.usageCsv]] exports "
                 "credits, publishes and ad spend per client and month for your invoices. Managing clients needs the "
                 "permission [[perm.clients.manage]]; opening requests and links needs [[perm.campaigns.manage]]."),
                ("Every request, view, comment, decision and link is kept in an audit trail with who did it, so a "
                 "dispute is settled by the record, not by memory."),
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
        "dashboard": {
            "title": "The studio tab by tab, and a routine that works",
            "intro": ("The menu on the left (the tab bar on a phone) lists the views in the order you use them: set up "
                      "the brand, create, publish, then check. This is what each one is for, followed by the routine "
                      "that works for a creator and for an agency."),
            "steps": [
                ("[[nav.dashboard]]: your start page. [[dash.curBrand]] with [[dash.switchBrand]], [[dash.qa]] "
                 "([[dash.qaCreate]], [[dash.qaPublish]] and more), [[dash.nextPosts]], [[dash.campaigns]] and "
                 "[[dash.planUsage]]. The bell ([[acct.bell]]) collects approvals and notices."),
                ("[[nav.studio]]: paste a website address and press [[qc.go]] for a complete campaign, or set "
                 "[[ctrl.objective]], [[ctrl.platforms]], [[ctrl.variants]] and [[ctrl.language]] by hand first."),
                ("[[nav.brandkit]]: name, voice, products, banned words, colours, fonts and logo — what every "
                 "generation reads. [[ip.nav.memory]] is its deeper layer: claims, disclaimers, competitors and "
                 "what the brand has learned."),
                ("[[pub.calendar]] and [[cp.nav]]: everything scheduled by month or week, and the planner that turns "
                 "an objective, a budget and a period into dated slots."),
                ("[[px.nav]], [[rx.nav]], [[ct.nav]] and [[vx.nav]]: product photos into packshots and scenes, "
                 "remixes of existing ads, cartoon stills and mascots, and video spots with voice-over and captions."),
                ("[[intel.view]], [[ip.nav.radar]], [[ip.nav.markets]] and [[ip.nav.compliance]]: what your site "
                 "really sells, what competitors run, native variants per country, and claims checked per market."),
                ("[[ag.clients]] and [[ag.ads]] (Agency plans): client records with approvals, and paid campaigns "
                 "with spend caps. [[bill.nav]]: plan, usage and invoices. [[nav.settings]]: connections, engines, "
                 "team and security. [[help.nav]]: this guide."),
                ("A creator's routine — daily, ten minutes: open [[nav.dashboard]], read [[dash.nextPosts]] and the "
                 "bell, and answer anything that failed with [[pub.retry]]. Weekly, one hour: one campaign per offer "
                 "in [[nav.studio]], score the variants ([[ip.scoreTitle]]), keep the best and press "
                 "[[res.publishAll]] so the week is scheduled at well-spaced times; then one [[vx.nav]] spot or one "
                 "[[px.nav]] run for the hero product."),
                ("An agency's routine — daily: the bell and [[ag.approvals]] first (what clients approved or sent "
                 "back), then [[pub.calendar]] with [[pub.allBrandsFilter]] for failures. Weekly, per client: plan "
                 "the month in [[cp.nav]], generate the week's slots, send the set for review and publish only what "
                 "is approved. Monthly: [[ip.r.scan]] in [[ip.nav.radar]] and [[ag.usageCsv]] for the invoice."),
            ],
            "notes": [
                ("Views you cannot see are not part of your plan or your permissions: the plan table under "
                 "[[bill.nav]] shows which plan includes what, and the owner grants permissions in [[set.team]]."),
                ("On a phone the first four views sit in the bottom bar and the rest under the More button; every "
                 "view works at phone width."),
            ('Delete what you no longer need: on a campaign tile on [[nav.dashboard]], the options menu has '
             '[[dash.delete]] — the campaign leaves your history and its record; pictures that a scheduled post '
             'already uses stay available to it. In [[vx.nav]] every video tile has a delete button (and the '
             'editor a [[vx.delete]] button): the file, its poster and all saved versions go. Both ask you to '
             'confirm and cannot be undone; a video still rendering waits until it has finished.'),
            ],
        },
        "memory": {
            "title": "Brand memory: what to enter in each field",
            "intro": ("[[ip.nav.memory]] is the brief every generation for the brand reads before it writes a word: "
                      "voice, approved claims, mandatory disclaimers, banned words, competitors, products and "
                      "markets, plus what the brand has learned from your approvals and results. Fill it in once, "
                      "carefully; every campaign, video, remix and market variant inherits it."),
            "steps": [
                ("Open [[ip.nav.memory]] and choose the brand. [[ip.m.voice]]: two or three sentences on how the "
                 "brand speaks, as you would brief a copywriter — for example “Direct and warm, short sentences, we "
                 "say ‘you’, no exclamation marks, never ‘cheap’, always ‘fair price’.” [[ip.m.tone]]: move the "
                 "sliders ([[ip.t.casual]] to [[ip.t.formal]], [[ip.t.playful]] to [[ip.t.serious]] and so on) to "
                 "where the brand sits."),
                ("[[ip.m.claims]]: one verified statement per line, worded as it may appear in an ad — “Free delivery "
                 "in the EU from €49”, “Made in Portugal since 1982”, “30-day returns”. The writer uses only these "
                 "facts; anything not listed is a guess it is told to avoid."),
                ("[[ip.m.disclaimers]]: one per line, with a market prefix when it applies to some countries only — "
                 "“DE,AT: Preise inkl. MwSt.”, “*Results vary from person to person”. They are added to every ad for "
                 "those markets, and [[ip.nav.compliance]] flags copy that lacks them."),
                ("[[ip.m.banned]]: comma-separated words and phrases the brand never uses — “cheap, guaranteed, best "
                 "in the world, #1”. Together with [[kit.banned]] in [[nav.brandkit]], the writer avoids them and the "
                 "editor warns you when a text contains one."),
                ("[[ip.m.competitors]]: one per line as “Name | domain | Facebook Page id”, for example “Acme Shoes | "
                 "acmeshoes.com | 123456789012345”. The domain lets [[ip.nav.radar]] read their website; the Page id "
                 "(the number in the Ad Library address of their Page, or under About on the Page) lets it pull "
                 "their current ads. A name alone is enough to start; add the rest when you have it."),
                ("[[ip.m.products]]: one per line as “name | notes” — “Trail runner X2 | hero product, €129, "
                 "waterproof, launched in March”. [[ip.m.style]]: one visual rule per line — “natural daylight, no "
                 "studio white”, “product always on the right third”. [[ip.m.markets]]: the countries you advertise "
                 "in, as codes (“RO, DE, FR”). [[ip.m.regulated]]: tick the categories that apply so the right rule "
                 "packs run."),
                ("Keep [[ip.m.learning]] on: [[ip.approve]] and [[ip.reject]] on scored ads, plus publishing results, "
                 "fill [[ip.m.wins]] and [[ip.m.avoid]] over time. Save; [[ip.m.versions]] keeps every version and "
                 "[[ip.m.restore]] brings one back. [[ip.m.preview]] shows the exact block the writer reads."),
            ],
            "notes": [
                ("Rule of thumb: the memory holds facts and rules (what is true, what is allowed); the brand kit holds "
                 "identity (name, colours, fonts, logo, value propositions). When they disagree, fix the memory first "
                 "— it goes into every prompt."),
                "Two people editing at once: the second save is refused and reloaded, so no version is lost.",
            ],
        },
        "radar": {
            "title": "Competitor radar: what it scans, what it needs, what empty results mean",
            "intro": ("[[ip.nav.radar]] collects what your competitors are advertising right now, groups their "
                      "messages into angles and shows which angles they own and which are open for you."),
            "steps": [
                ("What it scans: the Meta Ad Library (every active ad of a Facebook Page, when the platform has "
                 "connected the library) and up to {radar_sites} competitor websites (their current headlines, "
                 "offers and claims). An AI pass then clusters every ad by angle — price, quality, speed, trust, "
                 "novelty and so on — and compares those angles with your own published variants."),
                ("What it needs: competitors in [[ip.nav.memory]] ([[ip.m.competitors]], “Name | domain | Facebook "
                 "Page id”). Page ids (up to {radar_pages} per scan) give the most complete picture; a domain gives "
                 "the website read; a name alone is used as a search term in the library."),
                ("Open [[ip.nav.radar]], choose the brand, set [[ip.r.countries]] (the markets whose ads you want, as "
                 "EU/UK codes), optionally [[ip.r.terms]] (a product category or claim to search for) and keep "
                 "[[ip.r.sites]] on. Press [[ip.r.scan]]; a scan takes about a minute and uses no credits."),
                ("Read the result from the top: [[ip.r.gaps]] lists the angles marked [[ip.s.open]] (nobody runs them "
                 "— your opportunity) and the matrix shows per angle what [[ip.r.them]] run against what [[ip.r.you]] "
                 "run ([[ip.s.contested]] when both do). [[ip.r.clusters]] shows each message group with an insight "
                 "and the number of ads behind it. [[ip.r.ads]] shows the ads themselves; [[ip.r.view]] opens the "
                 "original in the library."),
                ("Act on it: [[ip.r.beat]] on any competitor ad writes a counter-brief for your brand (same angle, "
                 "your facts, your voice); [[ip.r.generate]] turns it into variants in [[nav.studio]]. Take the open "
                 "angle first, then beat the strongest contested one."),
            ],
            "notes": [
                ("Empty or thin results: [[ip.r.empty]] means no scan has run for this brand yet. [[ip.r.addComp]] "
                 "means the memory lists no competitors — add them first. [[ip.r.noLib]] is a platform state, not a "
                 "fault of your scan: only the websites are read until the operator connects the library. A "
                 "competitor shown with an error line is not a public site or blocked our reader; check the domain. "
                 "No ads for a Page id usually means the Page runs no ads in the chosen countries right now — widen "
                 "[[ip.r.countries]] or add [[ip.r.terms]]."),
                "Scan once a month and before every big campaign. The last scan is kept per brand; a new one replaces it.",
            ],
        },
        "markets": {
            "title": "Markets: native variants for each country",
            "intro": ("[[ip.nav.markets]] takes one ad and makes a native version for every country you sell in — "
                      "transcreated, not translated: the idiom, register and references a local copywriter would "
                      "use, the price in the local format, the market's mandatory disclaimers, and a visual direction "
                      "adapted to local settings and the season."),
            "steps": [
                ("When to use it: a campaign that runs in more than one country, a launch timed to local occasions, or "
                 "a brand that should not sound translated anywhere. AdPilot covers {markets} European markets in "
                 "{languages} languages."),
                ("Open [[ip.nav.markets]], choose the brand and press [[ip.x.fromLast]] to start from the last ad you "
                 "generated, or type the base ad yourself: [[ip.x.headline]], [[ip.x.primary]], [[ip.x.cta]] and "
                 "[[ip.x.visual]] (the picture you have in mind, in one sentence)."),
                ("[[ip.x.price]] and [[ip.x.currency]]: enter the price once; each variant shows it in the local "
                 "format, in that same currency. Nothing is converted, so quote the price you actually charge there."),
                ("Choose [[ip.x.markets]] (up to 10) and press [[ip.x.go]]. Each market comes back with its copy, "
                 "[[ip.x.holidays]] (the next local occasions worth a post) and [[ip.x.notes]] (what to say or avoid "
                 "there). [[ip.x.gen]] makes the pictures and the full variant set for that market in the brand's "
                 "style."),
                ("In a campaign: plan the period in [[cp.nav]] with the same markets, localise the hero ad here, and "
                 "generate the market variants two days before each local occasion the planner shows. Publish them "
                 "with [[pub.schedule]] in the market's time zone."),
            ],
            "notes": [
                ("Prices and disclaimers follow [[ip.nav.memory]] when they are set there (markets, mandatory "
                 "disclaimers with a country prefix). A variant marked as not translated means no language engine was "
                 "available for that pass; run it again later or edit the copy by hand."),
                "Localising is one text generation per market; the pictures are billed only when you press [[ip.x.gen]].",
            ],
        },
        "compliance": {
            "title": "Compliance: AI labels and claims checked per market",
            "intro": ("[[ip.nav.compliance]] shows how your content is marked as AI-generated and checks a text "
                      "against the regulated-claims rules of a market and a category before it goes out. Use it on "
                      "every ad in health, finance, real estate, alcohol, gambling or crypto, and on any ad that makes "
                      "a strong claim."),
            "steps": [
                ("[[ip.k.c2pa]]: whether the platform signs your files with content credentials or marks them in "
                 "metadata only. Every generated picture and video carries the machine-readable AI marker either "
                 "way."),
                ("[[ip.k.flags]]: per network, whether AdPilot sets the network's own AI label through its "
                 "[[ip.k.api]] ({ai_label_networks}) or the network reads it [[ip.k.meta]]. A visible label in "
                 "captions is your choice: [[kit.aiLabel]] in [[nav.brandkit]]."),
                ("[[ip.k.check]]: paste the [[ip.k.text]], choose the [[ip.k.market]] and [[ip.k.lang]], tick the "
                 "categories that apply and press the button. Issues come back with a severity and the rule they "
                 "rest on; [[ip.k.blocked]] means the category may not be advertised in that market at all."),
                ("[[ip.k.fixed]] is the same text with the mandatory disclaimers added and the risky claims softened "
                 "— [[ip.k.copy]] it into the ad, or keep your wording and add what the issues ask for."),
                ("In a campaign: set [[ip.m.regulated]] and the disclaimers in [[ip.nav.memory]] once, so every "
                 "generation already carries them; then run the check on the final copy of each market before you "
                 "publish, and keep the result with the client's approval."),
            ],
            "notes": [
                ("The rule packs are a safety net, not legal advice: they encode well-known EU-wide and national rules "
                 "and the networks' policies, and national rules change. The creative score's [[ip.c.policy]] line "
                 "gives a first warning on every ad, and the shield refuses a remix or mascot prompt that breaks the "
                 "brand's rules before any credit moves."),
            ],
        },
        "agent": {
            "title": "The Agent: ask the specialist council from any view",
            "intro": ("[[ag2.nav]] is the side panel at the right of every view (the button in the top bar, or Alt+A). "
                      "It answers questions about the brand, the campaign or the creative you selected with the same "
                      "council of specialists that writes your ads, and replies with cards: a text, a list, a draft you "
                      "can copy, or a note that tells you where to look."),
            "steps": [
                ("Open [[ag2.nav]]. The [[ag2.ctx]] chips show what the Agent sees: the view you are in, the brand and "
                 "the selected object (a creative in the editor, a plan slot, a post). Remove a chip to leave that part "
                 "out; the Agent never reads anything you have not opened. The selection chip reads “[[ag2.ctx.none]]” until "
                 "you pick something in a view; hover it for the explanation. With every message the Agent also gets what "
                 "AdPilot already holds about the brand: the site read with its products and prices, the brand kit, the "
                 "markets, the last radar scan and the brand memory, so it never asks you for those again. When one is "
                 "missing it names the view that gathers it and answers with the rest. The owner of the platform sees the "
                 "reason under an answer that failed; everyone else only the message that nothing was charged."),
                ("Write in [[ag2.ask]] in any language and press [[ag2.send]] (Enter). Type / to choose a skill: "
                 "[[ag2.skill.market]], [[ag2.skill.competitors]], [[ag2.skill.audience]] and [[ag2.skill.copy]] on "
                 "every plan, [[ag2.skill.analysis]] and [[ag2.skill.virality]] from Creator; without one the Agent "
                 "picks the skill from your message. Type @ to point at a product from the brand memory or at the "
                 "selection."),
                ("The first message starts a conversation. [[ag2.chats]] lists the brand's conversations; "
                 "[[ag2.chats.new]] starts another and [[ag2.chats.del]] removes one. Older turns are summarised so a "
                 "long conversation keeps its gist."),
                ("Some skills propose actions as well as words: [[ag2.skill.variator]] and [[ag2.skill.recreate]] offer a new "
                 "still from the selected creative's picture, [[ag2.skill.brief]] a 30-day plan from the planning team or a "
                 "preview of a governed plan. An action card shows the estimate in credits first (the view's normal price, "
                 "nothing extra for the Agent); [[ag2.act.run]] asks you to confirm a cost before anything starts, and the "
                 "result opens in its own view. Publishing never runs from a card: the plan is only previewed and the "
                 "Calendar with your reviewer executes it. On Free the proposals are shown with the plan message."),
                ("The Dashboard carries the Agent's daily card, [[ag2.day]]: up to three steps for the selected brand, "
                 "read each morning from the first-run guide, the competitor radar, the calendar, the scorecard and your "
                 "credits, free on every plan. Each step opens the view that does it, [[ag2.day.ask]] opens the panel with "
                 "the question written, and [[ag2.day.done]] ticks it off for everyone on the account. On the "
                 "{agent_daily_plans} plans the council adds a note on why these steps today, and [[ag2.day.refresh]] "
                 "rewrites the card up to three times a day."),
                ("Metering: a Standard answer costs one credit per {agent_per_credit} exchanges, and the counter under "
                 "the message box shows where you are in the current block. Every month your plan brings Agent credits "
                 "from the house ({agent_ladder}); they are used before your own credits and do not carry over."),
                ("[[ag2.tier.maxim]] (the [[ag2.tier]] switch, on the {agent_maxim_plans} plans) uses a stronger model "
                 "with longer answers and costs one credit per exchange. Keep it for the decisions that matter."),
            ],
            "notes": [
                ("An answer that fails is never charged: the Agent says so and the counter does not move. Answers are "
                 "suggestions in the brand's language; nothing is published or changed without you."),
                ("Workspaces that use their own AI keys on a paid plan: exchanges are counted but cost no credits. "
                 "[[bill.nav]] shows the house credits used this period next to the other meters."),
            ],
        },
        "settings": {
            "title": "Settings, panel by panel",
            "intro": ("[[nav.settings]] holds everything that is about the workspace rather than one campaign. Panels "
                      "you cannot change are greyed out with the note [[set.ownerOnly]]: ask the owner, or ask for "
                      "the permission."),
            "steps": [
                ("[[set.team]]: who works here and what each person may do (see the team guide). [[set.plan]]: the "
                 "plan, the credits used this period and the publishes left — the same numbers as [[bill.nav]], at a "
                 "glance."),
                ("[[set.engines]]: the engine for [[set.image]] and [[set.video]], and [[set.yourKeys]] on plans with "
                 "own-key support — pictures, voice-over and video can run on your own account's key instead of "
                 "credits, within the plan's monthly own-key allowance."),
                ("[[set.biz]]: company name, address, contact, VAT number and policy pages — what Meta, TikTok and "
                 "LinkedIn ask for when you register and verify the brand. Pulled from the brand's website; correct "
                 "it once."),
                ("[[pub.connections]]: Facebook Pages and Instagram accounts, which brands each one serves and which "
                 "is the default. [[net.title]]: LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business "
                 "Profile, Reddit and Snapchat. [[intel.engines]]: the image models in use and this period's AI "
                 "usage."),
                ("[[ag.adAccounts]], [[ag.whitelabel]] and [[ag.apiKeys]] (Agency plans): the Meta ad account and its "
                 "spend caps, your name and colours on the client review page, and keys for the API and MCP."),
                ("[[ops.security]]: password, two-factor sign-in and signing out everywhere. [[ops.invites]]: "
                 "invitations by email. [[ops.data]] (owner): export everything as a ZIP, or delete the workspace."),
                ("In the account menu (your name, top right): [[theme.title]] — [[theme.dusk]] or [[theme.day]] — and "
                 "[[lang.label]] for the studio language, both saved in this browser only."),
            ],
            "notes": [
                ("Connections, engines and keys are owner-only; a member sees the panels but cannot change them. Keys "
                 "are stored encrypted and shown only as set or not set."),
            ],
        },
        "quality": {
            "title": "Prompts and quality: what to write, and 720p or 4K",
            "intro": ("Two things decide how good a generated picture or video looks: what you write, and the quality "
                      "tier you pick. This guide gives a prompt recipe for each place you can write one, and a plain "
                      "comparison of the video tiers."),
            "steps": [
                ("The recipe for any picture prompt: subject + setting + light + mood + what must not appear. “Our "
                 "trail runner X2 on wet granite at dawn, soft side light, mist in the valley, no people, no text” "
                 "beats “nice shoe photo”. Name real materials and colours; the brand's colours and style notes are "
                 "added for you."),
                ("Where you write picture prompts: [[ed.bgPrompt]] in the editor ([[ed.bgGenerate]] makes a text-free "
                 "background so your layers stay sharp, {img_std} credit); [[px.custom]] in [[px.nav]] for a scene "
                 "around the real product (one sentence of setting and light; the product itself is kept); the "
                 "description in [[rx.tab.static]] for what should change in an existing ad."),
                ("Picture quality: ads in [[nav.studio]] and backgrounds are made at standard quality ({img_std} "
                 "credit each). [[px.nav]] offers [[px.qLow]] for cheap exploration and [[px.qHigh]] ({img_prem} "
                 "credits) for the shots you will actually publish. Choose premium for close-ups, skin, fabric, "
                 "metal and anything with small text or fine edges."),
                ("Video brief ([[vx.brief]]): the offer, the one line that must be said, the mood and who appears — "
                 "“Spring sale, 20% on all running shoes until Sunday; must say ‘free returns’; energetic, "
                 "early-morning city run, one runner, no other brands' logos.” Then in the storyboard "
                 "([[vx.direct]]) refine each scene: [[vx.vo]] is what is said, [[vx.prompt]] is what is seen — one "
                 "shot, one action, the camera move named (“slow push-in”, “handheld follow”)."),
                ("Presenter and cast: [[vx.pr.direction]] is the delivery (“warm, confident, light smile”), "
                 "[[vx.cast.brief]] the person (“a woman in her thirties, short dark hair, linen shirt”). Write the "
                 "script as spoken language, one idea per sentence, 20 to 25 words per 10 seconds."),
                ("Video quality ([[vx.quality]]), per started {block_s} seconds: motion graphic {w_motion} credits "
                 "(brand pictures and text, no AI footage), draft {w_draft}, standard {w_standard} ({res_std}), "
                 "premium {w_premium} ({res_prem}) and 4K {w_4k} ({res_4k}). Pick with the table below; the "
                 "storyboard shows the exact cost before [[vx.render]] bills anything."),
                ("Whatever the tier: generate three variants, score them ([[ip.scoreTitle]], [[ip.fixes]]), publish "
                 "the best and let the brand learn from your approvals. No quality setting rescues a vague prompt; a "
                 "precise prompt looks good even in standard."),
            ],
            "table": {
                "caption": "Standard ({res_std}) compared with 4K",
                "head": ["", "Standard · {res_std}", "4K"],
                "rows": [
                    ["Credits per started {block_s} seconds", "{w_standard}", "{w_4k}"],
                    ["Looks right on", "Phones: feed, stories, reels, TikTok; most paid social",
                     "Large screens: YouTube, connected TV, in-store displays, websites, presentations"],
                    ["Choose it for", ("Daily organic posts, tests of hooks and offers, drafts to show a client, "
                                       "anything with a short life"),
                     ("Hero spots, launches, paid campaigns with a long run, close-ups of product detail, footage you "
                      "will cut into other videos")],
                    ["Render time", "Minutes", "Noticeably longer; render once the storyboard is final"],
                    ["The same credits buy", "About {ratio4k} times more footage",
                     "One spot you can also deliver downscaled to every placement"],
                ],
            },
            "notes": [
                ("Premium ({res_prem}, {w_premium} credits) sits between the two: the choice for paid social when "
                 "phones are the main screen but the product needs detail. [[vx.saveRender]] re-makes only the shots "
                 "you changed, at the same tier."),
                ("Every tier carries the machine-readable AI marker, and the tier never changes the duty to disclose "
                 "AI content where the law requires it."),
            ],
        },
    },
}
