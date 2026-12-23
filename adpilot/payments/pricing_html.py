"""Server-rendered pricing for the public landing page (``GET /``), in EN/RO/EL/FR/DE.

Every number comes from code, never from the HTML template:

* plans, credits, publishes, brands, seats, video, own-key allowance, watermark and
  paid-ad networks from the approved catalog (``billing.plans()`` /
  ``entitlements.PLANS``);
* the amounts Stripe charges (cents, net of VAT) from
  ``stripe_billing.catalog_items()`` (an annual plan is ONE charge of 12 x the annual
  monthly rate);
* trial length and trial plans from ``stripe_billing`` (``STRIPE_TRIAL_DAYS``);
* client workspaces / white-label and API / MCP plan gates from ``clients.AGENCY_PLANS``
  and ``apikeys.API_PLANS``;
* VAT from :mod:`adpilot.vat_rates` (display only: Stripe Tax computes the charge).

Consumers must see VAT-inclusive prices (Consumer Rights Directive Art. 6(1)(e),
UCPD Art. 7(4)(c)), so the default view is gross for the visitor's country
(``X-Visitor-Country``, else Cyprus); a business customer can switch to net prices.
The server renders the chosen state (``?country=``, ``?tax=excl``, ``?billing=year``
work without JavaScript); ``/static/landing-pricing.js`` recomputes in place with
the same arithmetic (``tests/test_landing_page.py`` compares both). Every value is
HTML-escaped.
"""
from __future__ import annotations

from decimal import Decimal
from html import escape
from typing import Optional

from .. import vat_rates

LANGS = ("en", "ro", "el", "fr", "de")
DISPLAY_PLANS = ("free", "creator", "business", "agency", "agency_pro")

# EU-27 country names per language (ISO 3166-1 codes as in vat_rates; Greece = GR)
COUNTRY_NAMES: dict[str, dict[str, str]] = {
    "en": {"AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "CY": "Cyprus", "CZ": "Czechia",
           "DE": "Germany", "DK": "Denmark", "EE": "Estonia", "GR": "Greece", "ES": "Spain",
           "FI": "Finland", "FR": "France", "HR": "Croatia", "HU": "Hungary", "IE": "Ireland",
           "IT": "Italy", "LT": "Lithuania", "LU": "Luxembourg", "LV": "Latvia", "MT": "Malta",
           "NL": "Netherlands", "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SE": "Sweden",
           "SI": "Slovenia", "SK": "Slovakia"},
    "ro": {"AT": "Austria", "BE": "Belgia", "BG": "Bulgaria", "CY": "Cipru", "CZ": "Cehia",
           "DE": "Germania", "DK": "Danemarca", "EE": "Estonia", "GR": "Grecia", "ES": "Spania",
           "FI": "Finlanda", "FR": "Franța", "HR": "Croația", "HU": "Ungaria", "IE": "Irlanda",
           "IT": "Italia", "LT": "Lituania", "LU": "Luxemburg", "LV": "Letonia", "MT": "Malta",
           "NL": "Țările de Jos", "PL": "Polonia", "PT": "Portugalia", "RO": "România", "SE": "Suedia",
           "SI": "Slovenia", "SK": "Slovacia"},
    "el": {"AT": "Αυστρία", "BE": "Βέλγιο", "BG": "Βουλγαρία", "CY": "Κύπρος", "CZ": "Τσεχία",
           "DE": "Γερμανία", "DK": "Δανία", "EE": "Εσθονία", "GR": "Ελλάδα", "ES": "Ισπανία",
           "FI": "Φινλανδία", "FR": "Γαλλία", "HR": "Κροατία", "HU": "Ουγγαρία", "IE": "Ιρλανδία",
           "IT": "Ιταλία", "LT": "Λιθουανία", "LU": "Λουξεμβούργο", "LV": "Λετονία", "MT": "Μάλτα",
           "NL": "Κάτω Χώρες", "PL": "Πολωνία", "PT": "Πορτογαλία", "RO": "Ρουμανία", "SE": "Σουηδία",
           "SI": "Σλοβενία", "SK": "Σλοβακία"},
    "fr": {"AT": "Autriche", "BE": "Belgique", "BG": "Bulgarie", "CY": "Chypre", "CZ": "Tchéquie",
           "DE": "Allemagne", "DK": "Danemark", "EE": "Estonie", "GR": "Grèce", "ES": "Espagne",
           "FI": "Finlande", "FR": "France", "HR": "Croatie", "HU": "Hongrie", "IE": "Irlande",
           "IT": "Italie", "LT": "Lituanie", "LU": "Luxembourg", "LV": "Lettonie", "MT": "Malte",
           "NL": "Pays-Bas", "PL": "Pologne", "PT": "Portugal", "RO": "Roumanie", "SE": "Suède",
           "SI": "Slovénie", "SK": "Slovaquie"},
    "de": {"AT": "Österreich", "BE": "Belgien", "BG": "Bulgarien", "CY": "Zypern", "CZ": "Tschechien",
           "DE": "Deutschland", "DK": "Dänemark", "EE": "Estland", "GR": "Griechenland", "ES": "Spanien",
           "FI": "Finnland", "FR": "Frankreich", "HR": "Kroatien", "HU": "Ungarn", "IE": "Irland",
           "IT": "Italien", "LT": "Litauen", "LU": "Luxemburg", "LV": "Lettland", "MT": "Malta",
           "NL": "Niederlande", "PL": "Polen", "PT": "Portugal", "RO": "Rumänien", "SE": "Schweden",
           "SI": "Slowenien", "SK": "Slowakei"},
}

