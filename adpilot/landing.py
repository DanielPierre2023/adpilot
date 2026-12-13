"""The public landing page (``GET /``) in EN/RO/EL/FR/DE.

``adpilot/api/landing.html`` is a template:

* ``{{key}}`` is replaced by the escaped string ``key`` of :data:`STRINGS` for the
  page language, formatted with :func:`facts` (every number on the page comes from
  code: the plan catalog, credit weights, video bounds, network registry, market
  list, approval-link bounds, slot rules, company facts);
* ``{{=lang}}`` is the page language code (for links to ``?lang=`` pages);
* ``<!--L:name-->`` markers are replaced by blocks built here (pricing from
  :mod:`adpilot.payments.pricing_html`, the network list, the FAQ, the SEO meta tags
  and JSON-LD).

:func:`respond` serves it through :func:`adpilot.public_site.respond` (html lang,
canonical, hreflang, shared footer, per-response CSP nonce). The page has no inline
executable script: behaviour is in ``/static/landing.js`` and
``/static/landing-pricing.js``; the JSON-LD block is data (``application/ld+json``).

Wording rules (UCPD 2005/29, Comparative Advertising Directive 2006/114): factual,
verifiable statements only; no superlatives, no competitor claims, no invented
measurements. Example brands are fictitious (example.com) and labelled as such.
"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path
from typing import Optional

from . import company, public_site, vat_rates
from .payments import pricing_html

LANGS = company.LOCALES
TEMPLATE = Path(__file__).parent / "api" / "landing.html"
OG_IMAGE = "/static/landing/og.png"
OG_LOCALE = {"en": "en_GB", "ro": "ro_RO", "el": "el_GR", "fr": "fr_FR", "de": "de_DE"}
_AND = {"en": "and", "ro": "și", "el": "και", "fr": "et", "de": "und"}

# ----------------------------------------------------------------------------- #
# strings
# ----------------------------------------------------------------------------- #
STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "title": "AdPilot: AI ad studio, from your website to scheduled campaigns",
        "description": ("Paste your website address. AdPilot maps your brand, writes copy in your site's languages, "
                        "makes images and video in four formats and schedules posts on {networks} networks. "
                        "Free plan with {free_credits} credits."),
        "og_title": "AdPilot: from your website to a scheduled campaign",
        "skip": "Skip to content", "nav_label": "Main", "lang_label": "Language",
        "nav_how": "How it works", "nav_features": "Features", "nav_trust": "Security", "nav_pricing": "Pricing",
        "nav_faq": "FAQ", "nav_docs": "Docs", "signin": "Sign in", "start": "Start free",
        "menu": "Menu", "menu_close": "Close menu",
        "hero_h": "Paste your website. Two clicks later, your campaign is scheduled.",
        "hero_sub": ("AdPilot maps your brand, writes the copy in your site's languages, makes the images and video, "
                     "and schedules every post on your connected networks. You can review and edit everything "
                     "before it goes out."),
        "hero_cta2": "See pricing",
        "hero_note": "Free plan: {free_credits} credits, no card needed.",
        "how_h": "How it works",
        "s1_label": "Paste your website address",
        "s1_text": ("AdPilot reads the site: products and sections, colours, logo, tone of voice and the languages "
                    "it is written in."),
        "s1_field": "Your website address",
        "s2_label": "Create campaign",
        "s2_text": ("Copy and images for each product, plus video on paid plans, in four formats. Change any text, "
                    "layer or picture before publishing."),
        "s3_label": "Publish all",
        "s3_text": ("Posts go into the next free slots between {win_start} and {win_end} in your brand's time zone "
                    "(or your browser's), {spacing} hours apart per account and at least {lead} minutes ahead, so you can still "
                    "undo."),
        "s3_undo": "Undo",
        "fig_caption": "Illustrative example. example.com is a fictitious brand.",
        "fmt_feed": "Feed", "fmt_square": "Square", "fmt_story": "Story", "fmt_landscape": "Landscape",
        "feat_h": "What is in the studio",
        "feat_sub": "Everything below is part of the product today. Plan limits are listed under pricing.",
        "f1_h": "Your brand, read from your site",
        "f1_p": ("AdPilot maps each product and section of your website, picks up your colours, logo and tone, "
                 "and writes headlines, body text and captions natively in the languages your site uses. Copy "
                 "costs no credits."),
        "f2_h": "Images and video",
        "f2_p": ("Images in standard, premium or 4K quality. Videos of {min_s} to {max_s} seconds with voice-over, "
                 "music, captions and an end card, edited on a timeline; a re-render only regenerates the shots "
                 "you changed."),
        "f2_k1": "Image: {img_std} / {img_prem} / {img_4k} credits",
        "f2_k2": ("Video per started {block_s} s: motion graphic {w_motion}, draft {w_draft}, standard "
                  "{w_standard}, premium {w_premium}, 4K {w_4k} credits"),
        "f3_h": "An editor with layers, in four formats",
        "f3_p": ("Every creative comes in Feed 4:5, Square 1:1, Story 9:16 and Landscape 1.91:1. Move and edit "
                 "text, button, logo, shape and picture layers, see each network's safe zone, copy a layout to "
                 "every size and go back through the version history."),
        "f4_h": "Publish sheet, calendar and Publish all",
        "f4_p": ("Publish one creative from its Publish sheet, or a whole campaign with Publish all. The content "
                 "calendar shows what is scheduled, and Undo cancels a batch before it goes out. Each post to "
                 "each destination counts as one publish."),
        "f5_h": "{networks} networks",
        "f5_p": ("Organic posts go to the networks below. Paid campaigns run on Meta (Facebook and Instagram) "
                 "only: with a spend cap, a typed confirmation and your password, and every campaign is created "
                 "paused."),
        "partner_note": "after partner approval",
        "f6_h": "Client approvals and white-label",
        "f6_p": ("On {agency_plans}: a workspace per client (up to your brand limit), access per team member, "
                 "approval required per client, review links that last {link_min} hour to {link_max} days and can "
                 "be revoked, comments pinned to a spot or a video moment, version history, a usage export per "
                 "client, and your own branding and review domain."),
        "f7_h": "Intelligence",
        "f7_p": ("A Creative Score from 0 to 100 with one-click fixes, a versioned Brand Memory that learns from "
                 "what you approve, a competitor radar built on the Meta Ad Library, and market expansion to "
                 "{markets} European markets (the EU-27 plus the United Kingdom, Switzerland, Norway and "
                 "Iceland) in {languages} languages with local holiday calendars."),
        "f8_h": "REST API and MCP server",
        "f8_p": ("On {api_plans}: a REST API and an MCP server for AI assistants, with API keys scoped to what "
                 "each integration may do."),
        "f9_h": "Team roles and permissions",
        "f9_p": ("Invite teammates as {invite_roles} (an account has one owner) and grant {perm_count} permissions one by one: "
                 "campaigns, connections, billing, members, API keys, ad spend and clients. Every change is "
                 "recorded in an audit log."),
        "trust_h": "Security and data protection",
        "trust_sub": "What protects your account, and where your data goes.",
        "t1_h": "Security",
        "t1_li1": "Two-factor sign-in with an authenticator app, for every user.",
        "t1_li2": "Passwords hashed with PBKDF2-SHA256 at {pbkdf2} iterations.",
        "t1_li3": "Network access tokens and API keys encrypted with AES-256-GCM.",
        "t1_li4": "A strict Content Security Policy with a new script nonce on every page.",
        "t2_h": "Your data (GDPR)",
        "t2_li1": "Export your whole workspace as a ZIP file, or delete it, from the studio.",
        "t2_li2": "Workspace data is stored by {host_provider} in the EU ({host_location}, {host_region}).",
        "t2_li3": ("To generate copy, images and video, your prompts and brand material are sent to AI providers. "
                   "Some are based outside the EU, for example in the United States, and process the data there."),
        "t2_li4": "No tracking or advertising cookies.",
        "t2_link": "Privacy policy",
        "ai_h": "AI transparency",
        "ai_p": ("Copy, images and video made in AdPilot are generated by AI models. Check them before you publish: "
                 "AI can get facts, prices or details wrong."),
        "ai_li1": ("Creatives with an AI-generated picture carry a machine-readable marker in the file (the IPTC "
                   "digital source type, in XMP metadata)."),
        "ai_li2": ("When you publish, AdPilot sets the network's own AI-content label where its API offers one: "
                   "{ai_label_networks}."),
        "ai_li3": ("Your duty as publisher: under Article 50(4) of the EU AI Act, content that shows realistic people, "
                   "places or events that could be taken as real (a deep fake) must be disclosed as AI-generated "
                   "or manipulated."),
        "pricing_h": "Pricing",
        "pricing_sub": ("Start on Free, upgrade when you need more. Copy is always free; credits pay for images and "
                        "video."),
        "faq_h": "Questions and answers",
        "q_vat": "Do the prices include VAT?",
        "a_vat": ("Prices are shown including the VAT of the country you select ({cy_rate}% for Cyprus when we "
                  "cannot tell). Business customers can switch to prices excluding VAT: with a valid VAT ID from "
                  "another EU country the reverse charge applies. The final amount is calculated at checkout."),
        "q_withdraw": "Can I withdraw from my purchase?",
        "a_withdraw": ("If you buy as a consumer, you can withdraw within 14 days without giving a reason. If you "
                       "asked us to start right away, you pay a proportionate amount for what you used until you "
                       "withdrew, and the rest is refunded. Use the withdrawal link at the bottom of every page."),
        "q_cancel": "How do I cancel?",
        "a_cancel": ("In the studio, open Billing and choose “Cancel subscription”. The plan stays active until the end "
                     "of the period you paid for and is not renewed after that."),
        "q_credits": "What are credits and publishes?",
        "a_credits": ("Credits pay for AI images and video; copy costs nothing. A publish is one post to one "
                      "destination. Plan allowances refill each month and unused ones reset; purchased packs carry "
                      "over. On Free, the {free_credits} credits are one-time and the {free_publishes} publishes "
                      "renew each month. When credits run out, copy and branded graphics still work; AI images and "
                      "video wait for the next period or a credit pack."),
        "q_byo": "Can I use my own AI provider keys?",
        "a_byo": ("Yes, on paid plans, for OpenAI or Gemini (pictures), ElevenLabs (voice-over) and fal.ai "
                  "(video). Generations with your own keys draw from a separate monthly allowance "
                  "instead of your credits ({byo_list} credits per month); publishing still counts against your "
                  "publishes. On Free, saved keys are not used."),
        "q_export": "Can I take my data with me?",
        "a_export": ("Yes. In the studio you can export your whole workspace (brands, creatives and media) as a ZIP "
                     "file at any time, and delete the workspace for good."),
        "q_lang": "Which languages does AdPilot support?",
        "a_lang": ("The studio and this site are available in English, Romanian, Greek, French and German. Ad copy "
                   "is written in the languages of your website, and market expansion covers {languages} "
                   "languages."),
        "q_free": "Do I need a card for the Free plan?",
        "a_free": ("No. Free includes {free_credits} one-time credits, {free_publishes} publishes per month, one "
                   "brand and one seat. It has no video and no own keys, and images carry a watermark."),
        "close_h": "Try it on your own website.",
        "close_p": "Free plan, no card. Upgrade only when you need more.",
        "examples_h": "Examples",
        "examples_p": "Feed ads as AdPilot lays them out, for three different kinds of business.",
        "examples_label": "Illustrative examples with fictitious brands",
        "sponsored": "Sponsored",
        "ex1_name": "Northwind Sailing", "ex1_text": "A day on the water: swim off the boat, lunch in a quiet bay.",
        "ex1_head": "Day sailing trips", "ex1_cta": "Book now", "ex1_alt": "Sailing yacht along a rocky coast",
        "ex2_name": "Seaview Homes", "ex2_text": "Seafront villas with glass walls, a private pool and the sea beyond.",
        "ex2_head": "Seafront villas", "ex2_cta": "View listings",
        "ex2_alt": "Estate agent showing a couple a villa with a sea view",
        "ex3_name": "Ledger & Co", "ex3_text": "Company formation, tax and compliance, handled end to end.",
        "ex3_head": "Corporate advisory", "ex3_cta": "Contact us",
        "ex3_alt": "Advisers meeting around a boardroom table",
        "cookie_text": ("AdPilot uses only essential cookies and local storage: your sign-in session, a one-hour "
                        "record of your consent at sign-up, and your language, last brand and onboarding status in "
                        "the studio, plus whether you have closed this notice. No tracking."),
        "cookie_label": "Cookie notice", "cookie_more": "Details", "cookie_ok": "OK",
    },
    "ro": {
        "title": "AdPilot: studio de reclame cu AI, de la site-ul dumneavoastră la campanii programate",
        "description": ("Introduceți adresa site-ului. AdPilot vă analizează brandul, scrie texte în limbile "
                        "site-ului, creează imagini și video în patru formate și programează postări pe {networks} "
                        "rețele. Plan gratuit cu {free_credits} credite."),
        "og_title": "AdPilot: de la site-ul dumneavoastră la o campanie programată",
        "skip": "Salt la conținut", "nav_label": "Principal", "lang_label": "Limbă",
        "nav_how": "Cum funcționează", "nav_features": "Funcții", "nav_trust": "Securitate", "nav_pricing": "Prețuri",
        "nav_faq": "Întrebări", "nav_docs": "Documentație", "signin": "Autentificare", "start": "Începeți gratuit",
        "menu": "Meniu", "menu_close": "Închideți meniul",
        "hero_h": "Introduceți site-ul. După două clicuri, campania este programată.",
        "hero_sub": ("AdPilot vă analizează brandul, scrie textele în limbile site-ului, creează imaginile și "
                     "video-urile și programează fiecare postare pe rețelele conectate. Puteți verifica și "
                     "modifica totul înainte de publicare."),
        "hero_cta2": "Vedeți prețurile",
        "hero_note": "Plan gratuit: {free_credits} credite, fără card.",
        "how_h": "Cum funcționează",
        "s1_label": "Introduceți adresa site-ului",
        "s1_text": ("AdPilot citește site-ul: produsele și secțiunile, culorile, logoul, tonul și limbile în care "
                    "este scris."),
        "s1_field": "Adresa site-ului dumneavoastră",
        "s2_label": "Creează campania",
        "s2_text": ("Texte și imagini pentru fiecare produs, plus video pe planurile plătite, în patru formate. "
                    "Puteți schimba orice text, strat sau imagine înainte de publicare."),
        "s3_label": "Publică tot",
        "s3_text": ("Postările intră în următoarele intervale libere, între {win_start} și {win_end}, în fusul orar "
                    "al mărcii (sau al browserului), la {spacing} ore distanță pe fiecare cont și cu cel puțin {lead} minute "
                    "înainte, ca să puteți anula."),
        "s3_undo": "Anulează",
        "fig_caption": "Exemplu ilustrativ. example.com este un brand fictiv.",
        "fmt_feed": "Feed", "fmt_square": "Pătrat", "fmt_story": "Story", "fmt_landscape": "Peisaj",
        "feat_h": "Ce găsiți în studio",
        "feat_sub": "Tot ce urmează face parte din produs astăzi. Limitele fiecărui plan sunt la prețuri.",
        "f1_h": "Brandul dumneavoastră, citit de pe site",
        "f1_p": ("AdPilot analizează fiecare produs și secțiune a site-ului, preia culorile, logoul și tonul și "
                 "scrie titluri, texte și descrieri direct în limbile folosite pe site. Textele nu consumă "
                 "credite."),
        "f2_h": "Imagini și video",
        "f2_p": ("Imagini în calitate standard, premium sau 4K. Video-uri de {min_s} până la {max_s} de secunde, cu "
                 "voce, muzică, subtitrări și cadru final, editate pe o cronologie; la o nouă randare se "
                 "regenerează doar cadrele modificate."),
        "f2_k1": "Imagine: {img_std} / {img_prem} / {img_4k} credite",
        "f2_k2": ("Video pe fiecare bloc de {block_s} s început: grafică animată {w_motion}, schiță {w_draft}, "
                  "standard {w_standard}, premium {w_premium}, 4K {w_4k} credite"),
        "f3_h": "Un editor cu straturi, în patru formate",
        "f3_p": ("Fiecare material vine în Feed 4:5, Pătrat 1:1, Story 9:16 și Peisaj 1.91:1. Mutați și editați "
                 "straturile de text, buton, logo, formă și imagine, vedeți zona sigură a fiecărei rețele, "
                 "copiați un aranjament pe toate dimensiunile și reveniți la versiuni anterioare."),
        "f4_h": "Fereastra de publicare, calendarul și „Publică tot”",
        "f4_p": ("Publicați un material din fereastra lui de publicare sau o campanie întreagă cu „Publică tot”. "
                 "Calendarul de conținut arată ce este programat, iar „Anulează” oprește un lot înainte să plece. "
                 "Fiecare postare pe fiecare destinație contează ca o publicare."),
        "f5_h": "{networks} rețele",
        "f5_p": ("Postările organice ajung pe rețelele de mai jos. Campaniile plătite rulează doar pe Meta "
                 "(Facebook și Instagram): cu limită de cheltuieli, confirmare scrisă și parola dumneavoastră, iar "
                 "fiecare campanie este creată pe pauză."),
        "partner_note": "după aprobarea partenerului",
        "f6_h": "Aprobări de la clienți și white-label",
        "f6_p": ("Pe {agency_plans}: câte un spațiu de lucru pentru fiecare client (până la limita de branduri), "
                 "acces pe membru al echipei, aprobare obligatorie per client, linkuri de revizuire valabile între "
                 "{link_min} oră și {link_max} de zile, care pot fi revocate, comentarii fixate pe un punct sau pe "
                 "un moment din video, istoric de versiuni, export de consum per client și propriul branding și "
                 "domeniu de revizuire."),
        "f7_h": "Inteligență",
        "f7_p": ("Un Creative Score de la 0 la 100 cu remedieri dintr-un clic, o Brand Memory cu versiuni care "
                 "învață din ce aprobați, un radar al concurenței bazat pe Meta Ad Library și extinderea pe "
                 "{markets} de piețe europene (UE-27 plus Regatul Unit, Elveția, Norvegia și Islanda), în "
                 "{languages} de limbi, cu calendarele sărbătorilor locale."),
        "f8_h": "API REST și server MCP",
        "f8_p": ("Pe {api_plans}: un API REST și un server MCP pentru asistenți AI, cu chei API limitate la ce "
                 "are voie să facă fiecare integrare."),
        "f9_h": "Roluri și permisiuni în echipă",
        "f9_p": ("Invitați colegi ca {invite_roles} (un cont are un singur proprietar) și acordați {perm_count} permisiuni una câte "
                 "una: campanii, conexiuni, facturare, membri, chei API, buget publicitar și clienți. Fiecare "
                 "modificare este înregistrată într-un jurnal de audit."),
        "trust_h": "Securitate și protecția datelor",
        "trust_sub": "Ce vă protejează contul și unde ajung datele.",
        "t1_h": "Securitate",
        "t1_li1": "Autentificare în doi pași cu o aplicație de autentificare, pentru fiecare utilizator.",
        "t1_li2": "Parole stocate cu PBKDF2-SHA256, la {pbkdf2} de iterații.",
        "t1_li3": "Tokenurile de acces la rețele și cheile API sunt criptate cu AES-256-GCM.",
        "t1_li4": "O politică strictă de securitate a conținutului (CSP), cu un nonce nou la fiecare pagină.",
        "t2_h": "Datele dumneavoastră (GDPR)",
        "t2_li1": "Exportați întregul spațiu de lucru ca fișier ZIP sau ștergeți-l, direct din studio.",
        "t2_li2": "Datele spațiului de lucru sunt stocate de {host_provider} în UE ({host_location}, {host_region}).",
        "t2_li3": ("Pentru a genera texte, imagini și video, solicitările și materialele brandului sunt trimise "
                   "furnizorilor de AI. Unii au sediul în afara UE, de exemplu în Statele Unite, și prelucrează "
                   "datele acolo."),
        "t2_li4": "Fără cookie-uri de urmărire sau de publicitate.",
        "t2_link": "Politica de confidențialitate",
        "ai_h": "Transparență privind AI",
        "ai_p": ("Textele, imaginile și video-urile create în AdPilot sunt generate de modele AI. Verificați-le "
                 "înainte de publicare: AI poate greși fapte, prețuri sau detalii."),
        "ai_li1": ("Materialele cu o imagine generată de AI poartă în fișier un marcaj care poate fi citit automat "
                   "(tipul sursei digitale IPTC, în metadatele XMP)."),
        "ai_li2": ("La publicare, AdPilot activează eticheta de conținut AI a rețelei acolo unde API-ul ei o oferă: "
                   "{ai_label_networks}."),
        "ai_li3": ("Obligația dumneavoastră ca editor: conform articolului 50 alineatul (4) din Regulamentul UE "
                   "privind inteligența artificială, conținutul care arată persoane, locuri sau evenimente "
                   "realiste ce pot fi luate drept reale (deepfake) trebuie declarat ca generat sau manipulat de "
                   "AI."),
        "pricing_h": "Prețuri",
        "pricing_sub": ("Începeți cu planul Gratuit și treceți la unul superior când aveți nevoie. Textele sunt "
                        "mereu gratuite; creditele plătesc imaginile și video-urile."),
        "faq_h": "Întrebări și răspunsuri",
        "q_vat": "Prețurile includ TVA?",
        "a_vat": ("Prețurile sunt afișate cu TVA-ul țării selectate ({cy_rate}% pentru Cipru, când nu o putem "
                  "determina). Clienții persoane juridice pot afișa prețurile fără TVA: cu un cod de TVA valabil "
                  "dintr-o altă țară a UE se aplică taxarea inversă. Suma finală se calculează la plată."),
        "q_withdraw": "Mă pot retrage din cumpărare?",
        "a_withdraw": ("Dacă cumpărați în calitate de consumator, vă puteți retrage în 14 zile fără a indica un "
                       "motiv. Dacă ați cerut să începem imediat, plătiți o sumă proporțională cu ce ați folosit "
                       "până la retragere, iar restul vă este rambursat. Folosiți linkul de retragere din partea de "
                       "jos a fiecărei pagini."),
        "q_cancel": "Cum anulez abonamentul?",
        "a_cancel": ("În studio, deschideți Facturare și alegeți „Anulează abonamentul”. Planul rămâne activ până "
                     "la sfârșitul perioadei plătite și nu se mai reînnoiește."),
        "q_credits": "Ce sunt creditele și publicările?",
        "a_credits": ("Creditele plătesc imaginile și video-urile AI; textele nu costă nimic. O publicare înseamnă "
                      "o postare pe o destinație. Alocările planului se reînnoiesc lunar, iar cele nefolosite se "
                      "resetează; pachetele cumpărate se reportează. Pe planul Gratuit, cele {free_credits} credite "
                      "se acordă o singură dată, iar cele {free_publishes} publicări se reînnoiesc lunar. Când "
                      "creditele se termină, textele și graficele de brand funcționează în continuare; imaginile și "
                      "video-urile AI așteaptă perioada următoare sau un pachet de credite."),
        "q_byo": "Pot folosi propriile chei de la furnizorii de AI?",
        "a_byo": ("Da, pe planurile plătite, pentru OpenAI sau Gemini (imagini), ElevenLabs (voce) și fal.ai "
                  "(video). Generările cu cheile proprii folosesc o alocare lunară separată, nu "
                  "creditele ({byo_list} credite pe lună); publicările se contorizează în continuare. Pe planul "
                  "Gratuit, cheile salvate nu sunt folosite."),
        "q_export": "Îmi pot lua datele cu mine?",
        "a_export": ("Da. Din studio puteți exporta oricând întregul spațiu de lucru (branduri, materiale și "
                     "fișiere media) ca fișier ZIP și îl puteți șterge definitiv."),
        "q_lang": "Ce limbi acceptă AdPilot?",
        "a_lang": ("Studioul și acest site sunt disponibile în engleză, română, greacă, franceză și germană. "
                   "Textele publicitare sunt scrise în limbile site-ului dumneavoastră, iar extinderea pe piețe "
                   "acoperă {languages} de limbi."),
        "q_free": "Am nevoie de card pentru planul Gratuit?",
        "a_free": ("Nu. Planul Gratuit include {free_credits} credite acordate o singură dată, {free_publishes} "
                   "publicări pe lună, un brand și un loc. Nu include video sau chei proprii, iar imaginile au "
                   "filigran."),
        "close_h": "Încercați-l pe propriul site.",
        "close_p": "Plan gratuit, fără card. Treceți la un plan superior doar când aveți nevoie.",
        "examples_h": "Exemple",
        "examples_p": "Reclame în feed așa cum le aranjează AdPilot, pentru trei tipuri diferite de afaceri.",
        "examples_label": "Exemple ilustrative cu branduri fictive",
        "sponsored": "Sponsorizat",
        "ex1_name": "Northwind Sailing", "ex1_text": "O zi pe apă: înot de pe barcă, prânz într-un golf liniștit.",
        "ex1_head": "Excursii cu velierul", "ex1_cta": "Rezervați", "ex1_alt": "Velier de-a lungul unei coaste stâncoase",
        "ex2_name": "Seaview Homes", "ex2_text": "Vile la malul mării, cu pereți de sticlă, piscină privată și marea în față.",
        "ex2_head": "Vile la malul mării", "ex2_cta": "Vedeți ofertele",
        "ex2_alt": "Agentă imobiliară care le arată unui cuplu o vilă cu vedere la mare",
        "ex3_name": "Ledger & Co", "ex3_text": "Înființare de firme, taxe și conformitate, de la cap la coadă.",
        "ex3_head": "Consultanță pentru companii", "ex3_cta": "Contactați-ne",
        "ex3_alt": "Consultanți în ședință în jurul unei mese de consiliu",
        "cookie_text": ("AdPilot folosește doar cookie-uri esențiale și stocare locală: sesiunea de autentificare, "
                        "o evidență de o oră a consimțământului la înregistrare, precum și limba, ultimul brand și "
                        "stadiul de inițiere din studio și faptul că ați închis această notificare. Fără urmărire."),
        "cookie_label": "Notificare privind cookie-urile", "cookie_more": "Detalii", "cookie_ok": "Am înțeles",
    },
    "el": {
        "title": "AdPilot: στούντιο διαφημίσεων με AI, από τον ιστότοπό σας σε προγραμματισμένες καμπάνιες",
        "description": ("Επικολλήστε τη διεύθυνση του ιστότοπού σας. Το AdPilot αναλύει τη μάρκα σας, γράφει "
                        "κείμενα στις γλώσσες του ιστότοπου, δημιουργεί εικόνες και βίντεο σε τέσσερις μορφές και "
                        "προγραμματίζει αναρτήσεις σε {networks} δίκτυα. Δωρεάν πρόγραμμα με {free_credits} "
                        "μονάδες."),
        "og_title": "AdPilot: από τον ιστότοπό σας σε προγραμματισμένη καμπάνια",
        "skip": "Μετάβαση στο περιεχόμενο", "nav_label": "Κύρια", "lang_label": "Γλώσσα",
        "nav_how": "Πώς λειτουργεί", "nav_features": "Λειτουργίες", "nav_trust": "Ασφάλεια", "nav_pricing": "Τιμές",
        "nav_faq": "Ερωτήσεις", "nav_docs": "Τεκμηρίωση", "signin": "Σύνδεση", "start": "Ξεκινήστε δωρεάν",
        "menu": "Μενού", "menu_close": "Κλείσιμο μενού",
        "hero_h": "Επικολλήστε τον ιστότοπό σας. Δύο κλικ αργότερα, η καμπάνια σας είναι προγραμματισμένη.",
        "hero_sub": ("Το AdPilot αναλύει τη μάρκα σας, γράφει τα κείμενα στις γλώσσες του ιστότοπού σας, "
                     "δημιουργεί εικόνες και βίντεο και προγραμματίζει κάθε ανάρτηση στα συνδεδεμένα σας δίκτυα. "
                     "Μπορείτε να ελέγξετε και να αλλάξετε τα πάντα πριν από τη δημοσίευση."),
        "hero_cta2": "Δείτε τις τιμές",
        "hero_note": "Δωρεάν πρόγραμμα: {free_credits} μονάδες, χωρίς κάρτα.",
        "how_h": "Πώς λειτουργεί",
        "s1_label": "Επικολλήστε τη διεύθυνση του ιστότοπού σας",
        "s1_text": ("Το AdPilot διαβάζει τον ιστότοπο: προϊόντα και ενότητες, χρώματα, λογότυπο, ύφος και τις "
                    "γλώσσες στις οποίες είναι γραμμένος."),
        "s1_field": "Η διεύθυνση του ιστότοπού σας",
        "s2_label": "Δημιουργία καμπάνιας",
        "s2_text": ("Κείμενα και εικόνες για κάθε προϊόν, και βίντεο στα προγράμματα επί πληρωμή, σε τέσσερις "
                    "μορφές. Αλλάξτε οποιοδήποτε κείμενο, επίπεδο ή εικόνα πριν από τη δημοσίευση."),
        "s3_label": "Δημοσίευση όλων",
        "s3_text": ("Οι αναρτήσεις μπαίνουν στις επόμενες ελεύθερες θέσεις μεταξύ {win_start} και {win_end} στη "
                    "ζώνη ώρας της μάρκας σας (ή του προγράμματος περιήγησης), με απόσταση {spacing} ωρών ανά λογαριασμό και τουλάχιστον {lead} "
                    "λεπτά νωρίτερα, ώστε να μπορείτε να τις αναιρέσετε."),
        "s3_undo": "Αναίρεση",
        "fig_caption": "Ενδεικτικό παράδειγμα. Το example.com είναι φανταστική μάρκα.",
        "fmt_feed": "Ροή", "fmt_square": "Τετράγωνο", "fmt_story": "Story", "fmt_landscape": "Οριζόντιο",
        "feat_h": "Τι περιλαμβάνει το studio",
        "feat_sub": ("Όλα όσα ακολουθούν είναι ήδη μέρος του προϊόντος. Τα όρια κάθε προγράμματος αναφέρονται "
                     "στις τιμές."),
        "f1_h": "Η μάρκα σας, από τον ιστότοπό σας",
        "f1_p": ("Το AdPilot αναλύει κάθε προϊόν και ενότητα του ιστότοπού σας, κρατά τα χρώματα, το λογότυπο και "
                 "το ύφος σας και γράφει τίτλους, κείμενα και λεζάντες απευθείας στις γλώσσες του ιστότοπου. Τα "
                 "κείμενα δεν καταναλώνουν μονάδες."),
        "f2_h": "Εικόνες και βίντεο",
        "f2_p": ("Εικόνες σε τυπική, premium ή 4K ποιότητα. Βίντεο από {min_s} έως {max_s} δευτερόλεπτα με "
                 "αφήγηση, μουσική, υπότιτλους και τελική κάρτα, με επεξεργασία σε χρονολόγιο· σε νέα απόδοση "
                 "δημιουργούνται ξανά μόνο τα πλάνα που αλλάξατε."),
        "f2_k1": "Εικόνα: {img_std} / {img_prem} / {img_4k} μονάδες",
        "f2_k2": ("Βίντεο ανά μπλοκ {block_s} δ. που ξεκινά: κινούμενα γραφικά {w_motion}, πρόχειρο {w_draft}, "
                  "τυπικό {w_standard}, premium {w_premium}, 4K {w_4k} μονάδες"),
        "f3_h": "Επεξεργαστής με επίπεδα, σε τέσσερις μορφές",
        "f3_p": ("Κάθε δημιουργικό έρχεται σε Ροή 4:5, Τετράγωνο 1:1, Story 9:16 και Οριζόντιο 1.91:1. "
                 "Μετακινήστε και επεξεργαστείτε επίπεδα κειμένου, κουμπιού, λογοτύπου, σχήματος και εικόνας, "
                 "δείτε την ασφαλή ζώνη κάθε δικτύου, αντιγράψτε μια διάταξη σε όλα τα μεγέθη και επιστρέψτε σε "
                 "προηγούμενες εκδόσεις."),
        "f4_h": "Φύλλο δημοσίευσης, ημερολόγιο και «Δημοσίευση όλων»",
        "f4_p": ("Δημοσιεύστε ένα δημιουργικό από το φύλλο δημοσίευσής του ή ολόκληρη την καμπάνια με τη «Δημοσίευση "
                 "όλων». Το ημερολόγιο περιεχομένου δείχνει τι έχει προγραμματιστεί και η «Αναίρεση» ακυρώνει μια "
                 "παρτίδα πριν φύγει. Κάθε ανάρτηση σε κάθε προορισμό μετρά ως μία δημοσίευση."),
        "f5_h": "{networks} δίκτυα",
        "f5_p": ("Οι οργανικές αναρτήσεις πηγαίνουν στα παρακάτω δίκτυα. Οι πληρωμένες καμπάνιες τρέχουν μόνο στη "
                 "Meta (Facebook και Instagram): με όριο δαπάνης, γραπτή επιβεβαίωση και τον κωδικό σας, και κάθε "
                 "καμπάνια δημιουργείται σε παύση."),
        "partner_note": "μετά την έγκριση του δικτύου",
        "f6_h": "Εγκρίσεις πελατών και white-label",
        "f6_p": ("Στα {agency_plans}: χώρος εργασίας ανά πελάτη (έως το όριο μαρκών σας), πρόσβαση ανά μέλος της "
                 "ομάδας, υποχρεωτική έγκριση ανά πελάτη, σύνδεσμοι ελέγχου που ισχύουν από {link_min} ώρα έως "
                 "{link_max} ημέρες και ανακαλούνται, σχόλια καρφιτσωμένα σε σημείο ή σε στιγμή του βίντεο, "
                 "ιστορικό εκδόσεων, εξαγωγή χρήσης ανά πελάτη και δική σας επωνυμία και τομέας ελέγχου."),
        "f7_h": "Ευφυΐα",
        "f7_p": ("Creative Score από 0 έως 100 με διορθώσεις με ένα κλικ, Brand Memory με εκδόσεις που μαθαίνει "
                 "από όσα εγκρίνετε, ραντάρ ανταγωνιστών βασισμένο στη Meta Ad Library και επέκταση σε {markets} "
                 "ευρωπαϊκές αγορές (ΕΕ-27 και Ηνωμένο Βασίλειο, Ελβετία, Νορβηγία, Ισλανδία) σε {languages} "
                 "γλώσσες, με τοπικά ημερολόγια αργιών."),
        "f8_h": "REST API και διακομιστής MCP",
        "f8_p": ("Στα {api_plans}: REST API και διακομιστής MCP για βοηθούς AI, με κλειδιά API περιορισμένα σε όσα "
                 "επιτρέπεται να κάνει κάθε ενσωμάτωση."),
        "f9_h": "Ρόλοι και δικαιώματα ομάδας",
        "f9_p": ("Προσκαλέστε συνεργάτες ως {invite_roles} (κάθε λογαριασμός έχει έναν μόνο κάτοχο) και δώστε {perm_count} δικαιώματα ένα προς ένα: "
                 "καμπάνιες, συνδέσεις, χρέωση, μέλη, κλειδιά API, διαφημιστική δαπάνη και πελάτες. Κάθε αλλαγή "
                 "καταγράφεται σε αρχείο ελέγχου."),
        "trust_h": "Ασφάλεια και προστασία δεδομένων",
        "trust_sub": "Τι προστατεύει τον λογαριασμό σας και πού πηγαίνουν τα δεδομένα σας.",
        "t1_h": "Ασφάλεια",
        "t1_li1": "Σύνδεση δύο παραγόντων με εφαρμογή ελέγχου ταυτότητας, για κάθε χρήστη.",
        "t1_li2": "Κωδικοί πρόσβασης κατακερματισμένοι με PBKDF2-SHA256 σε {pbkdf2} επαναλήψεις.",
        "t1_li3": "Τα διακριτικά πρόσβασης στα δίκτυα και τα κλειδιά API κρυπτογραφούνται με AES-256-GCM.",
        "t1_li4": "Αυστηρή πολιτική ασφάλειας περιεχομένου (CSP) με νέο nonce σε κάθε σελίδα.",
        "t2_h": "Τα δεδομένα σας (GDPR)",
        "t2_li1": "Εξαγάγετε ολόκληρο τον χώρο εργασίας σας ως αρχείο ZIP ή διαγράψτε τον, μέσα από το studio.",
        "t2_li2": ("Τα δεδομένα του χώρου εργασίας αποθηκεύονται από την {host_provider} στην ΕΕ ({host_location}, "
                   "{host_region})."),
        "t2_li3": ("Για τη δημιουργία κειμένων, εικόνων και βίντεο, οι οδηγίες σας και το υλικό της μάρκας "
                   "αποστέλλονται σε παρόχους AI. Ορισμένοι είναι εγκατεστημένοι εκτός ΕΕ, για παράδειγμα στις "
                   "Ηνωμένες Πολιτείες, και επεξεργάζονται τα δεδομένα εκεί."),
        "t2_li4": "Χωρίς cookies παρακολούθησης ή διαφήμισης.",
        "t2_link": "Πολιτική απορρήτου",
        "ai_h": "Διαφάνεια για την AI",
        "ai_p": ("Τα κείμενα, οι εικόνες και τα βίντεο του AdPilot δημιουργούνται από μοντέλα AI. Ελέγξτε τα πριν "
                 "τα δημοσιεύσετε: η AI μπορεί να κάνει λάθη σε στοιχεία, τιμές ή λεπτομέρειες."),
        "ai_li1": ("Τα δημιουργικά με εικόνα που δημιουργήθηκε από AI φέρουν στο αρχείο σήμανση αναγνώσιμη από "
                   "μηχανή (τον τύπο ψηφιακής πηγής IPTC, σε μεταδεδομένα XMP)."),
        "ai_li2": ("Κατά τη δημοσίευση, το AdPilot ενεργοποιεί την ετικέτα περιεχομένου AI του δικτύου, όπου το "
                   "API του την προσφέρει: {ai_label_networks}."),
        "ai_li3": ("Η δική σας υποχρέωση ως εκδότη: σύμφωνα με το άρθρο 50 παράγραφος 4 του Κανονισμού της ΕΕ για "
                   "την τεχνητή νοημοσύνη, περιεχόμενο που δείχνει ρεαλιστικά πρόσωπα, τόπους ή γεγονότα που "
                   "μπορούν να εκληφθούν ως πραγματικά (deepfake) πρέπει να δηλώνεται ως δημιουργημένο ή "
                   "αλλοιωμένο από AI."),
        "pricing_h": "Τιμές",
        "pricing_sub": ("Ξεκινήστε με το Δωρεάν και αναβαθμίστε όταν χρειαστείτε περισσότερα. Τα κείμενα είναι "
                        "πάντα δωρεάν· οι μονάδες πληρώνουν εικόνες και βίντεο."),
        "faq_h": "Ερωτήσεις και απαντήσεις",
        "q_vat": "Οι τιμές περιλαμβάνουν ΦΠΑ;",
        "a_vat": ("Οι τιμές εμφανίζονται με τον ΦΠΑ της χώρας που επιλέγετε ({cy_rate}% για την Κύπρο, όταν δεν "
                  "μπορούμε να την προσδιορίσουμε). Οι επαγγελματίες πελάτες μπορούν να δουν τις τιμές χωρίς ΦΠΑ: "
                  "με έγκυρο αριθμό ΦΠΑ άλλης χώρας της ΕΕ ισχύει η αντίστροφη επιβάρυνση. Το τελικό ποσό "
                  "υπολογίζεται κατά την πληρωμή."),
        "q_withdraw": "Μπορώ να υπαναχωρήσω από την αγορά μου;",
        "a_withdraw": ("Αν αγοράζετε ως καταναλωτής, μπορείτε να υπαναχωρήσετε εντός 14 ημερών χωρίς αιτιολογία. "
                       "Αν ζητήσατε να ξεκινήσουμε αμέσως, πληρώνετε ένα αναλογικό ποσό για όσα χρησιμοποιήσατε "
                       "μέχρι την υπαναχώρηση και το υπόλοιπο σας επιστρέφεται. Χρησιμοποιήστε τον σύνδεσμο "
                       "υπαναχώρησης στο κάτω μέρος κάθε σελίδας."),
        "q_cancel": "Πώς ακυρώνω τη συνδρομή;",
        "a_cancel": ("Στο studio, ανοίξτε τη Χρέωση και επιλέξτε «Ακύρωση συνδρομής». Το πρόγραμμα παραμένει ενεργό "
                     "έως το τέλος της περιόδου που πληρώσατε και δεν ανανεώνεται μετά."),
        "q_credits": "Τι είναι οι μονάδες και οι δημοσιεύσεις;",
        "a_credits": ("Οι μονάδες πληρώνουν εικόνες και βίντεο AI· τα κείμενα δεν κοστίζουν τίποτα. Μία δημοσίευση "
                      "είναι μία ανάρτηση σε έναν προορισμό. Τα όρια του προγράμματος ανανεώνονται κάθε μήνα και τα "
                      "αχρησιμοποίητα μηδενίζονται· τα πακέτα που αγοράζετε μεταφέρονται. Στο Δωρεάν, οι "
                      "{free_credits} μονάδες δίνονται εφάπαξ και οι {free_publishes} δημοσιεύσεις ανανεώνονται κάθε "
                      "μήνα. Όταν τελειώσουν οι μονάδες, τα κείμενα και τα γραφικά της μάρκας συνεχίζουν να "
                      "λειτουργούν· οι εικόνες και τα βίντεο AI περιμένουν την επόμενη περίοδο ή ένα πακέτο "
                      "μονάδων."),
        "q_byo": "Μπορώ να χρησιμοποιήσω δικά μου κλειδιά παρόχων AI;",
        "a_byo": ("Ναι, στα προγράμματα επί πληρωμή, για OpenAI ή Gemini (εικόνες), ElevenLabs (εκφώνηση) και "
                  "fal.ai (βίντεο). Οι δημιουργίες με δικά σας κλειδιά χρησιμοποιούν ξεχωριστό "
                  "μηνιαίο όριο αντί για τις μονάδες σας ({byo_list} μονάδες ανά μήνα)· οι δημοσιεύσεις "
                  "εξακολουθούν να μετρούν. Στο Δωρεάν, τα αποθηκευμένα κλειδιά δεν χρησιμοποιούνται."),
        "q_export": "Μπορώ να πάρω τα δεδομένα μου μαζί μου;",
        "a_export": ("Ναι. Από το studio μπορείτε οποτεδήποτε να εξαγάγετε ολόκληρο τον χώρο εργασίας σας (μάρκες, "
                     "δημιουργικά και πολυμέσα) ως αρχείο ZIP και να τον διαγράψετε οριστικά."),
        "q_lang": "Ποιες γλώσσες υποστηρίζει το AdPilot;",
        "a_lang": ("Το studio και αυτός ο ιστότοπος είναι διαθέσιμα στα αγγλικά, ρουμανικά, ελληνικά, γαλλικά και "
                   "γερμανικά. Τα διαφημιστικά κείμενα γράφονται στις γλώσσες του ιστότοπού σας και η επέκταση σε "
                   "αγορές καλύπτει {languages} γλώσσες."),
        "q_free": "Χρειάζομαι κάρτα για το Δωρεάν πρόγραμμα;",
        "a_free": ("Όχι. Το Δωρεάν περιλαμβάνει {free_credits} εφάπαξ μονάδες, {free_publishes} δημοσιεύσεις τον "
                   "μήνα, μία μάρκα και μία θέση. Δεν έχει βίντεο ούτε δικά σας κλειδιά, και οι εικόνες φέρουν "
                   "υδατογράφημα."),
        "close_h": "Δοκιμάστε το στον δικό σας ιστότοπο.",
        "close_p": "Δωρεάν πρόγραμμα, χωρίς κάρτα. Αναβαθμίστε μόνο όταν το χρειαστείτε.",
        "examples_h": "Παραδείγματα",
        "examples_p": "Διαφημίσεις ροής όπως τις στήνει το AdPilot, για τρία διαφορετικά είδη επιχειρήσεων.",
        "examples_label": "Ενδεικτικά παραδείγματα με φανταστικές μάρκες",
        "sponsored": "Χορηγούμενη",
        "ex1_name": "Northwind Sailing", "ex1_text": "Μια μέρα στη θάλασσα: βουτιές από το σκάφος, γεύμα σε ήσυχο κόλπο.",
        "ex1_head": "Ημερήσιες εκδρομές με ιστιοφόρο", "ex1_cta": "Κράτηση",
        "ex1_alt": "Ιστιοφόρο κατά μήκος βραχώδους ακτής",
        "ex2_name": "Seaview Homes", "ex2_text": "Βίλες δίπλα στη θάλασσα, με γυάλινους τοίχους και ιδιωτική πισίνα.",
        "ex2_head": "Βίλες δίπλα στη θάλασσα", "ex2_cta": "Δείτε τα ακίνητα",
        "ex2_alt": "Μεσίτρια δείχνει σε ζευγάρι βίλα με θέα στη θάλασσα",
        "ex3_name": "Ledger & Co", "ex3_text": "Σύσταση εταιρειών, φορολογία και συμμόρφωση, από την αρχή ως το τέλος.",
        "ex3_head": "Εταιρικές συμβουλές", "ex3_cta": "Επικοινωνία",
        "ex3_alt": "Σύμβουλοι σε σύσκεψη γύρω από τραπέζι συνεδριάσεων",
        "cookie_text": ("Το AdPilot χρησιμοποιεί μόνο απαραίτητα cookies και τοπική αποθήκευση: τη συνεδρία "
                        "σύνδεσης, μια καταγραφή μίας ώρας της συγκατάθεσής σας κατά την εγγραφή, καθώς και τη "
                        "γλώσσα, την τελευταία μάρκα και την πρόοδο της εισαγωγής στο studio, και αν έχετε κλείσει αυτή την ενημέρωση. Χωρίς παρακολούθηση."),
        "cookie_label": "Ενημέρωση για τα cookies", "cookie_more": "Λεπτομέρειες", "cookie_ok": "Εντάξει",
    },
    "fr": {
        "title": "AdPilot : studio publicitaire IA, de votre site web à des campagnes programmées",
        "description": ("Collez l'adresse de votre site. AdPilot analyse votre marque, rédige les textes dans les "
                        "langues du site, crée images et vidéos en quatre formats et programme les publications "
                        "sur {networks} réseaux. Offre gratuite avec {free_credits} crédits."),
        "og_title": "AdPilot : de votre site web à une campagne programmée",
        "skip": "Aller au contenu", "nav_label": "Principal", "lang_label": "Langue",
        "nav_how": "Fonctionnement", "nav_features": "Fonctions", "nav_trust": "Sécurité", "nav_pricing": "Tarifs",
        "nav_faq": "Questions", "nav_docs": "Documentation", "signin": "Connexion",
        "start": "Commencer gratuitement", "menu": "Menu", "menu_close": "Fermer le menu",
        "hero_h": "Collez votre site. Deux clics plus tard, votre campagne est programmée.",
        "hero_sub": ("AdPilot analyse votre marque, rédige les textes dans les langues de votre site, crée les images "
                     "et les vidéos, et programme chaque publication sur vos réseaux connectés. Vous pouvez tout "
                     "relire et modifier avant la mise en ligne."),
        "hero_cta2": "Voir les tarifs",
        "hero_note": "Offre gratuite : {free_credits} crédits, sans carte bancaire.",
        "how_h": "Fonctionnement",
        "s1_label": "Collez l'adresse de votre site",
        "s1_text": ("AdPilot lit le site : produits et rubriques, couleurs, logo, ton et langues dans lesquelles il "
                    "est rédigé."),
        "s1_field": "L'adresse de votre site",
        "s2_label": "Créer la campagne",
        "s2_text": ("Textes et images pour chaque produit, et vidéo avec les offres payantes, en quatre formats. "
                    "Modifiez n'importe quel texte, calque ou image avant de publier."),
        "s3_label": "Tout publier",
        "s3_text": ("Les publications prennent les prochains créneaux libres entre {win_start} et {win_end} dans le "
                    "fuseau horaire de votre marque (ou de votre navigateur), à {spacing} heures d'intervalle par compte et au moins "
                    "{lead} minutes à l'avance, pour que vous puissiez encore annuler."),
        "s3_undo": "Annuler",
        "fig_caption": "Exemple illustratif. example.com est une marque fictive.",
        "fmt_feed": "Fil", "fmt_square": "Carré", "fmt_story": "Story", "fmt_landscape": "Paysage",
        "feat_h": "Ce que contient le studio",
        "feat_sub": ("Tout ce qui suit fait déjà partie du produit. Les limites de chaque offre figurent dans les "
                     "tarifs."),
        "f1_h": "Votre marque, lue sur votre site",
        "f1_p": ("AdPilot analyse chaque produit et rubrique de votre site, reprend vos couleurs, votre logo et "
                 "votre ton, et rédige titres, textes et légendes directement dans les langues de votre site. Les "
                 "textes ne consomment aucun crédit."),
        "f2_h": "Images et vidéo",
        "f2_p": ("Des images en qualité standard, premium ou 4K. Des vidéos de {min_s} à {max_s} secondes avec voix "
                 "off, musique, sous-titres et carton final, montées sur une timeline ; un nouveau rendu ne "
                 "régénère que les plans modifiés."),
        "f2_k1": "Image : {img_std} / {img_prem} / {img_4k} crédits",
        "f2_k2": ("Vidéo par tranche de {block_s} s commencée : animation graphique {w_motion}, brouillon "
                  "{w_draft}, standard {w_standard}, premium {w_premium}, 4K {w_4k} crédits"),
        "f3_h": "Un éditeur à calques, en quatre formats",
        "f3_p": ("Chaque création existe en Fil 4:5, Carré 1:1, Story 9:16 et Paysage 1.91:1. Déplacez et modifiez "
                 "les calques de texte, bouton, logo, forme et image, voyez la zone de sécurité de chaque réseau, "
                 "copiez une mise en page sur toutes les tailles et revenez aux versions précédentes."),
        "f4_h": "Volet de publication, calendrier et « Tout publier »",
        "f4_p": ("Publiez une création depuis son volet de publication, ou une campagne entière avec « Tout publier ». "
                 "Le calendrier de contenu montre ce qui est programmé, et « Annuler » arrête un lot avant son envoi. "
                 "Chaque publication sur chaque destination compte pour une publication."),
        "f5_h": "{networks} réseaux",
        "f5_p": ("Les publications organiques partent vers les réseaux ci-dessous. Les campagnes payantes tournent "
                 "uniquement sur Meta (Facebook et Instagram) : avec un plafond de dépenses, une confirmation "
                 "saisie et votre mot de passe, et chaque campagne est créée en pause."),
        "partner_note": "après validation du partenaire",
        "f6_h": "Validations clients et marque blanche",
        "f6_p": ("Avec {agency_plans} : un espace par client (dans la limite de vos marques), un accès par membre de "
                 "l'équipe, une validation obligatoire par client, des liens de relecture valables de {link_min} "
                 "heure à {link_max} jours et révocables, des commentaires épinglés sur un point ou un moment de la "
                 "vidéo, un historique des versions, un export d'utilisation par client, et votre propre marque et "
                 "domaine de relecture."),
        "f7_h": "Intelligence",
        "f7_p": ("Un Creative Score de 0 à 100 avec corrections en un clic, une Brand Memory versionnée qui apprend "
                 "de ce que vous validez, un radar concurrentiel fondé sur la Meta Ad Library, et l'expansion vers "
                 "{markets} marchés européens (l'UE-27 plus le Royaume-Uni, la Suisse, la Norvège et l'Islande) "
                 "en {languages} langues, avec les calendriers des jours fériés locaux."),
        "f8_h": "API REST et serveur MCP",
        "f8_p": ("Avec {api_plans} : une API REST et un serveur MCP pour assistants IA, avec des clés API limitées "
                 "à ce que chaque intégration a le droit de faire."),
        "f9_h": "Rôles et autorisations d'équipe",
        "f9_p": ("Invitez vos collègues comme {invite_roles} (un compte a un seul propriétaire) et accordez {perm_count} autorisations "
                 "une à une : campagnes, connexions, facturation, membres, clés API, dépenses publicitaires et "
                 "clients. Chaque modification est consignée dans un journal d'audit."),
        "trust_h": "Sécurité et protection des données",
        "trust_sub": "Ce qui protège votre compte, et où vont vos données.",
        "t1_h": "Sécurité",
        "t1_li1": "Connexion à deux facteurs avec une application d'authentification, pour chaque utilisateur.",
        "t1_li2": "Mots de passe hachés avec PBKDF2-SHA256 à {pbkdf2} itérations.",
        "t1_li3": "Jetons d'accès aux réseaux et clés API chiffrés avec AES-256-GCM.",
        "t1_li4": "Une politique de sécurité du contenu (CSP) stricte, avec un nouveau nonce à chaque page.",
        "t2_h": "Vos données (RGPD)",
        "t2_li1": "Exportez tout votre espace de travail au format ZIP, ou supprimez-le, depuis le studio.",
        "t2_li2": ("Les données de l'espace de travail sont hébergées par {host_provider} dans l'UE "
                   "({host_location}, {host_region})."),
        "t2_li3": ("Pour générer textes, images et vidéos, vos instructions et les éléments de votre marque sont "
                   "envoyés à des fournisseurs d'IA. Certains sont établis hors de l'UE, par exemple aux "
                   "États-Unis, et y traitent les données."),
        "t2_li4": "Aucun cookie de suivi ou publicitaire.",
        "t2_link": "Politique de confidentialité",
        "ai_h": "Transparence sur l'IA",
        "ai_p": ("Les textes, images et vidéos créés dans AdPilot sont générés par des modèles d'IA. Vérifiez-les "
                 "avant de publier : l'IA peut se tromper sur des faits, des prix ou des détails."),
        "ai_li1": ("Les créations comportant une image générée par IA portent dans le fichier un marquage lisible "
                   "par machine (le type de source numérique IPTC, dans les métadonnées XMP)."),
        "ai_li2": ("À la publication, AdPilot active le label de contenu IA du réseau lorsque son API en propose "
                   "un : {ai_label_networks}."),
        "ai_li3": ("Votre obligation en tant qu'éditeur : selon l'article 50, paragraphe 4, du règlement européen "
                   "sur l'IA, un contenu montrant des personnes, des lieux ou des événements réalistes pouvant "
                   "passer pour authentiques (hypertrucage) doit être signalé comme généré ou manipulé par IA."),
        "pricing_h": "Tarifs",
        "pricing_sub": ("Commencez avec l'offre Gratuit, passez à une offre supérieure quand il le faut. Les textes "
                        "sont toujours gratuits ; les crédits paient les images et les vidéos."),
        "faq_h": "Questions et réponses",
        "q_vat": "Les prix incluent-ils la TVA ?",
        "a_vat": ("Les prix s'affichent TVA du pays choisi incluse ({cy_rate} % pour Chypre lorsque nous ne pouvons "
                  "pas le déterminer). Les clients professionnels peuvent afficher les prix HT : avec un numéro de "
                  "TVA valide d'un autre pays de l'UE, l'autoliquidation s'applique. Le montant final est calculé "
                  "lors du paiement."),
        "q_withdraw": "Puis-je me rétracter après un achat ?",
        "a_withdraw": ("Si vous achetez en tant que consommateur, vous pouvez vous rétracter dans un délai de 14 "
                       "jours sans motif. Si vous avez demandé que le service commence tout de suite, vous payez un "
                       "montant proportionnel à ce que vous avez utilisé jusqu'à la rétractation, et le reste vous "
                       "est remboursé. Utilisez le lien de rétractation en bas de chaque page."),
        "q_cancel": "Comment résilier ?",
        "a_cancel": ("Dans le studio, ouvrez Facturation et choisissez « Résilier l'abonnement ». L'offre reste active "
                     "jusqu'à la fin de la période payée et n'est pas renouvelée ensuite."),
        "q_credits": "Que sont les crédits et les publications ?",
        "a_credits": ("Les crédits paient les images et vidéos IA ; les textes ne coûtent rien. Une publication "
                      "correspond à un post sur une destination. Les allocations de l'offre se renouvellent chaque "
                      "mois et celles non utilisées sont remises à zéro ; les packs achetés sont reportés. Avec "
                      "l'offre Gratuit, les {free_credits} crédits sont accordés une seule fois et les "
                      "{free_publishes} publications se renouvellent chaque mois. Quand les crédits sont épuisés, "
                      "les textes et les visuels de marque fonctionnent toujours ; les images et vidéos IA "
                      "attendent la période suivante ou un pack de crédits."),
        "q_byo": "Puis-je utiliser mes propres clés de fournisseurs d'IA ?",
        "a_byo": ("Oui, avec les offres payantes, pour OpenAI ou Gemini (images), ElevenLabs (voix off) et "
                  "fal.ai (vidéo). Les générations avec vos propres clés utilisent une allocation "
                  "mensuelle distincte au lieu de vos crédits ({byo_list} crédits par mois) ; les publications "
                  "restent décomptées. Avec l'offre Gratuit, les clés enregistrées ne sont pas utilisées."),
        "q_export": "Puis-je récupérer mes données ?",
        "a_export": ("Oui. Depuis le studio, vous pouvez à tout moment exporter tout votre espace de travail "
                     "(marques, créations et médias) au format ZIP, et le supprimer définitivement."),
        "q_lang": "Quelles langues AdPilot prend-il en charge ?",
        "a_lang": ("Le studio et ce site sont disponibles en anglais, roumain, grec, français et allemand. Les "
                   "textes publicitaires sont rédigés dans les langues de votre site, et l'expansion vers de "
                   "nouveaux marchés couvre {languages} langues."),
        "q_free": "Faut-il une carte bancaire pour l'offre Gratuit ?",
        "a_free": ("Non. L'offre Gratuit comprend {free_credits} crédits accordés une seule fois, "
                   "{free_publishes} publications par mois, une marque et un utilisateur. Elle n'inclut ni vidéo ni "
                   "clés personnelles, et les images portent un filigrane."),
        "close_h": "Essayez-le sur votre propre site.",
        "close_p": "Offre gratuite, sans carte bancaire. Passez à une offre payante seulement si besoin.",
        "examples_h": "Exemples",
        "examples_p": "Des publicités de fil telles qu'AdPilot les met en page, pour trois types d'entreprises.",
        "examples_label": "Exemples illustratifs avec des marques fictives",
        "sponsored": "Sponsorisé",
        "ex1_name": "Northwind Sailing", "ex1_text": "Une journée en mer : baignade depuis le bateau, déjeuner dans une crique calme.",
        "ex1_head": "Sorties à la journée en voilier", "ex1_cta": "Réserver",
        "ex1_alt": "Voilier longeant une côte rocheuse",
        "ex2_name": "Seaview Homes", "ex2_text": "Villas en bord de mer, baies vitrées, piscine privée et la mer juste devant.",
        "ex2_head": "Villas en bord de mer", "ex2_cta": "Voir les annonces",
        "ex2_alt": "Agente immobilière faisant visiter une villa avec vue sur la mer à un couple",
        "ex3_name": "Ledger & Co", "ex3_text": "Création de société, fiscalité et conformité, prises en charge de A à Z.",
        "ex3_head": "Conseil aux entreprises", "ex3_cta": "Nous contacter",
        "ex3_alt": "Conseillers réunis autour d'une table de conseil",
        "cookie_text": ("AdPilot n'utilise que des cookies et un stockage local essentiels : votre session de "
                        "connexion, un enregistrement d'une heure de votre consentement à l'inscription, ainsi que "
                        "votre langue, votre dernière marque et l'état de la prise en main dans le studio, et le fait que vous avez fermé "
                        "cet avis. Aucun suivi."),
        "cookie_label": "Information sur les cookies", "cookie_more": "En savoir plus", "cookie_ok": "OK",
    },
    "de": {
        "title": "AdPilot: KI-Werbestudio, von Ihrer Website zu geplanten Kampagnen",
        "description": ("Fügen Sie Ihre Website-Adresse ein. AdPilot erfasst Ihre Marke, schreibt Texte in den "
                        "Sprachen Ihrer Website, erstellt Bilder und Videos in vier Formaten und plant Beiträge auf "
                        "{networks} Netzwerken. Kostenloser Tarif mit {free_credits} Credits."),
        "og_title": "AdPilot: von Ihrer Website zur geplanten Kampagne",
        "skip": "Zum Inhalt springen", "nav_label": "Hauptmenü", "lang_label": "Sprache",
        "nav_how": "So funktioniert es", "nav_features": "Funktionen", "nav_trust": "Sicherheit",
        "nav_pricing": "Preise", "nav_faq": "Fragen", "nav_docs": "Dokumentation", "signin": "Anmelden",
        "start": "Kostenlos starten", "menu": "Menü", "menu_close": "Menü schließen",
        "hero_h": "Website einfügen. Zwei Klicks später ist Ihre Kampagne geplant.",
        "hero_sub": ("AdPilot erfasst Ihre Marke, schreibt die Texte in den Sprachen Ihrer Website, erstellt Bilder "
                     "und Videos und plant jeden Beitrag auf Ihren verbundenen Netzwerken. Sie können alles prüfen "
                     "und ändern, bevor es veröffentlicht wird."),
        "hero_cta2": "Preise ansehen",
        "hero_note": "Kostenloser Tarif: {free_credits} Credits, keine Karte nötig.",
        "how_h": "So funktioniert es",
        "s1_label": "Website-Adresse einfügen",
        "s1_text": ("AdPilot liest die Website: Produkte und Bereiche, Farben, Logo, Tonalität und die Sprachen, in "
                    "denen sie geschrieben ist."),
        "s1_field": "Ihre Website-Adresse",
        "s2_label": "Kampagne erstellen",
        "s2_text": ("Texte und Bilder für jedes Produkt, in kostenpflichtigen Tarifen auch Video, in vier Formaten. "
                    "Jeder Text, jede Ebene und jedes Bild lässt sich vor dem Veröffentlichen ändern."),
        "s3_label": "Alle veröffentlichen",
        "s3_text": ("Die Beiträge kommen in die nächsten freien Termine zwischen {win_start} und {win_end} Uhr in "
                    "der Zeitzone Ihrer Marke (oder Ihres Browsers), {spacing} Stunden Abstand pro Konto und mindestens {lead} "
                    "Minuten im Voraus, damit Sie noch rückgängig machen können."),
        "s3_undo": "Rückgängig",
        "fig_caption": "Beispiel zur Veranschaulichung. example.com ist eine fiktive Marke.",
        "fmt_feed": "Feed", "fmt_square": "Quadrat", "fmt_story": "Story", "fmt_landscape": "Querformat",
        "feat_h": "Was im Studio steckt",
        "feat_sub": "Alles Folgende ist schon heute Teil des Produkts. Die Limits je Tarif stehen bei den Preisen.",
        "f1_h": "Ihre Marke, von Ihrer Website gelesen",
        "f1_p": ("AdPilot erfasst jedes Produkt und jeden Bereich Ihrer Website, übernimmt Farben, Logo und "
                 "Tonalität und schreibt Überschriften, Texte und Bildunterschriften direkt in den Sprachen Ihrer "
                 "Website. Texte verbrauchen keine Credits."),
        "f2_h": "Bilder und Video",
        "f2_p": ("Bilder in Standard-, Premium- oder 4K-Qualität. Videos von {min_s} bis {max_s} Sekunden mit "
                 "Sprecher, Musik, Untertiteln und Abspann, geschnitten auf einer Zeitleiste; beim erneuten Rendern "
                 "werden nur die geänderten Szenen neu erzeugt."),
        "f2_k1": "Bild: {img_std} / {img_prem} / {img_4k} Credits",
        "f2_k2": ("Video pro angefangenem {block_s}-s-Block: Motion Graphic {w_motion}, Entwurf {w_draft}, "
                  "Standard {w_standard}, Premium {w_premium}, 4K {w_4k} Credits"),
        "f3_h": "Ein Editor mit Ebenen, in vier Formaten",
        "f3_p": ("Jedes Motiv gibt es als Feed 4:5, Quadrat 1:1, Story 9:16 und Querformat 1.91:1. Verschieben "
                 "und bearbeiten Sie Text-, Button-, Logo-, Form- und Bildebenen, sehen Sie die Sicherheitszone "
                 "jedes Netzwerks, übertragen Sie ein Layout auf alle Größen und kehren Sie zu früheren Versionen "
                 "zurück."),
        "f4_h": "Veröffentlichungsfenster, Kalender und „Alle veröffentlichen“",
        "f4_p": ("Veröffentlichen Sie ein Motiv über sein Veröffentlichungsfenster oder eine ganze Kampagne mit "
                 "„Alle veröffentlichen“. Der Inhaltskalender zeigt, was geplant ist, und „Rückgängig“ stoppt einen Stapel, "
                 "bevor er rausgeht. Jeder Beitrag an jedes Ziel zählt als eine Veröffentlichung."),
        "f5_h": "{networks} Netzwerke",
        "f5_p": ("Organische Beiträge gehen an die unten genannten Netzwerke. Bezahlte Kampagnen laufen nur auf "
                 "Meta (Facebook und Instagram): mit Ausgabenlimit, getippter Bestätigung und Ihrem Passwort, und "
                 "jede Kampagne wird pausiert angelegt."),
        "partner_note": "nach Freigabe durch das Netzwerk",
        "f6_h": "Kundenfreigaben und White-Label",
        "f6_p": ("In {agency_plans}: ein Workspace pro Kunde (bis zu Ihrem Markenlimit), Zugriff pro Teammitglied, "
                 "Freigabepflicht pro Kunde, Review-Links mit {link_min} Stunde bis {link_max} Tagen Laufzeit, "
                 "jederzeit widerrufbar, Kommentare an einer Stelle oder einem Videomoment, Versionsverlauf, ein "
                 "Nutzungsexport pro Kunde sowie Ihr eigenes Branding und Ihre eigene Review-Domain."),
        "f7_h": "Intelligenz",
        "f7_p": ("Ein Creative Score von 0 bis 100 mit Korrekturen per Klick, eine versionierte Brand Memory, die "
                 "aus Ihren Freigaben lernt, ein Wettbewerbsradar auf Basis der Meta Ad Library und die Expansion "
                 "in {markets} europäische Märkte (die EU-27 plus Vereinigtes Königreich, Schweiz, Norwegen und "
                 "Island) in {languages} Sprachen, mit lokalen Feiertagskalendern."),
        "f8_h": "REST-API und MCP-Server",
        "f8_p": ("In {api_plans}: eine REST-API und ein MCP-Server für KI-Assistenten, mit API-Schlüsseln, die auf "
                 "das beschränkt sind, was eine Integration darf."),
        "f9_h": "Teamrollen und Berechtigungen",
        "f9_p": ("Laden Sie Kolleginnen und Kollegen als {invite_roles} ein (ein Konto hat genau einen Inhaber) und "
                 "vergeben Sie "
                 "{perm_count} Berechtigungen einzeln: Kampagnen, Verbindungen, Abrechnung, Mitglieder, "
                 "API-Schlüssel, Werbeausgaben und Kunden. Jede Änderung wird im Audit-Log festgehalten."),
        "trust_h": "Sicherheit und Datenschutz",
        "trust_sub": "Was Ihr Konto schützt und wohin Ihre Daten gehen.",
        "t1_h": "Sicherheit",
        "t1_li1": "Zwei-Faktor-Anmeldung mit einer Authenticator-App, für jeden Nutzer.",
        "t1_li2": "Passwörter gehasht mit PBKDF2-SHA256 und {pbkdf2} Iterationen.",
        "t1_li3": "Zugangstoken für Netzwerke und API-Schlüssel verschlüsselt mit AES-256-GCM.",
        "t1_li4": "Eine strenge Content Security Policy mit neuer Skript-Nonce auf jeder Seite.",
        "t2_h": "Ihre Daten (DSGVO)",
        "t2_li1": "Exportieren Sie Ihren gesamten Workspace als ZIP-Datei oder löschen Sie ihn, direkt im Studio.",
        "t2_li2": "Workspace-Daten werden von {host_provider} in der EU gespeichert ({host_location}, {host_region}).",
        "t2_li3": ("Um Texte, Bilder und Videos zu erzeugen, werden Ihre Vorgaben und Markenmaterialien an "
                   "KI-Anbieter gesendet. Einige haben ihren Sitz außerhalb der EU, etwa in den Vereinigten "
                   "Staaten, und verarbeiten die Daten dort."),
        "t2_li4": "Keine Tracking- oder Werbe-Cookies.",
        "t2_link": "Datenschutzerklärung",
        "ai_h": "KI-Transparenz",
        "ai_p": ("Texte, Bilder und Videos aus AdPilot werden von KI-Modellen erzeugt. Prüfen Sie sie vor dem "
                 "Veröffentlichen: KI kann sich bei Fakten, Preisen oder Details irren."),
        "ai_li1": ("Motive mit einem KI-generierten Bild tragen eine maschinenlesbare Kennzeichnung in der Datei "
                   "(den IPTC-Typ der digitalen Quelle, in XMP-Metadaten)."),
        "ai_li2": ("Beim Veröffentlichen setzt AdPilot das KI-Label des Netzwerks, wo dessen API eines anbietet: "
                   "{ai_label_networks}."),
        "ai_li3": ("Ihre Pflicht als Veröffentlichende: Nach Artikel 50 Absatz 4 der KI-Verordnung der EU müssen "
                   "Inhalte, die realistische Personen, Orte oder Ereignisse zeigen und für echt gehalten werden "
                   "könnten (Deepfakes), als KI-erzeugt oder manipuliert offengelegt werden."),
        "pricing_h": "Preise",
        "pricing_sub": ("Starten Sie kostenlos und wechseln Sie, wenn Sie mehr brauchen. Texte sind immer kostenlos; "
                        "Credits bezahlen Bilder und Videos."),
        "faq_h": "Fragen und Antworten",
        "q_vat": "Enthalten die Preise die Mehrwertsteuer?",
        "a_vat": ("Die Preise werden inklusive der Mehrwertsteuer des gewählten Landes angezeigt ({cy_rate} % für "
                  "Zypern, wenn wir das Land nicht erkennen). Geschäftskunden können Preise ohne MwSt. anzeigen: "
                  "Mit einer gültigen USt-IdNr. aus einem anderen EU-Land gilt das Reverse-Charge-Verfahren. Der "
                  "Endbetrag wird beim Bezahlen berechnet."),
        "q_withdraw": "Kann ich meinen Kauf widerrufen?",
        "a_withdraw": ("Wenn Sie als Verbraucher kaufen, können Sie innerhalb von 14 Tagen ohne Angabe von Gründen "
                       "widerrufen. Haben Sie verlangt, dass wir sofort beginnen, zahlen Sie einen anteiligen "
                       "Betrag für das bis zum Widerruf Genutzte, der Rest wird erstattet. Nutzen Sie den "
                       "Widerrufslink unten auf jeder Seite."),
        "q_cancel": "Wie kündige ich?",
        "a_cancel": ("Öffnen Sie im Studio die Abrechnung und wählen Sie „Abonnement kündigen“. Der Tarif bleibt bis "
                     "zum Ende des bezahlten Zeitraums aktiv und wird danach nicht verlängert."),
        "q_credits": "Was sind Credits und Veröffentlichungen?",
        "a_credits": ("Credits bezahlen KI-Bilder und -Videos; Texte kosten nichts. Eine Veröffentlichung ist ein "
                      "Beitrag an ein Ziel. Die Kontingente des Tarifs erneuern sich monatlich, nicht genutzte "
                      "verfallen; gekaufte Pakete werden übertragen. Im kostenlosen Tarif gibt es die "
                      "{free_credits} Credits einmalig, die {free_publishes} Veröffentlichungen erneuern sich "
                      "monatlich. Sind die Credits aufgebraucht, funktionieren Texte und Markengrafiken weiter; "
                      "KI-Bilder und -Videos warten auf den nächsten Zeitraum oder ein Credit-Paket."),
        "q_byo": "Kann ich eigene Schlüssel von KI-Anbietern verwenden?",
        "a_byo": ("Ja, in den kostenpflichtigen Tarifen, für OpenAI oder Gemini (Bilder), ElevenLabs (Sprecher) "
                  "und fal.ai (Video). Generierungen mit eigenen Schlüsseln nutzen ein eigenes "
                  "monatliches Kontingent statt Ihrer Credits ({byo_list} Credits pro Monat); Veröffentlichungen "
                  "zählen weiterhin. Im kostenlosen Tarif werden gespeicherte Schlüssel nicht verwendet."),
        "q_export": "Kann ich meine Daten mitnehmen?",
        "a_export": ("Ja. Im Studio können Sie jederzeit Ihren gesamten Workspace (Marken, Motive und Medien) als "
                     "ZIP-Datei exportieren und ihn endgültig löschen."),
        "q_lang": "Welche Sprachen unterstützt AdPilot?",
        "a_lang": ("Studio und Website gibt es auf Englisch, Rumänisch, Griechisch, Französisch und Deutsch. "
                   "Werbetexte entstehen in den Sprachen Ihrer Website, die Marktexpansion umfasst {languages} "
                   "Sprachen."),
        "q_free": "Brauche ich für den kostenlosen Tarif eine Karte?",
        "a_free": ("Nein. Der kostenlose Tarif umfasst {free_credits} einmalige Credits, {free_publishes} "
                   "Veröffentlichungen pro Monat, eine Marke und einen Platz. Er enthält kein Video und keine "
                   "eigenen Schlüssel, und Bilder tragen ein Wasserzeichen."),
        "close_h": "Testen Sie es mit Ihrer eigenen Website.",
        "close_p": "Kostenloser Tarif, keine Karte. Wechseln Sie erst, wenn Sie mehr brauchen.",
        "examples_h": "Beispiele",
        "examples_p": "Feed-Anzeigen, wie AdPilot sie gestaltet, für drei verschiedene Arten von Unternehmen.",
        "examples_label": "Beispiele zur Veranschaulichung mit fiktiven Marken",
        "sponsored": "Gesponsert",
        "ex1_name": "Northwind Sailing", "ex1_text": "Ein Tag auf dem Wasser: Baden vom Boot, Mittagessen in einer ruhigen Bucht.",
        "ex1_head": "Segeltörns für einen Tag", "ex1_cta": "Jetzt buchen",
        "ex1_alt": "Segelyacht vor einer felsigen Küste",
        "ex2_name": "Seaview Homes", "ex2_text": "Villen am Meer mit Glasfronten, privatem Pool und dem Meer direkt davor.",
        "ex2_head": "Villen am Meer", "ex2_cta": "Angebote ansehen",
        "ex2_alt": "Maklerin zeigt einem Paar eine Villa mit Meerblick",
        "ex3_name": "Ledger & Co", "ex3_text": "Firmengründung, Steuern und Compliance, von Anfang bis Ende.",
        "ex3_head": "Unternehmensberatung", "ex3_cta": "Kontakt",
        "ex3_alt": "Beraterinnen und Berater im Besprechungsraum",
        "cookie_text": ("AdPilot verwendet nur notwendige Cookies und lokalen Speicher: Ihre Anmeldesitzung, einen "
                        "einstündigen Nachweis Ihrer Einwilligung bei der Registrierung sowie Sprache, zuletzt "
                        "genutzte Marke und Einführungsstatus im Studio sowie, ob Sie diesen Hinweis geschlossen haben. Kein Tracking."),
        "cookie_label": "Cookie-Hinweis", "cookie_more": "Details", "cookie_ok": "OK",
    },
}

FAQ_KEYS = ("vat", "withdraw", "cancel", "credits", "byo", "export", "lang", "free")


# ----------------------------------------------------------------------------- #
# facts (every number on the page)
# ----------------------------------------------------------------------------- #
# The roles a teammate can be invited with (auth_lifecycle.INVITE_ROLES), as the
# landing text names them after "as" in each language.
ROLE_NAMES = {
    "en": {"member": "member", "viewer": "viewer"},
    "ro": {"member": "membru", "viewer": "observator"},
    "el": {"member": "μέλος", "viewer": "θεατή"},
    "fr": {"member": "membre", "viewer": "lecteur"},
    "de": {"member": "Mitglied", "viewer": "Betrachter"},
}
_OR = {"en": "or", "ro": "sau", "el": "ή", "fr": "ou", "de": "oder"}


def invite_roles(lang: str) -> str:
    from .auth_lifecycle import INVITE_ROLES

    names = [ROLE_NAMES.get(lang, ROLE_NAMES["en"]).get(r, r) for r in INVITE_ROLES]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + f" {_OR.get(lang, 'or')} " + names[-1]


def _join(names: list[str], lang: str) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + f" {_AND.get(lang, 'and')} " + names[-1]


def facts(lang: str, cat: Optional[dict] = None) -> dict:
    """The values the strings are formatted with, locale-formatted for ``lang``."""
    from . import apikeys, approvals, auth, clients
    from .expand import locales as markets
    from .publish import slots
    from . import kb as _kb
    from .publish.networks import NETWORKS

    cat = cat or pricing_html.catalog()
    fi = lambda n: pricing_html.fmt_int(n, lang)  # noqa: E731
    plans = {p["plan"]: p for p in cat["plans"]}
    free = plans.get("free", {})
    names = {k: pricing_html.plan_name(p, lang) for k, p in plans.items()}
    order = [p["plan"] for p in cat["plans"]]
    w = cat["weights"]
    lo, hi = pricing_html.video_bounds()
    byo = [f"{names[k]} {fi(p['byo_gen_cap'])}" for k, p in plans.items() if p.get("byo") and not p.get("custom")]
    return {
        "free_credits": fi(free.get("credits", 0)), "free_publishes": fi(free.get("publishes", 0)),
        "trial_days": cat["trial_days"],
        "min_s": lo, "max_s": hi, "block_s": cat["video_block_s"],
        "img_std": w["image"]["standard"], "img_prem": w["image"]["premium"], "img_4k": w["image"]["4k"],
        "w_motion": w["video"]["motion"], "w_draft": w["video"]["draft"], "w_standard": w["video"]["standard"],
        "w_premium": w["video"]["premium"], "w_4k": fi(w["video"]["4k"]),
        "cast_credits": w.get("cast", {}).get("presenter", 0), "mascot_credits": w.get("cast", {}).get("mascot", 0),
        "remix_credits": w["image"].get("remix", 0), "clone_credits": w["video"].get("clone", 0),
        "cartoon_credits": w["image"].get("cartoon", 0),
        "cartoon_trial": int((free.get("features") or {}).get("cartoon_trial") or 0),
        "clone_hd_credits": w["video"].get("clone_hd", 0), "restyle_credits": w["video"].get("restyle", 0),
        "restyle_hd_credits": w["video"].get("restyle_hd", 0),
        # networks a customer can connect today (Meta = Facebook + Instagram, one connector);
        # those still waiting for partner approval are listed, marked, but not counted
        "networks": sum(1 for _n, gated in networks() if not gated),
        "invite_roles": invite_roles(lang),
        "markets": len(markets.LOCALES), "languages": len(markets.LANGUAGE_NAMES),
        "agency_plans": _join([names[k] for k in order if k in clients.AGENCY_PLANS], lang),
        "api_plans": _join([names[k] for k in order if k in apikeys.API_PLANS], lang),
        "link_min": approvals.MIN_TTL_H, "link_max": approvals.MAX_TTL_H // 24,
        "perm_count": len(auth.PERMISSIONS), "pbkdf2": fi(auth._PBKDF2_ITERS),
        "win_start": f"{slots.WINDOW_START:02d}:00", "win_end": f"{slots.WINDOW_END:02d}:00",
        "spacing": slots.SPACING_S // 3600, "lead": slots.LEAD_S // 60,
        "host_provider": company.DATA_HOSTING["provider"], "host_region": company.DATA_HOSTING["region"],
        "host_location": pricing_html.country_name("IE", lang),
        "cy_rate": pricing_html.rate_label(vat_rates.rate("CY"), lang),
        "byo_list": ", ".join(byo),
        # connectors that set the network's own AI-content label (kept equal to the code by a test)
        "ai_label_networks": _join([NETWORK_NAMES.get(n, n) for n in _kb.AI_LABEL_NETWORKS], lang),
    }


def text(lang: str, key: str, fx: Optional[dict] = None) -> str:
    """String ``key`` in ``lang`` (English fallback), formatted with the facts."""
    s = STRINGS.get(lang, STRINGS["en"]).get(key)
    if s is None:
        s = STRINGS["en"][key]
    return s.format_map(fx) if fx is not None and "{" in s else s


# ----------------------------------------------------------------------------- #
# blocks
# ----------------------------------------------------------------------------- #
NETWORK_NAMES = {"linkedin": "LinkedIn", "tiktok": "TikTok", "x": "X", "pinterest": "Pinterest",
                 "youtube": "YouTube", "threads": "Threads", "google_business": "Google Business Profile",
                 "reddit": "Reddit", "snapchat": "Snapchat"}


def networks() -> list[tuple[str, bool]]:
    """``(name, needs_partner_approval)`` for every network, Meta first. Meta is one
    connector (Facebook Pages + Instagram), so the list length equals ``facts()["networks"]``."""
    from .publish import base
    from .publish.networks import NETWORKS

    out = [("Facebook + Instagram", False)]
    for n in NETWORKS:
        c = base.get(n)
        gated = bool(getattr(c, "approval_env", "")) and not (c.is_approved() if c else False)
        out.append((NETWORK_NAMES.get(n, n), gated))
    return out


def networks_block(lang: str) -> str:
    note = escape(text(lang, "partner_note"))
    items = []
    for name, gated in networks():
        extra = f' <span class="net-gate">{note}</span>' if gated else ""
        cls = ' class="gated"' if gated else ""
        items.append(f"<li{cls}>{escape(name)}{extra}</li>")
    return f'<ul class="nets">{"".join(items)}</ul>'


def faq_block(lang: str, fx: dict) -> str:
    out = []
    for k in FAQ_KEYS:
        extra = ""
        if k == "withdraw":
            extra = (f'<p><a href="/withdraw?lang={lang}">{escape(company.WITHDRAW_LABEL[lang])}</a></p>')
        out.append(f'<details class="qa"><summary>{escape(text(lang, "q_" + k, fx))}</summary>'
                   f'<div class="qa-a"><p>{escape(text(lang, "a_" + k, fx))}</p>{extra}</div></details>')
    return "".join(out)


def _json_script(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    # never let the data close the <script> element or open a comment
    raw = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/ld+json">{raw}</script>'


def json_ld(lang: str, fx: dict, cat: dict) -> str:
    origin = public_site.absolute("/")
    org_id = public_site.absolute("/#organization")
    org = {"@type": "Organization", "@id": org_id, "name": company.NAME, "legalName": company.NAME,
           "url": origin, "email": company.EMAIL, "vatID": company.VAT_NO,
           # the company number is a register identifier, not a tax id (vatID holds that)
           "identifier": {"@type": "PropertyValue", "propertyID": "Registrar of Companies (Cyprus)",
                          "value": company.REGISTRATION_NO},
           "address": {"@type": "PostalAddress", "addressCountry": company.COUNTRY, **company.office_parts()}}
    app = {"@type": "SoftwareApplication", "name": "AdPilot", "applicationCategory": "BusinessApplication",
           "operatingSystem": "Web", "url": origin, "inLanguage": list(LANGS),
           "description": text(lang, "description", fx), "publisher": {"@id": org_id},
           "offers": pricing_html.offers(cat)}
    faq = {"@type": "FAQPage", "inLanguage": lang, "mainEntity": [
        {"@type": "Question", "name": text(lang, "q_" + k, fx),
         "acceptedAnswer": {"@type": "Answer", "text": text(lang, "a_" + k, fx)}} for k in FAQ_KEYS]}
    return _json_script({"@context": "https://schema.org", "@graph": [org, app, faq]})


def meta_block(lang: str, explicit: bool, fx: dict) -> str:
    canonical = public_site.absolute(public_site.page_url("/", lang if explicit else None))
    tags = [
        ("name", "description", text(lang, "description", fx)),
        ("property", "og:type", "website"), ("property", "og:site_name", "AdPilot"),
        ("property", "og:title", text(lang, "og_title", fx)),
        ("property", "og:description", text(lang, "description", fx)),
        ("property", "og:url", canonical), ("property", "og:image", public_site.absolute(OG_IMAGE)),
        ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
        ("property", "og:image:alt", text(lang, "og_title", fx)),
        ("property", "og:locale", OG_LOCALE[lang]),
        *[("property", "og:locale:alternate", OG_LOCALE[x]) for x in LANGS if x != lang],
        ("name", "twitter:card", "summary_large_image"),
        ("name", "twitter:title", text(lang, "og_title", fx)),
        ("name", "twitter:description", text(lang, "description", fx)),
        ("name", "twitter:image", public_site.absolute(OG_IMAGE)),
    ]
    return "\n".join(f'<meta {a}="{escape(k)}" content="{escape(str(v))}">' for a, k, v in tags)


# ----------------------------------------------------------------------------- #
# page
# ----------------------------------------------------------------------------- #
_TOKEN = re.compile(r"\{\{(=?[a-z0-9_]+)\}\}")
_BLOCK = re.compile(r"<!--L:([a-z_]+)-->")


def _template() -> str:
    return TEMPLATE.read_text(encoding="utf-8")


def render(lang: str, explicit: bool = True, country: Optional[str] = None, tax: str = "incl",
           interval: str = "month", template: Optional[str] = None) -> str:
    """The landing page HTML for ``lang`` (before public_site adds head links and footer)."""
    lang = lang if lang in LANGS else "en"
    country = vat_rates.normalize(country)
    cat = pricing_html.catalog()
    fx = facts(lang, cat)
    html = template if template is not None else _template()

    def tok(m):
        k = m.group(1)
        if k == "=lang":
            return lang
        return escape(text(lang, k, fx))

    blocks = {
        "meta": lambda: meta_block(lang, explicit, fx),
        "jsonld": lambda: json_ld(lang, fx, cat),
        "pricing": lambda: pricing_html.section(lang, country, tax, interval),
        "networks": lambda: networks_block(lang),
        "faq": lambda: faq_block(lang, fx),
        "langs": lambda: lang_nav(lang),
    }
    # tokens first: their escaped output cannot form a block marker, and generated
    # blocks are never scanned for tokens
    html = _TOKEN.sub(tok, html)
    return _BLOCK.sub(lambda m: blocks[m.group(1)]() if m.group(1) in blocks else "", html)


def lang_nav(lang: str) -> str:
    return "".join(
        f'<a href="/?lang={c}" hreflang="{c}" lang="{c}" title="{escape(public_site.LANG_NAMES[c])}"'
        + (' aria-current="true"' if c == lang else "") + f">{c.upper()}</a>" for c in LANGS)


def respond(request):
    """``GET /``: language from ``?lang`` / ``Accept-Language``; the price display from
    ``?country=`` (EU code), ``?tax=excl`` and ``?billing=year`` (the no-JavaScript form),
    else the visitor's country from the Worker's ``X-Visitor-Country`` header (else CY)."""
    lang, explicit = public_site.pick_lang(request)
    q = request.query_params
    raw_country = (q.get("country") or "").strip().upper()
    country = raw_country if raw_country in vat_rates.EU_COUNTRIES else vat_rates.visitor_country(request)
    tax = "excl" if q.get("tax") == "excl" else "incl"
    interval = "year" if q.get("billing") == "year" else "month"
    html = render(lang, explicit, country, tax, interval)
    resp = public_site.respond(request, "/", html)
    resp.headers["Vary"] = "Accept-Language, X-Visitor-Country"
    return resp
