"""Consumer-law texts shared by Checkout, the confirmation emails, the withdrawal
function and the terms: one copy per language (EN/RO/EL/FR/DE), so the checkout, the
emails and the public pages cannot say different things.

* :func:`checkout_submit` — the express request to start immediately and the
  consequence of withdrawing (Consumer Rights Directive 2011/83/EU Art. 14(3) and
  16(a): a digital SERVICE keeps the 14-day right of withdrawal until fully
  performed; the consumer then pays for what was used; CJEU C-234/25), plus the VAT
  sentence. Shown on the Stripe Checkout submit button.
* :func:`checkout_tos` — the text next to the terms checkbox (Markdown link).
* :func:`withdrawal_instructions` — the Annex I(A) model withdrawal instructions,
  adapted to a service contract, including the online-withdrawal sentence that
  Directive (EU) 2023/2673 added (instruction [3]).
* :func:`model_form` — the Annex I(B) model withdrawal form.

The model texts follow the wording of the Directive's annexes in each language;
everything here is part of the drafts that counsel still has to review (the pages say
so). All functions return plain text: callers escape before rendering HTML.
"""
from __future__ import annotations

from typing import Optional

from . import company

LOCALES = company.LOCALES


def norm_lang(lang: Optional[str]) -> str:
    """``en``/``ro``/``el``/``fr``/``de`` from a tag such as ``de-AT``; English otherwise."""
    code = str(lang or "").strip().lower().replace("_", "-").split("-", 1)[0]
    return code if code in LOCALES else "en"


# --------------------------------------------------------------------------- #
# Checkout
# --------------------------------------------------------------------------- #
_SUBMIT = {
    "en": ("By paying, you expressly ask {name} to start providing AdPilot immediately. As a consumer you "
           "keep your 14-day right of withdrawal: if you withdraw, you pay only for the period used and the "
           "credits consumed, and the rest is refunded. VAT is calculated at checkout for your country; "
           "businesses with a valid EU VAT ID are reverse-charged."),
    "ro": ("Prin plată, solicitați în mod expres ca {name} să înceapă imediat furnizarea AdPilot. Ca "
           "consumator, vă păstrați dreptul de retragere de 14 zile: dacă vă retrageți, plătiți doar perioada "
           "utilizată și creditele consumate, iar restul vă este rambursat. TVA-ul se calculează la plată pentru "
           "țara dumneavoastră; pentru firmele cu un cod de TVA UE valabil se aplică taxarea inversă."),
    "el": ("Με την πληρωμή ζητάτε ρητά από την {name} να ξεκινήσει αμέσως την παροχή του AdPilot. Ως "
           "καταναλωτής διατηρείτε το δικαίωμα υπαναχώρησης 14 ημερών: αν υπαναχωρήσετε, πληρώνετε μόνο το "
           "διάστημα που χρησιμοποιήσατε και τις μονάδες που καταναλώσατε, και το υπόλοιπο σας επιστρέφεται. "
           "Ο ΦΠΑ υπολογίζεται στο ταμείο για τη χώρα σας· για επιχειρήσεις με έγκυρο ενωσιακό ΑΦΜ ΦΠΑ "
           "εφαρμόζεται η αντίστροφη επιβάρυνση."),
    "fr": ("En payant, vous demandez expressément à {name} de commencer immédiatement la fourniture "
           "d'AdPilot. En tant que consommateur, vous conservez votre droit de rétractation de 14 jours : si "
           "vous vous rétractez, vous ne payez que la période utilisée et les crédits consommés, et le reste "
           "vous est remboursé. La TVA est calculée lors du paiement pour votre pays ; les entreprises "
           "disposant d'un numéro de TVA intracommunautaire valide relèvent de l'autoliquidation."),
    "de": ("Mit der Zahlung verlangen Sie ausdrücklich, dass {name} sofort mit der Bereitstellung von AdPilot "
           "beginnt. Als Verbraucher behalten Sie Ihr 14-tägiges Widerrufsrecht: Wenn Sie widerrufen, zahlen "
           "Sie nur den genutzten Zeitraum und die verbrauchten Credits; der Rest wird Ihnen erstattet. Die "
           "Umsatzsteuer wird an der Kasse für Ihr Land berechnet; für Unternehmen mit gültiger "
           "EU-USt-IdNr. gilt das Reverse-Charge-Verfahren."),
}