PT: dict[str, dict[str, str]] = {
    "en": {
        "controls": "Price display", "billing": "Billing period", "monthly": "Monthly", "annual": "Annual",
        "save": "save up to {pct}%", "country": "Your country",
        "business": "Business customer: show prices excl. VAT", "apply": "Update prices",
        "incl": "Prices include {rate}% VAT ({country}).",
        "excl": ("Prices exclude VAT. With a valid VAT ID from another EU country the reverse charge applies; "
                 "businesses in Cyprus pay {cy_rate}% VAT."),
        "checkout": "The final amount is calculated at checkout from your billing address and VAT ID.",
        "tax_incl": "incl. VAT", "tax_excl": "excl. VAT", "per_month": "/ month",
        "billed_month": "billed monthly", "billed_year": "{amount} billed once a year",
        "free_price_note": "No card needed",
        "free": "Free", "credits_month": "Credits per month", "credits_once": "Credits (one-time)",
        "publishes": "Publishes per month", "brands": "Brands", "seats": "Seats", "video": "Video",
        "byo": "Own API keys", "byo_val": "up to {n} credits / month", "watermark": "Watermark",
        "yes": "Yes", "no": "No", "trial_badge": "{d}-day free trial",
        "cta_free": "Start free", "cta_trial": "Start {d}-day trial", "cta_choose": "Choose {plan}",
        "ent_text": "Custom price and limits, set by contract.", "ent_cta": "Contact us",
        "ent_sub": "For larger teams and agencies that need limits beyond Agency Pro.",
        "trial_terms": ("Free trial: {plans} only, {d} days, once per account and only if the account has never "
                        "had a subscription. A card is required. If you do not cancel before the trial ends, "
                        "the plan starts and is charged; without a payment method on file it is cancelled."),
        "annual_terms": ("Annual plans are paid once a year. Credits and publishes are still a monthly allowance "
                         "that refills each month."),
        "period_terms": ("Unused plan credits and publishes reset at the end of each period; purchased credits and "
                         "publishes carry over and do not expire while the account is active. Cancel any time in "
                         "Billing; the plan stays active until the end of the paid period."),
        "addons_h": "Credit packs and add-ons", "one_time": "one-time", "recurring": "per month, recurring",
        "pack": "{n} credits", "pub_pack": "+{n} publishes", "extra_brand": "Extra brand", "extra_seat": "Extra seat",
        "addons_note": "Extra brands and seats need a paid plan.",
        "weights_h": "What a credit buys", "weights_cap": "Credits charged per item",
        "w_item": "Item", "w_credits": "Credits",
        "w_copy": "Ad copy and captions", "w_img_standard": "Image, standard", "w_img_premium": "Image, premium",
        "w_img_4k": "Image, 4K", "w_vid_motion": "Video, motion graphic (stills and text, no AI footage)",
        "w_vid_draft": "Video, draft", "w_vid_standard": "Video, standard", "w_vid_premium": "Video, premium",
        "w_vid_4k": "Video, 4K", "w_free": "free",
        "w_note": ("Video is charged per started {s}-second block and can be {min} to {max} seconds long. "
                   "Free has no video."),
        "cmp_h": "What each plan includes", "cmp_cap": "Plan comparison: included limits and features",
        "cmp_feature": "Feature", "by_contract": "by contract",
        "cmp_paid_meta": "Paid ads on Meta (Facebook, Instagram)",
        "cmp_agency": "Client workspaces, approvals, white-label", "cmp_api": "REST API and MCP server",
        "cmp_trial": "Free trial", "cmp_trial_val": "{d} days",
        "w_img_cartoon": "Image, cartoon style", "w_img_remix": "Static ad remix (from a reference ad)",
        "w_vid_clone": "Video ad clone, 720p", "w_vid_clone_hd": "Video ad clone, 1080p",
        "w_vid_restyle": "Own-ad restyle, 720p", "w_vid_restyle_hd": "Own-ad restyle, 1080p",
        "w_cast_mascot": "Brand mascot sheet (one-time)", "w_cast_presenter": "Presenter casting (one-time)",
        "w_img_look": "Twin look (outfit or setting)", "w_vid_broll": "B-roll cutaway in a twin clip (5 s)",
        "w_avatar_economy": "Twin footage, economy (per 15 s)", "w_avatar_standard": "Twin footage, standard (per 15 s)",
        "w_avatar_premium": "Twin footage, premium (per 15 s)", "w_speech_economy": "Twin voice (per 1,000 characters)",
        "w_speech_premium": "Twin voice, HD clone (per 1,000 characters)", "w_clone_economy": "Instant voice (one-time)",
        "w_clone_premium": "HD voice clone (one-time)",
        "w_presenter_note": ("A presenter spot is charged at the standard video rate; the premium presenter tier "
                             "at the premium rate."),
        "cmp_cartoon": "Cartoon style", "cmp_cartoon_trial": "{n} watermarked stills",
        "cmp_mascots": "Brand mascots", "cmp_remix": "Static ad remix", "cmp_clone": "Video ad clone",
        "cmp_restyle": "Own-ad restyle", "cmp_presenters": "Generated presenters", "cmp_twins": "Twins (own face and voice)",
        "cmp_premium_presenter": "Premium presenter tier", "per_brand": "{n} per brand", "unlimited": "no fixed limit (fair use)",
        "cmp_agent": "Agent credits a month (house)", "cmp_maxim": "Agent Maxim tier", "cmp_daily": "Agent daily card with the council’s note",
        "scroll_hint": "Scroll the table sideways to see every plan.",
    },
    "ro": {
        "controls": "Afișarea prețurilor", "billing": "Perioada de facturare", "monthly": "Lunar", "annual": "Anual",
        "save": "economisiți până la {pct}%", "country": "Țara dumneavoastră",
        "business": "Client persoană juridică: afișați prețurile fără TVA", "apply": "Actualizați prețurile",
        "incl": "Prețurile includ TVA de {rate}% ({country}).",
        "excl": ("Prețurile nu includ TVA. Cu un cod de TVA valabil dintr-o altă țară a UE se aplică taxarea "
                 "inversă; firmele din Cipru plătesc TVA de {cy_rate}%."),
        "checkout": "Suma finală se calculează la plată, pe baza adresei de facturare și a codului de TVA.",
        "tax_incl": "cu TVA", "tax_excl": "fără TVA", "per_month": "/ lună",
        "billed_month": "facturat lunar", "billed_year": "{amount} facturat o dată pe an",
        "free_price_note": "Nu este nevoie de card",
        "free": "Gratuit", "credits_month": "Credite pe lună", "credits_once": "Credite (o singură dată)",
        "publishes": "Publicări pe lună", "brands": "Branduri", "seats": "Locuri", "video": "Video",
        "byo": "Chei API proprii", "byo_val": "până la {n} credite / lună", "watermark": "Filigran",
        "yes": "Da", "no": "Nu", "trial_badge": "Probă gratuită de {d} zile",
        "cta_free": "Începeți gratuit", "cta_trial": "Începeți proba de {d} zile", "cta_choose": "Alegeți {plan}",
        "ent_text": "Preț și limite personalizate, stabilite prin contract.", "ent_cta": "Contactați-ne",
        "ent_sub": "Pentru echipe și agenții mai mari, care au nevoie de limite peste Agency Pro.",
        "trial_terms": ("Probă gratuită: doar pentru {plans}, {d} zile, o singură dată pe cont și numai dacă "
                        "contul nu a avut niciodată un abonament. Este necesar un card. Dacă nu anulați înainte "
                        "de sfârșitul probei, planul începe și se facturează; fără o metodă de plată salvată, "
                        "proba se anulează."),
        "annual_terms": ("Planurile anuale se plătesc o dată pe an. Creditele și publicările rămân o alocare "
                         "lunară, reînnoită în fiecare lună."),
        "period_terms": ("Creditele și publicările nefolosite din plan se resetează la sfârșitul fiecărei "
                         "perioade; cele cumpărate se reportează și nu expiră cât timp contul este activ. Puteți "
                         "anula oricând din Facturare; planul rămâne activ până la sfârșitul perioadei plătite."),
        "addons_h": "Pachete de credite și suplimente", "one_time": "o singură dată",
        "recurring": "pe lună, recurent",
        "pack": "{n} credite", "pub_pack": "+{n} publicări", "extra_brand": "Brand suplimentar",
        "extra_seat": "Loc suplimentar",
        "addons_note": "Brandurile și locurile suplimentare necesită un plan plătit.",
        "weights_h": "Ce primiți pentru un credit", "weights_cap": "Credite consumate pe element",
        "w_item": "Element", "w_credits": "Credite",
        "w_copy": "Texte publicitare și descrieri", "w_img_standard": "Imagine, standard",
        "w_img_premium": "Imagine, premium", "w_img_4k": "Imagine, 4K",
        "w_vid_motion": "Video, grafică animată (imagini și text, fără filmări AI)",
        "w_vid_draft": "Video, schiță", "w_vid_standard": "Video, standard", "w_vid_premium": "Video, premium",
        "w_vid_4k": "Video, 4K", "w_free": "gratuit",
        "w_note": ("Video se taxează pe fiecare bloc de {s} secunde început și poate dura între {min} și {max} "
                   "de secunde. Planul Gratuit nu include video."),
        "cmp_h": "Ce include fiecare plan", "cmp_cap": "Comparație între planuri: limite și funcții incluse",
        "cmp_feature": "Funcție", "by_contract": "prin contract",
        "cmp_paid_meta": "Reclame plătite pe Meta (Facebook, Instagram)",
        "cmp_agency": "Spații de lucru pentru clienți, aprobări, white-label",
        "cmp_api": "API REST și server MCP",
        "cmp_trial": "Probă gratuită", "cmp_trial_val": "{d} zile",
        "w_img_cartoon": "Imagine, stil desen animat",
        "w_img_remix": "Remix de reclamă statică (după o reclamă de referință)",
        "w_vid_clone": "Clonă de reclamă video, 720p", "w_vid_clone_hd": "Clonă de reclamă video, 1080p",
        "w_vid_restyle": "Restilizarea reclamei proprii, 720p", "w_vid_restyle_hd": "Restilizarea reclamei proprii, 1080p",
        "w_cast_mascot": "Fișă de mascotă a brandului (o singură dată)",
        "w_cast_presenter": "Casting de prezentator (o singură dată)",
        "w_img_look": "Look pentru geamăn (ținută sau decor)", "w_vid_broll": "Cadru B-roll într-un clip cu geamăn (5 s)",
        "w_avatar_economy": "Filmare geamăn, economic (per 15 s)", "w_avatar_standard": "Filmare geamăn, standard (per 15 s)",
        "w_avatar_premium": "Filmare geamăn, premium (per 15 s)", "w_speech_economy": "Voce geamăn (per 1.000 de caractere)",
        "w_speech_premium": "Voce geamăn, clonă HD (per 1.000 de caractere)", "w_clone_economy": "Voce instant (o singură dată)",
        "w_clone_premium": "Clonă de voce HD (o singură dată)",
        "w_presenter_note": ("Un spot cu prezentator se taxează la tariful video standard; nivelul premium pentru "
                             "prezentatori, la tariful premium."),
        "cmp_cartoon": "Stil desen animat", "cmp_cartoon_trial": "{n} imagini cu filigran",
        "cmp_mascots": "Mascote de brand", "cmp_remix": "Remix de reclamă statică", "cmp_clone": "Clonă de reclamă video",
        "cmp_restyle": "Restilizarea reclamei proprii", "cmp_presenters": "Prezentatori generați", "cmp_twins": "Gemeni digitali (fața și vocea ta)",
        "cmp_premium_presenter": "Nivel premium pentru prezentatori", "per_brand": "{n} pe brand",
        "unlimited": "fără limită fixă (utilizare rezonabilă)",
        "cmp_agent": "Credite de Agent pe lună (din partea casei)", "cmp_maxim": "Nivelul Maxim al Agentului", "cmp_daily": "Cardul zilnic al Agentului cu nota consiliului",
        "scroll_hint": "Derulați tabelul lateral pentru a vedea toate planurile.",
    },
    "el": {
        "controls": "Εμφάνιση τιμών", "billing": "Περίοδος χρέωσης", "monthly": "Μηνιαία", "annual": "Ετήσια",
        "save": "εξοικονόμηση έως {pct}%", "country": "Η χώρα σας",
        "business": "Επαγγελματίας πελάτης: εμφάνιση τιμών χωρίς ΦΠΑ", "apply": "Ενημέρωση τιμών",
        "incl": "Οι τιμές περιλαμβάνουν ΦΠΑ {rate}% ({country}).",
        "excl": ("Οι τιμές δεν περιλαμβάνουν ΦΠΑ. Με έγκυρο αριθμό ΦΠΑ άλλης χώρας της ΕΕ ισχύει η αντίστροφη "
                 "επιβάρυνση· οι επιχειρήσεις στην Κύπρο καταβάλλουν ΦΠΑ {cy_rate}%."),
        "checkout": ("Το τελικό ποσό υπολογίζεται κατά την πληρωμή, με βάση τη διεύθυνση χρέωσης και τον "
                     "αριθμό ΦΠΑ σας."),
        "tax_incl": "με ΦΠΑ", "tax_excl": "χωρίς ΦΠΑ", "per_month": "/ μήνα",
        "billed_month": "χρέωση κάθε μήνα", "billed_year": "{amount} με μία χρέωση τον χρόνο",
        "free_price_note": "Χωρίς κάρτα",
        "free": "Δωρεάν", "credits_month": "Μονάδες ανά μήνα", "credits_once": "Μονάδες (εφάπαξ)",
        "publishes": "Δημοσιεύσεις ανά μήνα", "brands": "Μάρκες", "seats": "Θέσεις", "video": "Βίντεο",
        "byo": "Δικά σας κλειδιά API", "byo_val": "έως {n} μονάδες / μήνα", "watermark": "Υδατογράφημα",
        "yes": "Ναι", "no": "Όχι", "trial_badge": "Δωρεάν δοκιμή {d} ημερών",
        "cta_free": "Ξεκινήστε δωρεάν", "cta_trial": "Δοκιμή {d} ημερών", "cta_choose": "Επιλογή {plan}",
        "ent_text": "Προσαρμοσμένη τιμή και όρια, βάσει σύμβασης.", "ent_cta": "Επικοινωνήστε μαζί μας",
        "ent_sub": "Για μεγαλύτερες ομάδες και πρακτορεία που χρειάζονται όρια πέρα από το Agency Pro.",
        "trial_terms": ("Δωρεάν δοκιμή: μόνο για {plans}, {d} ημέρες, μία φορά ανά λογαριασμό και μόνο αν ο "
                        "λογαριασμός δεν είχε ποτέ συνδρομή. Απαιτείται κάρτα. Αν δεν ακυρώσετε πριν λήξει η "
                        "δοκιμή, το πρόγραμμα ξεκινά και χρεώνεται· χωρίς αποθηκευμένο τρόπο πληρωμής "
                        "ακυρώνεται."),
        "annual_terms": ("Τα ετήσια προγράμματα πληρώνονται μία φορά τον χρόνο. Οι μονάδες και οι δημοσιεύσεις "
                         "παραμένουν μηνιαίο όριο που ανανεώνεται κάθε μήνα."),
        "period_terms": ("Οι αχρησιμοποίητες μονάδες και δημοσιεύσεις του προγράμματος μηδενίζονται στο τέλος "
                         "κάθε περιόδου· όσες αγοράζετε μεταφέρονται και δεν λήγουν όσο ο λογαριασμός είναι "
                         "ενεργός. Μπορείτε να ακυρώσετε οποτεδήποτε από τη Χρέωση· το πρόγραμμα παραμένει "
                         "ενεργό έως το τέλος της περιόδου που έχετε πληρώσει."),
        "addons_h": "Πακέτα μονάδων και πρόσθετα", "one_time": "εφάπαξ", "recurring": "ανά μήνα, επαναλαμβανόμενα",
        "pack": "{n} μονάδες", "pub_pack": "+{n} δημοσιεύσεις", "extra_brand": "Επιπλέον μάρκα",
        "extra_seat": "Επιπλέον θέση",
        "addons_note": "Οι επιπλέον μάρκες και θέσεις απαιτούν πρόγραμμα επί πληρωμή.",
        "weights_h": "Τι αντιστοιχεί σε μία μονάδα", "weights_cap": "Μονάδες ανά στοιχείο",
        "w_item": "Στοιχείο", "w_credits": "Μονάδες",
        "w_copy": "Διαφημιστικά κείμενα και λεζάντες", "w_img_standard": "Εικόνα, τυπική",
        "w_img_premium": "Εικόνα, premium", "w_img_4k": "Εικόνα, 4K",
        "w_vid_motion": "Βίντεο, κινούμενα γραφικά (εικόνες και κείμενο, χωρίς πλάνα AI)",
        "w_vid_draft": "Βίντεο, πρόχειρο", "w_vid_standard": "Βίντεο, τυπικό", "w_vid_premium": "Βίντεο, premium",
        "w_vid_4k": "Βίντεο, 4K", "w_free": "δωρεάν",
        "w_note": ("Το βίντεο χρεώνεται ανά μπλοκ {s} δευτερολέπτων που ξεκινά και μπορεί να διαρκεί από {min} "
                   "έως {max} δευτερόλεπτα. Το Δωρεάν πρόγραμμα δεν περιλαμβάνει βίντεο."),
        "cmp_h": "Τι περιλαμβάνει κάθε πρόγραμμα", "cmp_cap": "Σύγκριση προγραμμάτων: όρια και λειτουργίες",
        "cmp_feature": "Λειτουργία", "by_contract": "βάσει σύμβασης",
        "cmp_paid_meta": "Πληρωμένες διαφημίσεις στη Meta (Facebook, Instagram)",
        "cmp_agency": "Χώροι εργασίας πελατών, εγκρίσεις, white-label",
        "cmp_api": "REST API και διακομιστής MCP",
        "cmp_trial": "Δωρεάν δοκιμή", "cmp_trial_val": "{d} ημέρες",
        "w_img_cartoon": "Εικόνα, στιλ καρτούν",
        "w_img_remix": "Remix στατικής διαφήμισης (από διαφήμιση αναφοράς)",
        "w_vid_clone": "Κλώνος διαφήμισης βίντεο, 720p", "w_vid_clone_hd": "Κλώνος διαφήμισης βίντεο, 1080p",
        "w_vid_restyle": "Ανανέωση ύφους δικής σας διαφήμισης, 720p",
        "w_vid_restyle_hd": "Ανανέωση ύφους δικής σας διαφήμισης, 1080p",
        "w_cast_mascot": "Φύλλο μασκότ της μάρκας (εφάπαξ)", "w_cast_presenter": "Casting παρουσιαστή (εφάπαξ)",
        "w_img_look": "Εμφάνιση ειδώλου (ντύσιμο ή σκηνικό)", "w_vid_broll": "Πλάνο B-roll σε κλιπ ειδώλου (5 δευτ.)",
        "w_avatar_economy": "Πλάνα ειδώλου, οικονομικό (ανά 15 δευτ.)", "w_avatar_standard": "Πλάνα ειδώλου, τυπικό (ανά 15 δευτ.)",
        "w_avatar_premium": "Πλάνα ειδώλου, premium (ανά 15 δευτ.)", "w_speech_economy": "Φωνή ειδώλου (ανά 1.000 χαρακτήρες)",
        "w_speech_premium": "Φωνή ειδώλου, κλώνος HD (ανά 1.000 χαρακτήρες)", "w_clone_economy": "Άμεση φωνή (εφάπαξ)",
        "w_clone_premium": "Κλώνος φωνής HD (εφάπαξ)",
        "w_presenter_note": ("Ένα σποτ με παρουσιαστή χρεώνεται με την τυπική τιμή βίντεο· το premium επίπεδο "
                             "παρουσιαστών με την τιμή premium."),
        "cmp_cartoon": "Στιλ καρτούν", "cmp_cartoon_trial": "{n} εικόνες με υδατογράφημα",
        "cmp_mascots": "Μασκότ μάρκας", "cmp_remix": "Remix στατικής διαφήμισης",
        "cmp_clone": "Κλώνος διαφήμισης βίντεο", "cmp_restyle": "Ανανέωση ύφους δικής σας διαφήμισης",
        "cmp_presenters": "Παραγόμενοι παρουσιαστές", "cmp_premium_presenter": "Premium επίπεδο παρουσιαστών", "cmp_twins": "Ψηφιακά είδωλα (το πρόσωπο και η φωνή σας)",
        "per_brand": "{n} ανά μάρκα", "unlimited": "χωρίς σταθερό όριο (εύλογη χρήση)",
        "cmp_agent": "Μονάδες Πράκτορα ανά μήνα (από το σπίτι)", "cmp_maxim": "Επίπεδο Maxim του Πράκτορα", "cmp_daily": "Ημερήσια κάρτα Πράκτορα με σημείωμα του συμβουλίου",
        "scroll_hint": "Κυλήστε τον πίνακα οριζόντια για να δείτε όλα τα προγράμματα.",
    },
    "fr": {
        "controls": "Affichage des prix", "billing": "Période de facturation", "monthly": "Mensuel",
        "annual": "Annuel", "save": "jusqu'à {pct} % d'économie", "country": "Votre pays",
        "business": "Client professionnel : afficher les prix HT", "apply": "Mettre à jour les prix",
        "incl": "Prix TTC, TVA de {rate} % incluse ({country}).",
        "excl": ("Prix HT. Avec un numéro de TVA valide d'un autre pays de l'UE, l'autoliquidation s'applique ; "
                 "les entreprises établies à Chypre paient une TVA de {cy_rate} %."),
        "checkout": ("Le montant final est calculé lors du paiement, d'après votre adresse de facturation et "
                     "votre numéro de TVA."),
        "tax_incl": "TTC", "tax_excl": "HT", "per_month": "/ mois",
        "billed_month": "facturé chaque mois", "billed_year": "{amount} facturés une fois par an",
        "free_price_note": "Sans carte bancaire",
        "free": "Gratuit", "credits_month": "Crédits par mois", "credits_once": "Crédits (une seule fois)",
        "publishes": "Publications par mois", "brands": "Marques", "seats": "Utilisateurs", "video": "Vidéo",
        "byo": "Vos propres clés API", "byo_val": "jusqu'à {n} crédits / mois", "watermark": "Filigrane",
        "yes": "Oui", "no": "Non", "trial_badge": "Essai gratuit de {d} jours",
        "cta_free": "Commencer gratuitement", "cta_trial": "Essai de {d} jours", "cta_choose": "Choisir {plan}",
        "ent_text": "Prix et limites sur mesure, fixés par contrat.", "ent_cta": "Nous contacter",
        "ent_sub": "Pour les équipes et agences plus grandes qui ont besoin de limites au-delà d'Agency Pro.",
        "trial_terms": ("Essai gratuit : uniquement {plans}, {d} jours, une fois par compte et seulement si le "
                        "compte n'a jamais eu d'abonnement. Une carte est requise. Sans résiliation avant la fin "
                        "de l'essai, l'offre démarre et est facturée ; sans moyen de paiement enregistré, "
                        "l'essai est annulé."),
        "annual_terms": ("Les offres annuelles se paient une fois par an. Les crédits et les publications restent "
                         "une allocation mensuelle, renouvelée chaque mois."),
        "period_terms": ("Les crédits et publications inclus non utilisés sont remis à zéro à la fin de chaque "
                         "période ; ceux que vous achetez sont reportés et n'expirent pas tant que le compte est "
                         "actif. Résiliation à tout moment dans Facturation ; l'offre reste active jusqu'à la fin "
                         "de la période payée."),
        "addons_h": "Packs de crédits et options", "one_time": "paiement unique",
        "recurring": "par mois, récurrent",
        "pack": "{n} crédits", "pub_pack": "+{n} publications", "extra_brand": "Marque supplémentaire",
        "extra_seat": "Utilisateur supplémentaire",
        "addons_note": "Les marques et utilisateurs supplémentaires nécessitent une offre payante.",
        "weights_h": "Ce que vaut un crédit", "weights_cap": "Crédits décomptés par élément",
        "w_item": "Élément", "w_credits": "Crédits",
        "w_copy": "Textes publicitaires et légendes", "w_img_standard": "Image, standard",
        "w_img_premium": "Image, premium", "w_img_4k": "Image, 4K",
        "w_vid_motion": "Vidéo, animation graphique (images fixes et texte, sans séquences IA)",
        "w_vid_draft": "Vidéo, brouillon", "w_vid_standard": "Vidéo, standard", "w_vid_premium": "Vidéo, premium",
        "w_vid_4k": "Vidéo, 4K", "w_free": "gratuit",
        "w_note": ("La vidéo est décomptée par tranche de {s} secondes commencée et peut durer de {min} à {max} "
                   "secondes. L'offre Gratuit n'inclut pas la vidéo."),
        "cmp_h": "Ce que comprend chaque offre", "cmp_cap": "Comparatif des offres : limites et fonctions incluses",
        "cmp_feature": "Fonction", "by_contract": "par contrat",
        "cmp_paid_meta": "Publicités payantes sur Meta (Facebook, Instagram)",
        "cmp_agency": "Espaces clients, validations, marque blanche",
        "cmp_api": "API REST et serveur MCP",
        "cmp_trial": "Essai gratuit", "cmp_trial_val": "{d} jours",
        "w_img_cartoon": "Image, style dessin animé",
        "w_img_remix": "Remix d'annonce statique (d'après une annonce de référence)",
        "w_vid_clone": "Clone d'annonce vidéo, 720p", "w_vid_clone_hd": "Clone d'annonce vidéo, 1080p",
        "w_vid_restyle": "Relooking de votre propre annonce, 720p",
        "w_vid_restyle_hd": "Relooking de votre propre annonce, 1080p",
        "w_cast_mascot": "Planche de mascotte de marque (une seule fois)",
        "w_cast_presenter": "Casting de présentateur (une seule fois)",
        "w_img_look": "Look du jumeau (tenue ou décor)", "w_vid_broll": "Plan de coupe B-roll dans un clip du jumeau (5 s)",
        "w_avatar_economy": "Images du jumeau, économique (par 15 s)", "w_avatar_standard": "Images du jumeau, standard (par 15 s)",
        "w_avatar_premium": "Images du jumeau, premium (par 15 s)", "w_speech_economy": "Voix du jumeau (par 1 000 caractères)",
        "w_speech_premium": "Voix du jumeau, clone HD (par 1 000 caractères)", "w_clone_economy": "Voix instantanée (une seule fois)",
        "w_clone_premium": "Clone de voix HD (une seule fois)",
        "w_presenter_note": ("Un spot avec présentateur est décompté au tarif vidéo standard ; le niveau "
                             "présentateur premium, au tarif premium."),
        "cmp_cartoon": "Style dessin animé", "cmp_cartoon_trial": "{n} visuels filigranés",
        "cmp_mascots": "Mascottes de marque", "cmp_remix": "Remix d'annonce statique",
        "cmp_clone": "Clone d'annonce vidéo", "cmp_restyle": "Relooking de votre propre annonce",
        "cmp_presenters": "Présentateurs générés", "cmp_premium_presenter": "Niveau présentateur premium", "cmp_twins": "Jumeaux (votre visage et votre voix)",
        "per_brand": "{n} par marque", "unlimited": "sans limite fixe (usage raisonnable)",
        "cmp_agent": "Crédits Agent par mois (offerts)", "cmp_maxim": "Niveau Maxim de l’Agent", "cmp_daily": "Carte quotidienne de l’Agent avec la note du conseil",
        "scroll_hint": "Faites défiler le tableau horizontalement pour voir toutes les offres.",
    },
    "de": {
        "controls": "Preisanzeige", "billing": "Abrechnungszeitraum", "monthly": "Monatlich", "annual": "Jährlich",
        "save": "bis zu {pct} % sparen", "country": "Ihr Land",
        "business": "Geschäftskunde: Preise ohne MwSt. anzeigen", "apply": "Preise aktualisieren",
        "incl": "Preise inkl. {rate} % MwSt. ({country}).",
        "excl": ("Preise ohne MwSt. Mit einer gültigen USt-IdNr. aus einem anderen EU-Land gilt das "
                 "Reverse-Charge-Verfahren; Unternehmen in Zypern zahlen {cy_rate} % MwSt."),
        "checkout": "Der Endbetrag wird beim Bezahlen anhand Ihrer Rechnungsadresse und USt-IdNr. berechnet.",
        "tax_incl": "inkl. MwSt.", "tax_excl": "zzgl. MwSt.", "per_month": "/ Monat",
        "billed_month": "monatliche Abrechnung", "billed_year": "{amount} einmal jährlich abgerechnet",
        "free_price_note": "Keine Karte nötig",
        "free": "Kostenlos", "credits_month": "Credits pro Monat", "credits_once": "Credits (einmalig)",
        "publishes": "Veröffentlichungen pro Monat", "brands": "Marken", "seats": "Plätze", "video": "Video",
        "byo": "Eigene API-Schlüssel", "byo_val": "bis zu {n} Credits / Monat", "watermark": "Wasserzeichen",
        "yes": "Ja", "no": "Nein", "trial_badge": "{d} Tage kostenlos testen",
        "cta_free": "Kostenlos starten", "cta_trial": "{d} Tage testen", "cta_choose": "{plan} wählen",
        "ent_text": "Individueller Preis und individuelle Limits, vertraglich vereinbart.", "ent_cta": "Kontakt",
        "ent_sub": "Für größere Teams und Agenturen, die Limits über Agency Pro hinaus benötigen.",
        "trial_terms": ("Kostenloser Test: nur {plans}, {d} Tage, einmal pro Konto und nur, wenn das Konto noch "
                        "nie ein Abonnement hatte. Eine Karte ist erforderlich. Wenn Sie nicht vor Ablauf "
                        "kündigen, beginnt der Tarif und wird berechnet; ohne hinterlegte Zahlungsmethode endet "
                        "der Test automatisch."),
        "annual_terms": ("Jahrestarife werden einmal jährlich bezahlt. Credits und Veröffentlichungen bleiben ein "
                         "monatliches Kontingent, das sich jeden Monat erneuert."),
        "period_terms": ("Nicht genutzte Credits und Veröffentlichungen des Tarifs verfallen am Ende jedes "
                         "Zeitraums; gekaufte werden übertragen und verfallen nicht, solange das Konto aktiv ist. "
                         "Sie können jederzeit unter Abrechnung kündigen; der Tarif bleibt bis zum Ende des "
                         "bezahlten Zeitraums aktiv."),
        "addons_h": "Credit-Pakete und Zusatzoptionen", "one_time": "einmalig", "recurring": "pro Monat, wiederkehrend",
        "pack": "{n} Credits", "pub_pack": "+{n} Veröffentlichungen", "extra_brand": "Zusätzliche Marke",
        "extra_seat": "Zusätzlicher Platz",
        "addons_note": "Zusätzliche Marken und Plätze setzen einen kostenpflichtigen Tarif voraus.",
        "weights_h": "Was ein Credit bringt", "weights_cap": "Verbrauchte Credits pro Element",
        "w_item": "Element", "w_credits": "Credits",
        "w_copy": "Werbetexte und Bildunterschriften", "w_img_standard": "Bild, Standard",
        "w_img_premium": "Bild, Premium", "w_img_4k": "Bild, 4K",
        "w_vid_motion": "Video, Motion Graphic (Standbilder und Text, kein KI-Filmmaterial)",
        "w_vid_draft": "Video, Entwurf", "w_vid_standard": "Video, Standard", "w_vid_premium": "Video, Premium",
        "w_vid_4k": "Video, 4K", "w_free": "kostenlos",
        "w_note": ("Video wird pro angefangenem {s}-Sekunden-Block berechnet und kann {min} bis {max} Sekunden "
                   "lang sein. Im kostenlosen Tarif ist kein Video enthalten."),
        "cmp_h": "Was jeder Tarif enthält", "cmp_cap": "Tarifvergleich: enthaltene Limits und Funktionen",
        "cmp_feature": "Funktion", "by_contract": "laut Vertrag",
        "cmp_paid_meta": "Bezahlte Anzeigen auf Meta (Facebook, Instagram)",
        "cmp_agency": "Kunden-Workspaces, Freigaben, White-Label",
        "cmp_api": "REST-API und MCP-Server",
        "cmp_trial": "Kostenloser Test", "cmp_trial_val": "{d} Tage",
        "w_img_cartoon": "Bild, Cartoon-Stil",
        "w_img_remix": "Remix einer statischen Anzeige (nach einer Referenzanzeige)",
        "w_vid_clone": "Klon einer Videoanzeige, 720p", "w_vid_clone_hd": "Klon einer Videoanzeige, 1080p",
        "w_vid_restyle": "Neuer Look für Ihre eigene Anzeige, 720p",
        "w_vid_restyle_hd": "Neuer Look für Ihre eigene Anzeige, 1080p",
        "w_cast_mascot": "Marken-Maskottchen-Bogen (einmalig)", "w_cast_presenter": "Presenter-Casting (einmalig)",
        "w_img_look": "Zwillings-Look (Outfit oder Umgebung)", "w_vid_broll": "B-Roll-Zwischenschnitt in einem Zwillingsclip (5 s)",
        "w_avatar_economy": "Zwillingsaufnahmen, Economy (je 15 s)", "w_avatar_standard": "Zwillingsaufnahmen, Standard (je 15 s)",
        "w_avatar_premium": "Zwillingsaufnahmen, Premium (je 15 s)", "w_speech_economy": "Zwillingsstimme (je 1.000 Zeichen)",
        "w_speech_premium": "Zwillingsstimme, HD-Klon (je 1.000 Zeichen)", "w_clone_economy": "Sofortstimme (einmalig)",
        "w_clone_premium": "HD-Stimmklon (einmalig)",
        "w_presenter_note": ("Ein Presenter-Spot wird zum Standard-Videotarif berechnet, die "
                             "Premium-Presenter-Stufe zum Premium-Tarif."),
        "cmp_cartoon": "Cartoon-Stil", "cmp_cartoon_trial": "{n} Bilder mit Wasserzeichen",
        "cmp_mascots": "Marken-Maskottchen", "cmp_remix": "Remix statischer Anzeigen",
        "cmp_clone": "Klon einer Videoanzeige", "cmp_restyle": "Neuer Look für eigene Anzeigen",
        "cmp_presenters": "Generierte Presenter", "cmp_premium_presenter": "Premium-Presenter-Stufe", "cmp_twins": "Zwillinge (eigenes Gesicht und eigene Stimme)",
        "per_brand": "{n} pro Marke", "unlimited": "ohne feste Grenze (Fair Use)",
        "cmp_agent": "Agent-Credits pro Monat (vom Haus)", "cmp_maxim": "Maxim-Stufe des Agenten", "cmp_daily": "Tageskarte des Agenten mit Notiz des Rats",
        "scroll_hint": "Scrollen Sie die Tabelle seitlich, um alle Tarife zu sehen.",
    },
}

