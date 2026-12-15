// Product photo studio: one product photo -> packshots and lifestyle scenes (Product Lock
// behind POST /product-studio/shots, run as a job). Uses only the window.AdPilot API;
// every node is built with textContent / properties — no innerHTML.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof document === 'undefined') return;

  var STR = {
    en: {
      'px.photo.h': 'One photo of the product on a plain background, in focus, the whole product visible. PNG, JPEG or WebP up to 10 MB. The pixels of the product are kept; only the scene around it changes.',
      'px.brand.h': 'Attach a brand so the scenes use its colours and the pictures land in its gallery and campaigns.',
      'px.scenes.h': 'The settings to place the product in: packshot (white studio), lifestyle (a real place), hero (dramatic light), seasonal. Each scene is one picture.',
      'px.custom.h': 'Describe your own scene in one line: where the product sits, the light, the mood. Example: “on a marble counter next to fresh basil, soft morning light.”',
      'px.mode.h': 'Original pixels keeps the product exactly as photographed and composes the scene around it (recommended for packaging and labels). AI edit lets the model re-light the product; every result is checked for drift and rejected if the product changed.',
      'px.quality.h': 'Draft for a quick look, standard for social posts, premium for a hero picture or print. Credits per picture rise with the tier.',
      'px.aspect.h': 'The frame of the pictures: 1:1 for feeds, 4:5 for Instagram, 9:16 for stories, 16:9 for a website banner.',
      'px.custom.ex.1.t': 'Kitchen counter',
      'px.custom.ex.1.b': 'on a marble counter next to fresh basil and a wooden board, soft morning light from the left',
      'px.custom.ex.2.t': 'Outdoor',
      'px.custom.ex.2.b': 'on a mossy rock by a mountain stream, overcast light, shallow depth of field',
      'px.custom.ex.3.t': 'Studio colour',
      'px.custom.ex.3.b': 'on a seamless backdrop in the brand colour, soft top light, a faint shadow, nothing else',
'px.nav': 'Product studio', 'px.title': 'Product photo studio',
      'px.sub': 'Upload one product photo and get packshots and lifestyle scenes that keep the real product. Each picture is metered like one AI image.',
      'px.photo': 'Product photo', 'px.pick': 'Choose a photo (PNG, JPEG or WebP, up to 10 MB)', 'px.replace': 'Choose another photo',
      'px.brand': 'Brand (optional)', 'px.noBrand': 'No brand', 'px.scenes': 'Scenes', 'px.custom': 'Your own scene (optional)',
      'px.customPh': 'e.g. on a marble kitchen counter next to fresh basil', 'px.mode': 'Product handling',
      'px.modeComposite': 'Original pixels (recommended)', 'px.modeEdit': 'AI edit (checked for drift)',
      'px.quality': 'Quality', 'px.qLow': 'Draft', 'px.qMed': 'Standard', 'px.qHigh': 'Premium', 'px.aspect': 'Format',
      'px.make': 'Make pictures', 'px.making': 'Making…', 'px.uploading': 'Uploading the photo…', 'px.queued': 'Queued — the first scene starts shortly.',
      'px.needPhoto': 'Choose a product photo first.', 'px.needScene': 'Pick at least one scene.', 'px.maxScenes': 'Up to {n} scenes per run.',
      'px.badFile': 'That file is not a PNG, JPEG or WebP picture.', 'px.tooBig': 'The photo is larger than 10 MB.',
      'px.results': 'Pictures', 'px.download': 'Download', 'px.credits': '{n} credits used', 'px.ownKey': 'made on your own key',
      'px.fPass': 'Product intact', 'px.fReview': 'Check the product', 'px.fReject': 'Product changed', 'px.failedScene': 'This scene could not be made',
      'px.recent': 'Recent runs', 'px.empty': 'No runs yet. Your pictures appear here and in the gallery.',
      'px.st.queued': 'queued', 'px.st.running': 'working', 'px.st.succeeded': 'ready', 'px.st.failed': 'failed',
      'px.s.packshot': 'Studio packshot', 'px.s.lifestyle': 'Lifestyle at home', 'px.s.outdoor': 'Outdoors', 'px.s.flatlay': 'Flat lay',
      'px.s.luxury': 'Dark premium', 'px.s.seasonal': 'Seasonal',
      'px.cost': 'This run reserves {n} credits (AI images only; a studio-backdrop fallback is free).',
      'px.costEdit': 'In AI edit, an edit rejected for changing the product is charged as one picture plus the generated scene that replaces it.'
    },
    ro: {
      'px.photo.h': 'O fotografie a produsului pe fundal simplu, clară, cu tot produsul vizibil. PNG, JPEG sau WebP până la 10 MB. Pixelii produsului se păstrează; se schimbă doar scena din jur.',
      'px.brand.h': 'Atașează un brand ca scenele să folosească culorile lui și imaginile să ajungă în galeria și campaniile lui.',
      'px.scenes.h': 'Decorurile în care e pus produsul: packshot (studio alb), lifestyle (un loc real), hero (lumină dramatică), sezonier. Fiecare decor e o imagine.',
      'px.custom.h': 'Descrie propriul decor într-o linie: unde stă produsul, lumina, atmosfera. Exemplu: „pe un blat de marmură lângă busuioc proaspăt, lumină blândă de dimineață.”',
      'px.mode.h': 'Pixeli originali păstrează produsul exact ca în fotografie și compune scena în jurul lui (recomandat pentru ambalaje și etichete). Editare AI lasă modelul să re-lumineze produsul; fiecare rezultat e verificat pentru abateri și respins dacă produsul s-a schimbat.',
      'px.quality.h': 'Schiță pentru o privire rapidă, standard pentru postări sociale, premium pentru o imagine hero sau print. Creditele pe imagine cresc cu nivelul.',
      'px.aspect.h': 'Cadrul imaginilor: 1:1 pentru feed, 4:5 pentru Instagram, 9:16 pentru story, 16:9 pentru un banner de site.',
      'px.custom.ex.1.t': 'Blat de bucătărie',
      'px.custom.ex.1.b': 'pe un blat de marmură lângă busuioc proaspăt și un tocător de lemn, lumină blândă de dimineață din stânga',
      'px.custom.ex.2.t': 'În aer liber',
      'px.custom.ex.2.b': 'pe o piatră cu mușchi lângă un pârâu de munte, lumină de cer înnorat, profunzime mică',
      'px.custom.ex.3.t': 'Culoare de studio',
      'px.custom.ex.3.b': 'pe un fundal continuu în culoarea brandului, lumină blândă de sus, o umbră discretă, nimic altceva',
'px.nav': 'Studio produs', 'px.title': 'Studio foto de produs',
      'px.sub': 'Încarcă o fotografie de produs și primești packshot-uri și scene lifestyle care păstrează produsul real. Fiecare imagine este contorizată ca o imagine AI.',
      'px.photo': 'Fotografia produsului', 'px.pick': 'Alege o fotografie (PNG, JPEG sau WebP, până la 10 MB)', 'px.replace': 'Alege altă fotografie',
      'px.brand': 'Brand (opțional)', 'px.noBrand': 'Fără brand', 'px.scenes': 'Scene', 'px.custom': 'Scena ta (opțional)',
      'px.customPh': 'ex. pe un blat de marmură lângă busuioc proaspăt', 'px.mode': 'Tratarea produsului',
      'px.modeComposite': 'Pixeli originali (recomandat)', 'px.modeEdit': 'Editare AI (verificată)',
      'px.quality': 'Calitate', 'px.qLow': 'Schiță', 'px.qMed': 'Standard', 'px.qHigh': 'Premium', 'px.aspect': 'Format',
      'px.make': 'Creează imaginile', 'px.making': 'Se creează…', 'px.uploading': 'Se încarcă fotografia…', 'px.queued': 'În coadă — prima scenă începe în curând.',
      'px.needPhoto': 'Alege mai întâi o fotografie de produs.', 'px.needScene': 'Alege cel puțin o scenă.', 'px.maxScenes': 'Până la {n} scene pe rulare.',
      'px.badFile': 'Fișierul nu este o imagine PNG, JPEG sau WebP.', 'px.tooBig': 'Fotografia depășește 10 MB.',
      'px.results': 'Imagini', 'px.download': 'Descarcă', 'px.credits': '{n} credite folosite', 'px.ownKey': 'făcute pe cheia ta',
      'px.fPass': 'Produs intact', 'px.fReview': 'Verifică produsul', 'px.fReject': 'Produs modificat', 'px.failedScene': 'Această scenă nu a putut fi creată',
      'px.recent': 'Rulări recente', 'px.empty': 'Nicio rulare încă. Imaginile apar aici și în galerie.',
      'px.st.queued': 'în coadă', 'px.st.running': 'în lucru', 'px.st.succeeded': 'gata', 'px.st.failed': 'eșuat',
      'px.s.packshot': 'Packshot de studio', 'px.s.lifestyle': 'Lifestyle acasă', 'px.s.outdoor': 'În aer liber', 'px.s.flatlay': 'Flat lay',
      'px.s.luxury': 'Premium întunecat', 'px.s.seasonal': 'Sezonier',
      'px.cost': 'Această rulare rezervă {n} credite (doar imagini AI; fundalul de studio de rezervă este gratuit).',
      'px.costEdit': 'La editarea AI, o editare respinsă pentru că a schimbat produsul se taxează ca o imagine plus scena generată care o înlocuiește.'
    },
    el: {
      'px.photo.h': 'Μία φωτογραφία του προϊόντος σε απλό φόντο, εστιασμένη, με όλο το προϊόν ορατό. PNG, JPEG ή WebP έως 10 MB. Τα pixel του προϊόντος διατηρούνται· αλλάζει μόνο η σκηνή γύρω του.',
      'px.brand.h': 'Συνδέστε μια μάρκα ώστε οι σκηνές να χρησιμοποιούν τα χρώματά της και οι εικόνες να μπαίνουν στη συλλογή και στις καμπάνιες της.',
      'px.scenes.h': 'Τα σκηνικά για το προϊόν: packshot (λευκό στούντιο), lifestyle (πραγματικός χώρος), hero (δραματικό φως), εποχικό. Κάθε σκηνικό είναι μία εικόνα.',
      'px.custom.h': 'Περιγράψτε δικό σας σκηνικό σε μία γραμμή: πού στέκει το προϊόν, το φως, η διάθεση. Παράδειγμα: «σε μαρμάρινο πάγκο δίπλα σε φρέσκο βασιλικό, απαλό πρωινό φως.»',
      'px.mode.h': 'Τα αρχικά pixel κρατούν το προϊόν ακριβώς όπως φωτογραφήθηκε και συνθέτουν τη σκηνή γύρω του (συνιστάται για συσκευασίες και ετικέτες). Η επεξεργασία AI αφήνει το μοντέλο να ξαναφωτίσει το προϊόν· κάθε αποτέλεσμα ελέγχεται για απόκλιση και απορρίπτεται αν το προϊόν άλλαξε.',
      'px.quality.h': 'Πρόχειρο για γρήγορη ματιά, κανονικό για αναρτήσεις, premium για εικόνα hero ή εκτύπωση. Οι μονάδες ανά εικόνα ανεβαίνουν με το επίπεδο.',
      'px.aspect.h': 'Το κάδρο των εικόνων: 1:1 για feed, 4:5 για Instagram, 9:16 για stories, 16:9 για banner ιστοτόπου.',
      'px.custom.ex.1.t': 'Πάγκος κουζίνας',
      'px.custom.ex.1.b': 'σε μαρμάρινο πάγκο δίπλα σε φρέσκο βασιλικό και ξύλινη σανίδα, απαλό πρωινό φως από αριστερά',
      'px.custom.ex.2.t': 'Εξωτερικός χώρος',
      'px.custom.ex.2.b': 'σε βράχο με βρύα δίπλα σε ορεινό ρυάκι, συννεφιασμένο φως, ρηχό βάθος πεδίου',
      'px.custom.ex.3.t': 'Χρώμα στούντιο',
      'px.custom.ex.3.b': 'σε ενιαίο φόντο στο χρώμα της μάρκας, απαλό φως από πάνω, μια αχνή σκιά, τίποτα άλλο',
'px.nav': 'Στούντιο προϊόντος', 'px.title': 'Στούντιο φωτογραφίας προϊόντος',
      'px.sub': 'Ανεβάστε μία φωτογραφία προϊόντος και λάβετε packshot και lifestyle σκηνές που κρατούν το πραγματικό προϊόν. Κάθε εικόνα μετριέται ως μία εικόνα AI.',
      'px.photo': 'Φωτογραφία προϊόντος', 'px.pick': 'Επιλέξτε φωτογραφία (PNG, JPEG ή WebP, έως 10 MB)', 'px.replace': 'Επιλέξτε άλλη φωτογραφία',
      'px.brand': 'Μάρκα (προαιρετικό)', 'px.noBrand': 'Χωρίς μάρκα', 'px.scenes': 'Σκηνές', 'px.custom': 'Δική σας σκηνή (προαιρετικό)',
      'px.customPh': 'π.χ. σε μαρμάρινο πάγκο κουζίνας δίπλα σε φρέσκο βασιλικό', 'px.mode': 'Χειρισμός προϊόντος',
      'px.modeComposite': 'Αρχικά pixel (συνιστάται)', 'px.modeEdit': 'Επεξεργασία AI (ελέγχεται)',
      'px.quality': 'Ποιότητα', 'px.qLow': 'Πρόχειρο', 'px.qMed': 'Κανονική', 'px.qHigh': 'Premium', 'px.aspect': 'Μορφή',
      'px.make': 'Δημιουργία εικόνων', 'px.making': 'Δημιουργία…', 'px.uploading': 'Ανέβασμα φωτογραφίας…', 'px.queued': 'Στην ουρά — η πρώτη σκηνή ξεκινά σύντομα.',
      'px.needPhoto': 'Επιλέξτε πρώτα φωτογραφία προϊόντος.', 'px.needScene': 'Επιλέξτε τουλάχιστον μία σκηνή.', 'px.maxScenes': 'Έως {n} σκηνές ανά εκτέλεση.',
      'px.badFile': 'Το αρχείο δεν είναι εικόνα PNG, JPEG ή WebP.', 'px.tooBig': 'Η φωτογραφία ξεπερνά τα 10 MB.',
      'px.results': 'Εικόνες', 'px.download': 'Λήψη', 'px.credits': '{n} μονάδες χρησιμοποιήθηκαν', 'px.ownKey': 'με το δικό σας κλειδί',
      'px.fPass': 'Προϊόν ανέπαφο', 'px.fReview': 'Ελέγξτε το προϊόν', 'px.fReject': 'Το προϊόν άλλαξε', 'px.failedScene': 'Αυτή η σκηνή δεν δημιουργήθηκε',
      'px.recent': 'Πρόσφατες εκτελέσεις', 'px.empty': 'Καμία εκτέλεση ακόμη. Οι εικόνες εμφανίζονται εδώ και στη συλλογή.',
      'px.st.queued': 'σε ουρά', 'px.st.running': 'σε εξέλιξη', 'px.st.succeeded': 'έτοιμο', 'px.st.failed': 'απέτυχε',
      'px.s.packshot': 'Packshot στούντιο', 'px.s.lifestyle': 'Lifestyle στο σπίτι', 'px.s.outdoor': 'Σε εξωτερικό χώρο', 'px.s.flatlay': 'Flat lay',
      'px.s.luxury': 'Σκούρο premium', 'px.s.seasonal': 'Εποχιακό',
      'px.cost': 'Η εκτέλεση κρατά {n} μονάδες (μόνο εικόνες AI· το εφεδρικό φόντο στούντιο είναι δωρεάν).',
      'px.costEdit': 'Στην επεξεργασία AI, μια επεξεργασία που απορρίπτεται επειδή άλλαξε το προϊόν χρεώνεται ως μία εικόνα συν τη σκηνή που την αντικαθιστά.'
    },
    fr: {
      'px.photo.h': 'Une photo du produit sur fond uni, nette, produit entièrement visible. PNG, JPEG ou WebP jusqu’à 10 Mo. Les pixels du produit sont conservés ; seule la scène autour change.',
      'px.brand.h': 'Associez une marque pour que les scènes utilisent ses couleurs et que les images rejoignent sa galerie et ses campagnes.',
      'px.scenes.h': 'Les décors où placer le produit : packshot (studio blanc), lifestyle (un lieu réel), hero (lumière dramatique), saisonnier. Chaque décor donne une image.',
      'px.custom.h': 'Décrivez votre propre décor en une ligne : où le produit est posé, la lumière, l’ambiance. Exemple : « sur un plan de travail en marbre près de basilic frais, douce lumière du matin. »',
      'px.mode.h': 'Pixels d’origine garde le produit exactement comme photographié et compose la scène autour (recommandé pour emballages et étiquettes). Retouche IA laisse le modèle rééclairer le produit ; chaque résultat est vérifié et rejeté si le produit a changé.',
      'px.quality.h': 'Brouillon pour un coup d’œil, standard pour les publications, premium pour une image hero ou l’impression. Les crédits par image augmentent avec le niveau.',
      'px.aspect.h': 'Le cadre des images : 1:1 pour les fils, 4:5 pour Instagram, 9:16 pour les stories, 16:9 pour une bannière de site.',
      'px.custom.ex.1.t': 'Plan de travail',
      'px.custom.ex.1.b': 'sur un plan de travail en marbre près de basilic frais et d’une planche en bois, douce lumière du matin venant de la gauche',
      'px.custom.ex.2.t': 'Extérieur',
      'px.custom.ex.2.b': 'sur un rocher moussu au bord d’un torrent de montagne, lumière voilée, faible profondeur de champ',
      'px.custom.ex.3.t': 'Couleur studio',
      'px.custom.ex.3.b': 'sur un fond uni dans la couleur de la marque, douce lumière zénithale, une ombre légère, rien d’autre',
'px.nav': 'Studio produit', 'px.title': 'Studio photo produit',
      'px.sub': 'Importez une photo de produit et obtenez des packshots et des scènes lifestyle qui conservent le vrai produit. Chaque image est comptée comme une image IA.',
      'px.photo': 'Photo du produit', 'px.pick': 'Choisir une photo (PNG, JPEG ou WebP, 10 Mo max)', 'px.replace': 'Choisir une autre photo',
      'px.brand': 'Marque (facultatif)', 'px.noBrand': 'Sans marque', 'px.scenes': 'Scènes', 'px.custom': 'Votre scène (facultatif)',
      'px.customPh': 'ex. sur un plan de travail en marbre à côté de basilic frais', 'px.mode': 'Traitement du produit',
      'px.modeComposite': 'Pixels d’origine (recommandé)', 'px.modeEdit': 'Retouche IA (contrôlée)',
      'px.quality': 'Qualité', 'px.qLow': 'Brouillon', 'px.qMed': 'Standard', 'px.qHigh': 'Premium', 'px.aspect': 'Format',
      'px.make': 'Créer les images', 'px.making': 'Création…', 'px.uploading': 'Envoi de la photo…', 'px.queued': 'En file — la première scène démarre bientôt.',
      'px.needPhoto': 'Choisissez d’abord une photo de produit.', 'px.needScene': 'Choisissez au moins une scène.', 'px.maxScenes': 'Jusqu’à {n} scènes par exécution.',
      'px.badFile': 'Ce fichier n’est pas une image PNG, JPEG ou WebP.', 'px.tooBig': 'La photo dépasse 10 Mo.',
      'px.results': 'Images', 'px.download': 'Télécharger', 'px.credits': '{n} crédits utilisés', 'px.ownKey': 'créées avec votre clé',
      'px.fPass': 'Produit intact', 'px.fReview': 'Vérifiez le produit', 'px.fReject': 'Produit modifié', 'px.failedScene': 'Cette scène n’a pas pu être créée',
      'px.recent': 'Exécutions récentes', 'px.empty': 'Aucune exécution. Vos images apparaissent ici et dans la galerie.',
      'px.st.queued': 'en file', 'px.st.running': 'en cours', 'px.st.succeeded': 'prêt', 'px.st.failed': 'échec',
      'px.s.packshot': 'Packshot studio', 'px.s.lifestyle': 'Lifestyle à la maison', 'px.s.outdoor': 'En extérieur', 'px.s.flatlay': 'Flat lay',
      'px.s.luxury': 'Premium sombre', 'px.s.seasonal': 'Saisonnier',
      'px.cost': 'Cette exécution réserve {n} crédits (images IA seulement ; le fond studio de repli est gratuit).',
      'px.costEdit': 'En retouche IA, une retouche rejetée parce qu’elle a modifié le produit est facturée comme une image plus la scène générée qui la remplace.'
    },
    de: {
      'px.photo.h': 'Ein Foto des Produkts vor ruhigem Hintergrund, scharf, das ganze Produkt sichtbar. PNG, JPEG oder WebP bis 10 MB. Die Pixel des Produkts bleiben erhalten; nur die Szene darum ändert sich.',
      'px.brand.h': 'Eine Marke zuordnen, damit die Szenen ihre Farben nutzen und die Bilder in ihrer Galerie und ihren Kampagnen landen.',
      'px.scenes.h': 'Die Umgebungen für das Produkt: Packshot (weißes Studio), Lifestyle (ein echter Ort), Hero (dramatisches Licht), saisonal. Jede Umgebung ergibt ein Bild.',
      'px.custom.h': 'Beschreiben Sie Ihre eigene Szene in einer Zeile: wo das Produkt steht, das Licht, die Stimmung. Beispiel: „auf einer Marmorplatte neben frischem Basilikum, weiches Morgenlicht.“',
      'px.mode.h': 'Originalpixel behält das Produkt genau wie fotografiert und baut die Szene darum (empfohlen für Verpackungen und Etiketten). KI-Bearbeitung lässt das Modell das Produkt neu ausleuchten; jedes Ergebnis wird auf Abweichung geprüft und verworfen, wenn sich das Produkt verändert hat.',
      'px.quality.h': 'Entwurf für einen schnellen Blick, Standard für Social Posts, Premium für ein Hero-Bild oder Druck. Die Credits pro Bild steigen mit der Stufe.',
      'px.aspect.h': 'Das Format der Bilder: 1:1 für Feeds, 4:5 für Instagram, 9:16 für Stories, 16:9 für ein Website-Banner.',
      'px.custom.ex.1.t': 'Küchenplatte',
      'px.custom.ex.1.b': 'auf einer Marmorplatte neben frischem Basilikum und einem Holzbrett, weiches Morgenlicht von links',
      'px.custom.ex.2.t': 'Draußen',
      'px.custom.ex.2.b': 'auf einem bemoosten Stein an einem Gebirgsbach, bedecktes Licht, geringe Tiefenschärfe',
      'px.custom.ex.3.t': 'Studiofarbe',
      'px.custom.ex.3.b': 'vor einem nahtlosen Hintergrund in der Markenfarbe, weiches Licht von oben, ein zarter Schatten, sonst nichts',
'px.nav': 'Produktstudio', 'px.title': 'Produktfoto-Studio',
      'px.sub': 'Laden Sie ein Produktfoto hoch und erhalten Sie Packshots und Lifestyle-Szenen, die das echte Produkt behalten. Jedes Bild zählt wie ein KI-Bild.',
      'px.photo': 'Produktfoto', 'px.pick': 'Foto wählen (PNG, JPEG oder WebP, bis 10 MB)', 'px.replace': 'Anderes Foto wählen',
      'px.brand': 'Marke (optional)', 'px.noBrand': 'Ohne Marke', 'px.scenes': 'Szenen', 'px.custom': 'Eigene Szene (optional)',
      'px.customPh': 'z. B. auf einer Marmor-Küchenplatte neben frischem Basilikum', 'px.mode': 'Umgang mit dem Produkt',
      'px.modeComposite': 'Originalpixel (empfohlen)', 'px.modeEdit': 'KI-Bearbeitung (geprüft)',
      'px.quality': 'Qualität', 'px.qLow': 'Entwurf', 'px.qMed': 'Standard', 'px.qHigh': 'Premium', 'px.aspect': 'Format',
      'px.make': 'Bilder erstellen', 'px.making': 'Wird erstellt…', 'px.uploading': 'Foto wird hochgeladen…', 'px.queued': 'In der Warteschlange — die erste Szene startet gleich.',
      'px.needPhoto': 'Wählen Sie zuerst ein Produktfoto.', 'px.needScene': 'Wählen Sie mindestens eine Szene.', 'px.maxScenes': 'Bis zu {n} Szenen pro Lauf.',
      'px.badFile': 'Diese Datei ist kein PNG-, JPEG- oder WebP-Bild.', 'px.tooBig': 'Das Foto ist größer als 10 MB.',
      'px.results': 'Bilder', 'px.download': 'Herunterladen', 'px.credits': '{n} Credits verbraucht', 'px.ownKey': 'mit Ihrem eigenen Schlüssel',
      'px.fPass': 'Produkt unverändert', 'px.fReview': 'Produkt prüfen', 'px.fReject': 'Produkt verändert', 'px.failedScene': 'Diese Szene konnte nicht erstellt werden',
      'px.recent': 'Letzte Läufe', 'px.empty': 'Noch keine Läufe. Ihre Bilder erscheinen hier und in der Galerie.',
      'px.st.queued': 'wartet', 'px.st.running': 'läuft', 'px.st.succeeded': 'fertig', 'px.st.failed': 'fehlgeschlagen',
      'px.s.packshot': 'Studio-Packshot', 'px.s.lifestyle': 'Lifestyle zu Hause', 'px.s.outdoor': 'Im Freien', 'px.s.flatlay': 'Flat Lay',
      'px.s.luxury': 'Dunkel & Premium', 'px.s.seasonal': 'Saisonal',
      'px.cost': 'Dieser Lauf reserviert {n} Credits (nur KI-Bilder; der Studio-Hintergrund als Rückfall ist kostenlos).',
      'px.costEdit': 'Bei der KI-Bearbeitung wird eine abgelehnte Bearbeitung, die das Produkt verändert hat, als ein Bild plus die erzeugte Ersatzszene berechnet.'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });
  function T(k, vars) {
    var s = AP.t(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
  }
  if (!document.getElementById('px-css')) {
    var css = document.createElement('link');
    css.id = 'px-css'; css.rel = 'stylesheet'; css.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/product-studio.css') : '/static/product-studio.css';  // versioned URL
    document.head.appendChild(css);
  }

  var PRESETS = ['packshot', 'lifestyle', 'outdoor', 'flatlay', 'luxury', 'seasonal'];
  var MAX_SCENES = 4, MAX_BYTES = 10 * 1024 * 1024;
  // credits one picture costs per quality (the server's table, GET /product-studio/runs)
  var CREDITS = { low: 1, medium: 1, high: 3 };

  // What a run reserves: units (1 per scene, 2 per edit scene) x the quality's weight.
  function reserveCredits(nScenes, mode, quality, table) {
    var per = (table || {})[quality];
    return nScenes * (mode === 'edit' ? 2 : 1) * (per == null ? 1 : per);
  }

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
  function lbl(key, input) {
    var lab = h('label', { cls: 'px-lbl', text: T(key) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key)) : null;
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
  function tag(cls, text) { return h('span', { cls: 'px-tag ' + (cls || ''), text: text }); }
  function sceneName(s) { return PRESETS.indexOf(s) >= 0 ? T('px.s.' + s) : s; }
  function fidelityTag(v) {
    var m = { pass: ['ok', 'px.fPass'], review: ['warn', 'px.fReview'], reject: ['bad', 'px.fReject'] }[v];
    return m ? tag(m[0], T(m[1])) : null;
  }

  var S = { root: null, file: null, dataUrl: '', imageId: '', uploadedFrom: '' };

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

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error(T('px.needPhoto'))); return; }
      if (['image/png', 'image/jpeg', 'image/webp'].indexOf(file.type) < 0) { reject(new Error(T('px.badFile'))); return; }
      if (file.size > MAX_BYTES) { reject(new Error(T('px.tooBig'))); return; }
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result || '')); };
      r.onerror = function () { reject(new Error(T('px.badFile'))); };
      r.readAsDataURL(file);
    });
  }

  function shotCard(img) {
    var card = h('div', { cls: 'px-shot' });
    var src = AP.safeUrl(img.url, 'img');
    if (src) { var im = h('img', { alt: sceneName(img.scene) }); im.src = src; card.appendChild(im); }
    var m = h('div', { cls: 'm' }, [h('b', { text: sceneName(img.scene) })]);
    if (img.error) m.appendChild(tag('bad', T('px.failedScene')));
    var f = fidelityTag(img.fidelity); if (f) m.appendChild(f);
    if (src) {
      var dl = h('a', { cls: 'btn ghost sm', download: 'product-' + String(img.scene || 'shot').replace(/[^a-z0-9]+/gi, '-').slice(0, 40) + '.png', text: T('px.download') });
      dl.href = src; m.appendChild(dl);
    }
    card.appendChild(m);
    return card;
  }

  function runResults(host, run) {
    clear(host);
    var head = h('div', { cls: 'px-row' }, [h('b', { text: T('px.results') }), tag(run.status === 'succeeded' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('px.st.' + (run.status || 'queued')))]);
    if (run.credits_used != null && run.status === 'succeeded') head.appendChild(h('span', { cls: 'px-sub', text: T('px.credits', { n: run.byo ? 0 : run.credits_used }) + (run.byo ? ' · ' + T('px.ownKey') : '') }));
    host.appendChild(head);
    var grid = h('div', { cls: 'px-out' });
    (run.images || []).forEach(function (img) { grid.appendChild(shotCard(img)); });
    host.appendChild(grid);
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
        box.msg.textContent = p.message || T('px.queued');
        if (j.status === 'succeeded' || j.status === 'failed') { clearInterval(timer); onDone(j); }
      } catch (e) { /* transient */ }
      busy = false;
    }, 3000);
    return timer;
  }

  async function form(wrap) {
    var brands = [];
    try { brands = await AP.api('/brands', { quiet: true }) || []; } catch (e) { brands = []; }
    try {
      var cfg = await AP.api('/product-studio/runs?limit=1', { quiet: true });
      if (cfg && cfg.credits_per_image) CREDITS = cfg.credits_per_image;
    } catch (e) { /* keep the defaults */ }
    var card = h('div', { cls: 'px-card' });   // the view head above carries the title and subline
    // photo
    var input = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp' });
    var preview = h('img', { alt: '' }); preview.style.display = 'none';
    var hint = h('div', { cls: 'px-sub', text: T('px.pick') });
    var icon = uploadIcon();
    var drop = h('label', { cls: 'px-drop', tabindex: 0 }, [preview, icon, hint, input]);
    async function take(f) {
      try {
        S.dataUrl = await readFile(f); S.file = f; S.imageId = ''; S.uploadedFrom = '';
        preview.src = S.dataUrl; preview.style.display = 'block'; icon.style.display = 'none'; hint.textContent = T('px.replace');
      } catch (e) { AP.toast(e.message || T('px.badFile'), true); input.value = ''; }
    }
    input.addEventListener('change', function () { take(input.files && input.files[0]); });
    ['dragenter', 'dragover'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add('over'); });
    });
    ['dragleave', 'drop'].forEach(function (ev) {
      drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove('over'); });
    });
    drop.addEventListener('drop', function (e) {
      var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) take(f);
    });
    drop.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); input.click(); } });
    // options
    var brand = select([{ id: '', label: T('px.noBrand') }].concat(brands.map(function (b) { return { id: b.slug, label: b.name || b.slug }; })), brands[0] ? brands[0].slug : '');
    var chips = h('div', { cls: 'px-chips' });
    var picked = {};
    function syncChips() {
      var n = Object.keys(picked).filter(function (k) { return picked[k]; }).length;
      chips.querySelectorAll('.px-chip').forEach(function (c) {
        var cb = c.querySelector('input'); c.className = 'px-chip' + (cb.checked ? ' on' : '');
        cb.disabled = !cb.checked && n >= MAX_SCENES;
      });
      costNote();
    }
    PRESETS.forEach(function (p, i) {
      var cb = h('input', { type: 'checkbox', value: p, checked: i < 2 });
      picked[p] = i < 2;
      cb.addEventListener('change', function () { picked[p] = cb.checked; syncChips(); });
      chips.appendChild(h('label', { cls: 'px-chip' + (i < 2 ? ' on' : '') }, [cb, T('px.s.' + p)]));
    });
    var custom = h('input', { cls: 'inp', maxlength: 300, placeholder: T('px.customPh') });
    custom.addEventListener('input', costNote);
    var mode = select([{ id: 'composite', label: T('px.modeComposite') }, { id: 'edit', label: T('px.modeEdit') }], 'composite');
    mode.addEventListener('change', costNote);
    var quality = select([{ id: 'low', label: T('px.qLow') }, { id: 'medium', label: T('px.qMed') }, { id: 'high', label: T('px.qHigh') }], 'medium');
    quality.addEventListener('change', costNote);
    var aspect = select(['4:5', '1:1', '9:16', '16:9'].map(function (a) { return { id: a, label: a }; }), '4:5');
    var note = h('div', { cls: 'px-note' });
    function scenes() {
      var out = PRESETS.filter(function (p) { return picked[p]; });
      var c = (custom.value || '').trim();
      if (c.length >= 3) out.push(c.slice(0, 300));
      return out.slice(0, MAX_SCENES);
    }
    function costNote() {
      var n = reserveCredits(scenes().length, mode.value, quality.value, CREDITS);
      note.textContent = n ? T('px.cost', { n: n }) + (mode.value === 'edit' ? ' ' + T('px.costEdit') : '') + ' ' +
        T('px.maxScenes', { n: MAX_SCENES }) : T('px.needScene');
    }
    costNote();
    var out = h('div', {});
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('px.make') });
    go.addEventListener('click', async function () {
      var sc = scenes();
      if (!S.dataUrl) { AP.toast(T('px.needPhoto'), true); return; }
      if (!sc.length) { AP.toast(T('px.needScene'), true); return; }
      go.disabled = true; go.textContent = T('px.uploading');
      try {
        if (!S.imageId || S.uploadedFrom !== S.dataUrl) {
          var up = await AP.api('/media/upload', { method: 'POST', body: { image: S.dataUrl } });
          S.imageId = up.id || up.image_id; S.uploadedFrom = S.dataUrl;
        }
        go.textContent = T('px.making');
        var r = await AP.api('/product-studio/shots', { method: 'POST', body: {
          image_id: S.imageId, brand: brand.value || null, scenes: sc, mode: mode.value, quality: quality.value, aspect: aspect.value } });
        clear(out);
        var bar = h('i', {}); bar.style.width = '4%';
        var box = { el: h('div', {}, [h('div', { cls: 'px-bar' }, [bar]), h('div', { cls: 'px-sub', text: T('px.queued') })]), bar: bar };
        box.msg = box.el.lastChild;
        out.appendChild(box.el);
        watch(r.job_id, box, function (j) {
          if (j.status === 'failed') { AP.toast(T('px.st.failed') + ': ' + (j.error || ''), true); }
          var run = j.result || { status: j.status, images: [], error: j.error };
          runResults(out, run);
          recent(wrap);
        });
      } catch (e) { /* toasted */ }
      finally { go.disabled = false; go.textContent = T('px.make'); }
    });
    card.appendChild(h('div', { cls: 'px-grid' }, [
      h('div', {}, [lbl('px.photo', drop)]),
      h('div', {}, [lbl('px.brand', brand), lbl('px.scenes', chips), lbl('px.custom', custom),
        h('div', { cls: 'px-grid' }, [lbl('px.mode', mode), lbl('px.quality', quality), lbl('px.aspect', aspect)]), note])]));
    card.appendChild(h('div', { cls: 'px-row' }, [go]));
    card.appendChild(out);
    return card;
  }

  async function recent(wrap) {
    var host = wrap.querySelector('.px-recent');
    if (!host) { host = h('div', { cls: 'px-card px-recent' }); wrap.appendChild(host); }
    clear(host);
    host.appendChild(h('h2', { text: T('px.recent') }));
    var data;
    try { data = await AP.api('/product-studio/runs?limit=12', { quiet: true }); } catch (e) { data = { runs: [] }; }
    var runs = data.runs || [];
    if (!runs.length) { host.appendChild(h('div', { cls: 'px-sub', text: T('px.empty') })); return; }
    var list = h('div', { cls: 'px-runs' });
    runs.forEach(function (run) {
      var row = h('div', { cls: 'px-run' });
      (run.images || []).slice(0, 4).forEach(function (img) {
        var src = AP.safeUrl(img.url, 'img'); if (!src) return;
        var a = h('a', { href: src, target: '_blank', rel: 'noopener' }); var im = h('img', { alt: sceneName(img.scene) }); im.src = src; a.appendChild(im); row.appendChild(a);
      });
      row.appendChild(h('div', {}, [h('b', { text: (run.scenes || []).map(sceneName).join(' · ') }),
        h('div', { cls: 'px-row' }, [tag(run.status === 'succeeded' ? 'ok' : (run.status === 'failed' ? 'bad' : ''), T('px.st.' + (run.status || 'queued'))),
          run.status === 'succeeded' ? h('span', { cls: 'px-sub', text: T('px.credits', { n: run.byo ? 0 : (run.credits_used || 0) }) + (run.byo ? ' · ' + T('px.ownKey') : '') }) : null])]));
      list.appendChild(row);
    });
    host.appendChild(list);
  }

  async function render(el) {
    S.root = el; clear(el);
    var wrap = h('div', { cls: 'px' }, [h('h1', { text: T('px.title') }), h('p', { cls: 'px-sub px-lede', text: T('px.sub') })]);
    el.appendChild(wrap);
    wrap.appendChild(await form(wrap));
    recent(wrap);
  }

  AP.registerView({ id: 'product', label: 'px.nav', icon: 'image', order: 25, render: render });
})(window.AdPilot);