_TOS = {
    "en": "I agree to the [Terms of service]({url}) and have read the [Privacy policy]({privacy}).",
    "ro": "Sunt de acord cu [Termenii și condițiile]({url}) și am citit [Politica de confidențialitate]({privacy}).",
    "el": "Αποδέχομαι τους [Όρους χρήσης]({url}) και έχω διαβάσει την [Πολιτική απορρήτου]({privacy}).",
    "fr": ("J'accepte les [Conditions générales]({url}) et j'ai lu la "
           "[Politique de confidentialité]({privacy})."),
    "de": "Ich stimme den [AGB]({url}) zu und habe die [Datenschutzerklärung]({privacy}) gelesen.",
}


def checkout_submit(lang: Optional[str] = None) -> str:
    """The Checkout submit-button message (Stripe allows 1,200 characters)."""
    return _SUBMIT[norm_lang(lang)].format(name=company.NAME)


def checkout_tos(origin: str, lang: Optional[str] = None) -> str:
    """The text next to the Checkout terms checkbox, linking the terms in ``lang``."""
    lang = norm_lang(lang)
    o = origin.rstrip("/")
    return _TOS[lang].format(url=f"{o}/terms?lang={lang}", privacy=f"{o}/privacy?lang={lang}")


# --------------------------------------------------------------------------- #
# Model withdrawal instructions (Annex I(A)) and form (Annex I(B))
# --------------------------------------------------------------------------- #
_INSTR = {
    "en": {
        "title": "Right of withdrawal",
        "body": [
            "You have the right to withdraw from this contract within 14 days without giving any reason.",
            "The withdrawal period will expire after 14 days from the day of the conclusion of the contract.",
            "To exercise the right of withdrawal, you must inform us ({trader}) of your decision to withdraw "
            "from this contract by an unequivocal statement (e.g. a letter sent by post or an email). You may "
            "use the model withdrawal form below, but it is not obligatory.",
            "You can also exercise your right of withdrawal online at {url} (“{label}”). If you use this online "
            "feature, we will send you an acknowledgement of receipt of the withdrawal on a durable medium "
            "(e.g. by email), including its content and the date and time of its submission, without undue "
            "delay.",
            "To meet the withdrawal deadline, it is sufficient for you to send your communication concerning "
            "your exercise of the right of withdrawal before the withdrawal period has expired.",
        ],
        "effects_title": "Effects of withdrawal",
        "effects": [
            "If you withdraw from this contract, we shall reimburse to you all payments received from you, "
            "without undue delay and in any event not later than 14 days from the day on which we are informed "
            "about your decision to withdraw from this contract. We will carry out such reimbursement using the "
            "same means of payment as you used for the initial transaction, unless you have expressly agreed "
            "otherwise; in any event, you will not incur any fees as a result of such reimbursement.",
            "If you requested to begin the performance of services during the withdrawal period, you shall pay "
            "us an amount which is in proportion to what has been provided until you have communicated to us "
            "your withdrawal from this contract, in comparison with the full coverage of the contract. For a "
            "subscription this is the share of the billing period that has elapsed; for a credit pack it is the "
            "share of the pack's credits you have used. We deduct this amount from the reimbursement.",
        ],
    },
    "ro": {
        "title": "Dreptul de retragere",
        "body": [
            "Aveți dreptul de a vă retrage din prezentul contract în termen de 14 zile fără a preciza motivele.",
            "Perioada de retragere expiră după 14 zile de la ziua încheierii contractului.",
            "Pentru a vă exercita dreptul de retragere, trebuie să ne informați ({trader}) cu privire la "
            "decizia dumneavoastră de a vă retrage din prezentul contract printr-o declarație neechivocă (de "
            "exemplu, o scrisoare trimisă prin poștă sau un e-mail). Puteți utiliza modelul de formular de "
            "retragere de mai jos, dar acest lucru nu este obligatoriu.",
            "Vă puteți exercita dreptul de retragere și online, la {url} („{label}”). Dacă utilizați această "
            "funcție online, vă vom transmite fără întârzieri nejustificate o confirmare de primire a retragerii "
            "pe un suport durabil (de exemplu, prin e-mail), care include conținutul acesteia, precum și data și "
            "ora transmiterii.",
            "Pentru a respecta termenul-limită de retragere, este suficient să trimiteți comunicarea privind "
            "exercitarea dreptului de retragere înainte de expirarea perioadei de retragere.",
        ],
        "effects_title": "Efectele retragerii",
        "effects": [
            "În cazul în care vă retrageți din prezentul contract, vă vom rambursa toate plățile primite de la "
            "dumneavoastră, fără întârzieri nejustificate și, în orice caz, nu mai târziu de 14 zile de la ziua "
            "în care suntem informați cu privire la decizia dumneavoastră de a vă retrage din prezentul contract. "
            "Vom efectua această rambursare folosind aceeași modalitate de plată ca și cea folosită pentru "
            "tranzacția inițială, cu excepția cazului în care v-ați exprimat în mod expres acordul pentru o altă "
            "modalitate; în orice caz, nu veți suporta comisioane ca urmare a rambursării.",
            "Dacă ați solicitat începerea prestării serviciilor în cursul perioadei de retragere, ne veți plăti "
            "o sumă proporțională cu ceea ce a fost furnizat până la momentul în care ne-ați comunicat "
            "retragerea din prezentul contract, comparativ cu acoperirea integrală a contractului. Pentru un "
            "abonament, aceasta este partea scursă din perioada de facturare; pentru un pachet de credite, este "
            "partea din creditele pachetului pe care ați utilizat-o. Deducem această sumă din rambursare.",
        ],
    },
    "el": {
        "title": "Δικαίωμα υπαναχώρησης",
        "body": [
            "Έχετε το δικαίωμα να υπαναχωρήσετε από την παρούσα σύμβαση εντός 14 ημερών χωρίς να αιτιολογήσετε "
            "την απόφασή σας.",
            "Η προθεσμία υπαναχώρησης λήγει 14 ημέρες μετά την ημέρα σύναψης της σύμβασης.",
            "Για να ασκήσετε το δικαίωμα υπαναχώρησης, πρέπει να μας ενημερώσετε ({trader}) για την απόφασή σας "
            "να υπαναχωρήσετε από την παρούσα σύμβαση με ρητή δήλωση (π.χ. επιστολή ταχυδρομικώς ή μήνυμα "
            "ηλεκτρονικού ταχυδρομείου). Μπορείτε να χρησιμοποιήσετε το υπόδειγμα εντύπου υπαναχώρησης που "
            "ακολουθεί, χωρίς αυτό να είναι υποχρεωτικό.",
            "Μπορείτε επίσης να ασκήσετε το δικαίωμα υπαναχώρησης ηλεκτρονικά στη διεύθυνση {url} («{label}»). "
            "Εάν χρησιμοποιήσετε αυτή τη δυνατότητα, θα σας στείλουμε χωρίς αδικαιολόγητη καθυστέρηση "
            "βεβαίωση παραλαβής της υπαναχώρησης σε σταθερό μέσο (π.χ. με email), με το περιεχόμενό της καθώς "
            "και την ημερομηνία και την ώρα υποβολής της.",
            "Για την τήρηση της προθεσμίας υπαναχώρησης αρκεί να αποστείλετε την ανακοίνωσή σας σχετικά με την "
            "άσκηση του δικαιώματος υπαναχώρησης πριν από τη λήξη της προθεσμίας.",
        ],
        "effects_title": "Συνέπειες της υπαναχώρησης",
        "effects": [
            "Εάν υπαναχωρήσετε από την παρούσα σύμβαση, θα σας επιστρέψουμε όλες τις πληρωμές που λάβαμε από "
            "εσάς χωρίς αδικαιολόγητη καθυστέρηση και σε κάθε περίπτωση το αργότερο εντός 14 ημερών από την "
            "ημέρα κατά την οποία ενημερωθήκαμε για την απόφασή σας να υπαναχωρήσετε. Η επιστροφή γίνεται με τα "
            "ίδια μέσα πληρωμής που χρησιμοποιήσατε για την αρχική συναλλαγή, εκτός εάν έχετε ρητά συμφωνήσει "
            "διαφορετικά· σε κάθε περίπτωση, δεν θα υποστείτε επιβαρύνσεις λόγω της επιστροφής.",
            "Εάν ζητήσατε να αρχίσει η παροχή των υπηρεσιών κατά τη διάρκεια της προθεσμίας υπαναχώρησης, θα "
            "μας καταβάλετε ποσό ανάλογο προς ό,τι σας έχει παρασχεθεί μέχρι τη στιγμή που μας γνωστοποιήσατε "
            "την υπαναχώρησή σας, σε σύγκριση με το σύνολο των υπηρεσιών της σύμβασης. Για συνδρομή, πρόκειται "
            "για το τμήμα της περιόδου χρέωσης που έχει παρέλθει· για πακέτο μονάδων, για το ποσοστό των "
            "μονάδων του πακέτου που χρησιμοποιήσατε. Το ποσό αυτό αφαιρείται από την επιστροφή.",
        ],
    },
    "fr": {
        "title": "Droit de rétractation",
        "body": [
            "Vous avez le droit de vous rétracter du présent contrat sans donner de motif dans un délai de "
            "14 jours.",
            "Le délai de rétractation expire 14 jours après le jour de la conclusion du contrat.",
            "Pour exercer le droit de rétractation, vous devez nous notifier ({trader}) votre décision de vous "
            "rétracter du présent contrat au moyen d'une déclaration dénuée d'ambiguïté (par exemple, une lettre "
            "envoyée par la poste ou un e-mail). Vous pouvez utiliser le modèle de formulaire de rétractation "
            "ci-dessous, mais ce n'est pas obligatoire.",
            "Vous pouvez également exercer votre droit de rétractation en ligne à l'adresse {url} (« {label} »). "
            "Si vous utilisez cette fonction en ligne, nous vous enverrons sans retard excessif, sur un support "
            "durable (par exemple par e-mail), un accusé de réception de la rétractation indiquant son contenu "
            "ainsi que la date et l'heure de sa transmission.",
            "Pour que le délai de rétractation soit respecté, il suffit que vous transmettiez votre "
            "communication relative à l'exercice du droit de rétractation avant l'expiration du délai.",
        ],
        "effects_title": "Effets de la rétractation",
        "effects": [
            "En cas de rétractation de votre part, nous vous rembourserons tous les paiements reçus de vous, "
            "sans retard excessif et, en tout état de cause, au plus tard 14 jours à compter du jour où nous "
            "sommes informés de votre décision de rétractation. Nous procéderons au remboursement en utilisant "
            "le même moyen de paiement que celui que vous avez utilisé pour la transaction initiale, sauf si "
            "vous convenez expressément d'un moyen différent ; en tout état de cause, ce remboursement "
            "n'occasionnera pas de frais pour vous.",
            "Si vous avez demandé que la prestation de services commence pendant le délai de rétractation, "
            "vous devrez nous payer un montant proportionnel à ce qui vous a été fourni jusqu'au moment où vous "
            "nous avez informés de votre rétractation, par rapport à l'ensemble des prestations prévues par le "
            "contrat. Pour un abonnement, il s'agit de la part écoulée de la période de facturation ; pour un "
            "pack de crédits, de la part des crédits du pack que vous avez utilisés. Ce montant est déduit du "
            "remboursement.",
        ],
    },
    "de": {
        "title": "Widerrufsrecht",
        "body": [
            "Sie haben das Recht, binnen vierzehn Tagen ohne Angabe von Gründen diesen Vertrag zu widerrufen.",
            "Die Widerrufsfrist beträgt vierzehn Tage ab dem Tag des Vertragsabschlusses.",
            "Um Ihr Widerrufsrecht auszuüben, müssen Sie uns ({trader}) mittels einer eindeutigen Erklärung "
            "(z. B. ein mit der Post versandter Brief oder eine E-Mail) über Ihren Entschluss, diesen Vertrag zu "
            "widerrufen, informieren. Sie können dafür das unten stehende Muster-Widerrufsformular verwenden, das "
            "jedoch nicht vorgeschrieben ist.",
            "Sie können Ihr Widerrufsrecht auch online unter {url} („{label}“) ausüben. Wenn Sie diese "
            "Online-Funktion nutzen, senden wir Ihnen unverzüglich eine Eingangsbestätigung des Widerrufs auf "
            "einem dauerhaften Datenträger (z. B. per E-Mail) mit seinem Inhalt sowie Datum und Uhrzeit der "
            "Übermittlung.",
            "Zur Wahrung der Widerrufsfrist reicht es aus, dass Sie die Mitteilung über die Ausübung des "
            "Widerrufsrechts vor Ablauf der Widerrufsfrist absenden.",
        ],
        "effects_title": "Folgen des Widerrufs",
        "effects": [
            "Wenn Sie diesen Vertrag widerrufen, haben wir Ihnen alle Zahlungen, die wir von Ihnen erhalten "
            "haben, unverzüglich und spätestens binnen vierzehn Tagen ab dem Tag zurückzuzahlen, an dem die "
            "Mitteilung über Ihren Widerruf dieses Vertrags bei uns eingegangen ist. Für diese Rückzahlung "
            "verwenden wir dasselbe Zahlungsmittel, das Sie bei der ursprünglichen Transaktion eingesetzt haben, "
            "es sei denn, mit Ihnen wurde ausdrücklich etwas anderes vereinbart; in keinem Fall werden Ihnen "
            "wegen dieser Rückzahlung Entgelte berechnet.",
            "Haben Sie verlangt, dass die Dienstleistungen während der Widerrufsfrist beginnen sollen, so haben "
            "Sie uns einen angemessenen Betrag zu zahlen, der dem Anteil der bis zu dem Zeitpunkt, zu dem Sie "
            "uns von der Ausübung des Widerrufsrechts unterrichten, bereits erbrachten Dienstleistungen im "
            "Vergleich zum Gesamtumfang der im Vertrag vorgesehenen Dienstleistungen entspricht. Bei einem "
            "Abonnement ist das der verstrichene Anteil des Abrechnungszeitraums, bei einem Credit-Paket der "
            "Anteil der genutzten Credits des Pakets. Diesen Betrag ziehen wir von der Rückzahlung ab.",
        ],
    },
}