INTERVALS = ("month", "year")
TAX_MODES = ("incl", "excl")


# --------------------------------------------------------------------------- #
# formatting (mirrored exactly by /static/landing-pricing.js)
# --------------------------------------------------------------------------- #
_GROUP = {"en": ",", "ro": ".", "el": ".", "fr": " ", "de": "."}
_DEC = {"en": ".", "ro": ",", "el": ",", "fr": ",", "de": ","}


def _lang(lang: Optional[str]) -> str:
    return lang if lang in LANGS else "en"


def fmt_int(n: int, lang: str = "en") -> str:
    """``1,400`` (en), ``1.400`` (ro/el/de), ``1 400`` (fr, narrow no-break space)."""
    lang = _lang(lang)
    s = str(abs(int(n)))
    parts = []
    while len(s) > 3:
        parts.insert(0, s[-3:])
        s = s[:-3]
    parts.insert(0, s)
    return ("-" if int(n) < 0 else "") + _GROUP[lang].join(parts)


def money(cents: int, lang: str = "en") -> str:
    """EUR from integer cents: decimals only when the amount has cents.
    ``€34.51`` (en) / ``34,51 €`` (ro, el, fr, de; no-break space before €)."""
    lang = _lang(lang)
    c = int(cents)
    whole, rest = divmod(abs(c), 100)
    num = fmt_int(whole, lang) + (f"{_DEC[lang]}{rest:02d}" if rest else "")
    sign = "-" if c < 0 else ""
    return f"{sign}€{num}" if lang == "en" else f"{sign}{num} €"


