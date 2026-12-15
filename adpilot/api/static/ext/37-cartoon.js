// Cartoon style pack: one of the account's own pictures redrawn in a cartoon style (POST
// /cartoon/stills, run as a job; the Free plan gets a few watermarked stills to try), and
// brand mascots — an original character kept per brand as a sheet of poses (POST
// /mascots/cast) that can be placed into any still. Uses only the window.AdPilot API;
// every node is built with textContent / properties — no innerHTML.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'ct.brand.h': 'The brand the stills or the mascot belong to. Colours and the logo come from its kit.',
      'ct.source.h': 'The picture to redraw: a product photo, a scene or a portrait. The composition is kept; the style changes.',
      'ct.style.h': 'The drawing style: flat, comic, watercolour, anime, pixel… Pick one and keep it for the whole campaign so the series looks like one hand drew it.',
      'ct.aspect.h': 'The frame of the stills. 1:1 for feeds, 4:5 for Instagram, 9:16 for stories.',
      'ct.mascot.h': 'Use a saved mascot in these stills so the same character appears in every picture.',
      'ct.note.h': 'Optional direction for the artist: mood, time of day, what to emphasise, what to leave out. One line.',
      'ct.m.name.h': 'The mascot’s name, used in captions and to find it again. Short and friendly.',
      'ct.m.brief.h': 'Describe the character: species or kind, age, outfit, personality, one signature detail. Example: “a cheerful orange fox in a knitted scarf, always carrying a tiny notebook.”',
      'ct.m.look.h': 'The drawing style of the mascot. Keep it the same as your cartoon stills so they match.',
      'ct.m.own.h': 'Confirm that you own this character or have the right to use it. Characters from films, games or other brands cannot be made.',
      'ct.m.brief.ex.1.t': 'Friendly animal',
      'ct.m.brief.ex.1.b': 'A cheerful orange fox in a knitted scarf, round glasses, always carrying a tiny notebook; curious, kind, a little clumsy.',
      'ct.m.brief.ex.2.t': 'Product character',
      'ct.m.brief.ex.2.b': 'Our [product] with a face and little arms, big expressive eyes, a confident grin; helpful, witty, never smug.',
      'ct.m.brief.ex.3.t': 'Robot helper',
      'ct.m.brief.ex.3.b': 'A small rounded robot in the brand colours, a single glowing eye, soft antenna; calm, precise, secretly funny.',
      'ct.note.ex.1.t': 'Morning',
      'ct.note.ex.1.b': 'morning light, calm mood, keep the product in the centre',
      'ct.note.ex.2.t': 'Celebration',
      'ct.note.ex.2.b': 'confetti and warm colours, the mascot celebrating, playful',
      'ct.note.ex.3.t': 'Minimal',
      'ct.note.ex.3.b': 'flat colours, lots of white space, one object only',
