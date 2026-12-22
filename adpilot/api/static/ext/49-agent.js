// The Agent (track: agent) — the studio's global side panel (AdPilot.registerSidePanel):
// a conversation with the specialist council about the brand, the view and the object
// the person has selected. Talks to /agent/messages, /agent/chats, /agent/suggestions
// and /agent/usage (adpilot/api/routes_agent.py). Answers are typed cards (text, list,
// draft, error); the composer offers / for a skill and @ for a mention; the counter
// shows the Standard block of five exchanges per credit and the house credits left.
// Only the window.AdPilot API; the DOM is built with textContent, never innerHTML.
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerSidePanel || !AP.i18n) return;

  var STR = {
    en: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Ask the specialist council about the brand, the campaign or the creative you have selected. It answers with cards you can act on.',
      'ag2.ctx': 'Working on', 'ag2.ctx.h': 'What the Agent sees: the view you are in, the brand and the object you selected. Remove a chip to leave it out of the conversation.',
      'ag2.ctx.view': 'View', 'ag2.ctx.brand': 'Brand', 'ag2.ctx.sel': 'Selected', 'ag2.ctx.none': 'Nothing selected', 'ag2.ctx.noBrand': 'No brand yet',
      'ag2.ctx.remove': 'Leave {what} out', 'ag2.ctx.restore': 'Include the context again',
      'ag2.sel.creative': 'Creative', 'ag2.sel.slot': 'Plan slot', 'ag2.sel.post': 'Post', 'ag2.sel.flow': 'Flow',
      'ag2.empty': 'No conversation yet.', 'ag2.soon': 'Pick a suggestion below or write your own question.',
      'ag2.ask': 'Your message', 'ag2.ask.h': 'Write in any language. Type / to pick a skill (market research, competitors, audience, ad copy, analysis) or @ to point at a product or the selected creative. Enter sends, Shift+Enter adds a line. Standard answers cost 1 credit per 5 exchanges; your plan brings a few from the house each month.',
      'ag2.ask.ph': 'Ask anything about this brand…', 'ag2.send': 'Send', 'ag2.sending': 'Thinking…',
      'ag2.chats': 'Conversation', 'ag2.chats.h': 'The brand’s conversations with the Agent. Each one keeps its own thread; older turns are summarised so the Agent remembers the gist.',
      'ag2.chats.new': 'New', 'ag2.chats.new.h': 'Starts a fresh conversation; the current one stays in the list.', 'ag2.chats.current': 'New conversation',
      'ag2.chats.del': 'Delete', 'ag2.chats.del.h': 'Deletes this conversation for everyone on the account. The credits it used are not returned.',
      'ag2.chats.confirm': 'Delete this conversation?', 'ag2.chats.deleted': 'Conversation deleted',
      'ag2.skill': 'Skill', 'ag2.skill.h': 'The specialists who answer. Without a skill the Agent picks one from your message.',
      'ag2.skill.any': 'Let the Agent choose', 'ag2.skill.clear': 'Remove the skill',
      'ag2.skill.market': 'Market research', 'ag2.skill.competitors': 'Competitor analysis', 'ag2.skill.audience': 'Audience',
      'ag2.skill.copy': 'Ad copy', 'ag2.skill.analysis': 'Instagram & TikTok analysis', 'ag2.skill.virality': 'Virality analysis',
      'ag2.skill.variator': 'Image variator', 'ag2.skill.recreate': 'Recreate an ad', 'ag2.skill.brief': 'Creative brief',
      'ag2.mention': 'Mention', 'ag2.mention.h': 'Points the Agent at a product from the brand memory or at the selected object. Up to five.',
      'ag2.mention.sel': 'The selection', 'ag2.mention.none': 'Nothing to mention yet: add products to the brand memory or select a creative.',
      'ag2.tier': 'Quality', 'ag2.tier.h': 'Standard: 5 exchanges per credit, the everyday council. Maxim: 1 credit per exchange, a stronger model with longer answers for the decisions that matter.',
      'ag2.tier.standard': 'Standard', 'ag2.tier.maxim': 'Maxim',
      'ag2.meter.h': 'Where you are in the current Standard block (five exchanges cost one credit) and how many Agent credits the house still offers this month.',
      'ag2.block': 'Exchange {n} of {size} on this credit', 'ag2.block.fresh': 'The next exchange opens a credit',
      'ag2.house': '{n} Agent credits from the house left', 'ag2.house.none': 'House credits used: your plan’s credits pay now', 'ag2.unlimited': 'Unlimited exchanges',
      'ag2.sug.market': 'What should this brand do first this month?', 'ag2.sug.audience': 'Who is most likely to buy, and why?',
      'ag2.sug.copy': 'Give me three angles for this creative', 'ag2.sug.virality': 'Would people share this? What would make them?',
      'ag2.sug.script': 'Write a 15-second script for this concept', 'ag2.sug.brief': 'Write the brief for the next plan slot',
      'ag2.sug.week': 'What should we post this week?', 'ag2.sug.competitors': 'What did our competitors launch lately?',
      'ag2.sug.analysis': 'Why did the engagement rate move?',
      'ag2.card.copy': 'Copy', 'ag2.card.copy.h': 'Copies the text; paste it into the creative’s field.', 'ag2.card.open': 'Open {view}',
      'ag2.card.error': 'The Agent could not answer this time. Nothing was charged.', 'ag2.view.settings': 'Settings',
      'ag2.act.run': 'Run', 'ag2.act.run.h': 'Runs this proposal through the same view and the same credits as doing it by hand; the estimate is shown first and a cost is confirmed before anything starts.',
      'ag2.act.est': 'Estimate: {n} credits', 'ag2.act.est.one': 'Estimate: 1 credit', 'ag2.act.free': 'No credits', 'ag2.act.est.h': 'What the action will take from your credits: the view’s normal price, nothing extra for the Agent.',
      'ag2.act.confirm': 'Run “{title}” for {n} credits?', 'ag2.act.started': 'Started. Follow it in {view}.', 'ag2.act.done': 'Done. See the result in {view}.',
      'ag2.act.preview': 'Preview ready: {n} steps, nothing executed. Review and run it in {view}.', 'ag2.act.result': 'Result',
      'ag2.act.remix_static': 'New still (remix)', 'ag2.act.score_variant': 'Score the copy', 'ag2.act.team_intent': 'Plan 30 days', 'ag2.act.plan_preview': 'Preview the plan',
      'ag2.err.brand': 'Add a brand first.', 'ag2.you': 'You', 'ag2.agent': 'Agent'
    },
    ro: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Întreabă consiliul de specialiști despre brand, campanie sau creativul selectat. Răspunde cu carduri pe care poți acționa.',
      'ag2.ctx': 'Lucrezi la', 'ag2.ctx.h': 'Ce vede Agentul: ecranul în care ești, brandul și obiectul selectat. Scoate un cip ca să îl lași în afara conversației.',
      'ag2.ctx.view': 'Ecran', 'ag2.ctx.brand': 'Brand', 'ag2.ctx.sel': 'Selectat', 'ag2.ctx.none': 'Nimic selectat', 'ag2.ctx.noBrand': 'Niciun brand încă',
      'ag2.ctx.remove': 'Lasă {what} deoparte', 'ag2.ctx.restore': 'Include contextul din nou',
      'ag2.sel.creative': 'Creativ', 'ag2.sel.slot': 'Slot din plan', 'ag2.sel.post': 'Postare', 'ag2.sel.flow': 'Automatizare',
      'ag2.empty': 'Nicio conversație încă.', 'ag2.soon': 'Alege o sugestie de mai jos sau scrie întrebarea ta.',
      'ag2.ask': 'Mesajul tău', 'ag2.ask.h': 'Scrie în orice limbă. Tastează / ca să alegi o abilitate (cercetare de piață, concurenți, audiență, text de reclamă, analiză) sau @ ca să indici un produs sau creativul selectat. Enter trimite, Shift+Enter adaugă un rând. Răspunsurile Standard costă 1 credit la 5 schimburi; planul tău aduce câteva din partea casei în fiecare lună.',
      'ag2.ask.ph': 'Întreabă orice despre acest brand…', 'ag2.send': 'Trimite', 'ag2.sending': 'Se gândește…',
      'ag2.chats': 'Conversație', 'ag2.chats.h': 'Conversațiile brandului cu Agentul. Fiecare își păstrează firul; rândurile mai vechi sunt rezumate ca Agentul să țină minte esențialul.',
      'ag2.chats.new': 'Nouă', 'ag2.chats.new.h': 'Începe o conversație nouă; cea curentă rămâne în listă.', 'ag2.chats.current': 'Conversație nouă',
      'ag2.chats.del': 'Șterge', 'ag2.chats.del.h': 'Șterge această conversație pentru toți din cont. Creditele folosite nu se întorc.',
      'ag2.chats.confirm': 'Ștergi această conversație?', 'ag2.chats.deleted': 'Conversație ștearsă',
      'ag2.skill': 'Abilitate', 'ag2.skill.h': 'Specialiștii care răspund. Fără abilitate, Agentul alege una din mesajul tău.',
      'ag2.skill.any': 'Lasă Agentul să aleagă', 'ag2.skill.clear': 'Scoate abilitatea',
      'ag2.skill.market': 'Cercetare de piață', 'ag2.skill.competitors': 'Analiza concurenței', 'ag2.skill.audience': 'Audiență',
      'ag2.skill.copy': 'Text de reclamă', 'ag2.skill.analysis': 'Analiză Instagram și TikTok', 'ag2.skill.virality': 'Analiză de viralitate',
      'ag2.skill.variator': 'Variator de imagini', 'ag2.skill.recreate': 'Recreează o reclamă', 'ag2.skill.brief': 'Brief creativ',
      'ag2.mention': 'Mențiune', 'ag2.mention.h': 'Îi arată Agentului un produs din memoria brandului sau obiectul selectat. Cel mult cinci.',
      'ag2.mention.sel': 'Selecția', 'ag2.mention.none': 'Nimic de menționat încă: adaugă produse în memoria brandului sau selectează un creativ.',
      'ag2.tier': 'Calitate', 'ag2.tier.h': 'Standard: 5 schimburi pe credit, consiliul de zi cu zi. Maxim: 1 credit pe schimb, un model mai puternic cu răspunsuri mai lungi pentru deciziile care contează.',
      'ag2.tier.standard': 'Standard', 'ag2.tier.maxim': 'Maxim',
      'ag2.meter.h': 'Unde ești în blocul Standard curent (cinci schimburi costă un credit) și câte credite de Agent mai oferă casa luna aceasta.',
      'ag2.block': 'Schimbul {n} din {size} pe acest credit', 'ag2.block.fresh': 'Următorul schimb deschide un credit',
      'ag2.house': '{n} credite de Agent din partea casei rămase', 'ag2.house.none': 'Creditele casei s-au folosit: plătesc acum creditele planului', 'ag2.unlimited': 'Schimburi nelimitate',
      'ag2.sug.market': 'Ce ar trebui să facă brandul mai întâi luna aceasta?', 'ag2.sug.audience': 'Cine cumpără cel mai probabil și de ce?',
      'ag2.sug.copy': 'Dă-mi trei unghiuri pentru acest creativ', 'ag2.sug.virality': 'Ar da oamenii mai departe asta? Ce i-ar face?',
      'ag2.sug.script': 'Scrie un script de 15 secunde pentru acest concept', 'ag2.sug.brief': 'Scrie brieful pentru următorul slot din plan',
      'ag2.sug.week': 'Ce postăm săptămâna aceasta?', 'ag2.sug.competitors': 'Ce au lansat concurenții în ultima vreme?',
      'ag2.sug.analysis': 'De ce s-a mișcat rata de engagement?',
      'ag2.card.copy': 'Copiază', 'ag2.card.copy.h': 'Copiază textul; lipește-l în câmpul creativului.', 'ag2.card.open': 'Deschide {view}',
      'ag2.card.error': 'Agentul nu a putut răspunde de data asta. Nu s-a taxat nimic.', 'ag2.view.settings': 'Setări',
      'ag2.act.run': 'Rulează', 'ag2.act.run.h': 'Rulează propunerea prin același ecran și cu aceleași credite ca făcută de mână; estimarea apare înainte, iar un cost se confirmă înainte să înceapă ceva.',
      'ag2.act.est': 'Estimare: {n} credite', 'ag2.act.est.one': 'Estimare: 1 credit', 'ag2.act.free': 'Fără credite', 'ag2.act.est.h': 'Ce va lua acțiunea din creditele tale: prețul normal al ecranului, nimic în plus pentru Agent.',
      'ag2.act.confirm': 'Rulezi „{title}” pentru {n} credite?', 'ag2.act.started': 'A pornit. Urmărește-o în {view}.', 'ag2.act.done': 'Gata. Vezi rezultatul în {view}.',
      'ag2.act.preview': 'Previzualizare gata: {n} pași, nimic executat. Revizuiește și rulează în {view}.', 'ag2.act.result': 'Rezultat',
      'ag2.act.remix_static': 'Imagine nouă (remix)', 'ag2.act.score_variant': 'Evaluează textul', 'ag2.act.team_intent': 'Plan pe 30 de zile', 'ag2.act.plan_preview': 'Previzualizează planul',
      'ag2.err.brand': 'Adaugă mai întâi un brand.', 'ag2.you': 'Tu', 'ag2.agent': 'Agent'
    },
    el: {
      'ag2.nav': 'Πράκτορας', 'ag2.title': 'Πράκτορας',
      'ag2.intro': 'Ρωτήστε το συμβούλιο ειδικών για τη μάρκα, την καμπάνια ή το δημιουργικό που έχετε επιλέξει. Απαντά με κάρτες στις οποίες μπορείτε να δράσετε.',
      'ag2.ctx': 'Εργάζεστε σε', 'ag2.ctx.h': 'Τι βλέπει ο Πράκτορας: την προβολή στην οποία βρίσκεστε, τη μάρκα και το αντικείμενο που επιλέξατε. Αφαιρέστε ένα τσιπ για να μείνει έξω από τη συζήτηση.',
      'ag2.ctx.view': 'Προβολή', 'ag2.ctx.brand': 'Μάρκα', 'ag2.ctx.sel': 'Επιλεγμένο', 'ag2.ctx.none': 'Τίποτα επιλεγμένο', 'ag2.ctx.noBrand': 'Καμία μάρκα ακόμη',
      'ag2.ctx.remove': 'Παράλειψη: {what}', 'ag2.ctx.restore': 'Συμπερίληψη του πλαισίου ξανά',
      'ag2.sel.creative': 'Δημιουργικό', 'ag2.sel.slot': 'Θέση πλάνου', 'ag2.sel.post': 'Ανάρτηση', 'ag2.sel.flow': 'Ροή',
      'ag2.empty': 'Καμία συζήτηση ακόμη.', 'ag2.soon': 'Επιλέξτε μια πρόταση παρακάτω ή γράψτε τη δική σας ερώτηση.',
      'ag2.ask': 'Το μήνυμά σας', 'ag2.ask.h': 'Γράψτε σε όποια γλώσσα θέλετε. Πληκτρολογήστε / για να επιλέξετε μια δεξιότητα (έρευνα αγοράς, ανταγωνιστές, κοινό, διαφημιστικό κείμενο, ανάλυση) ή @ για να δείξετε ένα προϊόν ή το επιλεγμένο δημιουργικό. Το Enter στέλνει, το Shift+Enter προσθέτει γραμμή. Οι απαντήσεις Standard κοστίζουν 1 μονάδα ανά 5 ανταλλαγές· το πλάνο σας προσφέρει μερικές από το σπίτι κάθε μήνα.',
      'ag2.ask.ph': 'Ρωτήστε οτιδήποτε για αυτή τη μάρκα…', 'ag2.send': 'Αποστολή', 'ag2.sending': 'Σκέφτεται…',
      'ag2.chats': 'Συζήτηση', 'ag2.chats.h': 'Οι συζητήσεις της μάρκας με τον Πράκτορα. Καθεμία κρατά το δικό της νήμα· οι παλαιότερες ανταλλαγές συνοψίζονται ώστε ο Πράκτορας να θυμάται το ουσιώδες.',
      'ag2.chats.new': 'Νέα', 'ag2.chats.new.h': 'Ξεκινά μια νέα συζήτηση· η τρέχουσα μένει στη λίστα.', 'ag2.chats.current': 'Νέα συζήτηση',
      'ag2.chats.del': 'Διαγραφή', 'ag2.chats.del.h': 'Διαγράφει αυτή τη συζήτηση για όλους στον λογαριασμό. Οι μονάδες που χρησιμοποίησε δεν επιστρέφονται.',
      'ag2.chats.confirm': 'Να διαγραφεί αυτή η συζήτηση;', 'ag2.chats.deleted': 'Η συζήτηση διαγράφηκε',
      'ag2.skill': 'Δεξιότητα', 'ag2.skill.h': 'Οι ειδικοί που απαντούν. Χωρίς δεξιότητα, ο Πράκτορας επιλέγει μία από το μήνυμά σας.',
      'ag2.skill.any': 'Αφήστε τον Πράκτορα να επιλέξει', 'ag2.skill.clear': 'Αφαίρεση της δεξιότητας',
      'ag2.skill.market': 'Έρευνα αγοράς', 'ag2.skill.competitors': 'Ανάλυση ανταγωνιστών', 'ag2.skill.audience': 'Κοινό',
      'ag2.skill.copy': 'Διαφημιστικό κείμενο', 'ag2.skill.analysis': 'Ανάλυση Instagram & TikTok', 'ag2.skill.virality': 'Ανάλυση διάδοσης',
      'ag2.skill.variator': 'Παραλλαγές εικόνας', 'ag2.skill.recreate': 'Αναδημιουργία διαφήμισης', 'ag2.skill.brief': 'Δημιουργικό brief',
      'ag2.mention': 'Αναφορά', 'ag2.mention.h': 'Δείχνει στον Πράκτορα ένα προϊόν από τη μνήμη της μάρκας ή το επιλεγμένο αντικείμενο. Έως πέντε.',
      'ag2.mention.sel': 'Η επιλογή', 'ag2.mention.none': 'Τίποτα προς αναφορά ακόμη: προσθέστε προϊόντα στη μνήμη της μάρκας ή επιλέξτε ένα δημιουργικό.',
      'ag2.tier': 'Ποιότητα', 'ag2.tier.h': 'Standard: 5 ανταλλαγές ανά μονάδα, το καθημερινό συμβούλιο. Maxim: 1 μονάδα ανά ανταλλαγή, ισχυρότερο μοντέλο με μεγαλύτερες απαντήσεις για τις αποφάσεις που μετρούν.',
      'ag2.tier.standard': 'Standard', 'ag2.tier.maxim': 'Maxim',
      'ag2.meter.h': 'Πού βρίσκεστε στο τρέχον μπλοκ Standard (πέντε ανταλλαγές κοστίζουν μία μονάδα) και πόσες μονάδες Πράκτορα προσφέρει ακόμη το σπίτι αυτόν τον μήνα.',
      'ag2.block': 'Ανταλλαγή {n} από {size} σε αυτή τη μονάδα', 'ag2.block.fresh': 'Η επόμενη ανταλλαγή ανοίγει μια μονάδα',
      'ag2.house': '{n} μονάδες Πράκτορα από το σπίτι απομένουν', 'ag2.house.none': 'Οι μονάδες του σπιτιού εξαντλήθηκαν: τώρα πληρώνουν οι μονάδες του πλάνου', 'ag2.unlimited': 'Απεριόριστες ανταλλαγές',
      'ag2.sug.market': 'Τι πρέπει να κάνει πρώτα αυτή η μάρκα αυτόν τον μήνα;', 'ag2.sug.audience': 'Ποιος είναι πιθανότερο να αγοράσει, και γιατί;',
      'ag2.sug.copy': 'Δώστε μου τρεις οπτικές για αυτό το δημιουργικό', 'ag2.sug.virality': 'Θα το μοιράζονταν οι άνθρωποι; Τι θα τους έκανε;',
      'ag2.sug.script': 'Γράψτε ένα σενάριο 15 δευτερολέπτων για αυτή την ιδέα', 'ag2.sug.brief': 'Γράψτε το brief για την επόμενη θέση του πλάνου',
      'ag2.sug.week': 'Τι να αναρτήσουμε αυτή την εβδομάδα;', 'ag2.sug.competitors': 'Τι λάνσαραν οι ανταγωνιστές μας πρόσφατα;',
      'ag2.sug.analysis': 'Γιατί μετακινήθηκε το ποσοστό αλληλεπίδρασης;',
      'ag2.card.copy': 'Αντιγραφή', 'ag2.card.copy.h': 'Αντιγράφει το κείμενο· επικολλήστε το στο πεδίο του δημιουργικού.', 'ag2.card.open': 'Άνοιγμα: {view}',
      'ag2.card.error': 'Ο Πράκτορας δεν μπόρεσε να απαντήσει αυτή τη φορά. Δεν χρεώθηκε τίποτα.', 'ag2.view.settings': 'Ρυθμίσεις',
      'ag2.act.run': 'Εκτέλεση', 'ag2.act.run.h': 'Εκτελεί την πρόταση μέσα από την ίδια προβολή και με τις ίδιες μονάδες όπως αν το κάνατε μόνοι σας· η εκτίμηση εμφανίζεται πρώτα και ένα κόστος επιβεβαιώνεται πριν ξεκινήσει κάτι.',
      'ag2.act.est': 'Εκτίμηση: {n} μονάδες', 'ag2.act.est.one': 'Εκτίμηση: 1 μονάδα', 'ag2.act.free': 'Χωρίς μονάδες', 'ag2.act.est.h': 'Τι θα πάρει η ενέργεια από τις μονάδες σας: η κανονική τιμή της προβολής, τίποτα επιπλέον για τον Πράκτορα.',
      'ag2.act.confirm': 'Εκτέλεση του «{title}» για {n} μονάδες;', 'ag2.act.started': 'Ξεκίνησε. Παρακολουθήστε το στο {view}.', 'ag2.act.done': 'Έγινε. Δείτε το αποτέλεσμα στο {view}.',
      'ag2.act.preview': 'Η προεπισκόπηση είναι έτοιμη: {n} βήματα, τίποτα δεν εκτελέστηκε. Ελέγξτε και εκτελέστε το στο {view}.', 'ag2.act.result': 'Αποτέλεσμα',
      'ag2.act.remix_static': 'Νέα εικόνα (remix)', 'ag2.act.score_variant': 'Βαθμολόγηση κειμένου', 'ag2.act.team_intent': 'Πλάνο 30 ημερών', 'ag2.act.plan_preview': 'Προεπισκόπηση πλάνου',
      'ag2.err.brand': 'Προσθέστε πρώτα μια μάρκα.', 'ag2.you': 'Εσείς', 'ag2.agent': 'Πράκτορας'
    },
    fr: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Interrogez le conseil de spécialistes sur la marque, la campagne ou la création sélectionnée. Il répond par des cartes sur lesquelles vous pouvez agir.',
      'ag2.ctx': 'En cours', 'ag2.ctx.h': 'Ce que voit l’Agent : la vue où vous êtes, la marque et l’objet sélectionné. Retirez une puce pour la laisser hors de la conversation.',
      'ag2.ctx.view': 'Vue', 'ag2.ctx.brand': 'Marque', 'ag2.ctx.sel': 'Sélection', 'ag2.ctx.none': 'Rien de sélectionné', 'ag2.ctx.noBrand': 'Aucune marque pour l’instant',
      'ag2.ctx.remove': 'Laisser {what} de côté', 'ag2.ctx.restore': 'Réintégrer le contexte',
      'ag2.sel.creative': 'Création', 'ag2.sel.slot': 'Créneau du plan', 'ag2.sel.post': 'Publication', 'ag2.sel.flow': 'Automatisation',
      'ag2.empty': 'Aucune conversation pour l’instant.', 'ag2.soon': 'Choisissez une suggestion ci-dessous ou écrivez votre propre question.',
      'ag2.ask': 'Votre message', 'ag2.ask.h': 'Écrivez dans la langue de votre choix. Tapez / pour choisir une compétence (étude de marché, concurrents, audience, texte publicitaire, analyse) ou @ pour désigner un produit ou la création sélectionnée. Entrée envoie, Maj+Entrée ajoute une ligne. Les réponses Standard coûtent 1 crédit pour 5 échanges ; votre forfait en offre quelques-uns chaque mois.',
      'ag2.ask.ph': 'Posez une question sur cette marque…', 'ag2.send': 'Envoyer', 'ag2.sending': 'Réflexion…',
      'ag2.chats': 'Conversation', 'ag2.chats.h': 'Les conversations de la marque avec l’Agent. Chacune garde son fil ; les échanges plus anciens sont résumés pour que l’Agent retienne l’essentiel.',
      'ag2.chats.new': 'Nouvelle', 'ag2.chats.new.h': 'Démarre une nouvelle conversation ; la conversation en cours reste dans la liste.', 'ag2.chats.current': 'Nouvelle conversation',
      'ag2.chats.del': 'Supprimer', 'ag2.chats.del.h': 'Supprime cette conversation pour tout le compte. Les crédits utilisés ne sont pas rendus.',
      'ag2.chats.confirm': 'Supprimer cette conversation ?', 'ag2.chats.deleted': 'Conversation supprimée',
      'ag2.skill': 'Compétence', 'ag2.skill.h': 'Les spécialistes qui répondent. Sans compétence, l’Agent en choisit une d’après votre message.',
      'ag2.skill.any': 'Laisser l’Agent choisir', 'ag2.skill.clear': 'Retirer la compétence',
      'ag2.skill.market': 'Étude de marché', 'ag2.skill.competitors': 'Analyse des concurrents', 'ag2.skill.audience': 'Audience',
      'ag2.skill.copy': 'Texte publicitaire', 'ag2.skill.analysis': 'Analyse Instagram et TikTok', 'ag2.skill.virality': 'Analyse de viralité',
      'ag2.skill.variator': 'Variateur d’images', 'ag2.skill.recreate': 'Recréer une publicité', 'ag2.skill.brief': 'Brief créatif',
      'ag2.mention': 'Mention', 'ag2.mention.h': 'Désigne à l’Agent un produit de la mémoire de marque ou l’objet sélectionné. Cinq au plus.',
      'ag2.mention.sel': 'La sélection', 'ag2.mention.none': 'Rien à mentionner pour l’instant : ajoutez des produits à la mémoire de marque ou sélectionnez une création.',
      'ag2.tier': 'Qualité', 'ag2.tier.h': 'Standard : 5 échanges par crédit, le conseil de tous les jours. Maxim : 1 crédit par échange, un modèle plus puissant et des réponses plus longues pour les décisions qui comptent.',
      'ag2.tier.standard': 'Standard', 'ag2.tier.maxim': 'Maxim',
      'ag2.meter.h': 'Votre position dans le bloc Standard en cours (cinq échanges coûtent un crédit) et le nombre de crédits Agent que la maison offre encore ce mois-ci.',
      'ag2.block': 'Échange {n} sur {size} pour ce crédit', 'ag2.block.fresh': 'Le prochain échange ouvre un crédit',
      'ag2.house': '{n} crédits Agent offerts par la maison restants', 'ag2.house.none': 'Crédits offerts épuisés : les crédits du forfait paient maintenant', 'ag2.unlimited': 'Échanges illimités',
      'ag2.sug.market': 'Que devrait faire cette marque en premier ce mois-ci ?', 'ag2.sug.audience': 'Qui est le plus susceptible d’acheter, et pourquoi ?',
      'ag2.sug.copy': 'Donnez-moi trois angles pour cette création', 'ag2.sug.virality': 'Les gens partageraient-ils ceci ? Qu’est-ce qui les y pousserait ?',
      'ag2.sug.script': 'Écrivez un script de 15 secondes pour ce concept', 'ag2.sug.brief': 'Écrivez le brief du prochain créneau du plan',
      'ag2.sug.week': 'Que publier cette semaine ?', 'ag2.sug.competitors': 'Qu’ont lancé nos concurrents dernièrement ?',
      'ag2.sug.analysis': 'Pourquoi le taux d’engagement a-t-il bougé ?',
      'ag2.card.copy': 'Copier', 'ag2.card.copy.h': 'Copie le texte ; collez-le dans le champ de la création.', 'ag2.card.open': 'Ouvrir {view}',
      'ag2.card.error': 'L’Agent n’a pas pu répondre cette fois. Rien n’a été facturé.', 'ag2.view.settings': 'Paramètres',
      'ag2.act.run': 'Lancer', 'ag2.act.run.h': 'Lance la proposition par la même vue et avec les mêmes crédits que si vous le faisiez à la main ; l’estimation s’affiche d’abord et un coût est confirmé avant tout démarrage.',
      'ag2.act.est': 'Estimation : {n} crédits', 'ag2.act.est.one': 'Estimation : 1 crédit', 'ag2.act.free': 'Sans crédits', 'ag2.act.est.h': 'Ce que l’action prendra sur vos crédits : le prix normal de la vue, rien de plus pour l’Agent.',
      'ag2.act.confirm': 'Lancer « {title} » pour {n} crédits ?', 'ag2.act.started': 'Lancé. Suivez-le dans {view}.', 'ag2.act.done': 'Terminé. Voyez le résultat dans {view}.',
      'ag2.act.preview': 'Aperçu prêt : {n} étapes, rien d’exécuté. Vérifiez et lancez-le dans {view}.', 'ag2.act.result': 'Résultat',
      'ag2.act.remix_static': 'Nouvelle image (remix)', 'ag2.act.score_variant': 'Noter le texte', 'ag2.act.team_intent': 'Plan sur 30 jours', 'ag2.act.plan_preview': 'Aperçu du plan',
      'ag2.err.brand': 'Ajoutez d’abord une marque.', 'ag2.you': 'Vous', 'ag2.agent': 'Agent'
    },
    de: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Fragen Sie den Expertenrat zur Marke, zur Kampagne oder zum ausgewählten Motiv. Er antwortet mit Karten, auf die Sie reagieren können.',
      'ag2.ctx': 'Gerade dran', 'ag2.ctx.h': 'Was der Agent sieht: die Ansicht, in der Sie sind, die Marke und das ausgewählte Objekt. Entfernen Sie einen Chip, um ihn aus dem Gespräch herauszuhalten.',
      'ag2.ctx.view': 'Ansicht', 'ag2.ctx.brand': 'Marke', 'ag2.ctx.sel': 'Ausgewählt', 'ag2.ctx.none': 'Nichts ausgewählt', 'ag2.ctx.noBrand': 'Noch keine Marke',
      'ag2.ctx.remove': '{what} weglassen', 'ag2.ctx.restore': 'Kontext wieder einbeziehen',
      'ag2.sel.creative': 'Motiv', 'ag2.sel.slot': 'Planplatz', 'ag2.sel.post': 'Beitrag', 'ag2.sel.flow': 'Ablauf',
      'ag2.empty': 'Noch kein Gespräch.', 'ag2.soon': 'Wählen Sie unten einen Vorschlag oder schreiben Sie Ihre eigene Frage.',
      'ag2.ask': 'Ihre Nachricht', 'ag2.ask.h': 'Schreiben Sie in jeder Sprache. Tippen Sie / für eine Fähigkeit (Marktforschung, Wettbewerber, Zielgruppe, Anzeigentext, Analyse) oder @, um auf ein Produkt oder das ausgewählte Motiv zu zeigen. Enter sendet, Umschalt+Enter fügt eine Zeile ein. Standard-Antworten kosten 1 Credit je 5 Austausche; Ihr Plan bringt jeden Monat einige vom Haus mit.',
      'ag2.ask.ph': 'Fragen Sie alles zu dieser Marke…', 'ag2.send': 'Senden', 'ag2.sending': 'Denkt nach…',
      'ag2.chats': 'Gespräch', 'ag2.chats.h': 'Die Gespräche der Marke mit dem Agenten. Jedes behält seinen Faden; ältere Austausche werden zusammengefasst, damit der Agent das Wesentliche behält.',
      'ag2.chats.new': 'Neu', 'ag2.chats.new.h': 'Beginnt ein neues Gespräch; das aktuelle bleibt in der Liste.', 'ag2.chats.current': 'Neues Gespräch',
      'ag2.chats.del': 'Löschen', 'ag2.chats.del.h': 'Löscht dieses Gespräch für alle im Konto. Die verbrauchten Credits kommen nicht zurück.',
      'ag2.chats.confirm': 'Dieses Gespräch löschen?', 'ag2.chats.deleted': 'Gespräch gelöscht',
      'ag2.skill': 'Fähigkeit', 'ag2.skill.h': 'Die Fachleute, die antworten. Ohne Fähigkeit wählt der Agent eine aus Ihrer Nachricht.',
      'ag2.skill.any': 'Den Agenten wählen lassen', 'ag2.skill.clear': 'Fähigkeit entfernen',
      'ag2.skill.market': 'Marktforschung', 'ag2.skill.competitors': 'Wettbewerbsanalyse', 'ag2.skill.audience': 'Zielgruppe',
      'ag2.skill.copy': 'Anzeigentext', 'ag2.skill.analysis': 'Instagram- und TikTok-Analyse', 'ag2.skill.virality': 'Viralitätsanalyse',
      'ag2.skill.variator': 'Bildvariator', 'ag2.skill.recreate': 'Anzeige nachbauen', 'ag2.skill.brief': 'Kreativ-Briefing',
      'ag2.mention': 'Erwähnung', 'ag2.mention.h': 'Zeigt dem Agenten ein Produkt aus dem Markengedächtnis oder das ausgewählte Objekt. Höchstens fünf.',
      'ag2.mention.sel': 'Die Auswahl', 'ag2.mention.none': 'Noch nichts zu erwähnen: Fügen Sie Produkte zum Markengedächtnis hinzu oder wählen Sie ein Motiv aus.',
      'ag2.tier': 'Qualität', 'ag2.tier.h': 'Standard: 5 Austausche je Credit, der Rat für den Alltag. Maxim: 1 Credit je Austausch, ein stärkeres Modell mit längeren Antworten für die Entscheidungen, die zählen.',
      'ag2.tier.standard': 'Standard', 'ag2.tier.maxim': 'Maxim',
      'ag2.meter.h': 'Wo Sie im aktuellen Standard-Block stehen (fünf Austausche kosten einen Credit) und wie viele Agent-Credits das Haus diesen Monat noch bietet.',
      'ag2.block': 'Austausch {n} von {size} auf diesem Credit', 'ag2.block.fresh': 'Der nächste Austausch öffnet einen Credit',
      'ag2.house': '{n} Agent-Credits vom Haus übrig', 'ag2.house.none': 'Haus-Credits aufgebraucht: jetzt zahlen die Credits Ihres Plans', 'ag2.unlimited': 'Unbegrenzte Austausche',
      'ag2.sug.market': 'Was sollte diese Marke diesen Monat zuerst tun?', 'ag2.sug.audience': 'Wer kauft am ehesten, und warum?',
      'ag2.sug.copy': 'Geben Sie mir drei Blickwinkel für dieses Motiv', 'ag2.sug.virality': 'Würden Leute das teilen? Was würde sie dazu bringen?',
      'ag2.sug.script': 'Schreiben Sie ein 15-Sekunden-Skript für dieses Konzept', 'ag2.sug.brief': 'Schreiben Sie das Briefing für den nächsten Planplatz',
      'ag2.sug.week': 'Was posten wir diese Woche?', 'ag2.sug.competitors': 'Was haben unsere Wettbewerber zuletzt gestartet?',
      'ag2.sug.analysis': 'Warum hat sich die Interaktionsrate bewegt?',
      'ag2.card.copy': 'Kopieren', 'ag2.card.copy.h': 'Kopiert den Text; fügen Sie ihn im Feld des Motivs ein.', 'ag2.card.open': '{view} öffnen',
      'ag2.card.error': 'Der Agent konnte diesmal nicht antworten. Es wurde nichts berechnet.', 'ag2.view.settings': 'Einstellungen',
      'ag2.act.run': 'Ausführen', 'ag2.act.run.h': 'Führt den Vorschlag über dieselbe Ansicht und mit denselben Credits aus wie von Hand; die Schätzung steht vorher da, und Kosten werden bestätigt, bevor etwas startet.',
      'ag2.act.est': 'Schätzung: {n} Credits', 'ag2.act.est.one': 'Schätzung: 1 Credit', 'ag2.act.free': 'Keine Credits', 'ag2.act.est.h': 'Was die Aktion von Ihren Credits nimmt: der normale Preis der Ansicht, nichts extra für den Agenten.',
      'ag2.act.confirm': '„{title}“ für {n} Credits ausführen?', 'ag2.act.started': 'Gestartet. Verfolgen Sie es in {view}.', 'ag2.act.done': 'Fertig. Das Ergebnis sehen Sie in {view}.',
      'ag2.act.preview': 'Vorschau fertig: {n} Schritte, nichts ausgeführt. Prüfen und ausführen in {view}.', 'ag2.act.result': 'Ergebnis',
      'ag2.act.remix_static': 'Neues Bild (Remix)', 'ag2.act.score_variant': 'Text bewerten', 'ag2.act.team_intent': '30-Tage-Plan', 'ag2.act.plan_preview': 'Plan-Vorschau',
      'ag2.err.brand': 'Fügen Sie zuerst eine Marke hinzu.', 'ag2.you': 'Sie', 'ag2.agent': 'Agent'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });
  function T(k, vars) { return AP.t(k, vars); }
  function h(tag, props, kids) {
    var e = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      var v = props[k];
      if (v == null || v === false) return;
      if (k === 'text') e.textContent = v;
      else if (k === 'cls') e.className = v;
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else if (k === 'value') e.value = v;
      else e.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) { if (c != null && c !== false) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function hint(key, label) { return (typeof AP.hint === 'function') ? AP.hint(key, label) : null; }
  function lbl(key, input, label) {
    var text = label || T(key);
    var lab = h('label', { cls: 'ag2-lbl', text: text, 'for': input && input.id });
    var q = hint(key + '.h', text);
    var ex = (typeof AP.examples === 'function') ? AP.examples(key, input) : null;
    return h('div', { cls: 'ag2-field' }, [q ? h('div', { cls: 'kh' }, [lab, q]) : lab, input, ex]);
  }
  function clear(el) { while (el && el.firstChild) el.removeChild(el.firstChild); }
  function enc(s) { return encodeURIComponent(String(s)); }
  (function css() {
    if (document.getElementById('ag2-css')) return;
    var ln = document.createElement('link');
    ln.id = 'ag2-css'; ln.rel = 'stylesheet'; ln.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/ext/49-agent.css') : '/static/ext/49-agent.css';
    document.head.appendChild(ln);
  })();

  // ---- state ----------------------------------------------------------------------------
  var S = { host: null, api: null, ctx: { view: null, brand: null, selection: { kind: null, id: null } }, off: {},
            els: {}, usage: null, chats: [], chat: null, turns: [], tier: 'standard', skill: null, mentions: [],
            busy: false, products: null, sugs: [], menu: null, loadedFor: null };

  function viewLabel(view) {
    if (!view) return '';
    var a = document.querySelector('.nav a[data-view="' + String(view).replace(/[^a-z0-9-]/g, '') + '"] span');
    return (a && a.textContent) || T('nav.' + view);
  }
  function brandLabel(slug) {
    if (!slug) return T('ag2.ctx.noBrand');
    var b = document.getElementById('topBrandName');
    return (b && b.textContent && b.textContent !== '—') ? b.textContent : slug;
  }
  function selLabel(sel) {
    if (!sel || !sel.kind) return T('ag2.ctx.none');
    var kind = /^[a-z]+$/.test(sel.kind) ? T('ag2.sel.' + sel.kind) : sel.kind;
    return kind + (sel.id ? ' · ' + String(sel.id).slice(0, 12) : '');
  }
  function refreshCtx() {
    if (S.api) S.ctx = S.api.context();
    var row = S.els.chips; if (!row) return;
    clear(row);
    [['view', T('ag2.ctx.view'), viewLabel(S.ctx.view), !!S.ctx.view],
     ['brand', T('ag2.ctx.brand'), brandLabel(S.ctx.brand), !!S.ctx.brand],
     ['sel', T('ag2.ctx.sel'), selLabel(S.ctx.selection), !!(S.ctx.selection && S.ctx.selection.kind)]
    ].forEach(function (c) {
      var key = c[0], off = !!S.off[key];
      var chip = h('span', { cls: 'ag2-chip' + (c[3] ? '' : ' empty') + (off ? ' off' : ''), 'data-ctx': key }, [
        h('b', { text: c[1] }), h('span', { text: c[2] })]);
      if (c[3]) {
        chip.appendChild(h('button', { type: 'button', cls: 'ag2-x', 'aria-label': off ? T('ag2.ctx.restore') : T('ag2.ctx.remove', { what: c[1] }),
          'aria-pressed': off ? 'true' : 'false', text: off ? '+' : '×',
          onclick: function () { S.off[key] = !S.off[key]; refreshCtx(); } }));
      }
      row.appendChild(chip);
    });
    if (S.ctx.brand !== S.loadedFor) loadBrand();
    else if (S.turns.length === 0) loadSuggestions();
  }

  // ---- data -----------------------------------------------------------------------------
  function loadBrand() {
    var brand = S.ctx.brand;
    S.loadedFor = brand; S.chats = []; S.chat = null; S.turns = []; S.products = null; S.sugs = []; S.skill = null; S.mentions = [];
    drawThread(); drawChats(); setComposer();
    if (!brand) return;
    AP.api('/agent/usage').then(function (u) { if (S.loadedFor !== brand) return; S.usage = u; drawMeter(); drawTier(); setComposer(); })
      .catch(function (e) { S.usage = null; drawMeter(); AP.toast(AP.errMsg(e), true); });
    AP.api('/agent/chats?brand=' + enc(brand)).then(function (r) { if (S.loadedFor !== brand) return; S.chats = (r && r.chats) || []; drawChats(); })
      .catch(function () { S.chats = []; drawChats(); });
    AP.api('/memory/' + enc(brand)).then(function (m) { if (S.loadedFor !== brand) return; S.products = ((m && m.product_refs) || []).map(function (p) { return p && p.name; }).filter(Boolean); })
      .catch(function () { S.products = []; });
    loadSuggestions();
  }
  function loadSuggestions() {
    var brand = S.ctx.brand, view = S.ctx.view;
    if (!brand || !view) { S.sugs = []; drawSugs(); return; }
    AP.api('/agent/suggestions?brand=' + enc(brand) + '&view=' + enc(view)).then(function (r) {
      if (S.loadedFor !== brand) return;
      S.sugs = (r && r.suggestions) || []; drawSugs();
    }).catch(function () { S.sugs = []; drawSugs(); });
  }
  function openChat(id) {
    var brand = S.ctx.brand;
    if (!id) { S.chat = null; S.turns = []; drawThread(); drawChats(); return; }
    AP.api('/agent/chats/' + enc(id)).then(function (c) {
      if (S.loadedFor !== brand) return;
      S.chat = c; S.turns = (c && c.turns) || []; drawThread(); drawChats();
    }).catch(function (e) { AP.toast(AP.errMsg(e), true); });
  }
  function deleteChat() {
    if (!S.chat) return;
    var id = S.chat.id;
    AP.confirm(T('ag2.chats.confirm'), T('ag2.chats.del'), true).then(function (ok) {
      if (!ok) return;
      return AP.api('/agent/chats/' + enc(id), { method: 'DELETE' }).then(function () {
        S.chats = S.chats.filter(function (c) { return c.id !== id; });
        S.chat = null; S.turns = []; drawThread(); drawChats(); AP.toast(T('ag2.chats.deleted'));
      });
    }).catch(function (e) { AP.toast(AP.errMsg(e), true); });
  }
  function send() {
    var ta = S.els.ask; if (!ta || S.busy) return;
    var text = (ta.value || '').trim();
    if (!text || !S.ctx.brand) return;
    var brand = S.ctx.brand, sel = S.ctx.selection || {};
    var ctx = { view: S.off.view ? 'dashboard' : (S.ctx.view || 'dashboard'), brand: brand,
                selection_kind: (!S.off.sel && sel.kind) ? sel.kind : null, selection_id: (!S.off.sel && sel.kind && sel.id) ? String(sel.id) : null,
                mentions: S.mentions.slice(0, 5) };
    var body = { brand: brand, message: text, tier: S.tier, skill: S.skill, chat_id: S.chat ? S.chat.id : null, context: ctx };
    S.busy = true; ta.value = ''; S.mentions = [];
    S.turns.push({ role: 'user', text: text, at: Date.now() / 1000 });
    drawThread(); setComposer();
    AP.api('/agent/messages', { method: 'POST', body: body }).then(function (rep) {
      if (S.loadedFor !== brand) return;
      var card = (rep && rep.cards && rep.cards.length) ? rep.cards : [rep && rep.card];
      S.turns.push({ role: 'agent', cards: card, tier: rep && rep.usage && rep.usage.tier, skill: rep && rep.skill, at: Date.now() / 1000 });
      if (rep && rep.usage && rep.usage.agent && S.usage) { S.usage.agent = rep.usage.agent; drawMeter(); }
      if (rep && rep.chat_id && (!S.chat || S.chat.id !== rep.chat_id)) {
        S.chat = { id: rep.chat_id, title: text.slice(0, 80) };
        S.chats.unshift({ id: rep.chat_id, title: text.slice(0, 80), turnCount: 2 });
      } else if (S.chat) { S.chats.forEach(function (c) { if (c.id === S.chat.id) c.turnCount = S.turns.length; }); }
      drawChats();
    }).catch(function (e) {
      S.turns.push({ role: 'agent', cards: [{ type: 'error', code: (e && e.code) || 'agent_no_answer', fix_view: null, message: AP.errMsg(e) }], at: Date.now() / 1000 });
    }).then(function () { S.busy = false; drawThread(); setComposer(); if (S.els.ask) S.els.ask.focus(); });
  }

  // ---- drawing --------------------------------------------------------------------------
  function drawChats() {
    var sel = S.els.chats, del = S.els.del; if (!sel) return;
    clear(sel);
    sel.appendChild(h('option', { value: '', text: T('ag2.chats.current') }));
    S.chats.forEach(function (c) { sel.appendChild(h('option', { value: c.id, text: (c.title || c.id).slice(0, 60) })); });
    sel.value = S.chat ? S.chat.id : '';
    if (del) del.disabled = !S.chat;
  }
  function drawMeter() {
    var m = S.els.meter; if (!m) return;
    clear(m);
    var a = S.usage && S.usage.agent;
    if (!a) { m.removeAttribute('data-in-block'); return; }
    var unlimited = a.house_allowance < 0;
    m.dataset.inBlock = String(a.in_block || 0); m.dataset.blockSize = String(a.block_size || 5); m.dataset.house = String(a.house_remaining);
    if (unlimited) { m.appendChild(h('span', { text: T('ag2.unlimited') })); return; }
    var inb = a.in_block || 0, size = a.block_size || 5;
    var next = inb >= size || inb === 0;
    m.appendChild(h('span', { cls: 'ag2-block', text: next ? T('ag2.block.fresh') : T('ag2.block', { n: inb, size: size }) }));
    m.appendChild(h('span', { cls: 'ag2-house' + (a.house_remaining > 0 ? '' : ' empty'),
      text: a.house_remaining > 0 ? T('ag2.house', { n: a.house_remaining }) : T('ag2.house.none') }));
  }
  function drawTier() {
    var box = S.els.tierBox; if (!box) return;
    clear(box);
    var tiers = (S.usage && S.usage.tiers) || ['standard'];
    if (tiers.indexOf('maxim') < 0) { S.tier = 'standard'; return; }
    var g = h('div', { cls: 'ag2-tier', id: 'ag2Tier', role: 'group', 'aria-label': T('ag2.tier') });
    tiers.forEach(function (t) {
      g.appendChild(h('button', { type: 'button', cls: 'chip' + (S.tier === t ? ' on' : ''), 'data-tier': t, 'aria-pressed': S.tier === t ? 'true' : 'false',
        text: T('ag2.tier.' + t), onclick: function () { S.tier = t; drawTier(); } }));
    });
    box.appendChild(h('div', { cls: 'kh ag2-tierhead' }, [h('span', { cls: 'ag2-lbl', text: T('ag2.tier') }), hint('ag2.tier.h', T('ag2.tier'))]));
    box.appendChild(g);
  }
  function drawSugs() {
    var box = S.els.sugs; if (!box) return;
    clear(box);
    if (S.turns.length || !S.sugs.length) return;
    S.sugs.forEach(function (s) {
      box.appendChild(h('button', { type: 'button', cls: 'ag2-sug', 'data-skill': s.skill, text: T(s.key),
        onclick: function () { S.skill = s.skill; if (S.els.ask) { S.els.ask.value = T(s.key); S.els.ask.focus(); } drawSkill(); } }));
    });
  }
  function drawSkill() {
    var box = S.els.skill; if (!box) return;
    clear(box);
    if (!S.skill && !S.mentions.length) return;
    if (S.skill) {
      box.appendChild(h('span', { cls: 'ag2-chip on' }, [h('b', { text: T('ag2.skill') }), h('span', { text: T('ag2.skill.' + S.skill) }),
        h('button', { type: 'button', cls: 'ag2-x', 'aria-label': T('ag2.skill.clear'), text: '×', onclick: function () { S.skill = null; drawSkill(); } })]));
    }
    S.mentions.forEach(function (m) {
      box.appendChild(h('span', { cls: 'ag2-chip' }, [h('b', { text: '@' }), h('span', { text: m }),
        h('button', { type: 'button', cls: 'ag2-x', 'aria-label': T('common.remove'), text: '×',
          onclick: function () { S.mentions = S.mentions.filter(function (x) { return x !== m; }); drawSkill(); } })]));
    });
  }
  function cardEl(card, tier) {
    var type = (card && card.type) || 'text';
    var el = h('div', { cls: 'ag2-card ' + type });
    if (type === 'text') el.appendChild(h('p', { text: card.text || '' }));
    else if (type === 'list') {
      el.appendChild(h('h4', { text: card.title || '' }));
      el.appendChild(h('ul', {}, (card.items || []).map(function (i) { return h('li', { text: String(i) }); })));
    } else if (type === 'draft') {
      el.appendChild(h('div', { cls: 'ag2-draft-head' }, [h('h4', { text: card.title || '' }), h('span', { cls: 'mono', text: String(card.copy_key || '') })]));
      el.appendChild(h('div', { cls: 'ag2-draft-body', text: card.body || '' }));
      var copy = h('button', { type: 'button', cls: 'btn sm ghost ag2-copy', text: T('ag2.card.copy'), onclick: function () {
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(card.body || '').then(function () { AP.toast(T('common.copied')); }, function () { AP.toast(T('err.clipboard'), true); });
      } });
      el.appendChild(h('div', { cls: 'ag2-row' }, [copy, hint('ag2.card.copy.h', T('ag2.card.copy'))]));
    } else if (type === 'action') {
      var act = String(card.action || ''), est = Number(card.estimate_credits || 0) || 0;
      var actName = T('ag2.act.' + act) !== 'ag2.act.' + act ? T('ag2.act.' + act) : act;
      el.appendChild(h('div', { cls: 'ag2-draft-head' }, [h('h4', { text: card.title || '' }), h('span', { cls: 'mono', text: actName })]));
      var arg = card.args && (card.args.prompt || card.args.headline || card.args.objective);
      if (arg) el.appendChild(h('p', { cls: 'ag2-act-arg', text: String(arg) }));
      var estEl = h('span', { cls: 'ag2-est mono', 'data-credits': String(est), text: est ? (est === 1 ? T('ag2.act.est.one') : T('ag2.act.est', { n: est })) : T('ag2.act.free') });
      var run = h('button', { type: 'button', cls: 'btn sm ag2-run', text: T('ag2.act.run') });
      run.onclick = function () { runAction(card, run); };
      el.appendChild(h('div', { cls: 'ag2-row' }, [estEl, hint('ag2.act.est.h', T('ag2.act.est', { n: est })), run, hint('ag2.act.run.h', T('ag2.act.run'))]));
    } else if (type === 'result') {
      var ov = card.open_view && /^[a-z][a-z0-9-]{0,39}$/.test(card.open_view) ? card.open_view : null;
      var vname = ov ? (viewLabel(ov) || ov) : '';
      var key = card.status === 'preview' ? 'ag2.act.preview' : (card.status === 'done' ? 'ag2.act.done' : 'ag2.act.started');
      el.appendChild(h('h4', { text: T('ag2.act.result') }));
      el.appendChild(h('p', { text: T(key, { view: vname, n: Number(card.steps || 0) }) }));
      if (ov) el.appendChild(h('button', { type: 'button', cls: 'btn sm ghost', text: T('ag2.card.open', { view: vname }),
        onclick: function () { location.hash = hashFor(ov); if (S.api && !panelWide()) S.api.close(); } }));
    } else if (type === 'error') {
      var code = String(card.code || 'agent_no_answer');
      var msg = card.message || (code === 'agent_no_answer' ? T('ag2.card.error') : (T('err.code.' + code) !== 'err.code.' + code ? T('err.code.' + code) : T('ag2.card.error')));
      el.appendChild(h('p', { text: msg }));
      var fv = card.fix_view && /^[a-z][a-z0-9-]{0,39}$/.test(card.fix_view) ? card.fix_view : null;
      if (fv) {
        var name = viewLabel(fv) || (fv === 'settings' ? T('ag2.view.settings') : fv);
        el.appendChild(h('button', { type: 'button', cls: 'btn sm ghost', text: T('ag2.card.open', { view: name }),
          onclick: function () { location.hash = '#' + fv; if (S.api && !panelWide()) S.api.close(); } }));
      }
    }
    return el;
  }
  function panelWide() { try { return window.innerWidth >= 1280; } catch (_) { return true; } }
  function hashFor(view) {
    var core = false;
    try { core = typeof CORE_VIEWS !== 'undefined' && CORE_VIEWS.indexOf(view) >= 0; } catch (_) { core = false; }
    return '#' + (core ? view : 'ext-' + view);
  }
  function runAction(card, btn) {
    if (S.busy || !S.ctx.brand) return;
    var est = Number(card.estimate_credits || 0) || 0;
    var go = est > 0 ? AP.confirm(T('ag2.act.confirm', { title: card.title || '', n: est }), T('ag2.act.run'), false) : Promise.resolve(true);
    go.then(function (ok) {
      if (!ok) return;
      btn.disabled = true;
      return AP.api('/agent/actions', { method: 'POST', body: { brand: S.ctx.brand, action: card.action, args: card.args || {}, chat_id: S.chat ? S.chat.id : null } })
        .then(function (res) {
          res = res || {};
          var steps = (res.result && res.result.steps && res.result.steps.length) || 0;
          S.turns.push({ role: 'agent', tier: 'standard', cards: [{ type: 'result', status: res.status || 'started', open_view: res.open_view || '', steps: steps }] });
          drawThread();
        })
        .catch(function (e) { btn.disabled = false; AP.toast(AP.errMsg(e), true); });
    });
  }
  function drawThread() {
    var box = S.els.thread; if (!box) return;
    clear(box);
    if (!S.turns.length) {
      box.appendChild(h('div', { cls: 'ag2-empty' }, [h('p', { text: T('ag2.empty') }), h('p', { cls: 'ag2-soon', text: T('ag2.soon') })]));
      drawSugs();
      return;
    }
    S.turns.forEach(function (t) {
      if (t.role === 'user') {
        box.appendChild(h('div', { cls: 'ag2-msg user' }, [h('span', { cls: 'ag2-who', text: T('ag2.you') }), h('p', { text: t.text || '' })]));
      } else {
        var cards = t.cards || (t.card ? [t.card] : []);
        var m = h('div', { cls: 'ag2-msg agent', 'data-tier': t.tier || 'standard' }, [h('span', { cls: 'ag2-who', text: T('ag2.agent') + (t.skill && STR.en['ag2.skill.' + t.skill] ? ' · ' + T('ag2.skill.' + t.skill) : '') })]);
        cards.forEach(function (c) { m.appendChild(cardEl(c, t.tier)); });
        box.appendChild(m);
      }
    });
    if (S.busy) box.appendChild(h('div', { cls: 'ag2-msg agent busy', 'aria-live': 'polite' }, [h('span', { cls: 'ag2-who', text: T('ag2.agent') }), h('p', { cls: 'ag2-thinking', text: T('ag2.sending') })]));
    drawSugs();
    box.scrollTop = box.scrollHeight;
  }
  function setComposer() {
    var ta = S.els.ask, send = S.els.send; if (!ta) return;
    var ready = !!(S.ctx.brand && S.usage) && !S.busy;
    ta.disabled = !ready; send.disabled = !ready;
    send.textContent = S.busy ? T('ag2.sending') : T('ag2.send');
  }

  // ---- the / and @ menus ---------------------------------------------------------------
  function closeMenu() { if (S.menu) { S.menu.remove(); S.menu = null; } }
  function openMenu(kind) {
    closeMenu();
    var items = [];
    if (kind === 'skill') {
      items.push({ label: T('ag2.skill.any'), pick: function () { S.skill = null; } });
      ((S.usage && S.usage.skills) || []).forEach(function (id) {
        if (STR.en['ag2.skill.' + id]) items.push({ label: T('ag2.skill.' + id), pick: function () { S.skill = id; } });
      });
    } else {
      var sel = S.ctx.selection || {};
      if (sel.kind && sel.id) items.push({ label: T('ag2.mention.sel') + ': ' + selLabel(sel), pick: function () { addMention(sel.kind + ':' + sel.id); } });
      (S.products || []).slice(0, 12).forEach(function (p) { items.push({ label: p, pick: function () { addMention('product:' + p); } }); });
    }
    // data-popup: the shell leaves Esc to this menu instead of closing the panel
    var menu = h('div', { cls: 'ag2-menu', role: 'listbox', 'data-popup': 'menu', 'aria-label': T(kind === 'skill' ? 'ag2.skill' : 'ag2.mention'),
      onkeydown: function (ev) { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); stripTrigger(); closeMenu(); if (S.els.ask) S.els.ask.focus(); } } });
    menu.appendChild(h('div', { cls: 'kh ag2-menuhead' }, [h('span', { cls: 'ag2-lbl', text: T(kind === 'skill' ? 'ag2.skill' : 'ag2.mention') }),
      hint(kind === 'skill' ? 'ag2.skill.h' : 'ag2.mention.h', T(kind === 'skill' ? 'ag2.skill' : 'ag2.mention'))]));
    if (!items.length) menu.appendChild(h('p', { cls: 'ag2-menu-empty', text: T('ag2.mention.none') }));
    items.forEach(function (it) {
      menu.appendChild(h('button', { type: 'button', cls: 'ag2-menu-item', role: 'option', text: it.label, onclick: function () {
        it.pick(); stripTrigger(); closeMenu(); drawSkill(); if (S.els.ask) S.els.ask.focus();
      } }));
    });
    S.els.composer.insertBefore(menu, S.els.composer.firstChild);
    S.menu = menu;
    var first = menu.querySelector('.ag2-menu-item'); if (first) first.focus();
  }
  function stripTrigger() {
    var ta = S.els.ask; if (!ta) return;
    ta.value = ta.value.replace(/[/@]$/, '');
  }
  function addMention(m) {
    m = String(m).slice(0, 80);
    if (S.mentions.indexOf(m) < 0 && S.mentions.length < 5) S.mentions.push(m);
  }
  function onKey(ev) {
    if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); closeMenu(); send(); return; }
    if (ev.key === 'Escape' && S.menu) { ev.preventDefault(); ev.stopPropagation(); stripTrigger(); closeMenu(); return; }
    if ((ev.key === '/' || ev.key === '@') && !ev.ctrlKey && !ev.metaKey) {
      var ta = S.els.ask, v = ta.value, pos = ta.selectionStart;
      if (pos === v.length && (!v || /\s$/.test(v))) { setTimeout(function () { openMenu(ev.key === '/' ? 'skill' : 'mention'); }, 0); }
    }
  }

  function draw() {
    var host = S.host; if (!host) return;
    clear(host); closeMenu();
    var head = h('div', { cls: 'ag2-intro' }, [h('p', { text: T('ag2.intro') })]);
    var ctxHead = h('div', { cls: 'kh ag2-ctxhead' }, [h('span', { cls: 'mono', text: T('ag2.ctx') }), hint('ag2.ctx.h', T('ag2.ctx'))]);
    S.els.chips = h('div', { cls: 'ag2-chips', role: 'group', 'aria-label': T('ag2.ctx') });
    S.els.chats = h('select', { cls: 'inp ag2-chatsel', id: 'ag2Chats', onchange: function () { openChat(S.els.chats.value); } });
    var newBtn = h('button', { type: 'button', cls: 'btn sm ghost', id: 'ag2New', text: T('ag2.chats.new'), title: T('ag2.chats.new.h'), onclick: function () { openChat(null); } });
    S.els.del = h('button', { type: 'button', cls: 'btn sm ghost', id: 'ag2Del', text: T('ag2.chats.del'), title: T('ag2.chats.del.h'), onclick: deleteChat });
    var chatsRow = h('div', { cls: 'ag2-chats' }, [lbl('ag2.chats', S.els.chats), h('div', { cls: 'ag2-row' }, [newBtn, hint('ag2.chats.new.h', T('ag2.chats.new')), S.els.del, hint('ag2.chats.del.h', T('ag2.chats.del'))])]);
    S.els.thread = h('div', { cls: 'ag2-thread', id: 'ag2Thread', 'aria-live': 'polite' });
    S.els.sugs = h('div', { cls: 'ag2-sugs' });
    S.els.tierBox = h('div', { cls: 'ag2-tierbox' });
    S.els.meter = h('div', { cls: 'ag2-meter', id: 'ag2Meter' });
    var meterRow = h('div', { cls: 'ag2-meterrow' }, [S.els.meter, hint('ag2.meter.h', T('ag2.tier'))]);
    S.els.skill = h('div', { cls: 'ag2-skillrow' });
    var ta = h('textarea', { cls: 'inp ag2-ta', id: 'ag2Ask', rows: '2', placeholder: T('ag2.ask.ph'), disabled: true, onkeydown: onKey });
    S.els.ask = ta;
    S.els.send = h('button', { type: 'button', cls: 'btn pri ag2-send', id: 'ag2Send', text: T('ag2.send'), disabled: true, onclick: send });
    S.els.composer = h('div', { cls: 'ag2-composer' }, [S.els.tierBox, S.els.skill, lbl('ag2.ask', ta), h('div', { cls: 'ag2-row ag2-sendrow' }, [meterRow, S.els.send])]);
    host.appendChild(head); host.appendChild(ctxHead); host.appendChild(S.els.chips); host.appendChild(chatsRow);
    host.appendChild(S.els.thread); host.appendChild(S.els.sugs); host.appendChild(S.els.composer);
    var slot = document.getElementById('sidePanelHint');
    if (slot) { clear(slot); var q = hint('top.panel.h', T('ag2.title')); if (q) slot.appendChild(q); }
    S.loadedFor = undefined;      // the brand's data is (re)loaded by refreshCtx
    refreshCtx(); drawThread(); drawChats(); drawMeter(); drawTier(); setComposer();
  }

  function render(host, api) { S.host = host; S.api = api; host.classList.add('ag2'); draw(); }
  AP.registerSidePanel({ id: 'agent', label: 'ag2.nav', icon: 'spark', order: 90, render: render });
  if (AP.on) {
    AP.on('view:changed', function () { refreshCtx(); });
    AP.on('brand:changed', function () { refreshCtx(); });
    AP.on('selection:changed', function () { refreshCtx(); });
    AP.on('locale:changed', function () { if (S.host) draw(); });
  }
})(window.AdPilot);