def rate_label(rate: Decimal, lang: str = "en") -> str:
    """``19`` / ``25.5`` (en) / ``25,5`` (others)."""
    s = format(rate.normalize(), "f")
    return s.replace(".", _DEC[_lang(lang)])


# the percent sign as each language's status text ("incl") writes it: 19% / 19 % (no-break space)
_PCT = {"en": "{r}%", "ro": "{r}%", "el": "{r}%", "fr": "{r}\u00a0%", "de": "{r}\u00a0%"}


def pct_label(rate: Decimal, lang: str = "en") -> str:
    return _PCT[_lang(lang)].format(r=rate_label(rate, lang))


def country_name(code: str, lang: str = "en") -> str:
    return COUNTRY_NAMES[_lang(lang)].get(vat_rates.normalize(code), code)


def t(lang: str, key: str, **kw) -> str:
    s = PT.get(_lang(lang), PT["en"]).get(key) or PT["en"][key]
    return s.format(**kw) if kw else s


def display_amount(net_cents: int, tax: str, country: str) -> int:
    return int(net_cents) if tax == "excl" else vat_rates.gross(int(net_cents), country)


def gross_eur(net_eur, country: str) -> Optional[float]:
    """The VAT-inclusive EUR amount for a net EUR amount (``None`` stays ``None``), with
    the same cent rounding as the landing page (:func:`vat_rates.gross`)."""
    if net_eur is None:
        return None
    return vat_rates.gross(int(round(float(net_eur) * 100)), country) / 100


