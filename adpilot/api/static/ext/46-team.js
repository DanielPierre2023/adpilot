// Campaign OS (track: team). One question on entry — who is this for — then a marketing team
// of nine specialists plans a month unasked: research, positioning, big idea, pillars, a
// 30-day calendar at benchmark cadence, specs, publishing rules, measurement and the refresh
// loop, every step with its sources (POST /team/run runs as a job; GET /team/plans/{id} is
// polled while it works). The plan is edited here and adopted into the Calendar
// (POST /team/plans/{id}/adopt writes a campaign plan the planner view and the Calendar show).
// Uses only the window.AdPilot API; the DOM is built with textContent, never innerHTML.
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.i18n) return;

  var STR = {
    en: {
      'tm.brand.h': 'The brand the team plans for. Its kit, products and memory are the brief; the better the kit, the better the plan.',
      'tm.objective.h': 'The one outcome the month is for. The team chooses pillars, formats and the share of offers from it.',
      'tm.goal.h': 'A number the month should reach, if you have one: sign-ups, followers, bookings. The plan paces towards it and the review measures against it.',
      'tm.platforms.h': 'The networks the month is planned for. Each slot is made for one network; add only the ones you will publish on.',
      'tm.primary.h': 'The network that matters most. It gets the hero slots and the first posts of each week.',
      'tm.followers.h': 'Roughly how many followers you have on the main network. It sets realistic cadence and the benchmarks the review compares against.',
      'tm.start.h': 'The first day of the planned month. Pick a Monday a few days ahead so the first week can be produced and reviewed.',
      'tm.prod.tier.h': 'The quality tier the production team renders at: draft to preview the month cheaply, standard for posting, premium for hero slots.',
      'tm.prod.twin.h': 'Use your twin as the presenter in the slots that call for a person on camera. Needs a finished twin with consent.',
      'tm.goal.ex.1.t': 'Sign-ups',
      'tm.goal.ex.1.b': '300 trial sign-ups from Instagram and TikTok this month',
      'tm.goal.ex.2.t': 'Bookings',
      'tm.goal.ex.2.b': '40 consultation bookings, mainly from LinkedIn',
      'tm.goal.ex.3.t': 'Followers',
      'tm.goal.ex.3.b': 'Grow Instagram from [current] to [target] followers with daily Reels',
'tm.nav': 'Marketing team', 'tm.title': 'Your marketing team', 'tm.sub': 'Nine specialists plan a month for you without a brief: research, positioning, a big idea, pillars, a dated calendar at benchmark cadence, creative specs, publishing rules and measurement — every recommendation with its source. Add, change or remove what you like, then adopt it into the Calendar.',
      'tm.who': 'Who is this for?', 'tm.who.sub': 'One answer shapes the whole plan: cadence, formats, tone and the asks.',
      'tm.in.company': 'A company or a brand', 'tm.in.company.d': 'Products or services to sell, a site that explains them.', 'tm.in.creator': 'Myself, as a creator', 'tm.in.creator.d': 'Grow an audience and turn it into income.', 'tm.in.agency': 'An agency, for clients', 'tm.in.agency.d': 'Plans per client brand, ready to present.', 'tm.in.other': 'Something else', 'tm.in.other.d': 'A cause, a community, an event, a project.',
      'tm.goal': 'What should the next 30 days achieve? (optional)', 'tm.goal.ph': 'e.g. 500 sign-ups, first 1,000 followers, sell out the spring batch', 'tm.primary': 'Your main network', 'tm.followers': 'Followers there today', 'tm.saveWho': 'Save and meet the team', 'tm.whoSaved': 'Saved — the team plans for this.', 'tm.change': 'Change who this is for',
      'tm.run': 'Run the team', 'tm.run.sub': 'Pick the brand and the networks; the team does the rest.', 'tm.brand': 'Brand', 'tm.objective': 'Objective', 'tm.platforms': 'Networks', 'tm.start': 'First posting day', 'tm.go': 'Plan the month', 'tm.going': 'The team is working…', 'tm.started': 'The team has started — the steps appear as they finish.',
      'tm.note.cost': 'Planning uses one text generation and spends no credits; nothing is published. Pictures and videos cost only when you generate them, slot by slot.', 'tm.pickBrand': 'Add a brand first.',
      'tm.plans': 'Plans', 'tm.empty': 'No team plans yet. Run the team on a brand.', 'tm.back': 'All plans', 'tm.delete': 'Delete plan', 'tm.confirmDelete': 'Delete this plan? A calendar you adopted stays.', 'tm.deleted': 'Plan deleted', 'tm.saved': 'Saved',
      'tm.st.queued': 'Queued', 'tm.st.running': 'Working', 'tm.st.ready': 'Ready', 'tm.st.failed': 'Failed', 'tm.step.pending': 'Waiting', 'tm.step.done': 'Done', 'tm.failed': 'The team could not finish this plan. Run it again.',
      'tm.role.researcher': 'Researcher', 'tm.role.strategist': 'Strategist', 'tm.role.creative_director': 'Creative director', 'tm.role.content_lead': 'Content lead', 'tm.role.media_planner': 'Media planner', 'tm.role.art_director': 'Art director', 'tm.role.community_manager': 'Community manager', 'tm.role.analyst': 'Analyst', 'tm.role.growth_lead': 'Growth lead',
      'tm.step.research': 'Research: the brand, the buyers, the entry points', 'tm.step.positioning': 'Positioning on one page', 'tm.step.idea': 'Ten ideas, two kept, one piloted', 'tm.step.pillars': 'Content pillars and the brand-to-activation split', 'tm.step.calendar': '30-day calendar at benchmark cadence', 'tm.step.specs': 'Creative specs per network', 'tm.step.publishing': 'Publishing rules', 'tm.step.measurement': 'What we measure and when we act', 'tm.step.refresh': 'The refresh loop',
      'tm.why': 'Why', 'tm.source': 'Source', 'tm.offline': 'Positioning, ideas and themes come from the brand profile and the benchmarks: connect an AI writer under Settings for a tailored plan.', 'tm.edited': 'Edited by you',
      'tm.pos.jtbd': 'The job the customer hires you for', 'tm.pos.tension': 'The tension', 'tm.pos.promise': 'The promise', 'tm.pos.proof': 'Proof', 'tm.pos.tone': 'Tone', 'tm.pos.ref': 'Voice reference', 'tm.pos.show': 'The show format you will own',
      'tm.idea.sub': 'Scored on entertainment, brand fit, culture fit, repeatability, executability and earned media. The top two are kept; the strongest is piloted small first.', 'tm.idea.score': 'Score {n}/30', 'tm.idea.keep': 'Kept', 'tm.idea.pilot': 'Pilot first', 'tm.idea.remove': 'Remove',
      'tm.pil.show': 'The show', 'tm.pil.proof': 'Proof', 'tm.pil.community': 'Community', 'tm.pil.culture': 'Culture', 'tm.pil.offer': 'Offers', 'tm.pil.split': 'Brand building {b} % · activation {a} %', 'tm.pil.remove': 'Remove pillar',
      'tm.cal.sub': '{n} posts over 30 days · {p}', 'tm.cal.perWeek': '{net}: {n} a week', 'tm.cal.week': 'Week {n} · {arc}', 'tm.cal.theme': 'Theme', 'tm.cal.hook': 'Hook', 'tm.cal.remove': 'Remove', 'tm.cal.skip': 'Skip', 'tm.cal.unskip': 'Plan again', 'tm.cal.stage': 'Creator stage: {s} — {n} posts a week, {a}–{b} s',
      'tm.arc.value_promise': 'Value promise', 'tm.arc.statement_of_intent': 'Statement of intent', 'tm.arc.question': 'Question', 'tm.wk.announce': 'announce', 'tm.wk.escalate': 'escalate', 'tm.wk.payoff': 'pay-off',
      'tm.f.image': 'Image', 'tm.f.video': 'Video', 'tm.f.carousel': 'Carousel', 'tm.f.story': 'Story',
      'tm.specs.hook': 'Hook on screen by second {n}', 'tm.specs.brandsec': 'Brand recognisable by second {n}', 'tm.specs.video': 'Video {a}–{b} s', 'tm.specs.caption': 'Caption {a}–{b} characters (sponsored at most {s})', 'tm.specs.hashtags': 'At most {n} hashtags', 'tm.specs.safe': 'Safe zone: top {t} %, bottom {b} %, sides {s} %', 'tm.specs.variants': '{a}–{b} creatives per ad group',
      'tm.pub.windows': 'Posting windows', 'tm.pub.stagger': 'At least {n} minutes between networks', 'tm.pub.reply': 'Reply to comments within {h} h for the first {w} h', 'tm.pub.boost': 'Boost a post when its engagement per reach reaches {x}× your median', 'tm.pub.disclose': 'Synthetic media is labelled on publish', 'tm.pub.notConnected': 'Not connected yet: {p}',
      'tm.meas.hookRate': 'Hook rate (3-second plays / impressions) at least {n} %', 'tm.meas.er': 'Engagement per reach floors', 'tm.meas.freq': 'Frequency at most {a} (top of funnel) / {b} (mid)', 'tm.meas.cpr': 'Rotate a creative when cost per result passes {x}× the two-week median',
      'tm.ref.weeks': 'Refresh creatives: top of funnel every {a}–{b} weeks, mid {c}–{d}, retargeting {e}–{f}', 'tm.ref.patience': 'Give a pillar {n} weeks before judging it', 'tm.ref.show': 'Give the show {n} weeks', 'tm.ref.double': 'Double down on the top {n} % of posts',
      'tm.adopt': 'Adopt into the Calendar', 'tm.adopting': 'Adopting…', 'tm.adopted': 'Adopted — {n} slots are in the Calendar and in Campaign plan.', 'tm.openCalendar': 'Open the Calendar', 'tm.readopt': 'Update the Calendar',
      'tm.o.awareness': 'Awareness', 'tm.o.traffic': 'Website traffic', 'tm.o.leads': 'Leads', 'tm.o.sales': 'Sales', 'tm.o.app_installs': 'App installs', 'tm.o.engagement': 'Engagement', 'tm.o.subscriptions': 'Subscriptions',
      'tm.days': 'Mon,Tue,Wed,Thu,Fri,Sat,Sun'
    },
    ro: {
      'tm.brand.h': 'Brandul pentru care planifică echipa. Kitul, produsele și memoria lui sunt briefului; cu cât kitul e mai bun, cu atât planul e mai bun.',
      'tm.objective.h': 'Singurul rezultat pentru care e luna. Echipa alege pilonii, formatele și ponderea ofertelor pornind de la el.',
      'tm.goal.h': 'Un număr pe care luna ar trebui să-l atingă, dacă ai unul: înscrieri, urmăritori, rezervări. Planul își ia ritmul după el, iar evaluarea măsoară față de el.',
      'tm.platforms.h': 'Rețelele pentru care e planificată luna. Fiecare slot e făcut pentru o rețea; adaugă doar rețelele pe care vei publica.',
      'tm.primary.h': 'Rețeaua care contează cel mai mult. Primește sloturile principale și primele postări din fiecare săptămână.',
      'tm.followers.h': 'Cam câți urmăritori ai pe rețeaua principală. Stabilește un ritm realist și reperele cu care compară evaluarea.',
      'tm.start.h': 'Prima zi a lunii planificate. Alege o zi de luni, peste câteva zile, ca prima săptămână să poată fi produsă și verificată.',
      'tm.prod.tier.h': 'Nivelul de calitate la care randează echipa de producție: schiță pentru o previzualizare ieftină a lunii, standard pentru postare, premium pentru sloturile principale.',
      'tm.prod.twin.h': 'Folosește geamănul tău ca prezentator în sloturile care cer o persoană în fața camerei. Are nevoie de un geamăn finalizat, cu consimțământ.',
      'tm.goal.ex.1.t': 'Înscrieri',
      'tm.goal.ex.1.b': '300 de înscrieri la perioada de probă din Instagram și TikTok luna aceasta',
      'tm.goal.ex.2.t': 'Programări',
      'tm.goal.ex.2.b': '40 de programări la consultație, mai ales din LinkedIn',
      'tm.goal.ex.3.t': 'Urmăritori',
      'tm.goal.ex.3.b': 'Creșterea Instagram de la [actual] la [țintă] urmăritori cu Reels zilnice',
'tm.nav': 'Echipa de marketing', 'tm.title': 'Echipa ta de marketing', 'tm.sub': 'Nouă specialiști îți planifică o lună fără brief: cercetare, poziționare, o idee mare, piloni, un calendar datat la cadența de referință, specificații creative, reguli de publicare și măsurare — fiecare recomandare cu sursa ei. Adaugă, schimbă sau scoate ce vrei, apoi adopt-o în Calendar.',
      'tm.who': 'Pentru cine e?', 'tm.who.sub': 'Un singur răspuns dă forma întregului plan: cadență, formate, ton și îndemnuri.',
      'tm.in.company': 'O companie sau un brand', 'tm.in.company.d': 'Produse sau servicii de vândut, un site care le explică.', 'tm.in.creator': 'Pentru mine, ca creator', 'tm.in.creator.d': 'Crește o audiență și transform-o în venit.', 'tm.in.agency': 'O agenție, pentru clienți', 'tm.in.agency.d': 'Planuri pe fiecare brand de client, gata de prezentat.', 'tm.in.other': 'Altceva', 'tm.in.other.d': 'O cauză, o comunitate, un eveniment, un proiect.',
      'tm.goal': 'Ce ar trebui să obțină următoarele 30 de zile? (opțional)', 'tm.goal.ph': 'de ex. 500 de înscrieri, primii 1.000 de urmăritori, epuizarea lotului de primăvară', 'tm.primary': 'Rețeaua ta principală', 'tm.followers': 'Urmăritori acolo azi', 'tm.saveWho': 'Salvează și cunoaște echipa', 'tm.whoSaved': 'Salvat — echipa planifică pentru asta.', 'tm.change': 'Schimbă pentru cine e',
      'tm.run': 'Pornește echipa', 'tm.run.sub': 'Alege brandul și rețelele; echipa face restul.', 'tm.brand': 'Brand', 'tm.objective': 'Obiectiv', 'tm.platforms': 'Rețele', 'tm.start': 'Prima zi de postare', 'tm.go': 'Planifică luna', 'tm.going': 'Echipa lucrează…', 'tm.started': 'Echipa a pornit — pașii apar pe măsură ce se termină.',
      'tm.note.cost': 'Planificarea folosește o singură generare de text și nu consumă credite; nimic nu se publică. Imaginile și clipurile costă doar când le generezi, slot cu slot.', 'tm.pickBrand': 'Adaugă mai întâi un brand.',
      'tm.plans': 'Planuri', 'tm.empty': 'Niciun plan al echipei încă. Pornește echipa pe un brand.', 'tm.back': 'Toate planurile', 'tm.delete': 'Șterge planul', 'tm.confirmDelete': 'Ștergi acest plan? Un calendar adoptat rămâne.', 'tm.deleted': 'Plan șters', 'tm.saved': 'Salvat',
      'tm.st.queued': 'În așteptare', 'tm.st.running': 'Lucrează', 'tm.st.ready': 'Gata', 'tm.st.failed': 'Eșuat', 'tm.step.pending': 'Așteaptă', 'tm.step.done': 'Gata', 'tm.failed': 'Echipa nu a putut termina acest plan. Pornește-o din nou.',
      'tm.role.researcher': 'Cercetător', 'tm.role.strategist': 'Strateg', 'tm.role.creative_director': 'Director de creație', 'tm.role.content_lead': 'Responsabil de conținut', 'tm.role.media_planner': 'Planificator media', 'tm.role.art_director': 'Director artistic', 'tm.role.community_manager': 'Manager de comunitate', 'tm.role.analyst': 'Analist', 'tm.role.growth_lead': 'Responsabil de creștere',
      'tm.step.research': 'Cercetare: brandul, cumpărătorii, momentele de intrare', 'tm.step.positioning': 'Poziționarea pe o pagină', 'tm.step.idea': 'Zece idei, două păstrate, una pilotată', 'tm.step.pillars': 'Pilonii de conținut și împărțirea brand–activare', 'tm.step.calendar': 'Calendar pe 30 de zile la cadența de referință', 'tm.step.specs': 'Specificații creative pe rețea', 'tm.step.publishing': 'Reguli de publicare', 'tm.step.measurement': 'Ce măsurăm și când acționăm', 'tm.step.refresh': 'Bucla de împrospătare',
      'tm.why': 'De ce', 'tm.source': 'Sursă', 'tm.offline': 'Poziționarea, ideile și temele vin din profilul brandului și din referințe: conectează un scriitor AI în Setări pentru un plan croit.', 'tm.edited': 'Editat de tine',
      'tm.pos.jtbd': 'Treaba pentru care te angajează clientul', 'tm.pos.tension': 'Tensiunea', 'tm.pos.promise': 'Promisiunea', 'tm.pos.proof': 'Dovezi', 'tm.pos.tone': 'Ton', 'tm.pos.ref': 'Referință de voce', 'tm.pos.show': 'Formatul-serial pe care îl vei deține',
      'tm.idea.sub': 'Punctate pe divertisment, potrivire cu brandul, potrivire culturală, repetabilitate, executabilitate și presă câștigată. Primele două rămân; cea mai puternică se pilotează mic mai întâi.', 'tm.idea.score': 'Scor {n}/30', 'tm.idea.keep': 'Păstrată', 'tm.idea.pilot': 'Pilot mai întâi', 'tm.idea.remove': 'Scoate',
      'tm.pil.show': 'Serialul', 'tm.pil.proof': 'Dovezi', 'tm.pil.community': 'Comunitate', 'tm.pil.culture': 'Cultură', 'tm.pil.offer': 'Oferte', 'tm.pil.split': 'Construire de brand {b} % · activare {a} %', 'tm.pil.remove': 'Scoate pilonul',
      'tm.cal.sub': '{n} postări în 30 de zile · {p}', 'tm.cal.perWeek': '{net}: {n} pe săptămână', 'tm.cal.week': 'Săptămâna {n} · {arc}', 'tm.cal.theme': 'Temă', 'tm.cal.hook': 'Cârlig', 'tm.cal.remove': 'Scoate', 'tm.cal.skip': 'Sari', 'tm.cal.unskip': 'Planifică din nou', 'tm.cal.stage': 'Etapă de creator: {s} — {n} postări pe săptămână, {a}–{b} s',
      'tm.arc.value_promise': 'Promisiune de valoare', 'tm.arc.statement_of_intent': 'Declarație de intenție', 'tm.arc.question': 'Întrebare', 'tm.wk.announce': 'anunță', 'tm.wk.escalate': 'escaladează', 'tm.wk.payoff': 'răsplată',
      'tm.f.image': 'Imagine', 'tm.f.video': 'Video', 'tm.f.carousel': 'Carusel', 'tm.f.story': 'Story',
      'tm.specs.hook': 'Cârligul pe ecran până la secunda {n}', 'tm.specs.brandsec': 'Brandul recognoscibil până la secunda {n}', 'tm.specs.video': 'Video {a}–{b} s', 'tm.specs.caption': 'Descriere {a}–{b} caractere (sponsorizat cel mult {s})', 'tm.specs.hashtags': 'Cel mult {n} hashtaguri', 'tm.specs.safe': 'Zonă sigură: sus {t} %, jos {b} %, laterale {s} %', 'tm.specs.variants': '{a}–{b} creative pe grup de anunțuri',
      'tm.pub.windows': 'Ferestre de postare', 'tm.pub.stagger': 'Cel puțin {n} minute între rețele', 'tm.pub.reply': 'Răspunde la comentarii în {h} h, în primele {w} h', 'tm.pub.boost': 'Promovează o postare când interacțiunea pe acoperire atinge {x}× mediana ta', 'tm.pub.disclose': 'Conținutul sintetic este etichetat la publicare', 'tm.pub.notConnected': 'Neconectate încă: {p}',
      'tm.meas.hookRate': 'Rata cârligului (redări de 3 s / afișări) cel puțin {n} %', 'tm.meas.er': 'Praguri de interacțiune pe acoperire', 'tm.meas.freq': 'Frecvență cel mult {a} (partea de sus) / {b} (mijloc)', 'tm.meas.cpr': 'Rotește un creativ când costul pe rezultat trece de {x}× mediana pe două săptămâni',
      'tm.ref.weeks': 'Împrospătează creativele: partea de sus la {a}–{b} săptămâni, mijloc {c}–{d}, retargetare {e}–{f}', 'tm.ref.patience': 'Dă-i unui pilon {n} săptămâni înainte să-l judeci', 'tm.ref.show': 'Dă-i serialului {n} săptămâni', 'tm.ref.double': 'Insistă pe primele {n} % dintre postări',
      'tm.adopt': 'Adoptă în Calendar', 'tm.adopting': 'Se adoptă…', 'tm.adopted': 'Adoptat — {n} sloturi sunt în Calendar și în Plan de campanie.', 'tm.openCalendar': 'Deschide Calendarul', 'tm.readopt': 'Actualizează Calendarul',
      'tm.o.awareness': 'Notorietate', 'tm.o.traffic': 'Trafic pe site', 'tm.o.leads': 'Lead-uri', 'tm.o.sales': 'Vânzări', 'tm.o.app_installs': 'Instalări de aplicație', 'tm.o.engagement': 'Interacțiune', 'tm.o.subscriptions': 'Abonamente',
      'tm.days': 'Lu,Ma,Mi,Jo,Vi,Sâ,Du'
    },
    el: {
      'tm.brand.h': 'Η μάρκα για την οποία σχεδιάζει η ομάδα. Το κιτ, τα προϊόντα και η μνήμη της είναι το brief· όσο καλύτερο το κιτ, τόσο καλύτερο το πλάνο.',
      'tm.objective.h': 'Το ένα αποτέλεσμα για το οποίο είναι ο μήνας. Η ομάδα διαλέγει πυλώνες, μορφές και μερίδιο προσφορών από αυτό.',
      'tm.goal.h': 'Ένας αριθμός που πρέπει να φτάσει ο μήνας, αν έχετε: εγγραφές, ακόλουθοι, κρατήσεις. Το πλάνο ρυθμίζει τον ρυθμό του προς αυτόν και η αξιολόγηση μετρά με βάση αυτόν.',
      'tm.platforms.h': 'Τα δίκτυα για τα οποία σχεδιάζεται ο μήνας. Κάθε θέση φτιάχνεται για ένα δίκτυο· προσθέστε μόνο όσα θα χρησιμοποιήσετε.',
      'tm.primary.h': 'Το δίκτυο που μετράει περισσότερο. Παίρνει τις κύριες θέσεις και τις πρώτες αναρτήσεις κάθε εβδομάδας.',
      'tm.followers.h': 'Περίπου πόσους ακόλουθους έχετε στο κύριο δίκτυο. Ορίζει ρεαλιστικό ρυθμό και τα σημεία αναφοράς με τα οποία συγκρίνει η αξιολόγηση.',
      'tm.start.h': 'Η πρώτη ημέρα του σχεδιασμένου μήνα. Διαλέξτε μια Δευτέρα λίγες μέρες μπροστά, ώστε η πρώτη εβδομάδα να παραχθεί και να ελεγχθεί.',
      'tm.prod.tier.h': 'Το επίπεδο ποιότητας στο οποίο αποδίδει η ομάδα παραγωγής: πρόχειρο για φθηνή προεπισκόπηση του μήνα, κανονικό για δημοσίευση, premium για τις κύριες θέσεις.',
      'tm.prod.twin.h': 'Χρησιμοποιήστε τον δίδυμό σας ως παρουσιαστή στις θέσεις που ζητούν πρόσωπο μπροστά στην κάμερα. Απαιτεί ολοκληρωμένο δίδυμο με συγκατάθεση.',
      'tm.goal.ex.1.t': 'Εγγραφές',
      'tm.goal.ex.1.b': '300 δοκιμαστικές εγγραφές από Instagram και TikTok αυτόν τον μήνα',
      'tm.goal.ex.2.t': 'Κρατήσεις',
      'tm.goal.ex.2.b': '40 κρατήσεις συμβουλευτικής, κυρίως από LinkedIn',
      'tm.goal.ex.3.t': 'Ακόλουθοι',
      'tm.goal.ex.3.b': 'Αύξηση του Instagram από [τρέχον] σε [στόχος] ακόλουθους με καθημερινά Reels',
'tm.nav': 'Ομάδα μάρκετινγκ', 'tm.title': 'Η ομάδα μάρκετινγκ σας', 'tm.sub': 'Εννέα ειδικοί σχεδιάζουν έναν μήνα για εσάς χωρίς brief: έρευνα, τοποθέτηση, μια μεγάλη ιδέα, πυλώνες, χρονολογημένο ημερολόγιο στη συχνότητα αναφοράς, προδιαγραφές δημιουργικών, κανόνες δημοσίευσης και μέτρηση — κάθε πρόταση με την πηγή της. Προσθέστε, αλλάξτε ή αφαιρέστε ό,τι θέλετε και υιοθετήστε το στο Ημερολόγιο.',
      'tm.who': 'Για ποιον είναι;', 'tm.who.sub': 'Μία απάντηση διαμορφώνει όλο το πλάνο: συχνότητα, μορφές, τόνο και κλήσεις σε δράση.',
      'tm.in.company': 'Μια εταιρεία ή μια μάρκα', 'tm.in.company.d': 'Προϊόντα ή υπηρεσίες προς πώληση, ένας ιστότοπος που τα εξηγεί.', 'tm.in.creator': 'Για εμένα, ως δημιουργό', 'tm.in.creator.d': 'Μεγαλώστε ένα κοινό και κάντε το εισόδημα.', 'tm.in.agency': 'Ένα πρακτορείο, για πελάτες', 'tm.in.agency.d': 'Πλάνα ανά μάρκα πελάτη, έτοιμα για παρουσίαση.', 'tm.in.other': 'Κάτι άλλο', 'tm.in.other.d': 'Ένας σκοπός, μια κοινότητα, μια εκδήλωση, ένα έργο.',
      'tm.goal': 'Τι πρέπει να πετύχουν οι επόμενες 30 ημέρες; (προαιρετικό)', 'tm.goal.ph': 'π.χ. 500 εγγραφές, οι πρώτοι 1.000 ακόλουθοι, εξάντληση της ανοιξιάτικης παρτίδας', 'tm.primary': 'Το κύριο δίκτυό σας', 'tm.followers': 'Ακόλουθοι εκεί σήμερα', 'tm.saveWho': 'Αποθήκευση και γνωριμία με την ομάδα', 'tm.whoSaved': 'Αποθηκεύτηκε — η ομάδα σχεδιάζει γι\' αυτό.', 'tm.change': 'Αλλαγή του για ποιον είναι',
      'tm.run': 'Εκκίνηση της ομάδας', 'tm.run.sub': 'Επιλέξτε τη μάρκα και τα δίκτυα· η ομάδα κάνει τα υπόλοιπα.', 'tm.brand': 'Μάρκα', 'tm.objective': 'Στόχος', 'tm.platforms': 'Δίκτυα', 'tm.start': 'Πρώτη ημέρα ανάρτησης', 'tm.go': 'Σχεδιασμός του μήνα', 'tm.going': 'Η ομάδα εργάζεται…', 'tm.started': 'Η ομάδα ξεκίνησε — τα βήματα εμφανίζονται καθώς ολοκληρώνονται.',
      'tm.note.cost': 'Ο σχεδιασμός χρησιμοποιεί μία παραγωγή κειμένου και δεν ξοδεύει μονάδες· τίποτα δεν δημοσιεύεται. Εικόνες και βίντεο κοστίζουν μόνο όταν τα δημιουργείτε, θέση προς θέση.', 'tm.pickBrand': 'Προσθέστε πρώτα μια μάρκα.',
      'tm.plans': 'Πλάνα', 'tm.empty': 'Δεν υπάρχουν πλάνα ομάδας ακόμη. Ξεκινήστε την ομάδα σε μια μάρκα.', 'tm.back': 'Όλα τα πλάνα', 'tm.delete': 'Διαγραφή πλάνου', 'tm.confirmDelete': 'Να διαγραφεί αυτό το πλάνο; Ένα ημερολόγιο που υιοθετήσατε μένει.', 'tm.deleted': 'Το πλάνο διαγράφηκε', 'tm.saved': 'Αποθηκεύτηκε',
      'tm.st.queued': 'Σε αναμονή', 'tm.st.running': 'Εργάζεται', 'tm.st.ready': 'Έτοιμο', 'tm.st.failed': 'Απέτυχε', 'tm.step.pending': 'Αναμονή', 'tm.step.done': 'Έτοιμο', 'tm.failed': 'Η ομάδα δεν μπόρεσε να ολοκληρώσει αυτό το πλάνο. Ξεκινήστε την ξανά.',
      'tm.role.researcher': 'Ερευνητής', 'tm.role.strategist': 'Στρατηγικός', 'tm.role.creative_director': 'Δημιουργικός διευθυντής', 'tm.role.content_lead': 'Υπεύθυνος περιεχομένου', 'tm.role.media_planner': 'Σχεδιαστής μέσων', 'tm.role.art_director': 'Καλλιτεχνικός διευθυντής', 'tm.role.community_manager': 'Διαχειριστής κοινότητας', 'tm.role.analyst': 'Αναλυτής', 'tm.role.growth_lead': 'Υπεύθυνος ανάπτυξης',
      'tm.step.research': 'Έρευνα: η μάρκα, οι αγοραστές, οι αφορμές αγοράς', 'tm.step.positioning': 'Τοποθέτηση σε μία σελίδα', 'tm.step.idea': 'Δέκα ιδέες, δύο κρατήθηκαν, μία δοκιμάζεται', 'tm.step.pillars': 'Πυλώνες περιεχομένου και αναλογία μάρκας–ενεργοποίησης', 'tm.step.calendar': 'Ημερολόγιο 30 ημερών στη συχνότητα αναφοράς', 'tm.step.specs': 'Προδιαγραφές δημιουργικών ανά δίκτυο', 'tm.step.publishing': 'Κανόνες δημοσίευσης', 'tm.step.measurement': 'Τι μετράμε και πότε δρούμε', 'tm.step.refresh': 'Ο κύκλος ανανέωσης',
      'tm.why': 'Γιατί', 'tm.source': 'Πηγή', 'tm.offline': 'Η τοποθέτηση, οι ιδέες και τα θέματα προέρχονται από το προφίλ της μάρκας και τις αναφορές: συνδέστε έναν συγγραφέα AI στις Ρυθμίσεις για πλάνο στα μέτρα σας.', 'tm.edited': 'Επεξεργασμένο από εσάς',
      'tm.pos.jtbd': 'Η δουλειά για την οποία σας προσλαμβάνει ο πελάτης', 'tm.pos.tension': 'Η ένταση', 'tm.pos.promise': 'Η υπόσχεση', 'tm.pos.proof': 'Αποδείξεις', 'tm.pos.tone': 'Τόνος', 'tm.pos.ref': 'Αναφορά φωνής', 'tm.pos.show': 'Η σειρά που θα σας ανήκει',
      'tm.idea.sub': 'Βαθμολογημένες σε ψυχαγωγία, ταίριασμα με τη μάρκα, ταίριασμα με την κουλτούρα, επαναληψιμότητα, εκτελεσιμότητα και κερδισμένη προβολή. Οι δύο πρώτες μένουν· η ισχυρότερη δοκιμάζεται πρώτα σε μικρή κλίμακα.', 'tm.idea.score': 'Βαθμός {n}/30', 'tm.idea.keep': 'Κρατήθηκε', 'tm.idea.pilot': 'Δοκιμή πρώτα', 'tm.idea.remove': 'Αφαίρεση',
      'tm.pil.show': 'Η σειρά', 'tm.pil.proof': 'Αποδείξεις', 'tm.pil.community': 'Κοινότητα', 'tm.pil.culture': 'Κουλτούρα', 'tm.pil.offer': 'Προσφορές', 'tm.pil.split': 'Χτίσιμο μάρκας {b} % · ενεργοποίηση {a} %', 'tm.pil.remove': 'Αφαίρεση πυλώνα',
      'tm.cal.sub': '{n} αναρτήσεις σε 30 ημέρες · {p}', 'tm.cal.perWeek': '{net}: {n} την εβδομάδα', 'tm.cal.week': 'Εβδομάδα {n} · {arc}', 'tm.cal.theme': 'Θέμα', 'tm.cal.hook': 'Αφορμή', 'tm.cal.remove': 'Αφαίρεση', 'tm.cal.skip': 'Παράλειψη', 'tm.cal.unskip': 'Προγραμματισμός ξανά', 'tm.cal.stage': 'Στάδιο δημιουργού: {s} — {n} αναρτήσεις την εβδομάδα, {a}–{b} δ.',
      'tm.arc.value_promise': 'Υπόσχεση αξίας', 'tm.arc.statement_of_intent': 'Δήλωση πρόθεσης', 'tm.arc.question': 'Ερώτηση', 'tm.wk.announce': 'ανακοίνωση', 'tm.wk.escalate': 'κλιμάκωση', 'tm.wk.payoff': 'ανταμοιβή',
      'tm.f.image': 'Εικόνα', 'tm.f.video': 'Βίντεο', 'tm.f.carousel': 'Καρουζέλ', 'tm.f.story': 'Story',
      'tm.specs.hook': 'Η αφορμή στην οθόνη έως το δευτερόλεπτο {n}', 'tm.specs.brandsec': 'Η μάρκα αναγνωρίσιμη έως το δευτερόλεπτο {n}', 'tm.specs.video': 'Βίντεο {a}–{b} δ.', 'tm.specs.caption': 'Λεζάντα {a}–{b} χαρακτήρες (χορηγούμενη έως {s})', 'tm.specs.hashtags': 'Έως {n} ετικέτες', 'tm.specs.safe': 'Ασφαλής ζώνη: πάνω {t} %, κάτω {b} %, πλάγια {s} %', 'tm.specs.variants': '{a}–{b} δημιουργικά ανά ομάδα διαφημίσεων',
      'tm.pub.windows': 'Παράθυρα ανάρτησης', 'tm.pub.stagger': 'Τουλάχιστον {n} λεπτά ανάμεσα στα δίκτυα', 'tm.pub.reply': 'Απαντήστε στα σχόλια μέσα σε {h} ώρες, για τις πρώτες {w} ώρες', 'tm.pub.boost': 'Ενισχύστε μια ανάρτηση όταν η αλληλεπίδραση ανά εμβέλεια φτάσει {x}× τη διάμεσό σας', 'tm.pub.disclose': 'Το συνθετικό περιεχόμενο επισημαίνεται κατά τη δημοσίευση', 'tm.pub.notConnected': 'Δεν έχουν συνδεθεί ακόμη: {p}',
      'tm.meas.hookRate': 'Ποσοστό αφορμής (αναπαραγωγές 3 δ. / εμφανίσεις) τουλάχιστον {n} %', 'tm.meas.er': 'Κατώφλια αλληλεπίδρασης ανά εμβέλεια', 'tm.meas.freq': 'Συχνότητα έως {a} (κορυφή) / {b} (μέση)', 'tm.meas.cpr': 'Αλλάξτε δημιουργικό όταν το κόστος ανά αποτέλεσμα ξεπεράσει {x}× τη διάμεσο δύο εβδομάδων',
      'tm.ref.weeks': 'Ανανέωση δημιουργικών: κορυφή κάθε {a}–{b} εβδομάδες, μέση {c}–{d}, επαναστόχευση {e}–{f}', 'tm.ref.patience': 'Δώστε σε έναν πυλώνα {n} εβδομάδες πριν τον κρίνετε', 'tm.ref.show': 'Δώστε στη σειρά {n} εβδομάδες', 'tm.ref.double': 'Επενδύστε στο κορυφαίο {n} % των αναρτήσεων',
      'tm.adopt': 'Υιοθέτηση στο Ημερολόγιο', 'tm.adopting': 'Υιοθέτηση…', 'tm.adopted': 'Υιοθετήθηκε — {n} θέσεις είναι στο Ημερολόγιο και στο Πλάνο καμπάνιας.', 'tm.openCalendar': 'Άνοιγμα Ημερολογίου', 'tm.readopt': 'Ενημέρωση Ημερολογίου',
      'tm.o.awareness': 'Αναγνωρισιμότητα', 'tm.o.traffic': 'Επισκεψιμότητα ιστότοπου', 'tm.o.leads': 'Επαφές', 'tm.o.sales': 'Πωλήσεις', 'tm.o.app_installs': 'Εγκαταστάσεις εφαρμογής', 'tm.o.engagement': 'Αλληλεπίδραση', 'tm.o.subscriptions': 'Συνδρομές',
      'tm.days': 'Δευ,Τρί,Τετ,Πέμ,Παρ,Σάβ,Κυρ'
    },
    fr: {
      'tm.brand.h': 'La marque pour laquelle l’équipe planifie. Son kit, ses produits et sa mémoire forment le brief ; meilleur est le kit, meilleur est le plan.',
      'tm.objective.h': 'Le seul résultat visé par le mois. L’équipe en déduit les piliers, les formats et la part d’offres.',
      'tm.goal.h': 'Un chiffre que le mois doit atteindre, si vous en avez un : inscriptions, abonnés, réservations. Le plan se cale dessus et le bilan le mesure.',
      'tm.platforms.h': 'Les réseaux pour lesquels le mois est planifié. Chaque créneau est conçu pour un réseau ; n’ajoutez que ceux où vous publierez.',
      'tm.primary.h': 'Le réseau qui compte le plus. Il reçoit les créneaux phares et les premières publications de chaque semaine.',
      'tm.followers.h': 'Environ combien d’abonnés vous avez sur le réseau principal. Cela fixe un rythme réaliste et les repères auxquels le bilan compare.',
      'tm.start.h': 'Le premier jour du mois planifié. Choisissez un lundi dans quelques jours, pour que la première semaine puisse être produite et relue.',
      'tm.prod.tier.h': 'Le niveau de qualité du rendu de l’équipe de production : brouillon pour prévisualiser le mois à peu de frais, standard pour publier, premium pour les créneaux phares.',
      'tm.prod.twin.h': 'Utilisez votre jumeau comme présentateur dans les créneaux qui demandent une personne à l’écran. Nécessite un jumeau terminé avec consentement.',
      'tm.goal.ex.1.t': 'Inscriptions',
      'tm.goal.ex.1.b': '300 inscriptions à l’essai depuis Instagram et TikTok ce mois-ci',
      'tm.goal.ex.2.t': 'Réservations',
      'tm.goal.ex.2.b': '40 réservations de consultation, surtout depuis LinkedIn',
      'tm.goal.ex.3.t': 'Abonnés',
      'tm.goal.ex.3.b': 'Faire passer Instagram de [actuel] à [objectif] abonnés avec des Reels quotidiens',
'tm.nav': 'Équipe marketing', 'tm.title': 'Votre équipe marketing', 'tm.sub': 'Neuf spécialistes planifient un mois pour vous sans brief : recherche, positionnement, une grande idée, des piliers, un calendrier daté à la cadence de référence, des specs créatives, des règles de publication et la mesure — chaque recommandation avec sa source. Ajoutez, modifiez ou retirez ce que vous voulez, puis adoptez-le dans le Calendrier.',
      'tm.who': 'Pour qui est-ce ?', 'tm.who.sub': 'Une réponse façonne tout le plan : cadence, formats, ton et appels à l\'action.',
      'tm.in.company': 'Une entreprise ou une marque', 'tm.in.company.d': 'Des produits ou services à vendre, un site qui les explique.', 'tm.in.creator': 'Moi-même, comme créateur', 'tm.in.creator.d': 'Faire grandir une audience et en faire un revenu.', 'tm.in.agency': 'Une agence, pour des clients', 'tm.in.agency.d': 'Des plans par marque cliente, prêts à présenter.', 'tm.in.other': 'Autre chose', 'tm.in.other.d': 'Une cause, une communauté, un événement, un projet.',
      'tm.goal': 'Que doivent accomplir les 30 prochains jours ? (facultatif)', 'tm.goal.ph': 'p. ex. 500 inscriptions, les 1 000 premiers abonnés, écouler le lot de printemps', 'tm.primary': 'Votre réseau principal', 'tm.followers': 'Abonnés aujourd\'hui', 'tm.saveWho': 'Enregistrer et rencontrer l\'équipe', 'tm.whoSaved': 'Enregistré — l\'équipe planifie pour cela.', 'tm.change': 'Changer pour qui c\'est',
      'tm.run': 'Lancer l\'équipe', 'tm.run.sub': 'Choisissez la marque et les réseaux ; l\'équipe fait le reste.', 'tm.brand': 'Marque', 'tm.objective': 'Objectif', 'tm.platforms': 'Réseaux', 'tm.start': 'Premier jour de publication', 'tm.go': 'Planifier le mois', 'tm.going': 'L\'équipe travaille…', 'tm.started': 'L\'équipe a commencé — les étapes apparaissent à mesure qu\'elles se terminent.',
      'tm.note.cost': 'La planification utilise une génération de texte et ne dépense aucun crédit ; rien n\'est publié. Images et vidéos ne coûtent que lorsque vous les générez, créneau par créneau.', 'tm.pickBrand': 'Ajoutez d\'abord une marque.',
      'tm.plans': 'Plans', 'tm.empty': 'Aucun plan d\'équipe pour l\'instant. Lancez l\'équipe sur une marque.', 'tm.back': 'Tous les plans', 'tm.delete': 'Supprimer le plan', 'tm.confirmDelete': 'Supprimer ce plan ? Un calendrier adopté reste.', 'tm.deleted': 'Plan supprimé', 'tm.saved': 'Enregistré',
      'tm.st.queued': 'En attente', 'tm.st.running': 'En cours', 'tm.st.ready': 'Prêt', 'tm.st.failed': 'Échec', 'tm.step.pending': 'En attente', 'tm.step.done': 'Terminé', 'tm.failed': 'L\'équipe n\'a pas pu terminer ce plan. Relancez-la.',
      'tm.role.researcher': 'Chercheur', 'tm.role.strategist': 'Stratège', 'tm.role.creative_director': 'Directeur de création', 'tm.role.content_lead': 'Responsable contenu', 'tm.role.media_planner': 'Planificateur média', 'tm.role.art_director': 'Directeur artistique', 'tm.role.community_manager': 'Community manager', 'tm.role.analyst': 'Analyste', 'tm.role.growth_lead': 'Responsable croissance',
      'tm.step.research': 'Recherche : la marque, les acheteurs, les points d\'entrée', 'tm.step.positioning': 'Le positionnement en une page', 'tm.step.idea': 'Dix idées, deux retenues, une pilotée', 'tm.step.pillars': 'Piliers de contenu et partage marque–activation', 'tm.step.calendar': 'Calendrier de 30 jours à la cadence de référence', 'tm.step.specs': 'Specs créatives par réseau', 'tm.step.publishing': 'Règles de publication', 'tm.step.measurement': 'Ce que l\'on mesure et quand on agit', 'tm.step.refresh': 'La boucle de renouvellement',
      'tm.why': 'Pourquoi', 'tm.source': 'Source', 'tm.offline': 'Le positionnement, les idées et les thèmes viennent du profil de la marque et des références : connectez un rédacteur IA dans Réglages pour un plan sur mesure.', 'tm.edited': 'Modifié par vous',
      'tm.pos.jtbd': 'Le travail pour lequel le client vous engage', 'tm.pos.tension': 'La tension', 'tm.pos.promise': 'La promesse', 'tm.pos.proof': 'Preuves', 'tm.pos.tone': 'Ton', 'tm.pos.ref': 'Référence de voix', 'tm.pos.show': 'Le format feuilleton que vous allez posséder',
      'tm.idea.sub': 'Notées sur le divertissement, l\'adéquation à la marque, l\'adéquation culturelle, la répétabilité, l\'exécutabilité et la visibilité gagnée. Les deux premières sont retenues ; la plus forte est pilotée en petit d\'abord.', 'tm.idea.score': 'Score {n}/30', 'tm.idea.keep': 'Retenue', 'tm.idea.pilot': 'Pilote d\'abord', 'tm.idea.remove': 'Retirer',
      'tm.pil.show': 'Le feuilleton', 'tm.pil.proof': 'Preuves', 'tm.pil.community': 'Communauté', 'tm.pil.culture': 'Culture', 'tm.pil.offer': 'Offres', 'tm.pil.split': 'Construction de marque {b} % · activation {a} %', 'tm.pil.remove': 'Retirer le pilier',
      'tm.cal.sub': '{n} publications sur 30 jours · {p}', 'tm.cal.perWeek': '{net} : {n} par semaine', 'tm.cal.week': 'Semaine {n} · {arc}', 'tm.cal.theme': 'Thème', 'tm.cal.hook': 'Accroche', 'tm.cal.remove': 'Retirer', 'tm.cal.skip': 'Ignorer', 'tm.cal.unskip': 'Replanifier', 'tm.cal.stage': 'Stade de créateur : {s} — {n} publications par semaine, {a}–{b} s',
      'tm.arc.value_promise': 'Promesse de valeur', 'tm.arc.statement_of_intent': 'Déclaration d\'intention', 'tm.arc.question': 'Question', 'tm.wk.announce': 'annoncer', 'tm.wk.escalate': 'monter', 'tm.wk.payoff': 'récompense',
      'tm.f.image': 'Image', 'tm.f.video': 'Vidéo', 'tm.f.carousel': 'Carrousel', 'tm.f.story': 'Story',
      'tm.specs.hook': 'L\'accroche à l\'écran avant la seconde {n}', 'tm.specs.brandsec': 'La marque reconnaissable avant la seconde {n}', 'tm.specs.video': 'Vidéo {a}–{b} s', 'tm.specs.caption': 'Légende de {a}–{b} caractères (sponsorisée {s} au plus)', 'tm.specs.hashtags': 'Au plus {n} hashtags', 'tm.specs.safe': 'Zone sûre : haut {t} %, bas {b} %, côtés {s} %', 'tm.specs.variants': '{a}–{b} créations par groupe d\'annonces',
      'tm.pub.windows': 'Fenêtres de publication', 'tm.pub.stagger': 'Au moins {n} minutes entre les réseaux', 'tm.pub.reply': 'Répondez aux commentaires sous {h} h, pendant les {w} premières heures', 'tm.pub.boost': 'Boostez une publication quand son engagement par portée atteint {x}× votre médiane', 'tm.pub.disclose': 'Le contenu synthétique est signalé à la publication', 'tm.pub.notConnected': 'Pas encore connectés : {p}',
      'tm.meas.hookRate': 'Taux d\'accroche (lectures de 3 s / impressions) d\'au moins {n} %', 'tm.meas.er': 'Planchers d\'engagement par portée', 'tm.meas.freq': 'Fréquence au plus {a} (haut de tunnel) / {b} (milieu)', 'tm.meas.cpr': 'Remplacez une création quand le coût par résultat dépasse {x}× la médiane sur deux semaines',
      'tm.ref.weeks': 'Renouvelez les créations : haut de tunnel toutes les {a}–{b} semaines, milieu {c}–{d}, reciblage {e}–{f}', 'tm.ref.patience': 'Donnez {n} semaines à un pilier avant de le juger', 'tm.ref.show': 'Donnez {n} semaines au feuilleton', 'tm.ref.double': 'Misez sur les {n} % de publications les plus fortes',
      'tm.adopt': 'Adopter dans le Calendrier', 'tm.adopting': 'Adoption…', 'tm.adopted': 'Adopté — {n} créneaux sont dans le Calendrier et dans Plan de campagne.', 'tm.openCalendar': 'Ouvrir le Calendrier', 'tm.readopt': 'Mettre à jour le Calendrier',
      'tm.o.awareness': 'Notoriété', 'tm.o.traffic': 'Trafic vers le site', 'tm.o.leads': 'Prospects', 'tm.o.sales': 'Ventes', 'tm.o.app_installs': 'Installations d\'application', 'tm.o.engagement': 'Engagement', 'tm.o.subscriptions': 'Abonnements',
      'tm.days': 'lun,mar,mer,jeu,ven,sam,dim'
    },
    de: {
      'tm.brand.h': 'Die Marke, für die das Team plant. Ihr Kit, ihre Produkte und ihr Gedächtnis sind das Briefing; je besser das Kit, desto besser der Plan.',
      'tm.objective.h': 'Das eine Ergebnis, für das der Monat da ist. Das Team leitet daraus Säulen, Formate und den Anteil der Angebote ab.',
      'tm.goal.h': 'Eine Zahl, die der Monat erreichen soll, falls Sie eine haben: Anmeldungen, Follower, Buchungen. Der Plan richtet sein Tempo danach, und die Auswertung misst daran.',
      'tm.platforms.h': 'Die Netzwerke, für die der Monat geplant wird. Jeder Slot wird für ein Netzwerk gemacht; nur die hinzufügen, auf denen Sie veröffentlichen.',
      'tm.primary.h': 'Das wichtigste Netzwerk. Es bekommt die Hero-Slots und die ersten Posts jeder Woche.',
      'tm.followers.h': 'Ungefähr wie viele Follower Sie im Hauptnetzwerk haben. Das setzt ein realistisches Tempo und die Vergleichswerte der Auswertung.',
      'tm.start.h': 'Der erste Tag des geplanten Monats. Wählen Sie einen Montag in ein paar Tagen, damit die erste Woche produziert und geprüft werden kann.',
      'tm.prod.tier.h': 'Die Qualitätsstufe, in der das Produktionsteam rendert: Entwurf für eine günstige Vorschau des Monats, Standard zum Posten, Premium für Hero-Slots.',
      'tm.prod.twin.h': 'Ihren Zwilling als Präsentator in den Slots einsetzen, die eine Person vor der Kamera verlangen. Braucht einen fertigen Zwilling mit Einwilligung.',
      'tm.goal.ex.1.t': 'Anmeldungen',
      'tm.goal.ex.1.b': '300 Test-Anmeldungen über Instagram und TikTok in diesem Monat',
      'tm.goal.ex.2.t': 'Buchungen',
      'tm.goal.ex.2.b': '40 Beratungsbuchungen, vor allem über LinkedIn',
      'tm.goal.ex.3.t': 'Follower',
      'tm.goal.ex.3.b': 'Instagram von [aktuell] auf [Ziel] Follower bringen, mit täglichen Reels',
'tm.nav': 'Marketing-Team', 'tm.title': 'Ihr Marketing-Team', 'tm.sub': 'Neun Spezialisten planen Ihnen einen Monat ohne Briefing: Recherche, Positionierung, eine große Idee, Säulen, ein datierter Kalender in Referenz-Frequenz, Creative-Vorgaben, Veröffentlichungsregeln und Messung – jede Empfehlung mit Quelle. Ergänzen, ändern oder entfernen Sie, was Sie möchten, und übernehmen Sie den Plan in den Kalender.',
      'tm.who': 'Für wen ist das?', 'tm.who.sub': 'Eine Antwort prägt den ganzen Plan: Frequenz, Formate, Ton und Handlungsaufrufe.',
      'tm.in.company': 'Ein Unternehmen oder eine Marke', 'tm.in.company.d': 'Produkte oder Dienstleistungen zu verkaufen, eine Website, die sie erklärt.', 'tm.in.creator': 'Mich selbst, als Creator', 'tm.in.creator.d': 'Ein Publikum aufbauen und daraus Einkommen machen.', 'tm.in.agency': 'Eine Agentur, für Kunden', 'tm.in.agency.d': 'Pläne je Kundenmarke, fertig zur Präsentation.', 'tm.in.other': 'Etwas anderes', 'tm.in.other.d': 'Eine Sache, eine Community, eine Veranstaltung, ein Projekt.',
      'tm.goal': 'Was sollen die nächsten 30 Tage erreichen? (optional)', 'tm.goal.ph': 'z. B. 500 Anmeldungen, die ersten 1.000 Follower, die Frühjahrscharge ausverkaufen', 'tm.primary': 'Ihr Hauptnetzwerk', 'tm.followers': 'Follower dort heute', 'tm.saveWho': 'Speichern und das Team kennenlernen', 'tm.whoSaved': 'Gespeichert – das Team plant dafür.', 'tm.change': 'Ändern, für wen das ist',
      'tm.run': 'Team starten', 'tm.run.sub': 'Wählen Sie Marke und Netzwerke; das Team erledigt den Rest.', 'tm.brand': 'Marke', 'tm.objective': 'Ziel', 'tm.platforms': 'Netzwerke', 'tm.start': 'Erster Veröffentlichungstag', 'tm.go': 'Monat planen', 'tm.going': 'Das Team arbeitet…', 'tm.started': 'Das Team hat begonnen – die Schritte erscheinen, sobald sie fertig sind.',
      'tm.note.cost': 'Die Planung nutzt eine Textgenerierung und verbraucht keine Credits; nichts wird veröffentlicht. Bilder und Videos kosten erst, wenn Sie sie erzeugen, Slot für Slot.', 'tm.pickBrand': 'Legen Sie zuerst eine Marke an.',
      'tm.plans': 'Pläne', 'tm.empty': 'Noch keine Teampläne. Starten Sie das Team für eine Marke.', 'tm.back': 'Alle Pläne', 'tm.delete': 'Plan löschen', 'tm.confirmDelete': 'Diesen Plan löschen? Ein übernommener Kalender bleibt.', 'tm.deleted': 'Plan gelöscht', 'tm.saved': 'Gespeichert',
      'tm.st.queued': 'Wartet', 'tm.st.running': 'Arbeitet', 'tm.st.ready': 'Fertig', 'tm.st.failed': 'Fehlgeschlagen', 'tm.step.pending': 'Wartet', 'tm.step.done': 'Fertig', 'tm.failed': 'Das Team konnte diesen Plan nicht abschließen. Starten Sie es erneut.',
      'tm.role.researcher': 'Recherche', 'tm.role.strategist': 'Stratege', 'tm.role.creative_director': 'Creative Director', 'tm.role.content_lead': 'Content-Leitung', 'tm.role.media_planner': 'Mediaplaner', 'tm.role.art_director': 'Art Director', 'tm.role.community_manager': 'Community-Manager', 'tm.role.analyst': 'Analyst', 'tm.role.growth_lead': 'Wachstumsleitung',
      'tm.step.research': 'Recherche: Marke, Käufer, Kaufanlässe', 'tm.step.positioning': 'Positionierung auf einer Seite', 'tm.step.idea': 'Zehn Ideen, zwei behalten, eine pilotiert', 'tm.step.pillars': 'Inhaltssäulen und Marken-Aktivierungs-Verteilung', 'tm.step.calendar': '30-Tage-Kalender in Referenz-Frequenz', 'tm.step.specs': 'Creative-Vorgaben je Netzwerk', 'tm.step.publishing': 'Veröffentlichungsregeln', 'tm.step.measurement': 'Was wir messen und wann wir handeln', 'tm.step.refresh': 'Die Erneuerungsschleife',
      'tm.why': 'Warum', 'tm.source': 'Quelle', 'tm.offline': 'Positionierung, Ideen und Themen stammen aus dem Markenprofil und den Referenzen: Verbinden Sie unter Einstellungen einen KI-Texter für einen maßgeschneiderten Plan.', 'tm.edited': 'Von Ihnen bearbeitet',
      'tm.pos.jtbd': 'Die Aufgabe, für die der Kunde Sie engagiert', 'tm.pos.tension': 'Die Spannung', 'tm.pos.promise': 'Das Versprechen', 'tm.pos.proof': 'Belege', 'tm.pos.tone': 'Ton', 'tm.pos.ref': 'Stimmreferenz', 'tm.pos.show': 'Das Serienformat, das Ihnen gehören wird',
      'tm.idea.sub': 'Bewertet nach Unterhaltung, Markenpassung, Kulturpassung, Wiederholbarkeit, Umsetzbarkeit und verdienter Reichweite. Die besten zwei bleiben; die stärkste wird zuerst klein pilotiert.', 'tm.idea.score': 'Punkte {n}/30', 'tm.idea.keep': 'Behalten', 'tm.idea.pilot': 'Zuerst pilotieren', 'tm.idea.remove': 'Entfernen',
      'tm.pil.show': 'Die Serie', 'tm.pil.proof': 'Belege', 'tm.pil.community': 'Community', 'tm.pil.culture': 'Kultur', 'tm.pil.offer': 'Angebote', 'tm.pil.split': 'Markenaufbau {b} % · Aktivierung {a} %', 'tm.pil.remove': 'Säule entfernen',
      'tm.cal.sub': '{n} Beiträge in 30 Tagen · {p}', 'tm.cal.perWeek': '{net}: {n} pro Woche', 'tm.cal.week': 'Woche {n} · {arc}', 'tm.cal.theme': 'Thema', 'tm.cal.hook': 'Aufhänger', 'tm.cal.remove': 'Entfernen', 'tm.cal.skip': 'Überspringen', 'tm.cal.unskip': 'Wieder einplanen', 'tm.cal.stage': 'Creator-Stufe: {s} – {n} Beiträge pro Woche, {a}–{b} s',
      'tm.arc.value_promise': 'Wertversprechen', 'tm.arc.statement_of_intent': 'Absichtserklärung', 'tm.arc.question': 'Frage', 'tm.wk.announce': 'ankündigen', 'tm.wk.escalate': 'steigern', 'tm.wk.payoff': 'Auflösung',
      'tm.f.image': 'Bild', 'tm.f.video': 'Video', 'tm.f.carousel': 'Karussell', 'tm.f.story': 'Story',
      'tm.specs.hook': 'Aufhänger bis Sekunde {n} im Bild', 'tm.specs.brandsec': 'Marke bis Sekunde {n} erkennbar', 'tm.specs.video': 'Video {a}–{b} s', 'tm.specs.caption': 'Bildunterschrift {a}–{b} Zeichen (gesponsert höchstens {s})', 'tm.specs.hashtags': 'Höchstens {n} Hashtags', 'tm.specs.safe': 'Sichere Zone: oben {t} %, unten {b} %, Seiten {s} %', 'tm.specs.variants': '{a}–{b} Creatives je Anzeigengruppe',
      'tm.pub.windows': 'Veröffentlichungsfenster', 'tm.pub.stagger': 'Mindestens {n} Minuten zwischen den Netzwerken', 'tm.pub.reply': 'Antworten Sie innerhalb von {h} Std. auf Kommentare, in den ersten {w} Std.', 'tm.pub.boost': 'Bewerben Sie einen Beitrag, wenn seine Interaktion pro Reichweite das {x}-Fache Ihres Medians erreicht', 'tm.pub.disclose': 'Synthetische Inhalte werden beim Veröffentlichen gekennzeichnet', 'tm.pub.notConnected': 'Noch nicht verbunden: {p}',
      'tm.meas.hookRate': 'Hook-Rate (3-Sekunden-Wiedergaben / Impressionen) mindestens {n} %', 'tm.meas.er': 'Untergrenzen für Interaktion pro Reichweite', 'tm.meas.freq': 'Frequenz höchstens {a} (oberer Funnel) / {b} (Mitte)', 'tm.meas.cpr': 'Creative wechseln, wenn die Kosten je Ergebnis das {x}-Fache des Zwei-Wochen-Medians übersteigen',
      'tm.ref.weeks': 'Creatives erneuern: oberer Funnel alle {a}–{b} Wochen, Mitte {c}–{d}, Retargeting {e}–{f}', 'tm.ref.patience': 'Geben Sie einer Säule {n} Wochen, bevor Sie urteilen', 'tm.ref.show': 'Geben Sie der Serie {n} Wochen', 'tm.ref.double': 'Setzen Sie auf die besten {n} % der Beiträge',
      'tm.adopt': 'In den Kalender übernehmen', 'tm.adopting': 'Wird übernommen…', 'tm.adopted': 'Übernommen – {n} Slots stehen im Kalender und im Kampagnenplan.', 'tm.openCalendar': 'Kalender öffnen', 'tm.readopt': 'Kalender aktualisieren',
      'tm.o.awareness': 'Bekanntheit', 'tm.o.traffic': 'Website-Besuche', 'tm.o.leads': 'Leads', 'tm.o.sales': 'Verkäufe', 'tm.o.app_installs': 'App-Installationen', 'tm.o.engagement': 'Interaktion', 'tm.o.subscriptions': 'Abonnements',
      'tm.days': 'Mo,Di,Mi,Do,Fr,Sa,So'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });

  // The production team (POST /team/plans/{id}/production): the adopted Calendar built
  // slot by slot, a critic round on every still, a review reel per week.
  var PROD = {
    en: {
      'tm.prod.title': 'Production team', 'tm.prod.sub': 'Builds every planned slot of the adopted Calendar: stills through the Create run with a critic round (a weak one is rebuilt once), videos as directed spots, or your twin presenting when you cast one. Each finished piece waits here for your approval.',
      'tm.prod.notAdopted': 'Adopt the plan first — the production team builds the Calendar.', 'tm.prod.tier': 'Footage tier', 'tm.prod.tier.draft': 'Draft footage (cheapest)', 'tm.prod.tier.standard': 'Standard footage',
      'tm.prod.twin': 'Presenter', 'tm.prod.twin.none': 'No twin — directed video', 'tm.prod.est': '{n} items · about {c} credits ({s} stills, {v} videos)', 'tm.prod.estRetry': 'plus up to {r} credits for the critic\'s rebuilds', 'tm.prod.balance': '{b} credits left',
      'tm.prod.noVideo': '{n} video slots need a plan with video; the team will mark them and build the rest.', 'tm.prod.short': 'Not enough credits for this run: top up or build fewer weeks.', 'tm.prod.nothing': 'Every slot of this plan is built or skipped already.',
      'tm.prod.build': 'Build the visuals', 'tm.prod.again': 'Build the remaining slots', 'tm.prod.building': 'Starting…', 'tm.prod.started': 'The production team is at work.', 'tm.prod.progress': '{d} of {n} built', 'tm.prod.credits': '{c} credits used',
      'tm.prod.review': 'Review reel', 'tm.prod.week': 'Week {n}', 'tm.prod.approve': 'Approve', 'tm.prod.approveWeek': 'Approve the week', 'tm.prod.approveAll': 'Approve everything', 'tm.prod.redo': 'Redo', 'tm.prod.open': 'Open', 'tm.prod.approvedToast': 'Approved', 'tm.prod.redoToast': 'Queued again',
      'tm.prod.score': 'Score {s}', 'tm.prod.rebuilt': 'Rebuilt after the critic', 'tm.prod.critic': 'Critic',
      'tm.prod.engine.still': 'Still', 'tm.prod.engine.video': 'Video', 'tm.prod.engine.twin': 'Twin',
      'tm.prod.is.pending': 'Waiting', 'tm.prod.is.working': 'Building', 'tm.prod.is.review': 'To review', 'tm.prod.is.approved': 'Approved', 'tm.prod.is.failed': 'Not built', 'tm.prod.is.unfunded': 'Out of credits'
    },
    ro: {
      'tm.prod.title': 'Echipa de producție', 'tm.prod.sub': 'Construiește fiecare slot planificat din Calendarul adoptat: imagini prin rularea din Creează cu o rundă de critic (una slabă e refăcută o dată), video ca spoturi regizate sau geamănul tău ca prezentator când îl distribui. Fiecare piesă terminată așteaptă aici aprobarea ta.',
      'tm.prod.notAdopted': 'Adoptă mai întâi planul — echipa de producție construiește Calendarul.', 'tm.prod.tier': 'Nivel de filmare', 'tm.prod.tier.draft': 'Filmare schiță (cea mai ieftină)', 'tm.prod.tier.standard': 'Filmare standard',
      'tm.prod.twin': 'Prezentator', 'tm.prod.twin.none': 'Fără geamăn — video regizat', 'tm.prod.est': '{n} piese · circa {c} credite ({s} imagini, {v} video)', 'tm.prod.estRetry': 'plus până la {r} credite pentru refacerile criticului', 'tm.prod.balance': '{b} credite rămase',
      'tm.prod.noVideo': '{n} sloturi video au nevoie de un plan cu video; echipa le marchează și construiește restul.', 'tm.prod.short': 'Credite insuficiente pentru această rulare: alimentează sau construiește mai puține săptămâni.', 'tm.prod.nothing': 'Fiecare slot al planului e deja construit sau sărit.',
      'tm.prod.build': 'Construiește vizualurile', 'tm.prod.again': 'Construiește sloturile rămase', 'tm.prod.building': 'Pornește…', 'tm.prod.started': 'Echipa de producție lucrează.', 'tm.prod.progress': '{d} din {n} construite', 'tm.prod.credits': '{c} credite folosite',
      'tm.prod.review': 'Rola de revizuire', 'tm.prod.week': 'Săptămâna {n}', 'tm.prod.approve': 'Aprobă', 'tm.prod.approveWeek': 'Aprobă săptămâna', 'tm.prod.approveAll': 'Aprobă tot', 'tm.prod.redo': 'Refă', 'tm.prod.open': 'Deschide', 'tm.prod.approvedToast': 'Aprobat', 'tm.prod.redoToast': 'Pus din nou la coadă',
      'tm.prod.score': 'Scor {s}', 'tm.prod.rebuilt': 'Refăcut după critic', 'tm.prod.critic': 'Critic',
      'tm.prod.engine.still': 'Imagine', 'tm.prod.engine.video': 'Video', 'tm.prod.engine.twin': 'Geamăn',
      'tm.prod.is.pending': 'Așteaptă', 'tm.prod.is.working': 'Se construiește', 'tm.prod.is.review': 'De revizuit', 'tm.prod.is.approved': 'Aprobat', 'tm.prod.is.failed': 'Neconstruit', 'tm.prod.is.unfunded': 'Fără credite'
    },
    el: {
      'tm.prod.title': 'Ομάδα παραγωγής', 'tm.prod.sub': 'Χτίζει κάθε προγραμματισμένη θέση του υιοθετημένου Ημερολογίου: εικόνες μέσα από τη ροή Δημιουργίας με έναν γύρο κριτικής (μια αδύναμη ξαναχτίζεται μία φορά), βίντεο ως σκηνοθετημένα σποτ ή το δίδυμό σας ως παρουσιαστή όταν το επιλέξετε. Κάθε έτοιμο κομμάτι περιμένει εδώ την έγκρισή σας.',
      'tm.prod.notAdopted': 'Υιοθετήστε πρώτα το πλάνο — η ομάδα παραγωγής χτίζει το Ημερολόγιο.', 'tm.prod.tier': 'Βαθμίδα πλάνων', 'tm.prod.tier.draft': 'Πρόχειρα πλάνα (φθηνότερα)', 'tm.prod.tier.standard': 'Κανονικά πλάνα',
      'tm.prod.twin': 'Παρουσιαστής', 'tm.prod.twin.none': 'Χωρίς δίδυμο — σκηνοθετημένο βίντεο', 'tm.prod.est': '{n} κομμάτια · περίπου {c} μονάδες ({s} εικόνες, {v} βίντεο)', 'tm.prod.estRetry': 'συν έως {r} μονάδες για τα ξαναχτισίματα της κριτικής', 'tm.prod.balance': '{b} μονάδες διαθέσιμες',
      'tm.prod.noVideo': '{n} θέσεις βίντεο χρειάζονται πρόγραμμα με βίντεο· η ομάδα τις σημειώνει και χτίζει τις υπόλοιπες.', 'tm.prod.short': 'Δεν αρκούν οι μονάδες για αυτή την εκτέλεση: προσθέστε ή χτίστε λιγότερες εβδομάδες.', 'tm.prod.nothing': 'Κάθε θέση του πλάνου είναι ήδη χτισμένη ή παραλειμμένη.',
      'tm.prod.build': 'Χτίσιμο των οπτικών', 'tm.prod.again': 'Χτίσιμο των υπόλοιπων θέσεων', 'tm.prod.building': 'Εκκίνηση…', 'tm.prod.started': 'Η ομάδα παραγωγής εργάζεται.', 'tm.prod.progress': '{d} από {n} έτοιμα', 'tm.prod.credits': '{c} μονάδες χρησιμοποιήθηκαν',
      'tm.prod.review': 'Ρολό ελέγχου', 'tm.prod.week': 'Εβδομάδα {n}', 'tm.prod.approve': 'Έγκριση', 'tm.prod.approveWeek': 'Έγκριση εβδομάδας', 'tm.prod.approveAll': 'Έγκριση όλων', 'tm.prod.redo': 'Ξανά', 'tm.prod.open': 'Άνοιγμα', 'tm.prod.approvedToast': 'Εγκρίθηκε', 'tm.prod.redoToast': 'Μπήκε ξανά στην ουρά',
      'tm.prod.score': 'Βαθμολογία {s}', 'tm.prod.rebuilt': 'Ξαναχτίστηκε μετά την κριτική', 'tm.prod.critic': 'Κριτική',
      'tm.prod.engine.still': 'Εικόνα', 'tm.prod.engine.video': 'Βίντεο', 'tm.prod.engine.twin': 'Δίδυμο',
      'tm.prod.is.pending': 'Σε αναμονή', 'tm.prod.is.working': 'Χτίζεται', 'tm.prod.is.review': 'Για έλεγχο', 'tm.prod.is.approved': 'Εγκρίθηκε', 'tm.prod.is.failed': 'Δεν χτίστηκε', 'tm.prod.is.unfunded': 'Χωρίς μονάδες'
    },
    fr: {
      'tm.prod.title': 'Équipe de production', 'tm.prod.sub': 'Construit chaque créneau planifié du Calendrier adopté : les visuels fixes par le parcours Créer avec un tour de critique (un faible est refait une fois), les vidéos comme spots réalisés, ou votre jumeau en présentateur quand vous le distribuez. Chaque pièce terminée attend ici votre approbation.',
      'tm.prod.notAdopted': 'Adoptez d\'abord le plan — l\'équipe de production construit le Calendrier.', 'tm.prod.tier': 'Qualité des plans', 'tm.prod.tier.draft': 'Plans brouillon (le moins cher)', 'tm.prod.tier.standard': 'Plans standard',
      'tm.prod.twin': 'Présentateur', 'tm.prod.twin.none': 'Sans jumeau — vidéo réalisée', 'tm.prod.est': '{n} pièces · environ {c} crédits ({s} visuels, {v} vidéos)', 'tm.prod.estRetry': 'plus jusqu\'à {r} crédits pour les reprises de la critique', 'tm.prod.balance': '{b} crédits restants',
      'tm.prod.noVideo': '{n} créneaux vidéo demandent une offre avec vidéo ; l\'équipe les marque et construit le reste.', 'tm.prod.short': 'Crédits insuffisants pour ce lancement : rechargez ou construisez moins de semaines.', 'tm.prod.nothing': 'Chaque créneau de ce plan est déjà construit ou ignoré.',
      'tm.prod.build': 'Construire les visuels', 'tm.prod.again': 'Construire les créneaux restants', 'tm.prod.building': 'Démarrage…', 'tm.prod.started': 'L\'équipe de production est au travail.', 'tm.prod.progress': '{d} sur {n} construits', 'tm.prod.credits': '{c} crédits utilisés',
      'tm.prod.review': 'Bobine de revue', 'tm.prod.week': 'Semaine {n}', 'tm.prod.approve': 'Approuver', 'tm.prod.approveWeek': 'Approuver la semaine', 'tm.prod.approveAll': 'Tout approuver', 'tm.prod.redo': 'Refaire', 'tm.prod.open': 'Ouvrir', 'tm.prod.approvedToast': 'Approuvé', 'tm.prod.redoToast': 'Remis en file',
      'tm.prod.score': 'Score {s}', 'tm.prod.rebuilt': 'Refait après la critique', 'tm.prod.critic': 'Critique',
      'tm.prod.engine.still': 'Visuel', 'tm.prod.engine.video': 'Vidéo', 'tm.prod.engine.twin': 'Jumeau',
      'tm.prod.is.pending': 'En attente', 'tm.prod.is.working': 'En construction', 'tm.prod.is.review': 'À revoir', 'tm.prod.is.approved': 'Approuvé', 'tm.prod.is.failed': 'Non construit', 'tm.prod.is.unfunded': 'Plus de crédits'
    },
    de: {
      'tm.prod.title': 'Produktionsteam', 'tm.prod.sub': 'Baut jeden geplanten Slot des übernommenen Kalenders: Stills über den Erstellen-Lauf mit einer Kritikrunde (ein schwaches wird einmal neu gebaut), Videos als inszenierte Spots oder Ihr Zwilling als Präsentator, wenn Sie ihn besetzen. Jedes fertige Stück wartet hier auf Ihre Freigabe.',
      'tm.prod.notAdopted': 'Übernehmen Sie zuerst den Plan – das Produktionsteam baut den Kalender.', 'tm.prod.tier': 'Footage-Stufe', 'tm.prod.tier.draft': 'Entwurfs-Footage (am günstigsten)', 'tm.prod.tier.standard': 'Standard-Footage',
      'tm.prod.twin': 'Präsentator', 'tm.prod.twin.none': 'Kein Zwilling – inszeniertes Video', 'tm.prod.est': '{n} Stücke · etwa {c} Credits ({s} Stills, {v} Videos)', 'tm.prod.estRetry': 'plus bis zu {r} Credits für die Neubauten der Kritik', 'tm.prod.balance': '{b} Credits übrig',
      'tm.prod.noVideo': '{n} Video-Slots brauchen einen Tarif mit Video; das Team markiert sie und baut den Rest.', 'tm.prod.short': 'Nicht genug Credits für diesen Lauf: aufladen oder weniger Wochen bauen.', 'tm.prod.nothing': 'Jeder Slot dieses Plans ist bereits gebaut oder übersprungen.',
      'tm.prod.build': 'Visuals bauen', 'tm.prod.again': 'Restliche Slots bauen', 'tm.prod.building': 'Startet…', 'tm.prod.started': 'Das Produktionsteam arbeitet.', 'tm.prod.progress': '{d} von {n} gebaut', 'tm.prod.credits': '{c} Credits verbraucht',
      'tm.prod.review': 'Review-Rolle', 'tm.prod.week': 'Woche {n}', 'tm.prod.approve': 'Freigeben', 'tm.prod.approveWeek': 'Woche freigeben', 'tm.prod.approveAll': 'Alles freigeben', 'tm.prod.redo': 'Neu bauen', 'tm.prod.open': 'Öffnen', 'tm.prod.approvedToast': 'Freigegeben', 'tm.prod.redoToast': 'Wieder eingereiht',
      'tm.prod.score': 'Score {s}', 'tm.prod.rebuilt': 'Nach der Kritik neu gebaut', 'tm.prod.critic': 'Kritik',
      'tm.prod.engine.still': 'Still', 'tm.prod.engine.video': 'Video', 'tm.prod.engine.twin': 'Zwilling',
      'tm.prod.is.pending': 'Wartet', 'tm.prod.is.working': 'Wird gebaut', 'tm.prod.is.review': 'Zur Freigabe', 'tm.prod.is.approved': 'Freigegeben', 'tm.prod.is.failed': 'Nicht gebaut', 'tm.prod.is.unfunded': 'Keine Credits'
    }
  };
  Object.keys(PROD).forEach(function (l) { AP.i18n.add(l, PROD[l]); });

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
  function lbl(key, input) {
    var lab = h('label', { cls: 'tm-lbl', text: T(key) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key)) : null;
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
  function iso(d) { return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }
  function dayLabel(s) {
    var d = new Date(s + 'T12:00:00');
    try { return d.toLocaleDateString(AP.i18n.locale && AP.i18n.locale() || undefined, { weekday: 'short', day: 'numeric', month: 'short' }); }
    catch (_) { return s; }
  }
  function pct(x) { return Math.round(Number(x || 0) * 100); }
  var NET = { meta: 'Instagram / Facebook', tiktok: 'TikTok', google: 'Google / YouTube', linkedin: 'LinkedIn', x: 'X', reddit: 'Reddit', amazon: 'Amazon' };
  var NETS = ['meta', 'tiktok', 'google', 'linkedin', 'x', 'reddit'];
  var INTENTS = ['company', 'creator', 'agency', 'other'];
  var OBJECTIVES = ['awareness', 'traffic', 'leads', 'sales', 'subscriptions', 'engagement', 'app_installs'];
  var STEPS = ['research', 'positioning', 'idea', 'pillars', 'calendar', 'specs', 'publishing', 'measurement', 'refresh'];

  // AdPilot Glass, both themes: theme tokens only (studio.html :root). Cards are glass; the
  // step feed and the calendar rows are glass too; the accent is a fill, accent text is --accent2.
  if (!document.getElementById('tm-css')) {
    document.head.appendChild(h('style', { id: 'tm-css', text:
      '.tm{max-width:none}.tm-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px}' +
      '.tm-head h1{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.02em;margin-right:auto;min-width:0;overflow-wrap:anywhere}' +
      '.tm>.tm-sub{color:var(--ink);font-size:13.5px;max-width:760px;margin:-6px 0 14px}' +
      '.tm-card{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-card);padding:20px 22px;margin-bottom:18px;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '.tm-card h2{font-family:var(--fd);font-size:16px;font-weight:700;margin-bottom:8px;position:relative;padding-bottom:9px}' +
      '.tm-card h2::after{content:"";position:absolute;left:0;bottom:0;width:26px;height:3px;border-radius:2px;background:linear-gradient(90deg,var(--accent),var(--clay))}' +
      '.tm-sub{font-size:12.5px;color:var(--muted)}.tm-note{font-size:12px;color:var(--muted);margin-top:6px}' +
      '.tm-lbl{display:block;font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:12px 0 5px}' +
      '.tm .inp{font-size:13.5px}.tm select.inp{padding-right:30px}.tm textarea.inp{min-height:56px;resize:vertical}.tm input[type=checkbox]{accent-color:var(--accent)}' +
      '.tm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0 14px}' +
      '.tm-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.tm-chk{display:inline-flex;align-items:center;gap:6px;font-size:13px;min-height:32px;margin:2px 12px 2px 0}' +
      '.tm .btn.sm{padding:6px 12px;font-size:12.5px;min-height:34px}' +
      '.tm-who{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin-top:8px}' +
      '.tm-opt{text-align:left;font-family:var(--fb);color:var(--ink);background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;cursor:pointer;box-shadow:var(--shadow-btn);transition:border-color var(--speed) var(--ease),transform .2s var(--ease)}' +
      '.tm-opt:hover{border-color:var(--accent-line);transform:translateY(-1px)}.tm-opt:focus-visible{outline:2px solid var(--focus);outline-offset:2px}' +
      '.tm-opt.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}.tm-opt b{display:block;font-family:var(--fd);font-size:14.5px;margin-bottom:4px}' +
      '.tm-tag{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;padding:3px 7px;border-radius:999px;background:var(--wash);color:var(--muted);white-space:nowrap}' +
      '.tm-tag.ready,.tm-tag.done,.tm-tag.keep{background:var(--ok-soft);color:var(--ok-ink)}.tm-tag.running,.tm-tag.queued,.tm-tag.pilot{background:var(--accent-soft);color:var(--accent2)}' +
      '.tm-tag.failed{background:var(--bad-soft);color:var(--bad-ink)}.tm-tag.skipped{background:transparent;color:var(--muted);box-shadow:inset 0 0 0 1px var(--line2)}' +
      '.tm-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}' +
      '.tm-item{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;text-align:left;cursor:pointer;font-family:var(--fb);color:var(--ink);box-shadow:var(--shadow-btn);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '.tm-item:hover{border-color:var(--accent-line)}.tm-item b{display:block;font-family:var(--fd);font-size:14.5px;margin-bottom:4px;overflow-wrap:anywhere}' +
      '.tm-feed{display:grid;gap:8px}.tm-step{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:0 12px;align-items:start;padding:10px 12px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}' +
      '.tm-step .n{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-family:var(--fm);font-size:11px;font-weight:700;background:var(--wash);color:var(--muted)}' +
      '.tm-step.done .n{background:var(--solid);color:var(--on-solid)}.tm-step .role{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}' +
      '.tm-step .t{font-weight:600;font-size:13.5px}.tm-step .s{font-size:12.5px;color:var(--muted);margin-top:2px}' +
      '.tm-why{margin-top:8px;font-size:12px;color:var(--muted)}.tm-why summary{cursor:pointer;color:var(--accent2);font-weight:600}.tm-why li{margin:4px 0 0 16px}.tm-why i{font-style:normal;color:var(--muted)}' +
      '.tm-kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px 18px}.tm-kv .k{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);margin-bottom:3px}' +
      '.tm-idea{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0 12px;padding:10px 0;border-top:1px solid var(--line)}.tm-idea:first-child{border-top:0}.tm-idea b{font-family:var(--fd);font-size:14px}' +
      '.tm-bars{display:grid;gap:8px}.tm-bar{display:grid;grid-template-columns:150px minmax(0,1fr) 44px auto;gap:10px;align-items:center;font-size:13px}.tm-bar .rail{height:8px;border-radius:999px;background:var(--wash);overflow:hidden}.tm-bar .fill{height:100%;background:var(--accent);border-radius:999px}' +
      '.tm-bar .pc{font-family:var(--fm);font-size:12px;text-align:right}.tm-bar .d{grid-column:2/-1;font-size:12px;color:var(--muted);margin-top:-4px}' +
      '.tm-week{font-family:var(--fm);font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);margin:14px 0 4px}' +
      '.tm-slot{display:grid;grid-template-columns:120px minmax(0,1fr) auto;gap:0 14px;padding:12px 0;border-top:1px solid var(--line)}.tm-slot.skipped>div:not(.acts){opacity:.62}' +
      '.tm-slot .d{font-family:var(--fm);font-size:12px;font-weight:700}.tm-slot .meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:6px}.tm-slot .f .inp{margin-top:6px}' +
      '.tm-slot .acts{display:flex;flex-direction:column;gap:6px}' +
      '.tm-ul{margin:0;padding-left:18px;font-size:13px}.tm-ul li{margin:4px 0}' +
      '.tm-prod-opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 14px}.tm-prod-est{margin-top:12px;font-size:13.5px}.tm-prod-est b{font-family:var(--fd)}' +
      '.tm-prog{height:8px;border-radius:999px;background:var(--wash);overflow:hidden;margin:10px 0 4px}.tm-prog .fill{height:100%;background:var(--accent);border-radius:999px;transition:width .4s var(--ease)}' +
      '.tm-reel{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin-top:8px}' +
      '.tm-piece{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);overflow:hidden;display:flex;flex-direction:column;box-shadow:var(--shadow-btn)}.tm-piece.approved{border-color:var(--ok-ink)}' +
      '.tm-piece .pic{aspect-ratio:1/1;background:var(--wash);display:grid;place-items:center;overflow:hidden}.tm-piece .pic img{width:100%;height:100%;object-fit:cover;display:block}.tm-piece .pic .ph{font-family:var(--fm);font-size:11px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}' +
      '.tm-piece .body{padding:10px 12px;display:grid;gap:6px;font-size:12.5px}.tm-piece .hl{font-weight:600;font-size:13px;overflow-wrap:anywhere}.tm-piece .tm-note{margin-top:0}.tm-piece .acts{display:flex;gap:6px;flex-wrap:wrap;margin-top:2px}' +
      '.tm-empty{border:1px dashed var(--line2);border-radius:var(--r-card);padding:32px 16px;text-align:center;color:var(--ink);font-size:13.5px;background-color:var(--panel);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '@media (max-width:640px){.tm-slot,.tm-step,.tm-idea{grid-template-columns:minmax(0,1fr)}.tm-slot .acts{flex-direction:row;flex-wrap:wrap;margin-top:8px}.tm-bar{grid-template-columns:minmax(0,1fr) 44px auto}.tm-bar .rail{grid-column:1/-1}' +
      '.tm-head h1{font-size:20px;flex:1 1 100%;order:-1}.tm-card{padding:16px 14px}.tm-step .n{display:none}.tm-reel{grid-template-columns:repeat(2,minmax(0,1fr))}}' }));
  }

  var S = { root: null, mode: 'list', plan: null, brands: null, profile: null, timer: null, intent: null, prod: null, prodTimer: null };
  function api(p, o) { return AP.api(p, o); }
  async function brands() { if (!S.brands) S.brands = (await api('/brands', { quiet: true })) || []; return S.brands; }
  async function profile() { if (!S.profile) { try { S.profile = (await api('/team/profile', { quiet: true })) || {}; } catch (e) { S.profile = {}; } } return S.profile; }
  function stopPoll() { if (S.timer) { clearInterval(S.timer); S.timer = null; } }

  function whyBox(list) {
    if (!list || !list.length) return null;
    var ul = h('ul', {});
    list.forEach(function (w) { ul.appendChild(h('li', {}, [(w.text || '') + ' ', h('i', { text: '— ' + T('tm.source') + ': ' + (w.source || '') + (w.date ? ', ' + w.date : '') })])); });
    return h('details', { cls: 'tm-why' }, [h('summary', { text: T('tm.why') + ' (' + list.length + ')' }), ul]);
  }

  // ---- the entry question ----
  function whoCard(p, onDone) {
    var card = h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.who') }), h('div', { cls: 'tm-sub', text: T('tm.who.sub') })]);
    var intent = p.intent || null;
    var grid = h('div', { cls: 'tm-who' });
    var extra = h('div', { cls: 'tm-grid' });
    var primary = select(NETS.map(function (n) { return { id: n, label: NET[n] }; }), p.primary_platform || 'tiktok');
    var followers = h('input', { cls: 'inp', type: 'number', min: 0, step: 1, value: (p.followers || {})[p.primary_platform || 'tiktok'] || 0 });
    primary.addEventListener('change', function () { followers.value = (p.followers || {})[primary.value] || 0; });
    function paint() {
      [].forEach.call(grid.children, function (b) { b.className = 'tm-opt' + (b.getAttribute('data-id') === intent ? ' on' : ''); });
      clear(extra);
      if (intent === 'creator') { extra.appendChild(lbl('tm.primary', primary)); extra.appendChild(lbl('tm.followers', followers)); }
    }
    INTENTS.forEach(function (i) {
      grid.appendChild(h('button', { cls: 'tm-opt', type: 'button', 'data-id': i, onclick: function () { intent = i; paint(); } },
        [h('b', { text: T('tm.in.' + i) }), h('div', { cls: 'tm-sub', text: T('tm.in.' + i + '.d') })]));
    });
    var goal = h('textarea', { cls: 'inp', maxlength: 300, placeholder: T('tm.goal.ph'), value: p.goal || '' });
    var save = h('button', { cls: 'btn pri', type: 'button', text: T('tm.saveWho'), onclick: async function () {
      if (!intent) return;
      var body = { intent: intent, goal: goal.value.trim() || null };
      if (intent === 'creator') { body.primary_platform = primary.value; var f = {}; f[primary.value] = Math.max(0, parseInt(followers.value, 10) || 0); body.followers = f; }
      save.disabled = true;
      try { S.profile = await api('/team/profile', { method: 'PUT', body: body }); AP.toast(T('tm.whoSaved')); onDone(); } catch (e) { /* toasted */ } finally { save.disabled = false; }
    } });
    paint();
    card.appendChild(grid); card.appendChild(extra); card.appendChild(lbl('tm.goal', goal));
    card.appendChild(h('div', { cls: 'tm-row', style: 'margin-top:12px' }, [save]));
    return card;
  }

  // ---- list + run form ----
  async function drawList() {
    stopPoll();
    var root = S.root; clear(root);
    var wrap = h('div', { cls: 'tm' }); root.appendChild(wrap);
    wrap.appendChild(h('div', { cls: 'tm-head' }, [h('h1', { text: T('tm.title') })]));
    wrap.appendChild(h('div', { cls: 'tm-sub', text: T('tm.sub') }));
    var p = await profile();
    if (!p.intent || S.mode === 'who') { wrap.appendChild(whoCard(p, function () { S.mode = 'list'; drawList(); })); if (!p.intent) return; }
    else {
      wrap.appendChild(h('div', { cls: 'tm-row', style: 'margin-bottom:12px' }, [h('span', { cls: 'tm-tag ready', text: T('tm.in.' + p.intent) }),
        p.goal ? h('span', { cls: 'tm-sub', text: p.goal }) : null,
        h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.change'), onclick: function () { S.mode = 'who'; drawList(); } })]));
      wrap.appendChild(await runForm(p));
    }
    var list = h('div', { cls: 'tm-list' }); wrap.appendChild(h('h2', { cls: 'tm-week', text: T('tm.plans') })); wrap.appendChild(list);
    var data;
    try { data = await api('/team/plans', { quiet: true }); } catch (e) { data = { plans: [] }; }
    var plans = (data && data.plans) || [];
    if (!plans.length) { list.appendChild(h('div', { cls: 'tm-empty', style: 'grid-column:1/-1', text: T('tm.empty') })); return; }
    plans.forEach(function (x) {
      list.appendChild(h('button', { cls: 'tm-item', type: 'button', onclick: function () { open(x.id); } }, [
        h('b', { text: (x.brand || '') + ' · ' + T('tm.o.' + x.objective) }),
        h('div', { cls: 'tm-sub', text: (x.platforms || []).map(function (n) { return NET[n] || n; }).join(', ') }),
        h('div', { cls: 'tm-row', style: 'margin-top:6px' }, [h('span', { cls: 'tm-tag ' + x.status, text: T('tm.st.' + x.status) }),
          h('span', { cls: 'tm-tag', text: x.done + '/' + STEPS.length }), x.slots ? h('span', { cls: 'tm-tag', text: String(x.slots) }) : null])]));
    });
  }

  async function runForm(p) {
    var bs;
    try { bs = await brands(); } catch (e) { return h('div', { cls: 'tm-card', text: e.message }); }
    if (!bs.length) return h('div', { cls: 'tm-card', text: T('tm.pickBrand') });
    var f = {};
    f.brand = select(bs.map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), bs[0].slug);
    f.objective = select(OBJECTIVES.map(function (o) { return { id: o, label: T('tm.o.' + o) }; }), p.intent === 'creator' ? 'engagement' : 'awareness');
    f.start = h('input', { cls: 'inp', type: 'date', value: iso(new Date(Date.now() + 864e5)) });
    var nets = h('div', {});
    var def = p.intent === 'creator' ? [p.primary_platform || 'tiktok', 'meta'] : ['meta', 'tiktok'];
    NETS.forEach(function (n) { nets.appendChild(h('label', { cls: 'tm-chk' }, [h('input', { type: 'checkbox', value: n, checked: def.indexOf(n) >= 0 }), NET[n]])); });
    var go = h('button', { cls: 'btn pri', type: 'button', text: T('tm.go') });
    go.addEventListener('click', async function () {
      var platforms = [].map.call(nets.querySelectorAll('input:checked'), function (c) { return c.value; }).slice(0, 4);
      var body = { brand: f.brand.value, objective: f.objective.value, platforms: platforms.length ? platforms : ['meta'], start: f.start.value || null };
      go.disabled = true; go.textContent = T('tm.going');
      try { var rec = await api('/team/run', { method: 'POST', body: body }); AP.toast(T('tm.started')); S.plan = rec; S.mode = 'plan'; drawPlan(); poll(); }
      catch (e) { /* toasted */ } finally { go.disabled = false; go.textContent = T('tm.go'); }
    });
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.run') }), h('div', { cls: 'tm-sub', text: T('tm.run.sub') }),
      h('div', { cls: 'tm-grid' }, [lbl('tm.brand', f.brand), lbl('tm.objective', f.objective), lbl('tm.start', f.start)]),
      lbl('tm.platforms', nets), h('div', { cls: 'tm-note', text: T('tm.note.cost') }), h('div', { cls: 'tm-row', style: 'margin-top:12px' }, [go])]);
  }

  // ---- one plan ----
  async function open(id) {
    try { S.plan = await api('/team/plans/' + enc(id)); } catch (e) { S.mode = 'list'; drawList(); return; }
    S.mode = 'plan'; drawPlan();
    if (S.plan.status === 'queued' || S.plan.status === 'running') poll();
  }
  function poll() {
    stopPoll();
    S.timer = setInterval(async function () {
      if (!S.plan || S.mode !== 'plan') { stopPoll(); return; }
      try {
        var p = await api('/team/plans/' + enc(S.plan.id), { quiet: true });
        var before = (S.plan.steps || []).filter(function (s) { return s.status === 'done'; }).length;
        var after = (p.steps || []).filter(function (s) { return s.status === 'done'; }).length;
        var changed = after !== before || p.status !== S.plan.status;
        S.plan = p;
        if (changed) drawPlan();
        if (p.status === 'ready' || p.status === 'failed') stopPoll();
      } catch (e) { stopPoll(); }
    }, 2500);
  }
  async function patch(body) {
    var r = await api('/team/plans/' + enc(S.plan.id), { method: 'PATCH', body: body, quiet: true });
    S.plan = r; return r;
  }

  function drawPlan() {
    var root = S.root; clear(root);
    var p = S.plan;
    var wrap = h('div', { cls: 'tm' }); root.appendChild(wrap);
    wrap.appendChild(h('div', { cls: 'tm-head' }, [
      h('button', { cls: 'btn ghost sm', type: 'button', text: '← ' + T('tm.back'), onclick: function () { stopPoll(); stopProdPoll(); S.mode = 'list'; S.plan = null; drawList(); } }),
      h('h1', { text: (p.brand || '') + ' · ' + T('tm.o.' + (p.objective || 'awareness')) }),
      h('span', { cls: 'tm-tag ' + (p.status || 'queued'), text: T('tm.st.' + (p.status || 'queued')) }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.delete'), onclick: async function () {
        if (!window.confirm(T('tm.confirmDelete'))) return;
        try { await api('/team/plans/' + enc(p.id), { method: 'DELETE' }); AP.toast(T('tm.deleted')); stopPoll(); S.mode = 'list'; S.plan = null; drawList(); } catch (e) { /* toasted */ }
      } })]));
    // the team feed
    var feed = h('div', { cls: 'tm-feed' });
    (p.steps || []).forEach(function (st, i) {
      var sec = p[st.key] || {};
      var row = h('div', { cls: 'tm-step ' + st.status }, [h('div', { cls: 'n', text: String(i + 1) }),
        h('div', {}, [h('div', { cls: 'role', text: T('tm.role.' + st.role) }), h('div', { cls: 't', text: T('tm.step.' + st.key) }),
          st.status === 'done' ? h('div', { cls: 's', text: summaryOf(st.key, sec) }) : null]),
        h('span', { cls: 'tm-tag ' + (st.status === 'done' ? 'done' : ''), text: T(st.status === 'done' ? 'tm.step.done' : 'tm.step.pending') })]);
      feed.appendChild(row);
    });
    var top = h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.title') }), feed]);
    if (p.status === 'failed') top.appendChild(h('div', { cls: 'tm-note', text: p.error || T('tm.failed') }));
    if (p.status === 'ready' && p.source === 'offline') top.appendChild(h('div', { cls: 'tm-note', text: T('tm.offline') }));
    if (p.edited) top.appendChild(h('div', { cls: 'tm-note', text: T('tm.edited') }));
    wrap.appendChild(top);
    if (p.positioning) wrap.appendChild(positioningCard(p));
    if (p.idea) wrap.appendChild(ideaCard(p));
    if (p.pillars) wrap.appendChild(pillarCard(p));
    if (p.calendar) wrap.appendChild(calendarCard(p));
    if (p.calendar && p.status === 'ready') wrap.appendChild(productionCard(p));
    if (p.specs) wrap.appendChild(specsCard(p));
    if (p.publishing) wrap.appendChild(publishingCard(p));
    if (p.measurement) wrap.appendChild(measurementCard(p));
    if (p.refresh) wrap.appendChild(refreshCard(p));
  }

  function summaryOf(key, sec) {
    if (key === 'research') return (sec.entry_points || []).slice(0, 2).join(' · ');
    if (key === 'positioning') return sec.promise || '';
    if (key === 'idea') return ((sec.ideas || []).filter(function (i) { return i.keep; }).map(function (i) { return i.title; })).join(' · ');
    if (key === 'pillars') return (sec.pillars || []).map(function (r) { return T('tm.pil.' + r.key) + ' ' + r.share + ' %'; }).join(' · ');
    if (key === 'calendar') return T('tm.cal.sub', { n: (sec.slots || []).length, p: Object.keys(sec.per_week || {}).map(function (n) { return T('tm.cal.perWeek', { net: NET[n] || n, n: sec.per_week[n] }); }).join(', ') });
    if (key === 'specs') return Object.keys(sec.platforms || {}).map(function (n) { return NET[n] || n; }).join(', ');
    if (key === 'publishing') return T('tm.pub.reply', { h: sec.reply_within_hours, w: sec.reply_window_hours });
    if (key === 'measurement') return T('tm.meas.hookRate', { n: pct(sec.hook_rate_min) });
    if (key === 'refresh') return T('tm.ref.show', { n: sec.show_patience_weeks });
    return '';
  }

  function editable(field, value, cap) {
    var inp = h('textarea', { cls: 'inp', maxlength: cap || 300, value: value || '' });
    var timer = null;
    inp.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(async function () { var b = { positioning: {} }; b.positioning[field] = inp.value; try { await patch(b); AP.toast(T('tm.saved')); } catch (e) { /* toasted */ } }, 600);
    });
    return inp;
  }
  function positioningCard(p) {
    var pos = p.positioning, ro = p.status !== 'ready';
    function kv(key, field, cap) { return h('div', {}, [h('div', { cls: 'k', text: T(key) }), ro ? h('div', { text: pos[field] || '' }) : editable(field, pos[field], cap)]); }
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.positioning') }),
      h('div', { cls: 'tm-kv' }, [kv('tm.pos.jtbd', 'job_to_be_done'), kv('tm.pos.tension', 'tension'), kv('tm.pos.promise', 'promise'), kv('tm.pos.show', 'show_format'), kv('tm.pos.tone', 'tone', 200),
        h('div', {}, [h('div', { cls: 'k', text: T('tm.pos.ref') }), h('div', { text: pos.reference || '' })]),
        h('div', {}, [h('div', { cls: 'k', text: T('tm.pos.proof') }), h('ul', { cls: 'tm-ul' }, (pos.proof_points || []).map(function (x) { return h('li', { text: x }); }))])]),
      whyBox(pos.why)]);
  }
  function ideaCard(p) {
    var host = h('div', {});
    (p.idea.ideas || []).forEach(function (i) {
      host.appendChild(h('div', { cls: 'tm-idea' }, [h('div', {}, [h('b', { text: i.title }), h('div', { cls: 'tm-sub', text: i.description }),
        h('div', { cls: 'tm-row', style: 'margin-top:4px' }, [h('span', { cls: 'tm-tag', text: T('tm.idea.score', { n: i.score }) }), i.keep ? h('span', { cls: 'tm-tag keep', text: T('tm.idea.keep') }) : null, i.pilot ? h('span', { cls: 'tm-tag pilot', text: T('tm.idea.pilot') }) : null])]),
        p.status === 'ready' ? h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.idea.remove'), onclick: async function () { try { await patch({ drop_ideas: [i.title] }); drawPlan(); } catch (e) { /* toasted */ } } }) : null]));
    });
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.idea') }), h('div', { cls: 'tm-sub', text: T('tm.idea.sub') }), host, whyBox(p.idea.why)]);
  }
  function pillarCard(p) {
    var rows = p.pillars.pillars || [], split = p.pillars.split || {};
    var bars = h('div', { cls: 'tm-bars' });
    rows.forEach(function (r) {
      var fill = h('div', { cls: 'fill' }); fill.style.width = Math.max(2, r.share) + '%';
      bars.appendChild(h('div', { cls: 'tm-bar' }, [h('div', { text: T('tm.pil.' + r.key) }), h('div', { cls: 'rail' }, [fill]), h('div', { cls: 'pc', text: r.share + ' %' }),
        p.status === 'ready' && rows.length > 2 ? h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.pil.remove'), onclick: async function () { try { await patch({ drop_pillars: [r.key] }); drawPlan(); } catch (e) { /* toasted */ } } }) : h('span', {}),
        h('div', { cls: 'd', text: r.description || '' })]));
    });
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.pillars') }), h('div', { cls: 'tm-sub', text: T('tm.pil.split', { b: split.brand, a: split.activation }) }), bars, whyBox(p.pillars.why)]);
  }
  function calendarCard(p) {
    var cal = p.calendar, slots = cal.slots || [];
    var card = h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.calendar') }),
      h('div', { cls: 'tm-sub', text: T('tm.cal.sub', { n: slots.length, p: Object.keys(cal.per_week || {}).map(function (n) { return T('tm.cal.perWeek', { net: NET[n] || n, n: cal.per_week[n] }); }).join(', ') }) })]);
    if (cal.stage) card.appendChild(h('div', { cls: 'tm-note', text: T('tm.cal.stage', { s: cal.stage.key, n: cal.stage.posts_per_week, a: cal.stage.seconds[0], b: cal.stage.seconds[1] }) }));
    if (cal.summary) card.appendChild(h('p', { style: 'margin-top:8px;font-size:14px', text: cal.summary }));
    var start = new Date(cal.start + 'T12:00:00'), lastWeek = -1, host = h('div', {});
    slots.forEach(function (s) {
      var wk = Math.floor((new Date(s.date + 'T12:00:00') - start) / 864e5 / 7);
      if (wk !== lastWeek) { host.appendChild(h('div', { cls: 'tm-week', text: T('tm.cal.week', { n: wk + 1, arc: T('tm.wk.' + (s.arc || 'escalate')) }) })); lastWeek = wk; }
      host.appendChild(slotRow(p, s));
    });
    card.appendChild(host);
    if (p.status === 'ready') {
      var adopt = h('button', { cls: 'btn pri', type: 'button', text: T(p.planner_id ? 'tm.readopt' : 'tm.adopt') });
      adopt.addEventListener('click', async function () {
        adopt.disabled = true; adopt.textContent = T('tm.adopting');
        try { var r = await api('/team/plans/' + enc(p.id) + '/adopt', { method: 'POST' }); p.planner_id = r.planner_id; AP.toast(T('tm.adopted', { n: r.slots })); drawPlan(); }
        catch (e) { /* toasted */ } finally { adopt.disabled = false; adopt.textContent = T('tm.adopt'); }
      });
      var acts = h('div', { cls: 'tm-row', style: 'margin-top:14px' }, [adopt]);
      if (p.planner_id) acts.appendChild(h('button', { cls: 'btn ghost', type: 'button', text: T('tm.openCalendar'), onclick: function () { if (window.switchView) window.switchView('ext-calendar'); } }));
      card.appendChild(acts);
    }
    card.appendChild(whyBox(cal.why));
    return card;
  }
  function slotRow(p, s) {
    var ro = p.status !== 'ready';
    var row = h('div', { cls: 'tm-slot' + (s.status === 'skipped' ? ' skipped' : ''), 'data-sid': s.sid });
    var left = h('div', {}, [h('div', { cls: 'd', text: dayLabel(s.date) + (s.time ? ' · ' + s.time : '') }), h('div', { cls: 'tm-sub', text: NET[s.platform] || s.platform })]);
    var meta = h('div', { cls: 'meta' }, [h('span', { cls: 'tm-tag', text: T('tm.f.' + (s.format || 'image')) }), h('span', { cls: 'tm-tag', text: T('tm.pil.' + (s.pillar || 'show')) }),
      h('span', { cls: 'tm-tag', text: T('tm.arc.' + (s.archetype || 'question')) }), s.status === 'skipped' ? h('span', { cls: 'tm-tag skipped', text: T('tm.cal.skip') }) : null]);
    var theme = h('input', { cls: 'inp', value: s.theme || '', maxlength: 300, 'aria-label': T('tm.cal.theme'), placeholder: T('tm.cal.theme'), disabled: ro });
    var hook = h('input', { cls: 'inp', value: s.hook || '', maxlength: 300, 'aria-label': T('tm.cal.hook'), placeholder: T('tm.cal.hook'), disabled: ro });
    var timer = null;
    function save(ch) { clearTimeout(timer); timer = setTimeout(async function () { var b = { slots: {} }; b.slots[s.sid] = ch; try { await patch(b); AP.toast(T('tm.saved')); } catch (e) { /* toasted */ } }, 600); }
    theme.addEventListener('input', function () { save({ theme: theme.value }); });
    hook.addEventListener('input', function () { save({ hook: hook.value }); });
    var acts = h('div', { cls: 'acts' });
    if (!ro) {
      acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T(s.status === 'skipped' ? 'tm.cal.unskip' : 'tm.cal.skip'), onclick: async function () {
        var b = { slots: {} }; b.slots[s.sid] = { status: s.status === 'skipped' ? 'planned' : 'skipped' }; try { await patch(b); drawPlan(); } catch (e) { /* toasted */ } } }));
      acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.cal.remove'), onclick: async function () { try { await patch({ drop_slots: [s.sid] }); drawPlan(); } catch (e) { /* toasted */ } } }));
    }
    row.appendChild(left); row.appendChild(h('div', { cls: 'f' }, [meta, theme, hook])); row.appendChild(acts);
    return row;
  }

  // ---- the production team -------------------------------------------------------
  function stopProdPoll() { if (S.prodTimer) { clearTimeout(S.prodTimer); S.prodTimer = null; } }
  function prodQuery() {
    var q = '?tier=' + enc(S.prod && S.prod.tier || 'draft');
    if (S.prod && S.prod.twin) q += '&twin_id=' + enc(S.prod.twin);
    return q;
  }
  function productionCard(p) {
    if (!S.prod || S.prod.planId !== p.id) S.prod = { planId: p.id, tier: 'draft', twin: '', data: null };
    var card = h('div', { cls: 'tm-card tm-prod' }, [h('h2', { text: T('tm.prod.title') }), h('div', { cls: 'tm-sub', text: T('tm.prod.sub') })]);
    var body = h('div', {}); card.appendChild(body);
    if (!p.planner_id) { body.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.notAdopted') })); return card; }
    loadProduction(p, body);
    return card;
  }
  async function loadProduction(p, body) {
    stopProdPoll();
    var d;
    try { d = await api('/team/plans/' + enc(p.id) + '/production' + prodQuery(), { quiet: true }); } catch (e) { return; }
    S.prod.data = d;
    drawProduction(p, body);
    var run = d.production;
    if (run && (run.status === 'queued' || run.status === 'running')) S.prodTimer = setTimeout(function () { loadProduction(p, body); }, 4000);
  }
  function drawProduction(p, body) {
    clear(body);
    var d = S.prod.data, est = d.estimate, run = d.production, opts = d.options || {};
    var busy = run && (run.status === 'queued' || run.status === 'running');
    // the options and the estimate (while nothing runs)
    if (!busy && est) {
      var tiers = [{ id: 'draft', label: T('tm.prod.tier.draft') }, { id: 'standard', label: T('tm.prod.tier.standard') }];
      var tier = select(tiers, S.prod.tier, function () { S.prod.tier = tier.value; loadProduction(p, body); });
      var twins = [{ id: '', label: T('tm.prod.twin.none') }].concat((opts.twins || []).map(function (t) { return { id: t.id, label: t.name || t.id }; }));
      var twin = select(twins, S.prod.twin, function () { S.prod.twin = twin.value; loadProduction(p, body); });
      var grid = h('div', { cls: 'tm-prod-opts' }, [lbl('tm.prod.tier', tier)]);
      if ((opts.twins || []).length) grid.appendChild(lbl('tm.prod.twin', twin));
      if (est.items && opts.video) body.appendChild(grid);
      var be = est.by_engine || {}, stills = (be.still || {}).items || 0, videos = ((be.video || {}).items || 0) + ((be.twin || {}).items || 0);
      var line = h('div', { cls: 'tm-prod-est' }, [h('b', { text: est.items ? T('tm.prod.est', { n: est.items, c: est.credits, s: stills, v: videos }) : T('tm.prod.nothing') })]);
      if (est.items && est.retry_reserve) line.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.estRetry', { r: est.retry_reserve }) }));
      if (est.balance != null) line.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.balance', { b: est.balance }) }));
      if (est.unavailable) line.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.noVideo', { n: est.unavailable }) }));
      if (est.items && !est.affordable) line.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.short') }));
      body.appendChild(line);
      if (est.items) {
        var go = h('button', { cls: 'btn pri', type: 'button', text: T(run ? 'tm.prod.again' : 'tm.prod.build'), disabled: !est.affordable });
        go.addEventListener('click', async function () {
          go.disabled = true; go.textContent = T('tm.prod.building');
          var reqBody = { tier: S.prod.tier }; if (S.prod.twin) reqBody.twin_id = S.prod.twin;
          try { await api('/team/plans/' + enc(p.id) + '/production', { method: 'POST', body: reqBody }); AP.toast(T('tm.prod.started')); loadProduction(p, body); }
          catch (e) { go.disabled = false; go.textContent = T('tm.prod.build'); }
        });
        body.appendChild(h('div', { cls: 'tm-row', style: 'margin-top:12px' }, [go]));
      }
    }
    if (!run) return;
    // the run: progress, then the review reel by week
    var tot = run.totals || {}, n = tot.items || 0, done = n - (run.items || []).filter(function (i) { return i.status === 'pending' || i.status === 'working'; }).length;
    var head = h('div', { cls: 'tm-row', style: 'margin-top:14px' }, [h('span', { cls: 'tm-tag ' + (run.status === 'ready' ? 'ready' : run.status === 'failed' ? 'failed' : 'running'), text: T('tm.st.' + (run.status || 'queued')) }),
      h('span', { cls: 'tm-sub', text: T('tm.prod.progress', { d: done, n: n }) }), tot.credits_used ? h('span', { cls: 'tm-sub', text: '· ' + T('tm.prod.credits', { c: tot.credits_used }) }) : null]);
    body.appendChild(head);
    if (busy) body.appendChild(h('div', { cls: 'tm-prog' }, [h('div', { cls: 'fill', style: 'width:' + (n ? Math.round(done * 100 / n) : 0) + '%' })]));
    if (run.error) body.appendChild(h('div', { cls: 'tm-note', text: run.error }));
    var reviewable = (run.items || []).filter(function (i) { return i.status === 'review'; }).length;
    var title = h('div', { cls: 'tm-row', style: 'margin-top:14px' }, [h('div', { cls: 'tm-lbl', style: 'margin:0;margin-right:auto', text: T('tm.prod.review') })]);
    if (reviewable > 1) title.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.prod.approveAll'), onclick: function () { prodAction(p, body, '/approve', {}); } }));
    body.appendChild(title);
    var weeks = {};
    (run.items || []).forEach(function (i) { (weeks[i.week || 1] = weeks[i.week || 1] || []).push(i); });
    Object.keys(weeks).sort(function (a, b) { return a - b; }).forEach(function (w) {
      var items = weeks[w], open = items.filter(function (i) { return i.status === 'review'; }).length;
      var wh = h('div', { cls: 'tm-row', style: 'margin-top:10px' }, [h('div', { cls: 'tm-week', style: 'margin:0;margin-right:auto', text: T('tm.prod.week', { n: w }) })]);
      if (open > 1) wh.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.prod.approveWeek'), onclick: function () { prodAction(p, body, '/approve', { week: Number(w) }); } }));
      body.appendChild(wh);
      var reel = h('div', { cls: 'tm-reel' });
      items.forEach(function (i) { reel.appendChild(piece(p, body, i)); });
      body.appendChild(reel);
    });
  }
  function piece(p, body, i) {
    var el = h('div', { cls: 'tm-piece ' + (i.status || '') });
    var pic = h('div', { cls: 'pic' });
    var img = i.image_url || i.poster_url;
    if (img) pic.appendChild(h('img', { src: AP.safeUrl(img), alt: i.headline || i.hook || '', loading: 'lazy' }));
    else pic.appendChild(h('span', { cls: 'ph', text: T('tm.prod.engine.' + (i.engine || 'still')) }));
    el.appendChild(pic);
    var meta = h('div', { cls: 'meta', style: 'display:flex;flex-wrap:wrap;gap:6px' }, [h('span', { cls: 'tm-tag ' + (i.status === 'approved' || i.status === 'review' ? 'done' : i.status === 'failed' || i.status === 'unfunded' ? 'failed' : 'running'), text: T('tm.prod.is.' + (i.status || 'pending')) }),
      h('span', { cls: 'tm-tag', text: T('tm.prod.engine.' + (i.engine || 'still')) }), h('span', { cls: 'tm-tag', text: NET[i.platform] || i.platform || '' }),
      i.score != null ? h('span', { cls: 'tm-tag ' + (i.score >= 70 ? 'done' : ''), text: T('tm.prod.score', { s: i.score }) }) : null]);
    var b = h('div', { cls: 'body' }, [h('div', { cls: 'tm-sub', text: dayLabel(i.date || '') }), meta, h('div', { cls: 'hl', text: i.headline || i.hook || i.theme || '' })]);
    if (i.verdict === 'rebuilt') b.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.rebuilt') }));
    if (i.critic && i.critic.length && i.status === 'review') b.appendChild(h('div', { cls: 'tm-note', text: T('tm.prod.critic') + ': ' + i.critic.join(' ') }));
    if (i.note) b.appendChild(h('div', { cls: 'tm-note', text: i.note }));
    var acts = h('div', { cls: 'acts' });
    var url = i.video_url || i.image_url;
    if (url) acts.appendChild(h('a', { cls: 'btn ghost sm', href: AP.safeUrl(url), target: '_blank', rel: 'noopener', text: T('tm.prod.open') }));
    if (i.status === 'review') acts.appendChild(h('button', { cls: 'btn pri sm', type: 'button', text: T('tm.prod.approve'), onclick: function () { prodAction(p, body, '/items/' + enc(i.sid), { action: 'approve' }, 'tm.prod.approvedToast'); } }));
    if (i.status === 'review' || i.status === 'approved' || i.status === 'failed' || i.status === 'unfunded') acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tm.prod.redo'), onclick: function () { prodAction(p, body, '/items/' + enc(i.sid), { action: 'redo' }, 'tm.prod.redoToast'); } }));
    b.appendChild(acts); el.appendChild(b);
    return el;
  }
  async function prodAction(p, body, tail, reqBody, toastKey) {
    try { var r = await api('/team/plans/' + enc(p.id) + '/production' + tail, { method: 'POST', body: reqBody }); if (toastKey) AP.toast(T(toastKey)); S.prod.data.production = r; drawProduction(p, body); if (r.status === 'queued' || r.status === 'running') loadProduction(p, body); }
    catch (e) { /* toasted */ }
  }
  function specsCard(p) {
    var host = h('div', { cls: 'tm-kv' });
    Object.keys(p.specs.platforms || {}).forEach(function (n) {
      var sp = p.specs.platforms[n], ul = h('ul', { cls: 'tm-ul' });
      ul.appendChild(h('li', { text: T('tm.specs.hook', { n: sp.hook_seconds }) }));
      ul.appendChild(h('li', { text: T('tm.specs.brandsec', { n: sp.brand_seconds }) }));
      if (sp.video_seconds) ul.appendChild(h('li', { text: T('tm.specs.video', { a: sp.video_seconds[0], b: sp.video_seconds[1] }) }));
      ul.appendChild(h('li', { text: T('tm.specs.caption', { a: sp.caption.organic[0], b: sp.caption.organic[1], s: sp.caption.sponsored_max }) }));
      ul.appendChild(h('li', { text: T('tm.specs.hashtags', { n: sp.hashtags_max }) }));
      ul.appendChild(h('li', { text: T('tm.specs.safe', { t: pct(sp.safe_zone.top), b: pct(sp.safe_zone.bottom), s: pct(sp.safe_zone.sides) }) }));
      ul.appendChild(h('li', { text: T('tm.specs.variants', { a: sp.variants_per_ad_group[0], b: sp.variants_per_ad_group[1] }) }));
      host.appendChild(h('div', {}, [h('div', { cls: 'k', text: NET[n] || n }), ul]));
    });
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.specs') }), host, whyBox(p.specs.why)]);
  }
  function publishingCard(p) {
    var pb = p.publishing, days = T('tm.days').split(',');
    var ul = h('ul', { cls: 'tm-ul' });
    Object.keys(pb.windows || {}).forEach(function (n) {
      var w = pb.windows[n];
      ul.appendChild(h('li', { text: (NET[n] || n) + ': ' + (w.days || []).map(function (d) { return days[d] || d; }).join(', ') + ' · ' + String(w.hours[0]).padStart(2, '0') + ':00–' + String(w.hours[1]).padStart(2, '0') + ':00' }));
    });
    var rules = h('ul', { cls: 'tm-ul' }, [h('li', { text: T('tm.pub.stagger', { n: pb.stagger_minutes }) }), h('li', { text: T('tm.pub.reply', { h: pb.reply_within_hours, w: pb.reply_window_hours }) }),
      h('li', { text: T('tm.pub.boost', { x: pb.boost_when_er_multiple }) }), pb.ai_disclosure ? h('li', { text: T('tm.pub.disclose') }) : null]);
    var card = h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.publishing') }), h('div', { cls: 'k tm-lbl', text: T('tm.pub.windows') }), ul, rules]);
    if (pb.not_connected && pb.not_connected.length) card.appendChild(h('div', { cls: 'tm-note', text: T('tm.pub.notConnected', { p: pb.not_connected.map(function (n) { return NET[n] || n; }).join(', ') }) }));
    card.appendChild(whyBox(pb.why));
    return card;
  }
  function measurementCard(p) {
    var m = p.measurement;
    var er = Object.keys(m.er_per_reach_min || {}).map(function (n) { return (NET[n] || n) + ' ' + (Math.round(m.er_per_reach_min[n] * 1000) / 10) + ' %'; }).join(' · ');
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.measurement') }), h('ul', { cls: 'tm-ul' }, [
      h('li', { text: T('tm.meas.hookRate', { n: pct(m.hook_rate_min) }) }), h('li', { text: T('tm.meas.er') + ': ' + er }),
      h('li', { text: T('tm.meas.freq', { a: m.frequency_max.tof, b: m.frequency_max.mid }) }), h('li', { text: T('tm.meas.cpr', { x: m.cost_per_result_multiple }) }),
      h('li', { text: T('tm.pub.reply', { h: m.reply_within_hours, w: m.reply_window_hours }) })]), whyBox(m.why)]);
  }
  function refreshCard(p) {
    var r = p.refresh, w = r.refresh_weeks || {};
    return h('div', { cls: 'tm-card' }, [h('h2', { text: T('tm.step.refresh') }), h('ul', { cls: 'tm-ul' }, [
      h('li', { text: T('tm.ref.weeks', { a: w.tof[0], b: w.tof[1], c: w.mid[0], d: w.mid[1], e: w.retargeting[0], f: w.retargeting[1] }) }),
      h('li', { text: T('tm.meas.cpr', { x: r.retire_when_cost_per_result_multiple }) }), h('li', { text: T('tm.ref.patience', { n: r.pillar_patience_weeks }) }),
      h('li', { text: T('tm.ref.show', { n: r.show_patience_weeks }) }), h('li', { text: T('tm.ref.double', { n: pct(r.double_down_top_share) }) })]), whyBox(r.why)]);
  }

  function render(el) {
    S.root = el;
    if (S.mode === 'plan' && S.plan) open(S.plan.id); else drawList();
  }
  AP.registerView({ id: 'team', label: 'tm.nav', icon: 'team', order: 19, render: render });
  if (AP.on) AP.on('brand:changed', function () { S.brands = null; });
})(window.AdPilot);
