"""English wording of the legal pages (see adpilot/legal_pages/__init__.py for the
placeholders and block types). Plain text: escaped by the renderer."""

C = {
    "ui": {
        "draft": "Draft — pending legal review by counsel.",
        "toc": "Contents", "to_confirm": "to be confirmed by the operator", "and": " and ",
        "unlimited": "unlimited", "on_request": "individual offer", "once": "{n} once",
        "price_fmt": "{net} excl. VAT · {gross} incl. {rate}% VAT ({country})",
        "plans_caption": "Prices per month. VAT shown for {country}; the checkout uses the VAT of your billing country.",
        "th_plan": "Plan", "th_month": "Monthly billing", "th_year": "Annual billing (per month)",
        "th_credits": "Credits per period", "th_publishes": "Publishes per period", "th_brands": "Brands",
        "th_seats": "Seats", "th_byo": "Generations on your own keys per period",
        "th_item": "Item", "th_price": "Price", "th_billing": "Billing",
        "billing_once": "one-time", "billing_month": "monthly, per unit",
        "pack_credits": "{n} credits", "pack_publishes": "{n} publishes",
        "extra_brand": "Extra brand", "extra_seat": "Extra seat",
        "th_output": "Output", "th_cost": "Credits",
        "w_image": "Image, {q}", "w_video": "Video, {q}, per {s} seconds",
        "w_motion": "Motion graphic (template animation, no AI footage), per {s} seconds", "w_copy": "Ad copy",
        "q_standard": "standard", "q_premium": "premium", "q_4k": "4K", "q_draft": "draft",
        "q_economy": "economy", "q_look": "twin look (outfit or setting)",
        "w_broll": "B-roll cutaway in a twin clip (5 seconds)", "w_avatar": "Twin footage (your own face), {q}, per {s} seconds",
        "w_speech": "Twin voice, {q}, per 1,000 characters", "w_clone": "Twin voice set-up, {q} (one-time)",
        "q_cartoon": "cartoon style", "q_remix": "static ad remix", "q_clone": "video ad clone, 720p",
        "q_clone_hd": "video ad clone, 1080p", "q_restyle": "own-ad restyle, 720p", "q_restyle_hd": "own-ad restyle, 1080p",
        "w_cast_mascot": "Brand mascot sheet (one-time casting)", "w_cast_presenter": "Generated presenter (one-time casting)",
        "th_network": "Network", "th_scopes": "Permissions (OAuth scopes)", "scopes_caption": "Permissions requested per network",
        "th_provider": "Provider", "th_purpose": "Purpose", "th_location": "Location",
        "th_safeguard": "Safeguard for transfers",
        "p_hosting": "Hosting, content delivery and protection against attacks",
        "p_db": "Database and file storage of your account", "p_pay": "Payments, invoices and VAT calculation",
        "p_mail": "Service emails", "p_text": "Ad copy and website analysis",
        "p_openai": "Ad copy, images and voice-over", "p_google": "Ad copy, images and video",
        "p_router": "Routing text requests to AI models", "p_fal": "Images and video",
        "p_video": "Video", "p_voice": "Voice-over", "p_image": "Images",
        "loc_us": "USA", "loc_global": "Worldwide network (US company)", "loc_stripe": "EU (Ireland) and USA",
        "loc_tbc": "Outside the EU (to be confirmed)",
        "sg_eu": "Not needed (EU)",
        "sg_dpf": "EU–US Data Privacy Framework where the provider is certified, otherwise Standard Contractual Clauses",
        "th_name": "Name", "th_type": "Type", "th_duration": "Duration", "th_category": "Category",
        "t_cookie": "Cookie", "t_local": "Local storage", "t_session": "Session storage",
        "cat_necessary": "Strictly necessary", "cat_functional": "Functional (your settings, no tracking)",
        "s_session": "Keeps you signed in (HttpOnly, SameSite=Lax, Secure over HTTPS). Set when you sign in.",
        "s_consent": ("Remembers during sign-up that you accepted the terms and the privacy policy, so that the "
                      "acceptance is recorded with your new account. Only sent to the sign-up pages."),
        "s_ack": "Remembers that you closed the cookie notice.",
        "s_locale": "The language you chose for the interface.",
        "s_theme": "The look you chose for the studio (Dusk or Daylight).",
        "s_rail": "Whether you keep the studio side menu expanded with labels or collapsed to icons.",
        "s_panel": "Whether you left the Agent side panel open or closed.",
        "s_panel_w": "The width you gave the Agent side panel on a desktop screen.",
        "s_brand": "The brand you last worked on in the studio.",
        "s_ob": "That you finished or skipped the studio introduction.",
        "s_dash_stars": "Campaigns you starred on the dashboard. One list per signed-in user, named with the account's internal ID (never your email).",
        "s_dash_pins": "Activity entries you pinned on the dashboard. One list per signed-in user, named with the account's internal ID (never your email).",
        "s_rlang": "The language of a shared review page.",
        "s_twin_selection": "The selected twin and script IDs, so you can resume after reloading this tab.",
        "s_rname": "The name you enter on a shared review page.",
        "s_rtoken": "The access key of a review link while the review page is open.",
        "d_days": "{n} days", "d_minutes": "{n} minutes", "d_until_clear": "Until you clear your browser data",
        "d_tab": "Until you close the tab",
        "media_keep": "kept until you delete them or your account",
        "media_days": "deleted automatically {n} days after they were created, or earlier if you delete them",
        "overage_on": ("Usage beyond the allowance is only charged if the account owner switches on overage under "
                       "Billing, with a monthly spending cap between €{min} and €{max}; the unit prices are shown "
                       "there before it is switched on. Overage is off by default."),
        "overage_off": ("Usage beyond the allowance is never charged automatically: when it is used up you can buy a "
                        "pack or change plan."),
        "dsa_langs": "English and Greek",
    },
    # ------------------------------------------------------------------ /legal
    "legal": {
        "intro": [("company",)],
        "sections": [
            ("contact", "Contact", [
                "Email: {email}. Messages are read and answered by people, not only by automated systems.",
                "Registered office: {office}.",
            ]),
            ("dsa", "Points of contact under the Digital Services Act", [
                ("For authorities of the Member States, the European Commission and the European Board for Digital "
                 "Services (Article 11 of Regulation (EU) 2022/2065), and for users of the service (Article 12): "
                 "{email}. Languages: {dsa_langs}."),
                "To report content you consider illegal, please use the form at {report}.",
            ]),
            ("disputes", "Consumer complaints and dispute resolution", [
                ("Complaints can be sent to {email}. We are not obliged and have not committed to take part in "
                 "proceedings before an alternative dispute resolution body; if we cannot settle a complaint, we "
                 "will tell you in writing which body is competent and whether we will take part. The EU online "
                 "dispute resolution platform was closed on 20 July 2025."),
            ]),
            ("documents", "Legal documents", [
                ("ul", ["{terms}", "{privacy}", "{cookies}", "{accessibility}", "{withdraw}", "{report}"]),
            ]),
        ],
        "numbered": False,
    },
    # ------------------------------------------------------------------ /terms
    "terms": {
        "meta": "Version {terms_version}",
        "sections": [
            ("parties", "Who we are and who these terms apply to", [
                ("These terms of service are the contract between {name}, {legal_form}, registration no. {reg}, "
                 "VAT no. {vat}, registered office: {office} (“we”, “us”), and you, the person or business that "
                 "creates an AdPilot account (“you”). Contact: {email}."),
                ("You are a consumer if you are a natural person using AdPilot for purposes outside your trade, "
                 "business, craft or profession. Some sections give consumers additional rights. Nothing in these "
                 "terms limits the rights that mandatory consumer law gives you."),
                ("The contract can be concluded in English, Romanian, Greek, French or German; all versions have the "
                 "same content. The version you accepted is recorded with your account; this page always shows the "
                 "current version, and you can save or print it."),
            ]),
            ("service", "The service", [
                ("AdPilot is an online advertising studio. You add a brand by its website; AdPilot analyses the "
                 "site and generates advertising copy, images and video with AI models, lets you edit the results, "
                 "and lets you download them or publish and schedule them to the social accounts you connect."),
                ("AdPilot is a digital service supplied continuously while your plan runs. We may improve or change "
                 "features. We keep the main characteristics of a paid plan for the period you have paid for and "
                 "announce changes that affect you negatively in advance (section “Changes to these terms”)."),
            ]),
            ("account", "Concluding the contract and your account", [
                ("ul", [
                    ("To open an account you enter your email address and a password and accept these terms and "
                     "the {privacy}. You can correct your entries in the form before you submit it. The free "
                     "contract is concluded when the account is created."),
                    ("To buy a plan or a pack, choose it under Billing in the {studio}. You are taken to the "
                     "checkout of our payment provider Stripe, where you see the total price including VAT, can "
                     "correct your details and confirm with the payment button. The paid contract is concluded "
                     "when the payment is confirmed. We then send you an email with the contract details, these "
                     "terms and the withdrawal information."),
                    "You must be at least 18 years old. If you act for a business, you confirm that you may bind it.",
                    ("Keep your credentials secret. The account owner manages members and their permissions, "
                     "connected social accounts, billing and the account's data."),
                ]),
            ]),
            ("plans", "Plans, credits and publishes", [
                "The plans and what they include:",
                ("plans",),
                ("ul", [
                    ("Credits pay for generation on our AI providers. Each plan includes credits and publishes "
                     "(posts that go live on a network) for each billing period. The Free plan includes "
                     "{free_credits} credits once and {free_publishes} publishes per period; its images carry a "
                     "watermark."),
                    ("The included allowance is renewed at the start of each billing period. Included credits and "
                     "publishes that you have not used do not carry over."),
                    ("Credits and publishes bought as packs are added to your account, are used after the included "
                     "allowance, are not reset at renewal and remain available while your account exists."),
                    "{overage}",
                ]),
                "Credits used per output:",
                ("weights",),
                "Packs and extras:",
                ("packs",),
            ]),
            ("prices", "Prices, VAT and payment", [
                ("Our prices are set excluding VAT. Consumers in the EU pay the VAT of their country of residence; "
                 "the total including VAT is shown in the checkout before you pay and on the invoice. Business "
                 "customers with a valid VAT number from another EU Member State are invoiced without VAT under "
                 "the reverse-charge procedure. VAT is calculated by Stripe Tax from your billing address and VAT "
                 "number."),
                ("The tables in this section show the price excluding VAT and, for the country detected from your "
                 "connection, the price including VAT. The amount shown in the checkout is the amount you pay."),
                ("Payment is made through Stripe by card or another method offered in the checkout. Card details go "
                 "directly to Stripe and never reach our servers. Invoices are available under Billing."),
            ]),
            ("renewal", "Term, renewal, trial and cancellation", [
                ("ul", [
                    ("Plans run for one month or one year, as you choose, and renew automatically for the same "
                     "period at the price then in force until they are cancelled. We announce price changes at "
                     "least 30 days before the renewal they apply to."),
                    ("You can cancel at any time under Billing with the “Cancel subscription” button (Stripe "
                     "customer portal). The plan then ends at the end of the period you have paid for: you keep "
                     "access until then and are not charged again. Afterwards the account continues on the Free "
                     "plan."),
                    ("The {trial_plans} plans can be tried free of charge for {trial_days} days, once per account. "
                     "You enter a payment method at the start; the first payment is taken when the trial ends "
                     "unless you cancel before. If no payment method is available at the end, the trial ends "
                     "without charge."),
                    ("You can change plan in the customer portal. Before you confirm, the portal shows the price "
                     "difference and when the change takes effect."),
                ]),
            ]),
            ("withdrawal", "Right of withdrawal for consumers", [
                ("If you are a consumer, you can withdraw from a paid contract within 14 days without giving any "
                 "reason. You can do so online with the function “{withdraw}” (in the footer of every page and "
                 "under Billing in the studio, confirmed with the button “{confirm_label}”), with the model form "
                 "below, or with any other clear statement to {email}."),
                ("AdPilot is a digital service. Starting it during the withdrawal period does not make you lose the "
                 "right of withdrawal. If you withdraw after asking us to start, you pay only for the share of the "
                 "service supplied until you informed us, in proportion to the total price: for a subscription the "
                 "elapsed share of the paid period or, if larger, the share of the period's included credits you "
                 "had used when you withdrew; for a pack the share of its credits or publishes already used. "
                 "We refund the rest (Articles 14(3) and 16(a) of Directive 2011/83/EU, as clarified by the Court "
                 "of Justice of the European Union in case C-234/25)."),
                ("withdrawal",),
                ("A withdrawal ends the contract concerned: a subscription is cancelled at once and the account "
                 "continues on the Free plan; for a pack, its unused units are removed from the account."),
            ]),
            ("own-keys", "Your own AI provider keys", [
                ("On plans that allow it, the account owner can add API keys of their own AI provider accounts. "
                 "Generation on your keys uses no credits, up to the plan's limit per period shown above; "
                 "publishing still counts against the publish allowance."),
                ("You contract directly with that provider, pay its charges and are responsible for complying with "
                 "its terms. We store your keys encrypted, use them only for your requests and never display them "
                 "again in full."),
            ]),
            ("social", "Connected social accounts", [
                ("When you connect a social network (for example Facebook, Instagram, Threads, LinkedIn, TikTok, "
                 "YouTube, Pinterest, X, Reddit, Snapchat or Google Business Profile), you authorise AdPilot to post "
                 "as the accounts you select, under that network's terms. You can disconnect at any time. Networks "
                 "may limit, review or reject posts; we cannot guarantee that a network accepts or keeps a post."),
            ]),
            ("acceptable-use", "Acceptable use, moderation and complaints", [
                ("You may not use AdPilot for content or advertising that is illegal or infringes the rights of "
                 "others — for example misleading or aggressive advertising, unlawful health, financial or gambling "
                 "claims, illegal hate speech, content that sexualises minors, infringements of copyright, "
                 "trademarks, personality or data protection rights — nor for spam, malware, or attempts to break, "
                 "overload or reverse-engineer the service or to access another account's data."),
                ("How we moderate content (Article 14 of the Digital Services Act): we do not review your content "
                 "before you publish it. Automated checks run when you generate: the compliance checks flag "
                 "regulated claims (for example health, finance, real estate, alcohol, gambling and crypto-assets) "
                 "and add the disclaimers you configure or that the law requires, and a quality score rates each "
                 "creative. These checks advise you; they do not remove content. The AI providers may refuse "
                 "requests under their own usage policies."),
                ("Anyone can report content they consider illegal with the form at {report}. We handle notices "
                 "without undue delay, diligently and objectively, and inform the notifier and the user concerned "
                 "of our decision. If we remove or disable content or suspend or close an account, the user "
                 "concerned receives a statement of reasons, unless the law forbids it."),
                ("We may suspend or close an account that seriously or repeatedly breaks these terms or the law, or "
                 "does not pay — after a warning where that is reasonable, and at once in urgent cases such as a "
                 "security risk or manifestly illegal content."),
                ("You can complain about a moderation decision, or about anything else, by writing to {email} within "
                 "six months. A person reviews every complaint and we answer in writing."),
            ]),
            ("ai-output", "AI-generated output", [
                ("Output is produced by AI models. It can be inaccurate, resemble content made for others, or be "
                 "unsuitable for your purpose. Review every creative before you use it. You are responsible for "
                 "what you publish, including compliance with advertising law and each network's policies."),
                ("The image creatives AdPilot composes with AI imagery carry machine-readable markings that identify "
                 "them as AI-generated (IPTC digital source type metadata, and C2PA content credentials where "
                 "enabled), and we set the networks' AI-content labels when we publish for you. Do not remove "
                 "these markings."),
                ("If you publish image, audio or video content that resembles real people, objects, places or events "
                 "and could falsely appear authentic (a “deep fake”), you must disclose that it was artificially "
                 "generated or manipulated (Article 50(4) of Regulation (EU) 2024/1689, the AI Act). The same "
                 "applies to AI-generated text published to inform the public on matters of public interest, unless "
                 "a person has reviewed it and holds editorial responsibility."),
                "AdPilot itself does not train AI models on your content.",
            ]),
            ("content", "Your content, intellectual property and licence", [
                ("You keep all rights in the materials you provide (logos, images, texts, website content). For the "
                 "term of the contract you grant us a non-exclusive licence to host, process and transmit them and "
                 "to generate output from them, solely to provide the service to you."),
                ("As between you and us, the output generated for you is yours: to the extent we hold any rights in "
                 "it, we grant you a worldwide, perpetual and unrestricted licence to use, edit and publish it, also "
                 "commercially. Whether AI output is protected by copyright depends on the applicable law; we do "
                 "not promise that it is, nor that it is free of third-party rights — check output that resembles "
                 "existing brands, works or people."),
                ("You confirm that you hold the rights to everything you upload or ask us to use. The software, the "
                 "studio and our brand remain ours."),
            ]),
            ("export", "Data export and switching provider", [
                ("Account owners can export the account's data at any time and free of charge: a ZIP archive with a "
                 "structured JSON file (data.json) of the workspace, its brands, campaigns, ad sets, users and other "
                 "records, and the media files in their formats (PNG images, MP4 videos). Secrets such as social "
                 "tokens, API keys and two-factor secrets are not exported. If an account holds more than "
                 "{max_media} media files or {max_media_gb} GB, the archive says so and we provide the rest on "
                 "request to {email}."),
                ("We charge no switching or exit fees (Regulation (EU) 2023/2854, the Data Act). Ending a paid plan "
                 "deletes nothing: the account continues on the Free plan and the data remains available for export "
                 "until the account is deleted. When an account owner deletes the account, its data is erased (see "
                 "the {privacy}). On request we help with the transfer of the exportable data to another provider."),
            ]),
            ("liability", "Liability", [
                ("We are liable without limitation for intent and gross negligence, for injury to life, body or "
                 "health, and wherever mandatory law, including product liability law, so provides."),
                ("For slight negligence we are liable only for breaches of essential contractual obligations — those "
                 "that make proper performance possible and on which you may rely — and only for damage that is "
                 "typical and was foreseeable when the contract was concluded. Towards business customers this "
                 "liability is in addition limited, per contract year, to the fees paid in the twelve months "
                 "before the event."),
                ("We aim for high availability but cannot guarantee uninterrupted service; maintenance and incidents "
                 "at hosting, AI or network providers can cause interruptions."),
                ("Consumers keep all their statutory rights where the digital service does not conform to the "
                 "contract, including having it brought into conformity, a price reduction or termination "
                 "(Directive (EU) 2019/770)."),
            ]),
            ("law", "Governing law and courts", [
                ("These terms are governed by the law of the Republic of Cyprus, excluding its conflict-of-law rules "
                 "and the UN Convention on Contracts for the International Sale of Goods. If you are a consumer "
                 "resident in another country, you also keep the protection of the mandatory provisions of the law "
                 "of your country of residence (Article 6 of Regulation (EC) No 593/2008, Rome I)."),
                ("Consumers can bring proceedings in the courts of their country of residence or of Cyprus; we can "
                 "bring proceedings against a consumer only in the courts of the consumer's country of residence "
                 "(Articles 17 and 18 of Regulation (EU) No 1215/2012, Brussels Ia). For business customers the "
                 "courts of the Republic of Cyprus have exclusive jurisdiction."),
            ]),
            ("complaints", "Complaints and alternative dispute resolution", [
                ("Please send complaints to {email}. We confirm receipt and answer in writing."),
                ("We are not obliged and have not committed to take part in proceedings before an alternative "
                 "dispute resolution body. If we cannot settle a complaint with you, we will tell you on a durable "
                 "medium which body is competent and whether we will take part. The EU online dispute resolution "
                 "platform was closed on 20 July 2025."),
            ]),
            ("changes", "Changes to these terms", [
                ("We may change these terms for valid reasons, such as new legal requirements, new features or "
                 "security needs. We inform account owners by email at least 30 days before a change takes effect "
                 "and describe it. If you do not agree, you can cancel before the change applies; paid periods "
                 "already started continue under the previous terms."),
            ]),
            ("final", "Final provisions", [
                ("If a provision of these terms is invalid, the rest remains in force. Our contact details are on "
                 "the {legal} page."),
            ]),
        ],
    },
    # ---------------------------------------------------------------- /privacy
    "privacy": {
        "meta": "Version {privacy_version}",
        "sections": [
            ("controller", "Controller and contact", [
                ("{name}, {legal_form}, registration no. {reg}, registered office: {office}, is the controller for "
                 "the personal data described in this policy. For every data protection question, including the "
                 "exercise of your rights, write to {email}."),
            ]),
            ("data", "What data we process", [
                ("ul", [
                    ("Account data: your email address, name if you give it, a salted password hash, your account, "
                     "role and permissions, the record of your acceptance of the terms and of this policy, and "
                     "two-factor settings if you turn them on."),
                    ("Brand and content data: the websites you add, the brand details we extract from them, the "
                     "materials you upload, and the copy, images and videos you generate, edit, schedule or "
                     "publish."),
                    ("Connected social accounts: the access tokens and identifiers the network gives us when you "
                     "connect it (details for Facebook and Instagram below)."),
                    ("Billing data: plan, subscription status, invoices, payments, refunds and the VAT number if you "
                     "give one. Card details are handled by Stripe and never reach our servers."),
                    ("Communications: emails you send us, withdrawal statements, notices of illegal content and "
                     "complaints, with the date and time they were made."),
                    ("Technical data: IP address, browser type and request logs (method, path, status and duration — "
                     "never query strings), used for security, rate limiting and troubleshooting."),
                    "Review links: the name a reviewer enters on a shared review page and their comments.",
                ]),
            ]),
            ("purposes", "Purposes and legal bases", [
                ("ul", [
                    ("Providing the service, your account and the contract, including service emails such as "
                     "confirmations, verification codes and trial or payment notices — Article 6(1)(b) GDPR "
                     "(contract)."),
                    ("Payments, invoices, VAT and accounting — Article 6(1)(b) and (c) GDPR (contract and legal "
                     "obligations under tax and accounting law)."),
                    ("Handling withdrawal statements, complaints and notices of illegal content — Article 6(1)(c) GDPR "
                     "(obligations under consumer law and the Digital Services Act)."),
                    ("Security, preventing abuse and fraud, rate limiting and logs — Article 6(1)(f) GDPR (our "
                     "legitimate interest in a secure and reliable service)."),
                    ("We do not send marketing emails without your consent (Article 6(1)(a) GDPR), which you can "
                     "withdraw at any time."),
                ]),
                ("Your email address and a password are required to conclude the contract; without them we cannot "
                 "provide the service. We do not take decisions with legal or similarly significant effects based "
                 "solely on automated processing."),
            ]),
            ("meta", "Facebook and Instagram data", [
                ("When you connect Facebook or Instagram we receive, through Facebook Login, an access token for "
                 "each Facebook Page you choose and for its linked Instagram professional account, the Page and "
                 "Instagram account ids, names and usernames, the permissions you granted, and your app-scoped "
                 "Facebook user id. We do not receive your Facebook password."),
                ("We use the tokens only to do what you ask in AdPilot: list the Pages and Instagram accounts you may "
                 "post as, publish or schedule the posts you create, read back the post id and link, check that the "
                 "connection still works, and delete a post when you cancel it. We request pages_show_list, "
                 "pages_manage_posts, pages_read_engagement, business_management, instagram_basic and "
                 "instagram_content_publish for these purposes only. We do not sell this data or use it for "
                 "advertising profiles."),
                "Tokens are encrypted at rest (AES-256-GCM), never shown in the browser and never written to logs.",
            ]),
            ("ads", "Paid advertising data (Meta Ads)", [
                ("If the account owner connects a Meta ad account for paid campaigns (a connection separate from "
                 "publishing), we receive through Facebook Login an access token with the permissions {ads_scopes}, "
                 "and the lists of ad accounts (id, name, currency, status, time zone), Facebook Pages (with their "
                 "linked Instagram account) and pixels the token can reach. You then choose the ad account, Page and "
                 "pixel AdPilot uses."),
                ("We use this connection only to do what you ask: create, start, pause and end the campaigns you "
                 "launch from AdPilot, within the budget and the monthly spend cap you set. For each launched "
                 "campaign we read Meta's figures per ad and day — impressions, reach, frequency, clicks, spend, "
                 "conversions and revenue — to show you reports, pause campaigns when your monthly spend cap is "
                 "reached and detect ads whose results are declining (ad fatigue). These figures are statistics "
                 "about your campaigns; we do not receive data about the individual people who saw your ads."),
                ("Legal basis: Article 6(1)(b) GDPR (the contract). The token is encrypted at rest (AES-256-GCM) and "
                 "never shown in the browser. Disconnecting the ad account deletes the connection and its token; the "
                 "campaign figures stay with your account and are erased when the account is deleted."),
            ]),
            ("scopes", "Permissions requested from each network", [
                ("When you connect a network, AdPilot asks only for the permissions listed here and uses them only "
                 "for the purposes described above: listing the accounts you may post as, publishing or scheduling "
                 "your posts, reading back their id and link, checking the connection and deleting a post you "
                 "cancel."),
                ("scopes",),
            ]),
            ("recipients", "Recipients and processors", [
                ("These service providers process personal data on our behalf, on our instructions (Article 28 "
                 "GDPR). The AI providers receive the content of your generation requests (for example the brand "
                 "details, texts and images involved) only when you ask for a generation."),
                ("processors",),
                ("Social networks you connect receive the content you publish there and act as separate controllers "
                 "under their own terms. When you use the competitor research, we send search terms (such as brand "
                 "names) to Meta's public Ad Library; the results are public advertising data. We disclose data to "
                 "authorities only where the law requires it."),
            ]),
            ("transfers", "Transfers outside the EU", [
                ("Your account's database and files are hosted by {hosting}. Several providers listed above are "
                 "based in the USA or process data outside the European Economic Area. Such transfers rely on the "
                 "EU–US Data Privacy Framework where the recipient is certified, otherwise on the European "
                 "Commission's Standard Contractual Clauses (Article 46(2)(c) GDPR). You can ask for a copy of the "
                 "safeguards at {email}."),
            ]),
            ("retention", "How long we keep data", [
                ("ul", [
                    "Account data: until the account is deleted.",
                    "Brand content, creatives and media: {media_retention}.",
                    "Social connection tokens: until you disconnect the account or delete your AdPilot account.",
                    "Sign-in session: the session cookie expires after the period shown in the cookie list below.",
                    "Acceptance of the terms and of this policy: kept with your account as proof.",
                    "Billing records: for the periods required by Cyprus tax and accounting law ({to_confirm}).",
                    ("Withdrawal statements, complaints and notices of illegal content: as long as needed to prove "
                     "how they were handled, at most until claims become time-barred ({to_confirm})."),
                    "Server logs: kept by our hosting provider for a short period ({to_confirm}).",
                    ("One-time codes and links (sign-up, password reset, withdrawal confirmation) expire after a short "
                     "time and are then removed."),
                    ("After an account is erased we keep only an audit entry with a one-way hash of the account "
                     "identifier and the date — no personal data."),
                ]),
            ]),
            ("rights", "Your rights", [
                ("You have the right of access, rectification, erasure, restriction of processing and data "
                 "portability, and the right to object to processing based on legitimate interests (Articles 15 to "
                 "21 GDPR). Where processing is based on consent, you can withdraw it at any time with effect for "
                 "the future. Write to {email}; we answer within one month."),
                ("You can also complain to a supervisory authority, in particular in your country of residence or "
                 "in Cyprus: the Commissioner for Personal Data Protection, {authority}."),
            ]),
            ("deletion", "Deleting your data", [
                ("ul", [
                    "In AdPilot, disconnecting a social account removes it and its token at once.",
                    ("From Facebook: remove AdPilot under Settings → Apps and Websites. Facebook then informs us and "
                     "we delete the connection data linked to your Facebook account automatically (data deletion "
                     "callback /meta/data-deletion); you receive a confirmation code and can check the status at "
                     "/meta/data-deletion/status."),
                    ("The account owner can delete the whole account in the studio settings, after confirming with "
                     "the password. Any running subscription is cancelled first, then the account's data, media, "
                     "connections and users are erased."),
                    "By email: write to {email} and we delete your account and everything in it.",
                ]),
            ]),
            ("roles", "Your brand content: controller and processor", [
                ("For personal data contained in the materials and content you upload or create for your brands "
                 "(for example photos of people or customer names in texts), you are the controller and we process "
                 "it on your behalf as processor. We offer a data processing agreement under Article 28 GDPR on "
                 "request at {email}."),
            ]),
            ("cookies", "Cookies and local storage", [
                ("We only use cookies and browser storage that are strictly necessary for the service or that "
                 "remember your own settings — no analytics, advertising or tracking. Details are on the {cookies} "
                 "page:"),
                ("storage",),
            ]),
            ("security", "Security", [
                ("Encryption in transit; secrets such as tokens and API keys encrypted at rest; strict separation of "
                 "each account's data; role-based access; and signed, expiring links for media that social networks "
                 "download."),
            ]),
            ("children", "Children", [
                "AdPilot is not intended for anyone under 18; you must be at least 18 to open an account.",
            ]),
            ("changes", "Changes to this policy", [
                ("We publish changes on this page. We inform account owners by email of material changes before "
                 "they take effect."),
            ]),
        ],
    },
    # ---------------------------------------------------------------- /cookies
    "cookies": {
        "intro": [
            ("We only use storage in your browser that is strictly necessary to provide the service you request or "
             "that remembers your own settings. There are no analytics, advertising or tracking cookies and no "
             "third-party scripts on our pages, so we do not ask for cookie consent (Article 5(3) of Directive "
             "2002/58/EC)."),
        ],
        "sections": [
            ("list", "What we store", [("storage",)]),
            ("stripe", "Payments", [
                ("When you pay, you use Stripe's checkout and customer portal on Stripe's own website. Stripe sets "
                 "its own cookies there for payment processing and fraud prevention, under its own cookie policy."),
            ]),
            ("control", "How to remove them", [
                ("Signing out deletes the session cookie. You can delete all cookies and stored data for this site "
                 "in your browser settings at any time; you will then need to sign in again and your interface "
                 "settings return to their defaults."),
                "More about how we handle personal data: {privacy}.",
            ]),
        ],
        "numbered": False,
    },
    # ---------------------------------------------------------- /accessibility
    "accessibility": {
        "meta": "Prepared on {a11y_date}",
        "sections": [
            ("commitment", "Our goal", [
                ("We want everyone to be able to use AdPilot — the public pages, sign-up, the studio, billing and the "
                 "withdrawal and notice forms. We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.1 "
                 "at level AA, the level referenced by the European standard EN 301 549."),
            ]),
            ("measures", "What we do", [
                ("ul", [
                    "Semantic HTML with headings, landmarks, labelled form fields and a “skip to content” link.",
                    "Interactive elements are built to be reachable with the keyboard and show a visible focus indicator.",
                    "Text and controls are designed for sufficient contrast; animations respect “reduce motion”.",
                    "Pages adapt to small screens down to phone width and to text zoom.",
                    "The language of every page is declared, and the pages are available in five languages.",
                    "Forms work without JavaScript where possible and announce errors in text.",
                ]),
            ]),
            ("limits", "Known limitations", [
                ("ul", [
                    "No independent accessibility audit has been carried out yet; this statement is a self-assessment.",
                    ("Parts of the studio editor (visual layout of creatives) may not be fully usable with a "
                     "keyboard or a screen reader."),
                    ("AI-generated images and videos do not automatically receive text alternatives or captions; "
                     "please add them before you publish."),
                    ("The payment pages and the sign-in pages of social networks are provided by third parties and "
                     "are outside our control."),
                ]),
            ]),
            ("feedback", "Feedback and contact", [
                ("If something is hard to use or you need content in another format, write to {email}. We reply "
                 "and look for a solution, including providing the information in an accessible format."),
            ]),
        ],
        "numbered": False,
    },
}