def studio_vat(country: Optional[str]) -> dict:
    """What the studio's Billing view needs to show prices the way the landing page does:
    the visitor's country and rate, and the landing's own VAT labels in every language
    (``incl`` / ``excl`` / ``checkout`` / ``business`` / ``tax_incl`` / ``tax_excl``).
    Consumers see the gross price for their country; the business view is net."""
    c = vat_rates.normalize(country)
    r = vat_rates.rate(c)
    text = {}
    for lang in LANGS:
        text[lang] = {
            "incl": t(lang, "incl", rate=rate_label(r, lang), country=country_name(c, lang)),
            "excl": t(lang, "excl", cy_rate=rate_label(vat_rates.rate("CY"), lang)),
            "checkout": t(lang, "checkout"), "business": t(lang, "business"),
            "tax_incl": t(lang, "tax_incl"), "tax_excl": t(lang, "tax_excl"),
        }
    return {"country": c, "rate": format(r.normalize(), "f"), "checked": vat_rates.CHECKED, "text": text}


# --------------------------------------------------------------------------- #
# catalog facts (all from code)
# --------------------------------------------------------------------------- #
def catalog() -> dict:
    """The pricing facts the page shows, from the catalog and the billing code."""
    from .. import apikeys, billing, clients, entitlements as ent
    from . import stripe_billing as sb

    items = sb.catalog_items()
    plans = []
    for p in billing.plans():
        key = p.get("plan")
        if key not in DISPLAY_PLANS and not p.get("custom"):
            continue
        row = dict(p)
        row["net_month"] = items.get(sb.plan_item(key, "month"), {}).get("amount", 0) if key != "free" else 0
        row["net_year"] = items.get(sb.plan_item(key, "year"), {}).get("amount", 0) if key != "free" else 0
        row["net_year_month"] = row["net_year"] // 12 if row["net_year"] else 0
        row["agency"] = key in clients.AGENCY_PLANS
        row["api"] = key in apikeys.API_PLANS
        plans.append(row)
    savings = [1 - (p["net_year"] / (12 * p["net_month"])) for p in plans if p.get("net_month") and p.get("net_year")]
    addons = []
    for k, a in ent.ADDONS.items():
        item = items.get(sb.addon_item(k)) or {}
        addons.append({"addon": k, "grants": a["grants"], "qty": a["qty"],
                       "net": int(item.get("amount") or round(a["price_eur"] * 100)),
                       "recurring": bool(item.get("recurring"))})
    days = sb._trial_days()
    return {"plans": plans, "addons": addons, "trial_days": days,
            "trial_plans": [p for p in sb.TRIAL_PLANS] if days else [],
            "save_pct": int(max(savings) * 100) if savings else 0,
            "weights": ent.CREDIT_WEIGHTS, "video_block_s": ent.VIDEO_BLOCK_SECONDS}


