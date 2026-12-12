"""Server-rendered forms on the public site: the withdrawal function (``/withdraw``,
Consumer Rights Directive Art. 11a) and the notice of illegal content (``/report``,
Digital Services Act Art. 16).

Plain HTML forms that POST to their own path: they work without JavaScript and need no
inline script (CSP). Every value that reaches HTML goes through :func:`html.escape`.
The pages are wrapped by :func:`adpilot.public_site.shell` and served through
:func:`adpilot.public_site.respond` (footer, hreflang, nonce CSP).
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from typing import Iterable, Optional

from . import company
from .legal_texts import norm_lang

# --------------------------------------------------------------------------- #
# strings
# --------------------------------------------------------------------------- #
W: dict[str, dict[str, str]] = {
    "en": {
        "intro": ("You have the right to withdraw from a contract concluded with us within 14 days, without "
                  "giving any reason. Use this form, or send us any other clear statement, for example by email "
                  "to {email}."),
        "instr_link": "Withdrawal instructions and model withdrawal form",
        "renew_hint": ("Only want to stop the renewal? Cancel your subscription in the studio under Billing; it "
                       "then ends at the end of the period you have paid for."),
        "signed_in": "Signed in as {email}. The statement is made for this account.",
        "name": "Your name", "email": "Email address of your account", "contract": "Contract",
        "contract_help": ("For example the plan or pack and the date of purchase, or the order number in your "
                          "confirmation email."),
        "email_help": ("We send a confirmation link to this address. Your statement counts from the moment you "
                       "send this form; the link only confirms that it comes from you."),
        "choose_h": "Contracts you can withdraw from",
        "concluded": "concluded {date}, withdrawal possible until {deadline}",
        "none": ("No contract of this account can be withdrawn from online at the moment: the 14-day period has "
                 "ended, or nothing has been bought. If you believe this is wrong, use the form below or write "
                 "to {email}."),
        "need_one": "Select at least one contract.",
        "missing": "Please give your name, a valid email address and the contract.",
        "rate": "Too many requests. Please try again later.",
        "not_eligible": "The 14-day withdrawal period for this contract has ended.",
        "already": "We have already received a withdrawal from this contract.",
        "unknown": "This contract does not belong to your account.",
        "failed": ("We have recorded your statement but could not complete the refund automatically. Our team "
                   "has been notified and will complete it; you do not need to do anything."),
        "done_h": "Withdrawal received",
        "done_p": "We received your withdrawal statement on {when}. A confirmation has been sent to {email}.",
        "cancelled": "Ended: {contract}.",
        "refund_line": "Refund: {amount} to the payment method you used.",
        "refund_time": "Refunds are made no later than 14 days after we received your statement.",
        "sent_h": "Please check your email",
        "sent_p": ("Your statement was recorded on {when}. We have sent a confirmation link to {email}; please "
                   "open it within {hours} hours. If the address does not belong to an account owner, our team "
                   "will handle your statement and reply to you by email."),
        "verify_h": "Confirm your withdrawal",
        "verify_p": "Withdrawal statement of {name}, recorded on {when}. Select the contracts it concerns:",
        "verify_none": ("We found no contract for this address that can be withdrawn from automatically. Confirm "
                        "to send your statement to our team; we will reply by email."),
        "bad_link": "This link is invalid or has expired. Please submit the form again.",
        "link_used": "This link has already been used.",
        "review_h": "Statement forwarded",
        "review_p": "Your statement of {when} has been forwarded to our team, which will reply to you by email.",
        "member_note": ("Only the account owner or a member allowed to manage billing can withdraw for this "
                        "account here. You can still send a statement with the form below."),
    },
    "ro": {
        "intro": ("Aveți dreptul de a vă retrage dintr-un contract încheiat cu noi în termen de 14 zile, fără a "
                  "indica motivul. Folosiți acest formular sau trimiteți-ne orice altă declarație clară, de "
                  "exemplu prin e-mail la {email}."),
        "instr_link": "Instrucțiuni privind retragerea și formularul-tip de retragere",
        "renew_hint": ("Doriți doar să opriți reînnoirea? Anulați abonamentul în studio, la Facturare; acesta se "
                       "încheie apoi la sfârșitul perioadei plătite."),
        "signed_in": "Ați intrat în cont ca {email}. Declarația se face pentru acest cont.",
        "name": "Numele dumneavoastră", "email": "Adresa de e-mail a contului", "contract": "Contractul",
        "contract_help": ("De exemplu planul sau pachetul și data cumpărării, ori numărul comenzii din e-mailul "
                          "de confirmare."),
        "email_help": ("Trimitem un link de confirmare la această adresă. Declarația produce efecte din momentul "
                       "trimiterii formularului; linkul confirmă doar că provine de la dumneavoastră."),
        "choose_h": "Contracte din care vă puteți retrage",
        "concluded": "încheiat la {date}, retragere posibilă până la {deadline}",
        "none": ("În prezent nu vă puteți retrage online din niciun contract al acestui cont: perioada de 14 zile "
                 "s-a încheiat sau nu s-a cumpărat nimic. Dacă considerați că este o eroare, folosiți "
                 "formularul de mai jos sau scrieți-ne la {email}."),
        "need_one": "Selectați cel puțin un contract.",
        "missing": "Vă rugăm să indicați numele, o adresă de e-mail validă și contractul.",
        "rate": "Prea multe solicitări. Vă rugăm să încercați din nou mai târziu.",
        "not_eligible": "Perioada de retragere de 14 zile pentru acest contract s-a încheiat.",
        "already": "Am primit deja o retragere din acest contract.",
        "unknown": "Acest contract nu aparține contului dumneavoastră.",
        "failed": ("Am înregistrat declarația dumneavoastră, dar nu am putut finaliza automat rambursarea. "
                   "Echipa noastră a fost anunțată și o va finaliza; nu trebuie să faceți nimic."),
        "done_h": "Retragere primită",
        "done_p": ("Am primit declarația dumneavoastră de retragere la {when}. O confirmare a fost trimisă la "
                   "{email}."),
        "cancelled": "Încheiat: {contract}.",
        "refund_line": "Rambursare: {amount}, prin metoda de plată folosită.",
        "refund_time": "Rambursarea se face în cel mult 14 zile de la primirea declarației.",
        "sent_h": "Vă rugăm să vă verificați e-mailul",
        "sent_p": ("Declarația dumneavoastră a fost înregistrată la {when}. Am trimis un link de confirmare la "
                   "{email}; vă rugăm să îl deschideți în {hours} de ore. Dacă adresa nu aparține titularului "
                   "unui cont, echipa noastră va trata declarația și vă va răspunde prin e-mail."),
        "verify_h": "Confirmați retragerea",
        "verify_p": "Declarație de retragere: {name}, înregistrată la {when}. Selectați contractele vizate:",
        "verify_none": ("Nu am găsit pentru această adresă niciun contract din care retragerea să poată fi "
                        "procesată automat. Confirmați pentru a trimite declarația echipei noastre; vă vom "
                        "răspunde prin e-mail."),
        "bad_link": "Acest link nu este valid sau a expirat. Vă rugăm să trimiteți din nou formularul.",
        "link_used": "Acest link a fost deja folosit.",
        "review_h": "Declarație transmisă",
        "review_p": ("Declarația dumneavoastră din {when} a fost transmisă echipei noastre, care vă va răspunde "
                     "prin e-mail."),
        "member_note": ("Doar titularul contului sau un membru care are dreptul să gestioneze facturarea se poate "
                        "retrage aici pentru acest cont. Puteți totuși trimite o declarație prin formularul de "
                        "mai jos."),
    },
    "el": {
        "intro": ("Έχετε το δικαίωμα να υπαναχωρήσετε από σύμβαση που συνάψατε μαζί μας εντός 14 ημερών, χωρίς "
                  "να αναφέρετε τον λόγο. Χρησιμοποιήστε αυτή τη φόρμα ή στείλτε μας οποιαδήποτε άλλη σαφή "
                  "δήλωση, για παράδειγμα με email στο {email}."),
        "instr_link": "Οδηγίες υπαναχώρησης και υπόδειγμα εντύπου υπαναχώρησης",
        "renew_hint": ("Θέλετε μόνο να σταματήσει η ανανέωση; Ακυρώστε τη συνδρομή σας στο studio, στην ενότητα "
                       "Χρέωση· θα λήξει στο τέλος της περιόδου που έχετε πληρώσει."),
        "signed_in": "Έχετε συνδεθεί ως {email}. Η δήλωση γίνεται για αυτόν τον λογαριασμό.",
        "name": "Ονοματεπώνυμο", "email": "Διεύθυνση email του λογαριασμού σας", "contract": "Σύμβαση",
        "contract_help": ("Για παράδειγμα το πρόγραμμα ή το πακέτο και η ημερομηνία αγοράς, ή ο αριθμός "
                          "παραγγελίας στο email επιβεβαίωσης."),
        "email_help": ("Θα στείλουμε σύνδεσμο επιβεβαίωσης σε αυτή τη διεύθυνση. Η δήλωσή σας ισχύει από τη "
                       "στιγμή που υποβάλλετε τη φόρμα· ο σύνδεσμος επιβεβαιώνει μόνο ότι προέρχεται από εσάς."),
        "choose_h": "Συμβάσεις από τις οποίες μπορείτε να υπαναχωρήσετε",
        "concluded": "συνάφθηκε στις {date}, υπαναχώρηση δυνατή έως τις {deadline}",
        "none": ("Αυτή τη στιγμή δεν είναι δυνατή η ηλεκτρονική υπαναχώρηση από καμία σύμβαση αυτού του "
                 "λογαριασμού: η προθεσμία των 14 ημερών έχει λήξει ή δεν έχει γίνει αγορά. Αν πιστεύετε ότι "
                 "πρόκειται για λάθος, χρησιμοποιήστε την παρακάτω φόρμα ή γράψτε μας στο {email}."),
        "need_one": "Επιλέξτε τουλάχιστον μία σύμβαση.",
        "missing": "Συμπληρώστε το ονοματεπώνυμό σας, μια έγκυρη διεύθυνση email και τη σύμβαση.",
        "rate": "Πάρα πολλά αιτήματα. Δοκιμάστε ξανά αργότερα.",
        "not_eligible": "Η προθεσμία υπαναχώρησης 14 ημερών για αυτή τη σύμβαση έχει λήξει.",
        "already": "Έχουμε ήδη λάβει υπαναχώρηση από αυτή τη σύμβαση.",
        "unknown": "Η σύμβαση αυτή δεν ανήκει στον λογαριασμό σας.",
        "failed": ("Καταχωρίσαμε τη δήλωσή σας, αλλά δεν ήταν δυνατό να ολοκληρωθεί αυτόματα η επιστροφή "
                   "χρημάτων. Η ομάδα μας ενημερώθηκε και θα την ολοκληρώσει· δεν χρειάζεται να κάνετε τίποτα."),
        "done_h": "Η υπαναχώρηση ελήφθη",
        "done_p": "Λάβαμε τη δήλωση υπαναχώρησής σας στις {when}. Στάλθηκε επιβεβαίωση στο {email}.",
        "cancelled": "Έληξε: {contract}.",
        "refund_line": "Επιστροφή χρημάτων: {amount} στον τρόπο πληρωμής που χρησιμοποιήσατε.",
        "refund_time": "Η επιστροφή γίνεται το αργότερο εντός 14 ημερών από τη λήψη της δήλωσής σας.",
        "sent_h": "Ελέγξτε το email σας",
        "sent_p": ("Η δήλωσή σας καταχωρίστηκε στις {when}. Στείλαμε σύνδεσμο επιβεβαίωσης στο {email}· ανοίξτε "
                   "τον εντός {hours} ωρών. Αν η διεύθυνση δεν ανήκει σε κάτοχο λογαριασμού, η ομάδα μας θα "
                   "εξετάσει τη δήλωσή σας και θα σας απαντήσει με email."),
        "verify_h": "Επιβεβαιώστε την υπαναχώρησή σας",
        "verify_p": "Δήλωση υπαναχώρησης: {name}, καταχωρίστηκε στις {when}. Επιλέξτε τις συμβάσεις που αφορά:",
        "verify_none": ("Δεν βρέθηκε για αυτή τη διεύθυνση σύμβαση από την οποία η υπαναχώρηση μπορεί να "
                        "διεκπεραιωθεί αυτόματα. Επιβεβαιώστε για να σταλεί η δήλωσή σας στην ομάδα μας· θα σας "
                        "απαντήσουμε με email."),
        "bad_link": "Ο σύνδεσμος δεν είναι έγκυρος ή έχει λήξει. Υποβάλετε ξανά τη φόρμα.",
        "link_used": "Ο σύνδεσμος έχει ήδη χρησιμοποιηθεί.",
        "review_h": "Η δήλωση διαβιβάστηκε",
        "review_p": "Η δήλωσή σας της {when} διαβιβάστηκε στην ομάδα μας, η οποία θα σας απαντήσει με email.",
        "member_note": ("Μόνο ο κάτοχος του λογαριασμού ή μέλος με δικαίωμα διαχείρισης χρεώσεων μπορεί να "
                        "υπαναχωρήσει εδώ για αυτόν τον λογαριασμό. Μπορείτε πάντως να στείλετε δήλωση με την "
                        "παρακάτω φόρμα."),
    },
    "fr": {
        "intro": ("Vous avez le droit de vous rétracter d'un contrat conclu avec nous dans un délai de 14 jours, "
                  "sans donner de motif. Utilisez ce formulaire ou envoyez-nous toute autre déclaration dénuée "
                  "d'ambiguïté, par exemple par e-mail à {email}."),
        "instr_link": "Informations sur la rétractation et modèle de formulaire de rétractation",
        "renew_hint": ("Vous souhaitez seulement arrêter le renouvellement ? Résiliez votre abonnement dans le "
                       "studio, rubrique Facturation ; il prend alors fin à l'issue de la période payée."),
        "signed_in": "Connecté en tant que {email}. La déclaration est faite pour ce compte.",
        "name": "Votre nom", "email": "Adresse e-mail de votre compte", "contract": "Contrat",
        "contract_help": ("Par exemple l'offre ou le pack et la date d'achat, ou le numéro de commande figurant "
                          "dans l'e-mail de confirmation."),
        "email_help": ("Nous envoyons un lien de confirmation à cette adresse. Votre déclaration prend effet dès "
                       "l'envoi de ce formulaire ; le lien confirme seulement qu'elle émane de vous."),
        "choose_h": "Contrats dont vous pouvez vous rétracter",
        "concluded": "conclu le {date}, rétractation possible jusqu'au {deadline}",
        "none": ("Aucun contrat de ce compte ne peut actuellement faire l'objet d'une rétractation en ligne : le "
                 "délai de 14 jours est écoulé ou aucun achat n'a été effectué. Si vous pensez qu'il s'agit "
                 "d'une erreur, utilisez le formulaire ci-dessous ou écrivez-nous à {email}."),
        "need_one": "Sélectionnez au moins un contrat.",
        "missing": "Veuillez indiquer votre nom, une adresse e-mail valide et le contrat.",
        "rate": "Trop de demandes. Veuillez réessayer plus tard.",
        "not_eligible": "Le délai de rétractation de 14 jours de ce contrat est écoulé.",
        "already": "Nous avons déjà reçu une rétractation pour ce contrat.",
        "unknown": "Ce contrat n'appartient pas à votre compte.",
        "failed": ("Nous avons enregistré votre déclaration, mais le remboursement n'a pas pu être effectué "
                   "automatiquement. Notre équipe a été prévenue et le finalisera ; vous n'avez rien à faire."),
        "done_h": "Rétractation reçue",
        "done_p": ("Nous avons reçu votre déclaration de rétractation le {when}. Une confirmation a été envoyée "
                   "à {email}."),
        "cancelled": "Terminé : {contract}.",
        "refund_line": "Remboursement : {amount} sur le moyen de paiement utilisé.",
        "refund_time": "Le remboursement intervient au plus tard 14 jours après la réception de votre déclaration.",
        "sent_h": "Veuillez consulter vos e-mails",
        "sent_p": ("Votre déclaration a été enregistrée le {when}. Nous avons envoyé un lien de confirmation à "
                   "{email} ; veuillez l'ouvrir dans les {hours} heures. Si l'adresse n'appartient pas au "
                   "titulaire d'un compte, notre équipe traitera votre déclaration et vous répondra par e-mail."),
        "verify_h": "Confirmez votre rétractation",
        "verify_p": "Déclaration de rétractation de {name}, enregistrée le {when}. Sélectionnez les contrats concernés :",
        "verify_none": ("Nous n'avons trouvé pour cette adresse aucun contrat dont la rétractation puisse être "
                        "traitée automatiquement. Confirmez pour transmettre votre déclaration à notre équipe ; "
                        "nous vous répondrons par e-mail."),
        "bad_link": "Ce lien n'est pas valide ou a expiré. Veuillez renvoyer le formulaire.",
        "link_used": "Ce lien a déjà été utilisé.",
        "review_h": "Déclaration transmise",
        "review_p": "Votre déclaration du {when} a été transmise à notre équipe, qui vous répondra par e-mail.",
        "member_note": ("Seul le titulaire du compte ou un membre autorisé à gérer la facturation peut se "
                        "rétracter ici pour ce compte. Vous pouvez néanmoins envoyer une déclaration avec le "
                        "formulaire ci-dessous."),
    },
    "de": {
        "intro": ("Sie haben das Recht, einen mit uns geschlossenen Vertrag binnen 14 Tagen ohne Angabe von "
                  "Gründen zu widerrufen. Nutzen Sie dieses Formular oder senden Sie uns eine andere eindeutige "
                  "Erklärung, zum Beispiel per E-Mail an {email}."),
        "instr_link": "Widerrufsbelehrung und Muster-Widerrufsformular",
        "renew_hint": ("Möchten Sie nur die Verlängerung beenden? Kündigen Sie Ihr Abonnement im Studio unter "
                       "Abrechnung; es endet dann mit Ablauf des bezahlten Zeitraums."),
        "signed_in": "Angemeldet als {email}. Die Erklärung gilt für dieses Konto.",
        "name": "Ihr Name", "email": "E-Mail-Adresse Ihres Kontos", "contract": "Vertrag",
        "contract_help": ("Zum Beispiel Tarif oder Paket und Kaufdatum oder die Bestellnummer aus Ihrer "
                          "Bestätigungs-E-Mail."),
        "email_help": ("Wir senden einen Bestätigungslink an diese Adresse. Ihre Erklärung gilt ab dem Absenden "
                       "dieses Formulars; der Link bestätigt nur, dass sie von Ihnen stammt."),
        "choose_h": "Verträge, die Sie widerrufen können",
        "concluded": "geschlossen am {date}, Widerruf möglich bis {deadline}",
        "none": ("Derzeit kann kein Vertrag dieses Kontos online widerrufen werden: Die Frist von 14 Tagen ist "
                 "abgelaufen oder es wurde nichts gekauft. Wenn Sie das für einen Fehler halten, nutzen Sie das "
                 "Formular unten oder schreiben Sie an {email}."),
        "need_one": "Bitte wählen Sie mindestens einen Vertrag aus.",
        "missing": "Bitte geben Sie Ihren Namen, eine gültige E-Mail-Adresse und den Vertrag an.",
        "rate": "Zu viele Anfragen. Bitte versuchen Sie es später erneut.",
        "not_eligible": "Die Widerrufsfrist von 14 Tagen für diesen Vertrag ist abgelaufen.",
        "already": "Für diesen Vertrag haben wir bereits einen Widerruf erhalten.",
        "unknown": "Dieser Vertrag gehört nicht zu Ihrem Konto.",
        "failed": ("Wir haben Ihre Erklärung erfasst, konnten die Erstattung aber nicht automatisch abschließen. "
                   "Unser Team wurde benachrichtigt und erledigt sie; Sie müssen nichts weiter tun."),
        "done_h": "Widerruf eingegangen",
        "done_p": "Wir haben Ihre Widerrufserklärung am {when} erhalten. Eine Bestätigung wurde an {email} gesendet.",
        "cancelled": "Beendet: {contract}.",
        "refund_line": "Erstattung: {amount} auf das verwendete Zahlungsmittel.",
        "refund_time": "Die Erstattung erfolgt spätestens 14 Tage nach Eingang Ihrer Erklärung.",
        "sent_h": "Bitte prüfen Sie Ihr E-Mail-Postfach",
        "sent_p": ("Ihre Erklärung wurde am {when} erfasst. Wir haben einen Bestätigungslink an {email} gesendet; "
                   "bitte öffnen Sie ihn innerhalb von {hours} Stunden. Gehört die Adresse keinem Kontoinhaber, "
                   "bearbeitet unser Team Ihre Erklärung und antwortet Ihnen per E-Mail."),
        "verify_h": "Bestätigen Sie Ihren Widerruf",
        "verify_p": "Widerrufserklärung von {name}, erfasst am {when}. Wählen Sie die betroffenen Verträge aus:",
        "verify_none": ("Für diese Adresse haben wir keinen Vertrag gefunden, dessen Widerruf automatisch "
                        "bearbeitet werden kann. Bestätigen Sie, um Ihre Erklärung an unser Team zu senden; wir "
                        "antworten Ihnen per E-Mail."),
        "bad_link": "Dieser Link ist ungültig oder abgelaufen. Bitte senden Sie das Formular erneut ab.",
        "link_used": "Dieser Link wurde bereits verwendet.",
        "review_h": "Erklärung weitergeleitet",
        "review_p": "Ihre Erklärung vom {when} wurde an unser Team weitergeleitet, das Ihnen per E-Mail antwortet.",
        "member_note": ("Nur der Kontoinhaber oder ein Mitglied mit der Berechtigung zur Abrechnungsverwaltung "
                        "kann hier für dieses Konto widerrufen. Sie können dennoch mit dem Formular unten eine "
                        "Erklärung senden."),
    },
}

CATEGORIES = ("ip", "privacy", "hate", "fraud", "csam", "other")

R: dict[str, dict[str, str]] = {
    "en": {
        "intro": ("Use this form to tell us about content on AdPilot that you consider illegal (EU Digital "
                  "Services Act, Art. 16). For bugs and questions about the product, please use the report "
                  "function in the studio instead."),
        "url": "Exact URL or other reference to the content",
        "url_help": ("The full address of the content or, if it has none, a precise description (for example the "
                     "brand, the post and the date)."),
        "category": "Type of illegality",
        "cat.ip": "Infringement of intellectual property (copyright, trademark)",
        "cat.privacy": "Unlawful use of personal data or images of persons",
        "cat.hate": "Illegal hate speech, incitement to violence or terrorist content",
        "cat.fraud": "Fraud, scams or misleading advertising",
        "cat.csam": "Child sexual abuse material",
        "cat.other": "Other illegal content",
        "reason": "Why you consider the content illegal",
        "reason_help": "Please explain as precisely as you can, and name the law concerned if you know it.",
        "name": "Your name", "email": "Your email address",
        "optional_note": "For notices about child sexual abuse material, name and email address are optional.",
        "good_faith": ("I confirm in good faith that the information and allegations in this notice are accurate "
                       "and complete."),
        "submit": "Send notice",
        "missing": "Please give the URL or reference, the reasons, your name and a valid email address.",
        "good_faith_req": "Please confirm the good-faith statement.",
        "rate": "Too many requests. Please try again later.",
        "done_h": "Notice received",
        "done_p": "Thank you. Your notice {ref} was received on {when}.",
        "done_mail": ("We have sent an acknowledgement to {email} and will inform you of our decision and of the "
                      "possibilities to seek redress."),
        "done_anon": "As you did not give an email address, we cannot inform you of our decision.",
    },
    "ro": {
        "intro": ("Folosiți acest formular pentru a ne semnala conținut de pe AdPilot pe care îl considerați "
                  "ilegal (Regulamentul UE privind serviciile digitale, art. 16). Pentru erori și întrebări despre "
                  "produs, vă rugăm să folosiți funcția de raportare din studio."),
        "url": "Adresa URL exactă sau altă referință la conținut",
        "url_help": ("Adresa completă a conținutului sau, dacă nu are una, o descriere precisă (de exemplu "
                     "brandul, postarea și data)."),
        "category": "Tipul de ilegalitate",
        "cat.ip": "Încălcarea proprietății intelectuale (drepturi de autor, mărci)",
        "cat.privacy": "Utilizarea ilegală a datelor personale sau a imaginii unor persoane",
        "cat.hate": "Discurs ilegal de incitare la ură, instigare la violență sau conținut terorist",
        "cat.fraud": "Fraudă, înșelătorie sau publicitate înșelătoare",
        "cat.csam": "Materiale cu abuz sexual asupra copiilor",
        "cat.other": "Alt conținut ilegal",
        "reason": "De ce considerați conținutul ilegal",
        "reason_help": "Vă rugăm să explicați cât mai precis și să indicați legea încălcată, dacă o cunoașteți.",
        "name": "Numele dumneavoastră", "email": "Adresa dumneavoastră de e-mail",
        "optional_note": ("Pentru notificările privind materiale cu abuz sexual asupra copiilor, numele și adresa "
                          "de e-mail sunt opționale."),
        "good_faith": ("Confirm cu bună-credință că informațiile și afirmațiile din această notificare sunt "
                       "corecte și complete."),
        "submit": "Trimiteți notificarea",
        "missing": "Vă rugăm să indicați adresa URL sau referința, motivele, numele și o adresă de e-mail validă.",
        "good_faith_req": "Vă rugăm să confirmați declarația de bună-credință.",
        "rate": "Prea multe solicitări. Vă rugăm să încercați din nou mai târziu.",
        "done_h": "Notificare primită",
        "done_p": "Vă mulțumim. Notificarea dumneavoastră {ref} a fost primită la {when}.",
        "done_mail": ("Am trimis o confirmare de primire la {email} și vă vom informa despre decizia noastră și "
                      "despre căile de atac disponibile."),
        "done_anon": "Deoarece nu ați indicat o adresă de e-mail, nu vă putem informa despre decizia noastră.",
    },
    "el": {
        "intro": ("Χρησιμοποιήστε αυτή τη φόρμα για να μας ενημερώσετε για περιεχόμενο στο AdPilot που θεωρείτε "
                  "παράνομο (Πράξη της ΕΕ για τις ψηφιακές υπηρεσίες, άρθρο 16). Για σφάλματα και ερωτήσεις "
                  "σχετικά με το προϊόν, χρησιμοποιήστε τη λειτουργία αναφοράς μέσα στο studio."),
        "url": "Ακριβής διεύθυνση URL ή άλλη αναφορά στο περιεχόμενο",
        "url_help": ("Η πλήρης διεύθυνση του περιεχομένου ή, αν δεν υπάρχει, ακριβής περιγραφή (για παράδειγμα "
                     "η επωνυμία, η ανάρτηση και η ημερομηνία)."),
        "category": "Είδος παρανομίας",
        "cat.ip": "Προσβολή διανοητικής ιδιοκτησίας (πνευματικά δικαιώματα, σήματα)",
        "cat.privacy": "Παράνομη χρήση προσωπικών δεδομένων ή εικόνας προσώπων",
        "cat.hate": "Παράνομη ρητορική μίσους, υποκίνηση βίας ή τρομοκρατικό περιεχόμενο",
        "cat.fraud": "Απάτη ή παραπλανητική διαφήμιση",
        "cat.csam": "Υλικό σεξουαλικής κακοποίησης παιδιών",
        "cat.other": "Άλλο παράνομο περιεχόμενο",
        "reason": "Γιατί θεωρείτε το περιεχόμενο παράνομο",
        "reason_help": ("Εξηγήστε όσο το δυνατόν ακριβέστερα και αναφέρετε τη σχετική νομοθεσία, αν τη "
                        "γνωρίζετε."),
        "name": "Ονοματεπώνυμο", "email": "Διεύθυνση email",
        "optional_note": ("Για αναφορές υλικού σεξουαλικής κακοποίησης παιδιών, το ονοματεπώνυμο και η "
                          "διεύθυνση email είναι προαιρετικά."),
        "good_faith": ("Δηλώνω καλή τη πίστει ότι οι πληροφορίες και οι ισχυρισμοί της παρούσας αναφοράς είναι "
                       "ακριβείς και πλήρεις."),
        "submit": "Αποστολή αναφοράς",
        "missing": ("Συμπληρώστε τη διεύθυνση URL ή την αναφορά, τους λόγους, το ονοματεπώνυμό σας και μια "
                    "έγκυρη διεύθυνση email."),
        "good_faith_req": "Επιβεβαιώστε τη δήλωση καλής πίστης.",
        "rate": "Πάρα πολλά αιτήματα. Δοκιμάστε ξανά αργότερα.",
        "done_h": "Η αναφορά ελήφθη",
        "done_p": "Σας ευχαριστούμε. Η αναφορά σας {ref} ελήφθη στις {when}.",
        "done_mail": ("Στείλαμε επιβεβαίωση παραλαβής στο {email} και θα σας ενημερώσουμε για την απόφασή μας "
                      "και για τα διαθέσιμα μέσα προσφυγής."),
        "done_anon": "Επειδή δεν δώσατε διεύθυνση email, δεν μπορούμε να σας ενημερώσουμε για την απόφασή μας.",
    },
    "fr": {
        "intro": ("Utilisez ce formulaire pour nous signaler un contenu présent sur AdPilot que vous estimez "
                  "illicite (règlement européen sur les services numériques, art. 16). Pour les bugs et les "
                  "questions sur le produit, utilisez plutôt la fonction de signalement du studio."),
        "url": "URL exacte ou autre référence du contenu",
        "url_help": ("L'adresse complète du contenu ou, à défaut, une description précise (par exemple la marque, "
                     "la publication et la date)."),
        "category": "Type d'illégalité",
        "cat.ip": "Atteinte à la propriété intellectuelle (droit d'auteur, marque)",
        "cat.privacy": "Utilisation illicite de données personnelles ou de l'image de personnes",
        "cat.hate": "Discours de haine illicite, incitation à la violence ou contenu à caractère terroriste",
        "cat.fraud": "Fraude, escroquerie ou publicité trompeuse",
        "cat.csam": "Matériel pédopornographique",
        "cat.other": "Autre contenu illicite",
        "reason": "Pourquoi vous estimez le contenu illicite",
        "reason_help": ("Expliquez aussi précisément que possible et citez la règle de droit concernée si vous la "
                        "connaissez."),
        "name": "Votre nom", "email": "Votre adresse e-mail",
        "optional_note": ("Pour les signalements de matériel pédopornographique, le nom et l'adresse e-mail sont "
                          "facultatifs."),
        "good_faith": ("Je confirme de bonne foi que les informations et allégations contenues dans ce "
                       "signalement sont exactes et complètes."),
        "submit": "Envoyer le signalement",
        "missing": "Veuillez indiquer l'URL ou la référence, les raisons, votre nom et une adresse e-mail valide.",
        "good_faith_req": "Veuillez confirmer la déclaration de bonne foi.",
        "rate": "Trop de demandes. Veuillez réessayer plus tard.",
        "done_h": "Signalement reçu",
        "done_p": "Merci. Votre signalement {ref} a été reçu le {when}.",
        "done_mail": ("Nous avons envoyé un accusé de réception à {email} et vous informerons de notre décision "
                      "et des voies de recours possibles."),
        "done_anon": ("Comme vous n'avez pas indiqué d'adresse e-mail, nous ne pourrons pas vous informer de "
                      "notre décision."),
    },
    "de": {
        "intro": ("Mit diesem Formular melden Sie uns Inhalte auf AdPilot, die Sie für rechtswidrig halten "
                  "(EU-Gesetz über digitale Dienste, Art. 16). Für Fehler und Fragen zum Produkt nutzen Sie bitte "
                  "die Meldefunktion im Studio."),
        "url": "Genaue URL oder sonstige Angabe zum Inhalt",
        "url_help": ("Die vollständige Adresse des Inhalts oder, falls es keine gibt, eine genaue Beschreibung "
                     "(zum Beispiel Marke, Beitrag und Datum)."),
        "category": "Art des Rechtsverstoßes",
        "cat.ip": "Verletzung geistigen Eigentums (Urheberrecht, Marke)",
        "cat.privacy": "Rechtswidrige Verwendung personenbezogener Daten oder von Personenbildnissen",
        "cat.hate": "Rechtswidrige Hassrede, Aufruf zu Gewalt oder terroristische Inhalte",
        "cat.fraud": "Betrug oder irreführende Werbung",
        "cat.csam": "Darstellungen sexuellen Missbrauchs von Kindern",
        "cat.other": "Sonstige rechtswidrige Inhalte",
        "reason": "Warum Sie den Inhalt für rechtswidrig halten",
        "reason_help": ("Bitte begründen Sie so genau wie möglich und nennen Sie die betroffene Rechtsvorschrift, "
                        "falls Sie sie kennen."),
        "name": "Ihr Name", "email": "Ihre E-Mail-Adresse",
        "optional_note": ("Bei Meldungen von Darstellungen sexuellen Missbrauchs von Kindern sind Name und "
                          "E-Mail-Adresse freiwillig."),
        "good_faith": ("Ich bestätige in gutem Glauben, dass die Angaben und Behauptungen in dieser Meldung "
                       "richtig und vollständig sind."),
        "submit": "Meldung senden",
        "missing": ("Bitte geben Sie die URL oder Angabe zum Inhalt, die Begründung, Ihren Namen und eine gültige "
                    "E-Mail-Adresse an."),
        "good_faith_req": "Bitte bestätigen Sie die Erklärung zum guten Glauben.",
        "rate": "Zu viele Anfragen. Bitte versuchen Sie es später erneut.",
        "done_h": "Meldung eingegangen",
        "done_p": "Vielen Dank. Ihre Meldung {ref} ist am {when} eingegangen.",
        "done_mail": ("Wir haben eine Eingangsbestätigung an {email} gesendet und informieren Sie über unsere "
                      "Entscheidung und die möglichen Rechtsbehelfe."),
        "done_anon": ("Da Sie keine E-Mail-Adresse angegeben haben, können wir Sie nicht über unsere Entscheidung "
                      "informieren."),
    },
}


def w(lang: str, key: str, **kw) -> str:
    s = W.get(norm_lang(lang), W["en"]).get(key) or W["en"][key]
    return s.format(**kw) if kw else s


def r(lang: str, key: str, **kw) -> str:
    s = R.get(norm_lang(lang), R["en"]).get(key) or R["en"][key]
    return s.format(**kw) if kw else s


# --------------------------------------------------------------------------- #
# HTML helpers (every value escaped)
# --------------------------------------------------------------------------- #
def _p(text: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return f"<p{c}>{escape(text)}</p>"


def _p_mail(template: str) -> str:
    """A paragraph whose ``{email}`` becomes a mailto link to the company address."""
    pre, _, post = template.partition("{email}")
    mail = f'<a href="mailto:{escape(company.EMAIL)}">{escape(company.EMAIL)}</a>'
    return f"<p>{escape(pre)}{mail}{escape(post)}</p>"


def _alert(msg: Optional[str]) -> str:
    return f'<p class="ps-alert" role="alert">{escape(msg)}</p>' if msg else ""


def _field(name: str, label: str, value: str = "", *, kind: str = "text", required: bool = True,
           help_text: str = "", maxlength: int = 200, autocomplete: str = "", readonly: bool = False) -> str:
    hid = f"{name}-help"
    attrs = [f'id="f-{name}"', f'name="{name}"', f'type="{kind}"', f'maxlength="{maxlength}"',
             f'value="{escape(value or "")}"']
    if required:
        attrs.append("required")
    if readonly:
        attrs.append("readonly")
    if autocomplete:
        attrs.append(f'autocomplete="{autocomplete}"')
    if help_text:
        attrs.append(f'aria-describedby="{hid}"')
    help_html = f'<span class="ps-help" id="{hid}">{escape(help_text)}</span>' if help_text else ""
    return (f'<div class="ps-field"><label for="f-{name}">{escape(label)}</label>'
            f'<input {" ".join(attrs)}>{help_html}</div>')


def _hidden(name: str, value: str) -> str:
    return f'<input type="hidden" name="{escape(name)}" value="{escape(value)}">'


def _day(ts) -> str:
    try:
        return datetime.fromtimestamp(float(ts), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _contract_list(lang: str, contracts: Iterable[dict], checked: Iterable[str] = ()) -> str:
    checked = set(checked)
    rows = []
    for c in contracts:
        cid = str(c["id"])
        on = " checked" if cid in checked else ""
        meta = w(lang, "concluded", date=_day(c["concluded"]), deadline=_day(c["deadline"]))
        rows.append(f'<li><label class="ps-check"><input type="checkbox" name="contract" value="{escape(cid)}"'
                    f'{on}><span><strong>{escape(c["label"])}</strong>'
                    f'<span class="ps-help">{escape(meta)}</span></span></label></li>')
    return f'<ul class="ps-list">{"".join(rows)}</ul>'


def _confirm_button(lang: str) -> str:
    # Art. 11a(3): the confirmation function is labelled "confirm withdrawal" or an
    # equally unambiguous formulation, and nothing else.
    return (f'<button class="ps-btn" type="submit">'
            f'{escape(company.CONFIRM_WITHDRAWAL_LABEL[norm_lang(lang)])}</button>')


def _head_withdraw(lang: str) -> str:
    from .public_site import page_url

    return (_p_mail(w(lang, "intro"))
            + f'<p><a href="{escape(page_url("/terms", lang))}#withdrawal">{escape(w(lang, "instr_link"))}</a></p>'
            + _p(w(lang, "renew_hint"), "ps-note"))


# --------------------------------------------------------------------------- #
# /withdraw
# --------------------------------------------------------------------------- #
def withdraw_form(lang: str, *, user_email: str = "", may_withdraw: bool = False,
                  contracts: Optional[list] = None, values: Optional[dict] = None,
                  error: Optional[str] = None) -> str:
    """The withdrawal page body. Signed in with the right to manage billing: the
    account's eligible contracts, pre-selected for the statement. Otherwise (or when no
    contract is eligible): the statement form with name, account email and contract."""
    lang = norm_lang(lang)
    v = values or {}
    out = [_head_withdraw(lang), _alert(error)]
    if user_email and may_withdraw and contracts:
        out.append(_p(w(lang, "signed_in", email=user_email)))
        out.append(f'<form class="ps-form" method="post" action="/withdraw?lang={lang}">'
                   + _hidden("mode", "account") + _hidden("lang", lang)
                   + _field("name", w(lang, "name"), v.get("name", ""), maxlength=120, autocomplete="name")
                   + f'<fieldset class="ps-field"><legend>{escape(w(lang, "choose_h"))}</legend>'
                   + _contract_list(lang, contracts, v.get("contracts") or [c["id"] for c in contracts])
                   + "</fieldset>" + _confirm_button(lang) + "</form>")
        return "".join(out)
    if user_email and may_withdraw:
        out.append(_p_mail(w(lang, "none")))
    elif user_email:
        out.append(_p(w(lang, "member_note"), "ps-note"))
    email_value = v.get("email", user_email or "")
    out.append(f'<form class="ps-form" method="post" action="/withdraw?lang={lang}">'
               + _hidden("mode", "email") + _hidden("lang", lang)
               + _field("name", w(lang, "name"), v.get("name", ""), maxlength=120, autocomplete="name")
               + _field("email", w(lang, "email"), email_value, kind="email", maxlength=200,
                        autocomplete="email", help_text=w(lang, "email_help"))
               + _field("reference", w(lang, "contract"), v.get("reference", ""), maxlength=300,
                        help_text=w(lang, "contract_help"))
               + _confirm_button(lang) + "</form>")
    return "".join(out)


def withdraw_done(lang: str, *, when: str, email: str, results: list, errors: list) -> str:
    from .legal_mail import money

    lang = norm_lang(lang)
    out = [_p(w(lang, "done_p", when=when, email=email), "ps-ok")]
    items = []
    for res in results:
        line = w(lang, "cancelled", contract=res["contract"])
        if int(res.get("refund_cents") or 0) > 0:
            line += " " + w(lang, "refund_line", amount=money(int(res["refund_cents"]), lang,
                                                             res.get("currency") or "eur"))
        items.append(f"<li>{escape(line)}</li>")
    if items:
        out.append(f'<ul class="ps-list">{"".join(items)}</ul>')
    if any(int(x.get("refund_cents") or 0) > 0 for x in results):
        out.append(_p(w(lang, "refund_time")))
    if errors:
        out.append(_p(w(lang, "failed"), "ps-note"))
    return "".join(out)


def withdraw_sent(lang: str, *, when: str, email: str, hours: int) -> str:
    return _p(w(lang, "sent_p", when=when, email=email, hours=hours), "ps-ok")


def withdraw_verify(lang: str, *, name: str, when: str, rid: str, sig: str, contracts: list,
                    error: Optional[str] = None, checked: Iterable[str] = ()) -> str:
    """The confirmation page of an emailed link. Only ``checked`` (the contracts the
    statement's reference names) are pre-ticked, never every contract of the account."""
    lang = norm_lang(lang)
    body = [_alert(error)]
    if contracts:
        body.append(_p(w(lang, "verify_p", name=name, when=when)))
        inner = _contract_list(lang, contracts, checked)
    else:
        body.append(_p(w(lang, "verify_none")))
        inner = ""
    body.append(f'<form class="ps-form" method="post" action="/withdraw/verify?lang={lang}">'
                + _hidden("r", rid) + _hidden("s", sig) + _hidden("lang", lang)
                + inner + _confirm_button(lang) + "</form>")
    return "".join(body)


def withdraw_message(lang: str, key: str, **kw) -> str:
    return _p(w(lang, key, **kw), "ps-ok" if key.endswith("_p") else "")


# --------------------------------------------------------------------------- #
# /report
# --------------------------------------------------------------------------- #
def report_form(lang: str, *, values: Optional[dict] = None, error: Optional[str] = None) -> str:
    lang = norm_lang(lang)
    v = values or {}
    cat = v.get("category") or "other"
    opts = "".join(f'<option value="{c}"' + (" selected" if c == cat else "") + f">{escape(r(lang, 'cat.' + c))}"
                   "</option>" for c in CATEGORIES)
    reason = escape(v.get("reason", ""))
    gf = " checked" if v.get("good_faith") else ""
    return (
        _p(r(lang, "intro")) + _alert(error)
        + f'<form class="ps-form" method="post" action="/report?lang={lang}">' + _hidden("lang", lang)
        + _field("url", r(lang, "url"), v.get("url", ""), maxlength=2000, help_text=r(lang, "url_help"))
        + f'<div class="ps-field"><label for="f-category">{escape(r(lang, "category"))}</label>'
          f'<select id="f-category" name="category">{opts}</select></div>'
        + f'<div class="ps-field"><label for="f-reason">{escape(r(lang, "reason"))}</label>'
          f'<textarea id="f-reason" name="reason" rows="6" maxlength="5000" required '
          f'aria-describedby="reason-help">{reason}</textarea>'
          f'<span class="ps-help" id="reason-help">{escape(r(lang, "reason_help"))}</span></div>'
        + _field("name", r(lang, "name"), v.get("name", ""), required=False, maxlength=120, autocomplete="name")
        + _field("email", r(lang, "email"), v.get("email", ""), kind="email", required=False, maxlength=200,
                 autocomplete="email", help_text=r(lang, "optional_note"))
        + f'<div class="ps-field"><label class="ps-check"><input type="checkbox" name="good_faith" value="1" '
          f'required{gf}><span>{escape(r(lang, "good_faith"))}</span></label></div>'
        + f'<button class="ps-btn" type="submit">{escape(r(lang, "submit"))}</button></form>'
    )


def report_done(lang: str, *, ref: str, when: str, email: str) -> str:
    out = _p(r(lang, "done_p", ref=ref, when=when), "ps-ok")
    out += _p(r(lang, "done_mail", email=email)) if email else _p(r(lang, "done_anon"))
    return out
