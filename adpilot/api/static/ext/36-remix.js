// Ad remix: a new ad from one the account already has — a static remix of an own picture,
// a clone of a reference video the customer confirms the rights to, and a restyle of an own
// clip (POST /remix/static|clone|restyle, run as jobs). Uses only the window.AdPilot API;
// every node is built with textContent / properties — no innerHTML.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'rx.brand.h': 'The brand the remix is for. Its kit replaces the original’s look: colours, fonts, logo and voice.',
      'rx.refs.h': 'The reference ad or picture to learn from: structure, pacing and layout are kept, the content becomes yours. Use only material you own or have the right to use.',
      'rx.prompt.h': 'What should change: your product, your claim, your setting. Example: “Same layout, our espresso machine on the counter, headline about the 48-hour delivery.”',
      'rx.script.h': 'The new voice-over or on-screen text, if the original had one. Keep the rhythm of the original: same number of lines, similar length.',
      'rx.seconds.h': 'The length of the output clip in seconds. Keep the original length to preserve its pacing.',
      'rx.aspect.h': 'The frame of the result. Match the network you will publish on; 9:16 for Reels and TikTok, 1:1 for feeds.',
      'rx.prompt.ex.1.t': 'Swap the product',
      'rx.prompt.ex.1.b': 'Same layout and pacing, our [product] instead of theirs, headline about [benefit], our colours and logo.',
      'rx.prompt.ex.2.t': 'New angle',
      'rx.prompt.ex.2.b': 'Keep the structure, change the story to [audience] and their problem [problem]; end on [offer].',
      'rx.prompt.ex.3.t': 'Local version',
      'rx.prompt.ex.3.b': 'Same ad for the [country] market: local setting, local prices, our button text.',
      'rx.script.ex.1.t': 'Mirror the original',
      'rx.script.ex.1.b': '[Line 1: the hook, same length as the original]\n[Line 2: the benefit]\n[Line 3: the offer and the button]',
      'rx.script.ex.2.t': 'Shorter',
      'rx.script.ex.2.b': '[One sentence: what it is]\n[One sentence: why now]',
      'rx.script.ex.3.t': 'Testimonial',
      'rx.script.ex.3.b': '“I tried [product] because [reason]. [Result] in [time]. Now I [habit].” [Name], [city]',