def video_bounds() -> tuple[int, int]:
    """Allowed video length in seconds (the request schema's bounds)."""
    try:
        from ..api.schemas import VideoRequest

        f = VideoRequest.model_fields["duration"]
        lo = hi = None
        for m in f.metadata:
            lo = getattr(m, "ge", lo) if getattr(m, "ge", None) is not None else lo
            hi = getattr(m, "le", hi) if getattr(m, "le", None) is not None else hi
        return int(lo or 1), int(hi or 60)
    except Exception:
        return 1, 60


def plan_name(p: dict, lang: str) -> str:
    return t(lang, "free") if p.get("plan") == "free" else str(p.get("name") or p.get("plan"))


# --------------------------------------------------------------------------- #
# HTML
# --------------------------------------------------------------------------- #
def _e(s) -> str:
    return escape(str(s), quote=True)


def _sort_key(name: str) -> str:
    """Alphabetical order ignoring diacritics (Österreich sorts with O, Țările with T)."""
    import unicodedata

    return "".join(ch for ch in unicodedata.normalize("NFD", name) if not unicodedata.combining(ch)).casefold()


def status_text(lang: str, tax: str, country: str) -> str:
    if tax == "excl":
        return t(lang, "excl", cy_rate=rate_label(vat_rates.rate("CY"), lang))
    return t(lang, "incl", rate=rate_label(vat_rates.rate(country), lang), country=country_name(country, lang))


