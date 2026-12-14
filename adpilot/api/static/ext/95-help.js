// Help view: the help center inside the studio. The articles come from
// GET /help/api/articles (the same text as the public /help page, with studio labels
// already substituted) as structured blocks of plain-text runs, rendered with
// textContent only. Left: a grouped table of contents with a search box (a select at
// phone width). Deep links: #help/<article>. Two guides live in this file: connecting
// Facebook and Instagram (with pictures under /static/help/) and, for the platform
// admin only, the operator guide (where every key lives, the Meta app, the Ad Library
// token). No inline handlers; links pass AdPilot.safeUrl.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'help.nav': 'Help', 'help.title': 'Help & guides',
      'help.search': 'Search the help', 'help.searchPh': 'Search by title or text…', 'help.noResults': 'No article matches.', 'help.contents': 'Help topics', 'help.jump': 'Go to a topic', 'help.openPublic': 'Open in a new tab', 'help.loading': 'Loading the guides…', 'help.loadFail': 'The guides could not be loaded right now.', 'help.retry': 'Try again', 'help.sub': 'Every tab, button and setting, step by step — and the routines that work.', 'help.fbGroup': 'Facebook and Instagram',
      'help.fb.title': 'Connect Facebook and Instagram',
      'help.fb.intro': 'One sign-in connects your Facebook Page and the Instagram professional account linked to it. AdPilot never sees your password: Facebook hands it a Page token, stored encrypted.',
      'help.fb.s1': 'Open Settings and scroll to "Social accounts". Click "Connect with Facebook".',
      'help.fb.s2': 'Facebook opens its own login window. Sign in with the personal profile that manages your Page (not with the Page itself).',
      'help.fb.s3': 'Tick the Page and the Instagram account AdPilot may post to, and keep every permission on. Facebook asks for them so AdPilot can publish and read results.',
      'help.fb.s4': 'Click Done. You are back in AdPilot with the message "Facebook connected"; the panel shows a green tick for Facebook and one for Instagram.',
      'help.fb.s5': 'Try it: generate a post in Create, choose Facebook or Instagram and publish it now, or schedule it in the Calendar.',
      'help.fb.go': 'Open Settings',
      'help.ig.title': 'Before Instagram shows up',
      'help.ig.body': 'Instagram publishing works only with a professional account (Business or Creator) that is linked to your Facebook Page. In the Instagram app: Settings → Account type and tools → Switch to professional account. Then on Facebook: your Page → Settings → Linked accounts → Instagram → Connect. Afterwards click "Connect with Facebook" again in AdPilot.',
      'help.fix.title': 'If something goes wrong',
      'help.fix.denied': '"Facebook connection was cancelled": the window was closed or the request declined. Start again from Settings.',
      'help.fix.badstate': '"The Facebook login expired": the sign-in link is valid for a few minutes only. Click "Connect with Facebook" again.',
      'help.fix.error': '"Facebook connection failed": Facebook refused the exchange. Usually the platform\'s Facebook app is not yet approved for your Page, or the Page is not fully set up. Tell the person who runs AdPilot for you.',
      'help.fix.notReady': '"One-click Facebook login is not switched on yet": the operator has not configured the Meta app. Until then a Page token can be pasted under "Advanced".',
      'help.fix.noPage': 'No Page in Facebook\'s list: your profile needs full control or content access on the Page (Page → Settings → Page access).',
      'help.net.title': 'Other networks',
      'help.net.body': 'LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, Reddit and Snapchat are under Settings → Social networks. Each opens its own sign-in; afterwards you choose the page, board, channel or location to post to. Only the account owner can connect networks.',
      'help.op.title': 'Operator guide',
      'help.op.badge': 'Platform admin only',
      'help.op.keys.title': 'Where every key lives',
      'help.op.keys.body': 'Keys and secrets are set in Cloudflare only: Workers & Pages → the adpilot Worker → Settings → Variables and Secrets → Add, type "Secret". Convex holds exactly one variable, ADPILOT_BACKEND_KEY, with the same value as the Cloudflare secret of that name (Convex dashboard → Settings → Environment Variables). Nothing is ever typed into the admin console. After adding or changing a secret press Deploy: the container restarts with it.',
      'help.op.keys.list': 'Provider keys: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY (text and pictures), WAVESPEED_API_KEY (house video and the presenter), FAL_KEY (video fallback; the only engine customers may bring a key for), ELEVENLABS_API_KEY (voice-over). Platform: ADPILOT_AUTH_SECRET, ADPILOT_ENCRYPTION_KEY, ADPILOT_CRON_SECRET, ADPILOT_SETUP_TOKEN, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RESEND_API_KEY. Plain text variable: ADPILOT_PUBLIC_ORIGIN = https://your host.',
      'help.op.meta.title': 'Switch on "Connect with Facebook"',
      'help.op.meta.s1': 'Create a Meta app at developers.facebook.com (My Apps → Create app → type "Business"). Add the product "Facebook Login for Business".',
      'help.op.meta.s2': 'Facebook Login for Business → Settings → "Valid OAuth Redirect URIs": add https://your host/connect/meta/callback and https://your host/connections/facebook/callback. Under App settings → Basic add your host to "App domains" and fill in the privacy policy URL.',
      'help.op.meta.s3': 'Copy the App ID and the App secret into the Cloudflare secrets META_APP_ID and META_APP_SECRET, and set ADPILOT_PUBLIC_ORIGIN to https://your host. Deploy.',
      'help.op.meta.s4': 'App Review: request pages_show_list, pages_manage_posts, pages_read_engagement, business_management, instagram_basic and instagram_content_publish, then switch the app to Live. Until the review passes only people with a role on the app (App roles → Testers) can connect.',
      'help.op.adlib.title': 'Competitor radar: the Meta Ad Library token',
      'help.op.adlib.body': 'The radar reads competitor ads through the Ad Library API with one platform token. It is the operator\'s token, never a customer\'s; workspace owners only see the banner "Meta Ad Library is not connected" until it is set.',
      'help.op.adlib.s1': 'Confirm your identity at facebook.com/ID (the confirmation Meta requires for ads about social issues, elections or politics). It can take a few days.',
      'help.op.adlib.s2': 'With the same Facebook account open developers.facebook.com/tools/explorer, choose your Meta app and "User Token", then click "Generate Access Token" (no extra permissions are needed).',
      'help.op.adlib.s3': 'Extend it to a long-lived token: Tools → Access Token Debugger → "Extend Access Token" (about 60 days). Repeat before it expires.',
      'help.op.adlib.s4': 'Store it as the Cloudflare secret ADPILOT_META_AD_LIBRARY_TOKEN and press Deploy. The banner disappears with the next scan.',
      'help.op.mfa': 'In production the admin console opens only after a two-factor sign-in: Settings → Security → set up two-factor authentication, then sign out and in again.',
      'help.op.convex': 'Convex: only ADPILOT_BACKEND_KEY. Set the same value in Convex (Settings → Environment Variables) and in Cloudflare (as a Secret), then Deploy. Until both match every store call answers "server misconfigured".',
      'help.step': 'Step'
    },
    ro: {
      'help.nav': 'Ajutor', 'help.title': 'Ajutor și ghiduri',
      'help.search': 'Caută în ajutor', 'help.searchPh': 'Caută după titlu sau text…', 'help.noResults': 'Niciun articol nu se potrivește.', 'help.contents': 'Subiecte de ajutor', 'help.jump': 'Mergi la un subiect', 'help.openPublic': 'Deschide într-o filă nouă', 'help.loading': 'Se încarcă ghidurile…', 'help.loadFail': 'Ghidurile nu au putut fi încărcate acum.', 'help.retry': 'Încearcă din nou', 'help.sub': 'Fiecare filă, buton și setare, pas cu pas — și rutinele care funcționează.', 'help.fbGroup': 'Facebook și Instagram',
      'help.fb.title': 'Conectează Facebook și Instagram',
      'help.fb.intro': 'O singură autentificare conectează Pagina ta de Facebook și contul Instagram profesional legat de ea. AdPilot nu vede niciodată parola ta: Facebook îi dă un token de Pagină, stocat criptat.',
      'help.fb.s1': 'Deschide Setări și derulează la „Conturi sociale”. Apasă „Conectează-te cu Facebook”.',
      'help.fb.s2': 'Facebook deschide propria fereastră de autentificare. Conectează-te cu profilul personal care administrează Pagina (nu cu Pagina însăși).',
      'help.fb.s3': 'Bifează Pagina și contul Instagram în care AdPilot poate posta și lasă toate permisiunile active. Facebook le cere ca AdPilot să poată publica și citi rezultatele.',
      'help.fb.s4': 'Apasă Gata. Revii în AdPilot cu mesajul „Facebook conectat”; panoul arată o bifă verde pentru Facebook și una pentru Instagram.',
      'help.fb.s5': 'Încearcă: generează o postare în Creează, alege Facebook sau Instagram și publică acum sau programeaz-o în Calendar.',
      'help.fb.go': 'Deschide Setările',
      'help.ig.title': 'Înainte să apară Instagram',
      'help.ig.body': 'Publicarea pe Instagram funcționează doar cu un cont profesional (Business sau Creator) legat de Pagina ta de Facebook. În aplicația Instagram: Setări → Tip de cont și instrumente → Treci la cont profesional. Apoi pe Facebook: Pagina ta → Setări → Conturi conectate → Instagram → Conectează. După aceea apasă din nou „Conectează-te cu Facebook” în AdPilot.',
      'help.fix.title': 'Dacă ceva nu merge',
      'help.fix.denied': '„Conectarea Facebook a fost anulată”: fereastra a fost închisă sau cererea refuzată. Reia din Setări.',
      'help.fix.badstate': '„Autentificarea Facebook a expirat”: linkul de autentificare e valabil doar câteva minute. Apasă din nou „Conectează-te cu Facebook”.',
      'help.fix.error': '„Conectarea Facebook a eșuat”: Facebook a refuzat schimbul. De obicei aplicația Facebook a platformei nu este încă aprobată pentru Pagina ta sau Pagina nu este configurată complet. Anunță persoana care administrează AdPilot pentru tine.',
      'help.fix.notReady': '„Conectarea Facebook cu un clic nu este încă activă”: operatorul nu a configurat aplicația Meta. Până atunci se poate lipi un token de Pagină la „Avansat”.',
      'help.fix.noPage': 'Nicio Pagină în lista Facebook: profilul tău are nevoie de control total sau acces la conținut pe Pagină (Pagina → Setări → Acces la Pagină).',
      'help.net.title': 'Alte rețele',
      'help.net.body': 'LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, Reddit și Snapchat sunt la Setări → Rețele sociale. Fiecare deschide propria autentificare; apoi alegi pagina, panoul, canalul sau locația în care postezi. Doar proprietarul contului poate conecta rețele.',
      'help.op.title': 'Ghidul operatorului',
      'help.op.badge': 'Doar administratorul platformei',
      'help.op.keys.title': 'Unde stă fiecare cheie',
      'help.op.keys.body': 'Cheile și secretele se setează doar în Cloudflare: Workers & Pages → Worker-ul adpilot → Settings → Variables and Secrets → Add, tipul „Secret”. Convex are exact o variabilă, ADPILOT_BACKEND_KEY, cu aceeași valoare ca secretul Cloudflare cu acest nume (Convex → Settings → Environment Variables). Nimic nu se introduce vreodată în consola de administrare. După adăugarea sau schimbarea unui secret apasă Deploy: containerul repornește cu el.',
      'help.op.keys.list': 'Chei de furnizori: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY (text și imagini), WAVESPEED_API_KEY (video intern și prezentatorul), FAL_KEY (rezervă video; singurul motor pentru care clienții pot aduce o cheie), ELEVENLABS_API_KEY (voce). Platformă: ADPILOT_AUTH_SECRET, ADPILOT_ENCRYPTION_KEY, ADPILOT_CRON_SECRET, ADPILOT_SETUP_TOKEN, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RESEND_API_KEY. Variabilă text simplă: ADPILOT_PUBLIC_ORIGIN = https://gazda ta.',
      'help.op.meta.title': 'Activează „Conectează-te cu Facebook”',
      'help.op.meta.s1': 'Creează o aplicație Meta la developers.facebook.com (My Apps → Create app → tipul „Business”). Adaugă produsul „Facebook Login for Business”.',
      'help.op.meta.s2': 'Facebook Login for Business → Settings → „Valid OAuth Redirect URIs”: adaugă https://gazda ta/connect/meta/callback și https://gazda ta/connections/facebook/callback. La App settings → Basic adaugă gazda la „App domains” și completează adresa politicii de confidențialitate.',
      'help.op.meta.s3': 'Copiază App ID și App secret în secretele Cloudflare META_APP_ID și META_APP_SECRET și setează ADPILOT_PUBLIC_ORIGIN la https://gazda ta. Deploy.',
      'help.op.meta.s4': 'App Review: cere pages_show_list, pages_manage_posts, pages_read_engagement, business_management, instagram_basic și instagram_content_publish, apoi treci aplicația pe Live. Până trece revizuirea se pot conecta doar persoanele cu un rol în aplicație (App roles → Testers).',
      'help.op.adlib.title': 'Radarul concurenței: tokenul Meta Ad Library',
      'help.op.adlib.body': 'Radarul citește reclamele concurenței prin Ad Library API cu un singur token de platformă. Este tokenul operatorului, niciodată al unui client; proprietarii de spații văd doar bannerul „Meta Ad Library nu este conectată” până este setat.',
      'help.op.adlib.s1': 'Confirmă-ți identitatea la facebook.com/ID (confirmarea cerută de Meta pentru reclame despre teme sociale, alegeri sau politică). Poate dura câteva zile.',
      'help.op.adlib.s2': 'Cu același cont Facebook deschide developers.facebook.com/tools/explorer, alege aplicația Meta și „User Token”, apoi apasă „Generate Access Token” (nu sunt necesare permisiuni suplimentare).',
      'help.op.adlib.s3': 'Prelungește-l într-un token de lungă durată: Tools → Access Token Debugger → „Extend Access Token” (circa 60 de zile). Repetă înainte să expire.',
      'help.op.adlib.s4': 'Salvează-l ca secretul Cloudflare ADPILOT_META_AD_LIBRARY_TOKEN și apasă Deploy. Bannerul dispare la următoarea scanare.',
      'help.op.mfa': 'În producție consola de administrare se deschide doar după autentificare cu doi factori: Setări → Securitate → configurează autentificarea cu doi factori, apoi ieși și intră din nou.',
      'help.op.convex': 'Convex: doar ADPILOT_BACKEND_KEY. Setează aceeași valoare în Convex (Settings → Environment Variables) și în Cloudflare (ca Secret), apoi Deploy. Până se potrivesc, fiecare apel către stocare răspunde „server misconfigured”.',
      'help.step': 'Pasul'
    },
    el: {
      'help.nav': 'Βοήθεια', 'help.title': 'Βοήθεια και οδηγοί',
      'help.search': 'Αναζήτηση στη βοήθεια', 'help.searchPh': 'Αναζήτηση με τίτλο ή κείμενο…', 'help.noResults': 'Κανένα άρθρο δεν ταιριάζει.', 'help.contents': 'Θέματα βοήθειας', 'help.jump': 'Μετάβαση σε θέμα', 'help.openPublic': 'Άνοιγμα σε νέα καρτέλα', 'help.loading': 'Φόρτωση των οδηγών…', 'help.loadFail': 'Οι οδηγοί δεν μπόρεσαν να φορτωθούν αυτή τη στιγμή.', 'help.retry': 'Δοκιμάστε ξανά', 'help.sub': 'Κάθε καρτέλα, κουμπί και ρύθμιση, βήμα βήμα — και οι ρουτίνες που λειτουργούν.', 'help.fbGroup': 'Facebook και Instagram',
      'help.fb.title': 'Σύνδεση Facebook και Instagram',
      'help.fb.intro': 'Μία σύνδεση συνδέει τη Σελίδα σας στο Facebook και τον επαγγελματικό λογαριασμό Instagram που είναι συνδεδεμένος με αυτήν. Το AdPilot δεν βλέπει ποτέ τον κωδικό σας: το Facebook του δίνει ένα token Σελίδας, που αποθηκεύεται κρυπτογραφημένο.',
      'help.fb.s1': 'Ανοίξτε τις Ρυθμίσεις και πηγαίνετε στους «Λογαριασμούς κοινωνικών δικτύων». Πατήστε «Σύνδεση με Facebook».',
      'help.fb.s2': 'Το Facebook ανοίγει το δικό του παράθυρο σύνδεσης. Συνδεθείτε με το προσωπικό προφίλ που διαχειρίζεται τη Σελίδα (όχι με την ίδια τη Σελίδα).',
      'help.fb.s3': 'Επιλέξτε τη Σελίδα και τον λογαριασμό Instagram όπου μπορεί να δημοσιεύει το AdPilot και αφήστε όλα τα δικαιώματα ενεργά. Το Facebook τα ζητά ώστε το AdPilot να δημοσιεύει και να διαβάζει αποτελέσματα.',
      'help.fb.s4': 'Πατήστε Τέλος. Επιστρέφετε στο AdPilot με το μήνυμα «Το Facebook συνδέθηκε»· το πλαίσιο δείχνει πράσινο σημάδι για το Facebook και ένα για το Instagram.',
      'help.fb.s5': 'Δοκιμάστε το: δημιουργήστε μια ανάρτηση στο Δημιουργία, επιλέξτε Facebook ή Instagram και δημοσιεύστε τώρα ή προγραμματίστε την στο Ημερολόγιο.',
      'help.fb.go': 'Άνοιγμα Ρυθμίσεων',
      'help.ig.title': 'Πριν εμφανιστεί το Instagram',
      'help.ig.body': 'Η δημοσίευση στο Instagram λειτουργεί μόνο με επαγγελματικό λογαριασμό (Business ή Creator) συνδεδεμένο με τη Σελίδα σας στο Facebook. Στην εφαρμογή Instagram: Ρυθμίσεις → Τύπος λογαριασμού και εργαλεία → Μετάβαση σε επαγγελματικό λογαριασμό. Έπειτα στο Facebook: η Σελίδα σας → Ρυθμίσεις → Συνδεδεμένοι λογαριασμοί → Instagram → Σύνδεση. Μετά πατήστε ξανά «Σύνδεση με Facebook» στο AdPilot.',
      'help.fix.title': 'Αν κάτι πάει στραβά',
      'help.fix.denied': '«Η σύνδεση με το Facebook ακυρώθηκε»: το παράθυρο έκλεισε ή το αίτημα απορρίφθηκε. Ξεκινήστε ξανά από τις Ρυθμίσεις.',
      'help.fix.badstate': '«Η σύνδεση στο Facebook έληξε»: ο σύνδεσμος ισχύει μόνο για λίγα λεπτά. Πατήστε ξανά «Σύνδεση με Facebook».',
      'help.fix.error': '«Η σύνδεση με το Facebook απέτυχε»: το Facebook αρνήθηκε την ανταλλαγή. Συνήθως η εφαρμογή Facebook της πλατφόρμας δεν έχει εγκριθεί ακόμη για τη Σελίδα σας ή η Σελίδα δεν είναι πλήρως ρυθμισμένη. Ενημερώστε το άτομο που διαχειρίζεται το AdPilot για εσάς.',
      'help.fix.notReady': '«Η σύνδεση Facebook με ένα κλικ δεν είναι ακόμη ενεργή»: ο διαχειριστής δεν έχει ρυθμίσει την εφαρμογή Meta. Μέχρι τότε μπορείτε να επικολλήσετε ένα token Σελίδας στο «Για προχωρημένους».',
      'help.fix.noPage': 'Καμία Σελίδα στη λίστα του Facebook: το προφίλ σας χρειάζεται πλήρη έλεγχο ή πρόσβαση περιεχομένου στη Σελίδα (Σελίδα → Ρυθμίσεις → Πρόσβαση στη Σελίδα).',
      'help.net.title': 'Άλλα δίκτυα',
      'help.net.body': 'LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, Reddit και Snapchat βρίσκονται στις Ρυθμίσεις → Κοινωνικά δίκτυα. Καθένα ανοίγει τη δική του σύνδεση· μετά επιλέγετε τη σελίδα, τον πίνακα, το κανάλι ή την τοποθεσία όπου θα δημοσιεύετε. Μόνο ο κάτοχος του λογαριασμού μπορεί να συνδέσει δίκτυα.',
      'help.op.title': 'Οδηγός διαχειριστή',
      'help.op.badge': 'Μόνο για τον διαχειριστή της πλατφόρμας',
      'help.op.keys.title': 'Πού βρίσκεται κάθε κλειδί',
      'help.op.keys.body': 'Τα κλειδιά και τα μυστικά ορίζονται μόνο στο Cloudflare: Workers & Pages → ο Worker adpilot → Settings → Variables and Secrets → Add, τύπος «Secret». Το Convex έχει ακριβώς μία μεταβλητή, ADPILOT_BACKEND_KEY, με την ίδια τιμή με το μυστικό Cloudflare με αυτό το όνομα (Convex → Settings → Environment Variables). Τίποτα δεν πληκτρολογείται ποτέ στην κονσόλα διαχείρισης. Μετά την προσθήκη ή αλλαγή ενός μυστικού πατήστε Deploy: το container επανεκκινεί με αυτό.',
      'help.op.keys.list': 'Κλειδιά παρόχων: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY (κείμενο και εικόνες), WAVESPEED_API_KEY (εσωτερικό βίντεο και παρουσιαστής), FAL_KEY (εφεδρικό βίντεο· η μόνη μηχανή για την οποία οι πελάτες μπορούν να φέρουν κλειδί), ELEVENLABS_API_KEY (αφήγηση). Πλατφόρμα: ADPILOT_AUTH_SECRET, ADPILOT_ENCRYPTION_KEY, ADPILOT_CRON_SECRET, ADPILOT_SETUP_TOKEN, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RESEND_API_KEY. Απλή μεταβλητή κειμένου: ADPILOT_PUBLIC_ORIGIN = https://ο host σας.',
      'help.op.meta.title': 'Ενεργοποίηση της «Σύνδεσης με Facebook»',
      'help.op.meta.s1': 'Δημιουργήστε εφαρμογή Meta στο developers.facebook.com (My Apps → Create app → τύπος «Business»). Προσθέστε το προϊόν «Facebook Login for Business».',
      'help.op.meta.s2': 'Facebook Login for Business → Settings → «Valid OAuth Redirect URIs»: προσθέστε https://ο host σας/connect/meta/callback και https://ο host σας/connections/facebook/callback. Στο App settings → Basic προσθέστε τον host στους «Τομείς εφαρμογής» και συμπληρώστε τη διεύθυνση της πολιτικής απορρήτου.',
      'help.op.meta.s3': 'Αντιγράψτε το App ID και το App secret στα μυστικά Cloudflare META_APP_ID και META_APP_SECRET και ορίστε το ADPILOT_PUBLIC_ORIGIN σε https://ο host σας. Deploy.',
      'help.op.meta.s4': 'App Review: ζητήστε pages_show_list, pages_manage_posts, pages_read_engagement, business_management, instagram_basic και instagram_content_publish και γυρίστε την εφαρμογή σε Live. Μέχρι να περάσει ο έλεγχος μπορούν να συνδεθούν μόνο άτομα με ρόλο στην εφαρμογή (App roles → Testers).',
      'help.op.adlib.title': 'Ραντάρ ανταγωνισμού: το token Meta Ad Library',
      'help.op.adlib.body': 'Το ραντάρ διαβάζει διαφημίσεις ανταγωνιστών μέσω του Ad Library API με ένα token πλατφόρμας. Είναι το token του διαχειριστή, ποτέ πελάτη· οι κάτοχοι χώρων εργασίας βλέπουν μόνο το μήνυμα «Η Meta Ad Library δεν είναι συνδεδεμένη» μέχρι να οριστεί.',
      'help.op.adlib.s1': 'Επιβεβαιώστε την ταυτότητά σας στο facebook.com/ID (η επιβεβαίωση που απαιτεί η Meta για διαφημίσεις κοινωνικών θεμάτων, εκλογών ή πολιτικής). Μπορεί να πάρει μερικές ημέρες.',
      'help.op.adlib.s2': 'Με τον ίδιο λογαριασμό Facebook ανοίξτε το developers.facebook.com/tools/explorer, επιλέξτε την εφαρμογή Meta και «User Token» και πατήστε «Generate Access Token» (δεν χρειάζονται επιπλέον δικαιώματα).',
      'help.op.adlib.s3': 'Επεκτείνετέ το σε token μεγάλης διάρκειας: Tools → Access Token Debugger → «Extend Access Token» (περίπου 60 ημέρες). Επαναλάβετε πριν λήξει.',
      'help.op.adlib.s4': 'Αποθηκεύστε το ως μυστικό Cloudflare ADPILOT_META_AD_LIBRARY_TOKEN και πατήστε Deploy. Το μήνυμα εξαφανίζεται με την επόμενη σάρωση.',
      'help.op.mfa': 'Στην παραγωγή η κονσόλα διαχείρισης ανοίγει μόνο μετά από σύνδεση δύο παραγόντων: Ρυθμίσεις → Ασφάλεια → ρύθμιση ταυτοποίησης δύο παραγόντων, μετά αποσύνδεση και νέα σύνδεση.',
      'help.op.convex': 'Convex: μόνο ADPILOT_BACKEND_KEY. Ορίστε την ίδια τιμή στο Convex (Settings → Environment Variables) και στο Cloudflare (ως Secret) και μετά Deploy. Μέχρι να ταιριάξουν, κάθε κλήση προς την αποθήκη απαντά «server misconfigured».',
      'help.step': 'Βήμα'
    },
    fr: {
      'help.nav': 'Aide', 'help.title': 'Aide et guides',
      'help.search': 'Rechercher dans l’aide', 'help.searchPh': 'Rechercher par titre ou texte…', 'help.noResults': 'Aucun article ne correspond.', 'help.contents': 'Rubriques d’aide', 'help.jump': 'Aller à une rubrique', 'help.openPublic': 'Ouvrir dans un nouvel onglet', 'help.loading': 'Chargement des guides…', 'help.loadFail': 'Les guides n’ont pas pu être chargés pour le moment.', 'help.retry': 'Réessayer', 'help.sub': 'Chaque onglet, bouton et réglage, pas à pas — et les routines qui fonctionnent.', 'help.fbGroup': 'Facebook et Instagram',
      'help.fb.title': 'Connecter Facebook et Instagram',
      'help.fb.intro': 'Une seule connexion relie votre Page Facebook et le compte Instagram professionnel qui lui est lié. AdPilot ne voit jamais votre mot de passe : Facebook lui remet un jeton de Page, stocké chiffré.',
      'help.fb.s1': 'Ouvrez Paramètres et descendez jusqu\'à « Comptes sociaux ». Cliquez sur « Connecter avec Facebook ».',
      'help.fb.s2': 'Facebook ouvre sa propre fenêtre de connexion. Connectez-vous avec le profil personnel qui gère votre Page (pas avec la Page elle-même).',
      'help.fb.s3': 'Cochez la Page et le compte Instagram où AdPilot peut publier, et laissez toutes les autorisations activées. Facebook les demande pour qu\'AdPilot puisse publier et lire les résultats.',
      'help.fb.s4': 'Cliquez sur Terminé. Vous revenez dans AdPilot avec le message « Facebook connecté » ; le panneau affiche une coche verte pour Facebook et une pour Instagram.',
      'help.fb.s5': 'Essayez : générez une publication dans Créer, choisissez Facebook ou Instagram et publiez maintenant, ou planifiez-la dans le Calendrier.',
      'help.fb.go': 'Ouvrir les Paramètres',
      'help.ig.title': 'Avant qu\'Instagram n\'apparaisse',
      'help.ig.body': 'La publication sur Instagram ne fonctionne qu\'avec un compte professionnel (Business ou Créateur) lié à votre Page Facebook. Dans l\'application Instagram : Paramètres → Type de compte et outils → Passer à un compte professionnel. Puis sur Facebook : votre Page → Paramètres → Comptes liés → Instagram → Connecter. Ensuite, cliquez à nouveau sur « Connecter avec Facebook » dans AdPilot.',
      'help.fix.title': 'En cas de problème',
      'help.fix.denied': '« La connexion Facebook a été annulée » : la fenêtre a été fermée ou la demande refusée. Recommencez depuis Paramètres.',
      'help.fix.badstate': '« La connexion Facebook a expiré » : le lien de connexion n\'est valable que quelques minutes. Cliquez à nouveau sur « Connecter avec Facebook ».',
      'help.fix.error': '« La connexion Facebook a échoué » : Facebook a refusé l\'échange. En général l\'application Facebook de la plateforme n\'est pas encore approuvée pour votre Page, ou la Page n\'est pas entièrement configurée. Prévenez la personne qui gère AdPilot pour vous.',
      'help.fix.notReady': '« La connexion Facebook en un clic n\'est pas encore activée » : l\'opérateur n\'a pas configuré l\'application Meta. En attendant, un jeton de Page peut être collé sous « Avancé ».',
      'help.fix.noPage': 'Aucune Page dans la liste Facebook : votre profil doit avoir le contrôle total ou l\'accès au contenu de la Page (Page → Paramètres → Accès à la Page).',
      'help.net.title': 'Autres réseaux',
      'help.net.body': 'LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, Reddit et Snapchat se trouvent sous Paramètres → Réseaux sociaux. Chacun ouvre sa propre connexion ; ensuite vous choisissez la page, le tableau, la chaîne ou le lieu où publier. Seul le propriétaire du compte peut connecter des réseaux.',
      'help.op.title': 'Guide de l\'opérateur',
      'help.op.badge': 'Administrateur de la plateforme uniquement',
      'help.op.keys.title': 'Où vit chaque clé',
      'help.op.keys.body': 'Les clés et secrets se définissent uniquement dans Cloudflare : Workers & Pages → le Worker adpilot → Settings → Variables and Secrets → Add, type « Secret ». Convex ne contient qu\'une variable, ADPILOT_BACKEND_KEY, avec la même valeur que le secret Cloudflare du même nom (Convex → Settings → Environment Variables). Rien n\'est jamais saisi dans la console d\'administration. Après l\'ajout ou la modification d\'un secret, cliquez sur Deploy : le conteneur redémarre avec.',
      'help.op.keys.list': 'Clés fournisseurs : ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY (texte et images), WAVESPEED_API_KEY (vidéo maison et présentateur), FAL_KEY (vidéo de secours ; le seul moteur pour lequel les clients peuvent apporter une clé), ELEVENLABS_API_KEY (voix off). Plateforme : ADPILOT_AUTH_SECRET, ADPILOT_ENCRYPTION_KEY, ADPILOT_CRON_SECRET, ADPILOT_SETUP_TOKEN, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RESEND_API_KEY. Variable texte simple : ADPILOT_PUBLIC_ORIGIN = https://votre hôte.',
      'help.op.meta.title': 'Activer « Connecter avec Facebook »',
      'help.op.meta.s1': 'Créez une application Meta sur developers.facebook.com (My Apps → Create app → type « Business »). Ajoutez le produit « Facebook Login for Business ».',
      'help.op.meta.s2': 'Facebook Login for Business → Settings → « Valid OAuth Redirect URIs » : ajoutez https://votre hôte/connect/meta/callback et https://votre hôte/connections/facebook/callback. Sous App settings → Basic, ajoutez votre hôte aux « App domains » et renseignez l\'URL de la politique de confidentialité.',
      'help.op.meta.s3': 'Copiez l\'App ID et l\'App secret dans les secrets Cloudflare META_APP_ID et META_APP_SECRET, et définissez ADPILOT_PUBLIC_ORIGIN sur https://votre hôte. Deploy.',
      'help.op.meta.s4': 'App Review : demandez pages_show_list, pages_manage_posts, pages_read_engagement, business_management, instagram_basic et instagram_content_publish, puis passez l\'application en Live. Tant que la revue n\'est pas passée, seules les personnes ayant un rôle sur l\'application (App roles → Testers) peuvent se connecter.',
      'help.op.adlib.title': 'Radar concurrentiel : le jeton Meta Ad Library',
      'help.op.adlib.body': 'Le radar lit les publicités des concurrents via l\'API Ad Library avec un seul jeton de plateforme. C\'est le jeton de l\'opérateur, jamais celui d\'un client ; les propriétaires d\'espaces ne voient que la bannière « Meta Ad Library n\'est pas connectée » tant qu\'il n\'est pas défini.',
      'help.op.adlib.s1': 'Confirmez votre identité sur facebook.com/ID (la confirmation exigée par Meta pour les publicités sur des enjeux sociaux, des élections ou la politique). Cela peut prendre quelques jours.',
      'help.op.adlib.s2': 'Avec le même compte Facebook, ouvrez developers.facebook.com/tools/explorer, choisissez votre application Meta et « User Token », puis cliquez sur « Generate Access Token » (aucune autorisation supplémentaire n\'est nécessaire).',
      'help.op.adlib.s3': 'Prolongez-le en jeton longue durée : Tools → Access Token Debugger → « Extend Access Token » (environ 60 jours). Répétez avant son expiration.',
      'help.op.adlib.s4': 'Enregistrez-le comme secret Cloudflare ADPILOT_META_AD_LIBRARY_TOKEN et cliquez sur Deploy. La bannière disparaît à la prochaine analyse.',
      'help.op.mfa': 'En production, la console d\'administration ne s\'ouvre qu\'après une connexion à deux facteurs : Paramètres → Sécurité → configurer l\'authentification à deux facteurs, puis déconnectez-vous et reconnectez-vous.',
      'help.op.convex': 'Convex : uniquement ADPILOT_BACKEND_KEY. Définissez la même valeur dans Convex (Settings → Environment Variables) et dans Cloudflare (en Secret), puis Deploy. Tant qu\'elles ne correspondent pas, chaque appel au stockage répond « server misconfigured ».',
      'help.step': 'Étape'
    },
    de: {
      'help.nav': 'Hilfe', 'help.title': 'Hilfe & Anleitungen',
      'help.search': 'Hilfe durchsuchen', 'help.searchPh': 'Nach Titel oder Text suchen…', 'help.noResults': 'Kein Artikel passt.', 'help.contents': 'Hilfethemen', 'help.jump': 'Zu einem Thema springen', 'help.openPublic': 'In neuem Tab öffnen', 'help.loading': 'Die Leitfäden werden geladen…', 'help.loadFail': 'Die Leitfäden konnten gerade nicht geladen werden.', 'help.retry': 'Erneut versuchen', 'help.sub': 'Jeder Reiter, jede Schaltfläche und Einstellung, Schritt für Schritt — und die Routinen, die funktionieren.', 'help.fbGroup': 'Facebook und Instagram',
      'help.fb.title': 'Facebook und Instagram verbinden',
      'help.fb.intro': 'Eine Anmeldung verbindet Ihre Facebook-Seite und das damit verknüpfte professionelle Instagram-Konto. AdPilot sieht Ihr Passwort nie: Facebook übergibt ein Seiten-Token, das verschlüsselt gespeichert wird.',
      'help.fb.s1': 'Öffnen Sie Einstellungen und gehen Sie zu „Soziale Konten“. Klicken Sie auf „Mit Facebook verbinden“.',
      'help.fb.s2': 'Facebook öffnet sein eigenes Anmeldefenster. Melden Sie sich mit dem persönlichen Profil an, das Ihre Seite verwaltet (nicht mit der Seite selbst).',
      'help.fb.s3': 'Haken Sie die Seite und das Instagram-Konto an, auf denen AdPilot posten darf, und lassen Sie alle Berechtigungen aktiv. Facebook fragt danach, damit AdPilot veröffentlichen und Ergebnisse lesen kann.',
      'help.fb.s4': 'Klicken Sie auf Fertig. Sie sind zurück in AdPilot mit der Meldung „Facebook verbunden“; das Feld zeigt je einen grünen Haken für Facebook und Instagram.',
      'help.fb.s5': 'Probieren Sie es: erstellen Sie unter Erstellen einen Beitrag, wählen Sie Facebook oder Instagram und veröffentlichen Sie sofort oder planen Sie ihn im Kalender.',
      'help.fb.go': 'Einstellungen öffnen',
      'help.ig.title': 'Bevor Instagram erscheint',
      'help.ig.body': 'Veröffentlichen auf Instagram funktioniert nur mit einem professionellen Konto (Business oder Creator), das mit Ihrer Facebook-Seite verknüpft ist. In der Instagram-App: Einstellungen → Kontotyp und Tools → Zu professionellem Konto wechseln. Dann auf Facebook: Ihre Seite → Einstellungen → Verknüpfte Konten → Instagram → Verbinden. Danach in AdPilot erneut „Mit Facebook verbinden“ klicken.',
      'help.fix.title': 'Wenn etwas schiefgeht',
      'help.fix.denied': '„Facebook-Verbindung wurde abgebrochen“: das Fenster wurde geschlossen oder die Anfrage abgelehnt. Beginnen Sie erneut in den Einstellungen.',
      'help.fix.badstate': '„Die Facebook-Anmeldung ist abgelaufen“: der Anmeldelink gilt nur wenige Minuten. Klicken Sie erneut auf „Mit Facebook verbinden“.',
      'help.fix.error': '„Facebook-Verbindung fehlgeschlagen“: Facebook hat den Austausch abgelehnt. Meist ist die Facebook-App der Plattform für Ihre Seite noch nicht freigegeben oder die Seite ist nicht vollständig eingerichtet. Informieren Sie die Person, die AdPilot für Sie betreibt.',
      'help.fix.notReady': '„Die Facebook-Anmeldung mit einem Klick ist noch nicht aktiv“: der Betreiber hat die Meta-App noch nicht eingerichtet. Bis dahin kann unter „Erweitert“ ein Seiten-Token eingefügt werden.',
      'help.fix.noPage': 'Keine Seite in der Facebook-Liste: Ihr Profil braucht volle Kontrolle oder Inhaltszugriff auf die Seite (Seite → Einstellungen → Seitenzugriff).',
      'help.net.title': 'Weitere Netzwerke',
      'help.net.body': 'LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, Reddit und Snapchat finden Sie unter Einstellungen → Soziale Netzwerke. Jedes öffnet seine eigene Anmeldung; danach wählen Sie die Seite, die Pinnwand, den Kanal oder den Standort zum Veröffentlichen. Nur der Kontoinhaber kann Netzwerke verbinden.',
      'help.op.title': 'Betreiber-Anleitung',
      'help.op.badge': 'Nur für den Plattform-Administrator',
      'help.op.keys.title': 'Wo jeder Schlüssel liegt',
      'help.op.keys.body': 'Schlüssel und Geheimnisse werden nur in Cloudflare gesetzt: Workers & Pages → der Worker adpilot → Settings → Variables and Secrets → Add, Typ „Secret“. Convex hält genau eine Variable, ADPILOT_BACKEND_KEY, mit demselben Wert wie das gleichnamige Cloudflare-Secret (Convex → Settings → Environment Variables). In der Admin-Konsole wird nie etwas eingetippt. Nach dem Anlegen oder Ändern eines Secrets auf Deploy klicken: der Container startet damit neu.',
      'help.op.keys.list': 'Anbieter-Schlüssel: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY (Text und Bilder), WAVESPEED_API_KEY (hauseigenes Video und Presenter), FAL_KEY (Video-Reserve; die einzige Engine, für die Kunden einen eigenen Schlüssel mitbringen dürfen), ELEVENLABS_API_KEY (Sprecherstimme). Plattform: ADPILOT_AUTH_SECRET, ADPILOT_ENCRYPTION_KEY, ADPILOT_CRON_SECRET, ADPILOT_SETUP_TOKEN, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RESEND_API_KEY. Einfache Textvariable: ADPILOT_PUBLIC_ORIGIN = https://Ihr Host.',
      'help.op.meta.title': '„Mit Facebook verbinden“ einschalten',
      'help.op.meta.s1': 'Erstellen Sie eine Meta-App auf developers.facebook.com (My Apps → Create app → Typ „Business“). Fügen Sie das Produkt „Facebook Login for Business“ hinzu.',
      'help.op.meta.s2': 'Facebook Login for Business → Settings → „Valid OAuth Redirect URIs“: https://Ihr Host/connect/meta/callback und https://Ihr Host/connections/facebook/callback eintragen. Unter App settings → Basic den Host bei „App domains“ eintragen und die Datenschutz-URL ausfüllen.',
      'help.op.meta.s3': 'App ID und App secret in die Cloudflare-Secrets META_APP_ID und META_APP_SECRET kopieren und ADPILOT_PUBLIC_ORIGIN auf https://Ihr Host setzen. Deploy.',
      'help.op.meta.s4': 'App Review: pages_show_list, pages_manage_posts, pages_read_engagement, business_management, instagram_basic und instagram_content_publish beantragen, dann die App auf Live stellen. Bis die Prüfung bestanden ist, können nur Personen mit einer Rolle in der App (App roles → Testers) verbinden.',
      'help.op.adlib.title': 'Wettbewerber-Radar: das Meta-Ad-Library-Token',
      'help.op.adlib.body': 'Das Radar liest Wettbewerber-Anzeigen über die Ad Library API mit einem Plattform-Token. Es ist das Token des Betreibers, nie das eines Kunden; Workspace-Inhaber sehen nur den Hinweis „Meta Ad Library ist nicht verbunden“, bis es gesetzt ist.',
      'help.op.adlib.s1': 'Bestätigen Sie Ihre Identität unter facebook.com/ID (die Bestätigung, die Meta für Anzeigen zu gesellschaftlichen Themen, Wahlen oder Politik verlangt). Das kann einige Tage dauern.',
      'help.op.adlib.s2': 'Öffnen Sie mit demselben Facebook-Konto developers.facebook.com/tools/explorer, wählen Sie Ihre Meta-App und „User Token“ und klicken Sie auf „Generate Access Token“ (keine zusätzlichen Berechtigungen nötig).',
      'help.op.adlib.s3': 'Verlängern Sie es zu einem langlebigen Token: Tools → Access Token Debugger → „Extend Access Token“ (etwa 60 Tage). Vor Ablauf wiederholen.',
      'help.op.adlib.s4': 'Speichern Sie es als Cloudflare-Secret ADPILOT_META_AD_LIBRARY_TOKEN und klicken Sie auf Deploy. Der Hinweis verschwindet mit dem nächsten Scan.',
      'help.op.mfa': 'In Produktion öffnet sich die Admin-Konsole nur nach einer Zwei-Faktor-Anmeldung: Einstellungen → Sicherheit → Zwei-Faktor-Authentifizierung einrichten, dann ab- und wieder anmelden.',
      'help.op.convex': 'Convex: nur ADPILOT_BACKEND_KEY. Denselben Wert in Convex (Settings → Environment Variables) und in Cloudflare (als Secret) setzen, dann Deploy. Solange beide nicht übereinstimmen, antwortet jeder Store-Aufruf mit „server misconfigured“.',
      'help.step': 'Schritt'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });
  var T = function (k, v) { return AP.t(k, v); };

  function h(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') n.textContent = attrs[k];
      else if (k === 'cls') n.className = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return n;
  }
  function locale() {
    try { return String((AP.i18n && AP.i18n.locale && AP.i18n.locale()) || 'en').slice(0, 2).toLowerCase(); } catch (e) { return 'en'; }
  }
  // Pictures that carry customer-facing text exist once per language under
  // /static/help/<lang>/<name>; every other picture (and English) is /static/help/<name>.
  var PIC_LOCALIZED = { 'fb-1-settings.png': 1, 'fb-2-login.svg': 1, 'fb-3-choose.svg': 1, 'fb-4-connected.svg': 1, 'ig-link.svg': 1 };
  var PIC_LANGS = { ro: 1, el: 1, fr: 1, de: 1 };
  function pic(name, alt) {
    var l = locale();
    var local = PIC_LANGS[l] === 1 && PIC_LOCALIZED[name] === 1;
    // versioned URL (?v=<content hash>): a replaced screenshot is never served from a stale cache
    var ver = typeof AP.assetHref === 'function' ? AP.assetHref : function (p) { return p; };
    var src = AP.safeUrl(ver('/static/help/' + (local ? l + '/' : '') + name), 'img');
    var base = AP.safeUrl(ver('/static/help/' + name), 'img');
    if (!src) return null;
    var img = h('img', { alt: alt || '', loading: 'lazy', width: '800', height: '500' });
    if (local && base) img.onerror = function () { img.onerror = null; img.src = base; };   // not localized yet
    img.src = src;
    return h('figure', { cls: 'hp-fig' }, [img]);
  }
  function step(n, key, picture) {
    return h('div', { cls: 'hp-step' }, [
      h('div', { cls: 'hp-n', text: String(n) }),
      h('div', { cls: 'hp-body' }, [
        h('div', { cls: 'hp-k', text: T('help.step') + ' ' + n }),
        h('p', { text: T(key) }),
        picture ? pic(picture, T(key)) : null
      ])
    ]);
  }
  function para(key, cls) { return h('p', { cls: cls || '', text: T(key) }); }

  var css = h('style', { text:
    '.hc{max-width:1100px}.hc h1{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.01em;margin-bottom:4px}' +
    '.hp-sub{font-size:13px;color:var(--ink);margin-bottom:12px}' +
    '.hc-search{display:block;width:100%;max-width:420px;margin-bottom:14px}' +
    '.hc-layout{display:grid;grid-template-columns:250px minmax(0,1fr);gap:18px;align-items:start}' +
    '.hc-side{position:sticky;top:8px;max-height:calc(100vh - 32px);overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 10px;-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
    '.hc-jump{display:none;width:100%;margin-bottom:12px}' +
    '.hc-gh{font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:10px 6px 4px}' +
    '.hc-toc ul{list-style:none;margin:0;padding:0}.hc-toc li a{display:block;padding:6px 8px;border-radius:8px;font-size:13px;color:var(--ink);text-decoration:none;line-height:1.35}' +
    '.hc-toc li a:hover{background:var(--accent-soft)}.hc-toc li a[aria-current=page]{background:var(--accent-soft);color:var(--accent2);font-weight:700}' +
    '.hc-toc li a:focus-visible{outline:2px solid var(--accent);outline-offset:1px}' +
    '.hc-none{font-size:13px;color:var(--muted);margin:8px 6px}' +
    '.hc-main{min-width:0}.hp-card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin-bottom:16px;-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
    '.hp-card:focus{outline:none}.hp-card:focus-visible{outline:2px solid var(--accent)}' +
    '.hp-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:6px}' +
    '.hp-kick{font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--accent2);font-weight:700;margin:0 0 2px}' +
    '.hp-card h2{font-family:var(--fd);font-size:19px;font-weight:700;margin:0}.hp-card h3{font-family:var(--fd);font-size:14.5px;font-weight:700;margin:14px 0 4px}' +
    '.hp-card p{font-size:13.5px;line-height:1.55;color:var(--ink);margin:4px 0}.hp-card p.hp-mute{color:var(--muted)}.hp-card p.hp-intro{font-size:14.5px}' +
    '.hp-card p.hp-note{border-left:3px solid var(--accent);padding-left:10px;color:var(--muted)}' +
    '.hp-ext{font-size:12.5px;font-family:var(--fm);color:var(--accent2);text-decoration:none;white-space:nowrap}.hp-ext:hover{text-decoration:underline}' +
    '.hp-card b.kb-ui{font-weight:700;color:var(--accent2);background:var(--accent-soft);border-radius:5px;padding:0 4px;white-space:nowrap}' +
    '.hp-steps{counter-reset:s;list-style:none;margin:8px 0;padding:0}.hp-steps li{counter-increment:s;position:relative;padding:10px 0 10px 44px;border-top:1px dashed var(--line);font-size:13.5px;line-height:1.55;color:var(--ink)}' +
    '.hp-steps li::before{content:counter(s);position:absolute;left:0;top:9px;width:30px;height:30px;border-radius:9px;background:var(--side);color:#fff;font-family:var(--fm);font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center}' +
    '.hp-list{margin:6px 0;padding-left:18px;font-size:13.5px;line-height:1.5}.hp-list li{margin:3px 0}' +
    '.hp-tw{overflow-x:auto;border:1px solid var(--line);border-radius:10px;margin:10px 0;-webkit-overflow-scrolling:touch}.hp-tw:focus-visible{outline:2px solid var(--accent)}' +
    '.hp-table{border-collapse:collapse;width:100%;font-size:13px}.hp-table th,.hp-table td{text-align:left;padding:8px 10px;border-top:1px solid var(--line);vertical-align:top;line-height:1.45}' +
    '.hp-table thead th{font-family:var(--fm);font-size:10.5px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);border-top:0}.hp-table tbody th{font-weight:700;color:var(--ink)}' +
    '.hp-sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}' +
    '.hp-badge{font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;font-weight:700;color:var(--accent2);background:var(--accent-soft);border-radius:999px;padding:4px 9px}' +
    '.hp-step{display:grid;grid-template-columns:36px minmax(0,1fr);gap:0 12px;padding:12px 0;border-top:1px dashed var(--line)}' +
    '.hp-n{width:32px;height:32px;border-radius:9px;background:var(--side);color:#fff;font-family:var(--fm);font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center}' +
    '.hp-k{font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin-top:2px}' +
    '.hp-fig{margin:10px 0 0;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--bg);max-width:640px}' +
    '.hp-fig img{display:block;width:100%;height:auto}' +
    '.hp-fix{margin:6px 0 0;padding:0;list-style:none}.hp-fix li{padding:8px 0;border-top:1px dashed var(--line);font-size:13.5px;line-height:1.5}' +
    '.hp-code{font-family:var(--fm);font-size:12.5px;background:var(--bg);border:1px solid var(--line);border-radius:9px;padding:8px 10px;word-break:break-all;margin:6px 0}' +
    '.hp-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}' +
    '@media (max-width:760px){.hc-layout{grid-template-columns:minmax(0,1fr)}.hc-side{position:static;max-height:none;padding:10px}.hc-side .hc-toc{display:none}.hc-jump{display:block}' +
    '.hp-card{padding:14px}.hp-steps li{padding-left:36px}.hp-steps li::before{width:26px;height:26px;font-size:12px}.hp-step{grid-template-columns:28px minmax(0,1fr)}.hp-n{width:26px;height:26px;font-size:12px}' +
    '.hp-head{flex-direction:column;align-items:flex-start}}'
  });
  document.head.appendChild(css);

  async function me() { try { return await AP.api('/auth/me', { quiet: true }); } catch (e) { return null; } }

  // ------------------------------------------------------------------ deep links
  // #help/<id> (also #ext-help/<id>) opens an article. The studio only routes whole
  // views by hash, so a deep link is remembered here and the hash is turned into the
  // view's own (#ext-help); the article opens when the view renders.
  var HASH = /^#(?:ext-)?help\/([a-z0-9_-]+)$/;
  var state = { data: null, lang: '', articles: [], byId: {}, current: '', pending: '', host: null, query: '', panel: null, toc: null, jump: null, cards: {} };
  function hashArticle() {
    try { var m = HASH.exec(String((window.location && window.location.hash) || '')); return m ? m[1] : ''; } catch (e) { return ''; }
  }
  function setHash(hash) { try { window.location.hash = hash; } catch (e) { /* no navigation here */ } }
  function replaceHash(hash) {
    try { if (window.history && window.history.replaceState && window.location.hash !== hash) window.history.replaceState(null, '', hash); } catch (e) { /* no history here */ }
  }
  state.pending = hashArticle();
  if (state.pending) setHash('#ext-help');
  if (typeof window.addEventListener === 'function') {
    window.addEventListener('hashchange', function () {
      var id = hashArticle();
      if (!id) return;
      if (state.host && !state.host.classList.contains('hide') && state.panel && state.byId[id]) open(id, true);
      else { state.pending = id; setHash('#ext-help'); }
    });
  }

  // ------------------------------------------------------------------ runs -> DOM
  function runNodes(runs) {
    return (runs || []).map(function (r) {
      if (r && typeof r.ui === 'string') return h('b', { cls: 'kb-ui', text: r.ui });
      if (r && typeof r.a === 'string') {
        var href = AP.safeUrl(String(r.href || ''));
        return href ? h('a', { href: href, text: r.a }) : document.createTextNode(r.a);
      }
      return document.createTextNode(r && r.t != null ? String(r.t) : '');
    });
  }
  function runsText(runs) {
    return (runs || []).map(function (r) { return r ? String(r.t != null ? r.t : (r.ui != null ? r.ui : (r.a != null ? r.a : ''))) : ''; }).join('');
  }
  function block(b) {
    if (!b || typeof b !== 'object') return null;
    if (b.type === 'p') return h('p', { cls: b.cls === 'intro' ? 'hp-intro' : (b.cls === 'note' ? 'hp-note' : (b.cls === 'small' ? 'hp-mute' : '')) }, runNodes(b.runs));
    if (b.type === 'h3') return h('h3', { text: String(b.text || '') });
    if (b.type === 'steps') return h('ol', { cls: 'hp-steps', 'aria-label': String(b.label || '') }, (b.items || []).map(function (it) { return h('li', {}, runNodes(it)); }));
    if (b.type === 'list') return h(b.ordered ? 'ol' : 'ul', { cls: 'hp-list' }, (b.items || []).map(function (it) { return h('li', {}, runNodes(it)); }));
    if (b.type === 'table') {
      var head = b.head || [], rows = b.rows || [];
      var thead = head.length ? h('thead', {}, [h('tr', {}, head.map(function (c) { return h('th', { scope: 'col' }, runNodes(c)); }))]) : null;
      var tbody = h('tbody', {}, rows.map(function (r) {
        return h('tr', {}, (r || []).map(function (c, i) { return h(i === 0 && head.length ? 'th' : 'td', i === 0 && head.length ? { scope: 'row' } : {}, runNodes(c)); }));
      }));
      var cap = String(b.caption || '');
      return h('div', { cls: 'hp-tw', tabindex: '0', role: 'region', 'aria-label': cap }, [
        h('table', { cls: 'hp-table' }, [cap ? h('caption', { cls: 'hp-sr', text: cap }) : null, thead, tbody])]);
    }
    return null;
  }
  function blocksText(blocks) {
    var out = [];
    (blocks || []).forEach(function (b) {
      if (!b) return;
      if (b.runs) out.push(runsText(b.runs));
      if (b.text) out.push(String(b.text));
      (b.items || []).forEach(function (it) { out.push(runsText(it)); });
      (b.head || []).forEach(function (c) { out.push(runsText(c)); });
      (b.rows || []).forEach(function (r) { (r || []).forEach(function (c) { out.push(runsText(c)); }); });
    });
    return out.join(' ');
  }

  // ------------------------------------------------------------------ built-in guides
  var FB_KEYS = ['help.fb.title', 'help.fb.intro', 'help.fb.s1', 'help.fb.s2', 'help.fb.s3', 'help.fb.s4', 'help.fb.s5', 'help.ig.title', 'help.ig.body',
    'help.fix.title', 'help.fix.denied', 'help.fix.badstate', 'help.fix.error', 'help.fix.notReady', 'help.fix.noPage', 'help.net.title', 'help.net.body'];
  var OP_KEYS = ['help.op.title', 'help.op.keys.title', 'help.op.keys.body', 'help.op.keys.list', 'help.op.convex', 'help.op.meta.title', 'help.op.meta.s1',
    'help.op.meta.s2', 'help.op.meta.s3', 'help.op.meta.s4', 'help.op.adlib.title', 'help.op.adlib.body', 'help.op.adlib.s1', 'help.op.adlib.s2',
    'help.op.adlib.s3', 'help.op.adlib.s4', 'help.op.mfa'];
  function fbBody() {
    var go = h('a', { cls: 'btn pri', href: '#settings', text: T('help.fb.go') });
    return [
      para('help.fb.intro', 'hp-intro'),
      step(1, 'help.fb.s1', 'fb-1-settings.png'),
      step(2, 'help.fb.s2', 'fb-2-login.svg'),
      step(3, 'help.fb.s3', 'fb-3-choose.svg'),
      step(4, 'help.fb.s4', 'fb-4-connected.svg'),
      step(5, 'help.fb.s5', null),
      h('div', { cls: 'hp-row' }, [go]),
      h('h3', { text: T('help.ig.title') }), para('help.ig.body'), pic('ig-link.svg', T('help.ig.title')),
      h('h3', { text: T('help.fix.title') }),
      h('ul', { cls: 'hp-fix' }, ['help.fix.denied', 'help.fix.badstate', 'help.fix.error', 'help.fix.notReady', 'help.fix.noPage']
        .map(function (k) { return h('li', { text: T(k) }); })),
      h('h3', { text: T('help.net.title') }), para('help.net.body')
    ];
  }
  function opBody() {
    return [
      h('h3', { text: T('help.op.keys.title') }),
      para('help.op.keys.body'),
      pic('op-cloudflare.svg', T('help.op.keys.title')),
      h('div', { cls: 'hp-code', text: T('help.op.keys.list') }),
      para('help.op.convex'),
      pic('op-convex.svg', 'Convex'),
      h('h3', { text: T('help.op.meta.title') }),
      step(1, 'help.op.meta.s1', null),
      step(2, 'help.op.meta.s2', 'op-meta-app.svg'),
      step(3, 'help.op.meta.s3', null),
      step(4, 'help.op.meta.s4', null),
      h('h3', { text: T('help.op.adlib.title') }),
      para('help.op.adlib.body', 'hp-mute'),
      step(1, 'help.op.adlib.s1', null),
      step(2, 'help.op.adlib.s2', 'op-adlib.svg'),
      step(3, 'help.op.adlib.s3', null),
      step(4, 'help.op.adlib.s4', null),
      h('h3', { text: 'Admin console' }),
      para('help.op.mfa')
    ];
  }
  function localArticle(id, groupId, groupTitle, titleKey, keys, body, url, badge) {
    return { id: id, group: groupId, groupTitle: groupTitle, title: T(titleKey), url: url, local: body, badge: badge || '',
      text: keys.map(function (k) { return T(k); }).join(' ') };
  }

  // ------------------------------------------------------------------ index
  function buildIndex(data, admin) {
    var lang = locale();
    var pub = (data && data.public) || ('/help?lang=' + lang);
    var groups = [];
    var titles = {};
    ((data && data.groups) || []).forEach(function (g) { titles[g.id] = g.title; groups.push({ id: g.id, title: g.title, items: [] }); });
    var fb = localArticle('fb', 'publish', titles.publish || T('help.fbGroup'), 'help.fb.title', FB_KEYS, fbBody, pub + '#connect');
    var list = [];
    ((data && data.articles) || []).forEach(function (a) {
      if (!a || typeof a.id !== 'string' || !/^[a-z0-9_-]+$/.test(a.id)) return;
      list.push({ id: a.id, group: a.group, groupTitle: titles[a.group] || '', title: String(a.title || a.id), summary: String(a.summary || ''),
        url: String(a.url || pub), blocks: Array.isArray(a.blocks) ? a.blocks : [],
        text: String(a.title || '') + ' ' + String(a.summary || '') + ' ' + blocksText(a.blocks) });
    });
    var pubGroup = groups.filter(function (g) { return g.id === 'publish'; })[0];
    if (!pubGroup) { pubGroup = { id: 'publish', title: T('help.fbGroup'), items: [] }; groups.push(pubGroup); }
    groups.forEach(function (g) {
      if (g.id === 'publish') g.items.push(fb);
      list.forEach(function (a) { if (a.group === g.id) g.items.push(a); });
    });
    if (admin) groups.push({ id: 'operator', title: T('help.op.title'), items: [
      localArticle('operator', 'operator', T('help.op.title'), 'help.op.title', OP_KEYS, opBody, pub + '#connect', T('help.op.badge'))] });
    state.groups = groups.filter(function (g) { return g.items.length; });
    state.articles = []; state.byId = {};
    state.groups.forEach(function (g) { g.items.forEach(function (a) { state.articles.push(a); state.byId[a.id] = a; }); });
  }
  function matches(a, q) { return !q || (a.text || '').toLowerCase().indexOf(q) >= 0 || (a.title || '').toLowerCase().indexOf(q) >= 0; }

  // ------------------------------------------------------------------ TOC + select
  function renderToc() {
    var toc = state.toc, jump = state.jump;
    toc.textContent = ''; jump.textContent = '';
    var q = state.query, any = false;
    state.groups.forEach(function (g) {
      var items = g.items.filter(function (a) { return matches(a, q); });
      if (!items.length) return;
      any = true;
      var ul = h('ul', {});
      var og = h('optgroup', { label: g.title });
      items.forEach(function (a) {
        var link = h('a', { href: '#help/' + a.id, text: a.title });
        if (a.id === state.current) link.setAttribute('aria-current', 'page');
        link.addEventListener('click', function (ev) { ev.preventDefault(); open(a.id, true); });
        ul.appendChild(h('li', {}, [link]));
        var opt = h('option', { value: a.id, text: a.title });
        if (a.id === state.current) opt.setAttribute('selected', 'selected');
        og.appendChild(opt);
      });
      toc.appendChild(h('div', { cls: 'hc-group' }, [h('p', { cls: 'hc-gh', text: g.title }), ul]));
      jump.appendChild(og);
    });
    if (!any) toc.appendChild(h('p', { cls: 'hc-none', text: T('help.noResults') }));
    jump.value = state.current;
  }

  // ------------------------------------------------------------------ article
  function headOf(a) {
    var ext = AP.safeUrl(a.url);
    return h('div', { cls: 'hp-head' }, [
      h('div', {}, [h('p', { cls: 'hp-kick', text: a.groupTitle || '' }), h('h2', { text: a.title })]),
      h('div', { cls: 'hp-row', style: 'margin-top:0' }, [
        a.badge ? h('span', { cls: 'hp-badge', text: a.badge }) : null,
        ext ? h('a', { cls: 'hp-ext', href: ext, target: '_blank', rel: 'noopener noreferrer', text: T('help.openPublic') + ' ↗' }) : null])]);
  }
  function mount(a) {
    var card = state.cards[a.id] = h('section', { cls: 'hp-card hp-art hide', tabindex: '-1' }, [headOf(a)]);
    a.local().forEach(function (n) { if (n) card.appendChild(n); });
    state.panel.parentNode.appendChild(card);
    return card;
  }
  function open(id, byUser) {
    var a = state.byId[id] || state.articles[0];
    if (!a) return;
    state.current = a.id;
    replaceHash('#help/' + a.id);
    var panel = state.panel;
    var card = panel;
    if (typeof a.local === 'function') {
      // built-in guides are mounted once (pictures and all) and shown by toggling .hide
      card = state.cards[a.id] || mount(a);
      panel.classList.add('hide');
    } else {
      panel.textContent = '';
      panel.appendChild(headOf(a));
      a.blocks.forEach(function (b) { var n = block(b); if (n) panel.appendChild(n); });
      panel.classList.remove('hide');
    }
    Object.keys(state.cards).forEach(function (k) { if (state.cards[k] !== card) state.cards[k].classList.add('hide'); });
    card.classList.remove('hide');
    renderToc();
    if (byUser && typeof card.focus === 'function') card.focus();
  }

  // ------------------------------------------------------------------ view
  async function load() {
    var lang = locale();
    if (state.data && state.lang === lang) return state.data;
    var data = await AP.api('/help/api/articles?lang=' + encodeURIComponent(lang), { quiet: true });
    state.data = data; state.lang = lang;
    return data;
  }
  async function render(el) {
    state.host = el;
    el.textContent = '';
    var u = await me();
    var admin = !!(u && u.platformAdmin);
    var search = h('input', { cls: 'inp hc-search', type: 'search', placeholder: T('help.searchPh'), 'aria-label': T('help.search'), autocomplete: 'off' });
    var toc = h('nav', { cls: 'hc-toc', 'aria-label': T('help.contents') });
    var jump = h('select', { cls: 'inp hc-jump', 'aria-label': T('help.jump') });
    var panel = h('section', { cls: 'hp-card hp-art', tabindex: '-1', 'aria-live': 'polite' });
    var fail = h('div', { cls: 'hp-card hc-fail hide' });
    state.toc = toc; state.jump = jump; state.panel = panel; state.query = ''; state.cards = {};
    search.value = '';
    search.addEventListener('input', function () { state.query = String(search.value || '').trim().toLowerCase(); renderToc(); });
    jump.addEventListener('change', function () { if (jump.value) open(jump.value, true); });
    var wrap = h('div', { cls: 'hc' }, [
      h('h1', { text: T('help.title') }), h('p', { cls: 'hp-sub', text: T('help.sub') }), search,
      h('div', { cls: 'hc-layout' }, [h('aside', { cls: 'hc-side' }, [jump, toc]), h('div', { cls: 'hc-main' }, [fail, panel])])]);
    el.appendChild(wrap);
    panel.appendChild(h('p', { cls: 'hp-mute', text: T('help.loading') }));
    var data = null, failed = false;
    try { data = await load(); } catch (e) { failed = true; }
    buildIndex(data, admin);
    if (failed) {
      var retry = h('button', { cls: 'btn', type: 'button', text: T('help.retry') });
      retry.addEventListener('click', function () { state.data = null; render(el); });
      fail.appendChild(h('p', { cls: 'hp-mute', text: T('help.loadFail') }));
      fail.appendChild(h('div', { cls: 'hp-row' }, [retry]));
      fail.classList.remove('hide');
    }
    state.articles.forEach(function (a) { if (typeof a.local === 'function' && !state.cards[a.id]) mount(a); });
    var want = state.pending || hashArticle() || state.current;
    state.pending = '';
    open(state.byId[want] ? want : (state.articles[0] ? state.articles[0].id : ''), false);
  }

  AP.registerView({ id: 'help', label: 'help.nav', icon: 'help', order: 95, render: render });
})(window.AdPilot);
