"""Consumer-law emails (durable medium) in EN/RO/EL/FR/DE.

* :func:`order_confirmation` — sent once when a purchase completes (Consumer Rights
  Directive 2011/83/EU Art. 8(7)): what was bought, the price as charged incl. VAT,
  renewal and how to cancel, the withdrawal information with the link to the
  withdrawal function and the model withdrawal form, and the versioned terms.
* :func:`withdrawal_ack` — the acknowledgement of a withdrawal statement (Art. 11a(4)):
  its content and the date and time it was submitted.
* :func:`withdrawal_result` — what the withdrawal did (cancellation, refund).
* :func:`notice_ack` / :func:`notice_operator` — a Digital Services Act Art. 16 notice:
  receipt to the notifier, the notice to the operator.

Every function returns ``(subject, text)`` as plain text; :func:`adpilot.email.send`
escapes it for the HTML part. Nothing here sends mail.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

from . import company
from .legal_texts import instructions_text, norm_lang

_T = {
    "en": {
        "order.subject": "Your AdPilot order confirmation",
        "order.intro": ("Thank you for your order. This email confirms your contract with {company}; please keep "
                        "it for your records."),
        "order.item": "Order: {item}",
        "order.charged": "Charged today: {total} (of which VAT {tax}).",
        "order.trial": ("Free trial: {days} days, nothing is charged today. After the trial the plan costs {net} "
                        "per {period} excl. VAT; VAT for your country is added on each invoice (businesses with a "
                        "valid EU VAT ID are reverse-charged)."),
        "order.renews": ("The subscription renews automatically every {every} until you cancel it. You can cancel "
                         "at any time in the studio (Billing > “Cancel subscription”); the cancellation takes "
                         "effect at the end of the period you have paid for."),
        "every.month": "month", "every.year": "year",
        "order.oneoff": ("One-time purchase: it does not renew. Purchased credits and publishes do not expire while "
                         "the account is active."),
        "order.withdraw": "Withdraw from the contract online: {url}",
        "order.terms": "Terms of service (version {version}): {url}",
        "order.privacy": "Privacy policy: {url}",
        "order.express": ("You expressly asked us to start providing AdPilot immediately. If you are a consumer, "
                          "you keep your 14-day right of withdrawal: if you withdraw, you pay only for the period "
                          "used and the credits consumed, and the rest is refunded."),
        "order.terms_text": "The terms of service you accepted (version {version}), for your records:",
        "period.month": "month", "period.year": "year",
        "item.plan.month": "AdPilot {plan}, monthly subscription",
        "item.plan.year": "AdPilot {plan}, annual subscription",
        "item.credits": "{n} AdPilot credits (one-time)", "item.publishes": "+{n} AdPilot publishes (one-time)",
        "item.brands": "AdPilot extra brand × {q} (monthly)", "item.seats": "AdPilot extra seat × {q} (monthly)",
        "w.subject": "We received your withdrawal from the AdPilot contract",
        "w.intro": "This confirms that we received your withdrawal statement. Its content:",
        "w.name": "Name", "w.email": "Email for the confirmation", "w.contract": "Contract",
        "w.reference": "Contract reference you gave", "w.submitted": "Submitted on",
        "w.verify": ("To protect your account, the withdrawal is carried out once you open this link and confirm "
                     "it (valid for {hours} hours): {url}. Your withdrawal counts as made on the date and time "
                     "above. If you did not send this, ignore this email: nothing will change."),
        "w.next": "We will now cancel the contract and refund what is due. You will receive a separate summary.",
        "r.subject": "Your AdPilot withdrawal has been processed",
        "r.intro": "Your withdrawal submitted on {when} has been processed:",
        "r.cancelled": "{contract}: cancelled with immediate effect.",
        "r.refund": "{contract}: refund of {amount} to your original payment method.",
        "r.norefund": "{contract}: nothing was charged, so there is nothing to refund.",
        "r.review": ("We could not match the statement to a contract automatically. We have forwarded it to our "
                     "team, who will reply within 14 days."),
        "r.foot": "A refund usually reaches your account within 5 to 10 business days.",
        "n.subject": "We received your notice about content on AdPilot",
        "n.intro": ("This confirms that we received your notice on {when} (reference {ref}). We will review it and "
                    "inform you of our decision. For your protection this email does not repeat what was "
                    "entered in the form; your notice is kept under this reference."),
        "n.url": "Content (URL or reference)", "n.reason": "Why you consider it illegal",
        "n.name": "Your name", "n.email": "Your email",
        "sign": "{company}",
    },
    "ro": {
        "order.subject": "Confirmarea comenzii dumneavoastră AdPilot",
        "order.intro": ("Vă mulțumim pentru comandă. Acest e-mail confirmă contractul dumneavoastră cu {company}; "
                        "vă rugăm să îl păstrați."),
        "order.item": "Comandă: {item}",
        "order.charged": "Suma încasată astăzi: {total} (din care TVA {tax}).",
        "order.trial": ("Perioadă de probă gratuită: {days} zile, astăzi nu se încasează nimic. După perioada de "
                        "probă, planul costă {net} pe {period}, fără TVA; TVA-ul țării dumneavoastră se adaugă pe "
                        "fiecare factură (pentru firmele cu un cod de TVA UE valabil se aplică taxarea inversă)."),
        "order.renews": ("Abonamentul se reînnoiește automat în fiecare {every} până când îl anulați. Îl puteți "
                         "anula oricând din studio (Facturare > „Anulează abonamentul”); anularea produce efecte la "
                         "sfârșitul perioadei plătite."),
        "every.month": "lună", "every.year": "an",
        "order.oneoff": ("Achiziție unică: nu se reînnoiește. Creditele și publicările cumpărate nu expiră cât timp "
                         "contul este activ."),
        "order.withdraw": "Retragerea online din contract: {url}",
        "order.terms": "Termeni și condiții (versiunea {version}): {url}",
        "order.privacy": "Politica de confidențialitate: {url}",
        "order.express": ("Ați solicitat în mod expres să începem imediat furnizarea AdPilot. Dacă sunteți "
                          "consumator, vă păstrați dreptul de retragere de 14 zile: dacă vă retrageți, plătiți doar "
                          "perioada utilizată și creditele consumate, iar restul vă este rambursat."),
        "order.terms_text": "Termenii și condițiile pe care le-ați acceptat (versiunea {version}), pentru evidența dumneavoastră:",
        "period.month": "lună", "period.year": "an",
        "item.plan.month": "AdPilot {plan}, abonament lunar",
        "item.plan.year": "AdPilot {plan}, abonament anual",
        "item.credits": "{n} credite AdPilot (achiziție unică)",
        "item.publishes": "+{n} publicări AdPilot (achiziție unică)",
        "item.brands": "Brand suplimentar AdPilot × {q} (lunar)", "item.seats": "Loc suplimentar AdPilot × {q} (lunar)",
        "w.subject": "Am primit retragerea dumneavoastră din contractul AdPilot",
        "w.intro": "Confirmăm primirea declarației dumneavoastră de retragere. Conținutul acesteia:",
        "w.name": "Nume", "w.email": "E-mail pentru confirmare", "w.contract": "Contract",
        "w.reference": "Referința contractului indicată", "w.submitted": "Transmisă la",
        "w.verify": ("Pentru protecția contului, retragerea se execută după ce deschideți acest link și o "
                     "confirmați (valabil {hours} de ore): {url}. Retragerea este considerată exercitată la data "
                     "și ora de mai sus. Dacă nu ați trimis-o dumneavoastră, ignorați acest e-mail: nu se va "
                     "schimba nimic."),
        "w.next": "Vom anula acum contractul și vom rambursa suma cuvenită. Veți primi un rezumat separat.",
        "r.subject": "Retragerea dumneavoastră din contractul AdPilot a fost procesată",
        "r.intro": "Retragerea transmisă la {when} a fost procesată:",
        "r.cancelled": "{contract}: anulat cu efect imediat.",
        "r.refund": "{contract}: rambursare de {amount} pe metoda de plată inițială.",
        "r.norefund": "{contract}: nu s-a încasat nimic, deci nu există nimic de rambursat.",
        "r.review": ("Nu am putut asocia automat declarația cu un contract. Am transmis-o echipei noastre, care vă "
                     "va răspunde în termen de 14 zile."),
        "r.foot": "De regulă, rambursarea ajunge în cont în 5–10 zile lucrătoare.",
        "n.subject": "Am primit notificarea dumneavoastră privind un conținut de pe AdPilot",
        "n.intro": ("Confirmăm primirea notificării dumneavoastră la {when} (referința {ref}). O vom analiza și vă "
                    "vom comunica decizia. Pentru protecția dumneavoastră, acest e-mail nu reproduce ce s-a "
                    "introdus în formular; notificarea este păstrată sub această referință."),
        "n.url": "Conținutul (URL sau referință)", "n.reason": "De ce considerați conținutul ilegal",
        "n.name": "Numele dumneavoastră", "n.email": "E-mailul dumneavoastră",
        "sign": "{company}",
    },
    "el": {
        "order.subject": "Επιβεβαίωση της παραγγελίας σας στο AdPilot",
        "order.intro": ("Σας ευχαριστούμε για την παραγγελία σας. Το παρόν email επιβεβαιώνει τη σύμβασή σας με "
                        "την {company}· σας παρακαλούμε να το φυλάξετε."),
        "order.item": "Παραγγελία: {item}",
        "order.charged": "Χρέωση σήμερα: {total} (εκ των οποίων ΦΠΑ {tax}).",
        "order.trial": ("Δωρεάν δοκιμή: {days} ημέρες, σήμερα δεν χρεώνεται τίποτα. Μετά τη δοκιμή το πρόγραμμα "
                        "κοστίζει {net} ανά {period} χωρίς ΦΠΑ· ο ΦΠΑ της χώρας σας προστίθεται σε κάθε τιμολόγιο "
                        "(για επιχειρήσεις με έγκυρο ενωσιακό ΑΦΜ ΦΠΑ εφαρμόζεται η αντίστροφη επιβάρυνση)."),
        "order.renews": ("Η συνδρομή ανανεώνεται αυτόματα κάθε {every} μέχρι να την ακυρώσετε. Μπορείτε να την "
                         "ακυρώσετε οποτεδήποτε στο studio (Χρέωση > «Ακύρωση συνδρομής»)· η ακύρωση ισχύει στο "
                         "τέλος της περιόδου που έχετε πληρώσει."),
        "every.month": "μήνα", "every.year": "έτος",
        "order.oneoff": ("Εφάπαξ αγορά: δεν ανανεώνεται. Οι αγορασμένες μονάδες και δημοσιεύσεις δεν λήγουν όσο ο "
                         "λογαριασμός είναι ενεργός."),
        "order.withdraw": "Ηλεκτρονική υπαναχώρηση από τη σύμβαση: {url}",
        "order.terms": "Όροι χρήσης (έκδοση {version}): {url}",
        "order.privacy": "Πολιτική απορρήτου: {url}",
        "order.express": ("Ζητήσατε ρητά να ξεκινήσει αμέσως η παροχή του AdPilot. Αν είστε καταναλωτής, "
                          "διατηρείτε το δικαίωμα υπαναχώρησης 14 ημερών: αν υπαναχωρήσετε, πληρώνετε μόνο το "
                          "διάστημα που χρησιμοποιήσατε και τις μονάδες που καταναλώσατε, και το υπόλοιπο σας "
                          "επιστρέφεται."),
        "order.terms_text": "Οι όροι χρήσης που αποδεχθήκατε (έκδοση {version}), για το αρχείο σας:",
        "period.month": "μήνα", "period.year": "έτος",
        "item.plan.month": "AdPilot {plan}, μηνιαία συνδρομή",
        "item.plan.year": "AdPilot {plan}, ετήσια συνδρομή",
        "item.credits": "{n} μονάδες AdPilot (εφάπαξ)", "item.publishes": "+{n} δημοσιεύσεις AdPilot (εφάπαξ)",
        "item.brands": "Επιπλέον μάρκα AdPilot × {q} (μηνιαία)", "item.seats": "Επιπλέον θέση AdPilot × {q} (μηνιαία)",
        "w.subject": "Λάβαμε την υπαναχώρησή σας από τη σύμβαση AdPilot",
        "w.intro": "Επιβεβαιώνουμε ότι λάβαμε τη δήλωση υπαναχώρησής σας. Το περιεχόμενό της:",
        "w.name": "Ονοματεπώνυμο", "w.email": "Email για την επιβεβαίωση", "w.contract": "Σύμβαση",
        "w.reference": "Στοιχεία σύμβασης που δηλώσατε", "w.submitted": "Υποβλήθηκε στις",
        "w.verify": ("Για την προστασία του λογαριασμού σας, η υπαναχώρηση εκτελείται μόλις ανοίξετε τον "
                     "σύνδεσμο αυτόν και την επιβεβαιώσετε (ισχύει για {hours} ώρες): {url}. Η υπαναχώρησή σας "
                     "θεωρείται ότι ασκήθηκε κατά την ημερομηνία και ώρα που αναφέρονται παραπάνω. Εάν δεν τη "
                     "στείλατε εσείς, αγνοήστε αυτό το email: δεν θα αλλάξει τίποτα."),
        "w.next": "Θα ακυρώσουμε τώρα τη σύμβαση και θα επιστρέψουμε το οφειλόμενο ποσό. Θα λάβετε χωριστή σύνοψη.",
        "r.subject": "Η υπαναχώρησή σας από τη σύμβαση AdPilot ολοκληρώθηκε",
        "r.intro": "Η υπαναχώρηση που υποβάλατε στις {when} ολοκληρώθηκε:",
        "r.cancelled": "{contract}: ακυρώθηκε με άμεση ισχύ.",
        "r.refund": "{contract}: επιστροφή {amount} στο αρχικό μέσο πληρωμής.",
        "r.norefund": "{contract}: δεν χρεώθηκε τίποτα, επομένως δεν υπάρχει ποσό προς επιστροφή.",
        "r.review": ("Δεν μπορέσαμε να αντιστοιχίσουμε αυτόματα τη δήλωση με κάποια σύμβαση. Τη διαβιβάσαμε στην "
                     "ομάδα μας, η οποία θα σας απαντήσει εντός 14 ημερών."),
        "r.foot": "Η επιστροφή συνήθως εμφανίζεται στον λογαριασμό σας εντός 5 έως 10 εργάσιμων ημερών.",
        "n.subject": "Λάβαμε την αναφορά σας για περιεχόμενο στο AdPilot",
        "n.intro": ("Επιβεβαιώνουμε ότι λάβαμε την αναφορά σας στις {when} (αριθμός αναφοράς {ref}). Θα την "
                    "εξετάσουμε και θα σας ενημερώσουμε για την απόφασή μας. Για την προστασία σας, το παρόν "
                    "μήνυμα δεν επαναλαμβάνει όσα καταχωρίστηκαν στη φόρμα· η αναφορά σας τηρείται με αυτόν "
                    "τον αριθμό αναφοράς."),
        "n.url": "Περιεχόμενο (URL ή στοιχεία αναφοράς)", "n.reason": "Γιατί θεωρείτε ότι είναι παράνομο",
        "n.name": "Ονοματεπώνυμο", "n.email": "Email",
        "sign": "{company}",
    },
    "fr": {
        "order.subject": "Confirmation de votre commande AdPilot",
        "order.intro": ("Merci pour votre commande. Cet e-mail confirme votre contrat avec {company} ; veuillez le "
                        "conserver."),
        "order.item": "Commande : {item}",
        "order.charged": "Montant débité aujourd'hui : {total} (dont TVA {tax}).",
        "order.trial": ("Essai gratuit : {days} jours, rien n'est débité aujourd'hui. Après l'essai, l'offre coûte "
                        "{net} par {period} HT ; la TVA de votre pays est ajoutée sur chaque facture (les "
                        "entreprises disposant d'un numéro de TVA intracommunautaire valide relèvent de "
                        "l'autoliquidation)."),
        "order.renews": ("L'abonnement se renouvelle automatiquement chaque {every} jusqu'à sa résiliation. Vous "
                         "pouvez le résilier à tout moment dans le studio (Facturation > « Résilier "
                         "l'abonnement ») ; la résiliation prend effet à la fin de la période payée."),
        "every.month": "mois", "every.year": "année",
        "order.oneoff": ("Achat unique : il ne se renouvelle pas. Les crédits et publications achetés n'expirent pas "
                         "tant que le compte est actif."),
        "order.withdraw": "Se rétracter du contrat en ligne : {url}",
        "order.terms": "Conditions générales (version {version}) : {url}",
        "order.privacy": "Politique de confidentialité : {url}",
        "order.express": ("Vous avez expressément demandé que la fourniture d'AdPilot commence immédiatement. Si "
                          "vous êtes un consommateur, vous conservez votre droit de rétractation de 14 jours : si "
                          "vous vous rétractez, vous ne payez que la période utilisée et les crédits consommés, et "
                          "le reste vous est remboursé."),
        "order.terms_text": "Les conditions générales que vous avez acceptées (version {version}), pour vos archives :",
        "period.month": "mois", "period.year": "an",
        "item.plan.month": "AdPilot {plan}, abonnement mensuel",
        "item.plan.year": "AdPilot {plan}, abonnement annuel",
        "item.credits": "{n} crédits AdPilot (achat unique)", "item.publishes": "+{n} publications AdPilot (achat unique)",
        "item.brands": "Marque supplémentaire AdPilot × {q} (mensuel)",
        "item.seats": "Utilisateur supplémentaire AdPilot × {q} (mensuel)",
        "w.subject": "Nous avons reçu votre rétractation du contrat AdPilot",
        "w.intro": "Nous confirmons la réception de votre déclaration de rétractation. Son contenu :",
        "w.name": "Nom", "w.email": "E-mail pour la confirmation", "w.contract": "Contrat",
        "w.reference": "Référence du contrat indiquée", "w.submitted": "Transmise le",
        "w.verify": ("Pour protéger votre compte, la rétractation est exécutée dès que vous ouvrez ce lien et la "
                     "confirmez (valable {hours} heures) : {url}. Votre rétractation est réputée exercée à la date "
                     "et à l'heure ci-dessus. Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail : "
                     "rien ne changera."),
        "w.next": "Nous allons maintenant résilier le contrat et rembourser le montant dû. Vous recevrez un récapitulatif séparé.",
        "r.subject": "Votre rétractation du contrat AdPilot a été traitée",
        "r.intro": "Votre rétractation transmise le {when} a été traitée :",
        "r.cancelled": "{contract} : résilié avec effet immédiat.",
        "r.refund": "{contract} : remboursement de {amount} sur votre moyen de paiement initial.",
        "r.norefund": "{contract} : rien n'a été débité, il n'y a donc rien à rembourser.",
        "r.review": ("Nous n'avons pas pu associer automatiquement la déclaration à un contrat. Nous l'avons "
                     "transmise à notre équipe, qui vous répondra sous 14 jours."),
        "r.foot": "Un remboursement apparaît généralement sur votre compte sous 5 à 10 jours ouvrés.",
        "n.subject": "Nous avons reçu votre signalement concernant un contenu sur AdPilot",
        "n.intro": ("Nous confirmons la réception de votre signalement le {when} (référence {ref}). Nous allons "
                    "l'examiner et vous informer de notre décision. Pour votre protection, ce message ne reprend "
                    "pas ce qui a été saisi dans le formulaire ; votre signalement est conservé sous cette "
                    "référence."),
        "n.url": "Contenu (URL ou référence)", "n.reason": "Pourquoi vous estimez ce contenu illicite",
        "n.name": "Votre nom", "n.email": "Votre e-mail",
        "sign": "{company}",
    },
    "de": {
        "order.subject": "Ihre AdPilot-Bestellbestätigung",
        "order.intro": ("Vielen Dank für Ihre Bestellung. Diese E-Mail bestätigt Ihren Vertrag mit {company}; bitte "
                        "bewahren Sie sie auf."),
        "order.item": "Bestellung: {item}",
        "order.charged": "Heute belastet: {total} (davon Umsatzsteuer {tax}).",
        "order.trial": ("Kostenloser Testzeitraum: {days} Tage, heute wird nichts belastet. Nach dem Test kostet der "
                        "Tarif {net} pro {period} zzgl. Umsatzsteuer; die Umsatzsteuer Ihres Landes wird auf jeder "
                        "Rechnung ausgewiesen (für Unternehmen mit gültiger EU-USt-IdNr. gilt das "
                        "Reverse-Charge-Verfahren)."),
        "order.renews": ("Das Abonnement verlängert sich automatisch um jeweils {every}, bis Sie es kündigen. Sie "
                         "können es jederzeit im Studio kündigen (Abrechnung > „Abonnement kündigen“); die "
                         "Kündigung wird zum Ende des bezahlten Zeitraums wirksam."),
        "every.month": "einen Monat", "every.year": "ein Jahr",
        "order.oneoff": ("Einmalkauf: Er verlängert sich nicht. Gekaufte Credits und Veröffentlichungen verfallen "
                         "nicht, solange das Konto aktiv ist."),
        "order.withdraw": "Vertrag online widerrufen: {url}",
        "order.terms": "AGB (Fassung {version}): {url}",
        "order.privacy": "Datenschutzerklärung: {url}",
        "order.express": ("Sie haben ausdrücklich verlangt, dass wir sofort mit der Bereitstellung von AdPilot "
                          "beginnen. Wenn Sie Verbraucher sind, behalten Sie Ihr 14-tägiges Widerrufsrecht: Wenn Sie "
                          "widerrufen, zahlen Sie nur den genutzten Zeitraum und die verbrauchten Credits; der Rest "
                          "wird Ihnen erstattet."),
        "order.terms_text": "Die von Ihnen akzeptierten AGB (Fassung {version}) für Ihre Unterlagen:",
        "period.month": "Monat", "period.year": "Jahr",
        "item.plan.month": "AdPilot {plan}, Monatsabonnement",
        "item.plan.year": "AdPilot {plan}, Jahresabonnement",
        "item.credits": "{n} AdPilot-Credits (Einmalkauf)", "item.publishes": "+{n} AdPilot-Veröffentlichungen (Einmalkauf)",
        "item.brands": "Zusätzliche AdPilot-Marke × {q} (monatlich)",
        "item.seats": "Zusätzlicher AdPilot-Platz × {q} (monatlich)",
        "w.subject": "Wir haben Ihren Widerruf des AdPilot-Vertrags erhalten",
        "w.intro": "Hiermit bestätigen wir den Eingang Ihrer Widerrufserklärung. Ihr Inhalt:",
        "w.name": "Name", "w.email": "E-Mail für die Bestätigung", "w.contract": "Vertrag",
        "w.reference": "Angegebene Vertragsreferenz", "w.submitted": "Übermittelt am",
        "w.verify": ("Zum Schutz Ihres Kontos wird der Widerruf ausgeführt, sobald Sie diesen Link öffnen und ihn "
                     "bestätigen (gültig {hours} Stunden): {url}. Ihr Widerruf gilt zu dem oben genannten Datum "
                     "und der oben genannten Uhrzeit als erklärt. Wenn Sie ihn nicht abgesendet haben, ignorieren "
                     "Sie diese E-Mail: Es ändert sich nichts."),
        "w.next": "Wir beenden nun den Vertrag und erstatten den geschuldeten Betrag. Sie erhalten eine gesonderte Übersicht.",
        "r.subject": "Ihr Widerruf des AdPilot-Vertrags wurde bearbeitet",
        "r.intro": "Ihr am {when} übermittelter Widerruf wurde bearbeitet:",
        "r.cancelled": "{contract}: mit sofortiger Wirkung beendet.",
        "r.refund": "{contract}: Erstattung von {amount} auf Ihr ursprüngliches Zahlungsmittel.",
        "r.norefund": "{contract}: Es wurde nichts belastet, daher ist nichts zu erstatten.",
        "r.review": ("Wir konnten die Erklärung keinem Vertrag automatisch zuordnen. Wir haben sie an unser Team "
                     "weitergeleitet, das Ihnen innerhalb von 14 Tagen antwortet."),
        "r.foot": "Eine Erstattung ist in der Regel innerhalb von 5 bis 10 Werktagen auf Ihrem Konto.",
        "n.subject": "Wir haben Ihre Meldung zu Inhalten auf AdPilot erhalten",
        "n.intro": ("Hiermit bestätigen wir den Eingang Ihrer Meldung am {when} (Referenz {ref}). Wir prüfen sie und "
                    "teilen Ihnen unsere Entscheidung mit. Zu Ihrem Schutz wiederholt diese E-Mail nicht, was im "
                    "Formular eingegeben wurde; Ihre Meldung ist unter dieser Referenz gespeichert."),
        "n.url": "Inhalt (URL oder Referenz)", "n.reason": "Warum Sie den Inhalt für rechtswidrig halten",
        "n.name": "Ihr Name", "n.email": "Ihre E-Mail-Adresse",
        "sign": "{company}",
    },
}


def t(lang: Optional[str], key: str, **kw) -> str:
    lang = norm_lang(lang)
    s = _T[lang].get(key) or _T["en"][key]
    return s.format(company=company.NAME, **kw) if (kw or "{company}" in s) else s


def money(cents: Optional[int], lang: Optional[str] = None, currency: str = "eur") -> str:
    """``€12.34`` (en) / ``12,34 €`` (ro, el, fr, de). Currencies other than EUR as a code."""
    lang = norm_lang(lang)
    v = (int(cents or 0)) / 100
    sym = "€" if (currency or "eur").lower() == "eur" else (currency or "").upper() + " "
    if lang == "en":
        return f"{sym}{v:,.2f}"
    body = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return f"{body} {sym.strip()}"


def when(ts, lang: Optional[str] = None) -> str:
    """A timestamp (epoch seconds or ISO) as ``YYYY-MM-DD HH:MM:SS UTC``: unambiguous in
    every language, as the acknowledgement must state the date and time."""
    try:
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(float(ts), timezone.utc)
        else:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return str(ts)


def _foot(lang: str) -> list[str]:
    return ["\n".join(f"{k}: {v}" if k else v for k, v in company.legal_notice_lines(lang))]


def item_label(lang: Optional[str], *, kind: str, plan_name: str = "", interval: str = "month",
               grants: str = "", units: int = 0, quantity: int = 1) -> str:
    if kind == "plan":
        return t(lang, "item.plan.year" if interval == "year" else "item.plan.month", plan=plan_name)
    if grants in ("credits", "publishes"):
        return t(lang, f"item.{grants}", n=units)
    if grants in ("brands", "seats"):
        return t(lang, f"item.{grants}", q=quantity)
    return plan_name or grants


def order_confirmation(lang: Optional[str], *, item: str, recurring: bool, interval: Optional[str],
                       amount_total: Optional[int], amount_tax: Optional[int], currency: str = "eur",
                       trial_days: int = 0, net_cents: Optional[int] = None, origin: str = "",
                       terms_version: str = "") -> tuple[str, str]:
    lang = norm_lang(lang)
    o = origin.rstrip("/")
    period = t(lang, "period.year" if interval == "year" else "period.month")
    parts = [t(lang, "order.intro"), t(lang, "order.item", item=item)]
    if trial_days and not amount_total:
        parts.append(t(lang, "order.trial", days=trial_days, net=money(net_cents, lang, currency), period=period))
    else:
        parts.append(t(lang, "order.charged", total=money(amount_total, lang, currency),
                       tax=money(amount_tax, lang, currency)))
    every = t(lang, "every.year" if interval == "year" else "every.month")
    parts.append(t(lang, "order.renews", every=every) if recurring else t(lang, "order.oneoff"))
    if not (trial_days and not amount_total):
        parts.append(t(lang, "order.express"))          # Art. 8(7)(b): the express request to start
    wurl = f"{o}/withdraw?lang={lang}"
    parts.append(t(lang, "order.withdraw", url=wurl))
    parts.append(instructions_text(lang, url=wurl))
    parts.append(t(lang, "order.terms", version=terms_version, url=f"{o}/terms?lang={lang}&v={terms_version}"))
    parts.append(t(lang, "order.privacy", url=f"{o}/privacy?lang={lang}"))
    # Art. 8(7): the contract terms themselves on a durable medium, not only a link to a
    # page that can change (CJEU C-49/11)
    from . import legal_pages

    parts.append(t(lang, "order.terms_text", version=terms_version) + "\n\n" + legal_pages.plain_text("/terms", lang))
    parts += _foot(lang)
    return t(lang, "order.subject"), "\n\n".join(parts)


def withdrawal_ack(lang: Optional[str], *, name: str, email: str, contracts: Iterable[str],
                   submitted_at, reference: str = "", verify_url: str = "", verify_hours: int = 72) -> tuple[str, str]:
    lang = norm_lang(lang)
    rows = [f"{t(lang, 'w.name')}: {name}", f"{t(lang, 'w.email')}: {email}"]
    for c in contracts:
        rows.append(f"{t(lang, 'w.contract')}: {c}")
    if reference:
        rows.append(f"{t(lang, 'w.reference')}: {reference}")
    rows.append(f"{t(lang, 'w.submitted')}: {when(submitted_at, lang)}")
    parts = [t(lang, "w.intro"), "\n".join(rows)]
    parts.append(t(lang, "w.verify", url=verify_url, hours=verify_hours) if verify_url else t(lang, "w.next"))
    parts += _foot(lang)
    return t(lang, "w.subject"), "\n\n".join(parts)


def withdrawal_result(lang: Optional[str], *, submitted_at, outcomes: Iterable[dict],
                      needs_review: bool = False) -> tuple[str, str]:
    """``outcomes``: ``{contract, refund_cents, currency}`` per withdrawn contract."""
    lang = norm_lang(lang)
    parts = [t(lang, "r.intro", when=when(submitted_at, lang))]
    lines = []
    for o in outcomes:
        lines.append(t(lang, "r.cancelled", contract=o["contract"]))
        if int(o.get("refund_cents") or 0) > 0:
            lines.append(t(lang, "r.refund", contract=o["contract"],
                           amount=money(o["refund_cents"], lang, o.get("currency") or "eur")))
        else:
            lines.append(t(lang, "r.norefund", contract=o["contract"]))
    if lines:
        parts.append("\n".join(lines))
        parts.append(t(lang, "r.foot"))
    if needs_review:
        parts.append(t(lang, "r.review"))
    parts += _foot(lang)
    return t(lang, "r.subject"), "\n\n".join(parts)


def notice_ack(lang: Optional[str], *, ref: str, submitted_at, category: str = "other", **_ignored) -> tuple[str, str]:
    """The Art. 16(4) confirmation of receipt. It carries only what AdPilot itself
    sets — the reference, the time and the category chosen from a fixed list — never
    the free text, URL or name typed into the public form: the form must not be usable
    to send arbitrary text to any address under the company's name."""
    from .legal_forms import CATEGORIES, r

    lang = norm_lang(lang)
    cat = r(lang, "cat." + (category if category in CATEGORIES else "other"))
    parts = [t(lang, "n.intro", when=when(submitted_at, lang), ref=ref), f"{r(lang, 'category')}: {cat}"]
    parts += _foot(lang)
    return t(lang, "n.subject"), "\n\n".join(parts)


def notice_operator(*, ref: str, submitted_at, url: str, reason: str, name: str, email: str, category: str,
                    lang: str, good_faith: bool) -> tuple[str, str]:
    """The notice as the operator receives it (English: an internal message)."""
    body = "\n".join([
        f"DSA Art. 16 notice {ref}", f"Submitted: {when(submitted_at)}", f"Category: {category}",
        f"Content: {url}", f"Reasons: {reason}", f"Notifier: {name} <{email}>", f"Language: {lang}",
        f"Good-faith statement confirmed: {'yes' if good_faith else 'no'}",
        "Decide without undue delay, inform the notifier and, if content is restricted, send the user a "
        "statement of reasons (DSA Art. 16(5), 17).",
    ])
    return f"[AdPilot] Notice of illegal content {ref}", body