def controls(lang: str, country: str, tax: str, interval: str, cat: dict) -> str:
    """The price-display form. Works without JavaScript (GET /?country=..&tax=..&billing=..)."""
    opts = []
    names = COUNTRY_NAMES[_lang(lang)]
    for code in sorted(vat_rates.EU_COUNTRIES, key=lambda c: _sort_key(names[c])):
        r = vat_rates.rate(code)
        sel = " selected" if code == country else ""
        opts.append(f'<option value="{code}" data-bp="{int(r * 100)}" data-rate="{_e(rate_label(r, lang))}" '
                    f'data-name="{_e(names[code])}"'
                    f'{sel}>{_e(names[code])} ({_e(pct_label(r, lang))})</option>')
    radios = []
    for iv in INTERVALS:
        chk = " checked" if iv == interval else ""
        label = t(lang, "monthly") if iv == "month" else t(lang, "annual")
        extra = (f' <span class="pr-save">{_e(t(lang, "save", pct=cat["save_pct"]))}</span>'
                 if iv == "year" and cat["save_pct"] else "")
        radios.append(f'<label class="pr-seg"><input type="radio" name="billing" value="{iv}"{chk}>'
                      f'<span>{_e(label)}{extra}</span></label>')
    biz = " checked" if tax == "excl" else ""
    return (
        f'<form class="pr-controls" id="pr-controls" method="get" action="/#pricing" '
        f'aria-label="{_e(t(lang, "controls"))}">'
        f'<input type="hidden" name="lang" value="{_e(_lang(lang))}">'
        f'<fieldset class="pr-period"><legend>{_e(t(lang, "billing"))}</legend>{"".join(radios)}</fieldset>'
        f'<div class="pr-country"><label for="pr-country">{_e(t(lang, "country"))}</label>'
        f'<select id="pr-country" name="country">{"".join(opts)}</select></div>'
        f'<div class="pr-biz"><input type="checkbox" id="pr-biz" name="tax" value="excl"{biz}>'
        f'<label for="pr-biz">{_e(t(lang, "business"))}</label></div>'
        f'<button type="submit" class="pr-apply">{_e(t(lang, "apply"))}</button>'
        f'</form>'
        f'<p class="pr-status" id="pr-status" role="status" aria-live="polite">'
        f'{_e(status_text(lang, tax, country))} {_e(t(lang, "checkout"))}</p>'
    )


def _price_block(p: dict, lang: str, tax: str, country: str, interval: str) -> str:
    m, y, ym = p["net_month"], p["net_year"], p["net_year_month"]
    shown = display_amount(ym if interval == "year" else m, tax, country)
    taxl = t(lang, "tax_excl" if tax == "excl" else "tax_incl")
    if p.get("plan") == "free":
        sub = t(lang, "free_price_note")
    elif interval == "year":
        sub = t(lang, "billed_year", amount=money(display_amount(y, tax, country), lang))
    else:
        sub = t(lang, "billed_month")
    return (
        f'<div class="pc-price" data-m="{m}" data-y="{y}" data-ym="{ym}">'
        f'<span class="pc-amt">{_e(money(shown, lang))}</span>'
        f' <span class="pc-per">{_e(t(lang, "per_month"))}</span>'
        f'<span class="pc-tax">{_e(taxl)}</span>'
        f'<span class="pc-sub">{_e(sub)}</span></div>'
    )


def plan_cards(lang: str, country: str, tax: str, interval: str, cat: Optional[dict] = None) -> str:
    cat = cat or catalog()
    lang = _lang(lang)
    days = cat["trial_days"]
    out = []
    for p in cat["plans"]:
        if p.get("custom"):
            continue
        key = p["plan"]
        name = plan_name(p, lang)
        free = key == "free"
        rows = [
            (t(lang, "credits_once" if p.get("credits_one_time") else "credits_month"), fmt_int(p["credits"], lang)),
            (t(lang, "publishes"), fmt_int(p["publishes"], lang)),
            (t(lang, "brands"), fmt_int(p["brands"], lang)),
            (t(lang, "seats"), fmt_int(p["seats"], lang)),
            (t(lang, "video"), t(lang, "yes" if p.get("video") else "no")),
            (t(lang, "byo"), t(lang, "byo_val", n=fmt_int(p["byo_gen_cap"], lang)) if p.get("byo") else t(lang, "no")),
            (t(lang, "watermark"), t(lang, "yes" if p.get("watermark") else "no")),
        ]
        dl = "".join(f"<div><dt>{_e(k)}</dt><dd>{_e(v)}</dd></div>" for k, v in rows)
        trial = days and key in cat["trial_plans"]
        badge = f'<p class="pc-badge">{_e(t(lang, "trial_badge", d=days))}</p>' if trial else ""
        if free:
            cta, cls = t(lang, "cta_free"), "btn ghost"
        elif trial:
            cta, cls = t(lang, "cta_trial", d=days), "btn pri"
        else:
            cta, cls = t(lang, "cta_choose", plan=name), "btn ghost"
        out.append(
            f'<article class="pc" data-plan="{_e(key)}" aria-labelledby="pc-{_e(key)}">'
            f'<h3 id="pc-{_e(key)}">{_e(name)}</h3>{badge}'
            f'{_price_block(p, lang, tax, country, interval)}'
            f'<dl class="pc-facts">{dl}</dl>'
            f'<a class="{cls}" href="/app">{_e(cta)}</a></article>')
    ent = next((p for p in cat["plans"] if p.get("custom")), None)
    if ent:
        from .. import company

        mail = f"mailto:{company.EMAIL}?subject=AdPilot%20Enterprise"
        out.append(
            f'<article class="pc pc-ent" data-plan="{_e(ent["plan"])}" aria-labelledby="pc-ent">'
            f'<div><h3 id="pc-ent">{_e(ent.get("name") or "Enterprise")}</h3>'
            f'<p>{_e(t(lang, "ent_text"))} {_e(t(lang, "ent_sub"))}</p></div>'
            f'<a class="btn ghost" href="{_e(mail)}">{_e(t(lang, "ent_cta"))}</a></article>')
    return "".join(out)


def terms_notes(lang: str, cat: Optional[dict] = None) -> str:
    cat = cat or catalog()
    names = {p["plan"]: plan_name(p, lang) for p in cat["plans"]}
    parts = []
    if cat["trial_days"] and cat["trial_plans"]:
        plans = " & ".join(names.get(k, k) for k in cat["trial_plans"])
        parts.append(t(lang, "trial_terms", plans=plans, d=cat["trial_days"]))
    parts += [t(lang, "annual_terms"), t(lang, "period_terms")]
    return "".join(f"<p>{_e(x)}</p>" for x in parts)


def addons_block(lang: str, country: str, tax: str, cat: Optional[dict] = None) -> str:
    cat = cat or catalog()
    lang = _lang(lang)
    rows = []
    for a in cat["addons"]:
        g = a["grants"]
        label = {"credits": t(lang, "pack", n=fmt_int(a["qty"], lang)),
                 "publishes": t(lang, "pub_pack", n=fmt_int(a["qty"], lang)),
                 "brands": t(lang, "extra_brand"), "seats": t(lang, "extra_seat")}.get(g, a["addon"])
        kind = t(lang, "recurring" if a["recurring"] else "one_time")
        rows.append(f'<li><span class="ad-name">{_e(label)}</span>'
                    f'<span class="ad-price" data-net="{a["net"]}">{_e(money(display_amount(a["net"], tax, country), lang))}</span>'
                    f'<span class="ad-kind">{_e(kind)}</span></li>')
    return (f'<h3>{_e(t(lang, "addons_h"))}</h3><ul class="addons">{"".join(rows)}</ul>'
            f'<p class="pr-small">{_e(t(lang, "addons_note"))}</p>')


