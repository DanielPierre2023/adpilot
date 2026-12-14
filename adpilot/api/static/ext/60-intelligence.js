// Intelligence extension: Creative Score badge + fix panel on every generated card,
// Brand Memory editor, Competitor radar, Market expansion and the EU compliance view.
// Uses only the window.AdPilot API (ARCHITECTURE.md > Extension contracts). Every DOM
// node is built with textContent / attributes (no innerHTML), listeners are attached
// with addEventListener, URLs go through AdPilot.safeUrl.
(function (AP) {
  if (!AP || !AP.i18n) return;

  var L = {
    en: {
      'ip.score': 'Score', 'ip.scoring': 'Scoring…', 'ip.scoreTitle': 'Creative score', 'ip.breakdown': 'Breakdown',
      'ip.issues': 'Issues', 'ip.fixes': 'One-click fixes', 'ip.apply': 'Apply', 'ip.applied': 'Fix applied',
      'ip.noIssues': 'No issues found', 'ip.approve': 'Approve', 'ip.reject': 'Reject',
      'ip.learned': 'Feedback saved — brand memory updated', 'ip.close': 'Close', 'ip.pickBrand': 'Select a brand first',
      'ip.c.text_density': 'Text density', 'ip.c.contrast': 'Contrast', 'ip.c.legibility': 'Legibility',
      'ip.c.safe_zone': 'Safe zones', 'ip.c.brand_visibility': 'Brand visibility', 'ip.c.attention': 'Attention',
      'ip.c.hook': 'Hook', 'ip.c.offer': 'Offer clarity', 'ip.c.cta': 'Call to action', 'ip.c.policy': 'Policy risk',
      'ip.g.excellent': 'Excellent', 'ip.g.good': 'Good', 'ip.g.fair': 'Fair', 'ip.g.weak': 'Weak',
      'ip.nav.memory': 'Brand memory', 'ip.nav.radar': 'Competitor radar', 'ip.nav.markets': 'Markets',
      'ip.nav.compliance': 'Compliance',
      'ip.m.sub': 'Injected into every generation for this brand. The system learns from your approvals, rejections and results.',
      'ip.m.voice': 'Voice', 'ip.m.tone': 'Tone', 'ip.m.claims': 'Approved claims (one per line)',
      'ip.m.disclaimers': 'Mandatory disclaimers (one per line; prefix markets like "DE,AT: ")',
      'ip.m.banned': 'Banned words (comma separated)', 'ip.m.competitors': 'Competitors (one per line: name | domain | Facebook Page id)',
      'ip.m.products': 'Products (one per line: name | notes)', 'ip.m.style': 'Visual style notes (one per line)',
      'ip.m.markets': 'Markets (country codes, comma separated)', 'ip.m.regulated': 'Regulated categories',
      'ip.m.learning': 'Learn from approvals, rejections and results', 'ip.m.wins': 'Works for this brand',
      'ip.m.avoid': 'Avoid', 'ip.m.versions': 'Versions', 'ip.m.restore': 'Restore', 'ip.m.preview': 'Preview prompt',
      'ip.m.saved': 'Brand memory saved', 'ip.m.conflict': 'Someone else saved this memory — reloaded', 'ip.m.version': 'Version',
      'ip.t.casual': 'Casual', 'ip.t.formal': 'Formal', 'ip.t.serious': 'Serious', 'ip.t.playful': 'Playful',
      'ip.t.understated': 'Understated', 'ip.t.bold': 'Bold', 'ip.t.rational': 'Rational', 'ip.t.emotional': 'Emotional',
      'ip.t.classic': 'Classic', 'ip.t.modern': 'Modern',
      'ip.t.balanced': 'Balanced',
      'ip.cat.health': 'Health', 'ip.cat.finance': 'Finance', 'ip.cat.real_estate': 'Real estate', 'ip.cat.alcohol': 'Alcohol',
      'ip.cat.gambling': 'Gambling', 'ip.cat.crypto': 'Crypto',
      'ip.r.sub': 'What competitors run, which angles they own and where the gaps are.',
      'ip.r.countries': 'Countries (EU/UK codes)', 'ip.r.terms': 'Search terms (optional)', 'ip.r.sites': 'Also read competitor websites',
      'ip.r.scan': 'Scan competitors', 'ip.r.noLib': 'Meta Ad Library is not connected — only competitor websites are read.',
      'ip.r.clusters': 'Message clusters', 'ip.r.gaps': 'Angle gap', 'ip.r.ads': 'Competitor ads', 'ip.r.beat': 'Beat this ad',
      'ip.r.generate': 'Generate from this brief', 'ip.r.view': 'View in Ad Library', 'ip.r.dim': 'Angle', 'ip.r.them': 'Competitors',
      'ip.r.you': 'You', 'ip.r.status': 'Gap', 'ip.r.empty': 'No scan yet.', 'ip.r.addComp': 'Add competitors in Brand memory first.',
      'ip.s.open': 'open', 'ip.s.they_own': 'they own', 'ip.s.you_own': 'you own', 'ip.s.contested': 'contested',
      'ip.x.sub': 'Native copy, local prices, occasions and visual direction for each country.',
      'ip.x.headline': 'Headline', 'ip.x.primary': 'Primary text', 'ip.x.cta': 'CTA', 'ip.x.visual': 'Visual direction',
      'ip.x.price': 'Price (optional)', 'ip.x.currency': 'Price currency', 'ip.x.markets': 'Target countries (max 10)', 'ip.x.go': 'Localise',
      'ip.x.holidays': 'Local occasions', 'ip.x.notes': 'Cultural notes', 'ip.x.needs': 'Not translated — add an LLM key for native copy',
      'ip.x.gen': 'Generate this variant', 'ip.x.fromLast': 'Use the last generated ad',
      'ip.k.sub': 'EU AI Act marking, platform AI labels and regulated-claims checks.',
      'ip.k.c2pa': 'Content credentials (C2PA)', 'ip.k.c2paOn': 'Signing on', 'ip.k.c2paOff': 'XMP marking only (no signing certificate)',
      'ip.k.flags': 'Platform AI labels', 'ip.k.api': 'API flag', 'ip.k.meta': 'From file metadata', 'ip.k.check': 'Check copy',
      'ip.k.text': 'Ad text', 'ip.k.market': 'Market', 'ip.k.lang': 'Language', 'ip.k.fixed': 'Compliant version',
      'ip.k.copy': 'Copy', 'ip.k.copied': 'Copied', 'ip.k.blocked': 'Not allowed in this market', 'ip.k.network': 'Network',
      'ip.gen.done': 'Variants generated'
    },
    ro: {
      'ip.score': 'Scor', 'ip.scoring': 'Se calculează…', 'ip.scoreTitle': 'Scor creativ', 'ip.breakdown': 'Detaliere',
      'ip.issues': 'Probleme', 'ip.fixes': 'Corecturi dintr-un clic', 'ip.apply': 'Aplică', 'ip.applied': 'Corectură aplicată',
      'ip.noIssues': 'Nicio problemă găsită', 'ip.approve': 'Aprobă', 'ip.reject': 'Respinge',
      'ip.learned': 'Feedback salvat — memoria brandului a fost actualizată', 'ip.close': 'Închide', 'ip.pickBrand': 'Alege mai întâi un brand',
      'ip.c.text_density': 'Densitate text', 'ip.c.contrast': 'Contrast', 'ip.c.legibility': 'Lizibilitate',
      'ip.c.safe_zone': 'Zone sigure', 'ip.c.brand_visibility': 'Vizibilitate brand', 'ip.c.attention': 'Atenție',
      'ip.c.hook': 'Cârlig', 'ip.c.offer': 'Claritatea ofertei', 'ip.c.cta': 'Îndemn la acțiune', 'ip.c.policy': 'Risc de politică',
      'ip.g.excellent': 'Excelent', 'ip.g.good': 'Bun', 'ip.g.fair': 'Acceptabil', 'ip.g.weak': 'Slab',
      'ip.nav.memory': 'Memoria brandului', 'ip.nav.radar': 'Radar concurență', 'ip.nav.markets': 'Piețe',
      'ip.nav.compliance': 'Conformitate',
      'ip.m.sub': 'Este inclusă în fiecare generare pentru acest brand. Sistemul învață din aprobări, respingeri și rezultate.',
      'ip.m.voice': 'Voce', 'ip.m.tone': 'Ton', 'ip.m.claims': 'Afirmații aprobate (una pe linie)',
      'ip.m.disclaimers': 'Mențiuni obligatorii (una pe linie; prefixează piețele ca „DE,AT: ”)',
      'ip.m.banned': 'Cuvinte interzise (separate prin virgulă)', 'ip.m.competitors': 'Concurenți (unul pe linie: nume | domeniu | ID pagină Facebook)',
      'ip.m.products': 'Produse (unul pe linie: nume | note)', 'ip.m.style': 'Note de stil vizual (una pe linie)',
      'ip.m.markets': 'Piețe (coduri de țară, separate prin virgulă)', 'ip.m.regulated': 'Categorii reglementate',
      'ip.m.learning': 'Învață din aprobări, respingeri și rezultate', 'ip.m.wins': 'Funcționează pentru acest brand',
      'ip.m.avoid': 'De evitat', 'ip.m.versions': 'Versiuni', 'ip.m.restore': 'Restaurează', 'ip.m.preview': 'Previzualizează promptul',
      'ip.m.saved': 'Memoria brandului a fost salvată', 'ip.m.conflict': 'Altcineva a salvat această memorie — reîncărcată', 'ip.m.version': 'Versiunea',
      'ip.t.casual': 'Relaxat', 'ip.t.formal': 'Formal', 'ip.t.serious': 'Serios', 'ip.t.playful': 'Jucăuș',
      'ip.t.understated': 'Discret', 'ip.t.bold': 'Îndrăzneț', 'ip.t.rational': 'Rațional', 'ip.t.emotional': 'Emoțional',
      'ip.t.classic': 'Clasic', 'ip.t.modern': 'Modern',
      'ip.t.balanced': 'Echilibrat',
      'ip.cat.health': 'Sănătate', 'ip.cat.finance': 'Finanțe', 'ip.cat.real_estate': 'Imobiliare', 'ip.cat.alcohol': 'Alcool',
      'ip.cat.gambling': 'Jocuri de noroc', 'ip.cat.crypto': 'Cripto',
      'ip.r.sub': 'Ce rulează concurenții, ce unghiuri dețin și unde sunt golurile.',
      'ip.r.countries': 'Țări (coduri UE/UK)', 'ip.r.terms': 'Termeni de căutare (opțional)', 'ip.r.sites': 'Citește și site-urile concurenților',
      'ip.r.scan': 'Scanează concurența', 'ip.r.noLib': 'Meta Ad Library nu este conectată — se citesc doar site-urile concurenților.',
      'ip.r.clusters': 'Grupuri de mesaje', 'ip.r.gaps': 'Goluri de unghi', 'ip.r.ads': 'Reclamele concurenților', 'ip.r.beat': 'Depășește reclama',
      'ip.r.generate': 'Generează din acest brief', 'ip.r.view': 'Vezi în Ad Library', 'ip.r.dim': 'Unghi', 'ip.r.them': 'Concurenți',
      'ip.r.you': 'Tu', 'ip.r.status': 'Gol', 'ip.r.empty': 'Nicio scanare încă.', 'ip.r.addComp': 'Adaugă mai întâi concurenți în Memoria brandului.',
      'ip.s.open': 'liber', 'ip.s.they_own': 'al lor', 'ip.s.you_own': 'al tău', 'ip.s.contested': 'disputat',
      'ip.x.sub': 'Text nativ, prețuri locale, ocazii și direcție vizuală pentru fiecare țară.',
      'ip.x.headline': 'Titlu', 'ip.x.primary': 'Text principal', 'ip.x.cta': 'CTA', 'ip.x.visual': 'Direcție vizuală',
      'ip.x.price': 'Preț (opțional)', 'ip.x.currency': 'Moneda prețului', 'ip.x.markets': 'Țări țintă (max. 10)', 'ip.x.go': 'Localizează',
      'ip.x.holidays': 'Ocazii locale', 'ip.x.notes': 'Note culturale', 'ip.x.needs': 'Netradus — adaugă o cheie LLM pentru text nativ',
      'ip.x.gen': 'Generează această variantă', 'ip.x.fromLast': 'Folosește ultima reclamă generată',
      'ip.k.sub': 'Marcaj AI Act UE, etichete AI pe platforme și verificări pentru afirmații reglementate.',
      'ip.k.c2pa': 'Credențiale de conținut (C2PA)', 'ip.k.c2paOn': 'Semnare activă', 'ip.k.c2paOff': 'Doar marcaj XMP (fără certificat de semnare)',
      'ip.k.flags': 'Etichete AI pe platforme', 'ip.k.api': 'Indicator API', 'ip.k.meta': 'Din metadatele fișierului', 'ip.k.check': 'Verifică textul',
      'ip.k.text': 'Textul reclamei', 'ip.k.market': 'Piață', 'ip.k.lang': 'Limbă', 'ip.k.fixed': 'Versiune conformă',
      'ip.k.copy': 'Copiază', 'ip.k.copied': 'Copiat', 'ip.k.blocked': 'Nepermis pe această piață', 'ip.k.network': 'Rețea',
      'ip.gen.done': 'Variante generate'
    },
    el: {
      'ip.score': 'Βαθμός', 'ip.scoring': 'Υπολογισμός…', 'ip.scoreTitle': 'Βαθμολογία δημιουργικού', 'ip.breakdown': 'Ανάλυση',
      'ip.issues': 'Ζητήματα', 'ip.fixes': 'Διορθώσεις με ένα κλικ', 'ip.apply': 'Εφαρμογή', 'ip.applied': 'Η διόρθωση εφαρμόστηκε',
      'ip.noIssues': 'Δεν βρέθηκαν ζητήματα', 'ip.approve': 'Έγκριση', 'ip.reject': 'Απόρριψη',
      'ip.learned': 'Το σχόλιο αποθηκεύτηκε — η μνήμη μάρκας ενημερώθηκε', 'ip.close': 'Κλείσιμο', 'ip.pickBrand': 'Επιλέξτε πρώτα μάρκα',
      'ip.c.text_density': 'Πυκνότητα κειμένου', 'ip.c.contrast': 'Αντίθεση', 'ip.c.legibility': 'Αναγνωσιμότητα',
      'ip.c.safe_zone': 'Ασφαλείς ζώνες', 'ip.c.brand_visibility': 'Ορατότητα μάρκας', 'ip.c.attention': 'Προσοχή',
      'ip.c.hook': 'Άγκιστρο', 'ip.c.offer': 'Σαφήνεια προσφοράς', 'ip.c.cta': 'Παρότρυνση', 'ip.c.policy': 'Κίνδυνος πολιτικής',
      'ip.g.excellent': 'Εξαιρετικό', 'ip.g.good': 'Καλό', 'ip.g.fair': 'Μέτριο', 'ip.g.weak': 'Αδύναμο',
      'ip.nav.memory': 'Μνήμη μάρκας', 'ip.nav.radar': 'Ραντάρ ανταγωνισμού', 'ip.nav.markets': 'Αγορές',
      'ip.nav.compliance': 'Συμμόρφωση',
      'ip.m.sub': 'Ενσωματώνεται σε κάθε δημιουργία για αυτή τη μάρκα. Το σύστημα μαθαίνει από εγκρίσεις, απορρίψεις και αποτελέσματα.',
      'ip.m.voice': 'Φωνή', 'ip.m.tone': 'Τόνος', 'ip.m.claims': 'Εγκεκριμένοι ισχυρισμοί (ένας ανά γραμμή)',
      'ip.m.disclaimers': 'Υποχρεωτικές δηλώσεις (μία ανά γραμμή· πρόθεμα αγορών π.χ. «DE,AT: »)',
      'ip.m.banned': 'Απαγορευμένες λέξεις (χωρισμένες με κόμμα)', 'ip.m.competitors': 'Ανταγωνιστές (ένας ανά γραμμή: όνομα | τομέας | ID σελίδας Facebook)',
      'ip.m.products': 'Προϊόντα (ένα ανά γραμμή: όνομα | σημειώσεις)', 'ip.m.style': 'Σημειώσεις οπτικού ύφους (μία ανά γραμμή)',
      'ip.m.markets': 'Αγορές (κωδικοί χωρών, με κόμμα)', 'ip.m.regulated': 'Ρυθμιζόμενες κατηγορίες',
      'ip.m.learning': 'Μάθηση από εγκρίσεις, απορρίψεις και αποτελέσματα', 'ip.m.wins': 'Λειτουργεί για τη μάρκα',
      'ip.m.avoid': 'Αποφυγή', 'ip.m.versions': 'Εκδόσεις', 'ip.m.restore': 'Επαναφορά', 'ip.m.preview': 'Προεπισκόπηση prompt',
      'ip.m.saved': 'Η μνήμη μάρκας αποθηκεύτηκε', 'ip.m.conflict': 'Κάποιος άλλος αποθήκευσε αυτή τη μνήμη — επαναφορτώθηκε', 'ip.m.version': 'Έκδοση',
      'ip.t.casual': 'Χαλαρό', 'ip.t.formal': 'Επίσημο', 'ip.t.serious': 'Σοβαρό', 'ip.t.playful': 'Παιχνιδιάρικο',
      'ip.t.understated': 'Συγκρατημένο', 'ip.t.bold': 'Τολμηρό', 'ip.t.rational': 'Λογικό', 'ip.t.emotional': 'Συναισθηματικό',
      'ip.t.classic': 'Κλασικό', 'ip.t.modern': 'Μοντέρνο',
      'ip.t.balanced': 'Ισορροπημένο',
      'ip.cat.health': 'Υγεία', 'ip.cat.finance': 'Χρηματοοικονομικά', 'ip.cat.real_estate': 'Ακίνητα', 'ip.cat.alcohol': 'Αλκοόλ',
      'ip.cat.gambling': 'Τυχερά παιχνίδια', 'ip.cat.crypto': 'Κρυπτο',
      'ip.r.sub': 'Τι προβάλλουν οι ανταγωνιστές, ποιες οπτικές κατέχουν και πού υπάρχουν κενά.',
      'ip.r.countries': 'Χώρες (κωδικοί ΕΕ/ΗΒ)', 'ip.r.terms': 'Όροι αναζήτησης (προαιρετικά)', 'ip.r.sites': 'Ανάγνωση και των ιστοτόπων ανταγωνιστών',
      'ip.r.scan': 'Σάρωση ανταγωνιστών', 'ip.r.noLib': 'Η Meta Ad Library δεν είναι συνδεδεμένη — διαβάζονται μόνο οι ιστότοποι ανταγωνιστών.',
      'ip.r.clusters': 'Ομάδες μηνυμάτων', 'ip.r.gaps': 'Κενά οπτικής', 'ip.r.ads': 'Διαφημίσεις ανταγωνιστών', 'ip.r.beat': 'Ξεπεράστε αυτή τη διαφήμιση',
      'ip.r.generate': 'Δημιουργία από αυτό το brief', 'ip.r.view': 'Προβολή στην Ad Library', 'ip.r.dim': 'Οπτική', 'ip.r.them': 'Ανταγωνιστές',
      'ip.r.you': 'Εσείς', 'ip.r.status': 'Κενό', 'ip.r.empty': 'Καμία σάρωση ακόμη.', 'ip.r.addComp': 'Προσθέστε πρώτα ανταγωνιστές στη Μνήμη μάρκας.',
      'ip.s.open': 'ελεύθερο', 'ip.s.they_own': 'δικό τους', 'ip.s.you_own': 'δικό σας', 'ip.s.contested': 'διεκδικούμενο',
      'ip.x.sub': 'Εγγενές κείμενο, τοπικές τιμές, περιστάσεις και οπτική κατεύθυνση για κάθε χώρα.',
      'ip.x.headline': 'Τίτλος', 'ip.x.primary': 'Κύριο κείμενο', 'ip.x.cta': 'CTA', 'ip.x.visual': 'Οπτική κατεύθυνση',
      'ip.x.price': 'Τιμή (προαιρετικά)', 'ip.x.currency': 'Νόμισμα τιμής', 'ip.x.markets': 'Χώρες-στόχοι (έως 10)', 'ip.x.go': 'Τοπικοποίηση',
      'ip.x.holidays': 'Τοπικές περιστάσεις', 'ip.x.notes': 'Πολιτισμικές σημειώσεις', 'ip.x.needs': 'Χωρίς μετάφραση — προσθέστε κλειδί LLM για εγγενές κείμενο',
      'ip.x.gen': 'Δημιουργία αυτής της παραλλαγής', 'ip.x.fromLast': 'Χρήση της τελευταίας διαφήμισης',
      'ip.k.sub': 'Σήμανση AI Act της ΕΕ, ετικέτες AI στις πλατφόρμες και έλεγχοι ρυθμιζόμενων ισχυρισμών.',
      'ip.k.c2pa': 'Διαπιστευτήρια περιεχομένου (C2PA)', 'ip.k.c2paOn': 'Υπογραφή ενεργή', 'ip.k.c2paOff': 'Μόνο σήμανση XMP (χωρίς πιστοποιητικό υπογραφής)',
      'ip.k.flags': 'Ετικέτες AI στις πλατφόρμες', 'ip.k.api': 'Σημαία API', 'ip.k.meta': 'Από τα μεταδεδομένα αρχείου', 'ip.k.check': 'Έλεγχος κειμένου',
      'ip.k.text': 'Κείμενο διαφήμισης', 'ip.k.market': 'Αγορά', 'ip.k.lang': 'Γλώσσα', 'ip.k.fixed': 'Συμμορφωμένη εκδοχή',
      'ip.k.copy': 'Αντιγραφή', 'ip.k.copied': 'Αντιγράφηκε', 'ip.k.blocked': 'Δεν επιτρέπεται σε αυτή την αγορά', 'ip.k.network': 'Δίκτυο',
      'ip.gen.done': 'Οι παραλλαγές δημιουργήθηκαν'
    },
    fr: {
      'ip.score': 'Score', 'ip.scoring': 'Calcul…', 'ip.scoreTitle': 'Score créatif', 'ip.breakdown': 'Détail',
      'ip.issues': 'Problèmes', 'ip.fixes': 'Corrections en un clic', 'ip.apply': 'Appliquer', 'ip.applied': 'Correction appliquée',
      'ip.noIssues': 'Aucun problème détecté', 'ip.approve': 'Approuver', 'ip.reject': 'Rejeter',
      'ip.learned': 'Retour enregistré — mémoire de marque mise à jour', 'ip.close': 'Fermer', 'ip.pickBrand': 'Choisissez d’abord une marque',
      'ip.c.text_density': 'Densité de texte', 'ip.c.contrast': 'Contraste', 'ip.c.legibility': 'Lisibilité',
      'ip.c.safe_zone': 'Zones sûres', 'ip.c.brand_visibility': 'Visibilité de la marque', 'ip.c.attention': 'Attention',
      'ip.c.hook': 'Accroche', 'ip.c.offer': 'Clarté de l’offre', 'ip.c.cta': 'Appel à l’action', 'ip.c.policy': 'Risque de règles',
      'ip.g.excellent': 'Excellent', 'ip.g.good': 'Bon', 'ip.g.fair': 'Moyen', 'ip.g.weak': 'Faible',
      'ip.nav.memory': 'Mémoire de marque', 'ip.nav.radar': 'Radar concurrents', 'ip.nav.markets': 'Marchés',
      'ip.nav.compliance': 'Conformité',
      'ip.m.sub': 'Injectée dans chaque génération pour cette marque. Le système apprend de vos validations, rejets et résultats.',
      'ip.m.voice': 'Voix', 'ip.m.tone': 'Ton', 'ip.m.claims': 'Allégations approuvées (une par ligne)',
      'ip.m.disclaimers': 'Mentions obligatoires (une par ligne ; préfixez les marchés, ex. « DE,AT: »)',
      'ip.m.banned': 'Mots interdits (séparés par des virgules)', 'ip.m.competitors': 'Concurrents (un par ligne : nom | domaine | ID de Page Facebook)',
      'ip.m.products': 'Produits (un par ligne : nom | notes)', 'ip.m.style': 'Notes de style visuel (une par ligne)',
      'ip.m.markets': 'Marchés (codes pays, séparés par des virgules)', 'ip.m.regulated': 'Catégories réglementées',
      'ip.m.learning': 'Apprendre des validations, rejets et résultats', 'ip.m.wins': 'Fonctionne pour cette marque',
      'ip.m.avoid': 'À éviter', 'ip.m.versions': 'Versions', 'ip.m.restore': 'Restaurer', 'ip.m.preview': 'Aperçu du prompt',
      'ip.m.saved': 'Mémoire de marque enregistrée', 'ip.m.conflict': 'Quelqu’un d’autre a enregistré cette mémoire — rechargée', 'ip.m.version': 'Version',
      'ip.t.casual': 'Décontracté', 'ip.t.formal': 'Formel', 'ip.t.serious': 'Sérieux', 'ip.t.playful': 'Ludique',
      'ip.t.understated': 'Sobre', 'ip.t.bold': 'Audacieux', 'ip.t.rational': 'Rationnel', 'ip.t.emotional': 'Émotionnel',
      'ip.t.classic': 'Classique', 'ip.t.modern': 'Moderne',
      'ip.t.balanced': 'Équilibré',
      'ip.cat.health': 'Santé', 'ip.cat.finance': 'Finance', 'ip.cat.real_estate': 'Immobilier', 'ip.cat.alcohol': 'Alcool',
      'ip.cat.gambling': 'Jeux d’argent', 'ip.cat.crypto': 'Crypto',
      'ip.r.sub': 'Ce que diffusent les concurrents, les angles qu’ils occupent et les espaces libres.',
      'ip.r.countries': 'Pays (codes UE/RU)', 'ip.r.terms': 'Termes de recherche (facultatif)', 'ip.r.sites': 'Lire aussi les sites des concurrents',
      'ip.r.scan': 'Analyser les concurrents', 'ip.r.noLib': 'Meta Ad Library n’est pas connectée — seuls les sites des concurrents sont lus.',
      'ip.r.clusters': 'Groupes de messages', 'ip.r.gaps': 'Écart d’angles', 'ip.r.ads': 'Publicités concurrentes', 'ip.r.beat': 'Battre cette publicité',
      'ip.r.generate': 'Générer depuis ce brief', 'ip.r.view': 'Voir dans Ad Library', 'ip.r.dim': 'Angle', 'ip.r.them': 'Concurrents',
      'ip.r.you': 'Vous', 'ip.r.status': 'Écart', 'ip.r.empty': 'Aucune analyse pour l’instant.', 'ip.r.addComp': 'Ajoutez d’abord des concurrents dans la Mémoire de marque.',
      'ip.s.open': 'libre', 'ip.s.they_own': 'à eux', 'ip.s.you_own': 'à vous', 'ip.s.contested': 'disputé',
      'ip.x.sub': 'Texte natif, prix locaux, occasions et direction visuelle pour chaque pays.',
      'ip.x.headline': 'Titre', 'ip.x.primary': 'Texte principal', 'ip.x.cta': 'CTA', 'ip.x.visual': 'Direction visuelle',
      'ip.x.price': 'Prix (facultatif)', 'ip.x.currency': 'Devise du prix', 'ip.x.markets': 'Pays cibles (10 max.)', 'ip.x.go': 'Localiser',
      'ip.x.holidays': 'Occasions locales', 'ip.x.notes': 'Notes culturelles', 'ip.x.needs': 'Non traduit — ajoutez une clé LLM pour un texte natif',
      'ip.x.gen': 'Générer cette variante', 'ip.x.fromLast': 'Utiliser la dernière publicité générée',
      'ip.k.sub': 'Marquage AI Act de l’UE, étiquettes IA des plateformes et contrôle des allégations réglementées.',
      'ip.k.c2pa': 'Identifiants de contenu (C2PA)', 'ip.k.c2paOn': 'Signature active', 'ip.k.c2paOff': 'Marquage XMP seulement (pas de certificat de signature)',
      'ip.k.flags': 'Étiquettes IA des plateformes', 'ip.k.api': 'Indicateur API', 'ip.k.meta': 'Depuis les métadonnées du fichier', 'ip.k.check': 'Vérifier le texte',
      'ip.k.text': 'Texte de la publicité', 'ip.k.market': 'Marché', 'ip.k.lang': 'Langue', 'ip.k.fixed': 'Version conforme',
      'ip.k.copy': 'Copier', 'ip.k.copied': 'Copié', 'ip.k.blocked': 'Interdit sur ce marché', 'ip.k.network': 'Réseau',
      'ip.gen.done': 'Variantes générées'
    },
    de: {
      'ip.score': 'Score', 'ip.scoring': 'Wird bewertet…', 'ip.scoreTitle': 'Creative-Score', 'ip.breakdown': 'Aufschlüsselung',
      'ip.issues': 'Probleme', 'ip.fixes': 'Korrekturen per Klick', 'ip.apply': 'Anwenden', 'ip.applied': 'Korrektur angewendet',
      'ip.noIssues': 'Keine Probleme gefunden', 'ip.approve': 'Freigeben', 'ip.reject': 'Ablehnen',
      'ip.learned': 'Feedback gespeichert — Markengedächtnis aktualisiert', 'ip.close': 'Schließen', 'ip.pickBrand': 'Wählen Sie zuerst eine Marke',
      'ip.c.text_density': 'Textdichte', 'ip.c.contrast': 'Kontrast', 'ip.c.legibility': 'Lesbarkeit',
      'ip.c.safe_zone': 'Sichere Zonen', 'ip.c.brand_visibility': 'Markensichtbarkeit', 'ip.c.attention': 'Aufmerksamkeit',
      'ip.c.hook': 'Hook', 'ip.c.offer': 'Klarheit des Angebots', 'ip.c.cta': 'Handlungsaufruf', 'ip.c.policy': 'Richtlinienrisiko',
      'ip.g.excellent': 'Exzellent', 'ip.g.good': 'Gut', 'ip.g.fair': 'Mittel', 'ip.g.weak': 'Schwach',
      'ip.nav.memory': 'Markengedächtnis', 'ip.nav.radar': 'Wettbewerbsradar', 'ip.nav.markets': 'Märkte',
      'ip.nav.compliance': 'Compliance',
      'ip.m.sub': 'Fließt in jede Generierung dieser Marke ein. Das System lernt aus Freigaben, Ablehnungen und Ergebnissen.',
      'ip.m.voice': 'Stimme', 'ip.m.tone': 'Tonalität', 'ip.m.claims': 'Freigegebene Aussagen (eine pro Zeile)',
      'ip.m.disclaimers': 'Pflichthinweise (einer pro Zeile; Märkte voranstellen, z. B. „DE,AT: “)',
      'ip.m.banned': 'Verbotene Wörter (durch Komma getrennt)', 'ip.m.competitors': 'Wettbewerber (einer pro Zeile: Name | Domain | Facebook-Seiten-ID)',
      'ip.m.products': 'Produkte (eines pro Zeile: Name | Notizen)', 'ip.m.style': 'Notizen zum visuellen Stil (eine pro Zeile)',
      'ip.m.markets': 'Märkte (Ländercodes, durch Komma getrennt)', 'ip.m.regulated': 'Regulierte Kategorien',
      'ip.m.learning': 'Aus Freigaben, Ablehnungen und Ergebnissen lernen', 'ip.m.wins': 'Funktioniert für diese Marke',
      'ip.m.avoid': 'Vermeiden', 'ip.m.versions': 'Versionen', 'ip.m.restore': 'Wiederherstellen', 'ip.m.preview': 'Prompt-Vorschau',
      'ip.m.saved': 'Markengedächtnis gespeichert', 'ip.m.conflict': 'Jemand anderes hat dieses Gedächtnis gespeichert — neu geladen', 'ip.m.version': 'Version',
      'ip.t.casual': 'Locker', 'ip.t.formal': 'Formell', 'ip.t.serious': 'Ernst', 'ip.t.playful': 'Verspielt',
      'ip.t.understated': 'Zurückhaltend', 'ip.t.bold': 'Mutig', 'ip.t.rational': 'Rational', 'ip.t.emotional': 'Emotional',
      'ip.t.classic': 'Klassisch', 'ip.t.modern': 'Modern',
      'ip.t.balanced': 'Ausgewogen',
      'ip.cat.health': 'Gesundheit', 'ip.cat.finance': 'Finanzen', 'ip.cat.real_estate': 'Immobilien', 'ip.cat.alcohol': 'Alkohol',
      'ip.cat.gambling': 'Glücksspiel', 'ip.cat.crypto': 'Krypto',
      'ip.r.sub': 'Was Wettbewerber schalten, welche Ansätze sie besetzen und wo Lücken sind.',
      'ip.r.countries': 'Länder (EU/UK-Codes)', 'ip.r.terms': 'Suchbegriffe (optional)', 'ip.r.sites': 'Auch Websites der Wettbewerber lesen',
      'ip.r.scan': 'Wettbewerber scannen', 'ip.r.noLib': 'Meta Ad Library ist nicht verbunden — nur Websites der Wettbewerber werden gelesen.',
      'ip.r.clusters': 'Botschafts-Cluster', 'ip.r.gaps': 'Ansatz-Lücken', 'ip.r.ads': 'Anzeigen der Wettbewerber', 'ip.r.beat': 'Diese Anzeige schlagen',
      'ip.r.generate': 'Aus diesem Briefing generieren', 'ip.r.view': 'In der Ad Library ansehen', 'ip.r.dim': 'Ansatz', 'ip.r.them': 'Wettbewerber',
      'ip.r.you': 'Sie', 'ip.r.status': 'Lücke', 'ip.r.empty': 'Noch kein Scan.', 'ip.r.addComp': 'Fügen Sie zuerst Wettbewerber im Markengedächtnis hinzu.',
      'ip.s.open': 'frei', 'ip.s.they_own': 'besetzt', 'ip.s.you_own': 'Ihres', 'ip.s.contested': 'umkämpft',
      'ip.x.sub': 'Muttersprachliche Texte, lokale Preise, Anlässe und Bildsprache für jedes Land.',
      'ip.x.headline': 'Überschrift', 'ip.x.primary': 'Haupttext', 'ip.x.cta': 'CTA', 'ip.x.visual': 'Bildsprache',
      'ip.x.price': 'Preis (optional)', 'ip.x.currency': 'Preiswährung', 'ip.x.markets': 'Zielländer (max. 10)', 'ip.x.go': 'Lokalisieren',
      'ip.x.holidays': 'Lokale Anlässe', 'ip.x.notes': 'Kulturelle Hinweise', 'ip.x.needs': 'Nicht übersetzt — fügen Sie einen LLM-Schlüssel für muttersprachliche Texte hinzu',
      'ip.x.gen': 'Diese Variante generieren', 'ip.x.fromLast': 'Letzte generierte Anzeige verwenden',
      'ip.k.sub': 'EU-AI-Act-Kennzeichnung, KI-Labels der Plattformen und Prüfung regulierter Aussagen.',
      'ip.k.c2pa': 'Content Credentials (C2PA)', 'ip.k.c2paOn': 'Signatur aktiv', 'ip.k.c2paOff': 'Nur XMP-Kennzeichnung (kein Signaturzertifikat)',
      'ip.k.flags': 'KI-Labels der Plattformen', 'ip.k.api': 'API-Flag', 'ip.k.meta': 'Aus den Dateimetadaten', 'ip.k.check': 'Text prüfen',
      'ip.k.text': 'Anzeigentext', 'ip.k.market': 'Markt', 'ip.k.lang': 'Sprache', 'ip.k.fixed': 'Konforme Fassung',
      'ip.k.copy': 'Kopieren', 'ip.k.copied': 'Kopiert', 'ip.k.blocked': 'In diesem Markt nicht erlaubt', 'ip.k.network': 'Netzwerk',
      'ip.gen.done': 'Varianten generiert'
    }
  };
  Object.keys(L).forEach(function (lang) { AP.i18n.add(lang, L[lang]); });
  if (typeof document === 'undefined' || typeof AP.on !== 'function' || typeof AP.registerView !== 'function') return;

  var T = AP.t;
  var COMPONENTS = ['hook', 'offer', 'contrast', 'safe_zone', 'attention', 'policy', 'text_density', 'legibility',
    'brand_visibility', 'cta'];
  var TONES = [['formal', 'casual', 'formal'], ['playful', 'serious', 'playful'], ['bold', 'understated', 'bold'],
    ['emotional', 'rational', 'emotional'], ['modern', 'classic', 'modern']];
  var CATS = ['health', 'finance', 'real_estate', 'alcohol', 'gambling', 'crypto'];
  var state = { brand: null, lastAdset: null, markets: null, currencies: null };

  if (!document.getElementById('ip-css')) {
    var ln = document.createElement('link');
    ln.id = 'ip-css'; ln.rel = 'stylesheet'; ln.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/ext/60-intelligence.css') : '/static/ext/60-intelligence.css';  // versioned URL
    document.head.appendChild(ln);
  }

  // ---- tiny DOM builder (text only, never innerHTML) ----
  function h(tag, a, kids) {
    var el = document.createElement(tag);
    a = a || {};
    Object.keys(a).forEach(function (k) {
      var v = a[k];
      if (v == null || v === false) return;
      if (k === 'text') el.textContent = String(v);
      else if (k === 'cls') el.className = v;
      else if (k === 'on') Object.keys(v).forEach(function (ev) { el.addEventListener(ev, v[ev]); });
      else if (k === 'value') el.value = v;
      else if (k === 'checked') el.checked = !!v;
      else if (k === 'disabled') el.disabled = !!v;
      else el.setAttribute(k, String(v));
    });
    (kids || []).forEach(function (c) {
      if (c == null || c === false) return;
      el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    });
    return el;
  }
  function clear(el) { while (el && el.firstChild) el.removeChild(el.firstChild); return el; }
  function field(label, input) { return h('div', { cls: 'ip-field' }, [h('label', { text: label }), input]); }
  function btn(label, onClick, cls) { return h('button', { type: 'button', cls: 'ip-btn' + (cls ? ' ' + cls : ''), text: label, on: { click: onClick } }); }
  function chip(text, cls) { return h('span', { cls: 'ip-chip' + (cls ? ' ' + cls : ''), text: text }); }
  function lines(s) { return String(s || '').split('\n').map(function (x) { return x.trim(); }).filter(Boolean); }
  function csv(s) { return String(s || '').split(',').map(function (x) { return x.trim(); }).filter(Boolean); }
  function slug() { return state.brand && state.brand.slug; }
  function enc(s) { return encodeURIComponent(String(s)); }
  function busy(b, on) { if (b) b.disabled = !!on; }
  function needBrand(el) {
    if (slug()) return false;
    el.appendChild(h('div', { cls: 'ip-wrap' }, [h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-empty', text: T('ip.pickBrand') })])]));
    return true;
  }
  function header(el, title, sub) {
    el.appendChild(h('h2', { cls: 'ip-h', text: T(title) }));
    el.appendChild(h('div', { cls: 'ip-sub', text: T(sub) }));
  }

  AP.on('brand:changed', function (b) { state.brand = b && b.slug ? { slug: b.slug, name: b.name || b.slug } : null; });

  // =========================================================================
  // Creative Score: badge on every card + fix panel
  // =========================================================================
  function copyOf(v) { return (v && v.ad_copy) || {}; }
  // What the score / feedback endpoints need from a card — never the inline image bytes.
  function slim(v) {
    var c = copyOf(v), x = c.extra || {}, ex = {};
    ['creative_doc_id', 'image_id', 'angle', 'format', 'funnel_role', 'language'].forEach(function (k) {
      if (x[k] != null && typeof x[k] !== 'object') ex[k] = String(x[k]).slice(0, 200);
    });
    var ac = { extra: ex };
    ['headline', 'primary_text', 'description', 'cta', 'variant', 'language'].forEach(function (k) {
      if (c[k] != null && typeof c[k] !== 'object') ac[k] = String(c[k]).slice(0, 3000);
    });
    return { platform: String((v && v.platform) || '').slice(0, 40), ad_copy: ac };
  }
  function langOf(v) { var c = copyOf(v); return String((c.extra || {}).language || c.language || '').slice(0, 8); }

  function badge(card) {
    var wrap = card && card.querySelector('.imgwrap');
    if (!wrap) return null;
    var b = wrap.querySelector('.ip-badge');
    if (!b) { b = h('button', { type: 'button', cls: 'ip-badge busy', 'aria-label': T('ip.scoreTitle') }); wrap.appendChild(b); }
    return b;
  }
  function paintBadge(b, res) {
    if (!b) return;
    clear(b);
    if (!res) { b.className = 'ip-badge busy'; b.appendChild(document.createTextNode(T('ip.scoring'))); return; }
    b.className = 'ip-badge ' + (res.grade || 'weak');
    b.appendChild(h('b', { text: String(res.score) }));
    b.appendChild(document.createTextNode(T('ip.g.' + (res.grade || 'weak'))));
  }

  async function scoreVariant(v, brand) {
    return AP.api('/score/variant', { method: 'POST', quiet: true,
      body: { brand: brand, variant: slim(v), market: '', language: langOf(v) } });
  }

  async function scoreCard(card, v, brand) {
    var b = badge(card);
    paintBadge(b, null);
    try {
      var res = await scoreVariant(v, brand);
      paintBadge(b, res);
      if (b && !b.dataset.ipBound) {
        b.dataset.ipBound = '1';
        b.addEventListener('click', function () { openPanel(v, card._ipRes || res, { brand: brand, card: card }); });
      }
      if (card) card._ipRes = res;
      return res;
    } catch (e) { if (b) b.remove(); return null; }
  }

  AP.on('adset:generated', function (adset) {
    state.lastAdset = adset || null;
    var brand = (adset && adset.brand) || slug();
    if (!brand) return;
    var cards = document.querySelectorAll('#results .card');
    var vs = window.__variants || [];
    var jobs = [];
    for (var i = 0; i < cards.length && i < 6; i++) jobs.push([cards[i], vs[i]]);
    (async function () { for (var j = 0; j < jobs.length; j++) if (jobs[j][1]) await scoreCard(jobs[j][0], jobs[j][1], brand); })();
  });

  if (typeof AP.registerCardAction === 'function') {
    AP.registerCardAction({
      id: 'ip-score', label: 'ip.score', order: 60,
      onClick: function (variant, ctx) {
        var brand = (ctx && ctx.brand && ctx.brand.slug) || slug();
        if (!variant || !brand) { AP.toast(T('ip.pickBrand'), true); return; }
        scoreCard(ctx && ctx.card, variant, brand).then(function (res) {
          if (res) openPanel(variant, res, { brand: brand, card: ctx && ctx.card });
        });
      }
    });
  }

  function closeDrawer() { var d = document.getElementById('ip-drawer'); if (d) d.remove(); }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeDrawer(); });

  function bar(key, comp) {
    var s = Math.max(0, Math.min(100, Number(comp.score) || 0));
    return h('div', { cls: 'ip-bar' }, [
      h('span', { text: T('ip.c.' + key) }),
      h('span', { cls: 't' }, [h('i', { cls: s < 50 ? 'lo' : (s < 70 ? 'mid' : ''), style: 'width:' + s + '%' })]),
      h('b', { text: String(s) })
    ]);
  }

  function applyCopy(variant, patch, ctx) {
    var c = copyOf(variant);
    Object.keys(patch || {}).forEach(function (k) { if (typeof patch[k] === 'string') c[k] = patch[k]; });
    if (ctx.card) {
      var hl = ctx.card.querySelector('.hl'), pt = ctx.card.querySelector('.pt');
      if (hl && patch.headline != null) hl.textContent = c.headline;
      if (pt && patch.primary_text != null) pt.textContent = c.primary_text;
    }
  }

  async function applyFix(variant, res, fix, ctx, button) {
    busy(button, true);
    try {
      if (fix.copy) {
        applyCopy(variant, fix.copy, ctx);
      } else if (fix.ops && res.doc_id) {
        var out = await AP.api('/score/creatives/' + enc(res.doc_id) + '/fix', { method: 'POST',
          body: { fix_ids: [fix.id], expected_version: res.version } });
        if (out && out.doc) AP.emit('creative:updated', out.doc);
      }
      AP.toast(T('ip.applied'));
      var again = ctx.card ? await scoreCard(ctx.card, variant, ctx.brand) : await scoreVariant(variant, ctx.brand);
      if (again) openPanel(variant, again, ctx);
    } catch (e) { busy(button, false); }
  }

  async function feedback(variant, verdict, ctx, button) {
    busy(button, true);
    try {
      await AP.api('/memory/' + enc(ctx.brand) + '/feedback', { method: 'POST', body: { variant: slim(variant), verdict: verdict } });
      AP.toast(T('ip.learned'));
    } catch (e) { /* toasted */ }
    busy(button, false);
  }

  function openPanel(variant, res, ctx) {
    closeDrawer();
    if (!res) return;
    var body = h('div', { cls: 'ip-drawer', role: 'dialog', 'aria-modal': 'true', 'aria-label': T('ip.scoreTitle') });
    var bg = h('div', { cls: 'ip-drawer-bg', id: 'ip-drawer', on: { click: function (e) { if (e.target === bg) closeDrawer(); } } }, [body]);
    body.appendChild(h('div', { cls: 'ip-row', style: 'justify-content:space-between' }, [
      h('h2', { text: T('ip.scoreTitle') }), btn(T('ip.close'), closeDrawer, 'ghost')]));
    body.appendChild(h('div', { cls: 'ip-row' }, [
      h('span', { cls: 'ip-badge ' + (res.grade || 'weak'), style: 'position:static' }, [h('b', { text: String(res.score) }), T('ip.g.' + (res.grade || 'weak'))]),
      h('span', { cls: 'ip-sub', style: 'margin:0', text: (copyOf(variant).headline || '') })
    ]));
    body.appendChild(h('div', { cls: 'ip-k', text: T('ip.breakdown') }));
    COMPONENTS.forEach(function (k) { if (res.breakdown && res.breakdown[k]) body.appendChild(bar(k, res.breakdown[k])); });
    body.appendChild(h('div', { cls: 'ip-k', text: T('ip.issues') }));
    var issues = res.issues || [];
    if (!issues.length) body.appendChild(h('div', { cls: 'ip-empty', text: T('ip.noIssues') }));
    issues.slice(0, 20).forEach(function (i) {
      body.appendChild(h('div', { cls: 'ip-issue ' + (i.severity || '') }, [
        chip(T('ip.c.' + i.component), i.severity === 'high' ? 'bad' : 'warn'), String(i.message || '')]));
    });
    var fixes = res.fixes || [];
    if (fixes.length) {
      body.appendChild(h('div', { cls: 'ip-k', text: T('ip.fixes') }));
      fixes.forEach(function (f) {
        var preview = f.preview || (f.copy && (f.copy.headline || f.copy.primary_text)) || '';
        var b = btn(T('ip.apply'), function () { applyFix(variant, res, f, ctx, b); });
        body.appendChild(h('div', { cls: 'ip-fix' }, [h('div', {}, [String(f.label || f.kind || ''), preview ? h('small', { text: preview }) : null]), b]));
      });
    }
    var ok = btn(T('ip.approve'), function () { feedback(variant, 'approved', ctx, ok); });
    var no = btn(T('ip.reject'), function () { feedback(variant, 'rejected', ctx, no); }, 'bad');
    body.appendChild(h('div', { cls: 'ip-row', style: 'margin-top:18px' }, [ok, no]));
    document.body.appendChild(bg);
  }

  // =========================================================================
  // Brand Memory view
  // =========================================================================
  function discLine(d) { return (d.markets && d.markets.length ? d.markets.join(',') + ': ' : '') + d.text; }
  function parseDisc(line) {
    var m = /^([A-Za-z]{2}(?:\s*,\s*[A-Za-z]{2})*)\s*:\s*(.+)$/.exec(line);
    return m ? { text: m[2].trim(), markets: csv(m[1]).map(function (x) { return x.toUpperCase(); }) } : { text: line, markets: [] };
  }

  async function renderMemory(el) {
    clear(el);
    if (needBrand(el)) return;
    var wrap = h('div', { cls: 'ip-wrap' });
    el.appendChild(wrap);
    header(wrap, 'ip.nav.memory', 'ip.m.sub');
    var mem;
    try { mem = await AP.api('/memory/' + enc(slug())); } catch (e) { return; }
    var voice = h('textarea', { value: mem.voice || '', maxlength: 1200 });
    var tones = {};
    var toneBox = h('div', { cls: 'ip-tones' });
    TONES.forEach(function (t) {
      var left = T('ip.t.' + t[1]), right = T('ip.t.' + t[2]);
      var r = h('input', { type: 'range', min: 0, max: 100, step: 5, value: (mem.tone || {})[t[0]] == null ? 50 : mem.tone[t[0]], 'aria-label': left + ' / ' + right });
      var v = h('output', { cls: 'ip-tone-v' });
      // "60% playful" / "70% casual" / "balanced": the slider's position in words
      function show() {
        var n = parseInt(r.value, 10) || 0;
        v.className = n === 50 ? 'ip-tone-v mid' : 'ip-tone-v';
        v.textContent = n === 50 ? T('ip.t.balanced') : (n > 50 ? n : 100 - n) + '% ' + (n > 50 ? right : left).toLowerCase();
      }
      r.addEventListener('input', show); show();
      tones[t[0]] = r;
      toneBox.appendChild(h('div', { cls: 'ip-tone' }, [h('span', { cls: 'ip-tone-l', text: left }), r, h('span', { cls: 'ip-tone-r', text: right }), v]));
    });
    var claims = h('textarea', { value: (mem.approved_claims || []).map(function (c) { return c.text; }).join('\n') });
    var discl = h('textarea', { value: (mem.disclaimers || []).map(discLine).join('\n') });
    var banned = h('input', { type: 'text', value: (mem.banned_words || []).join(', ') });
    var comps = h('textarea', { value: (mem.competitors || []).map(function (c) { return [c.name, c.domain || '', c.page_id || ''].join(' | '); }).join('\n') });
    var prods = h('textarea', { value: (mem.product_refs || []).map(function (p) { return p.name + (p.notes ? ' | ' + p.notes : ''); }).join('\n') });
    var style = h('textarea', { value: (mem.style_refs || []).filter(function (s) { return s.note; }).map(function (s) { return s.note; }).join('\n') });
    var markets = h('input', { type: 'text', value: (mem.markets || []).join(', ') });
    var cats = {};
    var catBox = h('div', { cls: 'ip-checks' });
    CATS.forEach(function (c) {
      var cb = h('input', { type: 'checkbox', checked: (mem.regulated_categories || []).indexOf(c) >= 0 });
      cats[c] = cb;
      catBox.appendChild(h('label', {}, [cb, T('ip.cat.' + c)]));
    });
    var learning = h('input', { type: 'checkbox', checked: mem.learning !== false });

    var form = h('div', { cls: 'ip-panel' }, [
      h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.m.version') + ' ' + (mem.version || 0) }),
      field(T('ip.m.voice'), voice), h('div', { cls: 'ip-k', text: T('ip.m.tone') }), toneBox,
      h('div', { cls: 'ip-grid', style: 'margin-top:12px' }, [field(T('ip.m.claims'), claims), field(T('ip.m.disclaimers'), discl)]),
      field(T('ip.m.banned'), banned),
      h('div', { cls: 'ip-grid' }, [field(T('ip.m.competitors'), comps), field(T('ip.m.products'), prods)]),
      h('div', { cls: 'ip-grid' }, [field(T('ip.m.style'), style), field(T('ip.m.markets'), markets)]),
      h('div', { cls: 'ip-k', text: T('ip.m.regulated') }), catBox,
      h('div', { cls: 'ip-checks', style: 'margin-top:10px' }, [h('label', {}, [learning, T('ip.m.learning')])])
    ]);
    wrap.appendChild(form);

    function body() {
      var oldP = {};
      (mem.product_refs || []).forEach(function (p) { oldP[p.name] = p; });
      var tone = {};
      Object.keys(tones).forEach(function (k) { tone[k] = parseInt(tones[k].value, 10); });
      return {
        voice: voice.value.trim(), tone: tone,
        approved_claims: lines(claims.value).map(function (t) { return { text: t }; }),
        disclaimers: lines(discl.value).map(parseDisc),
        banned_words: csv(banned.value),
        competitors: lines(comps.value).map(function (l) { var p = l.split('|').map(function (x) { return x.trim(); }); return { name: p[0], domain: p[1] || '', page_id: p[2] || '' }; }),
        product_refs: lines(prods.value).map(function (l) { var p = l.split('|').map(function (x) { return x.trim(); }); var o = oldP[p[0]] || {}; return { name: p[0], notes: p[1] || '', asset_id: o.asset_id || null }; }),
        style_refs: lines(style.value).map(function (n) { return { note: n }; }).concat((mem.style_refs || []).filter(function (s) { return !s.note && s.asset_id; })),
        markets: csv(markets.value).map(function (x) { return x.toUpperCase(); }),
        regulated_categories: CATS.filter(function (c) { return cats[c].checked; }),
        winning_patterns: mem.winning_patterns || [], avoid_patterns: mem.avoid_patterns || [],
        learning: learning.checked
      };
    }
    var save = btn(T('common.save'), async function () {
      busy(save, true);
      try {
        await AP.api('/memory/' + enc(slug()) + '?expected_version=' + enc(mem.version || 0), { method: 'PUT', body: body(), quiet: true });
        AP.toast(T('ip.m.saved'));
        renderMemory(el);
      } catch (e) {
        if (e.status === 409) { AP.toast(T('ip.m.conflict'), true); renderMemory(el); }
        else { AP.toast(e, true); busy(save, false); }
      }
    });
    var promptBox = h('pre', { cls: 'ip-pre', style: 'display:none' });
    var preview = btn(T('ip.m.preview'), async function () {
      try {
        var p = await AP.api('/memory/' + enc(slug()) + '/prompt');
        promptBox.textContent = p.prompt || '—';
        promptBox.style.display = 'block';
      } catch (e) { /* toasted */ }
    }, 'ghost');
    form.appendChild(h('div', { cls: 'ip-row', style: 'margin-top:8px' }, [save, preview]));
    form.appendChild(promptBox);

    var pat = h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.m.wins') })]);
    (mem.winning_patterns || []).forEach(function (p) { pat.appendChild(chip(p.kind + ': ' + p.value + (p.lift ? ' ×' + p.lift : ''), 'ok')); });
    pat.appendChild(h('div', { cls: 'ip-k', text: T('ip.m.avoid') }));
    (mem.avoid_patterns || []).forEach(function (p) { pat.appendChild(chip(p.kind + ': ' + p.value, 'bad')); });
    wrap.appendChild(pat);

    var vers = h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.m.versions') })]);
    wrap.appendChild(vers);
    try {
      var vl = await AP.api('/memory/' + enc(slug()) + '/versions', { quiet: true });
      (vl.versions || []).slice(0, 12).forEach(function (v) {
        var r = btn(T('ip.m.restore'), async function () {
          busy(r, true);
          try { await AP.api('/memory/' + enc(slug()) + '/restore/' + enc(v.version), { method: 'POST' }); renderMemory(el); }
          catch (e) { busy(r, false); }
        }, 'ghost');
        vers.appendChild(h('div', { cls: 'ip-fix' }, [h('div', {}, ['v' + v.version, h('small', { text: [v.updatedBy || '', v.updatedAt ? String(v.updatedAt) : ''].join(' ') })]), v.version === mem.version ? null : r]));
      });
    } catch (e) { /* none */ }
  }

  // =========================================================================
  // Mini result cards (variants generated from a brief)
  // =========================================================================
  async function generateFromBrief(briefId, extra, out, button) {
    busy(button, true);
    try {
      var body = Object.assign({ brand: slug(), n_variants: 2, want_images: true, brief_id: briefId }, extra || {});
      var r = await AP.api('/generate', { method: 'POST', body: body });
      AP.toast(T('ip.gen.done'));
      renderMini(out, (r && r.variants) || []);
    } catch (e) { /* toasted */ }
    busy(button, false);
  }

  function renderMini(out, variants) {
    clear(out);
    var grid = h('div', { cls: 'ip-grid', style: 'margin-top:10px' });
    variants.forEach(function (v) {
      var c = copyOf(v), x = c.extra || {};
      var src = AP.safeUrl(x.image || x.image_url || '', 'img');
      var sc = btn(T('ip.score'), async function () {
        busy(sc, true);
        try { var res = await scoreVariant(v, slug()); openPanel(v, res, { brand: slug(), card: null }); } catch (e) { /* quiet */ }
        busy(sc, false);
      }, 'ghost');
      grid.appendChild(h('div', { cls: 'ip-card' }, [src ? h('img', { src: src, alt: '' }) : null,
        h('h4', { text: c.headline || '' }), h('p', { text: c.primary_text || '' }), h('div', { cls: 'ip-row' }, [chip(c.cta || ''), sc])]));
    });
    out.appendChild(grid);
  }

  // =========================================================================
  // Competitor radar view
  // =========================================================================
  function matrixTable(rows) {
    var tb = h('tbody');
    (rows || []).forEach(function (r) {
      var cls = r.status === 'open' ? 'ok' : (r.status === 'they_own' ? 'bad' : (r.status === 'contested' ? 'warn' : ''));
      tb.appendChild(h('tr', {}, [h('td', { text: r.value }), h('td', { text: String(r.competitors) }), h('td', { text: String(r.brand) }),
        h('td', {}, [chip(T('ip.s.' + r.status), cls)])]));
    });
    return h('div', { cls: 'ip-scroll' }, [h('table', { cls: 'ip-matrix' }, [
      h('thead', {}, [h('tr', {}, [h('th', { text: T('ip.r.dim') }), h('th', { text: T('ip.r.them') }), h('th', { text: T('ip.r.you') }), h('th', { text: T('ip.r.status') })])]), tb])]);
  }

  function adCard(ad) {
    var out = h('div');
    var title = (ad.titles && ad.titles[0]) || '';
    var bodyText = (ad.bodies && ad.bodies[0]) || '';
    var link = ad.snapshot_url ? AP.safeUrl(ad.snapshot_url) : '';
    var beatOut = h('div');
    var b = btn(T('ip.r.beat'), async function () {
      busy(b, true);
      try {
        var r = await AP.api('/radar/' + enc(slug()) + '/beat', { method: 'POST', body: { ad_id: ad.id } });
        clear(beatOut);
        var g = btn(T('ip.r.generate'), function () { generateFromBrief(r.brief_id, {}, out, g); });
        beatOut.appendChild(h('div', { cls: 'ip-pre', text: r.brief }));
        beatOut.appendChild(h('div', { cls: 'ip-row', style: 'margin-top:8px' }, [g]));
      } catch (e) { /* toasted */ }
      busy(b, false);
    }, 'ghost');
    return h('div', { cls: 'ip-card' }, [
      h('h4', { text: ad.page_name || '' }),
      h('div', {}, [chip(ad.angle || ''), chip(ad.hook || ''), ad.offer && ad.offer !== 'none' ? chip(ad.offer, 'warn') : null, chip(ad.source === 'site' ? 'site' : 'ads')]),
      title ? h('p', { style: 'font-weight:600', text: title }) : null,
      h('p', { text: bodyText.slice(0, 280) }),
      h('div', { cls: 'ip-row' }, [b, link ? h('a', { href: link, target: '_blank', rel: 'noopener noreferrer', text: T('ip.r.view') }) : null]),
      beatOut, out
    ]);
  }

  async function renderRadar(el) {
    clear(el);
    if (needBrand(el)) return;
    var wrap = h('div', { cls: 'ip-wrap' });
    el.appendChild(wrap);
    header(wrap, 'ip.nav.radar', 'ip.r.sub');
    var data;
    try { data = await AP.api('/radar/' + enc(slug())); } catch (e) { return; }
    var mem = {};
    try { mem = await AP.api('/memory/' + enc(slug()), { quiet: true }); } catch (e) { /* empty */ }
    var countries = h('input', { type: 'text', value: (mem.markets && mem.markets.length ? mem.markets : ['DE']).join(', ') });
    var terms = h('input', { type: 'text', maxlength: 100 });
    var sites = h('input', { type: 'checkbox', checked: true });
    var scan = btn(T('ip.r.scan'), async function () {
      busy(scan, true);
      try {
        await AP.api('/radar/' + enc(slug()) + '/scan', { method: 'POST', body: { countries: csv(countries.value), terms: terms.value.trim(), include_sites: sites.checked } });
        renderRadar(el);
      } catch (e) { busy(scan, false); }
    });
    var panel = h('div', { cls: 'ip-panel' }, [
      data.ad_library ? null : h('div', { cls: 'ip-issue medium', text: T('ip.r.noLib') }),
      (mem.competitors || []).length ? null : h('div', { cls: 'ip-issue', text: T('ip.r.addComp') }),
      h('div', { cls: 'ip-grid' }, [field(T('ip.r.countries'), countries), field(T('ip.r.terms'), terms)]),
      h('div', { cls: 'ip-checks' }, [h('label', {}, [sites, T('ip.r.sites')])]),
      h('div', { cls: 'ip-row', style: 'margin-top:10px' }, [scan])
    ]);
    wrap.appendChild(panel);
    var sc = data.scan;
    if (!sc) { wrap.appendChild(h('div', { cls: 'ip-empty', text: T('ip.r.empty') })); return; }
    (sc.errors || []).forEach(function (e) { panel.appendChild(h('div', { cls: 'ip-issue', text: e })); });
    var gaps = data.gaps || {};
    var gp = h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.r.gaps') })]);
    ((gaps.summary || {}).open_angles || []).forEach(function (a) { gp.appendChild(chip(a + ' · ' + T('ip.s.open'), 'ok')); });
    gp.appendChild(matrixTable(gaps.angle));
    wrap.appendChild(gp);
    var cl = h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.r.clusters') })]);
    (sc.clusters || []).forEach(function (c) {
      cl.appendChild(h('div', { cls: 'ip-fix' }, [h('div', {}, [c.label || c.angle, h('small', { text: c.insight || '' })]), chip(String((c.ads || []).length))]));
    });
    wrap.appendChild(cl);
    var adsP = h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.r.ads') })]);
    var grid = h('div', { cls: 'ip-grid' });
    (sc.ads || []).slice(0, 40).forEach(function (ad) { grid.appendChild(adCard(ad)); });
    adsP.appendChild(grid);
    wrap.appendChild(adsP);
  }

  // =========================================================================
  // Market expansion view
  // =========================================================================
  async function renderMarkets(el) {
    clear(el);
    if (needBrand(el)) return;
    var wrap = h('div', { cls: 'ip-wrap' });
    el.appendChild(wrap);
    header(wrap, 'ip.nav.markets', 'ip.x.sub');
    if (!state.markets) {
      try {
        var mk = await AP.api('/expand/markets');
        state.markets = mk.markets || [];
        state.currencies = mk.currencies || ['EUR'];
      } catch (e) { return; }
    }
    var head = h('input', { type: 'text', maxlength: 300 });
    var prim = h('textarea', { maxlength: 3000 });
    var cta = h('input', { type: 'text', maxlength: 80 });
    var vis = h('textarea', { maxlength: 1200 });
    var price = h('input', { type: 'number', min: 0, step: '0.01' });
    // the currency the price is in: shown as given in every market, never converted
    var currency = h('select', {}, (state.currencies || ['EUR']).map(function (c) { return h('option', { value: c, text: c }); }));
    currency.value = 'EUR';
    function fillFromLast() {
      var v = state.lastAdset && (state.lastAdset.variants || [])[0];
      var c = copyOf(v);
      head.value = c.headline || ''; prim.value = c.primary_text || ''; cta.value = c.cta || '';
      vis.value = (c.extra || {}).image_prompt || '';
    }
    fillFromLast();
    var boxes = {};
    var mBox = h('div', { cls: 'ip-checks' });
    state.markets.forEach(function (m) {
      var cb = h('input', { type: 'checkbox' });
      boxes[m.market] = cb;
      mBox.appendChild(h('label', { title: m.name + ' · ' + m.language_name + ' · ' + m.example_price }, [cb, m.market]));
    });
    var out = h('div');
    var go = btn(T('ip.x.go'), async function () {
      var ms = Object.keys(boxes).filter(function (k) { return boxes[k].checked; }).slice(0, 10);
      if (!ms.length || !head.value.trim()) return;
      busy(go, true);
      try {
        var body = { markets: ms, base: { headline: head.value.trim(), primary_text: prim.value.trim(), cta: cta.value.trim(), visual_prompt: vis.value.trim() } };
        if (price.value !== '') { body.price = parseFloat(price.value); body.price_currency = currency.value || 'EUR'; }
        var r = await AP.api('/expand/' + enc(slug()), { method: 'POST', body: body });
        renderExpansion(out, r.variants || []);
      } catch (e) { /* toasted */ }
      busy(go, false);
    });
    wrap.appendChild(h('div', { cls: 'ip-panel' }, [
      h('div', { cls: 'ip-row', style: 'justify-content:flex-end' }, [btn(T('ip.x.fromLast'), fillFromLast, 'ghost')]),
      field(T('ip.x.headline'), head), field(T('ip.x.primary'), prim),
      h('div', { cls: 'ip-grid' }, [field(T('ip.x.cta'), cta), field(T('ip.x.price'), price), field(T('ip.x.currency'), currency)]),
      field(T('ip.x.visual'), vis),
      h('div', { cls: 'ip-k', text: T('ip.x.markets') }), mBox,
      h('div', { cls: 'ip-row', style: 'margin-top:12px' }, [go])
    ]));
    wrap.appendChild(out);
  }

  function renderExpansion(out, variants) {
    clear(out);
    var grid = h('div', { cls: 'ip-grid' });
    variants.forEach(function (r) {
      var c = r.copy || {};
      var res = h('div');
      var g = btn(T('ip.x.gen'), function () { generateFromBrief(r.brief_id, { language: r.language, market: r.market }, res, g); });
      grid.appendChild(h('div', { cls: 'ip-card' }, [
        h('h4', { text: r.country + ' · ' + String(r.language || '').toUpperCase() + ' · ' + r.currency }),
        r.blocked ? h('div', { cls: 'ip-issue high', text: T('ip.k.blocked') }) : null,
        r.needs_translation ? h('div', { cls: 'ip-issue medium', text: T('ip.x.needs') }) : null,
        h('p', { style: 'font-weight:600', text: c.headline || '' }), h('p', { text: c.primary_text || '' }),
        h('div', {}, [c.cta ? chip(c.cta) : null, r.price_text ? chip(r.price_text, 'ok') : null]),
        (r.holidays || []).length ? h('div', { cls: 'ip-k', text: T('ip.x.holidays') }) : null,
        h('div', {}, (r.holidays || []).map(function (x) { return chip(x.name + ' · ' + x.date); })),
        c.visual_prompt ? h('div', { cls: 'ip-k', text: T('ip.x.visual') }) : null,
        c.visual_prompt ? h('p', { text: c.visual_prompt }) : null,
        c.cultural_notes ? h('div', { cls: 'ip-k', text: T('ip.x.notes') }) : null,
        c.cultural_notes ? h('p', { text: c.cultural_notes }) : null,
        (r.issues || []).length ? h('div', {}, r.issues.map(function (i) { return h('div', { cls: 'ip-issue ' + (i.severity || ''), text: i.message }); })) : null,
        h('div', { cls: 'ip-row', style: 'margin-top:8px' }, [g]), res
      ]));
    });
    out.appendChild(grid);
  }

  // =========================================================================
  // Compliance view
  // =========================================================================
  async function renderCompliance(el) {
    clear(el);
    var wrap = h('div', { cls: 'ip-wrap' });
    el.appendChild(wrap);
    header(wrap, 'ip.nav.compliance', 'ip.k.sub');
    var st = {}, fl = {};
    try { st = await AP.api('/shield/status'); fl = await AP.api('/shield/flags'); } catch (e) { return; }
    var c2 = st.c2pa || {};
    wrap.appendChild(h('div', { cls: 'ip-panel' }, [
      h('div', { cls: 'ip-k', style: 'margin-top:0', text: T('ip.k.c2pa') }),
      chip(c2.enabled ? T('ip.k.c2paOn') : T('ip.k.c2paOff'), c2.enabled ? 'ok' : 'warn'),
      h('div', { cls: 'ip-k', text: T('ip.k.flags') }),
      h('div', { cls: 'ip-scroll' }, [h('table', { cls: 'ip-matrix' }, [
        h('thead', {}, [h('tr', {}, [h('th', { text: T('ip.k.network') }), h('th', { text: T('ip.k.api') }), h('th', { text: T('ip.k.meta') })])]),
        h('tbody', {}, (fl.networks || []).map(function (n) {
          return h('tr', {}, [h('td', { text: n.network }), h('td', { text: n.api_flag ? '✓' : '—' }), h('td', { text: n.metadata_label ? '✓' : '—' })]);
        }))])])
    ]));
    var text = h('textarea', { maxlength: 5000 });
    var market = h('select', {}, [h('option', { value: '', text: '—' })].concat((st.markets || []).map(function (m) { return h('option', { value: m, text: m }); })));
    var lang = h('select', {}, ['en', 'ro', 'el', 'fr', 'de', 'es', 'it', 'pl', 'nl', 'pt'].map(function (l) { return h('option', { value: l, text: l.toUpperCase() }); }));
    var cats = {};
    var catBox = h('div', { cls: 'ip-checks' });
    (st.categories || CATS).forEach(function (c) { var cb = h('input', { type: 'checkbox' }); cats[c] = cb; catBox.appendChild(h('label', {}, [cb, T('ip.cat.' + c)])); });
    var out = h('div');
    var check = btn(T('ip.k.check'), async function () {
      if (!text.value.trim()) return;
      busy(check, true);
      try {
        var r = await AP.api('/shield/check', { method: 'POST', body: { text: text.value, market: market.value, language: lang.value,
          categories: Object.keys(cats).filter(function (k) { return cats[k].checked; }), brand: slug() || '' } });
        clear(out);
        if (r.blocked) out.appendChild(h('div', { cls: 'ip-issue high', text: T('ip.k.blocked') }));
        (r.issues || []).forEach(function (i) {
          out.appendChild(h('div', { cls: 'ip-issue ' + (i.severity || '') }, [String(i.message || ''), i.basis ? h('small', { style: 'display:block;color:var(--muted)', text: i.basis }) : null]));
        });
        if (!(r.issues || []).length) out.appendChild(h('div', { cls: 'ip-empty', text: T('ip.noIssues') }));
        var fixed = h('pre', { cls: 'ip-pre', text: r.fixed_text || '' });
        var cp = btn(T('ip.k.copy'), function () {
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(fixed.textContent).then(function () { AP.toast(T('ip.k.copied')); });
        }, 'ghost');
        out.appendChild(h('div', { cls: 'ip-k', text: T('ip.k.fixed') }));
        out.appendChild(fixed);
        out.appendChild(h('div', { cls: 'ip-row', style: 'margin-top:8px' }, [cp]));
      } catch (e) { /* toasted */ }
      busy(check, false);
    });
    wrap.appendChild(h('div', { cls: 'ip-panel' }, [
      field(T('ip.k.text'), text),
      h('div', { cls: 'ip-grid' }, [field(T('ip.k.market'), market), field(T('ip.k.lang'), lang)]),
      catBox, h('div', { cls: 'ip-row', style: 'margin-top:12px' }, [check]), out
    ]));
  }

  AP.registerView({ id: 'ip-memory', label: 'ip.nav.memory', icon: 'brain', order: 60, render: renderMemory });
  AP.registerView({ id: 'ip-radar', label: 'ip.nav.radar', icon: 'radar', order: 61, render: renderRadar });
  AP.registerView({ id: 'ip-markets', label: 'ip.nav.markets', icon: 'globe', order: 62, render: renderMarkets });
  AP.registerView({ id: 'ip-compliance', label: 'ip.nav.compliance', icon: 'shield', order: 63, render: renderCompliance });
})(window.AdPilot);
