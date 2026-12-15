// Campaign planner (track: planner). Objective + budget + period + markets -> a dated plan of
// creative slots (POST /campaign-plans). Slots are edited here, shown in the Calendar
// (40-publish.js reads /campaign-plans/slots) and generated from as briefs (/generate).
// Uses only the window.AdPilot API; the DOM is built with textContent, never innerHTML.
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.i18n) return;

  var STR = {
    en: {
      'cp.brand.h': 'The brand the plan is for. One plan per brand; the calendar shows them side by side.',
      'cp.objective.h': 'What the period must achieve: awareness, traffic, leads or sales. It sets the mix of formats and the share of offers in the plan.',
      'cp.start.h': 'The first publishing day. Start on a weekday a few days from now so the first posts can be reviewed.',
      'cp.end.h': 'The last publishing day. Four to six weeks is a good first plan; longer plans drift as results come in.',
      'cp.cadence.h': 'How many posts per week. Three to four is sustainable for a small brand; daily is for teams that can review every day.',
      'cp.platforms.h': 'The networks the plan posts to. Each slot is made for one network in its native format.',
      'cp.markets.h': 'The countries or languages the plan covers. Holidays and local moments of each market are placed in the calendar.',
      'cp.focus.h': 'Products, launches or offers the period is about, one per line. The plan builds its slots around them.',
      'cp.notes.h': 'Anything the planner must respect: blackout dates, a launch day, a tone for the period, what not to post.',
      'cp.focus.ex.1.t': 'Launch',
      'cp.focus.ex.1.b': '[Product] launch on [date]\nEarly-bird offer until [date]\nFAQ and how-to content',
      'cp.focus.ex.2.t': 'Seasonal',
      'cp.focus.ex.2.b': 'Spring collection\nMother’s Day gift guide\nFree shipping weekend',
      'cp.focus.ex.3.t': 'Service',
      'cp.focus.ex.3.b': 'Free consultation offer\nCustomer stories\nBehind the scenes of [service]',
      'cp.notes.ex.1.t': 'Launch rules',
      'cp.notes.ex.1.b': 'No posts on [date] (company event). Launch day [date] gets two posts. Keep the tone warm, no discounts before launch.',
      'cp.notes.ex.2.t': 'Compliance',
      'cp.notes.ex.2.b': 'Every post about [product] carries the line “[required disclaimer]”. No before-and-after pictures.',
      'cp.notes.ex.3.t': 'Reuse',
      'cp.notes.ex.3.b': 'Reuse the three best Reels from last month in week 1. Mention the newsletter in every third post.',
'cp.nav': 'Campaign plan', 'cp.title': 'Campaign planner', 'cp.sub': 'An objective, a budget, a period and your markets become a dated plan of creatives: launch, build, push, with the local holidays as hooks. Every slot opens in Create as a brief and sits in the Calendar.',
      'cp.new': 'New plan', 'cp.brand': 'Brand', 'cp.objective': 'Objective', 'cp.budget': 'Budget ({cur})', 'cp.start': 'From', 'cp.end': 'Until',
      'cp.markets': 'Markets (local holidays)', 'cp.platforms': 'Networks', 'cp.cadence': 'Creatives per week', 'cp.focus': 'Section (optional)', 'cp.notes': 'Notes for the planner (optional) — offers, must-say lines, dates to avoid',
      'cp.make': 'Plan the campaign', 'cp.making': 'Planning…', 'cp.made': 'Plan ready — review the slots, then generate each creative when its day comes close.',
      'cp.empty': 'No plans yet. Fill in the form to direct your first campaign.', 'cp.back': 'All plans', 'cp.plans': 'Your plans',
      'cp.o.awareness': 'Awareness', 'cp.o.traffic': 'Website traffic', 'cp.o.leads': 'Leads', 'cp.o.sales': 'Sales', 'cp.o.app_installs': 'App installs', 'cp.o.engagement': 'Engagement', 'cp.o.subscriptions': 'Subscriptions',
      'cp.ph.launch': 'Launch', 'cp.ph.build': 'Build', 'cp.ph.push': 'Push', 'cp.summary': 'The arc', 'cp.phases': 'Phases & budget',
      'cp.slots': 'Creative slots', 'cp.day': 'Day', 'cp.network': 'Network', 'cp.market': 'Market', 'cp.format': 'Format', 'cp.theme': 'Theme', 'cp.hook': 'Hook', 'cp.angle': 'Angle', 'cp.slotBudget': 'Budget', 'cp.status': 'Status', 'cp.holiday': 'Hook: {name}',
      'cp.st.planned': 'Planned', 'cp.st.generated': 'Generated', 'cp.st.scheduled': 'Scheduled', 'cp.st.done': 'Done', 'cp.st.skipped': 'Skipped',
      'cp.generate': 'Generate', 'cp.generating': 'Generating…', 'cp.generated': 'Creatives generated — they are in Create and in your history.', 'cp.openCreate': 'Open in Create', 'cp.skip': 'Skip', 'cp.unskip': 'Plan again',
      'cp.saved': 'Saved', 'cp.calendar': 'Open the Calendar', 'cp.delete': 'Delete plan', 'cp.confirmDelete': 'Delete this plan? Generated creatives stay in your history.', 'cp.deleted': 'Plan deleted',
      'cp.organic': 'Organic plan: no media budget, the slots are posts.', 'cp.source.offline': 'Themes come from your brand profile: connect an AI writer under Settings for a tailored arc.',
      'cp.count': '{n} creatives · {h} holiday hooks', 'cp.f.image': 'Image', 'cp.f.video': 'Video', 'cp.f.carousel': 'Carousel', 'cp.f.story': 'Story',
      'cp.needDates': 'The period needs a start and an end, at least 3 days and at most 120 days.', 'cp.pickBrand': 'Add a brand first.', 'cp.marketsHint': 'Up to 8. Leave empty for a plan without local holidays.'
    },
    ro: {
      'cp.brand.h': 'Brandul pentru care e planul. Un plan pe brand; calendarul le arată unul lângă altul.',
      'cp.objective.h': 'Ce trebuie să obțină perioada: notorietate, trafic, lead-uri sau vânzări. Stabilește mixul de formate și ponderea ofertelor în plan.',
      'cp.start.h': 'Prima zi de publicare. Începe într-o zi lucrătoare, peste câteva zile, ca primele postări să poată fi verificate.',
      'cp.end.h': 'Ultima zi de publicare. Patru până la șase săptămâni e un prim plan bun; planurile mai lungi se abat pe măsură ce vin rezultatele.',
      'cp.cadence.h': 'Câte postări pe săptămână. Trei sau patru e sustenabil pentru un brand mic; zilnic e pentru echipe care pot verifica în fiecare zi.',
      'cp.platforms.h': 'Rețelele pe care postează planul. Fiecare slot e făcut pentru o rețea, în formatul ei nativ.',
      'cp.markets.h': 'Țările sau limbile acoperite de plan. Sărbătorile și momentele locale ale fiecărei piețe sunt puse în calendar.',
      'cp.focus.h': 'Produse, lansări sau oferte despre care e perioada, câte una pe rând. Planul își construiește sloturile în jurul lor.',
      'cp.notes.h': 'Tot ce trebuie să respecte planificatorul: date interzise, o zi de lansare, un ton pentru perioadă, ce să nu posteze.',
      'cp.focus.ex.1.t': 'Lansare',
      'cp.focus.ex.1.b': 'Lansarea [produs] pe [data]\nOfertă early-bird până pe [data]\nConținut de întrebări frecvente și ghiduri',
      'cp.focus.ex.2.t': 'Sezonier',
      'cp.focus.ex.2.b': 'Colecția de primăvară\nGhid de cadouri de Ziua Mamei\nWeekend cu livrare gratuită',
      'cp.focus.ex.3.t': 'Servicii',
      'cp.focus.ex.3.b': 'Ofertă de consultație gratuită\nPovești ale clienților\nÎn culisele [serviciu]',
      'cp.notes.ex.1.t': 'Reguli de lansare',
      'cp.notes.ex.1.b': 'Fără postări pe [data] (eveniment intern). Ziua lansării [data] primește două postări. Ton cald, fără reduceri înainte de lansare.',
      'cp.notes.ex.2.t': 'Conformitate',
      'cp.notes.ex.2.b': 'Fiecare postare despre [produs] poartă mențiunea „[mențiune obligatorie]”. Fără imagini înainte și după.',
      'cp.notes.ex.3.t': 'Refolosire',
      'cp.notes.ex.3.b': 'Refolosește cele mai bune trei Reels de luna trecută în săptămâna 1. Menționează newsletterul la fiecare a treia postare.',
'cp.nav': 'Plan de campanie', 'cp.title': 'Planificator de campanie', 'cp.sub': 'Un obiectiv, un buget, o perioadă și piețele tale devin un plan datat de creative: lansare, construire, impuls, cu sărbătorile locale drept cârlige. Fiecare slot se deschide în Creează ca brief și apare în Calendar.',
      'cp.new': 'Plan nou', 'cp.brand': 'Brand', 'cp.objective': 'Obiectiv', 'cp.budget': 'Buget ({cur})', 'cp.start': 'De la', 'cp.end': 'Până la',
      'cp.markets': 'Piețe (sărbători locale)', 'cp.platforms': 'Rețele', 'cp.cadence': 'Creative pe săptămână', 'cp.focus': 'Secțiune (opțional)', 'cp.notes': 'Note pentru planificator (opțional) — oferte, mesaje obligatorii, zile de evitat',
      'cp.make': 'Planifică campania', 'cp.making': 'Se planifică…', 'cp.made': 'Plan gata — verifică sloturile, apoi generează fiecare creativ când se apropie ziua lui.',
      'cp.empty': 'Niciun plan încă. Completează formularul pentru a regiza prima campanie.', 'cp.back': 'Toate planurile', 'cp.plans': 'Planurile tale',
      'cp.o.awareness': 'Notorietate', 'cp.o.traffic': 'Trafic pe site', 'cp.o.leads': 'Lead-uri', 'cp.o.sales': 'Vânzări', 'cp.o.app_installs': 'Instalări de aplicație', 'cp.o.engagement': 'Interacțiune', 'cp.o.subscriptions': 'Abonamente',
      'cp.ph.launch': 'Lansare', 'cp.ph.build': 'Construire', 'cp.ph.push': 'Impuls', 'cp.summary': 'Firul campaniei', 'cp.phases': 'Faze și buget',
      'cp.slots': 'Sloturi de creative', 'cp.day': 'Zi', 'cp.network': 'Rețea', 'cp.market': 'Piață', 'cp.format': 'Format', 'cp.theme': 'Temă', 'cp.hook': 'Cârlig', 'cp.angle': 'Unghi', 'cp.slotBudget': 'Buget', 'cp.status': 'Stare', 'cp.holiday': 'Cârlig: {name}',
      'cp.st.planned': 'Planificat', 'cp.st.generated': 'Generat', 'cp.st.scheduled': 'Programat', 'cp.st.done': 'Finalizat', 'cp.st.skipped': 'Sărit',
      'cp.generate': 'Generează', 'cp.generating': 'Se generează…', 'cp.generated': 'Creative generate — le găsești în Creează și în istoric.', 'cp.openCreate': 'Deschide în Creează', 'cp.skip': 'Sari', 'cp.unskip': 'Planifică din nou',
      'cp.saved': 'Salvat', 'cp.calendar': 'Deschide Calendarul', 'cp.delete': 'Șterge planul', 'cp.confirmDelete': 'Ștergi acest plan? Creativele generate rămân în istoric.', 'cp.deleted': 'Plan șters',
      'cp.organic': 'Plan organic: fără buget media, sloturile sunt postări.', 'cp.source.offline': 'Temele vin din profilul brandului: conectează un scriitor AI în Setări pentru un fir croit.',
      'cp.count': '{n} creative · {h} cârlige de sărbătoare', 'cp.f.image': 'Imagine', 'cp.f.video': 'Video', 'cp.f.carousel': 'Carusel', 'cp.f.story': 'Story',
      'cp.needDates': 'Perioada are nevoie de un început și un sfârșit, cel puțin 3 zile și cel mult 120 de zile.', 'cp.pickBrand': 'Adaugă mai întâi un brand.', 'cp.marketsHint': 'Cel mult 8. Lasă gol pentru un plan fără sărbători locale.'
    },
    el: {
      'cp.brand.h': 'Η μάρκα για την οποία είναι το πλάνο. Ένα πλάνο ανά μάρκα· το ημερολόγιο τα δείχνει δίπλα δίπλα.',
      'cp.objective.h': 'Τι πρέπει να πετύχει η περίοδος: αναγνωρισιμότητα, επισκεψιμότητα, leads ή πωλήσεις. Ορίζει το μείγμα μορφών και το μερίδιο προσφορών στο πλάνο.',
      'cp.start.h': 'Η πρώτη ημέρα δημοσίευσης. Ξεκινήστε καθημερινή, λίγες μέρες από τώρα, ώστε οι πρώτες αναρτήσεις να ελεγχθούν.',
      'cp.end.h': 'Η τελευταία ημέρα δημοσίευσης. Τέσσερις έως έξι εβδομάδες είναι καλό πρώτο πλάνο· τα μακρύτερα ξεφεύγουν καθώς έρχονται αποτελέσματα.',
      'cp.cadence.h': 'Πόσες αναρτήσεις την εβδομάδα. Τρεις έως τέσσερις είναι βιώσιμες για μικρή μάρκα· καθημερινά είναι για ομάδες που ελέγχουν κάθε μέρα.',
      'cp.platforms.h': 'Τα δίκτυα όπου δημοσιεύει το πλάνο. Κάθε θέση φτιάχνεται για ένα δίκτυο στη φυσική του μορφή.',
      'cp.markets.h': 'Οι χώρες ή γλώσσες που καλύπτει το πλάνο. Αργίες και τοπικές στιγμές κάθε αγοράς μπαίνουν στο ημερολόγιο.',
      'cp.focus.h': 'Προϊόντα, λανσαρίσματα ή προσφορές της περιόδου, ένα ανά γραμμή. Το πλάνο χτίζει τις θέσεις του γύρω τους.',
      'cp.notes.h': 'Ό,τι πρέπει να σεβαστεί ο σχεδιασμός: ημερομηνίες αποκλεισμού, ημέρα λανσαρίσματος, τόνος για την περίοδο, τι να μη δημοσιευτεί.',
      'cp.focus.ex.1.t': 'Λανσάρισμα',
      'cp.focus.ex.1.b': 'Λανσάρισμα του [προϊόν] στις [ημερομηνία]\nΠροσφορά early-bird έως [ημερομηνία]\nΠεριεχόμενο συχνών ερωτήσεων και οδηγών',
      'cp.focus.ex.2.t': 'Εποχικό',
      'cp.focus.ex.2.b': 'Ανοιξιάτικη συλλογή\nΟδηγός δώρων για τη Γιορτή της Μητέρας\nΣαββατοκύριακο δωρεάν αποστολής',
      'cp.focus.ex.3.t': 'Υπηρεσίες',
      'cp.focus.ex.3.b': 'Προσφορά δωρεάν συμβουλευτικής\nΙστορίες πελατών\nΣτα παρασκήνια του [υπηρεσία]',
      'cp.notes.ex.1.t': 'Κανόνες λανσαρίσματος',
      'cp.notes.ex.1.b': 'Χωρίς αναρτήσεις στις [ημερομηνία] (εταιρική εκδήλωση). Η ημέρα λανσαρίσματος [ημερομηνία] παίρνει δύο αναρτήσεις. Ζεστός τόνος, χωρίς εκπτώσεις πριν το λανσάρισμα.',
      'cp.notes.ex.2.t': 'Συμμόρφωση',
      'cp.notes.ex.2.b': 'Κάθε ανάρτηση για το [προϊόν] φέρει τη γραμμή «[υποχρεωτική δήλωση]». Χωρίς εικόνες πριν και μετά.',
      'cp.notes.ex.3.t': 'Επαναχρησιμοποίηση',
      'cp.notes.ex.3.b': 'Επαναχρησιμοποιήστε τα τρία καλύτερα Reels του προηγούμενου μήνα την εβδομάδα 1. Αναφέρετε το newsletter σε κάθε τρίτη ανάρτηση.',
'cp.nav': 'Πλάνο καμπάνιας', 'cp.title': 'Σχεδιαστής καμπάνιας', 'cp.sub': 'Ένας στόχος, ένας προϋπολογισμός, μια περίοδος και οι αγορές σας γίνονται ένα χρονολογημένο πλάνο δημιουργικών: έναρξη, χτίσιμο, ώθηση, με τις τοπικές γιορτές ως αφορμές. Κάθε θέση ανοίγει στη Δημιουργία ως brief και εμφανίζεται στο Ημερολόγιο.',
      'cp.new': 'Νέο πλάνο', 'cp.brand': 'Μάρκα', 'cp.objective': 'Στόχος', 'cp.budget': 'Προϋπολογισμός ({cur})', 'cp.start': 'Από', 'cp.end': 'Έως',
      'cp.markets': 'Αγορές (τοπικές γιορτές)', 'cp.platforms': 'Δίκτυα', 'cp.cadence': 'Δημιουργικά ανά εβδομάδα', 'cp.focus': 'Ενότητα (προαιρετικό)', 'cp.notes': 'Σημειώσεις για τον σχεδιαστή (προαιρετικό) — προσφορές, υποχρεωτικές φράσεις, ημέρες προς αποφυγή',
      'cp.make': 'Σχεδιασμός καμπάνιας', 'cp.making': 'Σχεδιασμός…', 'cp.made': 'Το πλάνο είναι έτοιμο — ελέγξτε τις θέσεις και δημιουργήστε κάθε δημιουργικό όταν πλησιάζει η ημέρα του.',
      'cp.empty': 'Δεν υπάρχουν πλάνα ακόμη. Συμπληρώστε τη φόρμα για την πρώτη σας καμπάνια.', 'cp.back': 'Όλα τα πλάνα', 'cp.plans': 'Τα πλάνα σας',
      'cp.o.awareness': 'Αναγνωρισιμότητα', 'cp.o.traffic': 'Επισκεψιμότητα ιστότοπου', 'cp.o.leads': 'Επαφές', 'cp.o.sales': 'Πωλήσεις', 'cp.o.app_installs': 'Εγκαταστάσεις εφαρμογής', 'cp.o.engagement': 'Αλληλεπίδραση', 'cp.o.subscriptions': 'Συνδρομές',
      'cp.ph.launch': 'Έναρξη', 'cp.ph.build': 'Χτίσιμο', 'cp.ph.push': 'Ώθηση', 'cp.summary': 'Το νήμα της καμπάνιας', 'cp.phases': 'Φάσεις και προϋπολογισμός',
      'cp.slots': 'Θέσεις δημιουργικών', 'cp.day': 'Ημέρα', 'cp.network': 'Δίκτυο', 'cp.market': 'Αγορά', 'cp.format': 'Μορφή', 'cp.theme': 'Θέμα', 'cp.hook': 'Αφορμή', 'cp.angle': 'Οπτική', 'cp.slotBudget': 'Προϋπολογισμός', 'cp.status': 'Κατάσταση', 'cp.holiday': 'Αφορμή: {name}',
      'cp.st.planned': 'Προγραμματισμένο', 'cp.st.generated': 'Δημιουργήθηκε', 'cp.st.scheduled': 'Προγραμματίστηκε', 'cp.st.done': 'Ολοκληρώθηκε', 'cp.st.skipped': 'Παραλείφθηκε',
      'cp.generate': 'Δημιουργία', 'cp.generating': 'Δημιουργία…', 'cp.generated': 'Τα δημιουργικά δημιουργήθηκαν — θα τα βρείτε στη Δημιουργία και στο ιστορικό σας.', 'cp.openCreate': 'Άνοιγμα στη Δημιουργία', 'cp.skip': 'Παράλειψη', 'cp.unskip': 'Προγραμματισμός ξανά',
      'cp.saved': 'Αποθηκεύτηκε', 'cp.calendar': 'Άνοιγμα Ημερολογίου', 'cp.delete': 'Διαγραφή πλάνου', 'cp.confirmDelete': 'Να διαγραφεί αυτό το πλάνο; Τα δημιουργικά που έγιναν μένουν στο ιστορικό σας.', 'cp.deleted': 'Το πλάνο διαγράφηκε',
      'cp.organic': 'Οργανικό πλάνο: χωρίς διαφημιστικό προϋπολογισμό, οι θέσεις είναι αναρτήσεις.', 'cp.source.offline': 'Τα θέματα προέρχονται από το προφίλ της μάρκας: συνδέστε έναν συγγραφέα AI στις Ρυθμίσεις για ένα νήμα στα μέτρα σας.',
      'cp.count': '{n} δημιουργικά · {h} αφορμές γιορτών', 'cp.f.image': 'Εικόνα', 'cp.f.video': 'Βίντεο', 'cp.f.carousel': 'Καρουζέλ', 'cp.f.story': 'Story',
      'cp.needDates': 'Η περίοδος χρειάζεται αρχή και τέλος, τουλάχιστον 3 και το πολύ 120 ημέρες.', 'cp.pickBrand': 'Προσθέστε πρώτα μια μάρκα.', 'cp.marketsHint': 'Έως 8. Αφήστε το κενό για πλάνο χωρίς τοπικές γιορτές.'
    },
    fr: {
      'cp.brand.h': 'La marque du plan. Un plan par marque ; le calendrier les affiche côte à côte.',
      'cp.objective.h': 'Ce que la période doit obtenir : notoriété, trafic, leads ou ventes. Cela fixe le mélange de formats et la part d’offres dans le plan.',
      'cp.start.h': 'Le premier jour de publication. Commencez un jour ouvré dans quelques jours, pour que les premières publications puissent être relues.',
      'cp.end.h': 'Le dernier jour de publication. Quatre à six semaines font un bon premier plan ; plus long, le plan dérive au fil des résultats.',
      'cp.cadence.h': 'Combien de publications par semaine. Trois ou quatre sont tenables pour une petite marque ; quotidien, c’est pour des équipes qui relisent chaque jour.',
      'cp.platforms.h': 'Les réseaux où le plan publie. Chaque créneau est conçu pour un réseau, dans son format natif.',
      'cp.markets.h': 'Les pays ou langues couverts par le plan. Les fêtes et moments locaux de chaque marché sont placés dans le calendrier.',
      'cp.focus.h': 'Produits, lancements ou offres au cœur de la période, un par ligne. Le plan construit ses créneaux autour d’eux.',
      'cp.notes.h': 'Tout ce que le planificateur doit respecter : dates à éviter, jour de lancement, ton de la période, ce qu’il ne faut pas publier.',
      'cp.focus.ex.1.t': 'Lancement',
      'cp.focus.ex.1.b': 'Lancement de [produit] le [date]\nOffre de lancement jusqu’au [date]\nContenus FAQ et tutoriels',
      'cp.focus.ex.2.t': 'Saisonnier',
      'cp.focus.ex.2.b': 'Collection de printemps\nGuide cadeaux pour la fête des Mères\nWeek-end livraison offerte',
      'cp.focus.ex.3.t': 'Services',
      'cp.focus.ex.3.b': 'Offre de consultation gratuite\nHistoires de clients\nLes coulisses de [service]',
      'cp.notes.ex.1.t': 'Règles de lancement',
      'cp.notes.ex.1.b': 'Aucune publication le [date] (événement interne). Le jour du lancement [date] a deux publications. Ton chaleureux, pas de remise avant le lancement.',
      'cp.notes.ex.2.t': 'Conformité',
      'cp.notes.ex.2.b': 'Chaque publication sur [produit] porte la mention « [mention obligatoire] ». Pas de photos avant/après.',
      'cp.notes.ex.3.t': 'Réutilisation',
      'cp.notes.ex.3.b': 'Réutiliser les trois meilleurs Reels du mois dernier en semaine 1. Mentionner la newsletter une publication sur trois.',
'cp.nav': 'Plan de campagne', 'cp.title': 'Planificateur de campagne', 'cp.sub': 'Un objectif, un budget, une période et vos marchés deviennent un plan daté de créations : lancement, construction, poussée, avec les fêtes locales comme accroches. Chaque créneau s\'ouvre dans Créer comme brief et figure dans le Calendrier.',
      'cp.new': 'Nouveau plan', 'cp.brand': 'Marque', 'cp.objective': 'Objectif', 'cp.budget': 'Budget ({cur})', 'cp.start': 'Du', 'cp.end': 'Au',
      'cp.markets': 'Marchés (fêtes locales)', 'cp.platforms': 'Réseaux', 'cp.cadence': 'Créations par semaine', 'cp.focus': 'Rubrique (facultatif)', 'cp.notes': 'Notes pour le planificateur (facultatif) — offres, phrases obligatoires, jours à éviter',
      'cp.make': 'Planifier la campagne', 'cp.making': 'Planification…', 'cp.made': 'Plan prêt — relisez les créneaux, puis générez chaque création à l\'approche de son jour.',
      'cp.empty': 'Aucun plan pour l\'instant. Remplissez le formulaire pour diriger votre première campagne.', 'cp.back': 'Tous les plans', 'cp.plans': 'Vos plans',
      'cp.o.awareness': 'Notoriété', 'cp.o.traffic': 'Trafic vers le site', 'cp.o.leads': 'Prospects', 'cp.o.sales': 'Ventes', 'cp.o.app_installs': 'Installations d\'application', 'cp.o.engagement': 'Engagement', 'cp.o.subscriptions': 'Abonnements',
      'cp.ph.launch': 'Lancement', 'cp.ph.build': 'Construction', 'cp.ph.push': 'Poussée', 'cp.summary': 'Le fil de la campagne', 'cp.phases': 'Phases et budget',
      'cp.slots': 'Créneaux de création', 'cp.day': 'Jour', 'cp.network': 'Réseau', 'cp.market': 'Marché', 'cp.format': 'Format', 'cp.theme': 'Thème', 'cp.hook': 'Accroche', 'cp.angle': 'Angle', 'cp.slotBudget': 'Budget', 'cp.status': 'Statut', 'cp.holiday': 'Accroche : {name}',
      'cp.st.planned': 'Planifié', 'cp.st.generated': 'Généré', 'cp.st.scheduled': 'Programmé', 'cp.st.done': 'Terminé', 'cp.st.skipped': 'Ignoré',
      'cp.generate': 'Générer', 'cp.generating': 'Génération…', 'cp.generated': 'Créations générées — elles sont dans Créer et dans votre historique.', 'cp.openCreate': 'Ouvrir dans Créer', 'cp.skip': 'Ignorer', 'cp.unskip': 'Replanifier',
      'cp.saved': 'Enregistré', 'cp.calendar': 'Ouvrir le Calendrier', 'cp.delete': 'Supprimer le plan', 'cp.confirmDelete': 'Supprimer ce plan ? Les créations générées restent dans votre historique.', 'cp.deleted': 'Plan supprimé',
      'cp.organic': 'Plan organique : sans budget média, les créneaux sont des publications.', 'cp.source.offline': 'Les thèmes viennent du profil de la marque : connectez un rédacteur IA dans Réglages pour un fil sur mesure.',
      'cp.count': '{n} créations · {h} accroches de fêtes', 'cp.f.image': 'Image', 'cp.f.video': 'Vidéo', 'cp.f.carousel': 'Carrousel', 'cp.f.story': 'Story',
      'cp.needDates': 'La période a besoin d\'un début et d\'une fin, de 3 jours au moins et de 120 jours au plus.', 'cp.pickBrand': 'Ajoutez d\'abord une marque.', 'cp.marketsHint': 'Jusqu\'à 8. Laissez vide pour un plan sans fêtes locales.'
    },
    de: {
      'cp.brand.h': 'Die Marke des Plans. Ein Plan pro Marke; der Kalender zeigt sie nebeneinander.',
      'cp.objective.h': 'Was der Zeitraum erreichen soll: Bekanntheit, Traffic, Leads oder Verkauf. Das bestimmt den Formatmix und den Anteil der Angebote im Plan.',
      'cp.start.h': 'Der erste Veröffentlichungstag. Beginnen Sie an einem Werktag in ein paar Tagen, damit die ersten Posts geprüft werden können.',
      'cp.end.h': 'Der letzte Veröffentlichungstag. Vier bis sechs Wochen sind ein guter erster Plan; längere Pläne driften, sobald Ergebnisse kommen.',
      'cp.cadence.h': 'Wie viele Posts pro Woche. Drei bis vier sind für eine kleine Marke tragfähig; täglich ist für Teams, die jeden Tag prüfen können.',
      'cp.platforms.h': 'Die Netzwerke, auf denen der Plan postet. Jeder Slot wird für ein Netzwerk in seinem nativen Format gemacht.',
      'cp.markets.h': 'Die Länder oder Sprachen, die der Plan abdeckt. Feiertage und lokale Anlässe jedes Markts werden in den Kalender gesetzt.',
      'cp.focus.h': 'Produkte, Launches oder Angebote, um die es im Zeitraum geht, eines pro Zeile. Der Plan baut seine Slots darum herum.',
      'cp.notes.h': 'Alles, was der Planer beachten muss: Sperrtermine, ein Launch-Tag, ein Ton für den Zeitraum, was nicht gepostet werden soll.',
      'cp.focus.ex.1.t': 'Launch',
      'cp.focus.ex.1.b': 'Launch von [Produkt] am [Datum]\nFrühbucher-Angebot bis [Datum]\nFAQ- und Anleitungsinhalte',
      'cp.focus.ex.2.t': 'Saisonal',
      'cp.focus.ex.2.b': 'Frühjahrskollektion\nGeschenkeguide zum Muttertag\nWochenende mit kostenlosem Versand',
      'cp.focus.ex.3.t': 'Dienstleistung',
      'cp.focus.ex.3.b': 'Angebot: kostenlose Erstberatung\nKundengeschichten\nHinter den Kulissen von [Leistung]',
      'cp.notes.ex.1.t': 'Launch-Regeln',
      'cp.notes.ex.1.b': 'Keine Posts am [Datum] (Firmenevent). Der Launch-Tag [Datum] bekommt zwei Posts. Warmer Ton, keine Rabatte vor dem Launch.',
      'cp.notes.ex.2.t': 'Compliance',
      'cp.notes.ex.2.b': 'Jeder Post zu [Produkt] trägt die Zeile „[Pflichthinweis]“. Keine Vorher-nachher-Bilder.',
      'cp.notes.ex.3.t': 'Wiederverwendung',
      'cp.notes.ex.3.b': 'Die drei besten Reels des Vormonats in Woche 1 wiederverwenden. In jedem dritten Post den Newsletter erwähnen.',
'cp.nav': 'Kampagnenplan', 'cp.title': 'Kampagnenplaner', 'cp.sub': 'Ein Ziel, ein Budget, ein Zeitraum und Ihre Märkte werden zu einem datierten Plan von Creatives: Start, Aufbau, Schub, mit den lokalen Feiertagen als Aufhänger. Jeder Slot öffnet sich in Erstellen als Briefing und steht im Kalender.',
      'cp.new': 'Neuer Plan', 'cp.brand': 'Marke', 'cp.objective': 'Ziel', 'cp.budget': 'Budget ({cur})', 'cp.start': 'Von', 'cp.end': 'Bis',
      'cp.markets': 'Märkte (lokale Feiertage)', 'cp.platforms': 'Netzwerke', 'cp.cadence': 'Creatives pro Woche', 'cp.focus': 'Bereich (optional)', 'cp.notes': 'Hinweise für den Planer (optional) – Angebote, Pflichtsätze, zu meidende Tage',
      'cp.make': 'Kampagne planen', 'cp.making': 'Wird geplant…', 'cp.made': 'Plan fertig – prüfen Sie die Slots und erzeugen Sie jedes Creative, wenn sein Tag näher rückt.',
      'cp.empty': 'Noch keine Pläne. Füllen Sie das Formular aus, um Ihre erste Kampagne zu planen.', 'cp.back': 'Alle Pläne', 'cp.plans': 'Ihre Pläne',
      'cp.o.awareness': 'Bekanntheit', 'cp.o.traffic': 'Website-Besuche', 'cp.o.leads': 'Leads', 'cp.o.sales': 'Verkäufe', 'cp.o.app_installs': 'App-Installationen', 'cp.o.engagement': 'Interaktion', 'cp.o.subscriptions': 'Abonnements',
      'cp.ph.launch': 'Start', 'cp.ph.build': 'Aufbau', 'cp.ph.push': 'Schub', 'cp.summary': 'Der rote Faden', 'cp.phases': 'Phasen und Budget',
      'cp.slots': 'Creative-Slots', 'cp.day': 'Tag', 'cp.network': 'Netzwerk', 'cp.market': 'Markt', 'cp.format': 'Format', 'cp.theme': 'Thema', 'cp.hook': 'Aufhänger', 'cp.angle': 'Blickwinkel', 'cp.slotBudget': 'Budget', 'cp.status': 'Status', 'cp.holiday': 'Aufhänger: {name}',
      'cp.st.planned': 'Geplant', 'cp.st.generated': 'Erzeugt', 'cp.st.scheduled': 'Terminiert', 'cp.st.done': 'Erledigt', 'cp.st.skipped': 'Übersprungen',
      'cp.generate': 'Erzeugen', 'cp.generating': 'Wird erzeugt…', 'cp.generated': 'Creatives erzeugt – Sie finden sie unter Erstellen und im Verlauf.', 'cp.openCreate': 'In Erstellen öffnen', 'cp.skip': 'Überspringen', 'cp.unskip': 'Wieder einplanen',
      'cp.saved': 'Gespeichert', 'cp.calendar': 'Kalender öffnen', 'cp.delete': 'Plan löschen', 'cp.confirmDelete': 'Diesen Plan löschen? Erzeugte Creatives bleiben im Verlauf.', 'cp.deleted': 'Plan gelöscht',
      'cp.organic': 'Organischer Plan: kein Mediabudget, die Slots sind Beiträge.', 'cp.source.offline': 'Die Themen stammen aus dem Markenprofil: Verbinden Sie unter Einstellungen einen KI-Texter für einen maßgeschneiderten Faden.',
      'cp.count': '{n} Creatives · {h} Feiertags-Aufhänger', 'cp.f.image': 'Bild', 'cp.f.video': 'Video', 'cp.f.carousel': 'Karussell', 'cp.f.story': 'Story',
      'cp.needDates': 'Der Zeitraum braucht Anfang und Ende, mindestens 3 und höchstens 120 Tage.', 'cp.pickBrand': 'Legen Sie zuerst eine Marke an.', 'cp.marketsHint': 'Bis zu 8. Leer lassen für einen Plan ohne lokale Feiertage.'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });

  function T(k, vars) {
    var s = AP.t(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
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
    (kids || []).forEach(function (c) { if (c != null && c !== false) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  // label + the field's "?" explanation (studio strings <key>.h), then the input
  function lbl(key, input, vars) {
    var lab = h('label', { cls: 'cp-lbl', text: T(key, vars) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key, vars)) : null;
    var ex = (typeof AP.examples === 'function') ? AP.examples(key, input) : null;
    return h('div', {}, [q ? h('div', { cls: 'kh' }, [lab, q]) : lab, input, ex]);
  }
  function select(opts, value, onchange) {
    var s = h('select', { cls: 'inp', onchange: onchange });
    opts.forEach(function (o) { s.appendChild(h('option', { value: o.id, text: o.label })); });
    s.value = value == null ? '' : value;
    return s;
  }
  function clear(el) { while (el && el.firstChild) el.removeChild(el.firstChild); }
  function enc(s) { return encodeURIComponent(String(s)); }
  function money(n, cur) { var v = Math.round(Number(n || 0) * 100) / 100; return (isFinite(v) ? v.toFixed(2) : '0.00') + ' ' + (cur || ''); }
  function iso(d) { return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function dayLabel(s) {
    var d = new Date(s + 'T12:00:00');
    try { return d.toLocaleDateString(AP.i18n.locale && AP.i18n.locale() || undefined, { weekday: 'short', day: 'numeric', month: 'short' }); }
    catch (_) { return s; }
  }
  var NET = { meta: 'Instagram / Facebook', google: 'Google / YouTube', tiktok: 'TikTok', linkedin: 'LinkedIn', x: 'X', reddit: 'Reddit', amazon: 'Amazon' };
  var OBJECTIVES = ['awareness', 'traffic', 'leads', 'sales', 'subscriptions', 'engagement', 'app_installs'];
  var FORMATS = ['image', 'video', 'carousel', 'story'];

  // AdPilot Glass, both themes: theme tokens only (studio.html :root). The cards and plan
  // tiles are glass; the creatives a slot generated sit on SOLID, neutral work surfaces.
  if (!document.getElementById('cp-css')) {
    document.head.appendChild(h('style', { id: 'cp-css', text:
      '.cp{max-width:none}.cp-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px}' +
      '.cp-head h1{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.02em;margin-right:auto;min-width:0;overflow-wrap:anywhere}' +
      '.cp>.cp-sub{color:var(--ink);font-size:13.5px;max-width:760px}' +   // on the scene: full ink, 4.5:1 over the glows
      '.cp-mini{--panel:var(--work);--tile:var(--work2);--field:var(--work2);--line:var(--work-line);--line2:var(--work-line2)}' +
      '.cp-card{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-card);padding:20px 22px;margin-bottom:18px;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '.cp-card h2{font-family:var(--fd);font-size:16px;font-weight:700;margin-bottom:8px;position:relative;padding-bottom:9px}' +
      '.cp-card h2::after{content:"";position:absolute;left:0;bottom:0;width:26px;height:3px;border-radius:2px;background:linear-gradient(90deg,var(--accent),var(--clay))}' +
      '.cp-sub{font-size:12.5px;color:var(--muted)}.cp-note{font-size:12px;color:var(--muted);margin-top:6px}' +
      '.cp-lbl{display:block;font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:12px 0 5px}' +
      // the shared .inp look (background-color only: a background shorthand would reset the select chevron)
      '.cp .inp{font-size:13.5px}.cp select.inp{padding-right:30px}' +
      '.cp textarea.inp{min-height:62px;resize:vertical}.cp input[type=checkbox]{accent-color:var(--accent)}' +
      '.cp-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0 14px}' +
      '.cp-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.cp-chk{display:inline-flex;align-items:center;gap:6px;font-size:13px;min-height:32px;margin:2px 12px 2px 0}' +
      '.cp .btn.sm{padding:6px 12px;font-size:12.5px;min-height:34px}' +
      '.cp-tag{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;padding:3px 7px;border-radius:999px;background:var(--wash);color:var(--muted);white-space:nowrap}' +
      '.cp-tag.generated,.cp-tag.scheduled,.cp-tag.done{background:var(--ok-soft);color:var(--ok-ink)}.cp-tag.planned{background:var(--accent-soft);color:var(--accent2)}' +
      '.cp-tag.skipped{background:transparent;color:var(--muted);box-shadow:inset 0 0 0 1px var(--line2)}' +
      '.cp-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}' +
      '.cp-item{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;text-align:left;cursor:pointer;font-family:var(--fb);color:var(--ink);box-shadow:var(--shadow-btn);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter);transition:border-color var(--speed) var(--ease),transform .2s var(--ease)}' +
      '.cp-item:hover{border-color:var(--accent-line);transform:translateY(-1px)}.cp-item:focus-visible{border-color:var(--accent-line);outline:2px solid var(--focus);outline-offset:2px}' +
      '.cp-item b{display:block;font-family:var(--fd);font-size:14.5px;margin-bottom:4px;overflow-wrap:anywhere}' +
      '.cp-phases{display:flex;gap:6px;margin-top:4px}.cp-phase{border-radius:12px;padding:9px 12px;background:var(--accent-soft);color:var(--ink);border:1px solid var(--accent-line);min-width:0;overflow:hidden}' +
      '.cp-phase.build{background:var(--accent);border-color:var(--accent);color:#fff}.cp-phase.push{background:var(--solid);border-color:var(--solid);color:var(--on-solid)}' +
      '.cp-phase .n{font-family:var(--fm);font-size:10px;text-transform:uppercase;letter-spacing:.05em}.cp-phase .m{font-family:var(--fd);font-size:14px;font-weight:700;margin-top:2px}' +
      '.cp-slot{display:grid;grid-template-columns:130px minmax(0,1fr) 160px;gap:0 14px;padding:14px 0;border-top:1px solid var(--line)}.cp-slot:first-child{border-top:0;padding-top:4px}' +
      '.cp-slot.skipped>div:not(.acts){opacity:.62}.cp-slot .d{font-family:var(--fm);font-size:12px;font-weight:700}.cp-slot .hol{color:var(--accent2);font-size:12px;font-weight:600;margin-top:4px}' +
      '.cp-slot .meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:6px}.cp-slot .meta select.inp{width:auto;min-height:34px;padding:5px 30px 5px 10px;font-size:12.5px}' +
      '.cp-slot .f .inp{margin-top:6px}.cp-slot .acts{display:flex;flex-direction:column;gap:6px;align-items:stretch}' +
      '.cp-mini{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px;margin-top:10px;grid-column:1/-1}.cp-mini:empty{display:none}' +
      '.cp-mini>div{border:1px solid var(--work-line);border-radius:12px;padding:8px;background:var(--work);color:var(--ink);font-size:12.5px;overflow-wrap:anywhere}' +
      '.cp-mini img{width:100%;border-radius:8px;display:block;margin-bottom:6px;background:var(--work2)}' +
      // the empty state sits on the scene: a glass tile with full ink
      '.cp-empty{border:1px dashed var(--line2);border-radius:var(--r-card);padding:32px 16px;text-align:center;color:var(--ink);font-size:13.5px;background-color:var(--panel);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '@media (max-width:640px){.cp-slot{grid-template-columns:minmax(0,1fr)}.cp-slot .acts{flex-direction:row;flex-wrap:wrap;margin-top:8px}.cp-slot .acts>div{flex:1 1 100%}' +
      '.cp-phases{flex-direction:column}.cp-head h1{font-size:20px;flex:1 1 100%;order:-1}.cp-card{padding:16px 14px}}' }));
  }

  var S = { root: null, mode: 'list', plan: null, brands: null, markets: null, focusSid: null };
  function api(p, o) { return AP.api(p, o); }

  async function brands() { if (!S.brands) S.brands = (await api('/brands', { quiet: true })) || []; return S.brands; }
  async function markets() {
    if (!S.markets) { try { S.markets = ((await api('/expand/markets', { quiet: true })) || {}).markets || []; } catch (e) { S.markets = []; } }
    return S.markets;
  }

  // ---- list + form ----
  async function drawList() {
    var root = S.root; clear(root);
    var wrap = h('div', { cls: 'cp' }); root.appendChild(wrap);
    wrap.appendChild(h('div', { cls: 'cp-head' }, [h('h1', { text: T('cp.title') }),
      h('button', { cls: 'btn pri', type: 'button', text: T('cp.new'), onclick: function () { S.mode = S.mode === 'new' ? 'list' : 'new'; drawList(); } })]));
    wrap.appendChild(h('div', { cls: 'cp-sub', style: 'margin:-6px 0 14px', text: T('cp.sub') }));
    if (S.mode === 'new') wrap.appendChild(await form());
    var list = h('div', { cls: 'cp-list' }); wrap.appendChild(list);
    var data;
    try { data = await api('/campaign-plans', { quiet: true }); } catch (e) { data = { plans: [] }; }
    var plans = (data && data.plans) || [];
    if (!plans.length) { list.appendChild(h('div', { cls: 'cp-empty', style: 'grid-column:1/-1', text: T('cp.empty') })); return; }
    plans.forEach(function (p) {
      list.appendChild(h('button', { cls: 'cp-item', type: 'button', onclick: function () { open(p.id); } }, [
        h('b', { text: (p.brand || '') + ' · ' + T('cp.o.' + p.objective) }),
        h('div', { cls: 'cp-sub', text: dayLabel(p.start) + ' – ' + dayLabel(p.end) + ' · ' + money(p.budget, p.currency) }),
        h('div', { cls: 'cp-row', style: 'margin-top:6px' }, [h('span', { cls: 'cp-tag planned', text: String(p.slots) }),
          h('span', { cls: 'cp-tag generated', text: String(p.generated) + ' ' + T('cp.st.generated').toLowerCase() })])]));
    });
  }

  async function form() {
    var bs, ms;
    try { bs = await brands(); ms = await markets(); } catch (e) { return h('div', { cls: 'cp-card', text: e.message }); }
    if (!bs.length) return h('div', { cls: 'cp-card', text: T('cp.pickBrand') });
    var f = {};
    f.brand = select(bs.map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), bs[0].slug, function () { syncCur(); });
    f.objective = select(OBJECTIVES.map(function (o) { return { id: o, label: T('cp.o.' + o) }; }), 'traffic');
    f.budget = h('input', { cls: 'inp', type: 'number', min: 0, step: 10, value: 0 });
    var today = new Date(); var s = new Date(today.getTime() + 864e5), e = new Date(today.getTime() + 30 * 864e5);
    f.start = h('input', { cls: 'inp', type: 'date', value: iso(s) });
    f.end = h('input', { cls: 'inp', type: 'date', value: iso(e) });
    f.cadence = select([1, 2, 3, 4, 5, 6, 7].map(function (n) { return { id: String(n), label: String(n) }; }), '3');
    f.focus = h('input', { cls: 'inp', maxlength: 120 });
    f.notes = h('textarea', { cls: 'inp', maxlength: 1000 });
    var budgetLbl = h('label', { cls: 'cp-lbl' });
    function syncCur() {
      var b = bs.filter(function (x) { return x.slug === f.brand.value; })[0] || {};
      budgetLbl.textContent = T('cp.budget', { cur: b.currency || 'EUR' });
    }
    syncCur();
    var nets = h('div', {});
    ['meta', 'google', 'tiktok', 'linkedin', 'x'].forEach(function (n) {
      nets.appendChild(h('label', { cls: 'cp-chk' }, [h('input', { type: 'checkbox', value: n, checked: n === 'meta' }), NET[n]]));
    });
    var mk = h('div', { cls: 'cp-row' });
    ms.forEach(function (m) {
      mk.appendChild(h('label', { cls: 'cp-chk' }, [h('input', { type: 'checkbox', value: m.market }), (m.name || m.market) + ' (' + m.market + ')']));
    });
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('cp.make') });
    go.addEventListener('click', async function () {
      var platforms = [].map.call(nets.querySelectorAll('input:checked'), function (c) { return c.value; });
      var mkts = [].map.call(mk.querySelectorAll('input:checked'), function (c) { return c.value; }).slice(0, 8);
      if (!f.start.value || !f.end.value) { AP.toast(T('cp.needDates'), true); return; }
      var body = { brand: f.brand.value, objective: f.objective.value, budget: Math.max(0, parseFloat(f.budget.value) || 0),
        start: f.start.value, end: f.end.value, markets: mkts, platforms: platforms.length ? platforms : ['meta'],
        cadence: parseInt(f.cadence.value, 10) || 3, focus: f.focus.value.trim() || null, notes: f.notes.value.trim() || null };
      go.disabled = true; go.textContent = T('cp.making');
      try {
        var p = await api('/campaign-plans', { method: 'POST', body: body });
        AP.toast(T('cp.made'));
        S.plan = p; S.mode = 'plan'; drawPlan();
      } catch (e) { /* toasted */ } finally { go.disabled = false; go.textContent = T('cp.make'); }
    });
    return h('div', { cls: 'cp-card' }, [h('h2', { text: T('cp.new') }),
      h('div', { cls: 'cp-grid' }, [lbl('cp.brand', f.brand), lbl('cp.objective', f.objective), h('div', {}, [budgetLbl, f.budget]),
        lbl('cp.start', f.start), lbl('cp.end', f.end), lbl('cp.cadence', f.cadence), lbl('cp.focus', f.focus)]),
      lbl('cp.platforms', nets), lbl('cp.markets', mk), h('div', { cls: 'cp-note', text: T('cp.marketsHint') }),
      lbl('cp.notes', f.notes), h('div', { cls: 'cp-row', style: 'margin-top:12px' }, [go])]);
  }

  // ---- one plan ----
  async function open(id, sid) {
    try { S.plan = await api('/campaign-plans/' + enc(id)); } catch (e) { S.mode = 'list'; drawList(); return; }
    S.mode = 'plan'; S.focusSid = sid || null; drawPlan();
  }

  function drawPlan() {
    var root = S.root; clear(root);
    var p = S.plan, cur = p.currency || '';
    var wrap = h('div', { cls: 'cp' }); root.appendChild(wrap);
    wrap.appendChild(h('div', { cls: 'cp-head' }, [
      h('button', { cls: 'btn ghost sm', type: 'button', text: '← ' + T('cp.back'), onclick: function () { S.mode = 'list'; S.plan = null; drawList(); } }),
      h('h1', { text: (p.brand || '') + ' · ' + T('cp.o.' + p.objective) }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('cp.calendar'), onclick: function () { if (window.switchView) window.switchView('ext-calendar'); } }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('cp.delete'), onclick: async function () {
        if (!window.confirm(T('cp.confirmDelete'))) return;
        try { await api('/campaign-plans/' + enc(p.id), { method: 'DELETE' }); AP.toast(T('cp.deleted')); S.mode = 'list'; S.plan = null; drawList(); } catch (e) { /* toasted */ }
      } })]));
    var hol = (p.slots || []).filter(function (s) { return s.holiday; }).length;
    var top = h('div', { cls: 'cp-card' }, [h('h2', { text: T('cp.summary') }),
      h('div', { cls: 'cp-sub', text: dayLabel(p.start) + ' – ' + dayLabel(p.end) + ' · ' + T('cp.count', { n: (p.slots || []).length, h: hol }) + (p.markets && p.markets.length ? ' · ' + p.markets.join(', ') : '') }),
      h('p', { style: 'margin-top:8px;font-size:14px', text: p.summary || '' })]);
    if (!(p.budget > 0)) top.appendChild(h('div', { cls: 'cp-note', text: T('cp.organic') }));
    if (p.source === 'offline') top.appendChild(h('div', { cls: 'cp-note', text: T('cp.source.offline') }));
    wrap.appendChild(top);
    // phases
    var ph = h('div', { cls: 'cp-phases' });
    (p.phases || []).forEach(function (x) {
      var sum = (p.slots || []).filter(function (s) { return s.phase === x.name && s.status !== 'skipped'; }).reduce(function (a, s) { return a + (s.budget || 0); }, 0);
      var seg = h('div', { cls: 'cp-phase ' + x.name }, [h('div', { cls: 'n', text: T('cp.ph.' + x.name) + ' · ' + dayLabel(x.start) + ' – ' + dayLabel(x.end) }),
        h('div', { cls: 'm', text: p.budget > 0 ? money(sum, cur) : Math.round(x.share * 100) + ' %' })]);
      seg.style.flex = String(Math.max(0.5, x.share * 10));
      ph.appendChild(seg);
    });
    wrap.appendChild(h('div', { cls: 'cp-card' }, [h('h2', { text: T('cp.phases') }), ph]));
    // slots
    var host = h('div', {});
    wrap.appendChild(h('div', { cls: 'cp-card' }, [h('h2', { text: T('cp.slots') }), host]));
    (p.slots || []).forEach(function (s) { host.appendChild(slotRow(s)); });
    if (S.focusSid) {
      var el = [].filter.call(host.querySelectorAll('[data-sid]'), function (x) { return x.getAttribute('data-sid') === String(S.focusSid); })[0];
      var still = false;   // reduced motion: an explicit 'smooth' would ignore the CSS rule
      try { still = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (_) {}
      if (el && el.scrollIntoView) setTimeout(function () { el.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'center' }); }, 50);
      S.focusSid = null;
    }
  }

  async function patch(s, body) {
    var r = await api('/campaign-plans/' + enc(S.plan.id) + '/slots/' + enc(s.sid), { method: 'PATCH', body: body, quiet: true });
    Object.assign(s, r.slot || {});
    return s;
  }

  function slotRow(s) {
    var p = S.plan, cur = p.currency || '';
    var row = h('div', { cls: 'cp-slot' + (s.status === 'skipped' ? ' skipped' : ''), 'data-sid': s.sid });
    var left = h('div', {}, [h('div', { cls: 'd', text: dayLabel(s.date) }), h('div', { cls: 'cp-sub', text: T('cp.ph.' + s.phase) })]);
    if (s.holiday) left.appendChild(h('div', { cls: 'hol', text: T('cp.holiday', { name: s.holiday }) }));
    var date = h('input', { cls: 'inp', type: 'date', value: s.date, min: p.start, max: p.end, style: 'margin-top:6px;padding:5px 8px;font-size:12.5px' });
    date.addEventListener('change', async function () {
      if (!date.value) return;
      try { await patch(s, { date: date.value }); AP.toast(T('cp.saved')); drawPlan(); } catch (e) { date.value = s.date; }
    });
    left.appendChild(date);
    var net = select(Object.keys(NET).map(function (n) { return { id: n, label: NET[n] }; }), s.platform, function () { save({ platform: net.value }); });
    var fmt = select(FORMATS.map(function (x) { return { id: x, label: T('cp.f.' + x) }; }), s.format || 'image', function () { save({ format: fmt.value }); });
    var meta = h('div', { cls: 'meta' }, [net, fmt, s.market ? h('span', { cls: 'cp-tag', text: s.market }) : null, h('span', { cls: 'cp-tag ' + s.status, text: T('cp.st.' + s.status) })]);
    var theme = h('input', { cls: 'inp', value: s.theme || '', maxlength: 300, 'aria-label': T('cp.theme'), placeholder: T('cp.theme') });
    var hook = h('input', { cls: 'inp', value: s.hook || '', maxlength: 300, 'aria-label': T('cp.hook'), placeholder: T('cp.hook') });
    var timer = null;
    function save(body) {
      clearTimeout(timer);
      timer = setTimeout(async function () { try { await patch(s, body); AP.toast(T('cp.saved')); } catch (e) { /* toasted */ } }, 500);
    }
    theme.addEventListener('input', function () { save({ theme: theme.value }); });
    hook.addEventListener('input', function () { save({ hook: hook.value }); });
    var fields = h('div', { cls: 'f' }, [meta, theme, hook]);
    var budget = h('input', { cls: 'inp', type: 'number', min: 0, step: 1, value: s.budget || 0, 'aria-label': T('cp.slotBudget') });
    budget.addEventListener('change', function () { save({ budget: Math.max(0, parseFloat(budget.value) || 0) }); });
    var gen = h('button', { cls: 'btn pri sm', type: 'button', text: T('cp.generate'), disabled: s.status === 'skipped' });
    var out = h('div', { cls: 'cp-mini' });
    gen.addEventListener('click', async function () {
      gen.disabled = true; gen.textContent = T('cp.generating');
      try {
        var b = await api('/campaign-plans/' + enc(p.id) + '/slots/' + enc(s.sid) + '/brief', { method: 'POST' });
        var r = await api('/generate', { method: 'POST', body: b.generate });
        var vs = (r && r.variants) || [];
        await patch(s, { creative_ids: vs.map(function (v) { return v.id; }).filter(Boolean).slice(0, 20) });
        AP.toast(T('cp.generated'));
        clear(out);
        vs.forEach(function (v) {
          var c = v.ad_copy || {}, x = c.extra || {};
          var src = AP.safeUrl(x.image || x.image_url || '', 'img');
          var card = h('div', {});
          if (src) { var im = h('img', { alt: '' }); im.src = src; card.appendChild(im); }
          card.appendChild(h('b', { text: c.headline || '' }));
          card.appendChild(h('div', { text: c.primary_text || '' }));
          out.appendChild(card);
        });
        if (vs.length && typeof window.renderResults === 'function') {
          out.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('cp.openCreate'), onclick: function () {
            try { window.renderResults(vs); } catch (e) { /* the studio's own view */ }
            if (window.switchView) window.switchView('studio');
          } }));
        }
        var tag = meta.querySelector('.cp-tag:last-child'); if (tag) { tag.className = 'cp-tag ' + s.status; tag.textContent = T('cp.st.' + s.status); }
      } catch (e) { /* toasted */ } finally { gen.disabled = false; gen.textContent = T('cp.generate'); }
    });
    var skip = h('button', { cls: 'btn ghost sm', type: 'button', text: T(s.status === 'skipped' ? 'cp.unskip' : 'cp.skip'), onclick: async function () {
      try { await patch(s, { status: s.status === 'skipped' ? 'planned' : 'skipped' }); drawPlan(); } catch (e) { /* toasted */ }
    } });
    var acts = h('div', { cls: 'acts' }, [p.budget > 0 ? h('div', {}, [h('label', { cls: 'cp-lbl', style: 'margin:0 0 4px', text: T('cp.slotBudget') + ' (' + cur + ')' }), budget]) : null, gen, skip]);
    row.appendChild(left); row.appendChild(fields); row.appendChild(acts); row.appendChild(out);
    return row;
  }

  function render(el) {
    S.root = el;
    if (S.mode === 'plan' && S.plan) open(S.plan.id); else drawList();
  }
  AP.registerView({ id: 'planner', label: 'cp.nav', icon: 'plan', order: 21, render: render });
  if (AP.on) AP.on('brand:changed', function () { S.brands = null; });

  // the Calendar's chips open the plan at the slot
  window.AdPilotPlanner = Object.freeze({
    open: function (planId, sid) {
      S.mode = 'plan'; S.plan = { id: planId }; S.focusSid = sid || null;
      if (window.switchView) window.switchView('ext-planner');
      open(planId, sid);
    }
  });
})(window.AdPilot);