_FORM = {
    "en": {
        "title": "Model withdrawal form",
        "note": "(complete and return this form only if you wish to withdraw from the contract)",
        "lines": [
            "To {trader}:",
            "I/We (*) hereby give notice that I/We (*) withdraw from my/our (*) contract for the provision of "
            "the following service (*):",
            "Ordered on (*):",
            "Name of consumer(s):",
            "Address of consumer(s):",
            "Signature of consumer(s) (only if this form is notified on paper):",
            "Date:",
        ],
        "foot": "(*) Delete as appropriate.",
    },
    "ro": {
        "title": "Model de formular de retragere",
        "note": "(completați și returnați acest formular doar dacă doriți să vă retrageți din contract)",
        "lines": [
            "Către {trader}:",
            "Vă informez/Vă informăm (*) prin prezenta cu privire la retragerea mea/noastră (*) din contractul "
            "de prestare a următoarelor servicii (*):",
            "Comandat la data (*):",
            "Numele consumatorului (consumatorilor):",
            "Adresa consumatorului (consumatorilor):",
            "Semnătura consumatorului (consumatorilor) (doar în cazul în care acest formular este notificat pe "
            "hârtie):",
            "Data:",
        ],
        "foot": "(*) Se elimină după caz.",
    },
    "el": {
        "title": "Υπόδειγμα εντύπου υπαναχώρησης",
        "note": "(συμπληρώστε και επιστρέψτε το παρόν έντυπο μόνο εάν επιθυμείτε να υπαναχωρήσετε από τη σύμβαση)",
        "lines": [
            "Προς {trader}:",
            "Με το παρόν δηλώνω/δηλώνουμε (*) ότι υπαναχωρώ/υπαναχωρούμε (*) από τη σύμβασή μου/μας (*) για την "
            "παροχή της εξής υπηρεσίας (*):",
            "Ημερομηνία παραγγελίας (*):",
            "Όνομα καταναλωτή(-ών):",
            "Διεύθυνση καταναλωτή(-ών):",
            "Υπογραφή καταναλωτή(-ών) (μόνο εάν το παρόν έντυπο κοινοποιείται σε χαρτί):",
            "Ημερομηνία:",
        ],
        "foot": "(*) Διαγράφεται η περιττή ένδειξη.",
    },
    "fr": {
        "title": "Modèle de formulaire de rétractation",
        "note": ("(veuillez compléter et renvoyer le présent formulaire uniquement si vous souhaitez vous "
                 "rétracter du contrat)"),
        "lines": [
            "À l'attention de {trader} :",
            "Je/Nous (*) vous notifie/notifions (*) par la présente ma/notre (*) rétractation du contrat portant "
            "sur la prestation de services (*) ci-dessous :",
            "Commandé le (*) :",
            "Nom du (des) consommateur(s) :",
            "Adresse du (des) consommateur(s) :",
            "Signature du (des) consommateur(s) (uniquement en cas de notification du présent formulaire sur "
            "papier) :",
            "Date :",
        ],
        "foot": "(*) Rayez la mention inutile.",
    },
    "de": {
        "title": "Muster-Widerrufsformular",
        "note": ("(Wenn Sie den Vertrag widerrufen wollen, dann füllen Sie bitte dieses Formular aus und senden "
                 "Sie es zurück.)"),
        "lines": [
            "An {trader}:",
            "Hiermit widerrufe(n) ich/wir (*) den von mir/uns (*) abgeschlossenen Vertrag über die Erbringung "
            "der folgenden Dienstleistung (*):",
            "Bestellt am (*):",
            "Name des/der Verbraucher(s):",
            "Anschrift des/der Verbraucher(s):",
            "Unterschrift des/der Verbraucher(s) (nur bei Mitteilung auf Papier):",
            "Datum:",
        ],
        "foot": "(*) Unzutreffendes streichen.",
    },
}