def weights_table(lang: str, cat: Optional[dict] = None) -> str:
    cat = cat or catalog()
    lang = _lang(lang)
    w = cat["weights"]
    items = [("w_copy", w["copy"]["standard"])]
    items += [(f"w_img_{k}", v) for k, v in w["image"].items()]
    items += [(f"w_vid_{k}", v) for k, v in w["video"].items()]
    items += [(f"w_cast_{k}", v) for k, v in w.get("cast", {}).items()]
    for kind in ("avatar", "speech", "clone"):
        items += [(f"w_{kind}_{k}", v) for k, v in w.get(kind, {}).items()]
    rows = "".join(
        f'<tr><th scope="row">{_e(t(lang, k))}</th>'
        f'<td>{_e(fmt_int(v, lang) if v else t(lang, "w_free"))}</td></tr>' for k, v in items)
    lo, hi = video_bounds()
    return (f'<h3>{_e(t(lang, "weights_h"))}</h3>'
            f'<table class="wtable"><caption class="sr">{_e(t(lang, "weights_cap"))}</caption>'
            f'<thead><tr><th scope="col">{_e(t(lang, "w_item"))}</th><th scope="col">{_e(t(lang, "w_credits"))}</th>'
            f'</tr></thead><tbody>{rows}</tbody></table>'
            f'<p class="pr-small">{_e(t(lang, "w_note", s=cat["video_block_s"], min=lo, max=hi))} '
            f'{_e(t(lang, "w_presenter_note"))}</p>')


def compare_table(lang: str, cat: Optional[dict] = None) -> str:
    """The factual "what each plan includes" table (replaces the old benchmark table)."""
    cat = cat or catalog()
    lang = _lang(lang)
    plans = cat["plans"]
    yes, no = t(lang, "yes"), t(lang, "no")
    contract = t(lang, "by_contract")

    def num(p, k):
        return contract if p.get("custom") else fmt_int(p[k], lang)

    def credits(p):
        if p.get("custom"):
            return contract
        v = fmt_int(p["credits"], lang)
        return f'{v} ({t(lang, "one_time")})' if p.get("credits_one_time") else v

    def byo(p):
        if not p.get("byo"):
            return no
        return contract if p.get("custom") else t(lang, "byo_val", n=fmt_int(p["byo_gen_cap"], lang))

    def feat(p, key):
        return yes if (p.get("features") or {}).get(key) else no

    def count(p, key):
        """Cast characters per brand: unlimited / none / n per brand (custom: by contract)."""
        n = int((p.get("features") or {}).get(key) or 0)
        if p.get("custom"):
            return contract
        if n < 0:
            return t(lang, "unlimited")
        return no if n == 0 else t(lang, "per_brand", n=fmt_int(n, lang))

    def cartoon(p):
        f = p.get("features") or {}
        if not f.get("cartoon"):
            return no
        trial = int(f.get("cartoon_trial") or 0)
        return t(lang, "cmp_cartoon_trial", n=fmt_int(trial, lang)) if trial else yes

    days = cat["trial_days"]
    rows = [
        (t(lang, "credits_month"), credits),
        (t(lang, "publishes"), lambda p: num(p, "publishes")),
        (t(lang, "brands"), lambda p: num(p, "brands")),
        (t(lang, "seats"), lambda p: num(p, "seats")),
        (t(lang, "video"), lambda p: yes if p.get("video") else no),
        (t(lang, "cmp_cartoon"), cartoon),
        (t(lang, "cmp_mascots"), lambda p: count(p, "mascots")),
        (t(lang, "cmp_remix"), lambda p: feat(p, "remix")),
        (t(lang, "cmp_clone"), lambda p: feat(p, "clone")),
        (t(lang, "cmp_restyle"), lambda p: feat(p, "restyle")),
        (t(lang, "cmp_presenters"), lambda p: count(p, "presenters")),
        (t(lang, "cmp_premium_presenter"), lambda p: feat(p, "premium_presenter")),
        (t(lang, "cmp_twins"), lambda p: count(p, "twins")),
        (t(lang, "cmp_agent"), lambda p: contract if p.get("custom") else fmt_int(int((p.get("features") or {}).get("agent_credits") or 0), lang)),
        (t(lang, "cmp_maxim"), lambda p: feat(p, "agent_maxim")),
        (t(lang, "cmp_daily"), lambda p: feat(p, "agent_daily")),
        (t(lang, "byo"), byo),
        (t(lang, "watermark"), lambda p: yes if p.get("watermark") else no),
        (t(lang, "cmp_paid_meta"), lambda p: yes if "meta" in (p.get("paid_networks") or []) else no),
        (t(lang, "cmp_agency"), lambda p: yes if p.get("agency") else no),
        (t(lang, "cmp_api"), lambda p: yes if p.get("api") else no),
    ]
    if days:
        rows.append((t(lang, "cmp_trial"),
                     lambda p: t(lang, "cmp_trial_val", d=days) if p["plan"] in cat["trial_plans"] else no))
    head = "".join(f'<th scope="col">{_e(plan_name(p, lang))}</th>' for p in plans)
    body = "".join(
        f'<tr><th scope="row">{_e(label)}</th>' + "".join(f"<td>{_e(fn(p))}</td>" for p in plans) + "</tr>"
        for label, fn in rows)
    return (f'<h3 id="cmp-h">{_e(t(lang, "cmp_h"))}</h3>'
            f'<p class="pr-small pr-scrollhint">{_e(t(lang, "scroll_hint"))}</p>'
            f'<div class="tscroll" role="region" aria-labelledby="cmp-h" tabindex="0">'
            f'<table class="ctable"><caption class="sr">{_e(t(lang, "cmp_cap"))}</caption>'
            f'<thead><tr><th scope="col">{_e(t(lang, "cmp_feature"))}</th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def section(lang: str, country: str, tax: str, interval: str) -> str:
    """Everything inside the landing page's pricing section below its heading. Never
    raises: on an error the section is empty and the page still renders."""
    try:
        lang = _lang(lang)
        country = vat_rates.normalize(country)
        tax = tax if tax in TAX_MODES else "incl"
        interval = interval if interval in INTERVALS else "month"
        cat = catalog()
        templates = {
            "data-lang": lang,
            "data-t-incl": PT[lang]["incl"], "data-t-excl": status_text(lang, "excl", country),
            "data-t-checkout": t(lang, "checkout"),
            "data-t-year": PT[lang]["billed_year"], "data-t-month": t(lang, "billed_month"),
            "data-t-tincl": t(lang, "tax_incl"), "data-t-texcl": t(lang, "tax_excl"),
        }
        attrs = " ".join(f'{k}="{_e(v)}"' for k, v in templates.items())
        return (
            f'<div class="pricing" id="pricing-app" {attrs}>'
            f'{controls(lang, country, tax, interval, cat)}'
            f'<div class="pcards">{plan_cards(lang, country, tax, interval, cat)}</div>'
            f'<div class="pr-terms">{terms_notes(lang, cat)}</div>'
            f'<div class="pr-more"><div class="pr-addons">{addons_block(lang, country, tax, cat)}</div>'
            f'<div class="pr-weights">{weights_table(lang, cat)}</div></div>'
            f'{compare_table(lang, cat)}</div>'
        )
    except Exception:
        import logging

        logging.getLogger("adpilot.pricing_html").exception("pricing section failed")
        return ""


def offers(cat: Optional[dict] = None) -> list[dict]:
    """schema.org Offer objects (net EUR prices, VAT excluded) for the JSON-LD."""
    cat = cat or catalog()
    out = []
    for p in cat["plans"]:
        if p.get("custom"):
            continue
        out.append({
            "@type": "Offer", "name": str(p.get("name")), "price": f"{p['net_month'] / 100:.2f}",
            "priceCurrency": "EUR",
            "priceSpecification": {"@type": "UnitPriceSpecification", "price": f"{p['net_month'] / 100:.2f}",
                                   "priceCurrency": "EUR", "valueAddedTaxIncluded": False,
                                   **({"unitCode": "MON", "billingDuration": "P1M"} if p["net_month"] else {})},
        })
    return out
