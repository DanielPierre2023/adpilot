// Billing view: current plan and status, usage meters, plan cards (monthly / annual),
// credit packs and add-ons, invoices, the Stripe Customer Portal, email verification,
// and an upgrade prompt whenever an API call answers 402 (plan limit / no credits).
// Uses only the window.AdPilot API (ARCHITECTURE.md > Studio extensions). DOM is built
// with textContent; links pass AdPilot.safeUrl; checkout/portal redirects must be https.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'bill.ov.title': 'Overage', 'bill.ov.hint': 'Keep generating and publishing past your allowance, billed per extra unit up to a monthly cap you set. Off unless you turn it on.',
      'bill.ov.perCredit': '{p} per extra credit', 'bill.ov.perPublish': '{p} per extra publish',
      'bill.ov.toggle': 'Allow overage', 'bill.ov.cap': 'Monthly spending cap (€)', 'bill.ov.range': 'Between {min} and {max}.',
      'bill.ov.save': 'Save', 'bill.ov.saved': 'Overage settings saved.', 'bill.ov.usage': 'Overage this period',
      'bill.ov.cost': '{cost} of {cap}', 'bill.ov.off': 'Off', 'bill.ov.ineligible': 'Overage is available on paid plans.',
      'bill.ov.capBad': 'Enter a cap between {min} and {max}.',
      'bill.up.overage': 'You can also turn on overage in Billing to keep going.', 'bill.up.capReached': 'Your monthly overage cap is reached.', 'bill.up.inactive': 'Your last payment failed — update your payment method to continue.',
      'bill.creditsOnce.one': '{n} credit, one-time', 'bill.creditsOnce.few': '{n} credits, one-time', 'bill.creditsOnce.other': '{n} credits, one-time',
      'bill.date': 'Date', 'bill.amount': 'Amount',
      'bill.nav': 'Billing', 'bill.title': 'Plan & billing', 'bill.current': 'Current plan',
      'bill.status.active': 'Active', 'bill.status.trialing': 'Trial', 'bill.status.past_due': 'Payment failed',
      'bill.status.canceled': 'Canceled', 'bill.status.trial': 'Free', 'bill.status.free': 'Free',
      'bill.renews': 'Renews', 'bill.ends': 'Ends', 'bill.trialEnds': 'Trial ends', 'bill.resets': 'Allowance resets',
      'bill.trialCap': 'Trial allowance: {credits} credits and {publishes} publishes until your first payment',
      'bill.pastDue': 'Your last payment failed. Update your payment method to keep generating — after 7 days the account becomes read-only.',
      'bill.hold': 'This account is on hold. Contact support.',
      'bill.cancelSub': 'Cancel subscription', 'bill.cancelHint': 'Ends at the end of the paid period; nothing more is charged.', 'bill.withdraw': 'Withdraw from contract here',
      'bill.manage': 'Manage billing', 'bill.manageHint': 'Payment method, invoices, tax ID, cancel or change plan.',
      'bill.scheduledN.one': '{n} scheduled', 'bill.scheduledN.few': '{n} scheduled', 'bill.scheduledN.other': '{n} scheduled',
      'bill.laterN.one': '{n} more in later periods', 'bill.laterN.few': '{n} more in later periods', 'bill.laterN.other': '{n} more in later periods',
      'bill.usage': 'Usage this period', 'bill.credits': 'Credits', 'bill.publishes': 'Publishes',
      'bill.byo': 'Generations with your own keys', 'bill.brands': 'Brands', 'bill.seats': 'Seats',
      'bill.unlimited': 'Unlimited', 'bill.of': 'of', 'bill.left': 'left', 'bill.purchased': 'purchased',
      'bill.plans': 'Plans', 'bill.monthly': 'Monthly', 'bill.annual': 'Annual', 'bill.save': 'save ~17%',
      'bill.perMonth': '/ month', 'bill.billedYearly': 'billed yearly', 'bill.exVat': 'Prices exclude VAT; VAT is added at checkout for your country.',
      'bill.creditsMo.one': '{n} credit / month', 'bill.creditsMo.few': '{n} credits / month', 'bill.creditsMo.other': '{n} credits / month', 'bill.publishesMo.one': '{n} publish / month', 'bill.publishesMo.few': '{n} publishes / month', 'bill.publishesMo.other': '{n} publishes / month', 'bill.brandsN.one': '{n} brand', 'bill.brandsN.few': '{n} brands', 'bill.brandsN.other': '{n} brands',
      'bill.seatsN.one': '{n} seat', 'bill.seatsN.few': '{n} seats', 'bill.seatsN.other': '{n} seats', 'bill.video': 'Video', 'bill.noVideo': 'No video', 'bill.byoN.one': '{n} own-key generation', 'bill.byoN.few': '{n} own-key generations', 'bill.byoN.other': '{n} own-key generations',
      'bill.feat.cartoon': 'Cartoon style', 'bill.feat.cartoonTrial.one': '{n} cartoon still to try (watermarked)', 'bill.feat.cartoonTrial.few': '{n} cartoon stills to try (watermarked)', 'bill.feat.cartoonTrial.other': '{n} cartoon stills to try (watermarked)',
      'bill.feat.remix': 'Static ad remix', 'bill.feat.clone': 'Video ad clone', 'bill.feat.restyle': 'Own-ad restyle', 'bill.feat.premiumPresenter': 'Premium presenter tier',
      'bill.feat.mascotsN.one': '{n} mascot per brand', 'bill.feat.mascotsN.few': '{n} mascots per brand', 'bill.feat.mascotsN.other': '{n} mascots per brand', 'bill.feat.mascotsAll': 'Mascots: no fixed limit (fair use)',
      'bill.feat.presentersN.one': '{n} presenter per brand', 'bill.feat.presentersN.few': '{n} presenters per brand', 'bill.feat.presentersN.other': '{n} presenters per brand', 'bill.feat.presentersAll': 'Presenters: no fixed limit (fair use)',
      'bill.agent': 'Agent credits from the house', 'bill.agentX.one': '{n} exchange this period', 'bill.agentX.few': '{n} exchanges this period', 'bill.agentX.other': '{n} exchanges this period',
      'bill.feat.agentN.one': '{n} Agent credit a month from the house', 'bill.feat.agentN.few': '{n} Agent credits a month from the house', 'bill.feat.agentN.other': '{n} Agent credits a month from the house', 'bill.feat.agentAll': 'Agent: no fixed limit (fair use)', 'bill.feat.maxim': 'Maxim tier',
      'bill.choose': 'Choose', 'bill.isCurrent': 'Current plan', 'bill.trial.one': 'Start {n}-day trial', 'bill.trial.few': 'Start {n}-day trial', 'bill.trial.other': 'Start {n}-day trial',
      'bill.switch': 'Switch plan', 'bill.contact': 'Contact us', 'bill.enterprise': 'Custom price and limits, set by contract.', 'bill.customPrice': 'Custom price',
      'bill.addons': 'Credits & add-ons', 'bill.pack.one': '{n} credit', 'bill.pack.few': '{n} credits', 'bill.pack.other': '{n} credits', 'bill.pub100': '+100 publishes',
      'bill.brand1': 'Extra brand', 'bill.seat1': 'Extra seat', 'bill.oneOff': 'one-off', 'bill.monthlyAddon': 'per month',
      'bill.buy': 'Buy', 'bill.add': 'Add', 'bill.packsNote': 'Purchased credits never expire while the account is active.',
      'bill.invoices': 'Invoices', 'bill.noInvoices': 'No invoices yet.', 'bill.view': 'View', 'bill.pdf': 'PDF',
      'bill.redirecting': 'Opening secure checkout…', 'bill.notConfigured': 'Payments are not available yet.',
      'bill.noPerm': 'Only the account owner (or a member with billing rights) can change the plan.',
      'bill.house': 'This is the platform operator\'s own workspace; it is never billed. To test checkout, sign up with a separate customer account (another email address).',
      'bill.success': 'Payment received — your plan updates in a few seconds.', 'bill.cancel': 'Checkout cancelled.',
      'bill.updated': 'Billing updated.',
      'bill.verify': 'Verify your email', 'bill.verifyHint': 'The Free plan needs a verified email before you can generate.',
      'bill.sendCode': 'Send code', 'bill.code': '6-digit code', 'bill.confirm': 'Confirm', 'bill.codeSent': 'Code sent — check your inbox.',
      'bill.verified': 'Email verified.',
      'bill.up.quota': 'You have used this period\'s allowance.', 'bill.up.plan': 'Your plan does not include this.',
      'bill.up.email': 'Verify your email to continue.', 'bill.up.see': 'See plans', 'bill.up.close': 'Dismiss',
      'bill.loadFail': 'Could not load billing.'
    },
    ro: {
      'bill.ov.title': 'Depășiri', 'bill.ov.hint': 'Continuă să generezi și să publici peste alocare, facturat pe unitate suplimentară până la un plafon lunar ales de tine. Dezactivat până îl pornești.',
      'bill.ov.perCredit': '{p} pe credit suplimentar', 'bill.ov.perPublish': '{p} pe publicare suplimentară',
      'bill.ov.toggle': 'Permite depășiri', 'bill.ov.cap': 'Plafon lunar de cheltuieli (€)', 'bill.ov.range': 'Între {min} și {max}.',
      'bill.ov.save': 'Salvează', 'bill.ov.saved': 'Setările pentru depășiri au fost salvate.', 'bill.ov.usage': 'Depășiri în această perioadă',
      'bill.ov.cost': '{cost} din {cap}', 'bill.ov.off': 'Dezactivat', 'bill.ov.ineligible': 'Depășirile sunt disponibile pe planurile plătite.',
      'bill.ov.capBad': 'Introdu un plafon între {min} și {max}.',
      'bill.up.overage': 'Poți activa și depășirile din Facturare ca să continui.', 'bill.up.capReached': 'Plafonul lunar pentru depășiri a fost atins.', 'bill.up.inactive': 'Ultima plată a eșuat — actualizează metoda de plată pentru a continua.',
      'bill.creditsOnce.one': '{n} credit, o singură dată', 'bill.creditsOnce.few': '{n} credite, o singură dată', 'bill.creditsOnce.other': '{n} de credite, o singură dată',
      'bill.date': 'Data', 'bill.amount': 'Sumă',
      'bill.nav': 'Facturare', 'bill.title': 'Plan și facturare', 'bill.current': 'Planul curent',
      'bill.status.active': 'Activ', 'bill.status.trialing': 'Perioadă de probă', 'bill.status.past_due': 'Plată eșuată',
      'bill.status.canceled': 'Anulat', 'bill.status.trial': 'Gratuit', 'bill.status.free': 'Gratuit',
      'bill.renews': 'Se reînnoiește', 'bill.ends': 'Se încheie', 'bill.trialEnds': 'Proba se încheie', 'bill.resets': 'Alocarea se resetează',
      'bill.trialCap': 'Alocare de probă: {credits} de credite și {publishes} de publicări până la prima ta plată',
      'bill.pastDue': 'Ultima plată a eșuat. Actualizează metoda de plată pentru a genera în continuare — după 7 zile contul devine doar-citire.',
      'bill.hold': 'Contul este suspendat. Contactează suportul.',
      'bill.cancelSub': 'Anulează abonamentul', 'bill.cancelHint': 'Se încheie la sfârșitul perioadei plătite; nu se mai percepe nimic.', 'bill.withdraw': 'Retrageți-vă din contract aici',
      'bill.manage': 'Gestionează facturarea', 'bill.manageHint': 'Metodă de plată, facturi, cod fiscal, anulare sau schimbare plan.',
      'bill.scheduledN.one': '{n} programată', 'bill.scheduledN.few': '{n} programate', 'bill.scheduledN.other': '{n} programate',
      'bill.laterN.one': 'încă {n} în perioadele următoare', 'bill.laterN.few': 'încă {n} în perioadele următoare', 'bill.laterN.other': 'încă {n} în perioadele următoare',
      'bill.usage': 'Consum în această perioadă', 'bill.credits': 'Credite', 'bill.publishes': 'Publicări',
      'bill.byo': 'Generări cu cheile tale', 'bill.brands': 'Branduri', 'bill.seats': 'Locuri',
      'bill.unlimited': 'Nelimitat', 'bill.of': 'din', 'bill.left': 'rămase', 'bill.purchased': 'cumpărate',
      'bill.plans': 'Planuri', 'bill.monthly': 'Lunar', 'bill.annual': 'Anual', 'bill.save': 'economisești ~17%',
      'bill.perMonth': '/ lună', 'bill.billedYearly': 'facturat anual', 'bill.exVat': 'Prețurile nu includ TVA; TVA-ul țării tale se adaugă la plată.',
      'bill.creditsMo.one': '{n} credit / lună', 'bill.creditsMo.few': '{n} credite / lună', 'bill.creditsMo.other': '{n} de credite / lună', 'bill.publishesMo.one': '{n} publicare / lună', 'bill.publishesMo.few': '{n} publicări / lună', 'bill.publishesMo.other': '{n} de publicări / lună', 'bill.brandsN.one': '{n} brand', 'bill.brandsN.few': '{n} branduri', 'bill.brandsN.other': '{n} de branduri',
      'bill.seatsN.one': '{n} loc', 'bill.seatsN.few': '{n} locuri', 'bill.seatsN.other': '{n} de locuri', 'bill.video': 'Video', 'bill.noVideo': 'Fără video', 'bill.byoN.one': '{n} generare cu chei proprii', 'bill.byoN.few': '{n} generări cu chei proprii', 'bill.byoN.other': '{n} de generări cu chei proprii',
      'bill.feat.cartoon': 'Stil desen animat', 'bill.feat.cartoonTrial.one': '{n} imagine desen animat de probă (cu filigran)', 'bill.feat.cartoonTrial.few': '{n} imagini desen animat de probă (cu filigran)', 'bill.feat.cartoonTrial.other': '{n} de imagini desen animat de probă (cu filigran)',
      'bill.feat.remix': 'Remix de reclamă statică', 'bill.feat.clone': 'Clonă de reclamă video', 'bill.feat.restyle': 'Restilizarea reclamei proprii', 'bill.feat.premiumPresenter': 'Nivel premium pentru prezentatori',
      'bill.feat.mascotsN.one': '{n} mascotă pe brand', 'bill.feat.mascotsN.few': '{n} mascote pe brand', 'bill.feat.mascotsN.other': '{n} de mascote pe brand', 'bill.feat.mascotsAll': 'Mascote: fără limită fixă (utilizare rezonabilă)',
      'bill.feat.presentersN.one': '{n} prezentator pe brand', 'bill.feat.presentersN.few': '{n} prezentatori pe brand', 'bill.feat.presentersN.other': '{n} de prezentatori pe brand', 'bill.feat.presentersAll': 'Prezentatori: fără limită fixă (utilizare rezonabilă)',
      'bill.agent': 'Credite de Agent din partea casei', 'bill.agentX.one': '{n} schimb în această perioadă', 'bill.agentX.few': '{n} schimburi în această perioadă', 'bill.agentX.other': '{n} de schimburi în această perioadă',
      'bill.feat.agentN.one': '{n} credit de Agent pe lună din partea casei', 'bill.feat.agentN.few': '{n} credite de Agent pe lună din partea casei', 'bill.feat.agentN.other': '{n} de credite de Agent pe lună din partea casei', 'bill.feat.agentAll': 'Agent: fără limită fixă (utilizare rezonabilă)', 'bill.feat.maxim': 'Nivelul Maxim',
      'bill.choose': 'Alege', 'bill.isCurrent': 'Planul curent', 'bill.trial.one': 'Începe proba de {n} zi', 'bill.trial.few': 'Începe proba de {n} zile', 'bill.trial.other': 'Începe proba de {n} de zile',
      'bill.switch': 'Schimbă planul', 'bill.contact': 'Contactează-ne', 'bill.enterprise': 'Preț și limite personalizate, stabilite prin contract.', 'bill.customPrice': 'Preț personalizat',
      'bill.addons': 'Credite și suplimente', 'bill.pack.one': '{n} credit', 'bill.pack.few': '{n} credite', 'bill.pack.other': '{n} de credite', 'bill.pub100': '+100 publicări',
      'bill.brand1': 'Brand suplimentar', 'bill.seat1': 'Loc suplimentar', 'bill.oneOff': 'o singură dată', 'bill.monthlyAddon': 'pe lună',
      'bill.buy': 'Cumpără', 'bill.add': 'Adaugă', 'bill.packsNote': 'Creditele cumpărate nu expiră cât timp contul este activ.',
      'bill.invoices': 'Facturi', 'bill.noInvoices': 'Nicio factură încă.', 'bill.view': 'Vezi', 'bill.pdf': 'PDF',
      'bill.redirecting': 'Se deschide plata securizată…', 'bill.notConfigured': 'Plățile nu sunt disponibile încă.',
      'bill.noPerm': 'Doar proprietarul contului (sau un membru cu drept de facturare) poate schimba planul.',
      'bill.house': 'Acesta este spațiul de lucru al operatorului platformei; nu se facturează niciodată. Pentru a testa plata, creați un cont de client separat (altă adresă de e-mail).',
      'bill.success': 'Plata a fost primită — planul se actualizează în câteva secunde.', 'bill.cancel': 'Plata a fost anulată.',
      'bill.updated': 'Facturarea a fost actualizată.',
      'bill.verify': 'Verifică adresa de email', 'bill.verifyHint': 'Planul Gratuit cere un email verificat înainte de generare.',
      'bill.sendCode': 'Trimite codul', 'bill.code': 'Cod din 6 cifre', 'bill.confirm': 'Confirmă', 'bill.codeSent': 'Cod trimis — verifică inboxul.',
      'bill.verified': 'Email verificat.',
      'bill.up.quota': 'Ai folosit alocarea acestei perioade.', 'bill.up.plan': 'Planul tău nu include această funcție.',
      'bill.up.email': 'Verifică emailul pentru a continua.', 'bill.up.see': 'Vezi planurile', 'bill.up.close': 'Închide',
      'bill.loadFail': 'Facturarea nu a putut fi încărcată.'
    },
    el: {
      'bill.ov.title': 'Υπέρβαση', 'bill.ov.hint': 'Συνεχίστε να δημιουργείτε και να δημοσιεύετε πέρα από το όριο του προγράμματός σας, με χρέωση ανά επιπλέον μονάδα έως ένα μηνιαίο όριο που ορίζετε. Ανενεργή μέχρι να την ενεργοποιήσετε.',
      'bill.ov.perCredit': '{p} ανά επιπλέον μονάδα', 'bill.ov.perPublish': '{p} ανά επιπλέον δημοσίευση',
      'bill.ov.toggle': 'Να επιτρέπεται η υπέρβαση', 'bill.ov.cap': 'Μηνιαίο όριο δαπάνης (€)', 'bill.ov.range': 'Από {min} έως {max}.',
      'bill.ov.save': 'Αποθήκευση', 'bill.ov.saved': 'Οι ρυθμίσεις υπέρβασης αποθηκεύτηκαν.', 'bill.ov.usage': 'Υπέρβαση αυτής της περιόδου',
      'bill.ov.cost': '{cost} από {cap}', 'bill.ov.off': 'Ανενεργή', 'bill.ov.ineligible': 'Η υπέρβαση είναι διαθέσιμη στα προγράμματα επί πληρωμή.',
      'bill.ov.capBad': 'Ορίστε όριο από {min} έως {max}.',
      'bill.up.overage': 'Μπορείτε επίσης να ενεργοποιήσετε την υπέρβαση στη Χρέωση για να συνεχίσετε.', 'bill.up.capReached': 'Συμπληρώθηκε το μηνιαίο όριο υπέρβασης.', 'bill.up.inactive': 'Η τελευταία πληρωμή απέτυχε — ενημερώστε τον τρόπο πληρωμής για να συνεχίσετε.',
      'bill.creditsOnce.one': '{n} μονάδα, εφάπαξ', 'bill.creditsOnce.few': '{n} μονάδες, εφάπαξ', 'bill.creditsOnce.other': '{n} μονάδες, εφάπαξ',
      'bill.date': 'Ημερομηνία', 'bill.amount': 'Ποσό',
      'bill.nav': 'Χρέωση', 'bill.title': 'Πρόγραμμα και χρέωση', 'bill.current': 'Τρέχον πρόγραμμα',
      'bill.status.active': 'Ενεργό', 'bill.status.trialing': 'Δοκιμή', 'bill.status.past_due': 'Αποτυχία πληρωμής',
      'bill.status.canceled': 'Ακυρώθηκε', 'bill.status.trial': 'Δωρεάν', 'bill.status.free': 'Δωρεάν',
      'bill.renews': 'Ανανεώνεται', 'bill.ends': 'Λήγει', 'bill.trialEnds': 'Η δοκιμή λήγει', 'bill.resets': 'Το όριο ανανεώνεται',
      'bill.trialCap': 'Όριο δοκιμής: {credits} μονάδες και {publishes} δημοσιεύσεις μέχρι την πρώτη σας πληρωμή',
      'bill.pastDue': 'Η τελευταία πληρωμή απέτυχε. Ενημερώστε τον τρόπο πληρωμής για να συνεχίσετε — μετά από 7 ημέρες ο λογαριασμός γίνεται μόνο για ανάγνωση.',
      'bill.hold': 'Ο λογαριασμός είναι σε αναστολή. Επικοινωνήστε με την υποστήριξη.',
      'bill.cancelSub': 'Ακύρωση συνδρομής', 'bill.cancelHint': 'Λήγει στο τέλος της περιόδου που έχετε πληρώσει· δεν γίνεται άλλη χρέωση.', 'bill.withdraw': 'Πατήστε εδώ για υπαναχώρηση',
      'bill.manage': 'Διαχείριση χρέωσης', 'bill.manageHint': 'Τρόπος πληρωμής, τιμολόγια, ΑΦΜ, ακύρωση ή αλλαγή προγράμματος.',
      'bill.scheduledN.one': '{n} προγραμματισμένη', 'bill.scheduledN.few': '{n} προγραμματισμένες', 'bill.scheduledN.other': '{n} προγραμματισμένες',
      'bill.laterN.one': 'άλλη {n} σε επόμενες περιόδους', 'bill.laterN.few': 'άλλες {n} σε επόμενες περιόδους', 'bill.laterN.other': 'άλλες {n} σε επόμενες περιόδους',
      'bill.usage': 'Χρήση αυτής της περιόδου', 'bill.credits': 'Μονάδες', 'bill.publishes': 'Δημοσιεύσεις',
      'bill.byo': 'Δημιουργίες με δικά σας κλειδιά', 'bill.brands': 'Μάρκες', 'bill.seats': 'Θέσεις',
      'bill.unlimited': 'Απεριόριστο', 'bill.of': 'από', 'bill.left': 'απομένουν', 'bill.purchased': 'αγορασμένες',
      'bill.plans': 'Προγράμματα', 'bill.monthly': 'Μηνιαία', 'bill.annual': 'Ετήσια', 'bill.save': 'εξοικονόμηση ~17%',
      'bill.perMonth': '/ μήνα', 'bill.billedYearly': 'χρέωση ετησίως', 'bill.exVat': 'Οι τιμές δεν περιλαμβάνουν ΦΠΑ· ο ΦΠΑ της χώρας σας προστίθεται στο ταμείο.',
      'bill.creditsMo.one': '{n} μονάδα / μήνα', 'bill.creditsMo.few': '{n} μονάδες / μήνα', 'bill.creditsMo.other': '{n} μονάδες / μήνα', 'bill.publishesMo.one': '{n} δημοσίευση / μήνα', 'bill.publishesMo.few': '{n} δημοσιεύσεις / μήνα', 'bill.publishesMo.other': '{n} δημοσιεύσεις / μήνα', 'bill.brandsN.one': '{n} μάρκα', 'bill.brandsN.few': '{n} μάρκες', 'bill.brandsN.other': '{n} μάρκες',
      'bill.seatsN.one': '{n} θέση', 'bill.seatsN.few': '{n} θέσεις', 'bill.seatsN.other': '{n} θέσεις', 'bill.video': 'Βίντεο', 'bill.noVideo': 'Χωρίς βίντεο', 'bill.byoN.one': '{n} δημιουργία με δικά κλειδιά', 'bill.byoN.few': '{n} δημιουργίες με δικά κλειδιά', 'bill.byoN.other': '{n} δημιουργίες με δικά κλειδιά',
      'bill.feat.cartoon': 'Στιλ καρτούν', 'bill.feat.cartoonTrial.one': '{n} δοκιμαστική εικόνα καρτούν (με υδατογράφημα)', 'bill.feat.cartoonTrial.few': '{n} δοκιμαστικές εικόνες καρτούν (με υδατογράφημα)', 'bill.feat.cartoonTrial.other': '{n} δοκιμαστικές εικόνες καρτούν (με υδατογράφημα)',
      'bill.feat.remix': 'Remix στατικής διαφήμισης', 'bill.feat.clone': 'Κλώνος διαφήμισης βίντεο', 'bill.feat.restyle': 'Ανανέωση ύφους δικής σας διαφήμισης', 'bill.feat.premiumPresenter': 'Premium επίπεδο παρουσιαστών',
      'bill.feat.mascotsN.one': '{n} μασκότ ανά μάρκα', 'bill.feat.mascotsN.few': '{n} μασκότ ανά μάρκα', 'bill.feat.mascotsN.other': '{n} μασκότ ανά μάρκα', 'bill.feat.mascotsAll': 'Μασκότ: χωρίς σταθερό όριο (εύλογη χρήση)',
      'bill.feat.presentersN.one': '{n} παρουσιαστής ανά μάρκα', 'bill.feat.presentersN.few': '{n} παρουσιαστές ανά μάρκα', 'bill.feat.presentersN.other': '{n} παρουσιαστές ανά μάρκα', 'bill.feat.presentersAll': 'Παρουσιαστές: χωρίς σταθερό όριο (εύλογη χρήση)',
      'bill.agent': 'Μονάδες Πράκτορα από το σπίτι', 'bill.agentX.one': '{n} ανταλλαγή αυτή την περίοδο', 'bill.agentX.few': '{n} ανταλλαγές αυτή την περίοδο', 'bill.agentX.other': '{n} ανταλλαγές αυτή την περίοδο',
      'bill.feat.agentN.one': '{n} μονάδα Πράκτορα τον μήνα από το σπίτι', 'bill.feat.agentN.few': '{n} μονάδες Πράκτορα τον μήνα από το σπίτι', 'bill.feat.agentN.other': '{n} μονάδες Πράκτορα τον μήνα από το σπίτι', 'bill.feat.agentAll': 'Πράκτορας: χωρίς σταθερό όριο (εύλογη χρήση)', 'bill.feat.maxim': 'Επίπεδο Maxim',
      'bill.choose': 'Επιλογή', 'bill.isCurrent': 'Τρέχον πρόγραμμα', 'bill.trial.one': 'Δοκιμή {n} ημέρας', 'bill.trial.few': 'Δοκιμή {n} ημερών', 'bill.trial.other': 'Δοκιμή {n} ημερών',
      'bill.switch': 'Αλλαγή προγράμματος', 'bill.contact': 'Επικοινωνία', 'bill.enterprise': 'Τιμή και όρια κατά παραγγελία, βάσει σύμβασης.', 'bill.customPrice': 'Τιμή κατόπιν συμφωνίας',
      'bill.addons': 'Μονάδες και πρόσθετα', 'bill.pack.one': '{n} μονάδα', 'bill.pack.few': '{n} μονάδες', 'bill.pack.other': '{n} μονάδες', 'bill.pub100': '+100 δημοσιεύσεις',
      'bill.brand1': 'Επιπλέον μάρκα', 'bill.seat1': 'Επιπλέον θέση', 'bill.oneOff': 'εφάπαξ', 'bill.monthlyAddon': 'ανά μήνα',
      'bill.buy': 'Αγορά', 'bill.add': 'Προσθήκη', 'bill.packsNote': 'Οι αγορασμένες μονάδες δεν λήγουν όσο ο λογαριασμός είναι ενεργός.',
      'bill.invoices': 'Τιμολόγια', 'bill.noInvoices': 'Δεν υπάρχουν τιμολόγια ακόμη.', 'bill.view': 'Προβολή', 'bill.pdf': 'PDF',
      'bill.redirecting': 'Άνοιγμα ασφαλούς πληρωμής…', 'bill.notConfigured': 'Οι πληρωμές δεν είναι ακόμη διαθέσιμες.',
      'bill.noPerm': 'Μόνο ο κάτοχος του λογαριασμού (ή μέλος με δικαίωμα χρέωσης) μπορεί να αλλάξει πρόγραμμα.',
      'bill.house': 'Αυτός είναι ο χώρος εργασίας του διαχειριστή της πλατφόρμας· δεν χρεώνεται ποτέ. Για να δοκιμάσετε την πληρωμή, δημιουργήστε ξεχωριστό λογαριασμό πελάτη (με άλλη διεύθυνση email).',
      'bill.success': 'Η πληρωμή ελήφθη — το πρόγραμμα ενημερώνεται σε λίγα δευτερόλεπτα.', 'bill.cancel': 'Η πληρωμή ακυρώθηκε.',
      'bill.updated': 'Η χρέωση ενημερώθηκε.',
      'bill.verify': 'Επαλήθευση email', 'bill.verifyHint': 'Το Δωρεάν πρόγραμμα απαιτεί επαληθευμένο email πριν από τη δημιουργία.',
      'bill.sendCode': 'Αποστολή κωδικού', 'bill.code': 'Εξαψήφιος κωδικός', 'bill.confirm': 'Επιβεβαίωση', 'bill.codeSent': 'Ο κωδικός στάλθηκε — ελέγξτε τα εισερχόμενα.',
      'bill.verified': 'Το email επαληθεύτηκε.',
      'bill.up.quota': 'Χρησιμοποιήσατε το όριο αυτής της περιόδου.', 'bill.up.plan': 'Το πρόγραμμά σας δεν το περιλαμβάνει.',
      'bill.up.email': 'Επαληθεύστε το email σας για να συνεχίσετε.', 'bill.up.see': 'Δείτε τα προγράμματα', 'bill.up.close': 'Κλείσιμο',
      'bill.loadFail': 'Δεν ήταν δυνατή η φόρτωση της χρέωσης.'
    },
    fr: {
      'bill.ov.title': 'Dépassement', 'bill.ov.hint': 'Continuez à générer et publier au-delà de votre quota, facturé à l\'unité supplémentaire jusqu\'à un plafond mensuel que vous fixez. Désactivé tant que vous ne l\'activez pas.',
      'bill.ov.perCredit': '{p} par crédit supplémentaire', 'bill.ov.perPublish': '{p} par publication supplémentaire',
      'bill.ov.toggle': 'Autoriser le dépassement', 'bill.ov.cap': 'Plafond de dépenses mensuel (€)', 'bill.ov.range': 'Entre {min} et {max}.',
      'bill.ov.save': 'Enregistrer', 'bill.ov.saved': 'Réglages de dépassement enregistrés.', 'bill.ov.usage': 'Dépassement sur la période',
      'bill.ov.cost': '{cost} sur {cap}', 'bill.ov.off': 'Désactivé', 'bill.ov.ineligible': 'Le dépassement est disponible avec les offres payantes.',
      'bill.ov.capBad': 'Saisissez un plafond entre {min} et {max}.',
      'bill.up.overage': 'Vous pouvez aussi activer le dépassement dans Facturation pour continuer.', 'bill.up.capReached': 'Votre plafond mensuel de dépassement est atteint.', 'bill.up.inactive': 'Votre dernier paiement a échoué — mettez à jour votre moyen de paiement pour continuer.',
      'bill.creditsOnce.one': '{n} crédit, une seule fois', 'bill.creditsOnce.few': '{n} crédits, une seule fois', 'bill.creditsOnce.other': '{n} crédits, une seule fois',
      'bill.date': 'Date', 'bill.amount': 'Montant',
      'bill.nav': 'Facturation', 'bill.title': 'Offre et facturation', 'bill.current': 'Offre actuelle',
      'bill.status.active': 'Active', 'bill.status.trialing': 'Essai', 'bill.status.past_due': 'Paiement échoué',
      'bill.status.canceled': 'Annulée', 'bill.status.trial': 'Gratuit', 'bill.status.free': 'Gratuit',
      'bill.renews': 'Renouvellement', 'bill.ends': 'Fin', 'bill.trialEnds': 'Fin de l\'essai', 'bill.resets': 'Réinitialisation du quota',
      'bill.trialCap': 'Quota d\'essai : {credits} crédits et {publishes} publications jusqu\'à votre premier paiement',
      'bill.pastDue': 'Votre dernier paiement a échoué. Mettez à jour votre moyen de paiement pour continuer — après 7 jours le compte passe en lecture seule.',
      'bill.hold': 'Ce compte est suspendu. Contactez le support.',
      'bill.cancelSub': 'Résilier l\'abonnement', 'bill.cancelHint': 'Prend fin à l\'issue de la période payée ; plus rien n\'est prélevé.', 'bill.withdraw': 'Renoncer au contrat ici',
      'bill.manage': 'Gérer la facturation', 'bill.manageHint': 'Moyen de paiement, factures, n° de TVA, résiliation ou changement d\'offre.',
      'bill.scheduledN.one': '{n} programmée', 'bill.scheduledN.few': '{n} programmées', 'bill.scheduledN.other': '{n} programmées',
      'bill.laterN.one': '{n} autre sur les périodes suivantes', 'bill.laterN.few': '{n} autres sur les périodes suivantes', 'bill.laterN.other': '{n} autres sur les périodes suivantes',
      'bill.usage': 'Utilisation sur la période', 'bill.credits': 'Crédits', 'bill.publishes': 'Publications',
      'bill.byo': 'Générations avec vos clés', 'bill.brands': 'Marques', 'bill.seats': 'Utilisateurs',
      'bill.unlimited': 'Illimité', 'bill.of': 'sur', 'bill.left': 'restants', 'bill.purchased': 'achetés',
      'bill.plans': 'Offres', 'bill.monthly': 'Mensuel', 'bill.annual': 'Annuel', 'bill.save': '~17 % d\'économie',
      'bill.perMonth': '/ mois', 'bill.billedYearly': 'facturé annuellement', 'bill.exVat': 'Prix hors TVA ; la TVA de votre pays est ajoutée au paiement.',
      'bill.creditsMo.one': '{n} crédit / mois', 'bill.creditsMo.few': '{n} crédits / mois', 'bill.creditsMo.other': '{n} crédits / mois', 'bill.publishesMo.one': '{n} publication / mois', 'bill.publishesMo.few': '{n} publications / mois', 'bill.publishesMo.other': '{n} publications / mois', 'bill.brandsN.one': '{n} marque', 'bill.brandsN.few': '{n} marques', 'bill.brandsN.other': '{n} marques',
      'bill.seatsN.one': '{n} utilisateur', 'bill.seatsN.few': '{n} utilisateurs', 'bill.seatsN.other': '{n} utilisateurs', 'bill.video': 'Vidéo', 'bill.noVideo': 'Sans vidéo', 'bill.byoN.one': '{n} génération avec vos clés', 'bill.byoN.few': '{n} générations avec vos clés', 'bill.byoN.other': '{n} générations avec vos clés',
      'bill.feat.cartoon': 'Style dessin animé', 'bill.feat.cartoonTrial.one': '{n} visuel dessin animé à essayer (filigrané)', 'bill.feat.cartoonTrial.few': '{n} visuels dessin animé à essayer (filigranés)', 'bill.feat.cartoonTrial.other': '{n} visuels dessin animé à essayer (filigranés)',
      'bill.feat.remix': 'Remix d\'annonce statique', 'bill.feat.clone': 'Clone d\'annonce vidéo', 'bill.feat.restyle': 'Relooking de votre propre annonce', 'bill.feat.premiumPresenter': 'Niveau présentateur premium',
      'bill.feat.mascotsN.one': '{n} mascotte par marque', 'bill.feat.mascotsN.few': '{n} mascottes par marque', 'bill.feat.mascotsN.other': '{n} mascottes par marque', 'bill.feat.mascotsAll': 'Mascottes : sans limite fixe (usage raisonnable)',
      'bill.feat.presentersN.one': '{n} présentateur par marque', 'bill.feat.presentersN.few': '{n} présentateurs par marque', 'bill.feat.presentersN.other': '{n} présentateurs par marque', 'bill.feat.presentersAll': 'Présentateurs : sans limite fixe (usage raisonnable)',
      'bill.agent': 'Crédits Agent offerts par la maison', 'bill.agentX.one': '{n} échange cette période', 'bill.agentX.few': '{n} échanges cette période', 'bill.agentX.other': '{n} échanges cette période',
      'bill.feat.agentN.one': '{n} crédit Agent par mois offert', 'bill.feat.agentN.few': '{n} crédits Agent par mois offerts', 'bill.feat.agentN.other': '{n} crédits Agent par mois offerts', 'bill.feat.agentAll': 'Agent : sans limite fixe (usage raisonnable)', 'bill.feat.maxim': 'Niveau Maxim',
      'bill.choose': 'Choisir', 'bill.isCurrent': 'Offre actuelle', 'bill.trial.one': 'Essai de {n} jour', 'bill.trial.few': 'Essai de {n} jours', 'bill.trial.other': 'Essai de {n} jours',
      'bill.switch': 'Changer d\'offre', 'bill.contact': 'Nous contacter', 'bill.enterprise': 'Prix et limites sur mesure, fixés par contrat.', 'bill.customPrice': 'Prix sur mesure',
      'bill.addons': 'Crédits et options', 'bill.pack.one': '{n} crédit', 'bill.pack.few': '{n} crédits', 'bill.pack.other': '{n} crédits', 'bill.pub100': '+100 publications',
      'bill.brand1': 'Marque supplémentaire', 'bill.seat1': 'Utilisateur supplémentaire', 'bill.oneOff': 'paiement unique', 'bill.monthlyAddon': 'par mois',
      'bill.buy': 'Acheter', 'bill.add': 'Ajouter', 'bill.packsNote': 'Les crédits achetés n\'expirent pas tant que le compte est actif.',
      'bill.invoices': 'Factures', 'bill.noInvoices': 'Aucune facture pour l\'instant.', 'bill.view': 'Voir', 'bill.pdf': 'PDF',
      'bill.redirecting': 'Ouverture du paiement sécurisé…', 'bill.notConfigured': 'Les paiements ne sont pas encore disponibles.',
      'bill.noPerm': 'Seul le propriétaire du compte (ou un membre autorisé) peut changer d\'offre.',
      'bill.house': 'Ceci est l\'espace de travail de l\'exploitant de la plateforme ; il n\'est jamais facturé. Pour tester le paiement, créez un compte client distinct (autre adresse e-mail).',
      'bill.success': 'Paiement reçu — votre offre est mise à jour dans quelques secondes.', 'bill.cancel': 'Paiement annulé.',
      'bill.updated': 'Facturation mise à jour.',
      'bill.verify': 'Vérifiez votre e-mail', 'bill.verifyHint': 'L\'offre Gratuite nécessite un e-mail vérifié avant de générer.',
      'bill.sendCode': 'Envoyer le code', 'bill.code': 'Code à 6 chiffres', 'bill.confirm': 'Confirmer', 'bill.codeSent': 'Code envoyé — consultez votre boîte de réception.',
      'bill.verified': 'E-mail vérifié.',
      'bill.up.quota': 'Vous avez utilisé le quota de cette période.', 'bill.up.plan': 'Votre offre n\'inclut pas cette fonction.',
      'bill.up.email': 'Vérifiez votre e-mail pour continuer.', 'bill.up.see': 'Voir les offres', 'bill.up.close': 'Fermer',
      'bill.loadFail': 'Impossible de charger la facturation.'
    },
    de: {
      'bill.ov.title': 'Mehrverbrauch', 'bill.ov.hint': 'Generieren und veröffentlichen Sie über Ihr Kontingent hinaus, abgerechnet pro zusätzlicher Einheit bis zu einem monatlichen Limit, das Sie festlegen. Aus, bis Sie es einschalten.',
      'bill.ov.perCredit': '{p} pro zusätzlichem Credit', 'bill.ov.perPublish': '{p} pro zusätzlicher Veröffentlichung',
      'bill.ov.toggle': 'Mehrverbrauch erlauben', 'bill.ov.cap': 'Monatliches Ausgabenlimit (€)', 'bill.ov.range': 'Zwischen {min} und {max}.',
      'bill.ov.save': 'Speichern', 'bill.ov.saved': 'Einstellungen für Mehrverbrauch gespeichert.', 'bill.ov.usage': 'Mehrverbrauch in diesem Zeitraum',
      'bill.ov.cost': '{cost} von {cap}', 'bill.ov.off': 'Aus', 'bill.ov.ineligible': 'Mehrverbrauch ist in kostenpflichtigen Tarifen verfügbar.',
      'bill.ov.capBad': 'Geben Sie ein Limit zwischen {min} und {max} ein.',
      'bill.up.overage': 'Sie können auch Mehrverbrauch unter Abrechnung einschalten, um weiterzumachen.', 'bill.up.capReached': 'Ihr monatliches Limit für Mehrverbrauch ist erreicht.', 'bill.up.inactive': 'Ihre letzte Zahlung ist fehlgeschlagen — aktualisieren Sie die Zahlungsmethode, um fortzufahren.',
      'bill.creditsOnce.one': '{n} Credit, einmalig', 'bill.creditsOnce.few': '{n} Credits, einmalig', 'bill.creditsOnce.other': '{n} Credits, einmalig',
      'bill.date': 'Datum', 'bill.amount': 'Betrag',
      'bill.nav': 'Abrechnung', 'bill.title': 'Tarif und Abrechnung', 'bill.current': 'Aktueller Tarif',
      'bill.status.active': 'Aktiv', 'bill.status.trialing': 'Testphase', 'bill.status.past_due': 'Zahlung fehlgeschlagen',
      'bill.status.canceled': 'Gekündigt', 'bill.status.trial': 'Kostenlos', 'bill.status.free': 'Kostenlos',
      'bill.renews': 'Verlängert sich am', 'bill.ends': 'Endet am', 'bill.trialEnds': 'Testphase endet', 'bill.resets': 'Kontingent wird zurückgesetzt',
      'bill.trialCap': 'Testkontingent: {credits} Credits und {publishes} Veröffentlichungen bis zu Ihrer ersten Zahlung',
      'bill.pastDue': 'Ihre letzte Zahlung ist fehlgeschlagen. Aktualisieren Sie die Zahlungsmethode — nach 7 Tagen ist das Konto nur noch lesbar.',
      'bill.hold': 'Dieses Konto ist gesperrt. Bitte wenden Sie sich an den Support.',
      'bill.cancelSub': 'Abonnement kündigen', 'bill.cancelHint': 'Endet mit Ablauf des bezahlten Zeitraums; danach wird nichts mehr berechnet.', 'bill.withdraw': 'Vertrag widerrufen',
      'bill.manage': 'Abrechnung verwalten', 'bill.manageHint': 'Zahlungsmethode, Rechnungen, USt-IdNr., Kündigung oder Tarifwechsel.',
      'bill.scheduledN.one': '{n} geplant', 'bill.scheduledN.few': '{n} geplant', 'bill.scheduledN.other': '{n} geplant',
      'bill.laterN.one': '{n} weitere in späteren Zeiträumen', 'bill.laterN.few': '{n} weitere in späteren Zeiträumen', 'bill.laterN.other': '{n} weitere in späteren Zeiträumen',
      'bill.usage': 'Nutzung in diesem Zeitraum', 'bill.credits': 'Credits', 'bill.publishes': 'Veröffentlichungen',
      'bill.byo': 'Generierungen mit eigenen Schlüsseln', 'bill.brands': 'Marken', 'bill.seats': 'Plätze',
      'bill.unlimited': 'Unbegrenzt', 'bill.of': 'von', 'bill.left': 'übrig', 'bill.purchased': 'gekauft',
      'bill.plans': 'Tarife', 'bill.monthly': 'Monatlich', 'bill.annual': 'Jährlich', 'bill.save': 'ca. 17 % sparen',
      'bill.perMonth': '/ Monat', 'bill.billedYearly': 'jährliche Abrechnung', 'bill.exVat': 'Preise zzgl. MwSt.; die MwSt. Ihres Landes wird beim Bezahlen hinzugefügt.',
      'bill.creditsMo.one': '{n} Credit / Monat', 'bill.creditsMo.few': '{n} Credits / Monat', 'bill.creditsMo.other': '{n} Credits / Monat', 'bill.publishesMo.one': '{n} Veröffentlichung / Monat', 'bill.publishesMo.few': '{n} Veröffentlichungen / Monat', 'bill.publishesMo.other': '{n} Veröffentlichungen / Monat', 'bill.brandsN.one': '{n} Marke', 'bill.brandsN.few': '{n} Marken', 'bill.brandsN.other': '{n} Marken',
      'bill.seatsN.one': '{n} Platz', 'bill.seatsN.few': '{n} Plätze', 'bill.seatsN.other': '{n} Plätze', 'bill.video': 'Video', 'bill.noVideo': 'Kein Video', 'bill.byoN.one': '{n} Generierung mit eigenen Schlüsseln', 'bill.byoN.few': '{n} Generierungen mit eigenen Schlüsseln', 'bill.byoN.other': '{n} Generierungen mit eigenen Schlüsseln',
      'bill.feat.cartoon': 'Cartoon-Stil', 'bill.feat.cartoonTrial.one': '{n} Cartoon-Bild zum Ausprobieren (mit Wasserzeichen)', 'bill.feat.cartoonTrial.few': '{n} Cartoon-Bilder zum Ausprobieren (mit Wasserzeichen)', 'bill.feat.cartoonTrial.other': '{n} Cartoon-Bilder zum Ausprobieren (mit Wasserzeichen)',
      'bill.feat.remix': 'Remix statischer Anzeigen', 'bill.feat.clone': 'Klon einer Videoanzeige', 'bill.feat.restyle': 'Neuer Look für eigene Anzeigen', 'bill.feat.premiumPresenter': 'Premium-Presenter-Stufe',
      'bill.feat.mascotsN.one': '{n} Maskottchen pro Marke', 'bill.feat.mascotsN.few': '{n} Maskottchen pro Marke', 'bill.feat.mascotsN.other': '{n} Maskottchen pro Marke', 'bill.feat.mascotsAll': 'Maskottchen: ohne feste Grenze (Fair Use)',
      'bill.feat.presentersN.one': '{n} Presenter pro Marke', 'bill.feat.presentersN.few': '{n} Presenter pro Marke', 'bill.feat.presentersN.other': '{n} Presenter pro Marke', 'bill.feat.presentersAll': 'Presenter: ohne feste Grenze (Fair Use)',
      'bill.agent': 'Agent-Credits vom Haus', 'bill.agentX.one': '{n} Austausch in dieser Periode', 'bill.agentX.few': '{n} Austausche in dieser Periode', 'bill.agentX.other': '{n} Austausche in dieser Periode',
      'bill.feat.agentN.one': '{n} Agent-Credit pro Monat vom Haus', 'bill.feat.agentN.few': '{n} Agent-Credits pro Monat vom Haus', 'bill.feat.agentN.other': '{n} Agent-Credits pro Monat vom Haus', 'bill.feat.agentAll': 'Agent: ohne feste Grenze (Fair Use)', 'bill.feat.maxim': 'Maxim-Stufe',
      'bill.choose': 'Auswählen', 'bill.isCurrent': 'Aktueller Tarif', 'bill.trial.one': '{n} Tag testen', 'bill.trial.few': '{n} Tage testen', 'bill.trial.other': '{n} Tage testen',
      'bill.switch': 'Tarif wechseln', 'bill.contact': 'Kontakt', 'bill.enterprise': 'Individueller Preis und individuelle Limits, vertraglich vereinbart.', 'bill.customPrice': 'Individueller Preis',
      'bill.addons': 'Credits und Zusatzoptionen', 'bill.pack.one': '{n} Credit', 'bill.pack.few': '{n} Credits', 'bill.pack.other': '{n} Credits', 'bill.pub100': '+100 Veröffentlichungen',
      'bill.brand1': 'Zusätzliche Marke', 'bill.seat1': 'Zusätzlicher Platz', 'bill.oneOff': 'einmalig', 'bill.monthlyAddon': 'pro Monat',
      'bill.buy': 'Kaufen', 'bill.add': 'Hinzufügen', 'bill.packsNote': 'Gekaufte Credits verfallen nicht, solange das Konto aktiv ist.',
      'bill.invoices': 'Rechnungen', 'bill.noInvoices': 'Noch keine Rechnungen.', 'bill.view': 'Ansehen', 'bill.pdf': 'PDF',
      'bill.redirecting': 'Sichere Zahlung wird geöffnet…', 'bill.notConfigured': 'Zahlungen sind noch nicht verfügbar.',
      'bill.noPerm': 'Nur der Kontoinhaber (oder ein Mitglied mit Abrechnungsrecht) kann den Tarif ändern.',
      'bill.house': 'Dies ist der eigene Arbeitsbereich des Plattformbetreibers; er wird nie abgerechnet. Um den Bezahlvorgang zu testen, registrieren Sie ein separates Kundenkonto (andere E-Mail-Adresse).',
      'bill.success': 'Zahlung erhalten — Ihr Tarif wird in wenigen Sekunden aktualisiert.', 'bill.cancel': 'Bezahlung abgebrochen.',
      'bill.updated': 'Abrechnung aktualisiert.',
      'bill.verify': 'E-Mail bestätigen', 'bill.verifyHint': 'Der kostenlose Tarif erfordert vor dem Generieren eine bestätigte E-Mail.',
      'bill.sendCode': 'Code senden', 'bill.code': '6-stelliger Code', 'bill.confirm': 'Bestätigen', 'bill.codeSent': 'Code gesendet — prüfen Sie Ihren Posteingang.',
      'bill.verified': 'E-Mail bestätigt.',
      'bill.up.quota': 'Sie haben das Kontingent dieses Zeitraums aufgebraucht.', 'bill.up.plan': 'Ihr Tarif enthält diese Funktion nicht.',
      'bill.up.email': 'Bestätigen Sie Ihre E-Mail, um fortzufahren.', 'bill.up.see': 'Tarife ansehen', 'bill.up.close': 'Schließen',
      'bill.loadFail': 'Abrechnung konnte nicht geladen werden.'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });

  var t = AP.t;
  // Counted phrases ("1 brand", "2 branduri", "20 de branduri"): key.one / key.few /
  // key.other picked with Intl.PluralRules for the UI language, {n} locale-formatted.
  function tn(key, n) {
    var form = 'other';
    try { form = new Intl.PluralRules(AP.i18n.locale()).select(Number(n) || 0); } catch (_) {}
    var k = key + '.' + form;
    if (t(k) === k) k = key + '.other';
    return t(k).replace('{n}', num(n));
  }

  // ---- styles (Machine design system tokens from the studio) --------------------
  var css = [
    '.bl-wrap{max-width:none}',
    '.bl-wrap .panel{max-width:none}',
    '.bl-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}',
    '.bl-k{font-family:var(--fm);font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}',
    '.bl-big{font-family:var(--fd);font-size:26px;font-weight:700;letter-spacing:-.02em}',
    '.bl-pill{font-family:var(--fm);font-size:11px;padding:3px 8px;border-radius:999px;background:var(--accent-soft);color:var(--accent2)}',
    '.bl-pill.bad{background:var(--bad-soft);color:var(--bad)}',
    '.bl-warn{margin-top:12px;padding:10px 12px;border-radius:10px;background:var(--bad-soft);color:var(--bad);font-size:13px}',
    '.bl-meters{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:14px;margin-top:10px}',
    '.bl-meter .bar{height:8px;border-radius:6px;background:var(--grid);overflow:hidden;margin:6px 0 4px}',
    '.bl-meter .bar i{display:block;height:100%;background:var(--accent)}',
    '.bl-meter .bar i.low{background:var(--bad)}',
    '.bl-meter .v{font-size:13px}',
    '.bl-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:12px;margin-top:12px}',
    '.bl-card{border:1px solid var(--line);border-radius:12px;padding:16px;background:var(--tile);display:flex;flex-direction:column;gap:8px}',
    '.bl-card.cur{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}',
    '.bl-card h3{font-family:var(--fd);font-size:17px;letter-spacing:-.01em}',
    '.bl-card .price{font-family:var(--fd);font-size:28px;font-weight:700}',
    '.bl-card .price small{font-family:var(--fb);font-size:12.5px;font-weight:500;color:var(--muted)}',
    '.bl-card ul{list-style:none;padding:0;margin:0;font-size:13px;display:flex;flex-direction:column;gap:4px}',
    '.bl-card .btn{justify-content:center;margin-top:auto}',
    '.bl-note{font-size:12px;color:var(--muted);margin-top:8px}',
    '.bl-withdraw{display:inline-block;padding:8px 14px;min-height:40px;border:2px solid var(--accent);border-radius:10px;font-family:"Space Mono",ui-monospace,monospace;font-size:13px;font-weight:700;color:var(--accent2);text-decoration:none}',
    '.bl-withdraw:hover{background:var(--accent);color:#fff}',
    '.bl-biz{display:flex;gap:9px;align-items:center;margin:10px 0 2px;font-size:13px;cursor:pointer;min-height:40px}',
    '.bl-biz input{width:18px;height:18px;flex:none;accent-color:var(--accent)}',
    '.bl-card .price small.bl-tax{display:block;font-family:var(--fm,monospace);font-size:11px;letter-spacing:.04em;text-transform:uppercase;margin-top:2px}',
    '.bl-addons{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(170px,100%),1fr));gap:10px;margin-top:10px}',
    '.bl-addon{border:1px solid var(--line);border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:6px;background:var(--tile)}',
    '.bl-addon b{font-size:14px}',
    '.bl-inv{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}',
    '.bl-inv td,.bl-inv th{padding:8px 6px;border-bottom:1px solid var(--line);text-align:left}',
    '.bl-inv th{font-family:var(--fm);font-size:11px;font-weight:400;color:var(--muted);text-transform:uppercase}',
    '.bl-inv a{color:var(--accent2)}',
    '.bl-up{position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:130;box-sizing:border-box;',
    /* left:50% leaves a shrink-to-fit box only half the viewport: size it to its content */
    'width:max-content;max-width:min(560px,calc(100vw - 24px));',
    'background:var(--side);color:#fff;border-radius:12px;padding:12px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;box-shadow:var(--shadow-float)}',
    '.bl-up span{flex:1 1 200px;font-size:13.5px}',
    '.bl-up .btn.ghost{background:transparent;color:#fff;border-color:rgba(255,255,255,.3)}',
    '@media (max-width:480px){.bl-card .price{font-size:24px}.bl-inv .opt{display:none}.bl-big{font-size:22px}}'
  ].join('\n');
  var st = document.createElement('style');
  st.textContent = css;
  document.head.appendChild(st);

  // ---- small DOM helpers ------------------------------------------------------
  function h(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }
  function btn(label, kind, onClick) {
    var b = h('button', 'btn ' + (kind || 'ghost'), label);
    b.type = 'button';
    if (onClick) b.addEventListener('click', onClick);
    return b;
  }
  function panel(title) {
    var p = h('div', 'panel');
    if (title) p.appendChild(h('h2', null, title));
    return p;
  }
  function money(eur, cents) {
    var v = cents ? (Number(eur) || 0) / 100 : Number(eur) || 0;
    try {
      return new Intl.NumberFormat(AP.i18n.locale(), { style: 'currency', currency: 'EUR',
        maximumFractionDigits: v % 1 ? 2 : 0, minimumFractionDigits: v % 1 ? 2 : 0 }).format(v);
    } catch (_) { return '€' + v.toFixed(v % 1 ? 2 : 0); }
  }
  function day(v) {
    if (v == null || v === '') return '';
    var d = typeof v === 'number' ? new Date(v * 1000) : new Date(String(v));
    if (isNaN(d.getTime())) return '';
    try { return d.toLocaleDateString(AP.i18n.locale(), { year: 'numeric', month: 'short', day: 'numeric' }); }
    catch (_) { return d.toISOString().slice(0, 10); }
  }
  function num(n) {
    try { return new Intl.NumberFormat(AP.i18n.locale()).format(n); } catch (_) { return String(n); }
  }

  // A checkout / portal URL from the server must be an https URL before we navigate.
  function go(url) {
    var u = AP.safeUrl(url);
    if (!u || u.indexOf('https://') !== 0) { AP.toast(t('bill.loadFail'), true); return; }
    AP.toast(t('bill.redirecting'));
    window.location.assign(u);
  }
  function busy(b, on) { if (b) { b.disabled = !!on; } }

  // the studio language as one of the five site locales (Checkout, legal pages)
  function lang() {
    var l = String((AP.i18n && AP.i18n.locale && AP.i18n.locale()) || 'en').slice(0, 2).toLowerCase();
    return ['en', 'ro', 'el', 'fr', 'de'].indexOf(l) >= 0 ? l : 'en';
  }
  function checkout(body, b) {
    busy(b, true);
    body = Object.assign({ locale: lang() }, body || {});
    return AP.api('/billing/checkout', { method: 'POST', body: body })
      .then(function (r) { if (r && r.url) go(r.url); else busy(b, false); })
      .catch(function () { busy(b, false); });
  }
  function portal(b, flow) {
    busy(b, true);
    return AP.api('/billing/portal', flow ? { method: 'POST', body: { flow: flow } } : { method: 'POST' })
      .then(function (r) { if (r && r.url) go(r.url); else busy(b, false); })
      .catch(function () { busy(b, false); });
  }

  // ---- view -------------------------------------------------------------------
  var state = { interval: 'month', tax: 'incl' };

  // VAT display, the same as the landing page (GET /plans "vat", from pricing_html): a
  // consumer sees the VAT-inclusive price for their country; a business can switch to
  // net prices (reverse charge with a valid EU VAT ID). Stripe Tax computes the charge.
  function vatText(catalog, key) {
    var v = catalog && catalog.vat && catalog.vat.text;
    var row = v && (v[lang()] || v.en);
    return row && row[key] ? String(row[key]) : '';
  }
  function hasVat(catalog) { return !!(catalog && catalog.vat && catalog.vat.text); }
  function shown(catalog, net, gross) {
    return state.tax === 'incl' && hasVat(catalog) && gross != null ? gross : net;
  }
  function taxTag(catalog) {
    if (!hasVat(catalog)) return '';
    return vatText(catalog, state.tax === 'incl' ? 'tax_incl' : 'tax_excl');
  }
  function vatNote(catalog) {
    if (!hasVat(catalog)) return t('bill.exVat');
    return vatText(catalog, state.tax === 'incl' ? 'incl' : 'excl') + ' ' + vatText(catalog, 'checkout');
  }

  function perms(me) {
    me = me || {};
    var owner = me.role === 'owner' || !!me.platformAdmin;
    var p = me.permissions || [];
    return { plan: owner || p.indexOf('billing.plan') >= 0, tokens: owner || p.indexOf('tokens.add') >= 0 };
  }

  function statusPanel(s, can) {
    var p = panel(t('bill.current'));
    var row = h('div', 'bl-row');
    row.appendChild(h('div', 'bl-big', s.plan_name || s.plan));
    var stKey = (s.subscription && s.subscription.status) || s.status || 'free';
    if (stKey !== 'trial' && stKey !== 'free') {
      var label = t('bill.status.' + stKey);
      row.appendChild(h('span', 'bl-pill' + (stKey === 'past_due' || stKey === 'canceled' ? ' bad' : ''),
        label === 'bill.status.' + stKey ? stKey : label));
    }
    if (s.subscription && s.subscription.interval) {
      row.appendChild(h('span', 'bl-k', s.subscription.interval === 'year' ? t('bill.annual') : t('bill.monthly')));
    }
    p.appendChild(row);
    var sub = s.subscription || {};
    var line = h('div', 'bl-row');
    line.style.marginTop = '8px';
    if (sub.trialEnd && sub.status === 'trialing') line.appendChild(h('span', 'bl-k', t('bill.trialEnds') + ' · ' + day(sub.trialEnd)));
    else if (sub.currentPeriodEnd) line.appendChild(h('span', 'bl-k', (sub.cancelAtPeriodEnd ? t('bill.ends') : t('bill.renews')) + ' · ' + day(sub.currentPeriodEnd)));
    else if (s.periodEnd) line.appendChild(h('span', 'bl-k', t('bill.resets') + ' · ' + day(s.periodEnd)));
    p.appendChild(line);
    // the card trial runs on a capped allowance until the first invoice is paid
    if (s.trial && s.trial.capped) {
      p.appendChild(h('div', 'bl-note', t('bill.trialCap').replace('{credits}', num(s.trial.credits_cap || 0))
        .replace('{publishes}', num(s.trial.publishes_cap || 0))));
    }
    if (s.status === 'past_due' || sub.status === 'past_due') p.appendChild(h('div', 'bl-warn', t('bill.pastDue')));
    if (s.on_hold) p.appendChild(h('div', 'bl-warn', t('bill.hold')));
    if (can.plan && s.has_customer && s.payments_configured) {
      var r2 = h('div', 'bl-row');
      r2.style.marginTop = '12px';
      var b = btn(t('bill.manage'), 'pri');
      b.addEventListener('click', function () { portal(b); });
      r2.appendChild(b);
      r2.appendChild(h('span', 'bl-note', t('bill.manageHint')));
      p.appendChild(r2);
      var live = sub.status === 'active' || sub.status === 'trialing' || sub.status === 'past_due';
      if (live && !sub.cancelAtPeriodEnd) {
        var r3 = h('div', 'bl-row');
        r3.style.marginTop = '8px';
        var cb = btn(t('bill.cancelSub'), 'ghost');
        cb.addEventListener('click', function () { portal(cb, 'cancel'); });
        r3.appendChild(cb);
        r3.appendChild(h('span', 'bl-note', t('bill.cancelHint')));
        p.appendChild(r3);
      }
    }
    // Consumer Rights Directive Art. 11a: the withdrawal function, always reachable.
    var wl = h('a', 'bl-withdraw', t('bill.withdraw'));
    wl.href = '/withdraw?lang=' + encodeURIComponent(lang());
    var r4 = h('div', 'bl-row');
    r4.style.marginTop = '12px';
    r4.appendChild(wl);
    p.appendChild(r4);
    return p;
  }

  function verifyPanel(s) {
    var em = s.email || {};
    if (!em.required || em.verified) return null;
    var p = panel(t('bill.verify'));
    p.appendChild(h('div', 'bl-note', t('bill.verifyHint')));
    var row = h('div', 'bl-row');
    row.style.marginTop = '10px';
    var send = btn(t('bill.sendCode'), 'ghost');
    var inp = h('input', 'inp');
    inp.type = 'text'; inp.inputMode = 'numeric'; inp.autocomplete = 'one-time-code';
    inp.maxLength = 6; inp.placeholder = t('bill.code'); inp.style.maxWidth = '160px';
    var ok = btn(t('bill.confirm'), 'pri');
    send.addEventListener('click', function () {
      busy(send, true);
      AP.api('/account/email/verify/start', { method: 'POST' })
        .then(function () { AP.toast(t('bill.codeSent')); })
        .catch(function () {}).then(function () { busy(send, false); });
    });
    ok.addEventListener('click', function () {
      var code = String(inp.value || '').replace(/\D/g, '');
      if (code.length !== 6) { inp.focus(); return; }
      busy(ok, true);
      AP.api('/account/email/verify/confirm', { method: 'POST', body: { code: code } })
        .then(function () { AP.toast(t('bill.verified')); p.remove(); })
        .catch(function () { busy(ok, false); });
    });
    row.appendChild(send); row.appendChild(inp); row.appendChild(ok);
    p.appendChild(row);
    return p;
  }

  function meter(label, used, limit, extra) {
    var m = h('div', 'bl-meter');
    m.appendChild(h('div', 'bl-k', label));
    var bar = h('div', 'bar'); var fill = h('i');
    var v;
    if (limit == null || limit < 0) {
      fill.style.width = '0%';
      v = (used != null ? num(used) + ' · ' : '') + t('bill.unlimited');
    } else {
      var pct = limit > 0 ? Math.max(0, Math.min(100, Math.round(100 * (used || 0) / limit))) : 100;
      fill.style.width = pct + '%';
      if (pct >= 90) fill.className = 'low';
      v = num(used == null ? 0 : used) + ' ' + t('bill.of') + ' ' + num(limit);
    }
    bar.appendChild(fill); m.appendChild(bar);
    m.appendChild(h('div', 'v', v + (extra ? ' · ' + extra : '')));
    return m;
  }

  // A remaining-style meter: full bar = all left; turns red at 10% or less.
  function meterLeft(label, left, total, extra) {
    var m = h('div', 'bl-meter');
    m.appendChild(h('div', 'bl-k', label));
    var bar = h('div', 'bar'); var fill = h('i');
    var pct = total > 0 ? Math.max(0, Math.min(100, Math.round(100 * left / total))) : 0;
    fill.style.width = pct + '%';
    if (pct <= 10) fill.className = 'low';
    bar.appendChild(fill); m.appendChild(bar);
    m.appendChild(h('div', 'v', t('usage.left', { left: num(left), total: num(total) }) + (extra ? ' · ' + extra : '')));
    return m;
  }

  function usagePanel(s) {
    var p = panel(t('bill.usage'));
    var g = h('div', 'bl-meters');
    var mt = s.meters || {};
    var c = mt.credits || {};
    if (c.unlimited) g.appendChild(meter(t('bill.credits'), c.used, null));
    else {
      // credits read as a fuel gauge, as on the dashboard and the top-bar ring: the bar
      // shows what is LEFT of the allowance plus purchased credits ("10 of 10 left")
      var al = Math.max(0, c.allowance || 0), bought = Math.max(0, c.purchasedRemaining || 0);
      g.appendChild(meterLeft(t('bill.credits'), Math.max(0, c.remaining || 0), al + bought,
        bought ? num(bought) + ' ' + t('bill.purchased') : ''));
    }
    var pb = mt.publishes || {};
    if (pb.unlimited) g.appendChild(meter(t('bill.publishes'), pb.used, null));
    else {
      // scheduled posts hold a publish each until they go live: count them as taken
      var pal = Math.max(0, pb.allowance || 0) + Math.max(0, pb.purchasedRemaining || 0);
      var sch = Math.max(0, Number(pb.scheduled) || 0);
      var left = Math.max(0, pb.available != null ? pb.available : (pb.remaining || 0));
      // posts going live in a later billing period count against that period, not this one
      var later = Math.max(0, Number(pb.scheduled_later) || 0);
      g.appendChild(meter(t('bill.publishes'), Math.max(0, pal - left), pal,
        (sch ? tn('bill.scheduledN', sch) + ' · ' : '') + num(left) + ' ' + t('bill.left') +
        (later ? ' · ' + tn('bill.laterN', later) : '')));
    }
    var byo = mt.byo || {};
    if (byo.allowed) g.appendChild(meter(t('bill.byo'), byo.used, byo.cap));
    // the Agent's house credits: used before the plan's credits, not carried over
    var ag = mt.agent || {};
    if (ag.house_allowance != null) {
      var agX = tn('bill.agentX', Number(ag.exchanges) || 0);
      if (ag.house_allowance < 0) g.appendChild(meter(t('bill.agent'), Number(ag.credits) || 0, null, agX));
      else g.appendChild(meter(t('bill.agent'), Math.max(0, ag.house_allowance - (Number(ag.house_remaining) || 0)), ag.house_allowance, agX));
    }
    var br = mt.brands || {}, se = mt.seats || {};
    g.appendChild(meter(t('bill.brands'), br.used, br.limit));
    g.appendChild(meter(t('bill.seats'), se.used, se.limit));
    p.appendChild(g);
    return p;
  }

  // Opt-in metered overage: off by default; a billing.plan holder turns it on with a
  // monthly cap. Shown only when the server offers it (prices configured).
  function overagePanel(s, can, rerender) {
    var ov = s.overage;
    if (!ov || !ov.offered) return null;
    var p = panel(t('bill.ov.title'));
    p.appendChild(h('div', 'bl-note', t('bill.ov.hint')));
    var pr = ov.prices_eur || {};
    var prices = [];
    if (pr.credit != null) prices.push(t('bill.ov.perCredit').replace('{p}', money(pr.credit)));
    if (pr.publish != null) prices.push(t('bill.ov.perPublish').replace('{p}', money(pr.publish)));
    if (prices.length) p.appendChild(h('div', 'bl-k', prices.join(' · ')));
    if (!ov.eligible) { p.appendChild(h('div', 'bl-note', t('bill.ov.ineligible'))); return p; }
    var u = ov.usage || {};
    var mt = h('div', 'bl-meter');
    mt.style.marginTop = '10px';
    mt.appendChild(h('div', 'bl-k', t('bill.ov.usage')));
    var line = t('bill.credits') + ' ' + num(u.credits || 0) + ' · ' + t('bill.publishes') + ' ' + num(u.publishes || 0);
    if (ov.enabled && ov.cap_eur != null) {
      line += ' · ' + t('bill.ov.cost').replace('{cost}', money(u.cost_eur || 0)).replace('{cap}', money(ov.cap_eur));
      var bar = h('div', 'bar'), fill = h('i');
      var pct = ov.cap_eur > 0 ? Math.max(0, Math.min(100, Math.round(100 * (u.cost_eur || 0) / ov.cap_eur))) : 0;
      fill.style.width = pct + '%';
      if (pct >= 90) fill.className = 'low';
      bar.appendChild(fill); mt.appendChild(bar);
    } else {
      line += ' · ' + (u.cost_eur ? money(u.cost_eur) : t('bill.ov.off'));
    }
    mt.appendChild(h('div', 'v', line));
    p.appendChild(mt);
    var row = h('div', 'bl-row');
    row.style.marginTop = '12px';
    var lab = h('label', 'bl-row');
    var cb = h('input');
    cb.type = 'checkbox'; cb.checked = !!ov.enabled;
    lab.appendChild(cb); lab.appendChild(h('span', null, t('bill.ov.toggle')));
    var capLab = h('span', 'bl-k', t('bill.ov.cap'));
    var cap = h('input', 'inp');
    cap.type = 'number'; cap.inputMode = 'decimal';
    cap.min = String(ov.cap_min_eur); cap.max = String(ov.cap_max_eur); cap.step = '1';
    cap.value = ov.cap_eur != null ? String(ov.cap_eur) : '';
    cap.style.maxWidth = '120px';
    cap.setAttribute('aria-label', t('bill.ov.cap'));
    var save = btn(t('bill.ov.save'), 'pri');
    row.appendChild(lab); row.appendChild(capLab); row.appendChild(cap); row.appendChild(save);
    p.appendChild(row);
    var range = t('bill.ov.range').replace('{min}', money(ov.cap_min_eur)).replace('{max}', money(ov.cap_max_eur));
    p.appendChild(h('div', 'bl-note', range));
    if (!can.plan) {
      cb.disabled = true; cap.disabled = true; save.disabled = true; save.title = t('bill.noPerm');
      p.appendChild(h('div', 'bl-note', t('bill.noPerm')));
      return p;
    }
    save.addEventListener('click', function () {
      var on = !!cb.checked;
      var raw = String(cap.value == null ? '' : cap.value).trim();
      var v = raw === '' ? null : Number(raw);
      if ((on || v != null) && !(v >= ov.cap_min_eur && v <= ov.cap_max_eur)) {
        AP.toast(t('bill.ov.capBad').replace('{min}', money(ov.cap_min_eur)).replace('{max}', money(ov.cap_max_eur)), true);
        cap.focus();
        return;
      }
      var body = { enabled: on };
      if (v != null) body.cap_eur = v;
      busy(save, true);
      AP.api('/billing/overage', { method: 'PUT', body: body })
        .then(function (r) {
          AP.toast(t('bill.ov.saved'));
          if (r && typeof r === 'object') { s.overage = r; ovInfo = r; }
          rerender();
        })
        .catch(function () { busy(save, false); });
    });
    return p;
  }

  function plansPanel(catalog, s, can, rerender) {
    var p = panel(t('bill.plans'));
    var tog = h('div', 'chips');
    tog.style.marginTop = '8px';
    [['month', t('bill.monthly')], ['year', t('bill.annual') + ' · ' + t('bill.save')]].forEach(function (o) {
      var c = h('span', 'chip' + (state.interval === o[0] ? ' on' : ''), o[1]);
      c.setAttribute('role', 'button'); c.tabIndex = 0;
      c.setAttribute('aria-pressed', state.interval === o[0] ? 'true' : 'false');
      function pick() { state.interval = o[0]; rerender(); }
      c.addEventListener('click', pick);
      c.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
      tog.appendChild(c);
    });
    p.appendChild(tog);
    if (hasVat(catalog)) {
      var biz = h('label', 'bl-biz');
      var cb = h('input');
      cb.type = 'checkbox';
      cb.checked = state.tax === 'excl';
      cb.addEventListener('change', function () { state.tax = cb.checked ? 'excl' : 'incl'; rerender(); });
      biz.appendChild(cb);
      biz.appendChild(h('span', null, vatText(catalog, 'business')));
      p.appendChild(biz);
    }
    var cards = h('div', 'bl-cards');
    var trialPlans = catalog.trial_plans || [];
    var hasPlanSub = !!(s.subscription && ['active', 'trialing', 'past_due'].indexOf(s.subscription.status) >= 0);
    (catalog.plans || []).forEach(function (pl) {
      if (!pl.purchasable && !pl.custom && pl.plan !== 'free') return;
      var cur = pl.plan === s.plan;
      var card = h('div', 'bl-card' + (cur ? ' cur' : ''));
      card.appendChild(h('h3', null, pl.name));
      var price = h('div', 'price');
      if (pl.custom) price.textContent = t('bill.customPrice');
      else {
        var yr = state.interval === 'year' && pl.price_annual_month_eur;
        var mo = yr ? shown(catalog, pl.price_annual_month_eur, pl.price_annual_month_gross_eur)
          : shown(catalog, pl.price_net_eur, pl.price_gross_eur);
        price.textContent = money(mo) + ' ';
        price.appendChild(h('small', null, t('bill.perMonth')));
        if (taxTag(catalog) && pl.price_net_eur) price.appendChild(h('small', 'bl-tax', taxTag(catalog)));
      }
      card.appendChild(price);
      if (!pl.custom && state.interval === 'year' && pl.price_annual_month_eur) {
        var total = shown(catalog, pl.price_annual_month_eur * 12, pl.price_annual_gross_eur);
        card.appendChild(h('div', 'bl-note', money(total) + ' ' + t('bill.billedYearly')));
      }
      var ul = h('ul');
      if (pl.custom) ul.appendChild(h('li', null, t('bill.enterprise')));
      else {
        ul.appendChild(h('li', null, tn(pl.credits_one_time ? 'bill.creditsOnce' : 'bill.creditsMo', pl.credits)));
        // Free credits are one-time, but every plan's publishes (Free's too) renew monthly
        ul.appendChild(h('li', null, tn('bill.publishesMo', pl.publishes)));
        ul.appendChild(h('li', null, tn('bill.brandsN', pl.brands) + ' · ' + tn('bill.seatsN', pl.seats)));
        ul.appendChild(h('li', null, pl.video ? t('bill.video') : t('bill.noVideo')));
        if (pl.byo) ul.appendChild(h('li', null, tn('bill.byoN', pl.byo_gen_cap)));
        featureLines(pl.features || {}).forEach(function (line) { ul.appendChild(h('li', null, line)); });
      }
      card.appendChild(ul);
      var b;
      if (cur) { b = btn(t('bill.isCurrent'), 'ghost'); b.disabled = true; }
      else if (pl.custom) {
        // Enterprise is never self-serve: a mailto link to the address /plans publishes
        var mail = String(catalog.contact_email || '');
        b = null;
        if (/^[^\s@<>"'?&]+@[^\s@<>"'?&]+\.[a-z]{2,}$/i.test(mail)) {
          b = h('a', 'btn ghost', t('bill.contact'));
          b.href = 'mailto:' + mail + '?subject=' + encodeURIComponent('AdPilot ' + pl.name);
        }
      }
      else if (!pl.purchasable) { b = null; }
      else {
        var label = hasPlanSub ? t('bill.switch')
          : (trialPlans.indexOf(pl.plan) >= 0 && s.trial_available && s.trial_days ? tn('bill.trial', s.trial_days) : t('bill.choose'));
        b = btn(label, 'pri');
        if (s.billable === false || !can.plan || !catalog.payments_configured) {
          b.disabled = true;
          b.title = s.billable === false ? t('bill.house') : !can.plan ? t('bill.noPerm') : t('bill.notConfigured');
        } else {
          b.addEventListener('click', function () { checkout({ plan: pl.plan, interval: state.interval }, b); });
        }
      }
      if (b) card.appendChild(b);
      cards.appendChild(card);
    });
    p.appendChild(cards);
    p.appendChild(h('div', 'bl-note', vatNote(catalog)));
    if (s.billable === false) p.appendChild(h('div', 'bl-note', t('bill.house')));
    else if (!catalog.payments_configured) p.appendChild(h('div', 'bl-note', t('bill.notConfigured')));
    else if (!can.plan) p.appendChild(h('div', 'bl-note', t('bill.noPerm')));
    return p;
  }

  // The creative features a plan includes (entitlements.PLAN_FEATURES): cartoon style (or
  // the Free trial stills), remix / clone / restyle, and how many cast characters a brand keeps.
  function featureLines(f) {
    var out = [];
    if (f.cartoon) out.push(f.cartoon_trial > 0 ? tn('bill.feat.cartoonTrial', f.cartoon_trial) : t('bill.feat.cartoon'));
    var tools = [];
    if (f.remix) tools.push(t('bill.feat.remix'));
    if (f.clone) tools.push(t('bill.feat.clone'));
    if (f.restyle) tools.push(t('bill.feat.restyle'));
    if (tools.length) out.push(tools.join(' · '));
    if (f.mascots < 0) out.push(t('bill.feat.mascotsAll'));
    else if (f.mascots > 0) out.push(tn('bill.feat.mascotsN', f.mascots));
    if (f.presenters < 0) out.push(t('bill.feat.presentersAll') + (f.premium_presenter ? ' · ' + t('bill.feat.premiumPresenter') : ''));
    else if (f.presenters > 0) out.push(tn('bill.feat.presentersN', f.presenters) + (f.premium_presenter ? ' · ' + t('bill.feat.premiumPresenter') : ''));
    if (f.agent_credits < 0) out.push(t('bill.feat.agentAll') + (f.agent_maxim ? ' · ' + t('bill.feat.maxim') : ''));
    else if (f.agent_credits > 0) out.push(tn('bill.feat.agentN', f.agent_credits) + (f.agent_maxim ? ' · ' + t('bill.feat.maxim') : ''));
    return out;
  }

  function addonsPanel(catalog, s, can) {
    var p = panel(t('bill.addons'));
    var g = h('div', 'bl-addons');
    var paid = s.plan && s.plan !== 'free' && s.plan !== 'trial';
    (catalog.addons || []).forEach(function (a) {
      var recurring = a.addon === 'extra_brand' || a.addon === 'extra_seat';
      var title = a.grants === 'credits' ? tn('bill.pack', a.qty)
        : a.addon === 'publishes_100' ? t('bill.pub100')
          : a.addon === 'extra_brand' ? t('bill.brand1') : a.addon === 'extra_seat' ? t('bill.seat1') : a.addon;
      var box = h('div', 'bl-addon');
      box.appendChild(h('b', null, title));
      var tag = taxTag(catalog);
      box.appendChild(h('div', 'bl-note', money(shown(catalog, a.price_eur, a.price_gross_eur)) + (tag ? ' ' + tag : '') +
        ' · ' + (recurring ? t('bill.monthlyAddon') : t('bill.oneOff'))));
      var b = btn(recurring ? t('bill.add') : t('bill.buy'), 'ghost');
      var allowed = s.billable !== false && catalog.payments_configured && (recurring ? (can.plan && paid) : can.tokens);
      if (!allowed) {
        b.disabled = true;
        b.title = s.billable === false ? t('bill.house') : !catalog.payments_configured ? t('bill.notConfigured') : (recurring && !paid ? t('bill.up.plan') : t('bill.noPerm'));
      } else {
        b.addEventListener('click', function () {
          var body = a.grants === 'credits' ? { pack: a.qty } : { addon: a.addon, quantity: 1 };
          checkout(body, b);
        });
      }
      box.appendChild(b);
      g.appendChild(box);
    });
    p.appendChild(g);
    p.appendChild(h('div', 'bl-note', t('bill.packsNote')));
    if (hasVat(catalog)) p.appendChild(h('div', 'bl-note', vatNote(catalog)));
    return p;
  }

  function invoicesPanel(s) {
    var p = panel(t('bill.invoices'));
    var list = s.invoices || [];
    if (s.invoices_error) { p.appendChild(h('div', 'bl-note', s.invoices_error)); return p; }
    if (!list.length) { p.appendChild(h('div', 'bl-note', t('bill.noInvoices'))); return p; }
    var tb = h('table', 'bl-inv');
    var hr = h('tr');
    [t('bill.date'), '#', t('bill.amount'), ''].forEach(function (x, i) {
      hr.appendChild(h('th', i === 1 ? 'opt' : null, x));
    });
    tb.appendChild(hr);
    list.forEach(function (inv) {
      var tr = h('tr');
      tr.appendChild(h('td', null, day(inv.created)));
      tr.appendChild(h('td', 'opt', inv.number || ''));
      tr.appendChild(h('td', null, money(inv.total, true) + (inv.status && inv.status !== 'paid' ? ' · ' + inv.status : '')));
      var td = h('td');
      [['hosted_invoice_url', t('bill.view')], ['invoice_pdf', t('bill.pdf')]].forEach(function (k) {
        var u = AP.safeUrl(inv[k[0]]);
        if (!u || u.indexOf('https://') !== 0) return;
        var a = h('a', null, k[1]);
        a.href = u; a.target = '_blank'; a.rel = 'noopener noreferrer';
        a.style.marginRight = '10px';
        td.appendChild(a);
      });
      tr.appendChild(td);
      tb.appendChild(tr);
    });
    p.appendChild(tb);
    return p;
  }

  var cache = null;
  var ovInfo = null;     // this account's overage state (for the upgrade prompt)
  function draw(el) {
    var d = cache;
    el.textContent = '';
    var wrap = h('div', 'bl-wrap');
    if (!d) { wrap.appendChild(h('div', 'bl-note', t('bill.loadFail'))); el.appendChild(wrap); return; }
    var can = perms(d.me);
    wrap.appendChild(statusPanel(d.summary, can));
    var vp = verifyPanel(d.summary);
    if (vp) wrap.appendChild(vp);
    wrap.appendChild(usagePanel(d.summary));
    ovInfo = d.summary.overage || ovInfo;
    var op = overagePanel(d.summary, can, function () { draw(el); });
    if (op) wrap.appendChild(op);
    wrap.appendChild(plansPanel(d.catalog, d.summary, can, function () { draw(el); }));
    wrap.appendChild(addonsPanel(d.catalog, d.summary, can));
    if (can.plan) wrap.appendChild(invoicesPanel(d.summary));
    el.appendChild(wrap);
  }

  function render(el) {
    el.textContent = '';
    var wrap = h('div', 'bl-wrap');
    wrap.appendChild(h('div', 'bl-k', '…'));
    el.appendChild(wrap);
    Promise.all([
      AP.api('/plans', { quiet: true }),
      AP.api('/billing/summary', { quiet: true }),
      AP.api('/auth/me', { quiet: true }).catch(function () { return {}; })
    ]).then(function (r) {
      cache = { catalog: r[0] || {}, summary: r[1] || {}, me: r[2] || {} };
      draw(el);
    }).catch(function () { cache = null; draw(el); });
  }

  AP.registerView({ id: 'billing', label: 'bill.nav', icon: 'card', order: 80, render: render });

  function openView() {
    var a = document.querySelector('.nav a[data-view="ext-billing"]');
    if (a) a.click();
  }

  // ---- upgrade prompt on 402 / unverified email ---------------------------------
  var UPSELL = ['', 'not_in_plan', 'quota_exceeded', 'account_inactive', 'entitlement', 'overage_cap_reached'];
  var upEl = null, upAt = 0, upLast = null;
  function upgradePrompt(code, detail, relabel) {
    var now = Date.now();
    if (!relabel && upEl && now - upAt < 3000) return;
    if (!relabel) upAt = now;
    upLast = { code: code, detail: detail };
    if (upEl) upEl.remove();
    upEl = h('div', 'bl-up');
    upEl.setAttribute('role', 'status');
    var msg = code === 'email_unverified' ? t('bill.up.email')
      : code === 'quota_exceeded' ? t('bill.up.quota')
        : code === 'overage_cap_reached' ? t('bill.up.capReached')
          : code === 'account_inactive' ? t('bill.up.inactive') : t('bill.up.plan');
    // out of allowance and overage is offered on this plan but not on: say so
    if (code === 'quota_exceeded' && ovInfo && ovInfo.offered && ovInfo.eligible && !ovInfo.enabled) {
      msg += ' ' + t('bill.up.overage');
    }
    upEl.appendChild(h('span', null, detail ? msg + ' ' + detail : msg));
    var see = btn(t('bill.up.see'), 'pri', function () { close(); openView(); });
    var x = btn(t('bill.up.close'), 'ghost', close);
    function close() { if (upEl) { upEl.remove(); upEl = null; } }
    upEl.appendChild(see); upEl.appendChild(x);
    document.body.appendChild(upEl);
    var mine = upEl;
    setTimeout(function () { if (upEl === mine) close(); }, Math.max(1000, 12000 - (Date.now() - upAt)));
  }
  // the prompt lives outside any view, so the core's re-render on a language change
  // doesn't reach it: rebuild it (same code, same remaining time) in the new language
  if (typeof AP.on === 'function') {
    AP.on('locale:changed', function () { if (upEl && upLast) upgradePrompt(upLast.code, upLast.detail, true); });
  }

  // The prompt may fire before the Billing view was ever opened: learn whether overage
  // is offered (once) and relabel the prompt that is showing.
  var ovLoading = false;
  function loadOverage() {
    if (ovLoading || typeof AP.api !== 'function') return;
    ovLoading = true;
    AP.api('/billing/overage', { quiet: true }).then(function (r) {
      if (r && typeof r === 'object') ovInfo = r;
      if (upEl && upLast && ovInfo && ovInfo.offered) upgradePrompt(upLast.code, upLast.detail, true);
    }).catch(function () { ovLoading = false; });
  }

  // Observe same-origin API responses without consuming their bodies: the code comes
  // from the X-AdPilot-Code header the entitlement errors carry.
  if (typeof window.fetch === 'function') {
    var _fetch = window.fetch;
    window.fetch = function (input, init) {
      return _fetch.apply(this, arguments).then(function (r) {
        try {
          var url = typeof input === 'string' ? input : (input && input.url) || '';
          var path = new URL(url, location.origin);
          if (path.origin === location.origin && path.pathname.indexOf('/billing/') !== 0) {
            var code = r.headers.get('X-AdPilot-Code') || '';
            // plan limits only: a 402 about payments being unavailable isn't an upsell
            if ((r.status === 402 && UPSELL.indexOf(code) >= 0) || (r.status === 403 && code === 'email_unverified')) {
              upgradePrompt(code, '');
              if (code === 'quota_exceeded' && !ovInfo) loadOverage();
            }
          }
        } catch (_) { /* never break the caller's fetch */ }
        return r;
      });
    };
  }

  // ---- return from Stripe Checkout / Portal (/app?billing=…#billing) ---------------
  var q = new URLSearchParams(location.search).get('billing');
  var wantView = location.hash === '#billing' || !!q;
  if (q) {
    var m = { success: 'bill.success', cancel: 'bill.cancel', updated: 'bill.updated' }[q];
    if (m) AP.toast(t(m), q === 'cancel');
    try { history.replaceState({}, '', location.pathname + '#billing'); } catch (_) {}
  }
  if (wantView) {
    // the core boot() signs in and then opens the dashboard; open Billing after that
    var tries = 0;
    var iv = setInterval(function () {
      tries += 1;
      var auth = document.getElementById('authWrap');
      var ready = document.querySelector('.nav a.on') && !(auth && auth.classList.contains('on'));
      if (ready || tries > 50) {
        clearInterval(iv);
        if (ready) openView();
      }
    }, 200);
  }
})(window.AdPilot);