def trader_line(lang: Optional[str] = None) -> str:
    """Who the consumer writes to: name, registered office (or "to be published") and email."""
    lang = norm_lang(lang)
    lb = company.LABELS[lang]
    return f"{company.NAME}, {lb['office']}: {company.registered_office(lang)}, {company.EMAIL}"


def withdrawal_instructions(lang: Optional[str] = None, *, url: str = "/withdraw") -> dict:
    """``{title, body: [...], effects_title, effects: [...]}`` with the trader and the
    withdrawal-function link filled in. Plain text."""
    lang = norm_lang(lang)
    src = _INSTR[lang]
    fill = {"trader": trader_line(lang), "url": url, "label": company.WITHDRAW_LABEL[lang]}
    return {"title": src["title"], "body": [p.format(**fill) for p in src["body"]],
            "effects_title": src["effects_title"], "effects": [p.format(**fill) for p in src["effects"]]}


def model_form(lang: Optional[str] = None) -> dict:
    """``{title, note, lines: [...], foot}`` — the Annex I(B) model form. Plain text."""
    lang = norm_lang(lang)
    src = _FORM[lang]
    return {"title": src["title"], "note": src["note"],
            "lines": [ln.format(trader=trader_line(lang)) for ln in src["lines"]], "foot": src["foot"]}


def instructions_text(lang: Optional[str] = None, *, url: str = "/withdraw") -> str:
    """The withdrawal instructions and the model form as one plain-text block (emails)."""
    w = withdrawal_instructions(lang, url=url)
    f = model_form(lang)
    rule = "-" * 8
    parts = [f"{rule} {w['title']} {rule}", *w["body"], w["effects_title"], *w["effects"],
             f"{rule} {f['title']} {rule}", f["note"], "\n".join("— " + ln for ln in f["lines"]), f["foot"]]
    return "\n\n".join(parts)