'rx.nav': 'Remix', 'rx.title': 'Ad remix',
      'rx.sub': 'Make a new ad from one you already have: restyle a picture, clone the format of a reference video with your product, or give your own clip a new look.',
      'rx.tab.static': 'Remix a picture', 'rx.tab.clone': 'Clone a video ad', 'rx.tab.restyle': 'Restyle my clip',
      'rx.mode.static': 'picture remix', 'rx.mode.clone': 'video clone', 'rx.mode.restyle': 'restyle',
      'rx.brand': 'Brand', 'rx.source.image': 'Your picture', 'rx.source.video': 'Reference video', 'rx.source.own': 'Your clip',
      'rx.pick.image': 'Choose a picture (PNG, JPEG or WebP, up to 10 MB)', 'rx.pick.video': 'Choose an MP4 video (up to {mb} MB)',
      'rx.replace': 'Choose another file', 'rx.file': '{name} · {mb} MB', 'rx.fileSecs': '{name} · {mb} MB · {s} s',
      'rx.refs': 'Product pictures (optional)', 'rx.refs.hint': 'Up to {n} of your own pictures the engine should keep true — your product, logo or packaging.',
      'rx.refs.pick': 'Add pictures', 'rx.refs.n': '{n} pictures added',
      'rx.prompt': 'What should change', 'rx.prompt.ph.static': 'e.g. same layout, but the drink is our new mango flavour on a sunny terrace',
      'rx.prompt.ph.clone': 'e.g. same pacing and shots, but for our oat milk; a kitchen at breakfast, warm light',
      'rx.prompt.ph.restyle': 'e.g. a hand-drawn watercolour look, keep the product and the text readable',
      'rx.script': 'Script (optional)', 'rx.script.ph': 'What the new ad says, line by line. Leave empty to let the engine write it from your prompt.',
      'rx.seconds': 'Length', 'rx.seconds.clip': 'As long as the clip', 'rx.secondsN': '{n} s',
      'rx.hd': 'HD (1080p)', 'rx.aspect': 'Format', 'rx.keepAudio': 'Keep the original sound',
      'rx.rights.clone': 'I confirm that this reference video is my own ad or that I hold the rights to use it, and that the result will carry an AI disclosure when published.',
      'rx.rights.restyle': 'I confirm that this clip is mine or that I hold the rights to use and change it.',
      'rx.cost.static': 'This remix reserves {n} credits.', 'rx.cost.video': 'This remix reserves {n} credits ({b} × {w} per started {s} s block).',
      'rx.make.static': 'Remix the picture', 'rx.make.clone': 'Clone the ad', 'rx.make.restyle': 'Restyle the clip',
      'rx.uploading': 'Uploading…', 'rx.making': 'Starting…', 'rx.queued': 'Queued — the engine starts shortly.', 'rx.working': 'Working…',
      'rx.need.image': 'Choose a picture first.', 'rx.need.video': 'Choose a video first.', 'rx.need.prompt': 'Describe what should change.',
      'rx.need.rights': 'Please confirm the rights to the video first.',
      'rx.badImage': 'That file is not a PNG, JPEG or WebP picture.', 'rx.badVideo': 'That file is not an MP4 video.',
      'rx.tooBigImage': 'The picture is larger than 10 MB.', 'rx.tooBigVideo': 'The video is larger than {mb} MB.',
      'rx.notInPlan': 'This remix is not included in your plan. Upgrade under Billing to use it.',
      'rx.unavailable': 'This remix is not available right now.',
      'rx.blocked': 'The Compliance shield blocked this text. Change the wording and try again:',
      'rx.results': 'Result', 'rx.download': 'Download', 'rx.open': 'Open', 'rx.recent': 'Recent remixes',
      'rx.empty': 'No remixes yet. Results appear here and in your gallery or videos.', 'rx.hide': 'Hide',
      'rx.st.queued': 'queued', 'rx.st.running': 'working', 'rx.st.ready': 'ready', 'rx.st.failed': 'failed',
      'rx.credits': '{n} credits', 'rx.ai': 'AI-generated · marked in the file',
      'rx.note.clone': 'Use only ads you own or hold a licence for. A clone is new AI footage: when you publish it, disclose that it is AI-generated.',
      'rx.failed': 'The remix failed: {e}'
    },
    ro: {
      'rx.brand.h': 'Brandul pentru care e remixul. Kitul lui înlocuiește aspectul originalului: culori, fonturi, logo și voce.',
      'rx.refs.h': 'Reclama sau imaginea de referință din care se învață: structura, ritmul și așezarea se păstrează, conținutul devine al tău. Folosește doar materiale pe care le deții sau ai dreptul să le folosești.',
      'rx.prompt.h': 'Ce trebuie să se schimbe: produsul tău, afirmația ta, decorul tău. Exemplu: „Aceeași așezare, espressorul nostru pe blat, titlu despre livrarea în 48 de ore.”',
      'rx.script.h': 'Noul voice-over sau text de pe ecran, dacă originalul avea unul. Păstrează ritmul originalului: același număr de replici, lungime asemănătoare.',
      'rx.seconds.h': 'Lungimea clipului rezultat în secunde. Păstrează lungimea originalului ca să-i păstrezi ritmul.',
      'rx.aspect.h': 'Cadrul rezultatului. Potrivește-l cu rețeaua pe care publici; 9:16 pentru Reels și TikTok, 1:1 pentru feed.',
      'rx.prompt.ex.1.t': 'Schimbă produsul',
      'rx.prompt.ex.1.b': 'Aceeași așezare și același ritm, [produsul] nostru în locul lor, titlu despre [beneficiu], culorile și logoul nostru.',
      'rx.prompt.ex.2.t': 'Unghi nou',
      'rx.prompt.ex.2.b': 'Păstrează structura, schimbă povestea pentru [public] și problema lor [problema]; încheie cu [oferta].',
      'rx.prompt.ex.3.t': 'Versiune locală',
      'rx.prompt.ex.3.b': 'Aceeași reclamă pentru piața din [țară]: decor local, prețuri locale, textul nostru pe buton.',
      'rx.script.ex.1.t': 'Oglindește originalul',
      'rx.script.ex.1.b': '[Replica 1: cârligul, aceeași lungime ca originalul]\n[Replica 2: beneficiul]\n[Replica 3: oferta și butonul]',
      'rx.script.ex.2.t': 'Mai scurt',
      'rx.script.ex.2.b': '[O propoziție: ce este]\n[O propoziție: de ce acum]',
      'rx.script.ex.3.t': 'Testimonial',
      'rx.script.ex.3.b': '„Am încercat [produs] pentru că [motiv]. [Rezultat] în [timp]. Acum [obicei].” [Nume], [oraș]',
'rx.nav': 'Remix', 'rx.title': 'Remix de reclame',
      'rx.sub': 'Creează o reclamă nouă din una pe care o ai deja: restilizează o imagine, clonează formatul unui videoclip de referință cu produsul tău sau dă clipului tău un aspect nou.',
      'rx.tab.static': 'Remix de imagine', 'rx.tab.clone': 'Clonează o reclamă video', 'rx.tab.restyle': 'Restilizează clipul meu',
      'rx.mode.static': 'remix de imagine', 'rx.mode.clone': 'clonă video', 'rx.mode.restyle': 'restilizare',
      'rx.brand': 'Brand', 'rx.source.image': 'Imaginea ta', 'rx.source.video': 'Videoclip de referință', 'rx.source.own': 'Clipul tău',
      'rx.pick.image': 'Alege o imagine (PNG, JPEG sau WebP, până la 10 MB)', 'rx.pick.video': 'Alege un videoclip MP4 (până la {mb} MB)',
      'rx.replace': 'Alege alt fișier', 'rx.file': '{name} · {mb} MB', 'rx.fileSecs': '{name} · {mb} MB · {s} s',
      'rx.refs': 'Imagini de produs (opțional)', 'rx.refs.hint': 'Până la {n} imagini proprii pe care motorul trebuie să le păstreze fidel — produsul, logo-ul sau ambalajul.',
      'rx.refs.pick': 'Adaugă imagini', 'rx.refs.n': '{n} imagini adăugate',
      'rx.prompt': 'Ce trebuie să se schimbe', 'rx.prompt.ph.static': 'ex. același layout, dar băutura este noua aromă de mango, pe o terasă însorită',
      'rx.prompt.ph.clone': 'ex. același ritm și aceleași cadre, dar pentru laptele nostru de ovăz; o bucătărie la micul dejun, lumină caldă',
      'rx.prompt.ph.restyle': 'ex. un aspect de acuarelă desenată de mână, cu produsul și textul lizibile',
      'rx.script': 'Script (opțional)', 'rx.script.ph': 'Ce spune noua reclamă, replică cu replică. Lasă gol ca motorul să îl scrie din descrierea ta.',
      'rx.seconds': 'Durată', 'rx.seconds.clip': 'Cât clipul', 'rx.secondsN': '{n} s',
      'rx.hd': 'HD (1080p)', 'rx.aspect': 'Format', 'rx.keepAudio': 'Păstrează sunetul original',
      'rx.rights.clone': 'Confirm că acest videoclip de referință este propria mea reclamă sau că dețin drepturile de a-l folosi și că rezultatul va purta o mențiune AI la publicare.',
      'rx.rights.restyle': 'Confirm că acest clip este al meu sau că dețin drepturile de a-l folosi și modifica.',
      'rx.cost.static': 'Acest remix rezervă {n} credite.', 'rx.cost.video': 'Acest remix rezervă {n} credite ({b} × {w} per bloc început de {s} s).',
      'rx.make.static': 'Remixează imaginea', 'rx.make.clone': 'Clonează reclama', 'rx.make.restyle': 'Restilizează clipul',
      'rx.uploading': 'Se încarcă…', 'rx.making': 'Se pornește…', 'rx.queued': 'În coadă — motorul pornește în curând.', 'rx.working': 'Se lucrează…',
      'rx.need.image': 'Alege mai întâi o imagine.', 'rx.need.video': 'Alege mai întâi un videoclip.', 'rx.need.prompt': 'Descrie ce trebuie să se schimbe.',
      'rx.need.rights': 'Confirmă mai întâi drepturile asupra videoclipului.',
      'rx.badImage': 'Fișierul nu este o imagine PNG, JPEG sau WebP.', 'rx.badVideo': 'Fișierul nu este un videoclip MP4.',
      'rx.tooBigImage': 'Imaginea depășește 10 MB.', 'rx.tooBigVideo': 'Videoclipul depășește {mb} MB.',
      'rx.notInPlan': 'Acest remix nu este inclus în planul tău. Treci la un plan superior din Facturare pentru a-l folosi.',
      'rx.unavailable': 'Acest remix nu este disponibil momentan.',
      'rx.blocked': 'Scutul de conformitate a blocat acest text. Schimbă formularea și încearcă din nou:',
      'rx.results': 'Rezultat', 'rx.download': 'Descarcă', 'rx.open': 'Deschide', 'rx.recent': 'Remixuri recente',
      'rx.empty': 'Niciun remix încă. Rezultatele apar aici și în galerie sau la videoclipuri.', 'rx.hide': 'Ascunde',
      'rx.st.queued': 'în coadă', 'rx.st.running': 'în lucru', 'rx.st.ready': 'gata', 'rx.st.failed': 'eșuat',
      'rx.credits': '{n} credite', 'rx.ai': 'Generat cu AI · marcat în fișier',
      'rx.note.clone': 'Folosește doar reclame pe care le deții sau pentru care ai licență. O clonă este material AI nou: la publicare, menționează că este generat cu AI.',
      'rx.failed': 'Remixul a eșuat: {e}'
    },
    el: {
      'rx.brand.h': 'Η μάρκα για την οποία είναι το remix. Το κιτ της αντικαθιστά την εμφάνιση του πρωτοτύπου: χρώματα, γραμματοσειρές, λογότυπο και φωνή.',
      'rx.refs.h': 'Η διαφήμιση ή εικόνα αναφοράς από την οποία μαθαίνουμε: δομή, ρυθμός και διάταξη διατηρούνται, το περιεχόμενο γίνεται δικό σας. Χρησιμοποιήστε μόνο υλικό που σας ανήκει ή έχετε δικαίωμα να χρησιμοποιήσετε.',
      'rx.prompt.h': 'Τι πρέπει να αλλάξει: το προϊόν σας, ο ισχυρισμός σας, ο χώρος σας. Παράδειγμα: «Ίδια διάταξη, η μηχανή espresso μας στον πάγκο, τίτλος για την παράδοση σε 48 ώρες.»',
      'rx.script.h': 'Η νέα αφήγηση ή το κείμενο οθόνης, αν το πρωτότυπο είχε. Κρατήστε τον ρυθμό του πρωτοτύπου: ίδιος αριθμός γραμμών, παρόμοιο μήκος.',
      'rx.seconds.h': 'Η διάρκεια του κλιπ εξόδου σε δευτερόλεπτα. Κρατήστε τη διάρκεια του πρωτοτύπου για να διατηρήσετε τον ρυθμό του.',
      'rx.aspect.h': 'Το κάδρο του αποτελέσματος. Ταιριάξτε το με το δίκτυο όπου θα δημοσιεύσετε· 9:16 για Reels και TikTok, 1:1 για feed.',
      'rx.prompt.ex.1.t': 'Αλλαγή προϊόντος',
      'rx.prompt.ex.1.b': 'Ίδια διάταξη και ρυθμός, το δικό μας [προϊόν] αντί για το δικό τους, τίτλος για το [όφελος], τα χρώματα και το λογότυπό μας.',
      'rx.prompt.ex.2.t': 'Νέα οπτική',
      'rx.prompt.ex.2.b': 'Κρατήστε τη δομή, αλλάξτε την ιστορία για [κοινό] και το πρόβλημά τους [πρόβλημα]· κλείστε με [προσφορά].',
      'rx.prompt.ex.3.t': 'Τοπική εκδοχή',
      'rx.prompt.ex.3.b': 'Η ίδια διαφήμιση για την αγορά της [χώρα]: τοπικό σκηνικό, τοπικές τιμές, το δικό μας κείμενο στο κουμπί.',
      'rx.script.ex.1.t': 'Αντικατοπτρισμός του πρωτοτύπου',
      'rx.script.ex.1.b': '[Γραμμή 1: το άγκιστρο, ίδιο μήκος με το πρωτότυπο]\n[Γραμμή 2: το όφελος]\n[Γραμμή 3: η προσφορά και το κουμπί]',
      'rx.script.ex.2.t': 'Πιο σύντομο',
      'rx.script.ex.2.b': '[Μία πρόταση: τι είναι]\n[Μία πρόταση: γιατί τώρα]',
      'rx.script.ex.3.t': 'Μαρτυρία',
      'rx.script.ex.3.b': '«Δοκίμασα το [προϊόν] επειδή [λόγος]. [Αποτέλεσμα] σε [χρόνος]. Τώρα [συνήθεια].» [Όνομα], [πόλη]',
'rx.nav': 'Remix', 'rx.title': 'Remix διαφημίσεων',
      'rx.sub': 'Δημιουργήστε μια νέα διαφήμιση από μια που έχετε ήδη: αλλάξτε το στιλ μιας εικόνας, κλωνοποιήστε τη μορφή ενός βίντεο αναφοράς με το προϊόν σας ή δώστε στο δικό σας κλιπ νέα εμφάνιση.',
      'rx.tab.static': 'Remix εικόνας', 'rx.tab.clone': 'Κλωνοποίηση διαφήμισης βίντεο', 'rx.tab.restyle': 'Νέο στιλ στο κλιπ μου',
      'rx.mode.static': 'remix εικόνας', 'rx.mode.clone': 'κλώνος βίντεο', 'rx.mode.restyle': 'νέο στιλ',
      'rx.brand': 'Μάρκα', 'rx.source.image': 'Η εικόνα σας', 'rx.source.video': 'Βίντεο αναφοράς', 'rx.source.own': 'Το κλιπ σας',
      'rx.pick.image': 'Επιλέξτε εικόνα (PNG, JPEG ή WebP, έως 10 MB)', 'rx.pick.video': 'Επιλέξτε βίντεο MP4 (έως {mb} MB)',
      'rx.replace': 'Επιλέξτε άλλο αρχείο', 'rx.file': '{name} · {mb} MB', 'rx.fileSecs': '{name} · {mb} MB · {s} δ.',
      'rx.refs': 'Εικόνες προϊόντος (προαιρετικό)', 'rx.refs.hint': 'Έως {n} δικές σας εικόνες που η μηχανή πρέπει να αποδώσει πιστά — το προϊόν, το λογότυπο ή η συσκευασία σας.',
      'rx.refs.pick': 'Προσθήκη εικόνων', 'rx.refs.n': '{n} εικόνες προστέθηκαν',
      'rx.prompt': 'Τι πρέπει να αλλάξει', 'rx.prompt.ph.static': 'π.χ. ίδια διάταξη, αλλά το ρόφημα είναι η νέα γεύση μάνγκο σε ηλιόλουστη βεράντα',
      'rx.prompt.ph.clone': 'π.χ. ίδιος ρυθμός και πλάνα, αλλά για το γάλα βρώμης μας· μια κουζίνα στο πρωινό, ζεστό φως',
      'rx.prompt.ph.restyle': 'π.χ. εμφάνιση ακουαρέλας ζωγραφισμένης στο χέρι, κρατήστε το προϊόν και το κείμενο ευανάγνωστα',
      'rx.script': 'Σενάριο (προαιρετικό)', 'rx.script.ph': 'Τι λέει η νέα διαφήμιση, γραμμή προς γραμμή. Αφήστε το κενό για να το γράψει η μηχανή από την περιγραφή σας.',
      'rx.seconds': 'Διάρκεια', 'rx.seconds.clip': 'Όσο το κλιπ', 'rx.secondsN': '{n} δ.',
      'rx.hd': 'HD (1080p)', 'rx.aspect': 'Μορφή', 'rx.keepAudio': 'Διατήρηση του αρχικού ήχου',
      'rx.rights.clone': 'Επιβεβαιώνω ότι αυτό το βίντεο αναφοράς είναι δική μου διαφήμιση ή ότι κατέχω τα δικαιώματα χρήσης του, και ότι το αποτέλεσμα θα φέρει γνωστοποίηση AI κατά τη δημοσίευση.',
      'rx.rights.restyle': 'Επιβεβαιώνω ότι αυτό το κλιπ είναι δικό μου ή ότι κατέχω τα δικαιώματα χρήσης και τροποποίησής του.',
      'rx.cost.static': 'Αυτό το remix κρατά {n} μονάδες.', 'rx.cost.video': 'Αυτό το remix κρατά {n} μονάδες ({b} × {w} ανά μπλοκ {s} δ. που ξεκινά).',
      'rx.make.static': 'Remix της εικόνας', 'rx.make.clone': 'Κλωνοποίηση της διαφήμισης', 'rx.make.restyle': 'Νέο στιλ στο κλιπ',
      'rx.uploading': 'Ανέβασμα…', 'rx.making': 'Εκκίνηση…', 'rx.queued': 'Στην ουρά — η μηχανή ξεκινά σύντομα.', 'rx.working': 'Σε εξέλιξη…',
      'rx.need.image': 'Επιλέξτε πρώτα μια εικόνα.', 'rx.need.video': 'Επιλέξτε πρώτα ένα βίντεο.', 'rx.need.prompt': 'Περιγράψτε τι πρέπει να αλλάξει.',
      'rx.need.rights': 'Επιβεβαιώστε πρώτα τα δικαιώματα για το βίντεο.',
      'rx.badImage': 'Το αρχείο δεν είναι εικόνα PNG, JPEG ή WebP.', 'rx.badVideo': 'Το αρχείο δεν είναι βίντεο MP4.',
      'rx.tooBigImage': 'Η εικόνα ξεπερνά τα 10 MB.', 'rx.tooBigVideo': 'Το βίντεο ξεπερνά τα {mb} MB.',
      'rx.notInPlan': 'Αυτό το remix δεν περιλαμβάνεται στο πλάνο σας. Αναβαθμίστε από τη Χρέωση για να το χρησιμοποιήσετε.',
      'rx.unavailable': 'Αυτό το remix δεν είναι διαθέσιμο αυτή τη στιγμή.',
      'rx.blocked': 'Η ασπίδα συμμόρφωσης μπλόκαρε αυτό το κείμενο. Αλλάξτε τη διατύπωση και δοκιμάστε ξανά:',
      'rx.results': 'Αποτέλεσμα', 'rx.download': 'Λήψη', 'rx.open': 'Άνοιγμα', 'rx.recent': 'Πρόσφατα remix',
      'rx.empty': 'Κανένα remix ακόμη. Τα αποτελέσματα εμφανίζονται εδώ και στη συλλογή ή στα βίντεό σας.', 'rx.hide': 'Απόκρυψη',
      'rx.st.queued': 'σε ουρά', 'rx.st.running': 'σε εξέλιξη', 'rx.st.ready': 'έτοιμο', 'rx.st.failed': 'απέτυχε',
      'rx.credits': '{n} μονάδες', 'rx.ai': 'Δημιουργήθηκε με AI · σημασμένο στο αρχείο',
      'rx.note.clone': 'Χρησιμοποιήστε μόνο διαφημίσεις που σας ανήκουν ή για τις οποίες έχετε άδεια. Ο κλώνος είναι νέο υλικό AI: όταν τον δημοσιεύετε, γνωστοποιήστε ότι δημιουργήθηκε με AI.',
      'rx.failed': 'Το remix απέτυχε: {e}'
    },
    fr: {
      'rx.brand.h': 'La marque du remix. Son kit remplace l’aspect de l’original : couleurs, polices, logo et voix.',
      'rx.refs.h': 'La publicité ou l’image de référence dont on s’inspire : structure, rythme et mise en page sont gardés, le contenu devient le vôtre. N’utilisez que des éléments que vous possédez ou avez le droit d’utiliser.',
      'rx.prompt.h': 'Ce qui doit changer : votre produit, votre promesse, votre décor. Exemple : « Même mise en page, notre machine à expresso sur le plan de travail, titre sur la livraison en 48 heures. »',
      'rx.script.h': 'La nouvelle voix off ou le nouveau texte à l’écran, si l’original en avait. Gardez le rythme de l’original : même nombre de lignes, longueur comparable.',
      'rx.seconds.h': 'La durée du clip de sortie en secondes. Gardez la durée de l’original pour préserver son rythme.',
      'rx.aspect.h': 'Le cadre du résultat. Alignez-le sur le réseau de publication ; 9:16 pour Reels et TikTok, 1:1 pour les fils.',
      'rx.prompt.ex.1.t': 'Changer le produit',
      'rx.prompt.ex.1.b': 'Même mise en page et même rythme, notre [produit] à la place du leur, titre sur [bénéfice], nos couleurs et notre logo.',
      'rx.prompt.ex.2.t': 'Nouvel angle',
      'rx.prompt.ex.2.b': 'Garder la structure, changer l’histoire pour [audience] et leur problème [problème] ; finir sur [offre].',
      'rx.prompt.ex.3.t': 'Version locale',
      'rx.prompt.ex.3.b': 'La même publicité pour le marché [pays] : décor local, prix locaux, notre texte de bouton.',
      'rx.script.ex.1.t': 'Reprendre l’original',
      'rx.script.ex.1.b': '[Ligne 1 : l’accroche, même longueur que l’original]\n[Ligne 2 : le bénéfice]\n[Ligne 3 : l’offre et le bouton]',
      'rx.script.ex.2.t': 'Plus court',
      'rx.script.ex.2.b': '[Une phrase : ce que c’est]\n[Une phrase : pourquoi maintenant]',
      'rx.script.ex.3.t': 'Témoignage',
      'rx.script.ex.3.b': '« J’ai essayé [produit] parce que [raison]. [Résultat] en [durée]. Maintenant je [habitude]. » [Prénom], [ville]',
'rx.nav': 'Remix', 'rx.title': 'Remix de publicités',
      'rx.sub': 'Créez une nouvelle publicité à partir d’une existante : restylez une image, clonez le format d’une vidéo de référence avec votre produit, ou donnez un nouveau look à votre propre clip.',
      'rx.tab.static': 'Remixer une image', 'rx.tab.clone': 'Cloner une pub vidéo', 'rx.tab.restyle': 'Restyler mon clip',
      'rx.mode.static': 'remix d’image', 'rx.mode.clone': 'clone vidéo', 'rx.mode.restyle': 'restylage',
      'rx.brand': 'Marque', 'rx.source.image': 'Votre image', 'rx.source.video': 'Vidéo de référence', 'rx.source.own': 'Votre clip',
      'rx.pick.image': 'Choisir une image (PNG, JPEG ou WebP, 10 Mo max)', 'rx.pick.video': 'Choisir une vidéo MP4 ({mb} Mo max)',
      'rx.replace': 'Choisir un autre fichier', 'rx.file': '{name} · {mb} Mo', 'rx.fileSecs': '{name} · {mb} Mo · {s} s',
      'rx.refs': 'Images du produit (facultatif)', 'rx.refs.hint': 'Jusqu’à {n} de vos images que le moteur doit respecter fidèlement : votre produit, votre logo ou votre emballage.',
      'rx.refs.pick': 'Ajouter des images', 'rx.refs.n': '{n} images ajoutées',
      'rx.prompt': 'Ce qui doit changer', 'rx.prompt.ph.static': 'ex. même mise en page, mais la boisson est notre nouvelle saveur mangue, sur une terrasse ensoleillée',
      'rx.prompt.ph.clone': 'ex. même rythme et mêmes plans, mais pour notre lait d’avoine ; une cuisine au petit-déjeuner, lumière chaude',
      'rx.prompt.ph.restyle': 'ex. un rendu aquarelle dessiné à la main, garder le produit et le texte lisibles',
      'rx.script': 'Script (facultatif)', 'rx.script.ph': 'Ce que dit la nouvelle publicité, ligne par ligne. Laissez vide pour que le moteur l’écrive à partir de votre description.',
      'rx.seconds': 'Durée', 'rx.seconds.clip': 'Comme le clip', 'rx.secondsN': '{n} s',
      'rx.hd': 'HD (1080p)', 'rx.aspect': 'Format', 'rx.keepAudio': 'Garder le son d’origine',
      'rx.rights.clone': 'Je confirme que cette vidéo de référence est ma propre publicité ou que je détiens les droits de l’utiliser, et que le résultat portera une mention IA à la publication.',
      'rx.rights.restyle': 'Je confirme que ce clip est le mien ou que je détiens les droits de l’utiliser et de le modifier.',
      'rx.cost.static': 'Ce remix réserve {n} crédits.', 'rx.cost.video': 'Ce remix réserve {n} crédits ({b} × {w} par bloc de {s} s commencé).',
      'rx.make.static': 'Remixer l’image', 'rx.make.clone': 'Cloner la publicité', 'rx.make.restyle': 'Restyler le clip',
      'rx.uploading': 'Envoi…', 'rx.making': 'Démarrage…', 'rx.queued': 'En file — le moteur démarre bientôt.', 'rx.working': 'En cours…',
      'rx.need.image': 'Choisissez d’abord une image.', 'rx.need.video': 'Choisissez d’abord une vidéo.', 'rx.need.prompt': 'Décrivez ce qui doit changer.',
      'rx.need.rights': 'Veuillez d’abord confirmer les droits sur la vidéo.',
      'rx.badImage': 'Ce fichier n’est pas une image PNG, JPEG ou WebP.', 'rx.badVideo': 'Ce fichier n’est pas une vidéo MP4.',
      'rx.tooBigImage': 'L’image dépasse 10 Mo.', 'rx.tooBigVideo': 'La vidéo dépasse {mb} Mo.',
      'rx.notInPlan': 'Ce remix n’est pas inclus dans votre offre. Passez à une offre supérieure dans Facturation pour l’utiliser.',
      'rx.unavailable': 'Ce remix n’est pas disponible pour le moment.',
      'rx.blocked': 'Le bouclier de conformité a bloqué ce texte. Modifiez la formulation et réessayez :',
      'rx.results': 'Résultat', 'rx.download': 'Télécharger', 'rx.open': 'Ouvrir', 'rx.recent': 'Remix récents',
      'rx.empty': 'Aucun remix pour l’instant. Les résultats apparaissent ici et dans votre galerie ou vos vidéos.', 'rx.hide': 'Masquer',
      'rx.st.queued': 'en file', 'rx.st.running': 'en cours', 'rx.st.ready': 'prêt', 'rx.st.failed': 'échec',
      'rx.credits': '{n} crédits', 'rx.ai': 'Généré par IA · marqué dans le fichier',
      'rx.note.clone': 'N’utilisez que des publicités dont vous êtes propriétaire ou pour lesquelles vous détenez une licence. Un clone est une nouvelle séquence IA : à la publication, indiquez qu’elle est générée par IA.',
      'rx.failed': 'Le remix a échoué : {e}'
    },
    de: {
      'rx.brand.h': 'Die Marke des Remix. Ihr Kit ersetzt den Look des Originals: Farben, Schriften, Logo und Stimme.',
      'rx.refs.h': 'Die Referenzanzeige oder das Referenzbild, von dem gelernt wird: Aufbau, Tempo und Layout bleiben, der Inhalt wird Ihrer. Nur Material verwenden, das Ihnen gehört oder das Sie nutzen dürfen.',
      'rx.prompt.h': 'Was sich ändern soll: Ihr Produkt, Ihre Aussage, Ihre Umgebung. Beispiel: „Gleiches Layout, unsere Espressomaschine auf der Arbeitsplatte, Headline zur Lieferung in 48 Stunden.“',
      'rx.script.h': 'Der neue Sprechertext oder Bildschirmtext, falls das Original einen hatte. Rhythmus des Originals behalten: gleiche Zeilenzahl, ähnliche Länge.',
      'rx.seconds.h': 'Die Länge des Ausgabeclips in Sekunden. Die Länge des Originals behalten, um sein Tempo zu bewahren.',
      'rx.aspect.h': 'Das Format des Ergebnisses. Passend zum Netzwerk, auf dem Sie veröffentlichen; 9:16 für Reels und TikTok, 1:1 für Feeds.',
      'rx.prompt.ex.1.t': 'Produkt tauschen',
      'rx.prompt.ex.1.b': 'Gleiches Layout und Tempo, unser [Produkt] statt ihrem, Headline zu [Nutzen], unsere Farben und unser Logo.',
      'rx.prompt.ex.2.t': 'Neuer Blickwinkel',
      'rx.prompt.ex.2.b': 'Struktur behalten, Geschichte auf [Zielgruppe] und ihr Problem [Problem] umschreiben; mit [Angebot] enden.',
      'rx.prompt.ex.3.t': 'Lokale Version',
      'rx.prompt.ex.3.b': 'Dieselbe Anzeige für den Markt [Land]: lokale Umgebung, lokale Preise, unser Button-Text.',
      'rx.script.ex.1.t': 'Original spiegeln',
      'rx.script.ex.1.b': '[Zeile 1: der Aufhänger, gleiche Länge wie das Original]\n[Zeile 2: der Nutzen]\n[Zeile 3: das Angebot und der Button]',
      'rx.script.ex.2.t': 'Kürzer',
      'rx.script.ex.2.b': '[Ein Satz: was es ist]\n[Ein Satz: warum jetzt]',
      'rx.script.ex.3.t': 'Kundenstimme',
      'rx.script.ex.3.b': '„Ich habe [Produkt] ausprobiert, weil [Grund]. [Ergebnis] in [Zeit]. Jetzt [Gewohnheit].“ [Name], [Stadt]',
'rx.nav': 'Remix', 'rx.title': 'Anzeigen-Remix',
      'rx.sub': 'Erstellen Sie eine neue Anzeige aus einer vorhandenen: Geben Sie einem Bild einen neuen Stil, klonen Sie das Format eines Referenzvideos mit Ihrem Produkt oder verleihen Sie Ihrem eigenen Clip einen neuen Look.',
      'rx.tab.static': 'Bild remixen', 'rx.tab.clone': 'Videoanzeige klonen', 'rx.tab.restyle': 'Meinen Clip umgestalten',
      'rx.mode.static': 'Bild-Remix', 'rx.mode.clone': 'Video-Klon', 'rx.mode.restyle': 'Umgestaltung',
      'rx.brand': 'Marke', 'rx.source.image': 'Ihr Bild', 'rx.source.video': 'Referenzvideo', 'rx.source.own': 'Ihr Clip',
      'rx.pick.image': 'Bild wählen (PNG, JPEG oder WebP, bis 10 MB)', 'rx.pick.video': 'MP4-Video wählen (bis {mb} MB)',
      'rx.replace': 'Andere Datei wählen', 'rx.file': '{name} · {mb} MB', 'rx.fileSecs': '{name} · {mb} MB · {s} s',
      'rx.refs': 'Produktbilder (optional)', 'rx.refs.hint': 'Bis zu {n} eigene Bilder, die die Engine originalgetreu halten soll — Ihr Produkt, Logo oder Ihre Verpackung.',
      'rx.refs.pick': 'Bilder hinzufügen', 'rx.refs.n': '{n} Bilder hinzugefügt',
      'rx.prompt': 'Was sich ändern soll', 'rx.prompt.ph.static': 'z. B. gleiches Layout, aber das Getränk ist unsere neue Mango-Sorte auf einer sonnigen Terrasse',
      'rx.prompt.ph.clone': 'z. B. gleiches Tempo und gleiche Einstellungen, aber für unsere Hafermilch; eine Küche beim Frühstück, warmes Licht',
      'rx.prompt.ph.restyle': 'z. B. ein handgezeichneter Aquarell-Look, Produkt und Text lesbar halten',
      'rx.script': 'Skript (optional)', 'rx.script.ph': 'Was die neue Anzeige sagt, Zeile für Zeile. Leer lassen, damit die Engine es aus Ihrer Beschreibung schreibt.',
      'rx.seconds': 'Länge', 'rx.seconds.clip': 'So lang wie der Clip', 'rx.secondsN': '{n} s',
      'rx.hd': 'HD (1080p)', 'rx.aspect': 'Format', 'rx.keepAudio': 'Originalton behalten',
      'rx.rights.clone': 'Ich bestätige, dass dieses Referenzvideo meine eigene Anzeige ist oder dass ich die Rechte zu seiner Nutzung besitze, und dass das Ergebnis bei der Veröffentlichung einen KI-Hinweis trägt.',
      'rx.rights.restyle': 'Ich bestätige, dass dieser Clip mir gehört oder dass ich die Rechte besitze, ihn zu nutzen und zu verändern.',
      'rx.cost.static': 'Dieser Remix reserviert {n} Credits.', 'rx.cost.video': 'Dieser Remix reserviert {n} Credits ({b} × {w} pro angefangenem {s}-s-Block).',
      'rx.make.static': 'Bild remixen', 'rx.make.clone': 'Anzeige klonen', 'rx.make.restyle': 'Clip umgestalten',
      'rx.uploading': 'Wird hochgeladen…', 'rx.making': 'Wird gestartet…', 'rx.queued': 'In der Warteschlange — die Engine startet gleich.', 'rx.working': 'In Arbeit…',
      'rx.need.image': 'Wählen Sie zuerst ein Bild.', 'rx.need.video': 'Wählen Sie zuerst ein Video.', 'rx.need.prompt': 'Beschreiben Sie, was sich ändern soll.',
      'rx.need.rights': 'Bitte bestätigen Sie zuerst die Rechte am Video.',
      'rx.badImage': 'Diese Datei ist kein PNG-, JPEG- oder WebP-Bild.', 'rx.badVideo': 'Diese Datei ist kein MP4-Video.',
      'rx.tooBigImage': 'Das Bild ist größer als 10 MB.', 'rx.tooBigVideo': 'Das Video ist größer als {mb} MB.',
      'rx.notInPlan': 'Dieser Remix ist in Ihrem Plan nicht enthalten. Führen Sie unter Abrechnung ein Upgrade durch, um ihn zu nutzen.',
      'rx.unavailable': 'Dieser Remix ist derzeit nicht verfügbar.',
      'rx.blocked': 'Der Compliance-Schutz hat diesen Text blockiert. Ändern Sie die Formulierung und versuchen Sie es erneut:',
      'rx.results': 'Ergebnis', 'rx.download': 'Herunterladen', 'rx.open': 'Öffnen', 'rx.recent': 'Letzte Remixe',
      'rx.empty': 'Noch keine Remixe. Ergebnisse erscheinen hier und in Ihrer Galerie oder bei Ihren Videos.', 'rx.hide': 'Ausblenden',
      'rx.st.queued': 'wartet', 'rx.st.running': 'läuft', 'rx.st.ready': 'fertig', 'rx.st.failed': 'fehlgeschlagen',
      'rx.credits': '{n} Credits', 'rx.ai': 'KI-generiert · in der Datei markiert',
      'rx.note.clone': 'Verwenden Sie nur Anzeigen, die Ihnen gehören oder für die Sie eine Lizenz besitzen. Ein Klon ist neues KI-Material: Weisen Sie bei der Veröffentlichung darauf hin, dass es KI-generiert ist.',
      'rx.failed': 'Der Remix ist fehlgeschlagen: {e}'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });
  function T(k, vars) {
    var s = AP.t(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
  }
  if (!document.getElementById('rx-css')) {
    var css = document.createElement('link');
    css.id = 'rx-css'; css.rel = 'stylesheet'; css.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/remix.css') : '/static/remix.css';  // versioned URL
    document.head.appendChild(css);
  }

  var MODES = ['static', 'clone', 'restyle'];
  var IMG_MAX = 10 * 1024 * 1024;
  var CAT = null;          // GET /remix/runs .catalog (credits, limits, what the plan includes)
  var S = { root: null, mode: 'static', brand: '', brands: [] };

  function h(tag, props, kids) {
    var e = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      var v = props[k];
      if (v == null || v === false) return;
      if (k === 'text') e.textContent = v;
      else if (k === 'cls') e.className = v;
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else if (k === 'value') e.value = v;
      else if (k === 'checked') e.checked = !!v;
      else e.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) {
      if (c == null || c === false) return;
      e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    });
    return e;
  }
  // label + the field's "?" explanation (studio strings <key>.h), then the input
  function lbl(key, input, vars) {
    var lab = h('label', { cls: 'rx-lbl', text: T(key, vars) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key, vars)) : null;
    var ex = (typeof AP.examples === 'function') ? AP.examples(key, input) : null;
    return h('div', {}, [q ? h('div', { cls: 'kh' }, [lab, q]) : lab, input, ex]);
  }
  function select(opts, value) {
    var s = h('select', { cls: 'inp' });
    opts.forEach(function (o) { s.appendChild(h('option', { value: o.id, text: o.label })); });
    s.value = value == null ? '' : value;
    return s;
  }
  function clear(el) { while (el && el.firstChild) el.removeChild(el.firstChild); }
  function tag(cls, text) { return h('span', { cls: 'rx-tag ' + (cls || ''), text: text }); }
  function mb(n) { return (Math.round((n || 0) / 1048576 * 10) / 10).toFixed(1); }
  function videoMb() { return Math.floor(((CAT && CAT.video_upload_max_bytes) || 32 * 1048576) / 1048576); }
  function uploadIcon() {
    var NS = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('fill', 'none'); svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '1.6'); svg.setAttribute('stroke-linecap', 'round'); svg.setAttribute('stroke-linejoin', 'round');
    ['M12 16V5', 'M7.5 9.5 12 5l4.5 4.5', 'M4 15.5v2A2.5 2.5 0 0 0 6.5 20h11a2.5 2.5 0 0 0 2.5-2.5v-2'].forEach(function (d) {
      var p = document.createElementNS(NS, 'path'); p.setAttribute('d', d); svg.appendChild(p);
    });
    return svg;
  }

  function readImage(file) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error(T('rx.need.image'))); return; }
      if (['image/png', 'image/jpeg', 'image/webp'].indexOf(file.type) < 0) { reject(new Error(T('rx.badImage'))); return; }
      if (file.size > IMG_MAX) { reject(new Error(T('rx.tooBigImage'))); return; }
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result || '')); };
      r.onerror = function () { reject(new Error(T('rx.badImage'))); };
      r.readAsDataURL(file);
    });
  }
  function checkVideo(file) {
    if (!file) throw new Error(T('rx.need.video'));
    if (['video/mp4', 'video/quicktime'].indexOf(file.type) < 0 && !/\.(mp4|m4v|mov)$/i.test(file.name || '')) throw new Error(T('rx.badVideo'));
    var cap = (CAT && CAT.video_upload_max_bytes) || 32 * 1048576;
    if (file.size > cap) throw new Error(T('rx.tooBigVideo', { mb: videoMb() }));
  }
  async function uploadImage(dataUrl) {
    var up = await AP.api('/media/upload', { method: 'POST', body: { image: dataUrl } });
    return up.id || up.image_id;
  }
  async function uploadVideo(file) {
    var r = await fetch('/media/upload-video', { method: 'POST', credentials: 'same-origin',
      headers: { 'content-type': 'video/mp4', 'accept': 'application/json' }, body: file });
    var raw = await r.text(); var data = null;
    try { data = JSON.parse(raw); } catch (e) { data = null; }
    if (!r.ok) {
      var d = data && data.detail; var msg = typeof d === 'string' ? d : ((d && d.message) || ('HTTP ' + r.status));
      throw new Error(msg);
    }
    return data;
  }

  // one drop zone: a <label> around a hidden file input; `take(file)` is the caller's reader
  function dropZone(accept, hintKey, hintVars, take) {
    var input = h('input', { type: 'file', accept: accept });
    var preview = h('img', { alt: '' }); preview.style.display = 'none';
    var hint = h('div', { cls: 'rx-sub', text: T(hintKey, hintVars) });
    var icon = uploadIcon();
    var drop = h('label', { cls: 'rx-drop', tabindex: 0 }, [preview, icon, hint, input]);
    input.addEventListener('change', function () { take(input.files && input.files[0], zone); });
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) take(f, zone); });
    drop.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    var zone = { el: drop, input: input, preview: preview, hint: hint, icon: icon,
      show: function (src, text) {
        if (src) { preview.src = src; preview.style.display = 'block'; icon.style.display = 'none'; }
        else { preview.style.display = 'none'; icon.style.display = 'none'; }
        hint.textContent = text;
      } };
    return zone;
  }

  function blocks(seconds, blockS) { return Math.max(1, Math.ceil((seconds || blockS) / blockS)); }
  function costText(mode, f) {
    var c = (CAT || {})[mode] || {};
    if (mode === 'static') return T('rx.cost.static', { n: c.credits == null ? 3 : c.credits });
    var bs = (CAT && CAT.block_seconds) || 15;
    var w = f.hd.checked ? c.credits_hd_per_15s : c.credits_per_15s;
    var secs = mode === 'clone' ? parseInt(f.seconds.value, 10) || 15 : bs;
    var b = blocks(secs, bs);
    return T('rx.cost.video', { n: b * (w || 0), b: b, w: w || 0, s: bs });
  }

  function issuesBox(issues) {
    var box = h('div', { cls: 'rx-issues' }, [h('b', { text: T('rx.blocked') })]);
    var ul = h('ul', {});
    (issues || []).forEach(function (i) { ul.appendChild(h('li', { text: String(i.message || i.id || '') })); });
    box.appendChild(ul);
    return box;
  }

  function watch(jobId, box, onDone) {
    var busy = false;
    var timer = setInterval(async function () {
      if (busy) return;
      if (!document.body.contains(box.el)) { clearInterval(timer); return; }
      busy = true;
      try {
        var j = await AP.api('/jobs/' + encodeURIComponent(jobId), { quiet: true });
        var p = j.progress || {};
        box.bar.style.width = Math.max(4, Math.min(100, parseFloat(p.pct) || 4)) + '%';
        box.msg.textContent = p.message || T('rx.working');
        if (j.status === 'succeeded' || j.status === 'failed') { clearInterval(timer); onDone(j); }
      } catch (e) { /* transient */ }
      busy = false;
    }, 3000);
    return timer;
  }

  function resultCard(run) {
    var card = h('div', { cls: 'rx-result' });
    var res = run.result || {};
    var src = AP.safeUrl(res.url, res.kind === 'image' ? 'img' : '');
    if (src && res.kind === 'image') { var im = h('img', { alt: T('rx.mode.' + run.mode) }); im.src = src; card.appendChild(im); }
    else if (src) { var v = h('video', { controls: true, playsinline: true, preload: 'metadata' }); v.src = src; card.appendChild(v); }
    var m = h('div', { cls: 'm' }, [tag(run.status === 'ready' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('rx.st.' + (run.status || 'queued'))),
      h('span', { cls: 'rx-sub', text: T('rx.credits', { n: run.credits == null ? 0 : run.credits }) })]);
    if (src) {
      m.appendChild(h('a', { cls: 'btn ghost sm', href: src, target: '_blank', rel: 'noopener', text: T('rx.open') }));
      m.appendChild(h('a', { cls: 'btn ghost sm', href: src, download: 'remix-' + String(run.id || 'result') + (res.kind === 'image' ? '.png' : '.mp4'), text: T('rx.download') }));
    }
    if (run.status === 'ready') m.appendChild(h('span', { cls: 'rx-sub', text: T('rx.ai') }));
    if (run.error) m.appendChild(h('span', { cls: 'rx-sub bad', text: run.error }));
    card.appendChild(m);
    return card;
  }

  function form(mode, wrap) {
    var c = (CAT || {})[mode] || {};
    var card = h('div', { cls: 'rx-card' });
    if (c.in_plan === false) { card.appendChild(h('div', { cls: 'rx-notice', text: T('rx.notInPlan') })); }
    else if (c.available === false) { card.appendChild(h('div', { cls: 'rx-notice', text: T('rx.unavailable') })); }
    var f = { sourceId: '', sourceSecs: 0, refIds: [] };
    var isVideo = mode !== 'static';
    // source
    var zone = dropZone(isVideo ? 'video/mp4,video/quicktime' : 'image/png,image/jpeg,image/webp',
      isVideo ? 'rx.pick.video' : 'rx.pick.image', { mb: videoMb() }, async function (file, z) {
        try {
          f.sourceId = '';
          if (isVideo) {
            checkVideo(file);
            z.show('', T('rx.uploading'));
            var up = await uploadVideo(file);
            f.sourceId = up.id; f.sourceSecs = up.seconds || 0;
            z.show('', T(up.seconds ? 'rx.fileSecs' : 'rx.file', { name: file.name, mb: mb(file.size), s: Math.round(up.seconds || 0) }) + ' · ' + T('rx.replace'));
          } else {
            var dataUrl = await readImage(file);
            z.show(dataUrl, T('rx.uploading'));
            f.sourceId = await uploadImage(dataUrl);
            z.show(dataUrl, T('rx.replace'));
          }
        } catch (e) { AP.toast(e.message || T(isVideo ? 'rx.badVideo' : 'rx.badImage'), true); z.show('', T(isVideo ? 'rx.pick.video' : 'rx.pick.image', { mb: videoMb() })); z.input.value = ''; }
      });
    // reference pictures
    var refsInput = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', multiple: true });
    var refsNote = h('span', { cls: 'rx-sub', text: T('rx.refs.hint', { n: c.max_refs || 4 }) });
    var refsBtn = h('label', { cls: 'btn ghost sm rx-file', text: T('rx.refs.pick') }, [refsInput]);
    refsInput.addEventListener('change', async function () {
      var files = Array.prototype.slice.call(refsInput.files || []).slice(0, c.max_refs || 4);
      f.refIds = [];
      for (var i = 0; i < files.length; i++) {
        try { f.refIds.push(await uploadImage(await readImage(files[i]))); }
        catch (e) { AP.toast(e.message || T('rx.badImage'), true); }
      }
      refsNote.textContent = f.refIds.length ? T('rx.refs.n', { n: f.refIds.length }) : T('rx.refs.hint', { n: c.max_refs || 4 });
    });
    // text + options
    var prompt = h('textarea', { cls: 'inp', rows: 3, maxlength: 1500, placeholder: T('rx.prompt.ph.' + mode) });
    var script = h('textarea', { cls: 'inp', rows: 3, maxlength: 3000, placeholder: T('rx.script.ph') });
    f.hd = h('input', { type: 'checkbox' });
    var bs = (CAT && CAT.block_seconds) || 15;
    f.seconds = mode === 'clone'
      ? select([8, 15, 30, 45, 60].map(function (s) { return { id: String(s), label: T('rx.secondsN', { n: s }) }; }), '15')
      : select([{ id: '0', label: T('rx.seconds.clip') }].concat([5, 10, 15].map(function (s) { return { id: String(s), label: T('rx.secondsN', { n: s }) }; })), '0');
    var aspect = select([{ id: '', label: '—' }].concat((mode === 'clone' ? ['9:16', '16:9'] : ['1:1', '4:5', '9:16', '16:9', '3:4', '4:3']).map(function (a) { return { id: a, label: a }; })), mode === 'clone' ? '9:16' : '');
    var keepAudio = h('input', { type: 'checkbox', checked: true });
    var rights = h('input', { type: 'checkbox' });
    var note = h('div', { cls: 'rx-note', text: costText(mode, f) });
    [f.hd, f.seconds].forEach(function (x) { x.addEventListener('change', function () { note.textContent = costText(mode, f); }); });
    var out = h('div', {});
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('rx.make.' + mode) });
    go.disabled = c.in_plan === false || c.available === false;
    go.addEventListener('click', async function () {
      if (!f.sourceId) { AP.toast(T(isVideo ? 'rx.need.video' : 'rx.need.image'), true); return; }
      var p = (prompt.value || '').trim(), sc = (script.value || '').trim();
      if (!p && !(mode === 'clone' && sc)) { AP.toast(T('rx.need.prompt'), true); return; }
      if (isVideo && !rights.checked) { AP.toast(T('rx.need.rights'), true); return; }
      go.disabled = true; go.textContent = T('rx.making');
      clear(out);
      var body = { brand: S.brand || (S.brands[0] && S.brands[0].slug) || '', prompt: p, ref_image_ids: f.refIds, language: ((document.documentElement.lang || 'en').slice(0, 2) || 'en') };
      if (mode === 'static') { body.image_id = f.sourceId; body.aspect = aspect.value; }
      else {
        body.video_id = f.sourceId; body.hd = !!f.hd.checked; body.rights_confirmed = !!rights.checked;
        body.seconds = parseInt(f.seconds.value, 10) || (mode === 'clone' ? 15 : 0);
        if (mode === 'clone') { body.script = sc; body.aspect = aspect.value || '9:16'; }
        else { body.keep_audio = !!keepAudio.checked; }
      }
      try {
        var r = await AP.api('/remix/' + mode, { method: 'POST', body: body, quiet: true });
        var bar = h('i', {}); bar.style.width = '4%';
        var box = { el: h('div', {}, [h('div', { cls: 'rx-bar' }, [bar]), h('div', { cls: 'rx-sub', text: T('rx.queued') })]), bar: bar };
        box.msg = box.el.lastChild;
        out.appendChild(box.el);
        watch(r.job_id, box, function (j) {
          clear(out);
          var run = j.result || { status: 'failed', mode: mode, error: j.error, credits: 0 };
          if (j.status === 'failed') { run.status = 'failed'; run.error = run.error || j.error; AP.toast(T('rx.failed', { e: j.error || '' }), true); }
          out.appendChild(h('h2', { text: T('rx.results') }));
          out.appendChild(resultCard(run));
          recent(wrap);
        });
      } catch (e) {
        var d = e && e.data && e.data.detail;
        if (e && e.code === 'compliance_blocked' && d && d.issues) out.appendChild(issuesBox(d.issues));
        else if (e && e.code === 'not_in_plan') AP.toast(T('rx.notInPlan'), true);
        else if (e && e.code === 'rights_required') AP.toast(T('rx.need.rights'), true);
        else AP.toast((d && d.message) || (e && e.message) || T('rx.unavailable'), true);
      } finally { go.disabled = c.in_plan === false || c.available === false; go.textContent = T('rx.make.' + mode); }
    });
    var brand = select(S.brands.map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), S.brand);
    brand.addEventListener('change', function () { S.brand = brand.value; recent(wrap); });
    var left = h('div', {}, [lbl(isVideo ? (mode === 'clone' ? 'rx.source.video' : 'rx.source.own') : 'rx.source.image', zone.el)]);
    var opts = h('div', { cls: 'rx-grid3' });
    if (mode === 'clone') { opts.appendChild(lbl('rx.seconds', f.seconds)); opts.appendChild(lbl('rx.aspect', aspect)); }
    else if (mode === 'restyle') { opts.appendChild(lbl('rx.seconds', f.seconds)); }
    else { opts.appendChild(lbl('rx.aspect', aspect)); }
    if (isVideo) opts.appendChild(h('div', {}, [h('label', { cls: 'rx-lbl', text: ' ' }), h('label', { cls: 'rx-check' }, [f.hd, T('rx.hd')])]));
    if (mode === 'restyle') opts.appendChild(h('div', {}, [h('label', { cls: 'rx-lbl', text: ' ' }), h('label', { cls: 'rx-check' }, [keepAudio, T('rx.keepAudio')])]));
    var right = h('div', {}, [lbl('rx.brand', brand), lbl('rx.prompt', prompt)]);
    if (mode === 'clone') right.appendChild(lbl('rx.script', script));
    right.appendChild(lbl('rx.refs', h('div', { cls: 'rx-row' }, [refsBtn, refsNote])));
    right.appendChild(opts);
    if (isVideo) right.appendChild(h('label', { cls: 'rx-check rx-rights' }, [rights, T(mode === 'clone' ? 'rx.rights.clone' : 'rx.rights.restyle')]));
    if (mode === 'clone') right.appendChild(h('div', { cls: 'rx-note', text: T('rx.note.clone') }));
    right.appendChild(note);
    card.appendChild(h('div', { cls: 'rx-grid' }, [left, right]));
    card.appendChild(h('div', { cls: 'rx-row' }, [go]));
    card.appendChild(out);
    return card;
  }

  async function recent(wrap) {
    var host = wrap.querySelector('.rx-recent');
    if (!host) { host = h('div', { cls: 'rx-card rx-recent' }); wrap.appendChild(host); }
    clear(host);
    host.appendChild(h('h2', { text: T('rx.recent') }));
    var data;
    try { data = await AP.api('/remix/runs?limit=12' + (S.brand ? '&brand=' + encodeURIComponent(S.brand) : ''), { quiet: true }); } catch (e) { data = { runs: [] }; }
    if (data && data.catalog) CAT = data.catalog;
    var runs = (data && data.runs) || [];
    if (!runs.length) { host.appendChild(h('div', { cls: 'rx-sub', text: T('rx.empty') })); return; }
    var list = h('div', { cls: 'rx-runs' });
    runs.forEach(function (run) {
      var row = h('div', { cls: 'rx-run' });
      var res = run.result || {};
      var src = AP.safeUrl(res.url, res.kind === 'image' ? 'img' : '');
      if (src && res.kind === 'image') { var a = h('a', { href: src, target: '_blank', rel: 'noopener' }); var im = h('img', { alt: '' }); im.src = src; a.appendChild(im); row.appendChild(a); }
      else if (src) { var v = h('video', { preload: 'metadata', muted: true, playsinline: true }); v.src = src; row.appendChild(v); }
      else row.appendChild(h('div', { cls: 'rx-thumb' }));
      var hide = h('button', { cls: 'btn ghost sm', type: 'button', text: T('rx.hide') });
      hide.addEventListener('click', async function () {
        hide.disabled = true;
        try { await AP.api('/remix/runs/' + encodeURIComponent(run.id), { method: 'DELETE' }); recent(wrap); } catch (e) { hide.disabled = false; }
      });
      row.appendChild(h('div', { cls: 'rx-run-body' }, [h('b', { text: (run.prompt || run.script || '').slice(0, 140) }),
        h('div', { cls: 'rx-row' }, [tag('', T('rx.mode.' + run.mode)), tag(run.status === 'ready' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('rx.st.' + (run.status || 'queued'))),
          h('span', { cls: 'rx-sub', text: T('rx.credits', { n: run.credits == null ? 0 : run.credits }) }),
          src ? h('a', { cls: 'btn ghost sm', href: src, target: '_blank', rel: 'noopener', text: T('rx.open') }) : null, hide])]));
      list.appendChild(row);
    });
    host.appendChild(list);
  }

  async function render(el) {
    S.root = el; clear(el);
    var wrap = h('div', { cls: 'rx' }, [h('h1', { text: T('rx.title') }), h('p', { cls: 'rx-sub', text: T('rx.sub') })]);
    el.appendChild(wrap);
    try { S.brands = await AP.api('/brands', { quiet: true }) || []; } catch (e) { S.brands = []; }
    if (!S.brand || !S.brands.some(function (b) { return b.slug === S.brand; })) S.brand = S.brands[0] ? S.brands[0].slug : '';
    try { var d = await AP.api('/remix/runs?limit=1', { quiet: true }); if (d && d.catalog) CAT = d.catalog; } catch (e) { /* keep defaults */ }
    var tabs = h('div', { cls: 'rx-tabs', role: 'tablist' });
    var body = h('div', {});
    function show(mode) {
      S.mode = mode;
      tabs.querySelectorAll('button').forEach(function (b) { b.className = 'rx-tab' + (b.dataset.mode === mode ? ' on' : ''); b.setAttribute('aria-selected', b.dataset.mode === mode ? 'true' : 'false'); });
      clear(body); body.appendChild(form(mode, wrap));
    }
    MODES.forEach(function (m) {
      var b = h('button', { cls: 'rx-tab', type: 'button', role: 'tab', text: T('rx.tab.' + m) });
      b.dataset.mode = m;
      b.addEventListener('click', function () { show(m); });
      tabs.appendChild(b);
    });
    wrap.appendChild(tabs); wrap.appendChild(body);
    show(S.mode);
    recent(wrap);
  }

  AP.registerView({ id: 'remix', label: 'rx.nav', icon: 'remix', order: 27, render: render });
})(window.AdPilot);