'ct.nav': 'Cartoon', 'ct.title': 'Cartoon style',
      'ct.sub': 'Redraw any of your pictures as a cartoon — nine looks, your product and text kept as they are — and keep an original mascot for your brand that can join every picture.',
      'ct.tab.still': 'Cartoon still', 'ct.tab.mascots': 'Mascots',
      'ct.brand': 'Brand', 'ct.source': 'Your picture', 'ct.pick': 'Choose a picture (PNG, JPEG or WebP, up to 10 MB)',
      'ct.replace': 'Choose another picture', 'ct.uploading': 'Uploading…',
      'ct.style': 'Look', 'ct.style.flat': 'Flat vector', 'ct.style.comic': 'Comic book', 'ct.style.anime': 'Anime',
      'ct.style.clay': 'Claymation', 'ct.style.watercolour': 'Watercolour', 'ct.style.pixel': 'Pixel art',
      'ct.style.toon3d': '3D animation', 'ct.style.sticker': 'Sticker', 'ct.style.storybook': 'Storybook',
      'ct.note': 'Note for the engine (optional)', 'ct.note.ph': 'e.g. keep the mug red, add a sunny sky',
      'ct.aspect': 'Format', 'ct.aspect.same': 'As the picture', 'ct.mascot': 'Add a mascot', 'ct.mascot.none': 'No mascot',
      'ct.cost': 'This still reserves {n} credits.',
      'ct.trial': 'Free plan: {u} of {t} trial stills used — they carry a watermark.',
      'ct.trial.over': 'Your {t} trial stills are used. Upgrade under Billing to keep going.',
      'ct.make': 'Draw it', 'ct.making': 'Starting…', 'ct.queued': 'Queued — the engine starts shortly.', 'ct.working': 'Drawing…',
      'ct.need.image': 'Choose a picture first.', 'ct.badImage': 'That file is not a PNG, JPEG or WebP picture.',
      'ct.tooBigImage': 'The picture is larger than 10 MB.',
      'ct.notInPlan': 'The cartoon style is not included in your plan. Upgrade under Billing to use it.',
      'ct.unavailable': 'The cartoon style is not available right now.',
      'ct.blocked': 'The Compliance shield blocked this text. Change the wording and try again:',
      'ct.results': 'Result', 'ct.open': 'Open', 'ct.download': 'Download', 'ct.recent': 'Recent stills',
      'ct.empty': 'No cartoon stills yet. Results appear here and in your gallery.', 'ct.hide': 'Hide',
      'ct.st.queued': 'queued', 'ct.st.running': 'drawing', 'ct.st.ready': 'ready', 'ct.st.failed': 'failed',
      'ct.credits': '{n} credits', 'ct.ai': 'AI-generated · marked in the file', 'ct.watermarked': 'Watermarked (Free plan)',
      'ct.failed': 'The still failed: {e}',
      'ct.m.title': 'Brand mascots',
      'ct.m.sub': 'An original character your brand keeps: a base picture plus {p} poses, drawn once for {n} credits. Put it into any cartoon still.',
      'ct.m.limit': 'Your plan keeps up to {n} per brand.', 'ct.m.limitAll': 'No fixed number per brand (fair use).',
      'ct.m.notInPlan': 'Mascots are not included in your plan. Upgrade under Billing to keep one.',
      'ct.m.unavailable': 'Mascots are not available right now.',
      'ct.m.name': 'Name', 'ct.m.name.ph': 'e.g. Pip', 'ct.m.brief': 'Describe the mascot',
      'ct.m.brief.ph': 'e.g. a cheerful orange fox in a blue scarf, big round eyes',
      'ct.m.own': 'Your own drawing (optional)', 'ct.m.own.pick': 'Choose a picture of a mascot you already have',
      'ct.m.look': 'Look', 'ct.m.look.Fiction': 'Illustrated', 'ct.m.look.Auto': 'Let the engine decide',
      'ct.m.go': 'Create the mascot ({n} credits)', 'ct.m.need.brief': 'Describe the mascot in a few words.',
      'ct.m.list': 'Your mascots', 'ct.m.empty': 'No mascots yet.', 'ct.m.ref': 'Reference picture',
      'ct.m.useRef': 'Use as the reference', 'ct.m.remove': 'Remove', 'ct.m.save': 'Save', 'ct.m.ownBase': 'from your drawing',
      'ct.m.sheet': '{n} pictures', 'ct.m.failed': 'The mascot failed: {e}',
      'ct.how.title': 'How to use', 'ct.how.show': 'Show steps', 'ct.how.hide': 'Hide steps',
      'ct.how.s1': 'Choose the brand and drop in a picture of your product or scene (PNG, JPEG or WebP).',
      'ct.how.s2': 'Pick a look; add one of the brand’s mascots if you want it in the picture.',
      'ct.how.s3': 'Describe the gag or the scene in one line in the note (optional).',
      'ct.how.s4': 'Draw one or two stills and keep the best — download it, or bring it into Videos as a still to animate it.',
      'ct.how.cost': 'A still reserves {n} credits; a mascot is drawn once for {m} credits.',
      'ct.lb.label': 'Still preview', 'ct.lb.prev': 'Previous still', 'ct.lb.next': 'Next still', 'ct.lb.close': 'Close',
      'ct.lb.count': '{i} of {n}', 'ct.lb.hint': 'Esc closes · arrow keys move between stills'
    },
    ro: {
      'ct.brand.h': 'Brandul căruia îi aparțin imaginile sau mascota. Culorile și logoul vin din kitul lui.',
      'ct.source.h': 'Imaginea de redesenat: o fotografie de produs, o scenă sau un portret. Compoziția se păstrează; stilul se schimbă.',
      'ct.style.h': 'Stilul de desen: flat, comic, acuarelă, anime, pixel… Alege unul și păstrează-l pe toată campania, ca seria să pară desenată de o singură mână.',
      'ct.aspect.h': 'Cadrul imaginilor. 1:1 pentru feed, 4:5 pentru Instagram, 9:16 pentru story.',
      'ct.mascot.h': 'Folosește o mascotă salvată în aceste imagini, ca același personaj să apară în fiecare.',
      'ct.note.h': 'Indicații opționale pentru artist: atmosferă, momentul zilei, ce să accentueze, ce să lase deoparte. O linie.',
      'ct.m.name.h': 'Numele mascotei, folosit în descrieri și ca s-o regăsești. Scurt și prietenos.',
      'ct.m.brief.h': 'Descrie personajul: specie sau tip, vârstă, ținută, personalitate, un detaliu-semnătură. Exemplu: „o vulpe portocalie veselă cu fular tricotat, mereu cu un carnețel în labă.”',
      'ct.m.look.h': 'Stilul de desen al mascotei. Păstrează-l la fel ca la imaginile tale cartoon, ca să se potrivească.',
      'ct.m.own.h': 'Confirmă că deții acest personaj sau ai dreptul să-l folosești. Personajele din filme, jocuri sau alte branduri nu pot fi create.',
      'ct.m.brief.ex.1.t': 'Animal prietenos',
      'ct.m.brief.ex.1.b': 'O vulpe portocalie veselă cu fular tricotat, ochelari rotunzi, mereu cu un carnețel în labă; curioasă, blândă, puțin neîndemânatică.',
      'ct.m.brief.ex.2.t': 'Personaj-produs',
      'ct.m.brief.ex.2.b': '[Produsul] nostru cu față și brațe mici, ochi mari expresivi, rânjet sigur; săritor, spiritual, niciodată arogant.',
      'ct.m.brief.ex.3.t': 'Robot ajutător',
      'ct.m.brief.ex.3.b': 'Un robot mic și rotunjit în culorile brandului, un singur ochi luminos, antenă moale; calm, precis, în secret amuzant.',
      'ct.note.ex.1.t': 'Dimineață',
      'ct.note.ex.1.b': 'lumină de dimineață, atmosferă calmă, produsul în centru',
      'ct.note.ex.2.t': 'Sărbătoare',
      'ct.note.ex.2.b': 'confetti și culori calde, mascota sărbătorind, jucăuș',
      'ct.note.ex.3.t': 'Minimal',
      'ct.note.ex.3.b': 'culori plate, mult spațiu alb, un singur obiect',
'ct.nav': 'Desen animat', 'ct.title': 'Stil desen animat',
      'ct.sub': 'Redesenează oricare dintre imaginile tale ca desen animat — nouă stiluri, cu produsul și textul păstrate — și ține o mascotă originală pentru brandul tău, care poate apărea în orice imagine.',
      'ct.tab.still': 'Imagine desen animat', 'ct.tab.mascots': 'Mascote',
      'ct.brand': 'Brand', 'ct.source': 'Imaginea ta', 'ct.pick': 'Alege o imagine (PNG, JPEG sau WebP, până la 10 MB)',
      'ct.replace': 'Alege altă imagine', 'ct.uploading': 'Se încarcă…',
      'ct.style': 'Stil', 'ct.style.flat': 'Vector plat', 'ct.style.comic': 'Bandă desenată', 'ct.style.anime': 'Anime',
      'ct.style.clay': 'Plastilină', 'ct.style.watercolour': 'Acuarelă', 'ct.style.pixel': 'Pixel art',
      'ct.style.toon3d': 'Animație 3D', 'ct.style.sticker': 'Abțibild', 'ct.style.storybook': 'Carte de povești',
      'ct.note': 'Notă pentru motor (opțional)', 'ct.note.ph': 'ex. păstrează cana roșie, adaugă un cer însorit',
      'ct.aspect': 'Format', 'ct.aspect.same': 'Ca imaginea', 'ct.mascot': 'Adaugă o mascotă', 'ct.mascot.none': 'Fără mascotă',
      'ct.cost': 'Această imagine rezervă {n} credite.',
      'ct.trial': 'Plan Free: {u} din {t} imagini de probă folosite — ele poartă un filigran.',
      'ct.trial.over': 'Cele {t} imagini de probă sunt folosite. Treci la un plan superior din Facturare pentru a continua.',
      'ct.make': 'Desenează', 'ct.making': 'Se pornește…', 'ct.queued': 'În coadă — motorul pornește în curând.', 'ct.working': 'Se desenează…',
      'ct.need.image': 'Alege mai întâi o imagine.', 'ct.badImage': 'Fișierul nu este o imagine PNG, JPEG sau WebP.',
      'ct.tooBigImage': 'Imaginea depășește 10 MB.',
      'ct.notInPlan': 'Stilul desen animat nu este inclus în planul tău. Treci la un plan superior din Facturare pentru a-l folosi.',
      'ct.unavailable': 'Stilul desen animat nu este disponibil momentan.',
      'ct.blocked': 'Scutul de conformitate a blocat acest text. Schimbă formularea și încearcă din nou:',
      'ct.results': 'Rezultat', 'ct.open': 'Deschide', 'ct.download': 'Descarcă', 'ct.recent': 'Imagini recente',
      'ct.empty': 'Nicio imagine desen animat încă. Rezultatele apar aici și în galerie.', 'ct.hide': 'Ascunde',
      'ct.st.queued': 'în coadă', 'ct.st.running': 'se desenează', 'ct.st.ready': 'gata', 'ct.st.failed': 'eșuat',
      'ct.credits': '{n} credite', 'ct.ai': 'Generat cu AI · marcat în fișier', 'ct.watermarked': 'Cu filigran (plan Free)',
      'ct.failed': 'Imaginea a eșuat: {e}',
      'ct.m.title': 'Mascotele brandului',
      'ct.m.sub': 'Un personaj original pe care brandul tău îl păstrează: o imagine de bază plus {p} ipostaze, desenate o singură dată pentru {n} credite. Pune-l în orice imagine desen animat.',
      'ct.m.limit': 'Planul tău păstrează până la {n} pe brand.', 'ct.m.limitAll': 'Fără un număr fix pe brand (utilizare rezonabilă).',
      'ct.m.notInPlan': 'Mascotele nu sunt incluse în planul tău. Treci la un plan superior din Facturare pentru a păstra una.',
      'ct.m.unavailable': 'Mascotele nu sunt disponibile momentan.',
      'ct.m.name': 'Nume', 'ct.m.name.ph': 'ex. Pip', 'ct.m.brief': 'Descrie mascota',
      'ct.m.brief.ph': 'ex. o vulpe portocalie veselă cu fular albastru, ochi mari și rotunzi',
      'ct.m.own': 'Desenul tău (opțional)', 'ct.m.own.pick': 'Alege o imagine a unei mascote pe care o ai deja',
      'ct.m.look': 'Aspect', 'ct.m.look.Fiction': 'Ilustrat', 'ct.m.look.Auto': 'Lasă motorul să decidă',
      'ct.m.go': 'Creează mascota ({n} credite)', 'ct.m.need.brief': 'Descrie mascota în câteva cuvinte.',
      'ct.m.list': 'Mascotele tale', 'ct.m.empty': 'Nicio mascotă încă.', 'ct.m.ref': 'Imagine de referință',
      'ct.m.useRef': 'Folosește ca referință', 'ct.m.remove': 'Elimină', 'ct.m.save': 'Salvează', 'ct.m.ownBase': 'din desenul tău',
      'ct.m.sheet': '{n} imagini', 'ct.m.failed': 'Mascota a eșuat: {e}',
      'ct.how.title': 'Cum folosești', 'ct.how.show': 'Arată pașii', 'ct.how.hide': 'Ascunde pașii',
      'ct.how.s1': 'Alege brandul și pune o imagine cu produsul sau scena ta (PNG, JPEG sau WebP).',
      'ct.how.s2': 'Alege un stil; adaugă o mascotă a brandului dacă o vrei în imagine.',
      'ct.how.s3': 'Descrie gagul sau scena într-o singură linie, în notă (opțional).',
      'ct.how.s4': 'Desenează una sau două imagini și păstrează-o pe cea mai bună — descarcă-o sau du-o în Videoclipuri ca imagine statică, pentru a o anima.',
      'ct.how.cost': 'O imagine rezervă {n} credite; o mascotă se desenează o singură dată pentru {m} credite.',
      'ct.lb.label': 'Previzualizare imagine', 'ct.lb.prev': 'Imaginea anterioară', 'ct.lb.next': 'Imaginea următoare', 'ct.lb.close': 'Închide',
      'ct.lb.count': '{i} din {n}', 'ct.lb.hint': 'Esc închide · săgețile trec de la o imagine la alta'
    },
    el: {
      'ct.brand.h': 'Η μάρκα στην οποία ανήκουν οι εικόνες ή η μασκότ. Χρώματα και λογότυπο έρχονται από το κιτ της.',
      'ct.source.h': 'Η εικόνα προς επανασχεδίαση: φωτογραφία προϊόντος, σκηνή ή πορτρέτο. Η σύνθεση διατηρείται· το στιλ αλλάζει.',
      'ct.style.h': 'Το στιλ σχεδίου: flat, κόμικ, ακουαρέλα, anime, pixel… Διαλέξτε ένα και κρατήστε το σε όλη την καμπάνια, ώστε η σειρά να μοιάζει σχεδιασμένη από ένα χέρι.',
      'ct.aspect.h': 'Το κάδρο των εικόνων. 1:1 για feed, 4:5 για Instagram, 9:16 για stories.',
      'ct.mascot.h': 'Χρησιμοποιήστε αποθηκευμένη μασκότ σε αυτές τις εικόνες, ώστε ο ίδιος χαρακτήρας να εμφανίζεται σε κάθε εικόνα.',
      'ct.note.h': 'Προαιρετική κατεύθυνση για τον καλλιτέχνη: διάθεση, ώρα της ημέρας, τι να τονίσει, τι να παραλείψει. Μία γραμμή.',
      'ct.m.name.h': 'Το όνομα της μασκότ, για λεζάντες και για να την ξαναβρίσκετε. Σύντομο και φιλικό.',
      'ct.m.brief.h': 'Περιγράψτε τον χαρακτήρα: είδος, ηλικία, ντύσιμο, προσωπικότητα, μία χαρακτηριστική λεπτομέρεια. Παράδειγμα: «μια χαρούμενη πορτοκαλί αλεπού με πλεκτό κασκόλ, πάντα με ένα μικρό σημειωματάριο.»',
      'ct.m.look.h': 'Το στιλ σχεδίου της μασκότ. Κρατήστε το ίδιο με τις εικόνες καρτούν σας ώστε να ταιριάζουν.',
      'ct.m.own.h': 'Επιβεβαιώστε ότι ο χαρακτήρας σάς ανήκει ή έχετε δικαίωμα χρήσης. Χαρακτήρες από ταινίες, παιχνίδια ή άλλες μάρκες δεν μπορούν να δημιουργηθούν.',
      'ct.m.brief.ex.1.t': 'Φιλικό ζώο',
      'ct.m.brief.ex.1.b': 'Μια χαρούμενη πορτοκαλί αλεπού με πλεκτό κασκόλ, στρογγυλά γυαλιά, πάντα με ένα μικρό σημειωματάριο· περίεργη, ευγενική, λίγο αδέξια.',
      'ct.m.brief.ex.2.t': 'Χαρακτήρας-προϊόν',
      'ct.m.brief.ex.2.b': 'Το [προϊόν] μας με πρόσωπο και μικρά χέρια, μεγάλα εκφραστικά μάτια, σίγουρο χαμόγελο· εξυπηρετικό, πνευματώδες, ποτέ αλαζονικό.',
      'ct.m.brief.ex.3.t': 'Ρομπότ βοηθός',
      'ct.m.brief.ex.3.b': 'Ένα μικρό στρογγυλεμένο ρομπότ στα χρώματα της μάρκας, ένα μόνο φωτεινό μάτι, μαλακή κεραία· ήρεμο, ακριβές, κρυφά αστείο.',
      'ct.note.ex.1.t': 'Πρωί',
      'ct.note.ex.1.b': 'πρωινό φως, ήρεμη διάθεση, το προϊόν στο κέντρο',
      'ct.note.ex.2.t': 'Γιορτή',
      'ct.note.ex.2.b': 'κομφετί και ζεστά χρώματα, η μασκότ γιορτάζει, παιχνιδιάρικο',
      'ct.note.ex.3.t': 'Μινιμαλ',
      'ct.note.ex.3.b': 'επίπεδα χρώματα, πολύς λευκός χώρος, ένα μόνο αντικείμενο',
'ct.nav': 'Καρτούν', 'ct.title': 'Στιλ καρτούν',
      'ct.sub': 'Ξανασχεδιάστε οποιαδήποτε εικόνα σας ως καρτούν — εννέα στιλ, με το προϊόν και το κείμενο όπως είναι — και κρατήστε μια πρωτότυπη μασκότ για τη μάρκα σας που μπορεί να μπει σε κάθε εικόνα.',
      'ct.tab.still': 'Εικόνα καρτούν', 'ct.tab.mascots': 'Μασκότ',
      'ct.brand': 'Μάρκα', 'ct.source': 'Η εικόνα σας', 'ct.pick': 'Επιλέξτε εικόνα (PNG, JPEG ή WebP, έως 10 MB)',
      'ct.replace': 'Επιλέξτε άλλη εικόνα', 'ct.uploading': 'Ανέβασμα…',
      'ct.style': 'Στιλ', 'ct.style.flat': 'Επίπεδο διάνυσμα', 'ct.style.comic': 'Κόμικ', 'ct.style.anime': 'Άνιμε',
      'ct.style.clay': 'Πλαστελίνη', 'ct.style.watercolour': 'Ακουαρέλα', 'ct.style.pixel': 'Pixel art',
      'ct.style.toon3d': 'Κινούμενα σχέδια 3D', 'ct.style.sticker': 'Αυτοκόλλητο', 'ct.style.storybook': 'Παραμύθι',
      'ct.note': 'Σημείωση για τη μηχανή (προαιρετικό)', 'ct.note.ph': 'π.χ. κρατήστε την κούπα κόκκινη, προσθέστε ηλιόλουστο ουρανό',
      'ct.aspect': 'Μορφή', 'ct.aspect.same': 'Όπως η εικόνα', 'ct.mascot': 'Προσθήκη μασκότ', 'ct.mascot.none': 'Χωρίς μασκότ',
      'ct.cost': 'Αυτή η εικόνα κρατά {n} μονάδες.',
      'ct.trial': 'Πλάνο Free: {u} από {t} δοκιμαστικές εικόνες χρησιμοποιήθηκαν — φέρουν υδατογράφημα.',
      'ct.trial.over': 'Οι {t} δοκιμαστικές εικόνες σας χρησιμοποιήθηκαν. Αναβαθμίστε από τη Χρέωση για να συνεχίσετε.',
      'ct.make': 'Σχεδίαση', 'ct.making': 'Εκκίνηση…', 'ct.queued': 'Στην ουρά — η μηχανή ξεκινά σύντομα.', 'ct.working': 'Σχεδιάζεται…',
      'ct.need.image': 'Επιλέξτε πρώτα μια εικόνα.', 'ct.badImage': 'Το αρχείο δεν είναι εικόνα PNG, JPEG ή WebP.',
      'ct.tooBigImage': 'Η εικόνα ξεπερνά τα 10 MB.',
      'ct.notInPlan': 'Το στιλ καρτούν δεν περιλαμβάνεται στο πλάνο σας. Αναβαθμίστε από τη Χρέωση για να το χρησιμοποιήσετε.',
      'ct.unavailable': 'Το στιλ καρτούν δεν είναι διαθέσιμο αυτή τη στιγμή.',
      'ct.blocked': 'Η ασπίδα συμμόρφωσης μπλόκαρε αυτό το κείμενο. Αλλάξτε τη διατύπωση και δοκιμάστε ξανά:',
      'ct.results': 'Αποτέλεσμα', 'ct.open': 'Άνοιγμα', 'ct.download': 'Λήψη', 'ct.recent': 'Πρόσφατες εικόνες',
      'ct.empty': 'Καμία εικόνα καρτούν ακόμη. Τα αποτελέσματα εμφανίζονται εδώ και στη συλλογή σας.', 'ct.hide': 'Απόκρυψη',
      'ct.st.queued': 'σε ουρά', 'ct.st.running': 'σχεδιάζεται', 'ct.st.ready': 'έτοιμο', 'ct.st.failed': 'απέτυχε',
      'ct.credits': '{n} μονάδες', 'ct.ai': 'Δημιουργήθηκε με AI · σημασμένο στο αρχείο', 'ct.watermarked': 'Με υδατογράφημα (πλάνο Free)',
      'ct.failed': 'Η εικόνα απέτυχε: {e}',
      'ct.m.title': 'Μασκότ της μάρκας',
      'ct.m.sub': 'Ένας πρωτότυπος χαρακτήρας που κρατά η μάρκα σας: μια βασική εικόνα συν {p} πόζες, σχεδιασμένες μία φορά για {n} μονάδες. Βάλτε τον σε οποιαδήποτε εικόνα καρτούν.',
      'ct.m.limit': 'Το πλάνο σας κρατά έως {n} ανά μάρκα.', 'ct.m.limitAll': 'Χωρίς σταθερό αριθμό ανά μάρκα (εύλογη χρήση).',
      'ct.m.notInPlan': 'Οι μασκότ δεν περιλαμβάνονται στο πλάνο σας. Αναβαθμίστε από τη Χρέωση για να κρατήσετε μία.',
      'ct.m.unavailable': 'Οι μασκότ δεν είναι διαθέσιμες αυτή τη στιγμή.',
      'ct.m.name': 'Όνομα', 'ct.m.name.ph': 'π.χ. Πιπ', 'ct.m.brief': 'Περιγράψτε τη μασκότ',
      'ct.m.brief.ph': 'π.χ. μια χαρούμενη πορτοκαλί αλεπού με μπλε κασκόλ, μεγάλα στρογγυλά μάτια',
      'ct.m.own': 'Το δικό σας σχέδιο (προαιρετικό)', 'ct.m.own.pick': 'Επιλέξτε εικόνα μιας μασκότ που ήδη έχετε',
      'ct.m.look': 'Εμφάνιση', 'ct.m.look.Fiction': 'Εικονογραφημένη', 'ct.m.look.Auto': 'Αφήστε τη μηχανή να αποφασίσει',
      'ct.m.go': 'Δημιουργία μασκότ ({n} μονάδες)', 'ct.m.need.brief': 'Περιγράψτε τη μασκότ με λίγα λόγια.',
      'ct.m.list': 'Οι μασκότ σας', 'ct.m.empty': 'Καμία μασκότ ακόμη.', 'ct.m.ref': 'Εικόνα αναφοράς',
      'ct.m.useRef': 'Χρήση ως αναφορά', 'ct.m.remove': 'Αφαίρεση', 'ct.m.save': 'Αποθήκευση', 'ct.m.ownBase': 'από το σχέδιό σας',
      'ct.m.sheet': '{n} εικόνες', 'ct.m.failed': 'Η μασκότ απέτυχε: {e}',
      'ct.how.title': 'Πώς να το χρησιμοποιήσετε', 'ct.how.show': 'Εμφάνιση βημάτων', 'ct.how.hide': 'Απόκρυψη βημάτων',
      'ct.how.s1': 'Επιλέξτε τη μάρκα και ανεβάστε μια εικόνα του προϊόντος ή της σκηνής σας (PNG, JPEG ή WebP).',
      'ct.how.s2': 'Διαλέξτε ένα στιλ· προσθέστε μια μασκότ της μάρκας αν τη θέλετε στην εικόνα.',
      'ct.how.s3': 'Περιγράψτε το αστείο ή τη σκηνή σε μία γραμμή, στη σημείωση (προαιρετικό).',
      'ct.how.s4': 'Σχεδιάστε μία ή δύο εικόνες και κρατήστε την καλύτερη — κατεβάστε την ή μεταφέρετέ την στα Βίντεο ως στατική εικόνα για να της δώσετε κίνηση.',
      'ct.how.cost': 'Μια εικόνα κρατά {n} μονάδες· μια μασκότ σχεδιάζεται μία φορά για {m} μονάδες.',
      'ct.lb.label': 'Προεπισκόπηση εικόνας', 'ct.lb.prev': 'Προηγούμενη εικόνα', 'ct.lb.next': 'Επόμενη εικόνα', 'ct.lb.close': 'Κλείσιμο',
      'ct.lb.count': '{i} από {n}', 'ct.lb.hint': 'Το Esc κλείνει · τα βελάκια αλλάζουν εικόνα'
    },
    fr: {
      'ct.brand.h': 'La marque à laquelle appartiennent les images ou la mascotte. Couleurs et logo viennent de son kit.',
      'ct.source.h': 'L’image à redessiner : photo produit, scène ou portrait. La composition est gardée ; le style change.',
      'ct.style.h': 'Le style de dessin : flat, BD, aquarelle, anime, pixel… Choisissez-en un et gardez-le sur toute la campagne, pour que la série semble dessinée d’une seule main.',
      'ct.aspect.h': 'Le cadre des images. 1:1 pour les fils, 4:5 pour Instagram, 9:16 pour les stories.',
      'ct.mascot.h': 'Utilisez une mascotte enregistrée dans ces images pour que le même personnage apparaisse sur chacune.',
      'ct.note.h': 'Indication facultative pour l’artiste : ambiance, moment de la journée, ce qu’il faut souligner, ce qu’il faut laisser. Une ligne.',
      'ct.m.name.h': 'Le nom de la mascotte, utilisé dans les légendes et pour la retrouver. Court et sympathique.',
      'ct.m.brief.h': 'Décrivez le personnage : espèce ou type, âge, tenue, caractère, un détail signature. Exemple : « un renard orange joyeux en écharpe tricotée, toujours avec un petit carnet. »',
      'ct.m.look.h': 'Le style de dessin de la mascotte. Gardez le même que vos images cartoon pour qu’ils s’accordent.',
      'ct.m.own.h': 'Confirmez que ce personnage vous appartient ou que vous avez le droit de l’utiliser. Les personnages de films, de jeux ou d’autres marques ne peuvent pas être créés.',
      'ct.m.brief.ex.1.t': 'Animal sympathique',
      'ct.m.brief.ex.1.b': 'Un renard orange joyeux en écharpe tricotée, lunettes rondes, toujours avec un petit carnet ; curieux, gentil, un peu maladroit.',
      'ct.m.brief.ex.2.t': 'Personnage produit',
      'ct.m.brief.ex.2.b': 'Notre [produit] avec un visage et de petits bras, de grands yeux expressifs, un sourire assuré ; serviable, spirituel, jamais suffisant.',
      'ct.m.brief.ex.3.t': 'Robot assistant',
      'ct.m.brief.ex.3.b': 'Un petit robot arrondi aux couleurs de la marque, un seul œil lumineux, une antenne souple ; calme, précis, secrètement drôle.',
      'ct.note.ex.1.t': 'Matin',
      'ct.note.ex.1.b': 'lumière du matin, ambiance calme, le produit au centre',
      'ct.note.ex.2.t': 'Fête',
      'ct.note.ex.2.b': 'confettis et couleurs chaudes, la mascotte qui fête, ludique',
      'ct.note.ex.3.t': 'Minimal',
      'ct.note.ex.3.b': 'couleurs plates, beaucoup d’espace blanc, un seul objet',
'ct.nav': 'Dessin animé', 'ct.title': 'Style dessin animé',
      'ct.sub': 'Redessinez n’importe laquelle de vos images en dessin animé — neuf styles, votre produit et votre texte conservés — et gardez une mascotte originale pour votre marque, prête à rejoindre chaque image.',
      'ct.tab.still': 'Visuel dessin animé', 'ct.tab.mascots': 'Mascottes',
      'ct.brand': 'Marque', 'ct.source': 'Votre image', 'ct.pick': 'Choisir une image (PNG, JPEG ou WebP, 10 Mo max)',
      'ct.replace': 'Choisir une autre image', 'ct.uploading': 'Envoi…',
      'ct.style': 'Style', 'ct.style.flat': 'Vectoriel plat', 'ct.style.comic': 'Bande dessinée', 'ct.style.anime': 'Anime',
      'ct.style.clay': 'Pâte à modeler', 'ct.style.watercolour': 'Aquarelle', 'ct.style.pixel': 'Pixel art',
      'ct.style.toon3d': 'Animation 3D', 'ct.style.sticker': 'Autocollant', 'ct.style.storybook': 'Livre d’images',
      'ct.note': 'Note pour le moteur (facultatif)', 'ct.note.ph': 'ex. garder la tasse rouge, ajouter un ciel ensoleillé',
      'ct.aspect': 'Format', 'ct.aspect.same': 'Comme l’image', 'ct.mascot': 'Ajouter une mascotte', 'ct.mascot.none': 'Sans mascotte',
      'ct.cost': 'Ce visuel réserve {n} crédits.',
      'ct.trial': 'Offre Free : {u} visuels d’essai sur {t} utilisés — ils portent un filigrane.',
      'ct.trial.over': 'Vos {t} visuels d’essai sont utilisés. Passez à une offre supérieure dans Facturation pour continuer.',
      'ct.make': 'Dessiner', 'ct.making': 'Démarrage…', 'ct.queued': 'En file — le moteur démarre bientôt.', 'ct.working': 'Dessin en cours…',
      'ct.need.image': 'Choisissez d’abord une image.', 'ct.badImage': 'Ce fichier n’est pas une image PNG, JPEG ou WebP.',
      'ct.tooBigImage': 'L’image dépasse 10 Mo.',
      'ct.notInPlan': 'Le style dessin animé n’est pas inclus dans votre offre. Passez à une offre supérieure dans Facturation pour l’utiliser.',
      'ct.unavailable': 'Le style dessin animé n’est pas disponible pour le moment.',
      'ct.blocked': 'Le bouclier de conformité a bloqué ce texte. Modifiez la formulation et réessayez :',
      'ct.results': 'Résultat', 'ct.open': 'Ouvrir', 'ct.download': 'Télécharger', 'ct.recent': 'Visuels récents',
      'ct.empty': 'Aucun visuel dessin animé pour l’instant. Les résultats apparaissent ici et dans votre galerie.', 'ct.hide': 'Masquer',
      'ct.st.queued': 'en file', 'ct.st.running': 'dessin', 'ct.st.ready': 'prêt', 'ct.st.failed': 'échec',
      'ct.credits': '{n} crédits', 'ct.ai': 'Généré par IA · marqué dans le fichier', 'ct.watermarked': 'Filigrané (offre Free)',
      'ct.failed': 'Le visuel a échoué : {e}',
      'ct.m.title': 'Mascottes de la marque',
      'ct.m.sub': 'Un personnage original que votre marque conserve : une image de base plus {p} poses, dessinées une seule fois pour {n} crédits. Placez-le dans n’importe quel visuel dessin animé.',
      'ct.m.limit': 'Votre offre en conserve jusqu’à {n} par marque.', 'ct.m.limitAll': 'Sans nombre fixe par marque (usage raisonnable).',
      'ct.m.notInPlan': 'Les mascottes ne sont pas incluses dans votre offre. Passez à une offre supérieure dans Facturation pour en garder une.',
      'ct.m.unavailable': 'Les mascottes ne sont pas disponibles pour le moment.',
      'ct.m.name': 'Nom', 'ct.m.name.ph': 'ex. Pip', 'ct.m.brief': 'Décrivez la mascotte',
      'ct.m.brief.ph': 'ex. un renard orange joyeux avec une écharpe bleue, de grands yeux ronds',
      'ct.m.own': 'Votre propre dessin (facultatif)', 'ct.m.own.pick': 'Choisir une image d’une mascotte que vous avez déjà',
      'ct.m.look': 'Rendu', 'ct.m.look.Fiction': 'Illustré', 'ct.m.look.Auto': 'Laisser le moteur décider',
      'ct.m.go': 'Créer la mascotte ({n} crédits)', 'ct.m.need.brief': 'Décrivez la mascotte en quelques mots.',
      'ct.m.list': 'Vos mascottes', 'ct.m.empty': 'Aucune mascotte pour l’instant.', 'ct.m.ref': 'Image de référence',
      'ct.m.useRef': 'Utiliser comme référence', 'ct.m.remove': 'Retirer', 'ct.m.save': 'Enregistrer', 'ct.m.ownBase': 'd’après votre dessin',
      'ct.m.sheet': '{n} images', 'ct.m.failed': 'La mascotte a échoué : {e}',
      'ct.how.title': 'Mode d’emploi', 'ct.how.show': 'Afficher les étapes', 'ct.how.hide': 'Masquer les étapes',
      'ct.how.s1': 'Choisissez la marque et déposez une image de votre produit ou de votre scène (PNG, JPEG ou WebP).',
      'ct.how.s2': 'Choisissez un style ; ajoutez une mascotte de la marque si vous la voulez dans l’image.',
      'ct.how.s3': 'Décrivez le gag ou la scène en une ligne, dans la note (facultatif).',
      'ct.how.s4': 'Dessinez un ou deux visuels et gardez le meilleur — téléchargez-le ou apportez-le dans Vidéos comme image fixe pour l’animer.',
      'ct.how.cost': 'Un visuel réserve {n} crédits ; une mascotte est dessinée une seule fois pour {m} crédits.',
      'ct.lb.label': 'Aperçu du visuel', 'ct.lb.prev': 'Visuel précédent', 'ct.lb.next': 'Visuel suivant', 'ct.lb.close': 'Fermer',
      'ct.lb.count': '{i} sur {n}', 'ct.lb.hint': 'Échap ferme · les flèches passent d’un visuel à l’autre'
    },
    de: {
      'ct.brand.h': 'Die Marke, zu der die Bilder oder das Maskottchen gehören. Farben und Logo kommen aus ihrem Kit.',
      'ct.source.h': 'Das Bild, das neu gezeichnet wird: ein Produktfoto, eine Szene oder ein Porträt. Die Komposition bleibt; der Stil ändert sich.',
      'ct.style.h': 'Der Zeichenstil: flat, Comic, Aquarell, Anime, Pixel … Einen wählen und für die ganze Kampagne behalten, damit die Serie wie aus einer Hand wirkt.',
      'ct.aspect.h': 'Das Format der Bilder. 1:1 für Feeds, 4:5 für Instagram, 9:16 für Stories.',
      'ct.mascot.h': 'Ein gespeichertes Maskottchen in diesen Bildern verwenden, damit dieselbe Figur auf jedem Bild erscheint.',
      'ct.note.h': 'Optionale Regieanweisung für die Zeichnerin: Stimmung, Tageszeit, was zu betonen und was wegzulassen ist. Eine Zeile.',
      'ct.m.name.h': 'Der Name des Maskottchens, für Bildunterschriften und zum Wiederfinden. Kurz und freundlich.',
      'ct.m.brief.h': 'Beschreiben Sie die Figur: Art, Alter, Kleidung, Charakter, ein Erkennungsmerkmal. Beispiel: „ein fröhlicher orangefarbener Fuchs mit Strickschal, immer mit einem kleinen Notizbuch.“',
      'ct.m.look.h': 'Der Zeichenstil des Maskottchens. Gleich wie bei Ihren Cartoon-Bildern halten, damit beides zusammenpasst.',
      'ct.m.own.h': 'Bestätigen Sie, dass diese Figur Ihnen gehört oder Sie sie nutzen dürfen. Figuren aus Filmen, Spielen oder von anderen Marken können nicht erstellt werden.',
      'ct.m.brief.ex.1.t': 'Freundliches Tier',
      'ct.m.brief.ex.1.b': 'Ein fröhlicher orangefarbener Fuchs mit Strickschal, runder Brille, immer mit einem kleinen Notizbuch; neugierig, freundlich, ein bisschen tollpatschig.',
      'ct.m.brief.ex.2.t': 'Produktfigur',
      'ct.m.brief.ex.2.b': 'Unser [Produkt] mit Gesicht und kleinen Armen, große ausdrucksstarke Augen, selbstbewusstes Grinsen; hilfsbereit, witzig, nie überheblich.',
      'ct.m.brief.ex.3.t': 'Roboter-Helfer',
      'ct.m.brief.ex.3.b': 'Ein kleiner, rundlicher Roboter in den Markenfarben, ein einzelnes leuchtendes Auge, weiche Antenne; ruhig, präzise, heimlich komisch.',
      'ct.note.ex.1.t': 'Morgen',
      'ct.note.ex.1.b': 'Morgenlicht, ruhige Stimmung, das Produkt in der Mitte',
      'ct.note.ex.2.t': 'Feier',
      'ct.note.ex.2.b': 'Konfetti und warme Farben, das Maskottchen feiert, verspielt',
      'ct.note.ex.3.t': 'Minimal',
      'ct.note.ex.3.b': 'flache Farben, viel Weißraum, nur ein Objekt',
'ct.nav': 'Cartoon', 'ct.title': 'Cartoon-Stil',
      'ct.sub': 'Zeichnen Sie jedes Ihrer Bilder als Cartoon neu — neun Looks, Ihr Produkt und Ihr Text bleiben wie sie sind — und halten Sie ein eigenes Maskottchen für Ihre Marke bereit, das in jedes Bild passt.',
      'ct.tab.still': 'Cartoon-Bild', 'ct.tab.mascots': 'Maskottchen',
      'ct.brand': 'Marke', 'ct.source': 'Ihr Bild', 'ct.pick': 'Bild wählen (PNG, JPEG oder WebP, bis 10 MB)',
      'ct.replace': 'Anderes Bild wählen', 'ct.uploading': 'Wird hochgeladen…',
      'ct.style': 'Look', 'ct.style.flat': 'Flache Vektorgrafik', 'ct.style.comic': 'Comic', 'ct.style.anime': 'Anime',
      'ct.style.clay': 'Knetanimation', 'ct.style.watercolour': 'Aquarell', 'ct.style.pixel': 'Pixel-Art',
      'ct.style.toon3d': '3D-Animation', 'ct.style.sticker': 'Sticker', 'ct.style.storybook': 'Bilderbuch',
      'ct.note': 'Hinweis für die Engine (optional)', 'ct.note.ph': 'z. B. die Tasse rot lassen, einen sonnigen Himmel ergänzen',
      'ct.aspect': 'Format', 'ct.aspect.same': 'Wie das Bild', 'ct.mascot': 'Maskottchen hinzufügen', 'ct.mascot.none': 'Kein Maskottchen',
      'ct.cost': 'Dieses Bild reserviert {n} Credits.',
      'ct.trial': 'Free-Plan: {u} von {t} Probebildern verwendet — sie tragen ein Wasserzeichen.',
      'ct.trial.over': 'Ihre {t} Probebilder sind verbraucht. Führen Sie unter Abrechnung ein Upgrade durch, um weiterzumachen.',
      'ct.make': 'Zeichnen', 'ct.making': 'Wird gestartet…', 'ct.queued': 'In der Warteschlange — die Engine startet gleich.', 'ct.working': 'Wird gezeichnet…',
      'ct.need.image': 'Wählen Sie zuerst ein Bild.', 'ct.badImage': 'Diese Datei ist kein PNG-, JPEG- oder WebP-Bild.',
      'ct.tooBigImage': 'Das Bild ist größer als 10 MB.',
      'ct.notInPlan': 'Der Cartoon-Stil ist in Ihrem Plan nicht enthalten. Führen Sie unter Abrechnung ein Upgrade durch, um ihn zu nutzen.',
      'ct.unavailable': 'Der Cartoon-Stil ist derzeit nicht verfügbar.',
      'ct.blocked': 'Der Compliance-Schutz hat diesen Text blockiert. Ändern Sie die Formulierung und versuchen Sie es erneut:',
      'ct.results': 'Ergebnis', 'ct.open': 'Öffnen', 'ct.download': 'Herunterladen', 'ct.recent': 'Letzte Bilder',
      'ct.empty': 'Noch keine Cartoon-Bilder. Ergebnisse erscheinen hier und in Ihrer Galerie.', 'ct.hide': 'Ausblenden',
      'ct.st.queued': 'wartet', 'ct.st.running': 'wird gezeichnet', 'ct.st.ready': 'fertig', 'ct.st.failed': 'fehlgeschlagen',
      'ct.credits': '{n} Credits', 'ct.ai': 'KI-generiert · in der Datei markiert', 'ct.watermarked': 'Mit Wasserzeichen (Free-Plan)',
      'ct.failed': 'Das Bild ist fehlgeschlagen: {e}',
      'ct.m.title': 'Maskottchen der Marke',
      'ct.m.sub': 'Eine eigene Figur, die Ihre Marke behält: ein Basisbild plus {p} Posen, einmalig gezeichnet für {n} Credits. Setzen Sie sie in jedes Cartoon-Bild.',
      'ct.m.limit': 'Ihr Plan behält bis zu {n} pro Marke.', 'ct.m.limitAll': 'Ohne feste Anzahl pro Marke (Fair Use).',
      'ct.m.notInPlan': 'Maskottchen sind in Ihrem Plan nicht enthalten. Führen Sie unter Abrechnung ein Upgrade durch, um eines zu behalten.',
      'ct.m.unavailable': 'Maskottchen sind derzeit nicht verfügbar.',
      'ct.m.name': 'Name', 'ct.m.name.ph': 'z. B. Pip', 'ct.m.brief': 'Beschreiben Sie das Maskottchen',
      'ct.m.brief.ph': 'z. B. ein fröhlicher orangefarbener Fuchs mit blauem Schal, große runde Augen',
      'ct.m.own': 'Ihre eigene Zeichnung (optional)', 'ct.m.own.pick': 'Bild eines Maskottchens wählen, das Sie schon haben',
      'ct.m.look': 'Look', 'ct.m.look.Fiction': 'Illustriert', 'ct.m.look.Auto': 'Die Engine entscheiden lassen',
      'ct.m.go': 'Maskottchen erstellen ({n} Credits)', 'ct.m.need.brief': 'Beschreiben Sie das Maskottchen in wenigen Worten.',
      'ct.m.list': 'Ihre Maskottchen', 'ct.m.empty': 'Noch keine Maskottchen.', 'ct.m.ref': 'Referenzbild',
      'ct.m.useRef': 'Als Referenz verwenden', 'ct.m.remove': 'Entfernen', 'ct.m.save': 'Speichern', 'ct.m.ownBase': 'aus Ihrer Zeichnung',
      'ct.m.sheet': '{n} Bilder', 'ct.m.failed': 'Das Maskottchen ist fehlgeschlagen: {e}',
      'ct.how.title': 'So geht’s', 'ct.how.show': 'Schritte anzeigen', 'ct.how.hide': 'Schritte ausblenden',
      'ct.how.s1': 'Wählen Sie die Marke und legen Sie ein Bild Ihres Produkts oder Ihrer Szene ab (PNG, JPEG oder WebP).',
      'ct.how.s2': 'Wählen Sie einen Look; fügen Sie ein Maskottchen der Marke hinzu, wenn es im Bild erscheinen soll.',
      'ct.how.s3': 'Beschreiben Sie den Gag oder die Szene in einer Zeile im Hinweis (optional).',
      'ct.how.s4': 'Zeichnen Sie ein oder zwei Bilder und behalten Sie das beste — laden Sie es herunter oder bringen Sie es als Standbild in Videos, um es zu animieren.',
      'ct.how.cost': 'Ein Bild reserviert {n} Credits; ein Maskottchen wird einmalig für {m} Credits gezeichnet.',
      'ct.lb.label': 'Bildvorschau', 'ct.lb.prev': 'Vorheriges Bild', 'ct.lb.next': 'Nächstes Bild', 'ct.lb.close': 'Schließen',
      'ct.lb.count': '{i} von {n}', 'ct.lb.hint': 'Esc schließt · Pfeiltasten wechseln das Bild'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });
  function T(k, vars) {
    var s = AP.t(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
  }
  if (!document.getElementById('ct-css')) {
    var css = document.createElement('link');
    css.id = 'ct-css'; css.rel = 'stylesheet'; css.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/cartoon.css') : '/static/cartoon.css';  // versioned URL
    document.head.appendChild(css);
  }

  var STYLES = ['flat', 'comic', 'anime', 'clay', 'watercolour', 'pixel', 'toon3d', 'sticker', 'storybook'];
  var ASPECTS = ['1:1', '4:5', '9:16', '16:9', '3:4', '4:3'];
  var IMG_MAX = 10 * 1024 * 1024;
  var CAT = null;          // GET /cartoon/runs .catalog (credits, styles, the trial, mascots)
  var S = { root: null, tab: 'still', brand: '', brands: [], mascots: [] };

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
    var lab = h('label', { cls: 'ct-lbl', text: T(key, vars) });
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
  function tag(cls, text) { return h('span', { cls: 'ct-tag ' + (cls || ''), text: text }); }
  function brandSlug() { return S.brand || (S.brands[0] && S.brands[0].slug) || ''; }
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
      if (!file) { reject(new Error(T('ct.need.image'))); return; }
      if (['image/png', 'image/jpeg', 'image/webp'].indexOf(file.type) < 0) { reject(new Error(T('ct.badImage'))); return; }
      if (file.size > IMG_MAX) { reject(new Error(T('ct.tooBigImage'))); return; }
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result || '')); };
      r.onerror = function () { reject(new Error(T('ct.badImage'))); };
      r.readAsDataURL(file);
    });
  }
  async function uploadImage(dataUrl) {
    var up = await AP.api('/media/upload', { method: 'POST', body: { image: dataUrl } });
    return up.id || up.image_id;
  }
  // a picture drop zone: a <label> around a hidden file input; resolves to the gallery id
  function dropZone(hintKey, onId) {
    var input = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp' });
    var preview = h('img', { alt: '' }); preview.style.display = 'none';
    var hint = h('div', { cls: 'ct-sub', text: T(hintKey) });
    var icon = uploadIcon();
    var drop = h('label', { cls: 'ct-drop', tabindex: 0 }, [preview, icon, hint, input]);
    function show(src, text) {
      if (src) { preview.src = src; preview.style.display = 'block'; icon.style.display = 'none'; }
      else { preview.style.display = 'none'; icon.style.display = ''; }
      hint.textContent = text;
    }
    async function take(file) {
      try {
        onId('');
        var dataUrl = await readImage(file);
        show(dataUrl, T('ct.uploading'));
        onId(await uploadImage(dataUrl));
        show(dataUrl, T('ct.replace'));
      } catch (e) { AP.toast(e.message || T('ct.badImage'), true); show('', T(hintKey)); input.value = ''; }
    }
    input.addEventListener('change', function () { take(input.files && input.files[0]); });
    ['dragenter', 'dragover'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) take(f); });
    drop.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    return drop;
  }
  function issuesBox(issues) {
    var box = h('div', { cls: 'ct-issues' }, [h('b', { text: T('ct.blocked') })]);
    var ul = h('ul', {});
    (issues || []).forEach(function (i) { ul.appendChild(h('li', { text: String(i.message || i.id || '') })); });
    box.appendChild(ul);
    return box;
  }
  function progressBox() {
    var bar = h('i', {}); bar.style.width = '4%';
    var msg = h('div', { cls: 'ct-sub', text: T('ct.queued') });
    return { el: h('div', {}, [h('div', { cls: 'ct-bar' }, [bar]), msg]), bar: bar, msg: msg };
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
        box.msg.textContent = p.message || T('ct.working');
        if (j.status === 'succeeded' || j.status === 'failed') { clearInterval(timer); onDone(j); }
      } catch (e) { /* transient */ }
      busy = false;
    }, 3000);
    return timer;
  }
  async function load() {
    try {
      var d = await AP.api('/cartoon/runs?limit=12' + (brandSlug() ? '&brand=' + encodeURIComponent(brandSlug()) : ''), { quiet: true });
      if (d && d.catalog) CAT = d.catalog;
      S.mascots = (d && d.mascots) || [];
      return d || { runs: [] };
    } catch (e) { return { runs: [] }; }
  }
  function costText() {
    var c = CAT || {};
    var t = c.trial;
    if (t && t.total > 0) return t.used >= t.total ? T('ct.trial.over', { t: t.total }) : T('ct.trial', { u: t.used, t: t.total }) + ' ' + T('ct.cost', { n: c.credits == null ? 2 : c.credits });
    return T('ct.cost', { n: c.credits == null ? 2 : c.credits });
  }
  function brandSelect(onChange) {
    var brand = select(S.brands.map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), S.brand);
    brand.addEventListener('change', function () { S.brand = brand.value; onChange(); });
    return brand;
  }
  // the how-to card's open/closed state lives in memory for the session: no browser storage,
  // so the cookie notice stays exact (every stored key is listed on the legal pages)
  var prefs = {};
  function pref(key, value) {
    if (value === undefined) return Object.prototype.hasOwnProperty.call(prefs, key) ? prefs[key] : null;
    prefs[key] = value;
    return value;
  }

  // ---- how to use: four steps + what a still and a mascot cost (from the catalog) -------
  function howTo() {
    var c = CAT || {}, m = c.mascots || {};
    var open = pref('ct.howto') !== '0';
    var steps = h('ol', { cls: 'ct-steps' }, ['s1', 's2', 's3', 's4'].map(function (k) { return h('li', { text: T('ct.how.' + k) }); }));
    var cost = T('ct.how.cost', { n: c.credits == null ? 2 : c.credits, m: m.credits == null ? 4 : m.credits });
    var t = c.trial;
    if (t && t.total > 0) cost += ' ' + T('ct.trial', { u: t.used, t: t.total });
    var body = h('div', { cls: 'ct-how-body' }, [steps, h('div', { cls: 'ct-note', text: cost })]);
    var toggle = h('button', { cls: 'btn ghost sm', type: 'button' });
    function paint() {
      body.style.display = open ? '' : 'none';
      toggle.textContent = T(open ? 'ct.how.hide' : 'ct.how.show');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
    toggle.addEventListener('click', function () { open = !open; pref('ct.howto', open ? '1' : '0'); paint(); });
    paint();
    return h('div', { cls: 'ct-card ct-howto' }, [h('div', { cls: 'ct-how-head' }, [h('h2', { text: T('ct.how.title') }), toggle]), body]);
  }

  // ---- lightbox: one still full-screen with its caption; arrows walk the list ----------
  function stillSrc(run) { return AP.safeUrl(((run || {}).result || {}).url, 'img'); }
  function lightbox(runs, index) {
    var list = (runs || []).filter(stillSrc);
    if (!list.length) return;
    var i = Math.max(0, list.indexOf(runs[index]));
    var opener = document.activeElement;
    var img = h('img', { alt: '' });
    var cap = h('div', { cls: 'ct-lb-cap' });
    var count = h('span', { cls: 'ct-sub' });
    var dl = h('a', { cls: 'btn ghost sm', text: T('ct.download') });
    var prev = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.lb.prev') });
    var next = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.lb.next') });
    var close = h('button', { cls: 'btn pri sm', type: 'button', text: T('ct.lb.close') });
    var box = h('div', { cls: 'ct-lb-box' }, [img, cap,
      h('div', { cls: 'ct-lb-bar' }, [h('div', { cls: 'ct-row' }, [prev, count, next]), h('div', { cls: 'ct-row' }, [dl, close])]),
      h('div', { cls: 'ct-lb-hint', text: T('ct.lb.hint') })]);
    var ov = h('div', { cls: 'ct-lb', role: 'dialog', 'aria-modal': 'true', 'aria-label': T('ct.lb.label') }, [box]);
    function paint() {
      var run = list[i], src = stillSrc(run), style = T('ct.style.' + (run.style || 'flat'));
      img.src = src; img.alt = style;
      dl.href = src; dl.setAttribute('download', 'cartoon-' + String(run.id || 'still') + '.png');
      clear(cap);
      cap.appendChild(h('b', { text: style }));
      if (run.prompt) cap.appendChild(h('span', { cls: 'ct-sub', text: String(run.prompt).slice(0, 200) }));
      cap.appendChild(h('div', { cls: 'ct-row' }, [tag('ok', T('ct.credits', { n: run.credits == null ? 0 : run.credits })),
        run.watermark ? tag('', T('ct.watermarked')) : null, h('span', { cls: 'ct-sub', text: T('ct.ai') })]));
      count.textContent = T('ct.lb.count', { i: i + 1, n: list.length });
      prev.disabled = next.disabled = list.length < 2;
    }
    function go(d) { i = (i + d + list.length) % list.length; paint(); }
    function shut() {
      if (!ov.parentNode) return;
      ov.parentNode.removeChild(ov);
      document.removeEventListener('keydown', onKey);
      if (opener && opener.focus && document.body.contains(opener)) opener.focus();
    }
    function onKey(e) {
      if (e.key === 'Escape') { e.preventDefault(); shut(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); go(1); }
    }
    prev.addEventListener('click', function () { go(-1); });
    next.addEventListener('click', function () { go(1); });
    close.addEventListener('click', shut);
    ov.addEventListener('click', function (e) { if (e.target === ov) shut(); });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(ov);
    paint();
    close.focus();
    return ov;
  }
  // the picture itself is the button that opens the lightbox
  function thumbButton(img, runs, index) {
    var b = h('button', { cls: 'ct-thumb-btn', type: 'button', 'aria-label': T('ct.open') }, [img]);
    b.addEventListener('click', function () { lightbox(runs, index); });
    return b;
  }

  // ---- the still ------------------------------------------------------------
  function resultCard(run) {
    var card = h('div', { cls: 'ct-result' });
    var res = run.result || {};
    var src = AP.safeUrl(res.url, 'img');
    if (src) { var im = h('img', { alt: T('ct.style.' + (run.style || 'flat')) }); im.src = src; card.appendChild(thumbButton(im, [run], 0)); }
    var m = h('div', { cls: 'm' }, [tag(run.status === 'ready' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('ct.st.' + (run.status || 'queued'))),
      h('span', { cls: 'ct-sub', text: T('ct.credits', { n: run.credits == null ? 0 : run.credits }) })]);
    if (src) {
      var open = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.open') });
      open.addEventListener('click', function () { lightbox([run], 0); });
      m.appendChild(open);
      m.appendChild(h('a', { cls: 'btn ghost sm', href: src, download: 'cartoon-' + String(run.id || 'result') + '.png', text: T('ct.download') }));
    }
    if (run.status === 'ready') m.appendChild(h('span', { cls: 'ct-sub', text: T('ct.ai') }));
    if (run.watermark) m.appendChild(tag('', T('ct.watermarked')));
    if (run.error) m.appendChild(h('span', { cls: 'ct-sub bad', text: run.error }));
    card.appendChild(m);
    return card;
  }
  function stillForm(wrap) {
    var c = CAT || {};
    var card = h('div', { cls: 'ct-card' });
    if (c.in_plan === false) card.appendChild(h('div', { cls: 'ct-notice', text: T('ct.notInPlan') }));
    else if (c.available === false) card.appendChild(h('div', { cls: 'ct-notice', text: T('ct.unavailable') }));
    var f = { imageId: '', style: 'flat' };
    var zone = dropZone('ct.pick', function (id) { f.imageId = id; });
    var chips = h('div', { cls: 'ct-chips', role: 'radiogroup' });
    (c.styles || STYLES).forEach(function (id) {
      var b = h('button', { cls: 'ct-chip' + (id === f.style ? ' on' : ''), type: 'button', role: 'radio', text: T('ct.style.' + id) });
      b.dataset.style = id;
      b.addEventListener('click', function () {
        f.style = id;
        chips.querySelectorAll('button').forEach(function (x) { x.className = 'ct-chip' + (x.dataset.style === id ? ' on' : ''); x.setAttribute('aria-checked', x.dataset.style === id ? 'true' : 'false'); });
      });
      b.setAttribute('aria-checked', id === f.style ? 'true' : 'false');
      chips.appendChild(b);
    });
    var note = h('textarea', { cls: 'inp', rows: 2, maxlength: 600, placeholder: T('ct.note.ph') });
    var aspect = select([{ id: '', label: T('ct.aspect.same') }].concat((c.aspects || ASPECTS).map(function (a) { return { id: a, label: a }; })), '');
    var mascot = select([{ id: '', label: T('ct.mascot.none') }].concat(S.mascots.filter(function (m) { return m.brand === brandSlug(); })
      .map(function (m) { return { id: m.id, label: m.name || m.id }; })), '');
    var cost = h('div', { cls: 'ct-note', text: costText() });
    var out = h('div', {});
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('ct.make') });
    var over = !!(c.trial && c.trial.total > 0 && c.trial.used >= c.trial.total);
    go.disabled = c.in_plan === false || c.available === false || over;
    go.addEventListener('click', async function () {
      if (!f.imageId) { AP.toast(T('ct.need.image'), true); return; }
      go.disabled = true; go.textContent = T('ct.making');
      clear(out);
      var body = { brand: brandSlug(), image_id: f.imageId, style: f.style, prompt: (note.value || '').trim(), aspect: aspect.value,
        language: ((document.documentElement.lang || 'en').slice(0, 2) || 'en') };
      if (mascot.value) body.mascot_id = mascot.value;
      try {
        var r = await AP.api('/cartoon/stills', { method: 'POST', body: body, quiet: true });
        var box = progressBox();
        out.appendChild(box.el);
        watch(r.job_id, box, async function (j) {
          clear(out);
          var run = j.result || { status: 'failed', style: f.style, error: j.error, credits: 0 };
          if (j.status === 'failed') { run.status = 'failed'; run.error = run.error || j.error; AP.toast(T('ct.failed', { e: j.error || '' }), true); }
          out.appendChild(h('h2', { text: T('ct.results') }));
          out.appendChild(resultCard(run));
          await load(); cost.textContent = costText(); recent(wrap);
          var t = CAT && CAT.trial;
          if (t && t.total > 0 && t.used >= t.total) go.disabled = true;
        });
      } catch (e) {
        var d = e && e.data && e.data.detail;
        if (e && e.code === 'compliance_blocked' && d && d.issues) out.appendChild(issuesBox(d.issues));
        else if (e && e.code === 'not_in_plan') AP.toast(T('ct.notInPlan'), true);
        else if (e && e.code === 'cartoon_trial') { AP.toast(T('ct.trial.over', { t: (CAT && CAT.trial && CAT.trial.total) || 0 }), true); go.disabled = true; }
        else AP.toast((d && d.message) || (e && e.message) || T('ct.unavailable'), true);
      } finally { go.textContent = T('ct.make'); if (!go.disabled) go.disabled = c.in_plan === false || c.available === false; else if (!(CAT && CAT.trial && CAT.trial.total > 0 && CAT.trial.used >= CAT.trial.total)) go.disabled = c.in_plan === false || c.available === false; }
    });
    var brand = brandSelect(function () { show(S.tab); });
    var left = h('div', {}, [lbl('ct.source', zone)]);
    var right = h('div', {}, [lbl('ct.brand', brand), lbl('ct.style', chips), lbl('ct.note', note),
      h('div', { cls: 'ct-grid3' }, [lbl('ct.aspect', aspect), lbl('ct.mascot', mascot)]), cost]);
    card.appendChild(h('div', { cls: 'ct-grid' }, [left, right]));
    card.appendChild(h('div', { cls: 'ct-row' }, [go]));
    card.appendChild(out);
    return card;
  }
  var recentSeq = 0;
  async function recent(wrap) {
    var host = wrap.querySelector('.ct-recent');
    if (!host) { host = h('div', { cls: 'ct-card ct-recent' }); wrap.appendChild(host); }
    var seq = ++recentSeq;
    var data = await load();
    if (seq !== recentSeq || !document.body.contains(host)) return;
    clear(host);
    host.appendChild(h('h2', { text: T('ct.recent') }));
    var runs = (data && data.runs) || [];
    if (!runs.length) { host.appendChild(h('div', { cls: 'ct-sub', text: T('ct.empty') })); return; }
    var list = h('div', { cls: 'ct-runs' });
    runs.forEach(function (run, idx) {
      var row = h('div', { cls: 'ct-run' });
      var res = run.result || {};
      var src = AP.safeUrl(res.url, 'img');
      if (src) { var im = h('img', { alt: '' }); im.src = src; row.appendChild(thumbButton(im, runs, idx)); }
      else row.appendChild(h('div', { cls: 'ct-thumb' }));
      var open = src ? h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.open') }) : null;
      if (open) open.addEventListener('click', function () { lightbox(runs, idx); });
      var hide = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.hide') });
      hide.addEventListener('click', async function () {
        hide.disabled = true;
        try { await AP.api('/cartoon/runs/' + encodeURIComponent(run.id), { method: 'DELETE' }); recent(wrap); } catch (e) { hide.disabled = false; }
      });
      row.appendChild(h('div', { cls: 'ct-run-body' }, [h('b', { text: T('ct.style.' + (run.style || 'flat')) + (run.prompt ? ' · ' + run.prompt.slice(0, 120) : '') }),
        h('div', { cls: 'ct-row' }, [tag(run.status === 'ready' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('ct.st.' + (run.status || 'queued'))),
          h('span', { cls: 'ct-sub', text: T('ct.credits', { n: run.credits == null ? 0 : run.credits }) }),
          run.watermark ? tag('', T('ct.watermarked')) : null, open, hide])]));
      list.appendChild(row);
    });
    host.appendChild(list);
  }

  // ---- mascots -----------------------------------------------------------------
  function mascotCard(m, refresh) {
    var card = h('div', { cls: 'ct-mascot' });
    var sheet = h('div', { cls: 'ct-sheet' });
    (m.sheet || []).forEach(function (s) {
      var src = AP.safeUrl(s.url, 'img');
      if (!src) return;
      var b = h('button', { cls: 'ct-pose' + (s.image_id === m.chosen_image_id ? ' on' : ''), type: 'button', title: T('ct.m.useRef') });
      var im = h('img', { alt: '' }); im.src = src; b.appendChild(im);
      if (s.image_id === m.chosen_image_id) b.appendChild(h('span', { cls: 'ct-tag ok', text: T('ct.m.ref') }));
      b.addEventListener('click', async function () {
        try { await AP.api('/mascots/' + encodeURIComponent(m.id), { method: 'PATCH', body: { chosen_image_id: s.image_id } }); refresh(); } catch (e) { /* toast by api */ }
      });
      sheet.appendChild(b);
    });
    var name = h('input', { cls: 'inp', type: 'text', maxlength: 60, value: m.name || '', placeholder: T('ct.m.name.ph') });
    var save = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.m.save') });
    save.addEventListener('click', async function () {
      var n = (name.value || '').trim(); if (!n) return;
      save.disabled = true;
      try { await AP.api('/mascots/' + encodeURIComponent(m.id), { method: 'PATCH', body: { name: n } }); refresh(); } catch (e) { save.disabled = false; }
    });
    var remove = h('button', { cls: 'btn ghost sm', type: 'button', text: T('ct.m.remove') });
    remove.addEventListener('click', async function () {
      remove.disabled = true;
      try { await AP.api('/mascots/' + encodeURIComponent(m.id), { method: 'DELETE' }); refresh(); } catch (e) { remove.disabled = false; }
    });
    var meta = h('div', { cls: 'ct-row' }, [tag(m.status === 'ready' ? 'ok' : (m.status === 'failed' ? 'bad' : ''), T('ct.st.' + (m.status || 'queued'))),
      h('span', { cls: 'ct-sub', text: T('ct.credits', { n: m.credits == null ? 0 : m.credits }) }),
      h('span', { cls: 'ct-sub', text: T('ct.m.sheet', { n: (m.sheet || []).length }) + (m.own_base ? ' · ' + T('ct.m.ownBase') : '') })]);
    if (m.error) meta.appendChild(h('span', { cls: 'ct-sub bad', text: m.error }));
    card.appendChild(h('div', { cls: 'ct-mascot-head' }, [h('div', { cls: 'ct-row ct-name' }, [name, save]), remove]));
    card.appendChild(h('div', { cls: 'ct-sub', text: m.brief || '' }));
    card.appendChild(meta);
    if (sheet.childNodes.length) card.appendChild(sheet);
    if (m.status === 'queued' || m.status === 'running') {
      var box = progressBox(); card.appendChild(box.el);
      if (m.job_id) watch(m.job_id, box, function () { refresh(); });
    }
    return card;
  }
  function mascotsPanel(wrap) {
    var c = (CAT && CAT.mascots) || {};
    var panel = h('div', {});
    var form = h('div', { cls: 'ct-card' }, [h('h2', { text: T('ct.m.title') }),
      h('p', { cls: 'ct-sub', text: T('ct.m.sub', { p: c.poses == null ? 4 : c.poses, n: c.credits == null ? 4 : c.credits }) })]);
    if (c.in_plan === false) form.appendChild(h('div', { cls: 'ct-notice', text: T('ct.m.notInPlan') }));
    else if (c.available === false) form.appendChild(h('div', { cls: 'ct-notice', text: T('ct.m.unavailable') }));
    else form.appendChild(h('div', { cls: 'ct-note', text: c.limit_per_brand < 0 ? T('ct.m.limitAll') : T('ct.m.limit', { n: c.limit_per_brand || 0 }) }));
    var f = { imageId: '' };
    var zone = dropZone('ct.m.own.pick', function (id) { f.imageId = id; });
    var name = h('input', { cls: 'inp', type: 'text', maxlength: 60, placeholder: T('ct.m.name.ph') });
    var brief = h('textarea', { cls: 'inp', rows: 3, maxlength: 400, placeholder: T('ct.m.brief.ph') });
    var look = select((c.styles || ['Fiction', 'Auto']).map(function (s) { return { id: s, label: T('ct.m.look.' + s) }; }), 'Fiction');
    var out = h('div', {});
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('ct.m.go', { n: c.credits == null ? 4 : c.credits }) });
    go.disabled = c.in_plan === false || c.available === false;
    go.addEventListener('click', async function () {
      var b = (brief.value || '').trim();
      if (b.length < 8) { AP.toast(T('ct.m.need.brief'), true); return; }
      go.disabled = true; clear(out);
      var body = { brand: brandSlug(), name: (name.value || '').trim(), brief: b, style: look.value,
        language: ((document.documentElement.lang || 'en').slice(0, 2) || 'en') };
      if (f.imageId) body.image_id = f.imageId;
      try {
        var r = await AP.api('/mascots/cast', { method: 'POST', body: body, quiet: true });
        var box = progressBox(); out.appendChild(box.el);
        watch(r.job_id, box, function (j) {
          clear(out);
          if (j.status === 'failed') AP.toast(T('ct.m.failed', { e: j.error || '' }), true);
          listMascots(wrap);
        });
        listMascots(wrap);
      } catch (e) {
        var d = e && e.data && e.data.detail;
        if (e && e.code === 'compliance_blocked' && d && d.issues) out.appendChild(issuesBox(d.issues));
        else if (e && e.code === 'not_in_plan') AP.toast(T('ct.m.notInPlan'), true);
        else AP.toast((d && d.message) || (e && e.message) || T('ct.m.unavailable'), true);
      } finally { go.disabled = c.in_plan === false || c.available === false; }
    });
    var brand = brandSelect(function () { show(S.tab); });
    form.appendChild(h('div', { cls: 'ct-grid' }, [h('div', {}, [lbl('ct.m.own', zone)]),
      h('div', {}, [lbl('ct.brand', brand), lbl('ct.m.name', name), lbl('ct.m.brief', brief), lbl('ct.m.look', look)])]));
    form.appendChild(h('div', { cls: 'ct-row' }, [go]));
    form.appendChild(out);
    panel.appendChild(form);
    panel.appendChild(h('div', { cls: 'ct-card ct-mascots' }, [h('h2', { text: T('ct.m.list') })]));
    return panel;
  }
  var listSeq = 0;
  async function listMascots(wrap) {
    var host = wrap.querySelector('.ct-mascots');
    if (!host) return;
    var seq = ++listSeq;             // two refreshes at once (a watcher and a click): only the last one renders
    var data;
    try { data = await AP.api('/mascots' + (brandSlug() ? '?brand=' + encodeURIComponent(brandSlug()) : ''), { quiet: true }); } catch (e) { data = { mascots: [] }; }
    if (seq !== listSeq || !document.body.contains(host)) return;
    clear(host);
    host.appendChild(h('h2', { text: T('ct.m.list') }));
    var rows = (data && data.mascots) || [];
    if (!rows.length) { host.appendChild(h('div', { cls: 'ct-sub', text: T('ct.m.empty') })); return; }
    rows.forEach(function (m) { host.appendChild(mascotCard(m, function () { listMascots(wrap); })); });
  }

  // ---- the view -------------------------------------------------------------------
  var show = function () {};
  async function render(el) {
    S.root = el; clear(el);
    var wrap = h('div', { cls: 'ct' }, [h('h1', { text: T('ct.title') }), h('p', { cls: 'ct-sub', text: T('ct.sub') })]);
    el.appendChild(wrap);
    try { S.brands = await AP.api('/brands', { quiet: true }) || []; } catch (e) { S.brands = []; }
    if (!S.brand || !S.brands.some(function (b) { return b.slug === S.brand; })) S.brand = S.brands[0] ? S.brands[0].slug : '';
    await load();
    wrap.appendChild(howTo());
    var tabs = h('div', { cls: 'ct-tabs', role: 'tablist' });
    var body = h('div', {});
    show = async function (tab) {
      S.tab = tab;
      tabs.querySelectorAll('button').forEach(function (b) { b.className = 'ct-tab' + (b.dataset.tab === tab ? ' on' : ''); b.setAttribute('aria-selected', b.dataset.tab === tab ? 'true' : 'false'); });
      await load();
      clear(body);
      var old = wrap.querySelector('.ct-recent'); if (old) old.remove();
      if (tab === 'still') { body.appendChild(stillForm(wrap)); recent(wrap); }
      else { body.appendChild(mascotsPanel(wrap)); listMascots(wrap); }
    };
    ['still', 'mascots'].forEach(function (t) {
      var b = h('button', { cls: 'ct-tab', type: 'button', role: 'tab', text: T('ct.tab.' + t) });
      b.dataset.tab = t;
      b.addEventListener('click', function () { show(t); });
      tabs.appendChild(b);
    });
    wrap.appendChild(tabs); wrap.appendChild(body);
    show(S.tab);
  }

  AP.registerView({ id: 'cartoon', label: 'ct.nav', icon: 'cartoon', order: 28, render: render });
})(window.AdPilot);
