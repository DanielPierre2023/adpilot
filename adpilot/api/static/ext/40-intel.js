// Site intelligence + Product Lock + image router status (track: engine-intel).
// Uses only the window.AdPilot API (see ARCHITECTURE.md). DOM is built with
// textContent; the few innerHTML writes go through AP.esc().
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.on) return;

  AP.i18n.add('en', {
    'intel.export': 'Export product JSON', 'intel.rights': 'I have permission to read and export products from',
    'intel.brief': 'Campaign brief', 'intel.briefSub': 'What the site says about who it serves and why it wins — the planner, the copywriters and the art director write against this.', 'intel.briefNone': 'No brief yet: read the site again with AI text available, or write the positioning in Brand memory.', 'intel.positioning': 'Positioning', 'intel.audiences': 'Audiences', 'intel.pain': 'Pain', 'intel.desire': 'Wants', 'intel.messages': 'Key messages', 'intel.proof': 'Proof points', 'intel.objections': 'Objections answered', 'intel.hooks': 'Hooks the site supports', 'intel.keywords': 'Search & answer-engine terms', 'intel.ctas': 'Calls to action', 'intel.tone': 'Tone', 'intel.pillars': 'Content pillars', 'intel.competitors': 'Competitors named', 'intel.socials': 'Social profiles', 'intel.contact': 'Contact', 'intel.languages': 'Site languages',
    'intel.operatorOnly': 'Operator view: only the platform admin sees this panel. Customers never see engines, keys or costs.', 'intel.notes': 'Checks', 'intel.flag.scene': 'The scene is AI-generated', 'intel.flag.pixels': 'Your product keeps its original pixels', 'intel.flag.edges': 'Check the edges of the cut-out',
    'intel.view': 'Site intel', 'intel.noBrand': 'Select a brand in Studio first.',
    'intel.read': 'Read site', 'intel.reread': 'Read again', 'intel.reading': 'Reading the site…',
    'intel.none': 'Not read yet. "Read site" pulls real products, prices, offers and reviews from the website.',
    'intel.platform': 'Platform', 'intel.currency': 'Currency', 'intel.products': 'Products',
    'intel.offers': 'Offers', 'intel.guarantees': 'Guarantees', 'intel.usps': 'Selling points',
    'intel.rating': 'Rating', 'intel.trust': 'Trust signals', 'intel.rendered': 'Rendered (JS site)',
    'intel.curHint': 'The site prices in', 'intel.homeAction': 'The homepage is where customers act (single-page site)',
    'intel.saved': 'Saved', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Keeps the real product pixels; only the scene is generated.',
    'intel.mode.h': 'Original pixels keeps the product exactly as photographed and builds the scene around it; recommended for packaging, labels and logos. AI edit lets the model re-light and reshape, and every result is checked for drift: a changed product is rejected.',
    'intel.productUrl.h': 'The https address of a product picture: a packshot from your website or shop, the product in focus on a plain background. Right-click the picture in your browser and copy its address.',
    'intel.quality.h': 'Draft for a quick look, standard for social posts, premium for a hero picture or print. Credits per picture rise with the tier.',
    'intel.scene.h': 'Where to place the product and in what light: “on a marble counter next to fresh basil, soft morning light”. One or two lines; the product itself is not described, it comes from the picture.',
    'intel.scene.ex.1.t': 'Kitchen counter',
    'intel.scene.ex.1.b': 'on a marble counter next to fresh basil and a wooden board, soft morning light from the left',
    'intel.scene.ex.2.t': 'Desk',
    'intel.scene.ex.2.b': 'on a tidy oak desk beside a laptop and a cup of coffee, window light, calm',
    'intel.scene.ex.3.t': 'Studio colour',
    'intel.scene.ex.3.b': 'on a seamless backdrop in the brand colour, soft top light, a faint shadow, nothing else',
    'intel.productUrl': 'Product image URL', 'intel.scene': 'Scene', 'intel.mode': 'Mode',
    'intel.modeComposite': 'Original pixels (recommended)', 'intel.modeEdit': 'AI edit (checked for drift)',
    'intel.quality': 'Quality', 'intel.qLow': 'Draft', 'intel.qMed': 'Standard', 'intel.qHigh': 'Premium',
    'intel.make': 'Make image', 'intel.making': 'Making…', 'intel.use': 'Use',
    'intel.fPass': 'Product intact', 'intel.fReview': 'Check the product', 'intel.fReject': 'Product changed',
    'intel.credits': 'AI images charged', 'intel.download': 'Download',
    'intel.engines': 'Image models & AI usage', 'intel.keyOn': 'key set', 'intel.keyOff': 'no key',
    'eng.i4': 'Lettering picture engine', 'eng.i5': 'Vector picture engine',
    'intel.llmMonth': 'AI text this month', 'intel.calls': 'calls', 'intel.tokens': 'tokens',
    'intel.task.draft': 'Drafts', 'intel.task.photoreal': 'Photographic scenes', 'intel.task.typography': 'Text in the picture', 'intel.task.vector': 'Vector & flat art', 'intel.task.edit': 'Edits of your picture'
  });
  AP.i18n.add('ro', {
    'intel.export': 'Exportă produsele JSON', 'intel.rights': 'Am permisiunea de a citi și exporta produse de pe',
    'intel.brief': 'Brief de campanie', 'intel.briefSub': 'Ce spune site-ul despre cui se adresează și de ce câștigă — planificatorul, copywriterii și directorul artistic scriu pe baza lui.', 'intel.briefNone': 'Încă fără brief: citește site-ul din nou cu textul AI disponibil sau scrie poziționarea în Memoria brandului.', 'intel.positioning': 'Poziționare', 'intel.audiences': 'Audiențe', 'intel.pain': 'Problema', 'intel.desire': 'Dorința', 'intel.messages': 'Mesaje-cheie', 'intel.proof': 'Dovezi', 'intel.objections': 'Obiecții cu răspuns', 'intel.hooks': 'Hook-uri susținute de site', 'intel.keywords': 'Termeni de căutare', 'intel.ctas': 'Îndemnuri la acțiune', 'intel.tone': 'Ton', 'intel.pillars': 'Piloni de conținut', 'intel.competitors': 'Concurenți menționați', 'intel.socials': 'Profiluri sociale', 'intel.contact': 'Contact', 'intel.languages': 'Limbile site-ului',
    'intel.operatorOnly': 'Vedere de operator: doar administratorul platformei vede acest panou. Clienții nu văd niciodată motoare, chei sau costuri.', 'intel.notes': 'Verificări', 'intel.flag.scene': 'Decorul este generat de AI', 'intel.flag.pixels': 'Produsul tău păstrează pixelii originali', 'intel.flag.edges': 'Verifică marginile decupajului',
    'intel.view': 'Date site', 'intel.noBrand': 'Alege mai întâi un brand în Studio.',
    'intel.read': 'Citește site-ul', 'intel.reread': 'Citește din nou', 'intel.reading': 'Citim site-ul…',
    'intel.none': 'Încă necitit. „Citește site-ul” preia produsele, prețurile, ofertele și recenziile reale.',
    'intel.platform': 'Platformă', 'intel.currency': 'Monedă', 'intel.products': 'Produse',
    'intel.offers': 'Oferte', 'intel.guarantees': 'Garanții', 'intel.usps': 'Argumente',
    'intel.rating': 'Rating', 'intel.trust': 'Semne de încredere', 'intel.rendered': 'Randat (site JS)',
    'intel.curHint': 'Site-ul afișează prețuri în', 'intel.homeAction': 'Pagina principală este locul unde clienții acționează (site cu o pagină)',
    'intel.saved': 'Salvat', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Păstrează pixelii reali ai produsului; doar decorul este generat.',
    'intel.mode.h': 'Pixeli originali păstrează produsul exact ca în fotografie și construiește scena în jurul lui; recomandat pentru ambalaje, etichete și logouri. Editare AI lasă modelul să re-lumineze și să remodeleze, iar fiecare rezultat e verificat pentru abateri: un produs schimbat e respins.',
    'intel.productUrl.h': 'Adresa https a unei imagini de produs: un packshot de pe site-ul sau magazinul tău, produsul clar pe fundal simplu. Dă clic dreapta pe imagine în browser și copiază-i adresa.',
    'intel.quality.h': 'Schiță pentru o privire rapidă, standard pentru postări sociale, premium pentru o imagine hero sau print. Creditele pe imagine cresc cu nivelul.',
    'intel.scene.h': 'Unde să fie pus produsul și în ce lumină: „pe un blat de marmură lângă busuioc proaspăt, lumină blândă de dimineață”. Una sau două linii; produsul nu se descrie, vine din imagine.',
    'intel.scene.ex.1.t': 'Blat de bucătărie',
    'intel.scene.ex.1.b': 'pe un blat de marmură lângă busuioc proaspăt și un tocător de lemn, lumină blândă de dimineață din stânga',
    'intel.scene.ex.2.t': 'Birou',
    'intel.scene.ex.2.b': 'pe un birou de stejar ordonat, lângă un laptop și o ceașcă de cafea, lumină de la fereastră, calm',
    'intel.scene.ex.3.t': 'Culoare de studio',
    'intel.scene.ex.3.b': 'pe un fundal continuu în culoarea brandului, lumină blândă de sus, o umbră discretă, nimic altceva',
    'intel.productUrl': 'URL imagine produs', 'intel.scene': 'Decor', 'intel.mode': 'Mod',
    'intel.modeComposite': 'Pixeli originali (recomandat)', 'intel.modeEdit': 'Editare AI (verificată)',
    'intel.quality': 'Calitate', 'intel.qLow': 'Schiță', 'intel.qMed': 'Standard', 'intel.qHigh': 'Premium',
    'intel.make': 'Creează imaginea', 'intel.making': 'Se creează…', 'intel.use': 'Folosește',
    'intel.fPass': 'Produs intact', 'intel.fReview': 'Verifică produsul', 'intel.fReject': 'Produs modificat',
    'intel.credits': 'Imagini AI taxate', 'intel.download': 'Descarcă',
    'intel.engines': 'Modele de imagine și consum AI', 'intel.keyOn': 'cheie setată', 'intel.keyOff': 'fără cheie',
    'eng.i4': 'Motor de imagini pentru text', 'eng.i5': 'Motor de imagini vectoriale',
    'intel.llmMonth': 'Text AI luna aceasta', 'intel.calls': 'apeluri', 'intel.tokens': 'tokeni',
    'intel.task.draft': 'Schițe', 'intel.task.photoreal': 'Scene fotografice', 'intel.task.typography': 'Text în imagine', 'intel.task.vector': 'Grafică vectorială', 'intel.task.edit': 'Editări ale imaginii tale'
  });
  AP.i18n.add('el', {
    'intel.export': 'Εξαγωγή προϊόντων JSON', 'intel.rights': 'Έχω άδεια ανάγνωσης και εξαγωγής προϊόντων από',
    'intel.brief': 'Σύνοψη καμπάνιας', 'intel.briefSub': 'Τι λέει ο ιστότοπος για το ποιους εξυπηρετεί και γιατί υπερέχει — ο σχεδιασμός, οι κειμενογράφοι και η καλλιτεχνική διεύθυνση γράφουν με βάση αυτό.', 'intel.briefNone': 'Δεν υπάρχει ακόμη σύνοψη: διαβάστε ξανά τον ιστότοπο με διαθέσιμο κείμενο AI ή γράψτε την τοποθέτηση στη Μνήμη μάρκας.', 'intel.positioning': 'Τοποθέτηση', 'intel.audiences': 'Κοινά', 'intel.pain': 'Πρόβλημα', 'intel.desire': 'Επιθυμία', 'intel.messages': 'Βασικά μηνύματα', 'intel.proof': 'Αποδείξεις', 'intel.objections': 'Αντιρρήσεις με απάντηση', 'intel.hooks': 'Αφετηρίες που στηρίζει ο ιστότοπος', 'intel.keywords': 'Όροι αναζήτησης', 'intel.ctas': 'Κλήσεις σε δράση', 'intel.tone': 'Τόνος', 'intel.pillars': 'Πυλώνες περιεχομένου', 'intel.competitors': 'Ανταγωνιστές που αναφέρονται', 'intel.socials': 'Κοινωνικά προφίλ', 'intel.contact': 'Επικοινωνία', 'intel.languages': 'Γλώσσες ιστότοπου',
    'intel.operatorOnly': 'Προβολή διαχειριστή: μόνο ο διαχειριστής της πλατφόρμας βλέπει αυτόν τον πίνακα. Οι πελάτες δεν βλέπουν ποτέ μηχανές, κλειδιά ή κόστη.', 'intel.notes': 'Έλεγχοι', 'intel.flag.scene': 'Το σκηνικό δημιουργήθηκε από AI', 'intel.flag.pixels': 'Το προϊόν σας διατηρεί τα αρχικά pixel', 'intel.flag.edges': 'Ελέγξτε τις άκρες της αποκοπής',
    'intel.view': 'Στοιχεία ιστότοπου', 'intel.noBrand': 'Επιλέξτε πρώτα μια μάρκα στο Studio.',
    'intel.read': 'Ανάγνωση ιστότοπου', 'intel.reread': 'Νέα ανάγνωση', 'intel.reading': 'Διαβάζουμε τον ιστότοπο…',
    'intel.none': 'Δεν έχει διαβαστεί. Η «Ανάγνωση ιστότοπου» φέρνει πραγματικά προϊόντα, τιμές, προσφορές και κριτικές.',
    'intel.platform': 'Πλατφόρμα', 'intel.currency': 'Νόμισμα', 'intel.products': 'Προϊόντα',
    'intel.offers': 'Προσφορές', 'intel.guarantees': 'Εγγυήσεις', 'intel.usps': 'Πλεονεκτήματα',
    'intel.rating': 'Βαθμολογία', 'intel.trust': 'Σήματα εμπιστοσύνης', 'intel.rendered': 'Αποδόθηκε (ιστότοπος JS)',
    'intel.curHint': 'Ο ιστότοπος τιμολογεί σε', 'intel.homeAction': 'Η αρχική σελίδα είναι εκεί όπου δρουν οι πελάτες (ιστότοπος μίας σελίδας)',
    'intel.saved': 'Αποθηκεύτηκε', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Κρατά τα πραγματικά pixel του προϊόντος· μόνο το σκηνικό δημιουργείται.',
    'intel.mode.h': 'Τα αρχικά pixel κρατούν το προϊόν ακριβώς όπως φωτογραφήθηκε και χτίζουν τη σκηνή γύρω του· συνιστάται για συσκευασίες, ετικέτες και λογότυπα. Η επεξεργασία AI αφήνει το μοντέλο να ξαναφωτίσει και να αναδιαμορφώσει, και κάθε αποτέλεσμα ελέγχεται για απόκλιση: ένα αλλαγμένο προϊόν απορρίπτεται.',
    'intel.productUrl.h': 'Η διεύθυνση https μιας εικόνας προϊόντος: packshot από τον ιστότοπο ή το κατάστημά σας, το προϊόν εστιασμένο σε απλό φόντο. Δεξί κλικ στην εικόνα στον browser και αντιγράψτε τη διεύθυνσή της.',
    'intel.quality.h': 'Πρόχειρο για γρήγορη ματιά, κανονικό για αναρτήσεις, premium για εικόνα hero ή εκτύπωση. Οι μονάδες ανά εικόνα ανεβαίνουν με το επίπεδο.',
    'intel.scene.h': 'Πού να τοποθετηθεί το προϊόν και με τι φως: «σε μαρμάρινο πάγκο δίπλα σε φρέσκο βασιλικό, απαλό πρωινό φως». Μία ή δύο γραμμές· το ίδιο το προϊόν δεν περιγράφεται, έρχεται από την εικόνα.',
    'intel.scene.ex.1.t': 'Πάγκος κουζίνας',
    'intel.scene.ex.1.b': 'σε μαρμάρινο πάγκο δίπλα σε φρέσκο βασιλικό και ξύλινη σανίδα, απαλό πρωινό φως από αριστερά',
    'intel.scene.ex.2.t': 'Γραφείο',
    'intel.scene.ex.2.b': 'σε τακτοποιημένο δρύινο γραφείο δίπλα σε φορητό υπολογιστή και ένα φλιτζάνι καφέ, φως παραθύρου, ήρεμο',
    'intel.scene.ex.3.t': 'Χρώμα στούντιο',
    'intel.scene.ex.3.b': 'σε ενιαίο φόντο στο χρώμα της μάρκας, απαλό φως από πάνω, μια αχνή σκιά, τίποτα άλλο',
    'intel.productUrl': 'URL εικόνας προϊόντος', 'intel.scene': 'Σκηνικό', 'intel.mode': 'Λειτουργία',
    'intel.modeComposite': 'Αρχικά pixel (συνιστάται)', 'intel.modeEdit': 'Επεξεργασία AI (ελέγχεται)',
    'intel.quality': 'Ποιότητα', 'intel.qLow': 'Πρόχειρο', 'intel.qMed': 'Κανονική', 'intel.qHigh': 'Premium',
    'intel.make': 'Δημιουργία εικόνας', 'intel.making': 'Δημιουργία…', 'intel.use': 'Χρήση',
    'intel.fPass': 'Προϊόν ανέπαφο', 'intel.fReview': 'Ελέγξτε το προϊόν', 'intel.fReject': 'Το προϊόν άλλαξε',
    'intel.credits': 'Χρεωμένες εικόνες AI', 'intel.download': 'Λήψη',
    'intel.engines': 'Μοντέλα εικόνας και χρήση AI', 'intel.keyOn': 'κλειδί ορίστηκε', 'intel.keyOff': 'χωρίς κλειδί',
    'eng.i4': 'Μηχανή εικόνων για κείμενο', 'eng.i5': 'Μηχανή διανυσματικών εικόνων',
    'intel.llmMonth': 'Κείμενο AI αυτόν τον μήνα', 'intel.calls': 'κλήσεις', 'intel.tokens': 'tokens',
    'intel.task.draft': 'Πρόχειρα', 'intel.task.photoreal': 'Φωτογραφικές σκηνές', 'intel.task.typography': 'Κείμενο μέσα στην εικόνα', 'intel.task.vector': 'Διανυσματικά γραφικά', 'intel.task.edit': 'Επεξεργασία της εικόνας σας'
  });
  AP.i18n.add('fr', {
    'intel.export': 'Exporter les produits JSON', 'intel.rights': 'Je suis autorisé à lire et exporter les produits de',
    'intel.brief': 'Brief de campagne', 'intel.briefSub': 'Ce que le site dit de ses clients et de ce qui le distingue — le planificateur, les rédacteurs et la direction artistique écrivent à partir de là.', 'intel.briefNone': 'Pas encore de brief : relisez le site avec le texte IA disponible ou écrivez le positionnement dans la Mémoire de marque.', 'intel.positioning': 'Positionnement', 'intel.audiences': 'Audiences', 'intel.pain': 'Problème', 'intel.desire': 'Attente', 'intel.messages': 'Messages clés', 'intel.proof': 'Preuves', 'intel.objections': 'Objections traitées', 'intel.hooks': 'Accroches appuyées par le site', 'intel.keywords': 'Termes de recherche', 'intel.ctas': 'Appels à l’action', 'intel.tone': 'Ton', 'intel.pillars': 'Piliers de contenu', 'intel.competitors': 'Concurrents cités', 'intel.socials': 'Profils sociaux', 'intel.contact': 'Contact', 'intel.languages': 'Langues du site',
    'intel.operatorOnly': 'Vue opérateur : seul l’administrateur de la plateforme voit ce panneau. Les clients ne voient jamais les moteurs, les clés ni les coûts.', 'intel.notes': 'Contrôles', 'intel.flag.scene': 'La scène est générée par l’IA', 'intel.flag.pixels': 'Votre produit garde ses pixels d’origine', 'intel.flag.edges': 'Vérifiez les bords du détourage',
    'intel.view': 'Infos du site', 'intel.noBrand': 'Choisissez d’abord une marque dans le Studio.',
    'intel.read': 'Lire le site', 'intel.reread': 'Relire', 'intel.reading': 'Lecture du site…',
    'intel.none': 'Pas encore lu. « Lire le site » récupère les vrais produits, prix, offres et avis.',
    'intel.platform': 'Plateforme', 'intel.currency': 'Devise', 'intel.products': 'Produits',
    'intel.offers': 'Offres', 'intel.guarantees': 'Garanties', 'intel.usps': 'Arguments',
    'intel.rating': 'Note', 'intel.trust': 'Signes de confiance', 'intel.rendered': 'Rendu (site JS)',
    'intel.curHint': 'Le site affiche ses prix en', 'intel.homeAction': 'La page d’accueil est l’endroit où les clients agissent (site d’une page)',
    'intel.saved': 'Enregistré', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Garde les vrais pixels du produit ; seul le décor est généré.',
    'intel.mode.h': 'Pixels d’origine garde le produit exactement comme photographié et construit la scène autour ; recommandé pour emballages, étiquettes et logos. Retouche IA laisse le modèle rééclairer et remodeler, et chaque résultat est vérifié : un produit modifié est rejeté.',
    'intel.productUrl.h': 'L’adresse https d’une image du produit : un packshot de votre site ou boutique, produit net sur fond uni. Clic droit sur l’image dans le navigateur, puis copiez son adresse.',
    'intel.quality.h': 'Brouillon pour un coup d’œil, standard pour les publications, premium pour une image hero ou l’impression. Les crédits par image augmentent avec le niveau.',
    'intel.scene.h': 'Où placer le produit et dans quelle lumière : « sur un plan de travail en marbre près de basilic frais, douce lumière du matin ». Une ou deux lignes ; le produit lui-même n’est pas décrit, il vient de l’image.',
    'intel.scene.ex.1.t': 'Plan de travail',
    'intel.scene.ex.1.b': 'sur un plan de travail en marbre près de basilic frais et d’une planche en bois, douce lumière du matin venant de la gauche',
    'intel.scene.ex.2.t': 'Bureau',
    'intel.scene.ex.2.b': 'sur un bureau en chêne bien rangé à côté d’un ordinateur portable et d’une tasse de café, lumière de fenêtre, calme',
    'intel.scene.ex.3.t': 'Couleur studio',
    'intel.scene.ex.3.b': 'sur un fond uni dans la couleur de la marque, douce lumière zénithale, une ombre légère, rien d’autre',
    'intel.productUrl': 'URL de l’image produit', 'intel.scene': 'Décor', 'intel.mode': 'Mode',
    'intel.modeComposite': 'Pixels d’origine (recommandé)', 'intel.modeEdit': 'Retouche IA (vérifiée)',
    'intel.quality': 'Qualité', 'intel.qLow': 'Brouillon', 'intel.qMed': 'Standard', 'intel.qHigh': 'Premium',
    'intel.make': 'Créer l’image', 'intel.making': 'Création…', 'intel.use': 'Utiliser',
    'intel.fPass': 'Produit intact', 'intel.fReview': 'Vérifiez le produit', 'intel.fReject': 'Produit modifié',
    'intel.credits': 'Images IA facturées', 'intel.download': 'Télécharger',
    'intel.engines': 'Modèles d’image et usage IA', 'intel.keyOn': 'clé définie', 'intel.keyOff': 'pas de clé',
    'eng.i4': 'Moteur d’images typographique', 'eng.i5': 'Moteur d’images vectorielles',
    'intel.llmMonth': 'Texte IA ce mois-ci', 'intel.calls': 'appels', 'intel.tokens': 'jetons',
    'intel.task.draft': 'Brouillons', 'intel.task.photoreal': 'Scènes photographiques', 'intel.task.typography': 'Texte dans l’image', 'intel.task.vector': 'Illustrations vectorielles', 'intel.task.edit': 'Retouches de votre image'
  });
  AP.i18n.add('de', {
    'intel.export': 'Produkte als JSON exportieren', 'intel.rights': 'Ich darf Produkte lesen und exportieren von',
    'intel.brief': 'Kampagnen-Briefing', 'intel.briefSub': 'Was die Website über ihre Kunden und ihren Vorsprung sagt — Planer, Texter und Art-Direction schreiben auf dieser Grundlage.', 'intel.briefNone': 'Noch kein Briefing: Lesen Sie die Website erneut mit verfügbarem KI-Text oder schreiben Sie die Positionierung in das Markengedächtnis.', 'intel.positioning': 'Positionierung', 'intel.audiences': 'Zielgruppen', 'intel.pain': 'Problem', 'intel.desire': 'Wunsch', 'intel.messages': 'Kernbotschaften', 'intel.proof': 'Belege', 'intel.objections': 'Beantwortete Einwände', 'intel.hooks': 'Von der Website gestützte Aufhänger', 'intel.keywords': 'Suchbegriffe', 'intel.ctas': 'Handlungsaufforderungen', 'intel.tone': 'Tonalität', 'intel.pillars': 'Inhaltssäulen', 'intel.competitors': 'Genannte Wettbewerber', 'intel.socials': 'Social-Profile', 'intel.contact': 'Kontakt', 'intel.languages': 'Sprachen der Website',
    'intel.operatorOnly': 'Betreiberansicht: Nur der Plattform-Administrator sieht dieses Panel. Kunden sehen niemals Engines, Schlüssel oder Kosten.', 'intel.notes': 'Prüfungen', 'intel.flag.scene': 'Die Szene ist KI-generiert', 'intel.flag.pixels': 'Ihr Produkt behält seine Originalpixel', 'intel.flag.edges': 'Prüfen Sie die Ränder des Freistellers',
    'intel.view': 'Website-Daten', 'intel.noBrand': 'Wählen Sie zuerst eine Marke im Studio.',
    'intel.read': 'Website lesen', 'intel.reread': 'Erneut lesen', 'intel.reading': 'Website wird gelesen…',
    'intel.none': 'Noch nicht gelesen. „Website lesen“ holt echte Produkte, Preise, Angebote und Bewertungen.',
    'intel.platform': 'Plattform', 'intel.currency': 'Währung', 'intel.products': 'Produkte',
    'intel.offers': 'Angebote', 'intel.guarantees': 'Garantien', 'intel.usps': 'Verkaufsargumente',
    'intel.rating': 'Bewertung', 'intel.trust': 'Vertrauenssignale', 'intel.rendered': 'Gerendert (JS-Seite)',
    'intel.curHint': 'Die Website zeigt Preise in', 'intel.homeAction': 'Die Startseite ist der Ort, an dem Kunden handeln (One-Pager)',
    'intel.saved': 'Gespeichert', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Behält die echten Produktpixel; nur die Szene wird generiert.',
    'intel.mode.h': 'Originalpixel behält das Produkt genau wie fotografiert und baut die Szene darum; empfohlen für Verpackungen, Etiketten und Logos. KI-Bearbeitung lässt das Modell neu ausleuchten und umformen, und jedes Ergebnis wird auf Abweichung geprüft: ein verändertes Produkt wird verworfen.',
    'intel.productUrl.h': 'Die https-Adresse eines Produktbilds: ein Packshot von Ihrer Website oder Ihrem Shop, das Produkt scharf vor ruhigem Hintergrund. Im Browser mit rechts auf das Bild klicken und die Bildadresse kopieren.',
    'intel.quality.h': 'Entwurf für einen schnellen Blick, Standard für Social Posts, Premium für ein Hero-Bild oder Druck. Die Credits pro Bild steigen mit der Stufe.',
    'intel.scene.h': 'Wo das Produkt stehen soll und in welchem Licht: „auf einer Marmorplatte neben frischem Basilikum, weiches Morgenlicht“. Ein oder zwei Zeilen; das Produkt selbst wird nicht beschrieben, es kommt aus dem Bild.',
    'intel.scene.ex.1.t': 'Küchenplatte',
    'intel.scene.ex.1.b': 'auf einer Marmorplatte neben frischem Basilikum und einem Holzbrett, weiches Morgenlicht von links',
    'intel.scene.ex.2.t': 'Schreibtisch',
    'intel.scene.ex.2.b': 'auf einem aufgeräumten Eichenschreibtisch neben Laptop und Kaffeetasse, Fensterlicht, ruhig',
    'intel.scene.ex.3.t': 'Studiofarbe',
    'intel.scene.ex.3.b': 'vor einem nahtlosen Hintergrund in der Markenfarbe, weiches Licht von oben, ein zarter Schatten, sonst nichts',
    'intel.productUrl': 'Produktbild-URL', 'intel.scene': 'Szene', 'intel.mode': 'Modus',
    'intel.modeComposite': 'Originalpixel (empfohlen)', 'intel.modeEdit': 'KI-Bearbeitung (geprüft)',
    'intel.quality': 'Qualität', 'intel.qLow': 'Entwurf', 'intel.qMed': 'Standard', 'intel.qHigh': 'Premium',
    'intel.make': 'Bild erstellen', 'intel.making': 'Wird erstellt…', 'intel.use': 'Verwenden',
    'intel.fPass': 'Produkt unverändert', 'intel.fReview': 'Produkt prüfen', 'intel.fReject': 'Produkt verändert',
    'intel.credits': 'Berechnete KI-Bilder', 'intel.download': 'Herunterladen',
    'intel.engines': 'Bildmodelle & KI-Nutzung', 'intel.keyOn': 'Schlüssel gesetzt', 'intel.keyOff': 'kein Schlüssel',
    'eng.i4': 'Typografie-Bild-Engine', 'eng.i5': 'Vektor-Bild-Engine',
    'intel.llmMonth': 'KI-Text diesen Monat', 'intel.calls': 'Aufrufe', 'intel.tokens': 'Tokens',
    'intel.task.draft': 'Entwürfe', 'intel.task.photoreal': 'Fotografische Szenen', 'intel.task.typography': 'Text im Bild', 'intel.task.vector': 'Vektorgrafik', 'intel.task.edit': 'Bearbeitung Ihres Bildes'
  });

  var css = document.createElement('style');
  css.textContent =
    '.ix-wrap{display:grid;gap:16px}' +
    '.ix-card{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-card);padding:20px 22px;min-width:0;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
    '.ix-card h3{font-family:var(--fd);font-size:17px;margin:0 0 8px;position:relative;padding-bottom:9px}' +
    '.ix-card h3::after{content:"";position:absolute;left:0;bottom:0;width:26px;height:3px;border-radius:2px;background:linear-gradient(90deg,var(--accent),var(--clay))}' +
    '.ix-sub{color:var(--muted);font-size:13px;margin:0 0 12px}' +
    '.ix-k{font-family:var(--fm);font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:10px 0 4px}' +
    '.ix-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}' +
    '.ix-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(140px,100%),1fr));gap:8px}' +
    '.ix-fact{border:1px solid var(--line);border-radius:var(--r-row);padding:9px 12px;min-width:0;background:var(--tile)}' +
    '.ix-fact b{display:block;font-family:var(--fd);font-size:16px;overflow-wrap:anywhere}' +
    '.ix-prods{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(150px,100%),1fr));gap:10px}' +
    '.ix-prod{border:1px solid var(--line);border-radius:var(--r-tile);padding:8px;display:flex;flex-direction:column;gap:6px;min-width:0;background:var(--tile)}' +
    '.ix-prod img{width:100%;aspect-ratio:1/1;object-fit:contain;background:var(--work);border-radius:10px}' +
    '.ix-prod span{font-size:13px;overflow-wrap:anywhere}' +
    '.ix-list{margin:0;padding-left:18px;font-size:14px}' +
    '.ix-brief{margin-top:18px;padding:16px;border:1px solid var(--line);border-radius:14px;background:var(--work)}.ix-brief h3{margin:0 0 4px;font-size:16px}' +
    '.ix-pos{font-size:15px;line-height:1.5;margin:0}.ix-auds{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(200px,100%),1fr));gap:8px}' +
    '.ix-aud{padding:10px;border:1px solid var(--line);border-radius:10px;font-size:13px;line-height:1.45}.ix-aud b{display:block;margin-bottom:2px}' +
    '.ix-chips{display:flex;flex-wrap:wrap;gap:6px}.ix-chips a.pillx{text-decoration:none}' +
    '.ix-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:10px}' +
    '.ix-form label{min-width:0}.ix-form .ix-k{overflow-wrap:anywhere}' +
    '.ix-form input,.ix-form select,.ix-form textarea{width:100%;max-width:100%;box-sizing:border-box;font:inherit;padding:9px 12px;min-height:40px;border:1px solid var(--field-b);border-radius:12px;background-color:var(--field);color:var(--ink)}' +
    '.ix-form select{padding-right:30px}' +
    '.ix-form textarea{min-height:64px;resize:vertical}' +
    '.ix-out{display:grid;grid-template-columns:minmax(0,320px) minmax(0,1fr);gap:12px;margin-top:12px}' +
    '.ix-out img{width:100%;border-radius:12px;border:1px solid var(--work-line);background:var(--work)}' +
    '.ix-check{display:flex;gap:8px;align-items:flex-start;font-size:14px;margin-top:10px}' +
    '.ix-check input,.ix-card input[type=checkbox]{accent-color:var(--accent);width:16px;height:16px;margin-top:2px;flex:none}' +
    '.ix-tbl{width:100%;border-collapse:collapse;font-size:13px}.ix-tbl td{padding:4px 6px;border-top:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}' +
    '@media (max-width:640px){.ix-out{grid-template-columns:1fr}.ix-card{padding:16px 14px}}';
  document.head.appendChild(css);

  var brand = null;
  AP.on('brand:changed', function (b) { brand = b || null; });

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }
  function btn(label, cls, onClick) {
    var b = el('button', 'btn ' + (cls || 'ghost'), AP.t(label));
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }
  function list(items) {
    var ul = el('ul', 'ix-list');
    (items || []).forEach(function (x) {
      var txt = typeof x === 'string' ? x : (x && (x.quote || x.question || x.name)) || '';
      if (txt) ul.appendChild(el('li', '', txt));
    });
    return ul;
  }
  function fact(label, value) {
    var d = el('div', 'ix-fact');
    d.appendChild(el('div', 'ix-k', AP.t(label)));
    d.appendChild(el('b', '', value == null || value === '' ? '—' : value));
    return d;
  }
  function money(p) {
    if (typeof p.price !== 'number') return '';
    return p.price.toFixed(2) + ' ' + (p.currency || '');
  }

  // ---- the view ----------------------------------------------------------
  var lockUrl = null;   // the product-URL input, so "Use" on a product fills it

  function renderIntel(box, intel, meta) {
    box.textContent = '';
    if (!intel) { box.appendChild(el('p', 'ix-sub', AP.t('intel.none'))); return; }
    var facts = el('div', 'ix-facts');
    facts.appendChild(fact('intel.platform', intel.platform || ''));
    facts.appendChild(fact('intel.currency', intel.currency || ''));
    facts.appendChild(fact('intel.products', String(intel.product_count || 0)));
    var r = intel.rating;
    facts.appendChild(fact('intel.rating', r && r.value ? (r.value + '/5' + (r.count ? ' · ' + r.count : '')) : ''));
    box.appendChild(facts);
    if (meta && meta.suggested_currency) {
      box.appendChild(el('p', 'ix-sub', AP.t('intel.curHint') + ' ' + meta.suggested_currency + '.'));
    }
    if (intel.needs_js && meta && meta.rendered) box.appendChild(el('span', 'pillx ai', AP.t('intel.rendered')));
    var prods = intel.featured_products || [];
    if (prods.length) {
      box.appendChild(el('div', 'ix-k', AP.t('intel.products')));
      var grid = el('div', 'ix-prods');
      prods.forEach(function (p) {
        var c = el('div', 'ix-prod');
        var src = AP.safeUrl((p.images || [])[0], 'img');
        if (src) {
          var im = document.createElement('img');
          im.loading = 'lazy'; im.alt = p.name || ''; im.referrerPolicy = 'no-referrer'; im.src = src;
          c.appendChild(im);
        }
        c.appendChild(el('span', '', p.name || ''));
        if (money(p)) c.appendChild(el('b', '', money(p)));
        if (src) c.appendChild(btn('intel.use', 'ghost', function () {
          if (lockUrl) { lockUrl.value = src; lockUrl.focus(); }
        }));
        grid.appendChild(c);
      });
      box.appendChild(grid);
    }
    [['offers', 'intel.offers'], ['guarantees', 'intel.guarantees'], ['usps', 'intel.usps'],
     ['trust_signals', 'intel.trust']].forEach(function (kv) {
      var v = intel[kv[0]];
      if (v && v.length) { box.appendChild(el('div', 'ix-k', AP.t(kv[1]))); box.appendChild(list(v)); }
    });
    renderBrief(box, intel);
  }

  // the campaign brief: positioning, audiences with pain and desire, messages, proof,
  // objections, hooks, terms, CTAs, tone, pillars, competitors, socials, contact, languages
  var BRIEF_LISTS = [['key_messages', 'intel.messages'], ['proof_points', 'intel.proof'], ['hooks', 'intel.hooks'],
    ['ctas', 'intel.ctas'], ['content_pillars', 'intel.pillars'], ['competitors_mentioned', 'intel.competitors']];
  function hasBrief(intel) {
    if (!intel) return false;
    if (intel.positioning || (intel.audience_profiles || []).length || (intel.objections || []).length) return true;
    return BRIEF_LISTS.concat([['keywords'], ['tone_words']]).some(function (kv) { return (intel[kv[0]] || []).length; });
  }
  function chips(items) {
    var w = el('div', 'ix-chips');
    (items || []).forEach(function (x) { if (x) w.appendChild(el('span', 'pillx', String(x))); });
    return w;
  }
  function renderBrief(box, intel) {
    var card = el('div', 'ix-brief');
    card.appendChild(el('h3', '', AP.t('intel.brief')));
    card.appendChild(el('p', 'ix-sub', AP.t('intel.briefSub')));
    if (!hasBrief(intel)) { card.appendChild(el('p', 'ix-sub', AP.t('intel.briefNone'))); box.appendChild(card); return; }
    if (intel.positioning) { card.appendChild(el('div', 'ix-k', AP.t('intel.positioning'))); card.appendChild(el('p', 'ix-pos', intel.positioning)); }
    var auds = intel.audience_profiles || [];
    if (auds.length) {
      card.appendChild(el('div', 'ix-k', AP.t('intel.audiences')));
      var grid = el('div', 'ix-auds');
      auds.forEach(function (a) {
        if (!a || !a.segment) return;
        var c = el('div', 'ix-aud');
        c.appendChild(el('b', '', a.segment));
        if (a.pain) c.appendChild(el('div', '', AP.t('intel.pain') + ': ' + a.pain));
        if (a.desire) c.appendChild(el('div', '', AP.t('intel.desire') + ': ' + a.desire));
        grid.appendChild(c);
      });
      card.appendChild(grid);
    }
    BRIEF_LISTS.forEach(function (kv) {
      var v = intel[kv[0]];
      if (v && v.length) { card.appendChild(el('div', 'ix-k', AP.t(kv[1]))); card.appendChild(list(v)); }
    });
    var objs = intel.objections || [];
    if (objs.length) {
      card.appendChild(el('div', 'ix-k', AP.t('intel.objections')));
      var ul = el('ul', 'ix-list');
      objs.forEach(function (o) { if (o && o.objection) ul.appendChild(el('li', '', o.objection + ' → ' + (o.answer || ''))); });
      card.appendChild(ul);
    }
    [['keywords', 'intel.keywords'], ['tone_words', 'intel.tone'], ['languages', 'intel.languages']].forEach(function (kv) {
      var v = intel[kv[0]];
      if (v && v.length) { card.appendChild(el('div', 'ix-k', AP.t(kv[1]))); card.appendChild(chips(v)); }
    });
    var soc = intel.socials || {};
    var nets = Object.keys(soc).filter(function (k) { return AP.safeUrl(soc[k]); });
    if (nets.length) {
      card.appendChild(el('div', 'ix-k', AP.t('intel.socials')));
      var row = el('div', 'ix-chips');
      nets.forEach(function (k) {
        var a = el('a', 'pillx', k); a.href = AP.safeUrl(soc[k]); a.target = '_blank'; a.rel = 'noopener noreferrer';
        row.appendChild(a);
      });
      card.appendChild(row);
    }
    var ct = intel.contact || {};
    if (ct.email || ct.phone) {
      card.appendChild(el('div', 'ix-k', AP.t('intel.contact')));
      card.appendChild(el('p', 'ix-pos', [ct.email, ct.phone].filter(Boolean).join(' · ')));
    }
    box.appendChild(card);
  }

  function lockForm(host) {
    var card = el('div', 'ix-card');
    card.appendChild(el('h3', '', AP.t('intel.lock')));
    card.appendChild(el('p', 'ix-sub', AP.t('intel.lockSub')));
    var form = el('div', 'ix-form');
    function field(label, input) {
      var w = el('div', 'fld');
      if (!input.id) input.id = 'ix_' + label.replace(/[^a-zA-Z0-9]/g, '_');
      var k = document.createElement('label'); k.className = 'ix-k'; k.htmlFor = input.id; k.textContent = AP.t(label);
      var q = (typeof AP.hint === 'function') ? AP.hint(label + '.h', AP.t(label)) : null;
      if (q) { var kh = el('div', 'kh'); kh.appendChild(k); kh.appendChild(q); w.appendChild(kh); } else w.appendChild(k);
      w.appendChild(input);
      var ex = (typeof AP.examples === 'function') ? AP.examples(label, input) : null;
      if (ex) w.appendChild(ex);
      form.appendChild(w);
      return input;
    }
    var url = document.createElement('input'); url.type = 'url'; url.maxLength = 2048; url.placeholder = 'https://';
    lockUrl = field('intel.productUrl', url);
    var scene = document.createElement('textarea'); scene.maxLength = 600;
    field('intel.scene', scene);
    var mode = document.createElement('select');
    [['composite', 'intel.modeComposite'], ['edit', 'intel.modeEdit']].forEach(function (o) {
      var op = el('option', '', AP.t(o[1])); op.value = o[0]; mode.appendChild(op);
    });
    field('intel.mode', mode);
    var q = document.createElement('select');
    [['low', 'intel.qLow'], ['medium', 'intel.qMed'], ['high', 'intel.qHigh']].forEach(function (o) {
      var op = el('option', '', AP.t(o[1])); op.value = o[0]; if (o[0] === 'medium') op.selected = true; q.appendChild(op);
    });
    field('intel.quality', q);
    card.appendChild(form);
    var out = el('div', '');
    var go = btn('intel.make', 'pri', async function () {
      var u = (url.value || '').trim(), s = (scene.value || '').trim();
      if (!/^https?:\/\//i.test(u) || s.length < 3) { AP.toast(AP.t('intel.productUrl') + ' / ' + AP.t('intel.scene'), true); return; }
      go.disabled = true; go.textContent = AP.t('intel.making');
      try {
        var res = await AP.api('/intel/product-lock', { method: 'POST', body: {
          product_url: u, scene: s, mode: mode.value, quality: q.value,
          brand: brand && brand.slug ? brand.slug : null } });
        showResult(out, res);
      } catch (_) { /* toasted by AP.api */ }
      finally { go.disabled = false; go.textContent = AP.t('intel.make'); }
    });
    var row = el('div', 'ix-row'); row.style.marginTop = '12px'; row.appendChild(go);
    card.appendChild(row);
    card.appendChild(out);
    host.appendChild(card);
  }

  function showResult(out, res) {
    out.textContent = '';
    var src = AP.safeUrl(res && res.url, 'img');
    if (!src) return;
    var g = el('div', 'ix-out');
    var im = document.createElement('img'); im.alt = AP.t('intel.lock'); im.src = src;
    g.appendChild(im);
    var side = el('div', '');
    var v = (res.fidelity && res.fidelity.verdict) || '';
    var pill = { pass: ['ok2', 'intel.fPass'], review: ['warn', 'intel.fReview'], reject: ['bad', 'intel.fReject'] }[v];
    if (pill) side.appendChild(el('span', 'pillx ' + pill[0], AP.t(pill[1])));
    var tbl = el('table', 'ix-tbl');
    // only the checks a customer can act on, in their language; raw flags and engines stay inside
    var FLAG = { ai_generated_scene: 'intel.flag.scene', original_product_pixels: 'intel.flag.pixels',
      simple_cutout_check_edges: 'intel.flag.edges' };
    var notes = (res.flags || []).map(function (f) { return FLAG[f] ? AP.t(FLAG[f]) : ''; }).filter(Boolean);
    [['intel.mode', res.mode === 'edit' ? AP.t('intel.modeEdit') : AP.t('intel.modeComposite')],
     ['intel.credits', String(res.credits_units || 0)], ['intel.notes', notes.join(' · ')]].forEach(function (r) {
      if (!r[1]) return;
      var tr = el('tr', '');
      tr.innerHTML = '<td>' + AP.esc(r[0] ? AP.t(r[0]) : '') + '</td><td>' + AP.esc(r[1]) + '</td>';
      tbl.appendChild(tr);
    });
    side.appendChild(tbl);
    var dl = document.createElement('a'); dl.className = 'btn ghost'; dl.href = src; dl.download = 'product-lock.png';
    dl.textContent = AP.t('intel.download'); dl.style.marginTop = '10px'; dl.style.display = 'inline-block';
    side.appendChild(dl);
    g.appendChild(side);
    out.appendChild(g);
  }

  async function renderView(root) {
    root.textContent = '';
    var wrap = el('div', 'ix-wrap');
    root.appendChild(wrap);
    if (!brand || !brand.slug) { wrap.appendChild(el('p', 'ix-sub', AP.t('intel.noBrand'))); return; }
    var slug = encodeURIComponent(brand.slug);
    var card = el('div', 'ix-card');
    card.appendChild(el('h3', '', brand.name || brand.slug));
    var body = el('div', '');
    var read = btn('intel.read', 'pri', async function () {
      read.disabled = true; read.textContent = AP.t('intel.reading');
      try {
        var res = await AP.api('/brands/' + slug + '/intel', { method: 'POST', body: {} });
        renderIntel(body, res.intel, res);
        read.textContent = AP.t('intel.reread');
      } catch (_) { read.textContent = AP.t('intel.read'); }
      finally { read.disabled = false; }
    });
    var row = el('div', 'ix-row'); row.appendChild(read);
    card.appendChild(row);
    var exportPath = '/brands/' + slug + '/intel/export';
    AP.api(exportPath, { quiet: true }).then(function (cap) {
      if (!cap || !cap.enabled) return;
      var consent = el('input'); consent.type = 'checkbox';
      var label = el('label', 'ix-check');
      label.appendChild(consent);
      label.appendChild(el('span', '', AP.t('intel.rights') + ' ' + cap.origin));
      var download = btn('intel.export', 'ghost', async function () {
        if (!consent.checked || download.disabled) return;
        download.disabled = true;
        try {
          var result = await AP.api(exportPath, { method: 'POST', body: { rights_confirmed: true, origin: cap.origin } });
          var link = el('a');
          link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], {type:'application/json'}));
          link.download = 'products.json';
          link.click();
          setTimeout(function () { URL.revokeObjectURL(link.href); }, 2000);
        } catch (_) { /* AP.api shows the error */ }
        finally { consent.checked = false; download.disabled = true; }
      });
      download.disabled = true;
      consent.addEventListener('change', function () { download.disabled = !consent.checked; });
      row.appendChild(label); row.appendChild(download);
    }).catch(function () {});
    card.appendChild(body);
    // per-brand option: the homepage is the action page
    var lab = el('label', 'ix-check');
    var cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = !!brand.homepage_is_action_page;
    cb.addEventListener('change', async function () {
      try {
        var r = await AP.api('/brands/' + slug + '/intel/settings', { method: 'PUT',
          body: { homepage_is_action_page: cb.checked } });
        brand.homepage_is_action_page = !!r.homepage_is_action_page; AP.toast(AP.t('intel.saved'));
      } catch (_) { cb.checked = !cb.checked; }
    });
    lab.appendChild(cb); lab.appendChild(el('span', '', AP.t('intel.homeAction')));
    card.appendChild(lab);
    wrap.appendChild(card);
    lockForm(wrap);
    try {
      var got = await AP.api('/brands/' + slug + '/intel', { quiet: true });
      renderIntel(body, got.intel, null);
      if (got.intel) read.textContent = AP.t('intel.reread');
    } catch (_) { renderIntel(body, null, null); }
  }

  AP.registerView({ id: 'site-intel', label: 'intel.view', icon: 'spark', order: 30, render: renderView });

  // ---- settings panel: image routing + LLM usage ----------------------------
  AP.registerSettingsPanel({
    id: 'intel-engines', title: 'intel.engines', order: 40,
    render: async function (host) {
      host.textContent = '';
      // the house engines, their key status and what the text cost are operator facts:
      // a tenant's Settings never names a vendor or a price
      var me = null;
      try { me = await AP.api('/auth/me', { quiet: true }); } catch (_) { me = null; }
      if (!me || !me.platformAdmin) return;
      host.appendChild(el('p', 'ix-sub', AP.t('intel.operatorOnly')));
      try {
        var info = await AP.api('/intel/router', { quiet: true });
        var tbl = el('table', 'ix-tbl');
        Object.keys(info.routes || {}).forEach(function (task) {
          var tr = el('tr', '');
          var cells = (info.routes[task] || []).map(function (p) {
            // tenants get neutral engine ids (i1..i5); only the operator view carries key status
            if (!info.configured) { var nm = AP.t('eng.' + p); return AP.esc(nm === 'eng.' + p ? p : nm); }
            return AP.esc(p) + ' <span class="pillx ' + (info.configured[p] ? 'ok2' : 'warn') + '">' +
              AP.esc(AP.t(info.configured[p] ? 'intel.keyOn' : 'intel.keyOff')) + '</span>';
          }).join(' → ');
          var lbl = AP.t('intel.task.' + task);
          tr.innerHTML = '<td><b>' + AP.esc(lbl === 'intel.task.' + task ? task : lbl) + '</b></td><td>' + cells + '</td>';
          tbl.appendChild(tr);
        });
        host.appendChild(tbl);
      } catch (_) { /* viewer without access: show nothing */ }
      try {
        var u = await AP.api('/intel/llm-usage', { quiet: true });
        host.appendChild(el('p', 'ix-sub', AP.t('intel.llmMonth') + ': ' + (u.calls || 0) + ' ' + AP.t('intel.calls') +
          ' · ' + ((u.tokens_in || 0) + (u.tokens_out || 0)) + ' ' + AP.t('intel.tokens') +
          ' · $' + Number((u.usd || 0) + (u.usd_byo || 0)).toFixed(2)));
      } catch (_) { /* ignore */ }
    }
  });
})(window.AdPilot);
