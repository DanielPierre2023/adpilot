// Engagement (track: engage). Two tools on the posts a brand publishes:
//  * the social media scorecard — GET /publish/scorecard reads followers, posts per week and
//    interactions per post from every connected account with its own token and grades them
//    against each network's published 2026 benchmark (score/scorecard.py); figures a network
//    does not report are typed in (PUT /publish/scorecard/manual);
//  * comment-to-DM flows — /publish/dm-flows: a keyword in a comment on a published post gets a
//    public reply and a private message with the link, code or booking page; gated on the
//    Meta messaging permissions the connection holds (capabilities), never on a guess.
// Uses only the window.AdPilot API; the DOM is built with textContent, never innerHTML.
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.i18n) return;

  var STR = {
    en: {
      'eg.nav': 'Engagement', 'eg.title': 'Engagement', 'eg.sub': 'How your connected accounts perform against each network’s benchmark, and flows that answer the comments on your posts with a private message.',
      'eg.brand': 'Brand', 'eg.brand.h': 'The brand whose accounts and posts are measured. Each brand has its own card and its own flows.',
      'eg.tab.score': 'Scorecard', 'eg.tab.dm': 'Comment to DM', 'eg.pickBrand': 'Add a brand first.', 'eg.loading': 'Loading…',
      'eg.sc.title': 'Social media scorecard', 'eg.sc.sub': 'Followers, posts in the last 28 days and interactions per post are read from each connected account with the permission it already has, then scored against published 2026 benchmarks. One reading an hour.',
      'eg.sc.refresh': 'Read again', 'eg.sc.refreshing': 'Reading…', 'eg.sc.updated': 'Read {when}', 'eg.sc.grade': 'Grade', 'eg.sc.of100': '{n} / 100',
      'eg.sc.grade.h': 'A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, else F. The score weighs engagement 55, cadence 30 and spread 15, counting only what could be measured.',
      'eg.sc.engagement': 'Engagement', 'eg.sc.engagement.h': 'Interactions per post over the audience that could see it: followers on Instagram, Facebook, YouTube and X; views on TikTok and Threads; impressions on LinkedIn and Pinterest. The network’s average is worth 50 points, a strong account 80, an excellent one 100. Weighted by followers across your accounts.',
      'eg.sc.cadence': 'Cadence', 'eg.sc.cadence.h': 'Posts per week against the range each network rewards: full marks inside the range and up to twice its top, proportional below it, a mild penalty far above. Averaged across accounts.',
      'eg.sc.spread': 'Spread', 'eg.sc.spread.h': 'How many networks carry the brand: one is 50 points, two 65, three 75, four 82, up to 100 at nine; minus 10 when a single network holds 85 % or more of your audience.',
      'eg.sc.none': 'Nothing to score yet. Connect a Facebook Page, Instagram, YouTube, LinkedIn, Pinterest, Threads, TikTok or X account under Settings, or type the figures by hand below.',
      'eg.sc.based.engagement_cadence_spread': 'Scored on engagement, cadence and spread.', 'eg.sc.based.engagement_spread': 'Scored on engagement and spread: add posts per week to score cadence too.',
      'eg.sc.based.cadence_spread': 'Scored on cadence and spread: add average interactions per post to score engagement too.', 'eg.sc.based.none': 'No grade yet: the accounts below need a follower count.',
      'eg.sc.lever': 'Next move', 'eg.sc.lever.post_more': 'Post more often on {platform}: {n} a week now, {low}–{high} recommended. Reaching {low} a week is the quickest way to add points.',
      'eg.sc.lever.lift_engagement': 'Lift engagement on {platform}: {rate} % against a {avg} % benchmark. Reply to every comment, open with a hook, and ask for saves and shares.',
      'eg.sc.lever.add_network': 'Only {platform} carries the brand: a second network adds spread points and a safety net.', 'eg.sc.lever.rebalance': '{platform} holds {share} % of your audience: grow another network to spread the risk.',
      'eg.sc.lever.add_figures': 'Add the missing figures for {platform} to score it fully.', 'eg.sc.lever.keep_going': 'Everything is above benchmark: keep the cadence and refresh creatives every four weeks.', 'eg.sc.lever.need_followers': 'Connect an account or type a follower count to get a score.',
      'eg.sc.followers': 'Followers', 'eg.sc.perWeek': '{n} a week', 'eg.sc.perPost': '{n} per post', 'eg.sc.rate': 'Engagement rate', 'eg.sc.bench': 'Benchmark {avg} % · strong {strong} % · excellent {excellent} %',
      'eg.sc.basis.followers': 'by followers', 'eg.sc.basis.views': 'by views', 'eg.sc.basis.impressions': 'by impressions',
      'eg.sc.tier.excellent': 'Excellent', 'eg.sc.tier.strong': 'Strong', 'eg.sc.tier.around': 'Around benchmark', 'eg.sc.tier.below': 'Below benchmark', 'eg.sc.tier.unscored': 'Not scored',
      'eg.sc.size.celebrity': 'Celebrity (1M+)', 'eg.sc.size.mega': 'Mega (500k+)', 'eg.sc.size.macro': 'Macro (50k+)', 'eg.sc.size.micro': 'Micro (10k+)', 'eg.sc.size.nano': 'Nano (1k+)', 'eg.sc.size.starting': 'Starting out',
      'eg.sc.cadenceRange': 'Recommended {low}–{high} a week', 'eg.sc.targets': 'For this audience an average post gets {avg} interactions, a strong one {strong}, an excellent one {excellent}.',
      'eg.sc.source': 'Source', 'eg.sc.sample': '{n} recent posts read', 'eg.sc.src.api': 'Read from the account', 'eg.sc.src.manual': 'Typed by hand', 'eg.sc.src.api+manual': 'Read from the account, gaps typed by hand', 'eg.sc.src.none': 'No figures yet',
      'eg.sc.reason.permission': 'This connection cannot read the figures: it lacks {perm}. Type them by hand, or reconnect once the permission is available.',
      'eg.sc.reason.plan': 'The network returns the account but not its posts without {perm}. Type the figures by hand.', 'eg.sc.reason.no_insights': 'This network reports no account figures here. Type them by hand.',
      'eg.sc.reason.no_token': 'Reconnect this account under Settings.', 'eg.sc.reason.error': 'The network did not answer; it is tried again in an hour. Type the figures by hand meanwhile.',
      'eg.sc.unscored': 'Not scored yet', 'eg.sc.manual': 'Type the figures', 'eg.sc.manual.sub': 'Where to find them: the network’s own analytics (Instagram professional dashboard, TikTok Studio, YouTube Studio, LinkedIn page analytics, Pinterest business hub, X analytics). Average your last 10 posts.',
      'eg.sc.m.followers': 'Followers', 'eg.sc.m.followers.h': 'Followers or subscribers of this account today. Figures read from the account win over typed ones.',
      'eg.sc.m.posts': 'Posts in the last 28 days', 'eg.sc.m.posts.h': 'Every post, Reel, video or Pin published in the last four weeks. Divided by four for the weekly cadence.',
      'eg.sc.m.inter': 'Average interactions per post', 'eg.sc.m.inter.h': 'Likes plus comments (plus shares and saves where the network shows them), averaged over your last 10 posts.',
      'eg.sc.m.denom': 'Average views or impressions per post', 'eg.sc.m.denom.h': 'Only for networks scored by views or impressions (TikTok, Threads, LinkedIn, Pinterest): the average views or impressions of your last 10 posts.',
      'eg.sc.m.save': 'Save figures', 'eg.sc.m.clear': 'Clear', 'eg.sc.m.saved': 'Figures saved',
      'eg.dm.title': 'Comment-to-DM flows', 'eg.dm.sub': '“Comment GUIDE and I’ll send it to you.” A flow watches the comments on the posts you publish, answers each matching one in public and sends the person a private message with the link, the code or the booking page.',
      'eg.dm.new': 'New flow', 'eg.dm.empty': 'No flows yet. Make one for a post whose caption invites a keyword.', 'eg.dm.flows': 'Your flows',
      'eg.dm.account': 'Account', 'eg.dm.account.h': 'The Facebook Page or Instagram account whose posts the flow watches. The flow replies and messages as this account.',
      'eg.dm.post': 'Post', 'eg.dm.post.all': 'Every post published through this account (last {days} days)', 'eg.dm.post.h': 'One published post, or every post this account published through AdPilot in the last two weeks. Posts published elsewhere are not watched.',
      'eg.dm.keywords': 'Keywords (up to 5, comma-separated)', 'eg.dm.keywords.h': 'A comment containing any of them, in any case and with or without accents, triggers the flow. Leave empty to answer every new comment. Short words fire inside other words; a longer, unusual word is safer.',
      'eg.dm.offer': 'What they get', 'eg.dm.offer.h': 'Sets the default copy of the replies and the message. Change the words freely afterwards.',
      'eg.dm.o.guide': 'A guide or file', 'eg.dm.o.link': 'A link', 'eg.dm.o.code': 'A discount code', 'eg.dm.o.booking': 'A booking link', 'eg.dm.o.waitlist': 'A waitlist',
      'eg.dm.offerName': 'Name of what they get', 'eg.dm.offerName.h': 'How the message calls it: “the Mouflon planning guide”, “the spring checklist”. Also the base of the flow’s name.',
      'eg.dm.url': 'Link', 'eg.dm.url.h': 'The page the person gets: a full https address. On Facebook it opens from a button, on Instagram it is added to the text (private replies carry no buttons there).',
      'eg.dm.code': 'Discount code', 'eg.dm.code.h': 'The code the message quotes, for a discount offer.', 'eg.dm.linkMode': 'Link as', 'eg.dm.lm.button': 'Button', 'eg.dm.lm.text': 'Text in the message',
      'eg.dm.linkMode.h': 'A button is cleaner on Facebook; text works everywhere, including Instagram and on a computer.',
      'eg.dm.publicReply': 'Reply in public too', 'eg.dm.publicReply.h': 'A short public reply under the comment tells everyone else the keyword works and lifts the post. Turn it off to message silently.',
      'eg.dm.replies': 'Public replies (one per line, used in turn)', 'eg.dm.replies.h': 'Rotated so the thread does not repeat one sentence. {{mention}} becomes the person’s handle. Up to 6.',
      'eg.dm.message': 'Private message', 'eg.dm.message.h': 'What the person receives in their inbox, 640 characters at most. Meta allows one private reply per comment, within seven days. Instagram puts it in Message Requests when the person does not follow you.',
      'eg.dm.button': 'Button title', 'eg.dm.button.h': 'The label on the button that opens the link, 20 characters at most (Facebook only).',
      'eg.dm.name': 'Flow name', 'eg.dm.name.h': 'For your list only. Left empty, it is made from the keyword and the offer.',
      'eg.dm.draft': 'Write the default copy', 'eg.dm.drafted': 'Copy written in the brand’s language; edit it as you like.',
      'eg.dm.test': 'Test on sample comments', 'eg.dm.test.h': 'Paste a few real comments, one per line, to see which ones the keywords would answer.', 'eg.dm.test.ph': 'One comment per line', 'eg.dm.test.go': 'Test',
      'eg.dm.test.hit': 'answers ({kw})', 'eg.dm.test.miss': 'ignores',
      'eg.dm.save': 'Save flow', 'eg.dm.saved': 'Flow saved', 'eg.dm.cancel': 'Cancel', 'eg.dm.delete': 'Delete', 'eg.dm.confirmDelete': 'Delete this flow? Comments already answered stay answered.', 'eg.dm.deleted': 'Flow deleted',
      'eg.dm.run': 'Check now', 'eg.dm.ran': 'Checked: {comments} new comments, {matched} matched, {messaged} messages sent.', 'eg.dm.pause': 'Pause', 'eg.dm.resume': 'Resume', 'eg.dm.edit': 'Edit',
      'eg.dm.st.active': 'Active', 'eg.dm.st.paused': 'Paused', 'eg.dm.st.needs_permission': 'Needs permission', 'eg.dm.st.needs_reconnect': 'Reconnect',
      'eg.dm.stats': '{matched} matched · {replied} public replies · {messaged} messages · {failed} failed', 'eg.dm.lastChecked': 'Checked {when}', 'eg.dm.never': 'Not checked yet', 'eg.dm.everyPost': 'every post of the account',
      'eg.dm.cap.ok': 'Ready: this account can read comments, reply and send private messages.',
      'eg.dm.cap.platform': 'Not available yet on this platform: its Meta app has not been granted the messaging permissions ({missing}). You can prepare and save flows; they start once the permissions are in place and the account is reconnected.',
      'eg.dm.cap.reconnect': 'Reconnect this account under Settings to grant the messaging permissions ({missing}); the flow starts right after.',
      'eg.dm.cap.not_connected': 'Reconnect this account under Settings.', 'eg.dm.cap.network': 'Flows run on Facebook Pages and Instagram accounts.', 'eg.dm.cap.missing': 'Missing: {missing}',
      'eg.dm.n.no_keyword': 'No keyword: every new comment on the watched posts gets the message.', 'eg.dm.n.keyword_short': '{keyword} is short enough to fire inside other words; a longer, unusual word is safer.',
      'eg.dm.n.keyword_symbols': '{keyword} has no letters.', 'eg.dm.n.keyword_contains': '{keyword} already contains {other}, so it adds nothing.',
      'eg.dm.n.reply_empty': 'Add at least one public reply, or turn public replies off.', 'eg.dm.n.reply_long': 'Public reply {n} is over the {limit}-character limit.', 'eg.dm.n.reply_placeholder': 'Public reply {n} uses {value}; only {{mention}} works there.',
      'eg.dm.n.dm_empty': 'The private message is empty.', 'eg.dm.n.dm_long': 'The private message is {n} characters over the {limit} limit.', 'eg.dm.n.url_bad': 'The link needs to be a full http(s) address.',
      'eg.dm.n.url_missing': 'Add the link the button opens.', 'eg.dm.n.button_empty': 'The button needs a title.', 'eg.dm.n.button_long': 'The button title is {n} characters over the {limit} limit.',
      'eg.dm.n.ig_text_link': 'Instagram private replies carry no buttons: the link is added to the text there.', 'eg.dm.n.url_not_in_text': 'The message never mentions the link.',
      'eg.dm.n.ig_link_mobile': 'On Instagram the link is tappable in the app, not on a computer.', 'eg.dm.n.code_missing': 'Add the discount code.', 'eg.dm.n.platform': 'Pick a Facebook Page or Instagram account.',
      'eg.dm.keywords.ex.1.t': 'Guide', 'eg.dm.keywords.ex.1.b': 'GUIDE, guide please',
      'eg.dm.keywords.ex.2.t': 'Price list', 'eg.dm.keywords.ex.2.b': 'PRICE, PRICES, how much',
      'eg.dm.message.ex.1.t': 'Guide', 'eg.dm.message.ex.1.b': 'Here is the guide you asked for: tap the button below to open it. Reply here if anything is unclear.',
      'eg.dm.message.ex.2.t': 'Discount', 'eg.dm.message.ex.2.b': 'The code is WELCOME10: it works at checkout for 7 days. The button below opens the shop.',
      'eg.dm.how': 'How it works', 'eg.dm.how.1': 'Publish a post whose caption invites the keyword (“Comment GUIDE and I’ll send it to you”).',
      'eg.dm.how.2': 'Every {minutes} minutes the flow reads the new comments on the watched posts. A comment containing a keyword (any case, accents ignored) gets the public reply and the private message; your own comments are skipped.',
      'eg.dm.how.3': 'Meta allows one private reply per comment, within seven days, only from the Page or account that owns the post. Multi-step conversations (an email question, a follow-up) are not part of this.'
    },
    ro: {
      'eg.nav': 'Engagement', 'eg.title': 'Engagement', 'eg.sub': 'Cum stau conturile tale conectate față de reperul fiecărei rețele și automatizări care răspund comentariilor de la postările tale cu un mesaj privat.',
      'eg.brand': 'Brand', 'eg.brand.h': 'Brandul ale cărui conturi și postări sunt măsurate. Fiecare brand are cardul lui și automatizările lui.',
      'eg.tab.score': 'Scorecard', 'eg.tab.dm': 'Comentariu către mesaj', 'eg.pickBrand': 'Adaugă mai întâi un brand.', 'eg.loading': 'Se încarcă…',
      'eg.sc.title': 'Scorecard social media', 'eg.sc.sub': 'Urmăritorii, postările din ultimele 28 de zile și interacțiunile pe postare sunt citite din fiecare cont conectat cu permisiunea pe care o are deja, apoi notate față de reperele publicate pentru 2026. O citire pe oră.',
      'eg.sc.refresh': 'Citește din nou', 'eg.sc.refreshing': 'Se citește…', 'eg.sc.updated': 'Citit {when}', 'eg.sc.grade': 'Notă', 'eg.sc.of100': '{n} / 100',
      'eg.sc.grade.h': 'A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, altfel F. Scorul cântărește engagementul 55, cadența 30 și răspândirea 15, numărând doar ce s-a putut măsura.',
      'eg.sc.engagement': 'Engagement', 'eg.sc.engagement.h': 'Interacțiuni pe postare raportate la publicul care o putea vedea: urmăritori pe Instagram, Facebook, YouTube și X; vizualizări pe TikTok și Threads; afișări pe LinkedIn și Pinterest. Media rețelei valorează 50 de puncte, un cont puternic 80, unul excelent 100. Ponderat după urmăritori între conturile tale.',
      'eg.sc.cadence': 'Cadență', 'eg.sc.cadence.h': 'Postări pe săptămână față de intervalul pe care îl răsplătește fiecare rețea: punctaj maxim în interval și până la dublul limitei de sus, proporțional sub el, o mică penalizare mult peste. Media între conturi.',
      'eg.sc.spread': 'Răspândire', 'eg.sc.spread.h': 'Câte rețele poartă brandul: una înseamnă 50 de puncte, două 65, trei 75, patru 82, până la 100 la nouă; minus 10 când o singură rețea ține 85 % sau mai mult din public.',
      'eg.sc.none': 'Nu e nimic de notat încă. Conectează o pagină Facebook, un cont Instagram, YouTube, LinkedIn, Pinterest, Threads, TikTok sau X în Setări, sau scrie cifrele de mână mai jos.',
      'eg.sc.based.engagement_cadence_spread': 'Notat pe engagement, cadență și răspândire.', 'eg.sc.based.engagement_spread': 'Notat pe engagement și răspândire: adaugă postările pe săptămână ca să notezi și cadența.',
      'eg.sc.based.cadence_spread': 'Notat pe cadență și răspândire: adaugă media interacțiunilor pe postare ca să notezi și engagementul.', 'eg.sc.based.none': 'Încă fără notă: conturile de mai jos au nevoie de numărul de urmăritori.',
      'eg.sc.lever': 'Următoarea mutare', 'eg.sc.lever.post_more': 'Postează mai des pe {platform}: acum {n} pe săptămână, recomandat {low}–{high}. Să ajungi la {low} pe săptămână e cel mai rapid mod de a câștiga puncte.',
      'eg.sc.lever.lift_engagement': 'Ridică engagementul pe {platform}: {rate} % față de reperul de {avg} %. Răspunde la fiecare comentariu, deschide cu un cârlig și cere salvări și distribuiri.',
      'eg.sc.lever.add_network': 'Doar {platform} poartă brandul: a doua rețea aduce puncte de răspândire și o plasă de siguranță.', 'eg.sc.lever.rebalance': '{platform} ține {share} % din publicul tău: crește altă rețea ca să împarți riscul.',
      'eg.sc.lever.add_figures': 'Adaugă cifrele lipsă pentru {platform} ca să fie notat complet.', 'eg.sc.lever.keep_going': 'Totul e peste reper: ține cadența și împrospătează creațiile la patru săptămâni.', 'eg.sc.lever.need_followers': 'Conectează un cont sau scrie numărul de urmăritori ca să primești un scor.',
      'eg.sc.followers': 'Urmăritori', 'eg.sc.perWeek': '{n} pe săptămână', 'eg.sc.perPost': '{n} pe postare', 'eg.sc.rate': 'Rata de engagement', 'eg.sc.bench': 'Reper {avg} % · puternic {strong} % · excelent {excellent} %',
      'eg.sc.basis.followers': 'după urmăritori', 'eg.sc.basis.views': 'după vizualizări', 'eg.sc.basis.impressions': 'după afișări',
      'eg.sc.tier.excellent': 'Excelent', 'eg.sc.tier.strong': 'Puternic', 'eg.sc.tier.around': 'În jurul reperului', 'eg.sc.tier.below': 'Sub reper', 'eg.sc.tier.unscored': 'Nenotat',
      'eg.sc.size.celebrity': 'Celebritate (1M+)', 'eg.sc.size.mega': 'Mega (500k+)', 'eg.sc.size.macro': 'Macro (50k+)', 'eg.sc.size.micro': 'Micro (10k+)', 'eg.sc.size.nano': 'Nano (1k+)', 'eg.sc.size.starting': 'La început',
      'eg.sc.cadenceRange': 'Recomandat {low}–{high} pe săptămână', 'eg.sc.targets': 'Pentru acest public o postare medie primește {avg} interacțiuni, una puternică {strong}, una excelentă {excellent}.',
      'eg.sc.source': 'Sursă', 'eg.sc.sample': '{n} postări recente citite', 'eg.sc.src.api': 'Citit din cont', 'eg.sc.src.manual': 'Scris de mână', 'eg.sc.src.api+manual': 'Citit din cont, golurile scrise de mână', 'eg.sc.src.none': 'Încă fără cifre',
      'eg.sc.reason.permission': 'Această conexiune nu poate citi cifrele: îi lipsește {perm}. Scrie-le de mână sau reconectează când permisiunea e disponibilă.',
      'eg.sc.reason.plan': 'Rețeaua returnează contul, dar nu și postările fără {perm}. Scrie cifrele de mână.', 'eg.sc.reason.no_insights': 'Această rețea nu raportează cifre de cont aici. Scrie-le de mână.',
      'eg.sc.reason.no_token': 'Reconectează acest cont în Setări.', 'eg.sc.reason.error': 'Rețeaua nu a răspuns; se încearcă din nou peste o oră. Scrie cifrele de mână între timp.',
      'eg.sc.unscored': 'Încă nenotat', 'eg.sc.manual': 'Scrie cifrele', 'eg.sc.manual.sub': 'Unde le găsești: statisticile rețelei (panoul profesional Instagram, TikTok Studio, YouTube Studio, statisticile paginii LinkedIn, hub-ul de business Pinterest, statisticile X). Fă media ultimelor 10 postări.',
      'eg.sc.m.followers': 'Urmăritori', 'eg.sc.m.followers.h': 'Urmăritorii sau abonații contului azi. Cifrele citite din cont au prioritate față de cele scrise.',
      'eg.sc.m.posts': 'Postări în ultimele 28 de zile', 'eg.sc.m.posts.h': 'Fiecare postare, Reel, video sau Pin publicat în ultimele patru săptămâni. Împărțit la patru pentru cadența săptămânală.',
      'eg.sc.m.inter': 'Media interacțiunilor pe postare', 'eg.sc.m.inter.h': 'Aprecieri plus comentarii (plus distribuiri și salvări unde rețeaua le arată), media ultimelor 10 postări.',
      'eg.sc.m.denom': 'Media vizualizărilor sau afișărilor pe postare', 'eg.sc.m.denom.h': 'Doar pentru rețelele notate după vizualizări sau afișări (TikTok, Threads, LinkedIn, Pinterest): media ultimelor 10 postări.',
      'eg.sc.m.save': 'Salvează cifrele', 'eg.sc.m.clear': 'Șterge', 'eg.sc.m.saved': 'Cifre salvate',
      'eg.dm.title': 'Automatizări comentariu către mesaj', 'eg.dm.sub': '„Comentează GHID și ți-l trimit.” O automatizare urmărește comentariile de la postările pe care le publici, răspunde public fiecăruia care se potrivește și îi trimite persoanei un mesaj privat cu linkul, codul sau pagina de programare.',
      'eg.dm.new': 'Automatizare nouă', 'eg.dm.empty': 'Nicio automatizare încă. Fă una pentru o postare al cărei text invită la un cuvânt-cheie.', 'eg.dm.flows': 'Automatizările tale',
      'eg.dm.account': 'Cont', 'eg.dm.account.h': 'Pagina Facebook sau contul Instagram ale cărui postări le urmărește automatizarea. Automatizarea răspunde și scrie ca acest cont.',
      'eg.dm.post': 'Postare', 'eg.dm.post.all': 'Fiecare postare publicată prin acest cont (ultimele {days} zile)', 'eg.dm.post.h': 'O postare publicată sau fiecare postare publicată de acest cont prin AdPilot în ultimele două săptămâni. Postările publicate în altă parte nu sunt urmărite.',
      'eg.dm.keywords': 'Cuvinte-cheie (până la 5, despărțite prin virgulă)', 'eg.dm.keywords.h': 'Un comentariu care conține oricare dintre ele, cu litere mari sau mici, cu sau fără diacritice, pornește automatizarea. Lasă gol ca să răspunzi fiecărui comentariu nou. Cuvintele scurte se declanșează în interiorul altor cuvinte; unul mai lung și neobișnuit e mai sigur.',
      'eg.dm.offer': 'Ce primesc', 'eg.dm.offer.h': 'Stabilește textul implicit al răspunsurilor și al mesajului. Schimbă cuvintele cum vrei după aceea.',
      'eg.dm.o.guide': 'Un ghid sau un fișier', 'eg.dm.o.link': 'Un link', 'eg.dm.o.code': 'Un cod de reducere', 'eg.dm.o.booking': 'Un link de programare', 'eg.dm.o.waitlist': 'O listă de așteptare',
      'eg.dm.offerName': 'Numele a ceea ce primesc', 'eg.dm.offerName.h': 'Cum îl numește mesajul: „ghidul de planificare Mouflon”, „lista de primăvară”. E și baza numelui automatizării.',
      'eg.dm.url': 'Link', 'eg.dm.url.h': 'Pagina pe care o primește persoana: o adresă https completă. Pe Facebook se deschide dintr-un buton, pe Instagram e adăugată în text (răspunsurile private nu au butoane acolo).',
      'eg.dm.code': 'Cod de reducere', 'eg.dm.code.h': 'Codul pe care îl citează mesajul, pentru o ofertă cu reducere.', 'eg.dm.linkMode': 'Linkul ca', 'eg.dm.lm.button': 'Buton', 'eg.dm.lm.text': 'Text în mesaj',
      'eg.dm.linkMode.h': 'Un buton e mai curat pe Facebook; textul merge peste tot, inclusiv pe Instagram și pe calculator.',
      'eg.dm.publicReply': 'Răspunde și public', 'eg.dm.publicReply.h': 'Un răspuns public scurt sub comentariu le spune celorlalți că acel cuvânt funcționează și ridică postarea. Oprește-l ca să scrii doar în privat.',
      'eg.dm.replies': 'Răspunsuri publice (unul pe rând, folosite pe rând)', 'eg.dm.replies.h': 'Rotite, ca firul să nu repete aceeași propoziție. {{mention}} devine numele persoanei. Până la 6.',
      'eg.dm.message': 'Mesaj privat', 'eg.dm.message.h': 'Ce primește persoana în inbox, cel mult 640 de caractere. Meta permite un singur răspuns privat per comentariu, în șapte zile. Instagram îl pune la Cereri de mesaje când persoana nu te urmărește.',
      'eg.dm.button': 'Titlul butonului', 'eg.dm.button.h': 'Eticheta butonului care deschide linkul, cel mult 20 de caractere (doar Facebook).',
      'eg.dm.name': 'Numele automatizării', 'eg.dm.name.h': 'Doar pentru lista ta. Lăsat gol, e făcut din cuvântul-cheie și ofertă.',
      'eg.dm.draft': 'Scrie textul implicit', 'eg.dm.drafted': 'Text scris în limba brandului; editează-l cum vrei.',
      'eg.dm.test': 'Testează pe comentarii exemplu', 'eg.dm.test.h': 'Lipește câteva comentarii reale, câte unul pe rând, ca să vezi cărora le-ar răspunde cuvintele-cheie.', 'eg.dm.test.ph': 'Un comentariu pe rând', 'eg.dm.test.go': 'Testează',
      'eg.dm.test.hit': 'răspunde ({kw})', 'eg.dm.test.miss': 'ignoră',
      'eg.dm.save': 'Salvează automatizarea', 'eg.dm.saved': 'Automatizare salvată', 'eg.dm.cancel': 'Anulează', 'eg.dm.delete': 'Șterge', 'eg.dm.confirmDelete': 'Ștergi această automatizare? Comentariile deja răspunse rămân răspunse.', 'eg.dm.deleted': 'Automatizare ștearsă',
      'eg.dm.run': 'Verifică acum', 'eg.dm.ran': 'Verificat: {comments} comentarii noi, {matched} potrivite, {messaged} mesaje trimise.', 'eg.dm.pause': 'Pauză', 'eg.dm.resume': 'Reia', 'eg.dm.edit': 'Editează',
      'eg.dm.st.active': 'Activ', 'eg.dm.st.paused': 'În pauză', 'eg.dm.st.needs_permission': 'Lipsește permisiunea', 'eg.dm.st.needs_reconnect': 'Reconectează',
      'eg.dm.stats': '{matched} potrivite · {replied} răspunsuri publice · {messaged} mesaje · {failed} eșuate', 'eg.dm.lastChecked': 'Verificat {when}', 'eg.dm.never': 'Neverificat încă', 'eg.dm.everyPost': 'fiecare postare a contului',
      'eg.dm.cap.ok': 'Gata: acest cont poate citi comentarii, răspunde și trimite mesaje private.',
      'eg.dm.cap.platform': 'Încă indisponibil pe această platformă: aplicația ei Meta nu a primit permisiunile de mesagerie ({missing}). Poți pregăti și salva automatizări; pornesc când permisiunile există și contul e reconectat.',
      'eg.dm.cap.reconnect': 'Reconectează acest cont în Setări ca să acorzi permisiunile de mesagerie ({missing}); automatizarea pornește imediat după.',
      'eg.dm.cap.not_connected': 'Reconectează acest cont în Setări.', 'eg.dm.cap.network': 'Automatizările merg pe pagini Facebook și conturi Instagram.', 'eg.dm.cap.missing': 'Lipsesc: {missing}',
      'eg.dm.n.no_keyword': 'Fără cuvânt-cheie: fiecare comentariu nou de la postările urmărite primește mesajul.', 'eg.dm.n.keyword_short': '{keyword} e destul de scurt ca să se declanșeze în interiorul altor cuvinte; unul mai lung și neobișnuit e mai sigur.',
      'eg.dm.n.keyword_symbols': '{keyword} nu are litere.', 'eg.dm.n.keyword_contains': '{keyword} conține deja {other}, deci nu adaugă nimic.',
      'eg.dm.n.reply_empty': 'Adaugă cel puțin un răspuns public sau oprește răspunsurile publice.', 'eg.dm.n.reply_long': 'Răspunsul public {n} depășește limita de {limit} caractere.', 'eg.dm.n.reply_placeholder': 'Răspunsul public {n} folosește {value}; doar {{mention}} merge acolo.',
      'eg.dm.n.dm_empty': 'Mesajul privat e gol.', 'eg.dm.n.dm_long': 'Mesajul privat depășește limita de {limit} cu {n} caractere.', 'eg.dm.n.url_bad': 'Linkul trebuie să fie o adresă http(s) completă.',
      'eg.dm.n.url_missing': 'Adaugă linkul pe care îl deschide butonul.', 'eg.dm.n.button_empty': 'Butonul are nevoie de un titlu.', 'eg.dm.n.button_long': 'Titlul butonului depășește limita de {limit} cu {n} caractere.',
      'eg.dm.n.ig_text_link': 'Răspunsurile private Instagram nu au butoane: linkul e adăugat în text acolo.', 'eg.dm.n.url_not_in_text': 'Mesajul nu pomenește linkul.',
      'eg.dm.n.ig_link_mobile': 'Pe Instagram linkul se apasă în aplicație, nu pe calculator.', 'eg.dm.n.code_missing': 'Adaugă codul de reducere.', 'eg.dm.n.platform': 'Alege o pagină Facebook sau un cont Instagram.',
      'eg.dm.keywords.ex.1.t': 'Ghid', 'eg.dm.keywords.ex.1.b': 'GHID, ghidul te rog',
      'eg.dm.keywords.ex.2.t': 'Listă de prețuri', 'eg.dm.keywords.ex.2.b': 'PREȚ, PREȚURI, cât costă',
      'eg.dm.message.ex.1.t': 'Ghid', 'eg.dm.message.ex.1.b': 'Uite ghidul cerut: apasă butonul de mai jos ca să-l deschizi. Scrie-mi aici dacă e ceva neclar.',
      'eg.dm.message.ex.2.t': 'Reducere', 'eg.dm.message.ex.2.b': 'Codul este WELCOME10: merge la plată 7 zile. Butonul de mai jos deschide magazinul.',
      'eg.dm.how': 'Cum funcționează', 'eg.dm.how.1': 'Publică o postare al cărei text invită la cuvântul-cheie („Comentează GHID și ți-l trimit”).',
      'eg.dm.how.2': 'La fiecare {minutes} minute automatizarea citește comentariile noi de la postările urmărite. Un comentariu care conține un cuvânt-cheie (litere mari sau mici, fără diacritice) primește răspunsul public și mesajul privat; comentariile tale sunt sărite.',
      'eg.dm.how.3': 'Meta permite un singur răspuns privat per comentariu, în șapte zile, doar din pagina sau contul care deține postarea. Conversațiile în mai mulți pași (o întrebare despre email, o revenire) nu fac parte de aici.'
    },
    el: {
      'eg.nav': 'Αλληλεπίδραση', 'eg.title': 'Αλληλεπίδραση', 'eg.sub': 'Πώς αποδίδουν οι συνδεδεμένοι λογαριασμοί σας σε σχέση με το σημείο αναφοράς κάθε δικτύου, και ροές που απαντούν στα σχόλια των αναρτήσεών σας με προσωπικό μήνυμα.',
      'eg.brand': 'Μάρκα', 'eg.brand.h': 'Η μάρκα της οποίας οι λογαριασμοί και οι αναρτήσεις μετριούνται. Κάθε μάρκα έχει τη δική της κάρτα και τις δικές της ροές.',
      'eg.tab.score': 'Κάρτα επίδοσης', 'eg.tab.dm': 'Σχόλιο προς μήνυμα', 'eg.pickBrand': 'Προσθέστε πρώτα μια μάρκα.', 'eg.loading': 'Φόρτωση…',
      'eg.sc.title': 'Κάρτα επίδοσης κοινωνικών δικτύων', 'eg.sc.sub': 'Οι ακόλουθοι, οι αναρτήσεις των τελευταίων 28 ημερών και οι αλληλεπιδράσεις ανά ανάρτηση διαβάζονται από κάθε συνδεδεμένο λογαριασμό με την άδεια που ήδη έχει, και βαθμολογούνται με δημοσιευμένα σημεία αναφοράς του 2026. Μία ανάγνωση την ώρα.',
      'eg.sc.refresh': 'Ανάγνωση ξανά', 'eg.sc.refreshing': 'Ανάγνωση…', 'eg.sc.updated': 'Ανάγνωση {when}', 'eg.sc.grade': 'Βαθμός', 'eg.sc.of100': '{n} / 100',
      'eg.sc.grade.h': 'A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, αλλιώς F. Η βαθμολογία ζυγίζει την αλληλεπίδραση 55, τη συχνότητα 30 και την εξάπλωση 15, μετρώντας μόνο ό,τι μπορούσε να μετρηθεί.',
      'eg.sc.engagement': 'Αλληλεπίδραση', 'eg.sc.engagement.h': 'Αλληλεπιδράσεις ανά ανάρτηση προς το κοινό που μπορούσε να τη δει: ακόλουθοι σε Instagram, Facebook, YouTube και X· προβολές σε TikTok και Threads· εμφανίσεις σε LinkedIn και Pinterest. Ο μέσος όρος του δικτύου αξίζει 50 πόντους, ένας δυνατός λογαριασμός 80, ένας εξαιρετικός 100. Σταθμισμένο με τους ακολούθους των λογαριασμών σας.',
      'eg.sc.cadence': 'Συχνότητα', 'eg.sc.cadence.h': 'Αναρτήσεις την εβδομάδα σε σχέση με το εύρος που επιβραβεύει κάθε δίκτυο: πλήρεις πόντοι μέσα στο εύρος και έως το διπλάσιο του άνω ορίου, αναλογικά από κάτω, μικρή ποινή πολύ πιο πάνω. Μέσος όρος των λογαριασμών.',
      'eg.sc.spread': 'Εξάπλωση', 'eg.sc.spread.h': 'Σε πόσα δίκτυα υπάρχει η μάρκα: ένα δίνει 50 πόντους, δύο 65, τρία 75, τέσσερα 82, έως 100 στα εννέα· μείον 10 όταν ένα μόνο δίκτυο κρατά το 85 % ή περισσότερο του κοινού σας.',
      'eg.sc.none': 'Δεν υπάρχει ακόμη κάτι να βαθμολογηθεί. Συνδέστε μια σελίδα Facebook, έναν λογαριασμό Instagram, YouTube, LinkedIn, Pinterest, Threads, TikTok ή X στις Ρυθμίσεις, ή πληκτρολογήστε τα νούμερα παρακάτω.',
      'eg.sc.based.engagement_cadence_spread': 'Βαθμολογήθηκε σε αλληλεπίδραση, συχνότητα και εξάπλωση.', 'eg.sc.based.engagement_spread': 'Βαθμολογήθηκε σε αλληλεπίδραση και εξάπλωση: προσθέστε αναρτήσεις την εβδομάδα για να βαθμολογηθεί και η συχνότητα.',
      'eg.sc.based.cadence_spread': 'Βαθμολογήθηκε σε συχνότητα και εξάπλωση: προσθέστε τον μέσο όρο αλληλεπιδράσεων ανά ανάρτηση για να βαθμολογηθεί και η αλληλεπίδραση.', 'eg.sc.based.none': 'Χωρίς βαθμό ακόμη: οι παρακάτω λογαριασμοί χρειάζονται αριθμό ακολούθων.',
      'eg.sc.lever': 'Επόμενη κίνηση', 'eg.sc.lever.post_more': 'Δημοσιεύετε συχνότερα στο {platform}: τώρα {n} την εβδομάδα, συνιστώνται {low}–{high}. Το να φτάσετε τις {low} την εβδομάδα είναι ο γρηγορότερος τρόπος να κερδίσετε πόντους.',
      'eg.sc.lever.lift_engagement': 'Ανεβάστε την αλληλεπίδραση στο {platform}: {rate} % έναντι σημείου αναφοράς {avg} %. Απαντήστε σε κάθε σχόλιο, ανοίξτε με ένα άγκιστρο και ζητήστε αποθηκεύσεις και κοινοποιήσεις.',
      'eg.sc.lever.add_network': 'Μόνο το {platform} φέρει τη μάρκα: ένα δεύτερο δίκτυο προσθέτει πόντους εξάπλωσης και ένα δίχτυ ασφαλείας.', 'eg.sc.lever.rebalance': 'Το {platform} κρατά το {share} % του κοινού σας: μεγαλώστε ένα άλλο δίκτυο για να μοιράσετε τον κίνδυνο.',
      'eg.sc.lever.add_figures': 'Προσθέστε τα νούμερα που λείπουν για το {platform} για πλήρη βαθμολόγηση.', 'eg.sc.lever.keep_going': 'Όλα είναι πάνω από το σημείο αναφοράς: κρατήστε τη συχνότητα και ανανεώνετε τα δημιουργικά κάθε τέσσερις εβδομάδες.', 'eg.sc.lever.need_followers': 'Συνδέστε έναν λογαριασμό ή πληκτρολογήστε αριθμό ακολούθων για να πάρετε βαθμό.',
      'eg.sc.followers': 'Ακόλουθοι', 'eg.sc.perWeek': '{n} την εβδομάδα', 'eg.sc.perPost': '{n} ανά ανάρτηση', 'eg.sc.rate': 'Ποσοστό αλληλεπίδρασης', 'eg.sc.bench': 'Αναφορά {avg} % · δυνατό {strong} % · εξαιρετικό {excellent} %',
      'eg.sc.basis.followers': 'ανά ακολούθους', 'eg.sc.basis.views': 'ανά προβολές', 'eg.sc.basis.impressions': 'ανά εμφανίσεις',
      'eg.sc.tier.excellent': 'Εξαιρετικό', 'eg.sc.tier.strong': 'Δυνατό', 'eg.sc.tier.around': 'Κοντά στην αναφορά', 'eg.sc.tier.below': 'Κάτω από την αναφορά', 'eg.sc.tier.unscored': 'Χωρίς βαθμό',
      'eg.sc.size.celebrity': 'Διασημότητα (1M+)', 'eg.sc.size.mega': 'Mega (500k+)', 'eg.sc.size.macro': 'Macro (50k+)', 'eg.sc.size.micro': 'Micro (10k+)', 'eg.sc.size.nano': 'Nano (1k+)', 'eg.sc.size.starting': 'Στην αρχή',
      'eg.sc.cadenceRange': 'Συνιστώνται {low}–{high} την εβδομάδα', 'eg.sc.targets': 'Για αυτό το κοινό μια μέση ανάρτηση παίρνει {avg} αλληλεπιδράσεις, μια δυνατή {strong}, μια εξαιρετική {excellent}.',
      'eg.sc.source': 'Πηγή', 'eg.sc.sample': '{n} πρόσφατες αναρτήσεις διαβάστηκαν', 'eg.sc.src.api': 'Από τον λογαριασμό', 'eg.sc.src.manual': 'Πληκτρολογημένα', 'eg.sc.src.api+manual': 'Από τον λογαριασμό, τα κενά πληκτρολογημένα', 'eg.sc.src.none': 'Χωρίς νούμερα ακόμη',
      'eg.sc.reason.permission': 'Αυτή η σύνδεση δεν μπορεί να διαβάσει τα νούμερα: της λείπει το {perm}. Πληκτρολογήστε τα, ή συνδέστε ξανά όταν η άδεια είναι διαθέσιμη.',
      'eg.sc.reason.plan': 'Το δίκτυο επιστρέφει τον λογαριασμό αλλά όχι τις αναρτήσεις χωρίς {perm}. Πληκτρολογήστε τα νούμερα.', 'eg.sc.reason.no_insights': 'Αυτό το δίκτυο δεν δίνει νούμερα λογαριασμού εδώ. Πληκτρολογήστε τα.',
      'eg.sc.reason.no_token': 'Συνδέστε ξανά αυτόν τον λογαριασμό στις Ρυθμίσεις.', 'eg.sc.reason.error': 'Το δίκτυο δεν απάντησε· θα γίνει νέα προσπάθεια σε μία ώρα. Πληκτρολογήστε τα νούμερα στο μεταξύ.',
      'eg.sc.unscored': 'Χωρίς βαθμό ακόμη', 'eg.sc.manual': 'Πληκτρολογήστε τα νούμερα', 'eg.sc.manual.sub': 'Πού θα τα βρείτε: στα στατιστικά του δικτύου (επαγγελματικός πίνακας Instagram, TikTok Studio, YouTube Studio, στατιστικά σελίδας LinkedIn, business hub Pinterest, στατιστικά X). Βγάλτε μέσο όρο στις 10 τελευταίες αναρτήσεις.',
      'eg.sc.m.followers': 'Ακόλουθοι', 'eg.sc.m.followers.h': 'Ακόλουθοι ή συνδρομητές του λογαριασμού σήμερα. Τα νούμερα από τον λογαριασμό υπερισχύουν των πληκτρολογημένων.',
      'eg.sc.m.posts': 'Αναρτήσεις τις τελευταίες 28 ημέρες', 'eg.sc.m.posts.h': 'Κάθε ανάρτηση, Reel, βίντεο ή Pin των τελευταίων τεσσάρων εβδομάδων. Διαιρείται με το τέσσερα για την εβδομαδιαία συχνότητα.',
      'eg.sc.m.inter': 'Μέσες αλληλεπιδράσεις ανά ανάρτηση', 'eg.sc.m.inter.h': 'Επισημάνσεις «μου αρέσει» και σχόλια (και κοινοποιήσεις και αποθηκεύσεις όπου το δίκτυο τις δείχνει), μέσος όρος των 10 τελευταίων αναρτήσεων.',
      'eg.sc.m.denom': 'Μέσες προβολές ή εμφανίσεις ανά ανάρτηση', 'eg.sc.m.denom.h': 'Μόνο για δίκτυα που βαθμολογούνται με προβολές ή εμφανίσεις (TikTok, Threads, LinkedIn, Pinterest): ο μέσος όρος των 10 τελευταίων αναρτήσεων.',
      'eg.sc.m.save': 'Αποθήκευση', 'eg.sc.m.clear': 'Καθαρισμός', 'eg.sc.m.saved': 'Τα νούμερα αποθηκεύτηκαν',
      'eg.dm.title': 'Ροές σχολίου προς μήνυμα', 'eg.dm.sub': '«Σχολιάστε ΟΔΗΓΟΣ και θα σας τον στείλουμε.» Μια ροή παρακολουθεί τα σχόλια στις αναρτήσεις που δημοσιεύετε, απαντά δημόσια σε κάθε σχόλιο που ταιριάζει και στέλνει στο άτομο προσωπικό μήνυμα με τον σύνδεσμο, τον κωδικό ή τη σελίδα κράτησης.',
      'eg.dm.new': 'Νέα ροή', 'eg.dm.empty': 'Καμία ροή ακόμη. Φτιάξτε μία για μια ανάρτηση που η λεζάντα της ζητά μια λέξη-κλειδί.', 'eg.dm.flows': 'Οι ροές σας',
      'eg.dm.account': 'Λογαριασμός', 'eg.dm.account.h': 'Η σελίδα Facebook ή ο λογαριασμός Instagram του οποίου τις αναρτήσεις παρακολουθεί η ροή. Η ροή απαντά και στέλνει μηνύματα ως αυτός ο λογαριασμός.',
      'eg.dm.post': 'Ανάρτηση', 'eg.dm.post.all': 'Κάθε ανάρτηση που δημοσιεύτηκε μέσω αυτού του λογαριασμού (τελευταίες {days} ημέρες)', 'eg.dm.post.h': 'Μία δημοσιευμένη ανάρτηση, ή κάθε ανάρτηση που δημοσίευσε ο λογαριασμός μέσω του AdPilot τις δύο τελευταίες εβδομάδες. Αναρτήσεις που δημοσιεύτηκαν αλλού δεν παρακολουθούνται.',
      'eg.dm.keywords': 'Λέξεις-κλειδιά (έως 5, χωρισμένες με κόμμα)', 'eg.dm.keywords.h': 'Ένα σχόλιο που περιέχει οποιαδήποτε από αυτές, με πεζά ή κεφαλαία, με ή χωρίς τόνους, ξεκινά τη ροή. Αφήστε κενό για να απαντάτε σε κάθε νέο σχόλιο. Οι σύντομες λέξεις ενεργοποιούνται μέσα σε άλλες λέξεις· μια μακρύτερη, ασυνήθιστη λέξη είναι ασφαλέστερη.',
      'eg.dm.offer': 'Τι παίρνουν', 'eg.dm.offer.h': 'Ορίζει το προεπιλεγμένο κείμενο των απαντήσεων και του μηνύματος. Αλλάξτε τις λέξεις ελεύθερα μετά.',
      'eg.dm.o.guide': 'Έναν οδηγό ή αρχείο', 'eg.dm.o.link': 'Έναν σύνδεσμο', 'eg.dm.o.code': 'Έναν κωδικό έκπτωσης', 'eg.dm.o.booking': 'Έναν σύνδεσμο κράτησης', 'eg.dm.o.waitlist': 'Μια λίστα αναμονής',
      'eg.dm.offerName': 'Όνομα αυτού που παίρνουν', 'eg.dm.offerName.h': 'Πώς το ονομάζει το μήνυμα: «ο οδηγός σχεδιασμού Mouflon», «η ανοιξιάτικη λίστα». Είναι και η βάση του ονόματος της ροής.',
      'eg.dm.url': 'Σύνδεσμος', 'eg.dm.url.h': 'Η σελίδα που παίρνει το άτομο: πλήρης διεύθυνση https. Στο Facebook ανοίγει από κουμπί, στο Instagram προστίθεται στο κείμενο (οι προσωπικές απαντήσεις δεν έχουν κουμπιά εκεί).',
      'eg.dm.code': 'Κωδικός έκπτωσης', 'eg.dm.code.h': 'Ο κωδικός που αναφέρει το μήνυμα, για προσφορά με έκπτωση.', 'eg.dm.linkMode': 'Ο σύνδεσμος ως', 'eg.dm.lm.button': 'Κουμπί', 'eg.dm.lm.text': 'Κείμενο στο μήνυμα',
      'eg.dm.linkMode.h': 'Το κουμπί είναι καθαρότερο στο Facebook· το κείμενο δουλεύει παντού, και στο Instagram και στον υπολογιστή.',
      'eg.dm.publicReply': 'Απάντηση και δημόσια', 'eg.dm.publicReply.h': 'Μια σύντομη δημόσια απάντηση κάτω από το σχόλιο λέει στους υπόλοιπους ότι η λέξη δουλεύει και ανεβάζει την ανάρτηση. Απενεργοποιήστε τη για να στέλνετε μόνο ιδιωτικά.',
      'eg.dm.replies': 'Δημόσιες απαντήσεις (μία ανά γραμμή, με τη σειρά)', 'eg.dm.replies.h': 'Εναλλάσσονται ώστε το νήμα να μην επαναλαμβάνει την ίδια πρόταση. Το {{mention}} γίνεται το όνομα του ατόμου. Έως 6.',
      'eg.dm.message': 'Προσωπικό μήνυμα', 'eg.dm.message.h': 'Τι λαμβάνει το άτομο στα εισερχόμενα, έως 640 χαρακτήρες. Η Meta επιτρέπει μία προσωπική απάντηση ανά σχόλιο, μέσα σε επτά ημέρες. Το Instagram τη βάζει στα Αιτήματα μηνυμάτων όταν το άτομο δεν σας ακολουθεί.',
      'eg.dm.button': 'Τίτλος κουμπιού', 'eg.dm.button.h': 'Η ετικέτα του κουμπιού που ανοίγει τον σύνδεσμο, έως 20 χαρακτήρες (μόνο Facebook).',
      'eg.dm.name': 'Όνομα ροής', 'eg.dm.name.h': 'Μόνο για τη λίστα σας. Αν μείνει κενό, φτιάχνεται από τη λέξη-κλειδί και την προσφορά.',
      'eg.dm.draft': 'Γράψτε το προεπιλεγμένο κείμενο', 'eg.dm.drafted': 'Κείμενο γραμμένο στη γλώσσα της μάρκας· επεξεργαστείτε το όπως θέλετε.',
      'eg.dm.test': 'Δοκιμή σε δείγματα σχολίων', 'eg.dm.test.h': 'Επικολλήστε μερικά πραγματικά σχόλια, ένα ανά γραμμή, για να δείτε σε ποια θα απαντούσαν οι λέξεις-κλειδιά.', 'eg.dm.test.ph': 'Ένα σχόλιο ανά γραμμή', 'eg.dm.test.go': 'Δοκιμή',
      'eg.dm.test.hit': 'απαντά ({kw})', 'eg.dm.test.miss': 'αγνοεί',
      'eg.dm.save': 'Αποθήκευση ροής', 'eg.dm.saved': 'Η ροή αποθηκεύτηκε', 'eg.dm.cancel': 'Άκυρο', 'eg.dm.delete': 'Διαγραφή', 'eg.dm.confirmDelete': 'Διαγραφή αυτής της ροής; Τα σχόλια που απαντήθηκαν μένουν απαντημένα.', 'eg.dm.deleted': 'Η ροή διαγράφηκε',
      'eg.dm.run': 'Έλεγχος τώρα', 'eg.dm.ran': 'Έλεγχος: {comments} νέα σχόλια, {matched} ταίριαξαν, {messaged} μηνύματα στάλθηκαν.', 'eg.dm.pause': 'Παύση', 'eg.dm.resume': 'Συνέχιση', 'eg.dm.edit': 'Επεξεργασία',
      'eg.dm.st.active': 'Ενεργή', 'eg.dm.st.paused': 'Σε παύση', 'eg.dm.st.needs_permission': 'Χρειάζεται άδεια', 'eg.dm.st.needs_reconnect': 'Επανασύνδεση',
      'eg.dm.stats': '{matched} ταίριαξαν · {replied} δημόσιες απαντήσεις · {messaged} μηνύματα · {failed} απέτυχαν', 'eg.dm.lastChecked': 'Έλεγχος {when}', 'eg.dm.never': 'Χωρίς έλεγχο ακόμη', 'eg.dm.everyPost': 'κάθε ανάρτηση του λογαριασμού',
      'eg.dm.cap.ok': 'Έτοιμο: αυτός ο λογαριασμός μπορεί να διαβάζει σχόλια, να απαντά και να στέλνει προσωπικά μηνύματα.',
      'eg.dm.cap.platform': 'Δεν είναι ακόμη διαθέσιμο σε αυτή την πλατφόρμα: η εφαρμογή της στη Meta δεν έχει λάβει τις άδειες μηνυμάτων ({missing}). Μπορείτε να ετοιμάσετε και να αποθηκεύσετε ροές· ξεκινούν μόλις υπάρξουν οι άδειες και συνδεθεί ξανά ο λογαριασμός.',
      'eg.dm.cap.reconnect': 'Συνδέστε ξανά αυτόν τον λογαριασμό στις Ρυθμίσεις για να δώσετε τις άδειες μηνυμάτων ({missing})· η ροή ξεκινά αμέσως μετά.',
      'eg.dm.cap.not_connected': 'Συνδέστε ξανά αυτόν τον λογαριασμό στις Ρυθμίσεις.', 'eg.dm.cap.network': 'Οι ροές τρέχουν σε σελίδες Facebook και λογαριασμούς Instagram.', 'eg.dm.cap.missing': 'Λείπουν: {missing}',
      'eg.dm.n.no_keyword': 'Χωρίς λέξη-κλειδί: κάθε νέο σχόλιο στις παρακολουθούμενες αναρτήσεις παίρνει το μήνυμα.', 'eg.dm.n.keyword_short': 'Το {keyword} είναι αρκετά σύντομο ώστε να ενεργοποιείται μέσα σε άλλες λέξεις· μια μακρύτερη, ασυνήθιστη λέξη είναι ασφαλέστερη.',
      'eg.dm.n.keyword_symbols': 'Το {keyword} δεν έχει γράμματα.', 'eg.dm.n.keyword_contains': 'Το {keyword} περιέχει ήδη το {other}, οπότε δεν προσθέτει τίποτα.',
      'eg.dm.n.reply_empty': 'Προσθέστε τουλάχιστον μία δημόσια απάντηση ή απενεργοποιήστε τις δημόσιες απαντήσεις.', 'eg.dm.n.reply_long': 'Η δημόσια απάντηση {n} ξεπερνά το όριο των {limit} χαρακτήρων.', 'eg.dm.n.reply_placeholder': 'Η δημόσια απάντηση {n} χρησιμοποιεί {value}· μόνο το {{mention}} δουλεύει εκεί.',
      'eg.dm.n.dm_empty': 'Το προσωπικό μήνυμα είναι κενό.', 'eg.dm.n.dm_long': 'Το προσωπικό μήνυμα ξεπερνά το όριο των {limit} κατά {n} χαρακτήρες.', 'eg.dm.n.url_bad': 'Ο σύνδεσμος πρέπει να είναι πλήρης διεύθυνση http(s).',
      'eg.dm.n.url_missing': 'Προσθέστε τον σύνδεσμο που ανοίγει το κουμπί.', 'eg.dm.n.button_empty': 'Το κουμπί χρειάζεται τίτλο.', 'eg.dm.n.button_long': 'Ο τίτλος του κουμπιού ξεπερνά το όριο των {limit} κατά {n} χαρακτήρες.',
      'eg.dm.n.ig_text_link': 'Οι προσωπικές απαντήσεις του Instagram δεν έχουν κουμπιά: ο σύνδεσμος προστίθεται στο κείμενο εκεί.', 'eg.dm.n.url_not_in_text': 'Το μήνυμα δεν αναφέρει τον σύνδεσμο.',
      'eg.dm.n.ig_link_mobile': 'Στο Instagram ο σύνδεσμος πατιέται στην εφαρμογή, όχι στον υπολογιστή.', 'eg.dm.n.code_missing': 'Προσθέστε τον κωδικό έκπτωσης.', 'eg.dm.n.platform': 'Επιλέξτε σελίδα Facebook ή λογαριασμό Instagram.',
      'eg.dm.keywords.ex.1.t': 'Οδηγός', 'eg.dm.keywords.ex.1.b': 'ΟΔΗΓΟΣ, οδηγό παρακαλώ',
      'eg.dm.keywords.ex.2.t': 'Τιμοκατάλογος', 'eg.dm.keywords.ex.2.b': 'ΤΙΜΗ, ΤΙΜΕΣ, πόσο κοστίζει',
      'eg.dm.message.ex.1.t': 'Οδηγός', 'eg.dm.message.ex.1.b': 'Ορίστε ο οδηγός: ένα πάτημα στο κουμπί από κάτω τον ανοίγει. Για οποιαδήποτε απορία, μια απάντηση εδώ αρκεί.',
      'eg.dm.message.ex.2.t': 'Έκπτωση', 'eg.dm.message.ex.2.b': 'Ο κωδικός είναι WELCOME10: ισχύει στο ταμείο για 7 ημέρες. Το κουμπί από κάτω ανοίγει το κατάστημα.',
      'eg.dm.how': 'Πώς λειτουργεί', 'eg.dm.how.1': 'Δημοσιεύστε μια ανάρτηση που η λεζάντα της ζητά τη λέξη-κλειδί («Σχολιάστε ΟΔΗΓΟΣ και θα σας τον στείλουμε»).',
      'eg.dm.how.2': 'Κάθε {minutes} λεπτά η ροή διαβάζει τα νέα σχόλια στις παρακολουθούμενες αναρτήσεις. Ένα σχόλιο που περιέχει λέξη-κλειδί (πεζά ή κεφαλαία, χωρίς τόνους) παίρνει τη δημόσια απάντηση και το προσωπικό μήνυμα· τα δικά σας σχόλια παραλείπονται.',
      'eg.dm.how.3': 'Η Meta επιτρέπει μία προσωπική απάντηση ανά σχόλιο, μέσα σε επτά ημέρες, μόνο από τη σελίδα ή τον λογαριασμό που κατέχει την ανάρτηση. Συζητήσεις πολλών βημάτων (ερώτηση για email, υπενθύμιση) δεν περιλαμβάνονται.'
    },
    fr: {
      'eg.nav': 'Engagement', 'eg.title': 'Engagement', 'eg.sub': 'Comment vos comptes connectés se situent face au repère de chaque réseau, et des automatisations qui répondent aux commentaires de vos publications par un message privé.',
      'eg.brand': 'Marque', 'eg.brand.h': 'La marque dont les comptes et les publications sont mesurés. Chaque marque a sa carte et ses automatisations.',
      'eg.tab.score': 'Scorecard', 'eg.tab.dm': 'Commentaire vers message', 'eg.pickBrand': 'Ajoutez d’abord une marque.', 'eg.loading': 'Chargement…',
      'eg.sc.title': 'Scorecard réseaux sociaux', 'eg.sc.sub': 'Abonnés, publications des 28 derniers jours et interactions par publication sont lus sur chaque compte connecté avec l’autorisation qu’il a déjà, puis notés face aux repères publiés pour 2026. Une lecture par heure.',
      'eg.sc.refresh': 'Relire', 'eg.sc.refreshing': 'Lecture…', 'eg.sc.updated': 'Lu {when}', 'eg.sc.grade': 'Note', 'eg.sc.of100': '{n} / 100',
      'eg.sc.grade.h': 'A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, sinon F. Le score pondère l’engagement 55, la cadence 30 et la répartition 15, en ne comptant que ce qui a pu être mesuré.',
      'eg.sc.engagement': 'Engagement', 'eg.sc.engagement.h': 'Interactions par publication rapportées à l’audience qui pouvait la voir : abonnés sur Instagram, Facebook, YouTube et X ; vues sur TikTok et Threads ; impressions sur LinkedIn et Pinterest. La moyenne du réseau vaut 50 points, un compte solide 80, un excellent 100. Pondéré par les abonnés entre vos comptes.',
      'eg.sc.cadence': 'Cadence', 'eg.sc.cadence.h': 'Publications par semaine face à la plage que chaque réseau récompense : plein de points dans la plage et jusqu’au double de son haut, proportionnel en dessous, légère pénalité bien au-dessus. Moyenne entre comptes.',
      'eg.sc.spread': 'Répartition', 'eg.sc.spread.h': 'Combien de réseaux portent la marque : un vaut 50 points, deux 65, trois 75, quatre 82, jusqu’à 100 à neuf ; moins 10 quand un seul réseau détient 85 % ou plus de votre audience.',
      'eg.sc.none': 'Rien à noter pour l’instant. Connectez une Page Facebook, un compte Instagram, YouTube, LinkedIn, Pinterest, Threads, TikTok ou X dans les Réglages, ou saisissez les chiffres à la main ci-dessous.',
      'eg.sc.based.engagement_cadence_spread': 'Noté sur l’engagement, la cadence et la répartition.', 'eg.sc.based.engagement_spread': 'Noté sur l’engagement et la répartition : ajoutez les publications par semaine pour noter aussi la cadence.',
      'eg.sc.based.cadence_spread': 'Noté sur la cadence et la répartition : ajoutez la moyenne d’interactions par publication pour noter aussi l’engagement.', 'eg.sc.based.none': 'Pas encore de note : les comptes ci-dessous ont besoin d’un nombre d’abonnés.',
      'eg.sc.lever': 'Prochain pas', 'eg.sc.lever.post_more': 'Publiez plus souvent sur {platform} : {n} par semaine aujourd’hui, {low}–{high} recommandées. Atteindre {low} par semaine est le moyen le plus rapide de gagner des points.',
      'eg.sc.lever.lift_engagement': 'Relevez l’engagement sur {platform} : {rate} % contre un repère de {avg} %. Répondez à chaque commentaire, ouvrez par une accroche et demandez des enregistrements et des partages.',
      'eg.sc.lever.add_network': 'Seul {platform} porte la marque : un second réseau ajoute des points de répartition et un filet de sécurité.', 'eg.sc.lever.rebalance': '{platform} détient {share} % de votre audience : faites grandir un autre réseau pour répartir le risque.',
      'eg.sc.lever.add_figures': 'Ajoutez les chiffres manquants pour {platform} afin de le noter complètement.', 'eg.sc.lever.keep_going': 'Tout est au-dessus du repère : gardez la cadence et renouvelez les créations toutes les quatre semaines.', 'eg.sc.lever.need_followers': 'Connectez un compte ou saisissez un nombre d’abonnés pour obtenir un score.',
      'eg.sc.followers': 'Abonnés', 'eg.sc.perWeek': '{n} par semaine', 'eg.sc.perPost': '{n} par publication', 'eg.sc.rate': 'Taux d’engagement', 'eg.sc.bench': 'Repère {avg} % · solide {strong} % · excellent {excellent} %',
      'eg.sc.basis.followers': 'par abonnés', 'eg.sc.basis.views': 'par vues', 'eg.sc.basis.impressions': 'par impressions',
      'eg.sc.tier.excellent': 'Excellent', 'eg.sc.tier.strong': 'Solide', 'eg.sc.tier.around': 'Autour du repère', 'eg.sc.tier.below': 'Sous le repère', 'eg.sc.tier.unscored': 'Non noté',
      'eg.sc.size.celebrity': 'Célébrité (1M+)', 'eg.sc.size.mega': 'Mega (500k+)', 'eg.sc.size.macro': 'Macro (50k+)', 'eg.sc.size.micro': 'Micro (10k+)', 'eg.sc.size.nano': 'Nano (1k+)', 'eg.sc.size.starting': 'Débuts',
      'eg.sc.cadenceRange': 'Recommandé {low}–{high} par semaine', 'eg.sc.targets': 'Pour cette audience, une publication moyenne reçoit {avg} interactions, une solide {strong}, une excellente {excellent}.',
      'eg.sc.source': 'Source', 'eg.sc.sample': '{n} publications récentes lues', 'eg.sc.src.api': 'Lu sur le compte', 'eg.sc.src.manual': 'Saisi à la main', 'eg.sc.src.api+manual': 'Lu sur le compte, les manques saisis à la main', 'eg.sc.src.none': 'Pas encore de chiffres',
      'eg.sc.reason.permission': 'Cette connexion ne peut pas lire les chiffres : il lui manque {perm}. Saisissez-les à la main, ou reconnectez quand l’autorisation est disponible.',
      'eg.sc.reason.plan': 'Le réseau renvoie le compte mais pas ses publications sans {perm}. Saisissez les chiffres à la main.', 'eg.sc.reason.no_insights': 'Ce réseau ne fournit pas de chiffres de compte ici. Saisissez-les à la main.',
      'eg.sc.reason.no_token': 'Reconnectez ce compte dans les Réglages.', 'eg.sc.reason.error': 'Le réseau n’a pas répondu ; nouvel essai dans une heure. Saisissez les chiffres à la main en attendant.',
      'eg.sc.unscored': 'Pas encore noté', 'eg.sc.manual': 'Saisir les chiffres', 'eg.sc.manual.sub': 'Où les trouver : les statistiques du réseau (tableau de bord professionnel Instagram, TikTok Studio, YouTube Studio, statistiques de Page LinkedIn, hub business Pinterest, statistiques X). Faites la moyenne de vos 10 dernières publications.',
      'eg.sc.m.followers': 'Abonnés', 'eg.sc.m.followers.h': 'Abonnés du compte aujourd’hui. Les chiffres lus sur le compte l’emportent sur ceux saisis.',
      'eg.sc.m.posts': 'Publications des 28 derniers jours', 'eg.sc.m.posts.h': 'Chaque publication, Reel, vidéo ou Épingle des quatre dernières semaines. Divisé par quatre pour la cadence hebdomadaire.',
      'eg.sc.m.inter': 'Interactions moyennes par publication', 'eg.sc.m.inter.h': 'J’aime plus commentaires (plus partages et enregistrements quand le réseau les montre), en moyenne sur vos 10 dernières publications.',
      'eg.sc.m.denom': 'Vues ou impressions moyennes par publication', 'eg.sc.m.denom.h': 'Seulement pour les réseaux notés par vues ou impressions (TikTok, Threads, LinkedIn, Pinterest) : la moyenne de vos 10 dernières publications.',
      'eg.sc.m.save': 'Enregistrer', 'eg.sc.m.clear': 'Effacer', 'eg.sc.m.saved': 'Chiffres enregistrés',
      'eg.dm.title': 'Automatisations commentaire vers message', 'eg.dm.sub': '« Commentez GUIDE et nous vous l’envoyons. » Une automatisation surveille les commentaires des publications que vous publiez, répond en public à chaque commentaire correspondant et envoie à la personne un message privé avec le lien, le code ou la page de réservation.',
      'eg.dm.new': 'Nouvelle automatisation', 'eg.dm.empty': 'Aucune automatisation pour l’instant. Créez-en une pour une publication dont la légende invite à un mot-clé.', 'eg.dm.flows': 'Vos automatisations',
      'eg.dm.account': 'Compte', 'eg.dm.account.h': 'La Page Facebook ou le compte Instagram dont l’automatisation surveille les publications. Elle répond et écrit en tant que ce compte.',
      'eg.dm.post': 'Publication', 'eg.dm.post.all': 'Chaque publication publiée via ce compte ({days} derniers jours)', 'eg.dm.post.h': 'Une publication, ou chaque publication que ce compte a publiée via AdPilot ces deux dernières semaines. Les publications publiées ailleurs ne sont pas surveillées.',
      'eg.dm.keywords': 'Mots-clés (jusqu’à 5, séparés par des virgules)', 'eg.dm.keywords.h': 'Un commentaire qui contient l’un d’eux, en majuscules ou minuscules, avec ou sans accents, déclenche l’automatisation. Laissez vide pour répondre à chaque nouveau commentaire. Les mots courts se déclenchent à l’intérieur d’autres mots ; un mot plus long et inhabituel est plus sûr.',
      'eg.dm.offer': 'Ce qu’ils reçoivent', 'eg.dm.offer.h': 'Définit le texte par défaut des réponses et du message. Changez les mots librement ensuite.',
      'eg.dm.o.guide': 'Un guide ou un fichier', 'eg.dm.o.link': 'Un lien', 'eg.dm.o.code': 'Un code de réduction', 'eg.dm.o.booking': 'Un lien de réservation', 'eg.dm.o.waitlist': 'Une liste d’attente',
      'eg.dm.offerName': 'Nom de ce qu’ils reçoivent', 'eg.dm.offerName.h': 'Comment le message le nomme : « le guide de planification Mouflon », « la check-list de printemps ». C’est aussi la base du nom de l’automatisation.',
      'eg.dm.url': 'Lien', 'eg.dm.url.h': 'La page que la personne reçoit : une adresse https complète. Sur Facebook elle s’ouvre par un bouton, sur Instagram elle est ajoutée au texte (les réponses privées n’y ont pas de boutons).',
      'eg.dm.code': 'Code de réduction', 'eg.dm.code.h': 'Le code que le message cite, pour une offre de réduction.', 'eg.dm.linkMode': 'Le lien en', 'eg.dm.lm.button': 'Bouton', 'eg.dm.lm.text': 'Texte dans le message',
      'eg.dm.linkMode.h': 'Un bouton est plus net sur Facebook ; le texte fonctionne partout, y compris sur Instagram et sur ordinateur.',
      'eg.dm.publicReply': 'Répondre aussi en public', 'eg.dm.publicReply.h': 'Une courte réponse publique sous le commentaire dit aux autres que le mot fonctionne et fait monter la publication. Désactivez-la pour écrire en silence.',
      'eg.dm.replies': 'Réponses publiques (une par ligne, à tour de rôle)', 'eg.dm.replies.h': 'En rotation pour que le fil ne répète pas la même phrase. {{mention}} devient le nom de la personne. Jusqu’à 6.',
      'eg.dm.message': 'Message privé', 'eg.dm.message.h': 'Ce que la personne reçoit dans sa boîte, 640 caractères au plus. Meta autorise une réponse privée par commentaire, sous sept jours. Instagram la place dans les Invitations quand la personne ne vous suit pas.',
      'eg.dm.button': 'Titre du bouton', 'eg.dm.button.h': 'Le libellé du bouton qui ouvre le lien, 20 caractères au plus (Facebook seulement).',
      'eg.dm.name': 'Nom de l’automatisation', 'eg.dm.name.h': 'Pour votre liste seulement. Laissé vide, il est formé du mot-clé et de l’offre.',
      'eg.dm.draft': 'Écrire le texte par défaut', 'eg.dm.drafted': 'Texte écrit dans la langue de la marque ; modifiez-le à votre guise.',
      'eg.dm.test': 'Tester sur des commentaires', 'eg.dm.test.h': 'Collez quelques commentaires réels, un par ligne, pour voir auxquels les mots-clés répondraient.', 'eg.dm.test.ph': 'Un commentaire par ligne', 'eg.dm.test.go': 'Tester',
      'eg.dm.test.hit': 'répond ({kw})', 'eg.dm.test.miss': 'ignore',
      'eg.dm.save': 'Enregistrer l’automatisation', 'eg.dm.saved': 'Automatisation enregistrée', 'eg.dm.cancel': 'Annuler', 'eg.dm.delete': 'Supprimer', 'eg.dm.confirmDelete': 'Supprimer cette automatisation ? Les commentaires déjà traités le restent.', 'eg.dm.deleted': 'Automatisation supprimée',
      'eg.dm.run': 'Vérifier maintenant', 'eg.dm.ran': 'Vérifié : {comments} nouveaux commentaires, {matched} correspondants, {messaged} messages envoyés.', 'eg.dm.pause': 'Mettre en pause', 'eg.dm.resume': 'Reprendre', 'eg.dm.edit': 'Modifier',
      'eg.dm.st.active': 'Actif', 'eg.dm.st.paused': 'En pause', 'eg.dm.st.needs_permission': 'Autorisation requise', 'eg.dm.st.needs_reconnect': 'Reconnecter',
      'eg.dm.stats': '{matched} correspondants · {replied} réponses publiques · {messaged} messages · {failed} échecs', 'eg.dm.lastChecked': 'Vérifié {when}', 'eg.dm.never': 'Pas encore vérifié', 'eg.dm.everyPost': 'chaque publication du compte',
      'eg.dm.cap.ok': 'Prêt : ce compte peut lire les commentaires, répondre et envoyer des messages privés.',
      'eg.dm.cap.platform': 'Pas encore disponible sur cette plateforme : son application Meta n’a pas reçu les autorisations de messagerie ({missing}). Vous pouvez préparer et enregistrer des automatisations ; elles démarrent quand les autorisations sont là et que le compte est reconnecté.',
      'eg.dm.cap.reconnect': 'Reconnectez ce compte dans les Réglages pour accorder les autorisations de messagerie ({missing}) ; l’automatisation démarre aussitôt.',
      'eg.dm.cap.not_connected': 'Reconnectez ce compte dans les Réglages.', 'eg.dm.cap.network': 'Les automatisations fonctionnent sur les Pages Facebook et les comptes Instagram.', 'eg.dm.cap.missing': 'Manque : {missing}',
      'eg.dm.n.no_keyword': 'Sans mot-clé : chaque nouveau commentaire des publications surveillées reçoit le message.', 'eg.dm.n.keyword_short': '{keyword} est assez court pour se déclencher à l’intérieur d’autres mots ; un mot plus long et inhabituel est plus sûr.',
      'eg.dm.n.keyword_symbols': '{keyword} n’a pas de lettres.', 'eg.dm.n.keyword_contains': '{keyword} contient déjà {other}, il n’ajoute donc rien.',
      'eg.dm.n.reply_empty': 'Ajoutez au moins une réponse publique, ou désactivez les réponses publiques.', 'eg.dm.n.reply_long': 'La réponse publique {n} dépasse la limite de {limit} caractères.', 'eg.dm.n.reply_placeholder': 'La réponse publique {n} utilise {value} ; seul {{mention}} fonctionne ici.',
      'eg.dm.n.dm_empty': 'Le message privé est vide.', 'eg.dm.n.dm_long': 'Le message privé dépasse la limite de {limit} de {n} caractères.', 'eg.dm.n.url_bad': 'Le lien doit être une adresse http(s) complète.',
      'eg.dm.n.url_missing': 'Ajoutez le lien que le bouton ouvre.', 'eg.dm.n.button_empty': 'Le bouton a besoin d’un titre.', 'eg.dm.n.button_long': 'Le titre du bouton dépasse la limite de {limit} de {n} caractères.',
      'eg.dm.n.ig_text_link': 'Les réponses privées Instagram n’ont pas de boutons : le lien y est ajouté au texte.', 'eg.dm.n.url_not_in_text': 'Le message ne mentionne jamais le lien.',
      'eg.dm.n.ig_link_mobile': 'Sur Instagram le lien se touche dans l’application, pas sur ordinateur.', 'eg.dm.n.code_missing': 'Ajoutez le code de réduction.', 'eg.dm.n.platform': 'Choisissez une Page Facebook ou un compte Instagram.',
      'eg.dm.keywords.ex.1.t': 'Guide', 'eg.dm.keywords.ex.1.b': 'GUIDE, guide svp',
      'eg.dm.keywords.ex.2.t': 'Tarifs', 'eg.dm.keywords.ex.2.b': 'PRIX, TARIF, combien',
      'eg.dm.message.ex.1.t': 'Guide', 'eg.dm.message.ex.1.b': 'Voici le guide demandé : le bouton ci-dessous l’ouvre. En cas de question, il suffit de répondre ici.',
      'eg.dm.message.ex.2.t': 'Réduction', 'eg.dm.message.ex.2.b': 'Le code est WELCOME10 : il fonctionne au paiement pendant 7 jours. Le bouton ci-dessous ouvre la boutique.',
      'eg.dm.how': 'Comment ça marche', 'eg.dm.how.1': 'Publiez une publication dont la légende invite au mot-clé (« Commentez GUIDE et nous vous l’envoyons »).',
      'eg.dm.how.2': 'Toutes les {minutes} minutes, l’automatisation lit les nouveaux commentaires des publications surveillées. Un commentaire contenant un mot-clé (majuscules ou minuscules, accents ignorés) reçoit la réponse publique et le message privé ; vos propres commentaires sont ignorés.',
      'eg.dm.how.3': 'Meta autorise une réponse privée par commentaire, sous sept jours, seulement depuis la Page ou le compte qui possède la publication. Les conversations en plusieurs étapes (une question d’e-mail, une relance) n’en font pas partie.'
    },
    de: {
      'eg.nav': 'Engagement', 'eg.title': 'Engagement', 'eg.sub': 'Wie Ihre verbundenen Konten gegenüber dem Richtwert jedes Netzwerks abschneiden, und Abläufe, die Kommentare unter Ihren Beiträgen mit einer privaten Nachricht beantworten.',
      'eg.brand': 'Marke', 'eg.brand.h': 'Die Marke, deren Konten und Beiträge gemessen werden. Jede Marke hat ihre eigene Karte und ihre eigenen Abläufe.',
      'eg.tab.score': 'Scorecard', 'eg.tab.dm': 'Kommentar zu Nachricht', 'eg.pickBrand': 'Legen Sie zuerst eine Marke an.', 'eg.loading': 'Wird geladen…',
      'eg.sc.title': 'Social-Media-Scorecard', 'eg.sc.sub': 'Follower, Beiträge der letzten 28 Tage und Interaktionen pro Beitrag werden aus jedem verbundenen Konto mit der bereits erteilten Berechtigung gelesen und gegen veröffentlichte Richtwerte für 2026 bewertet. Eine Lesung pro Stunde.',
      'eg.sc.refresh': 'Neu lesen', 'eg.sc.refreshing': 'Wird gelesen…', 'eg.sc.updated': 'Gelesen {when}', 'eg.sc.grade': 'Note', 'eg.sc.of100': '{n} / 100',
      'eg.sc.grade.h': 'A ≥ 85, B ≥ 70, C ≥ 55, D ≥ 40, sonst F. Die Punktzahl gewichtet Engagement 55, Frequenz 30 und Verteilung 15 und zählt nur, was gemessen werden konnte.',
      'eg.sc.engagement': 'Engagement', 'eg.sc.engagement.h': 'Interaktionen pro Beitrag bezogen auf das Publikum, das ihn sehen konnte: Follower auf Instagram, Facebook, YouTube und X; Aufrufe auf TikTok und Threads; Impressionen auf LinkedIn und Pinterest. Der Netzwerkdurchschnitt ist 50 Punkte wert, ein starkes Konto 80, ein exzellentes 100. Über Ihre Konten nach Followern gewichtet.',
      'eg.sc.cadence': 'Frequenz', 'eg.sc.cadence.h': 'Beiträge pro Woche gegenüber dem Bereich, den jedes Netzwerk belohnt: volle Punkte im Bereich und bis zum Doppelten seiner Obergrenze, anteilig darunter, ein milder Abzug weit darüber. Durchschnitt über die Konten.',
      'eg.sc.spread': 'Verteilung', 'eg.sc.spread.h': 'Auf wie vielen Netzwerken die Marke vertreten ist: eines ergibt 50 Punkte, zwei 65, drei 75, vier 82, bis 100 bei neun; minus 10, wenn ein einziges Netzwerk 85 % oder mehr Ihres Publikums hält.',
      'eg.sc.none': 'Noch nichts zu bewerten. Verbinden Sie unter Einstellungen eine Facebook-Seite, ein Instagram-, YouTube-, LinkedIn-, Pinterest-, Threads-, TikTok- oder X-Konto, oder tragen Sie die Zahlen unten von Hand ein.',
      'eg.sc.based.engagement_cadence_spread': 'Bewertet nach Engagement, Frequenz und Verteilung.', 'eg.sc.based.engagement_spread': 'Bewertet nach Engagement und Verteilung: ergänzen Sie Beiträge pro Woche, um auch die Frequenz zu bewerten.',
      'eg.sc.based.cadence_spread': 'Bewertet nach Frequenz und Verteilung: ergänzen Sie die durchschnittlichen Interaktionen pro Beitrag, um auch das Engagement zu bewerten.', 'eg.sc.based.none': 'Noch keine Note: die Konten unten brauchen eine Followerzahl.',
      'eg.sc.lever': 'Nächster Schritt', 'eg.sc.lever.post_more': 'Posten Sie öfter auf {platform}: derzeit {n} pro Woche, empfohlen {low}–{high}. {low} pro Woche zu erreichen ist der schnellste Weg zu mehr Punkten.',
      'eg.sc.lever.lift_engagement': 'Heben Sie das Engagement auf {platform}: {rate} % gegenüber einem Richtwert von {avg} %. Antworten Sie auf jeden Kommentar, beginnen Sie mit einem Hook und bitten Sie um Speichern und Teilen.',
      'eg.sc.lever.add_network': 'Nur {platform} trägt die Marke: ein zweites Netzwerk bringt Verteilungspunkte und ein Sicherheitsnetz.', 'eg.sc.lever.rebalance': '{platform} hält {share} % Ihres Publikums: bauen Sie ein weiteres Netzwerk auf, um das Risiko zu streuen.',
      'eg.sc.lever.add_figures': 'Ergänzen Sie die fehlenden Zahlen für {platform}, um es vollständig zu bewerten.', 'eg.sc.lever.keep_going': 'Alles liegt über dem Richtwert: Frequenz halten und die Motive alle vier Wochen erneuern.', 'eg.sc.lever.need_followers': 'Verbinden Sie ein Konto oder tragen Sie eine Followerzahl ein, um eine Punktzahl zu erhalten.',
      'eg.sc.followers': 'Follower', 'eg.sc.perWeek': '{n} pro Woche', 'eg.sc.perPost': '{n} pro Beitrag', 'eg.sc.rate': 'Engagement-Rate', 'eg.sc.bench': 'Richtwert {avg} % · stark {strong} % · exzellent {excellent} %',
      'eg.sc.basis.followers': 'nach Followern', 'eg.sc.basis.views': 'nach Aufrufen', 'eg.sc.basis.impressions': 'nach Impressionen',
      'eg.sc.tier.excellent': 'Exzellent', 'eg.sc.tier.strong': 'Stark', 'eg.sc.tier.around': 'Um den Richtwert', 'eg.sc.tier.below': 'Unter dem Richtwert', 'eg.sc.tier.unscored': 'Nicht bewertet',
      'eg.sc.size.celebrity': 'Celebrity (1M+)', 'eg.sc.size.mega': 'Mega (500k+)', 'eg.sc.size.macro': 'Macro (50k+)', 'eg.sc.size.micro': 'Micro (10k+)', 'eg.sc.size.nano': 'Nano (1k+)', 'eg.sc.size.starting': 'Am Anfang',
      'eg.sc.cadenceRange': 'Empfohlen {low}–{high} pro Woche', 'eg.sc.targets': 'Für dieses Publikum erhält ein durchschnittlicher Beitrag {avg} Interaktionen, ein starker {strong}, ein exzellenter {excellent}.',
      'eg.sc.source': 'Quelle', 'eg.sc.sample': '{n} aktuelle Beiträge gelesen', 'eg.sc.src.api': 'Aus dem Konto gelesen', 'eg.sc.src.manual': 'Von Hand eingetragen', 'eg.sc.src.api+manual': 'Aus dem Konto gelesen, Lücken von Hand eingetragen', 'eg.sc.src.none': 'Noch keine Zahlen',
      'eg.sc.reason.permission': 'Diese Verbindung kann die Zahlen nicht lesen: ihr fehlt {perm}. Tragen Sie sie von Hand ein oder verbinden Sie neu, sobald die Berechtigung verfügbar ist.',
      'eg.sc.reason.plan': 'Das Netzwerk liefert ohne {perm} das Konto, aber nicht seine Beiträge. Tragen Sie die Zahlen von Hand ein.', 'eg.sc.reason.no_insights': 'Dieses Netzwerk liefert hier keine Kontozahlen. Tragen Sie sie von Hand ein.',
      'eg.sc.reason.no_token': 'Verbinden Sie dieses Konto unter Einstellungen neu.', 'eg.sc.reason.error': 'Das Netzwerk hat nicht geantwortet; in einer Stunde wird es erneut versucht. Tragen Sie die Zahlen inzwischen von Hand ein.',
      'eg.sc.unscored': 'Noch nicht bewertet', 'eg.sc.manual': 'Zahlen eintragen', 'eg.sc.manual.sub': 'Wo Sie sie finden: in den Statistiken des Netzwerks (Instagram-Profi-Dashboard, TikTok Studio, YouTube Studio, LinkedIn-Seitenanalyse, Pinterest Business Hub, X-Analytics). Mitteln Sie Ihre letzten 10 Beiträge.',
      'eg.sc.m.followers': 'Follower', 'eg.sc.m.followers.h': 'Follower oder Abonnenten des Kontos heute. Aus dem Konto gelesene Zahlen gehen vor eingetragenen.',
      'eg.sc.m.posts': 'Beiträge der letzten 28 Tage', 'eg.sc.m.posts.h': 'Jeder Beitrag, jedes Reel, Video oder jede Pin der letzten vier Wochen. Durch vier geteilt ergibt das die Wochenfrequenz.',
      'eg.sc.m.inter': 'Durchschnittliche Interaktionen pro Beitrag', 'eg.sc.m.inter.h': 'Likes plus Kommentare (plus Teilen und Speichern, wo das Netzwerk sie zeigt), gemittelt über Ihre letzten 10 Beiträge.',
      'eg.sc.m.denom': 'Durchschnittliche Aufrufe oder Impressionen pro Beitrag', 'eg.sc.m.denom.h': 'Nur für Netzwerke, die nach Aufrufen oder Impressionen bewertet werden (TikTok, Threads, LinkedIn, Pinterest): der Durchschnitt Ihrer letzten 10 Beiträge.',
      'eg.sc.m.save': 'Zahlen speichern', 'eg.sc.m.clear': 'Löschen', 'eg.sc.m.saved': 'Zahlen gespeichert',
      'eg.dm.title': 'Kommentar-zu-Nachricht-Abläufe', 'eg.dm.sub': '„Kommentieren Sie GUIDE und wir schicken ihn Ihnen.“ Ein Ablauf beobachtet die Kommentare unter Ihren veröffentlichten Beiträgen, antwortet öffentlich auf jeden passenden und schickt der Person eine private Nachricht mit dem Link, dem Code oder der Buchungsseite.',
      'eg.dm.new': 'Neuer Ablauf', 'eg.dm.empty': 'Noch keine Abläufe. Legen Sie einen für einen Beitrag an, dessen Text zu einem Stichwort einlädt.', 'eg.dm.flows': 'Ihre Abläufe',
      'eg.dm.account': 'Konto', 'eg.dm.account.h': 'Die Facebook-Seite oder das Instagram-Konto, dessen Beiträge der Ablauf beobachtet. Der Ablauf antwortet und schreibt als dieses Konto.',
      'eg.dm.post': 'Beitrag', 'eg.dm.post.all': 'Jeder über dieses Konto veröffentlichte Beitrag (letzte {days} Tage)', 'eg.dm.post.h': 'Ein veröffentlichter Beitrag oder jeder Beitrag, den dieses Konto in den letzten zwei Wochen über AdPilot veröffentlicht hat. Anderswo veröffentlichte Beiträge werden nicht beobachtet.',
      'eg.dm.keywords': 'Stichwörter (bis zu 5, durch Komma getrennt)', 'eg.dm.keywords.h': 'Ein Kommentar, der eines davon enthält, groß oder klein geschrieben, mit oder ohne Akzente, startet den Ablauf. Leer lassen, um jeden neuen Kommentar zu beantworten. Kurze Wörter lösen auch innerhalb anderer Wörter aus; ein längeres, ungewöhnliches Wort ist sicherer.',
      'eg.dm.offer': 'Was sie erhalten', 'eg.dm.offer.h': 'Bestimmt den Standardtext der Antworten und der Nachricht. Ändern Sie die Worte danach frei.',
      'eg.dm.o.guide': 'Einen Guide oder eine Datei', 'eg.dm.o.link': 'Einen Link', 'eg.dm.o.code': 'Einen Rabattcode', 'eg.dm.o.booking': 'Einen Buchungslink', 'eg.dm.o.waitlist': 'Eine Warteliste',
      'eg.dm.offerName': 'Name dessen, was sie erhalten', 'eg.dm.offerName.h': 'Wie die Nachricht es nennt: „der Mouflon-Planungsguide“, „die Frühjahrs-Checkliste“. Auch die Grundlage des Ablaufnamens.',
      'eg.dm.url': 'Link', 'eg.dm.url.h': 'Die Seite, die die Person erhält: eine vollständige https-Adresse. Auf Facebook öffnet sie sich über einen Button, auf Instagram wird sie in den Text gesetzt (private Antworten haben dort keine Buttons).',
      'eg.dm.code': 'Rabattcode', 'eg.dm.code.h': 'Der Code, den die Nachricht nennt, bei einem Rabattangebot.', 'eg.dm.linkMode': 'Link als', 'eg.dm.lm.button': 'Button', 'eg.dm.lm.text': 'Text in der Nachricht',
      'eg.dm.linkMode.h': 'Ein Button ist auf Facebook sauberer; Text funktioniert überall, auch auf Instagram und am Computer.',
      'eg.dm.publicReply': 'Auch öffentlich antworten', 'eg.dm.publicReply.h': 'Eine kurze öffentliche Antwort unter dem Kommentar zeigt allen anderen, dass das Stichwort funktioniert, und hebt den Beitrag. Abschalten, um nur privat zu schreiben.',
      'eg.dm.replies': 'Öffentliche Antworten (eine pro Zeile, der Reihe nach)', 'eg.dm.replies.h': 'Im Wechsel, damit der Thread nicht denselben Satz wiederholt. {{mention}} wird zum Namen der Person. Bis zu 6.',
      'eg.dm.message': 'Private Nachricht', 'eg.dm.message.h': 'Was die Person im Posteingang erhält, höchstens 640 Zeichen. Meta erlaubt eine private Antwort pro Kommentar, innerhalb von sieben Tagen. Instagram legt sie unter Nachrichtenanfragen ab, wenn die Person Ihnen nicht folgt.',
      'eg.dm.button': 'Button-Titel', 'eg.dm.button.h': 'Die Beschriftung des Buttons, der den Link öffnet, höchstens 20 Zeichen (nur Facebook).',
      'eg.dm.name': 'Name des Ablaufs', 'eg.dm.name.h': 'Nur für Ihre Liste. Leer gelassen wird er aus Stichwort und Angebot gebildet.',
      'eg.dm.draft': 'Standardtext schreiben', 'eg.dm.drafted': 'Text in der Sprache der Marke geschrieben; passen Sie ihn nach Belieben an.',
      'eg.dm.test': 'An Beispielkommentaren testen', 'eg.dm.test.h': 'Fügen Sie ein paar echte Kommentare ein, einen pro Zeile, um zu sehen, welche die Stichwörter beantworten würden.', 'eg.dm.test.ph': 'Ein Kommentar pro Zeile', 'eg.dm.test.go': 'Testen',
      'eg.dm.test.hit': 'antwortet ({kw})', 'eg.dm.test.miss': 'ignoriert',
      'eg.dm.save': 'Ablauf speichern', 'eg.dm.saved': 'Ablauf gespeichert', 'eg.dm.cancel': 'Abbrechen', 'eg.dm.delete': 'Löschen', 'eg.dm.confirmDelete': 'Diesen Ablauf löschen? Bereits beantwortete Kommentare bleiben beantwortet.', 'eg.dm.deleted': 'Ablauf gelöscht',
      'eg.dm.run': 'Jetzt prüfen', 'eg.dm.ran': 'Geprüft: {comments} neue Kommentare, {matched} passend, {messaged} Nachrichten gesendet.', 'eg.dm.pause': 'Pausieren', 'eg.dm.resume': 'Fortsetzen', 'eg.dm.edit': 'Bearbeiten',
      'eg.dm.st.active': 'Aktiv', 'eg.dm.st.paused': 'Pausiert', 'eg.dm.st.needs_permission': 'Berechtigung fehlt', 'eg.dm.st.needs_reconnect': 'Neu verbinden',
      'eg.dm.stats': '{matched} passend · {replied} öffentliche Antworten · {messaged} Nachrichten · {failed} fehlgeschlagen', 'eg.dm.lastChecked': 'Geprüft {when}', 'eg.dm.never': 'Noch nicht geprüft', 'eg.dm.everyPost': 'jeder Beitrag des Kontos',
      'eg.dm.cap.ok': 'Bereit: dieses Konto kann Kommentare lesen, antworten und private Nachrichten senden.',
      'eg.dm.cap.platform': 'Auf dieser Plattform noch nicht verfügbar: ihre Meta-App hat die Nachrichten-Berechtigungen ({missing}) noch nicht erhalten. Sie können Abläufe vorbereiten und speichern; sie starten, sobald die Berechtigungen vorliegen und das Konto neu verbunden ist.',
      'eg.dm.cap.reconnect': 'Verbinden Sie dieses Konto unter Einstellungen neu, um die Nachrichten-Berechtigungen ({missing}) zu erteilen; der Ablauf startet gleich danach.',
      'eg.dm.cap.not_connected': 'Verbinden Sie dieses Konto unter Einstellungen neu.', 'eg.dm.cap.network': 'Abläufe laufen auf Facebook-Seiten und Instagram-Konten.', 'eg.dm.cap.missing': 'Fehlt: {missing}',
      'eg.dm.n.no_keyword': 'Kein Stichwort: jeder neue Kommentar unter den beobachteten Beiträgen erhält die Nachricht.', 'eg.dm.n.keyword_short': '{keyword} ist kurz genug, um innerhalb anderer Wörter auszulösen; ein längeres, ungewöhnliches Wort ist sicherer.',
      'eg.dm.n.keyword_symbols': '{keyword} enthält keine Buchstaben.', 'eg.dm.n.keyword_contains': '{keyword} enthält bereits {other} und fügt daher nichts hinzu.',
      'eg.dm.n.reply_empty': 'Fügen Sie mindestens eine öffentliche Antwort hinzu oder schalten Sie öffentliche Antworten ab.', 'eg.dm.n.reply_long': 'Die öffentliche Antwort {n} überschreitet das Limit von {limit} Zeichen.', 'eg.dm.n.reply_placeholder': 'Die öffentliche Antwort {n} verwendet {value}; dort funktioniert nur {{mention}}.',
      'eg.dm.n.dm_empty': 'Die private Nachricht ist leer.', 'eg.dm.n.dm_long': 'Die private Nachricht überschreitet das Limit von {limit} um {n} Zeichen.', 'eg.dm.n.url_bad': 'Der Link muss eine vollständige http(s)-Adresse sein.',
      'eg.dm.n.url_missing': 'Fügen Sie den Link hinzu, den der Button öffnet.', 'eg.dm.n.button_empty': 'Der Button braucht einen Titel.', 'eg.dm.n.button_long': 'Der Button-Titel überschreitet das Limit von {limit} um {n} Zeichen.',
      'eg.dm.n.ig_text_link': 'Private Instagram-Antworten haben keine Buttons: der Link wird dort in den Text gesetzt.', 'eg.dm.n.url_not_in_text': 'Die Nachricht erwähnt den Link nicht.',
      'eg.dm.n.ig_link_mobile': 'Auf Instagram ist der Link in der App antippbar, nicht am Computer.', 'eg.dm.n.code_missing': 'Fügen Sie den Rabattcode hinzu.', 'eg.dm.n.platform': 'Wählen Sie eine Facebook-Seite oder ein Instagram-Konto.',
      'eg.dm.keywords.ex.1.t': 'Guide', 'eg.dm.keywords.ex.1.b': 'GUIDE, Guide bitte',
      'eg.dm.keywords.ex.2.t': 'Preisliste', 'eg.dm.keywords.ex.2.b': 'PREIS, PREISE, was kostet',
      'eg.dm.message.ex.1.t': 'Guide', 'eg.dm.message.ex.1.b': 'Hier ist der gewünschte Guide: ein Tipp auf den Button unten öffnet ihn. Bei Fragen genügt eine Antwort hier.',
      'eg.dm.message.ex.2.t': 'Rabatt', 'eg.dm.message.ex.2.b': 'Der Code lautet WELCOME10: er gilt 7 Tage an der Kasse. Der Button unten öffnet den Shop.',
      'eg.dm.how': 'So funktioniert es', 'eg.dm.how.1': 'Veröffentlichen Sie einen Beitrag, dessen Text zum Stichwort einlädt („Kommentieren Sie GUIDE und wir schicken ihn Ihnen“).',
      'eg.dm.how.2': 'Alle {minutes} Minuten liest der Ablauf die neuen Kommentare unter den beobachteten Beiträgen. Ein Kommentar mit einem Stichwort (groß oder klein, Akzente ignoriert) erhält die öffentliche Antwort und die private Nachricht; Ihre eigenen Kommentare werden übersprungen.',
      'eg.dm.how.3': 'Meta erlaubt eine private Antwort pro Kommentar, innerhalb von sieben Tagen, nur von der Seite oder dem Konto, dem der Beitrag gehört. Mehrstufige Gespräche (eine E-Mail-Frage, eine Erinnerung) gehören nicht dazu.'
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
      else if (k === 'checked') e.checked = !!v;
      else e.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) { if (c != null && c !== false) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function hint(key, label) { return (typeof AP.hint === 'function') ? AP.hint(key, label) : null; }
  function lbl(key, input, label) {
    var text = label || T(key);
    var lab = h('label', { cls: 'eg-lbl', text: text });
    var q = hint(key + '.h', text);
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
  function locale() { try { return (AP.i18n.locale && AP.i18n.locale()) || document.documentElement.lang || 'en'; } catch (_) { return 'en'; } }
  function num(v, d) { var n = Number(v); if (v == null || !isFinite(n)) return '—'; try { return n.toLocaleString(locale(), { maximumFractionDigits: d == null ? 1 : d }); } catch (_) { return String(n); } }
  function when(iso) { if (!iso) return ''; try { return new Date(iso).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' }); } catch (_) { return String(iso); } }
  function errText(e) { return (e && (e.message || e.detail || e.code)) ? String(e.message || e.detail || e.code) : 'Error'; }
  function errNotes(e) {
    var d = e && (e.detail || (e.data && e.data.detail) || (e.body && e.body.detail));
    return d && d.notes ? d.notes : null;
  }
  var NET = { meta: 'Facebook', instagram: 'Instagram', youtube: 'YouTube', google: 'YouTube', tiktok: 'TikTok', linkedin: 'LinkedIn', x: 'X', threads: 'Threads', pinterest: 'Pinterest', reddit: 'Reddit', snapchat: 'Snapchat', google_business: 'Google Business Profile' };
  function netName(p) { return NET[p] || p || ''; }

  if (!document.getElementById('eg-css')) {
    document.head.appendChild(h('style', { id: 'eg-css', text:
      '.eg{max-width:none}.eg-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px}' +
      '.eg-head h1{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.02em;margin-right:auto}' +
      '.eg>.eg-sub{color:var(--ink);font-size:13.5px;max-width:760px;margin:0 0 14px}.eg-sub{font-size:12.5px;color:var(--muted)}.eg-note{font-size:12px;color:var(--muted);margin-top:6px}' +
      '.eg-tabs{display:flex;gap:6px;margin:0 0 16px;flex-wrap:wrap}.eg-tab{border:1px solid var(--line2);background:var(--inner);color:var(--ink);border-radius:999px;min-height:40px;padding:8px 16px;font:600 13px var(--fb);cursor:pointer}' +
      '.eg-tab.on{background:var(--solid);color:var(--on-solid);border-color:transparent}.eg-tab:focus-visible{outline:2px solid var(--focus);outline-offset:2px}' +
      '.eg-card{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-card);padding:20px 22px;margin-bottom:18px;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '.eg-card h2{font-family:var(--fd);font-size:16px;font-weight:700;margin-bottom:8px;position:relative;padding-bottom:9px}' +
      '.eg-card h2::after{content:"";position:absolute;left:0;bottom:0;width:26px;height:3px;border-radius:2px;background:linear-gradient(90deg,var(--accent),var(--clay))}' +
      '.eg-lbl{display:block;font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:12px 0 5px}' +
      '.eg .inp{font-size:13.5px}.eg select.inp{padding-right:30px}.eg textarea.inp{min-height:56px;resize:vertical}.eg input[type=checkbox]{accent-color:var(--accent)}' +
      '.eg-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 14px}.eg-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}' +
      '.eg-chk{display:inline-flex;align-items:center;gap:6px;font-size:13px;min-height:32px;margin:12px 4px 2px 0}.eg .btn.sm{padding:6px 12px;font-size:12.5px;min-height:34px}' +
      '.eg-hero{display:grid;grid-template-columns:auto minmax(0,1fr);gap:18px 24px;align-items:center}' +
      '.eg-grade{width:112px;height:112px;border-radius:28px;display:grid;place-items:center;background:var(--solid);color:var(--on-solid);font-family:var(--fd);font-size:56px;font-weight:800;letter-spacing:-.04em;box-shadow:var(--shadow-btn)}' +
      '.eg-grade.g-A{background:var(--ok-ink)}.eg-grade.g-D,.eg-grade.g-F{background:var(--bad-solid)}.eg-grade.g-C{background:var(--clay)}.eg-grade.none{background:var(--wash);color:var(--muted);font-size:30px}' +
      '.eg-bars{display:grid;gap:10px}.eg-bar{display:grid;grid-template-columns:130px minmax(0,1fr) 44px;gap:10px;align-items:center;font-size:13px}.eg-bar .rail{height:8px;border-radius:999px;background:var(--wash);overflow:hidden}.eg-bar .fill{height:100%;background:var(--accent);border-radius:999px}' +
      '.eg-bar .pc{font-family:var(--fm);font-size:12px;text-align:right}.eg-bar .k{display:flex;align-items:center;gap:4px}' +
      '.eg-lever{margin-top:14px;padding:12px 14px;border-radius:var(--r-row);background:var(--accent-soft);color:var(--ink);font-size:13.5px;border:1px solid var(--accent-line)}.eg-lever b{font-family:var(--fd);display:block;margin-bottom:3px;color:var(--accent2)}' +
      '.eg-nets{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}' +
      '.eg-net{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;box-shadow:var(--shadow-btn);display:grid;gap:8px;align-content:start}' +
      '.eg-net .top{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.eg-net .top b{font-family:var(--fd);font-size:14.5px;margin-right:auto;overflow-wrap:anywhere}' +
      '.eg-kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}.eg-kv .k{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}.eg-kv .v{font-family:var(--fd);font-size:17px;font-weight:700}.eg-kv .s{font-size:11.5px;color:var(--muted)}' +
      '.eg-tag{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;padding:3px 7px;border-radius:999px;background:var(--wash);color:var(--muted);white-space:nowrap}' +
      '.eg-tag.excellent,.eg-tag.strong,.eg-tag.active,.eg-tag.ok{background:var(--ok-soft);color:var(--ok-ink)}.eg-tag.around,.eg-tag.paused{background:var(--accent-soft);color:var(--accent2)}' +
      '.eg-tag.below,.eg-tag.needs_permission,.eg-tag.needs_reconnect,.eg-tag.bad{background:var(--bad-soft);color:var(--bad-ink)}' +
      '.eg-warn{font-size:12.5px;padding:9px 12px;border-radius:var(--r-row);background:var(--warn-soft);border:1px solid var(--warn-line);color:var(--warn-ink)}' +
      '.eg-ok{font-size:12.5px;padding:9px 12px;border-radius:var(--r-row);background:var(--ok-soft);border:1px solid var(--ok);color:var(--ok-ink)}' +
      '.eg-notes{display:grid;gap:6px;margin-top:10px}.eg-n{font-size:12.5px;padding:8px 12px;border-radius:var(--r-row);background:var(--wash);border:1px solid var(--line)}' +
      '.eg-n.error{background:var(--bad-soft);border-color:var(--bad-line);color:var(--bad-ink)}.eg-n.warn{background:var(--warn-soft);border-color:var(--warn-line);color:var(--warn-ink)}' +
      '.eg-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}.eg-flow{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;box-shadow:var(--shadow-btn);display:grid;gap:8px;align-content:start}' +
      '.eg-flow b{font-family:var(--fd);font-size:14.5px;overflow-wrap:anywhere}.eg-flow .acts{display:flex;gap:6px;flex-wrap:wrap;margin-top:4px}.eg-kws{display:flex;gap:4px;flex-wrap:wrap}' +
      '.eg-kw{font-family:var(--fm);font-size:11px;padding:3px 8px;border-radius:999px;box-shadow:inset 0 0 0 1px var(--accent-line);color:var(--accent2)}' +
      '.eg-test{display:grid;gap:4px;margin-top:8px;font-size:13px}.eg-test .r{display:flex;gap:8px;align-items:baseline}.eg-test .r .m{font-family:var(--fm);font-size:10.5px;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap}.eg-test .hit .m{color:var(--ok-ink)}.eg-test .miss .m{color:var(--muted)}' +
      '.eg-empty{border:1px dashed var(--line2);border-radius:var(--r-card);padding:28px 16px;text-align:center;color:var(--ink);font-size:13.5px;background-color:var(--panel)}' +
      '.eg-how{margin:0;padding-left:18px;font-size:13px}.eg-how li{margin:4px 0}.eg details>summary{cursor:pointer;color:var(--accent2);font-weight:600;font-size:13px}' +
      '@media (max-width:640px){.eg-head h1{font-size:20px;flex:1 1 100%}.eg-card{padding:16px 14px}.eg-hero{grid-template-columns:minmax(0,1fr)}.eg-grade{width:88px;height:88px;font-size:44px}.eg-bar{grid-template-columns:minmax(0,1fr) 44px}.eg-bar .rail{grid-column:1/-1}}' }));
  }

  var S = { root: null, tab: 'score', brand: null, brands: null, card: null, dm: null, editing: null };
  function api(p, o) { return AP.api(p, o); }
  async function brands() { if (!S.brands) S.brands = (await api('/brands', { quiet: true })) || []; return S.brands; }
  function savedBrand() { try { return localStorage.getItem('adpilot_brand') || ''; } catch (_) { return ''; } }

  // ---- page ----
  async function draw() {
    var root = S.root; if (!root) return; clear(root);
    var wrap = h('div', { cls: 'eg' }); root.appendChild(wrap);
    wrap.appendChild(h('div', { cls: 'eg-head' }, [h('h1', { text: T('eg.title') })]));
    wrap.appendChild(h('div', { cls: 'eg-sub', text: T('eg.sub') }));
    var bs;
    try { bs = await brands(); } catch (e) { wrap.appendChild(h('div', { cls: 'eg-card', text: errText(e) })); return; }
    if (!Array.isArray(bs)) bs = (bs && bs.brands) || [];
    if (!bs.length) { wrap.appendChild(h('div', { cls: 'eg-empty', text: T('eg.pickBrand') })); return; }
    if (!S.brand || !bs.some(function (b) { return b.slug === S.brand; })) S.brand = (bs.some(function (b) { return b.slug === savedBrand(); }) ? savedBrand() : bs[0].slug);
    var sel = select(bs.map(function (b) { return { id: b.slug, label: b.name || b.slug }; }), S.brand, function () { S.brand = sel.value; S.card = null; S.dm = null; S.editing = null; draw(); });
    sel.style.maxWidth = '320px';
    wrap.appendChild(lbl('eg.brand', sel));
    var tabs = h('div', { cls: 'eg-tabs', role: 'tablist', style: 'margin-top:14px' });
    ['score', 'dm'].forEach(function (k) {
      tabs.appendChild(h('button', { cls: 'eg-tab' + (S.tab === k ? ' on' : ''), type: 'button', role: 'tab', 'aria-selected': S.tab === k ? 'true' : 'false', 'data-tab': k, text: T('eg.tab.' + k), onclick: function () { S.tab = k; S.editing = null; draw(); } }));
    });
    wrap.appendChild(tabs);
    var body = h('div', { cls: 'eg-body' }); wrap.appendChild(body);
    if (S.tab === 'score') await drawScore(body); else await drawDm(body);
  }

  // ---- scorecard ----
  async function loadCard(refresh) {
    S.card = await api('/publish/scorecard?brand=' + enc(S.brand) + (refresh ? '&refresh=true' : ''), { quiet: !refresh });
    return S.card;
  }
  async function drawScore(body) {
    clear(body);
    body.appendChild(h('div', { cls: 'eg-sub', text: T('eg.loading') }));
    var card;
    try { card = S.card || await loadCard(false); } catch (e) { clear(body); body.appendChild(h('div', { cls: 'eg-card', text: errText(e) })); return; }
    clear(body);
    var top = h('div', { cls: 'eg-card' });
    var refresh = h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.sc.refresh'), onclick: async function () {
      refresh.disabled = true; refresh.textContent = T('eg.sc.refreshing');
      try { await loadCard(true); drawScore(body); } catch (e) { refresh.disabled = false; refresh.textContent = T('eg.sc.refresh'); }
    } });
    top.appendChild(h('div', { cls: 'eg-row', style: 'justify-content:space-between' }, [h('h2', { text: T('eg.sc.title') }), refresh]));
    top.appendChild(h('div', { cls: 'eg-sub', style: 'margin-bottom:14px', text: T('eg.sc.sub') }));
    var nets = card.networks || [], unscored = card.unscored || [];
    if (!nets.length && !unscored.length) { top.appendChild(h('div', { cls: 'eg-empty', text: T('eg.sc.none') })); body.appendChild(top); return; }
    var grade = h('div', { cls: 'eg-grade ' + (card.grade ? 'g-' + card.grade : 'none'), text: card.grade || '—', 'aria-label': T('eg.sc.grade') });
    var bars = h('div', { cls: 'eg-bars' });
    [['engagement', card.engagement], ['cadence', card.cadence], ['spread', card.spread]].forEach(function (p) {
      var v = p[1] == null ? null : Math.max(0, Math.min(100, Number(p[1])));
      bars.appendChild(h('div', { cls: 'eg-bar' }, [h('div', { cls: 'k' }, [h('span', { text: T('eg.sc.' + p[0]) }), hint('eg.sc.' + p[0] + '.h', T('eg.sc.' + p[0]))]),
        h('div', { cls: 'rail' }, [h('div', { cls: 'fill', style: 'width:' + (v == null ? 0 : v) + '%' })]), h('div', { cls: 'pc', text: v == null ? '—' : String(Math.round(v)) })]));
    });
    var info = h('div', {}, [h('div', { cls: 'eg-row', style: 'margin-bottom:8px' }, [h('span', { cls: 'eg-lbl', style: 'margin:0', text: T('eg.sc.grade') }), hint('eg.sc.grade.h', T('eg.sc.grade')), card.score != null ? h('span', { cls: 'eg-tag', text: T('eg.sc.of100', { n: card.score }) }) : null]),
      bars, h('div', { cls: 'eg-note', text: T('eg.sc.based.' + (card.based_on || 'none')) })]);
    top.appendChild(h('div', { cls: 'eg-hero' }, [grade, info]));
    var lv = card.lever || {};
    if (lv.kind) {
      top.appendChild(h('div', { cls: 'eg-lever' }, [h('b', { text: T('eg.sc.lever') }), T('eg.sc.lever.' + lv.kind, {
        platform: netName(lv.platform), n: num(lv.per_week), low: lv.low == null ? '' : lv.low, high: lv.high == null ? '' : lv.high, rate: num(lv.rate, 2), avg: lv.avg == null ? '' : lv.avg, share: lv.share == null ? '' : lv.share })]));
    }
    body.appendChild(top);
    var grid = h('div', { cls: 'eg-nets' });
    nets.forEach(function (n) { grid.appendChild(netCard(n, false)); });
    unscored.forEach(function (n) { grid.appendChild(netCard(n, true)); });
    body.appendChild(grid);
  }
  function netCard(n, unscored) {
    var card = h('div', { cls: 'eg-net' });
    var tier = unscored ? 'unscored' : (n.tier || 'unscored');
    card.appendChild(h('div', { cls: 'top' }, [h('b', { text: netName(n.platform) + (n.name ? ' · ' + n.name : '') }), h('span', { cls: 'eg-tag ' + tier, text: T('eg.sc.tier.' + tier) }),
      !unscored && n.grade ? h('span', { cls: 'eg-tag', text: n.grade + ' · ' + n.score }) : null]));
    var kv = h('div', { cls: 'eg-kv' });
    kv.appendChild(h('div', {}, [h('div', { cls: 'k', text: T('eg.sc.followers') }), h('div', { cls: 'v', text: num(n.followers, 0) }), n.size_tier ? h('div', { cls: 's', text: T('eg.sc.size.' + n.size_tier) }) : null]));
    kv.appendChild(h('div', {}, [h('div', { cls: 'k', text: T('eg.sc.cadence') }), h('div', { cls: 'v', text: n.posts_per_week == null ? '—' : T('eg.sc.perWeek', { n: num(n.posts_per_week) }) }),
      n.cadence ? h('div', { cls: 's', text: T('eg.sc.cadenceRange', { low: n.cadence[0], high: n.cadence[1] }) }) : null]));
    kv.appendChild(h('div', {}, [h('div', { cls: 'k', text: T('eg.sc.rate') }), h('div', { cls: 'v', text: n.rate == null ? '—' : num(n.rate, 2) + ' %' }),
      n.bench ? h('div', { cls: 's', text: T('eg.sc.basis.' + n.bench.basis) + ' · ' + T('eg.sc.bench', { avg: n.bench.avg, strong: n.bench.strong, excellent: n.bench.excellent }) }) : null]));
    card.appendChild(kv);
    if (n.interactions_per_post != null) card.appendChild(h('div', { cls: 'eg-sub', text: T('eg.sc.perPost', { n: num(n.interactions_per_post) }) + (n.sample ? ' · ' + T('eg.sc.sample', { n: n.sample }) : '') }));
    if (n.targets && n.targets.unit === 'interactions' && n.followers) card.appendChild(h('div', { cls: 'eg-sub', text: T('eg.sc.targets', { avg: num(n.targets.average), strong: num(n.targets.strong), excellent: num(n.targets.excellent) }) }));
    if (!n.available && n.reason) card.appendChild(h('div', { cls: 'eg-warn', text: T('eg.sc.reason.' + n.reason, { perm: n.missing_permission || '' }) }));
    card.appendChild(h('div', { cls: 'eg-note', text: T('eg.sc.src.' + (n.source || 'none')) + (n.fetched_at && n.available ? ' · ' + T('eg.sc.updated', { when: when(n.fetched_at) }) : '') +
      (n.bench && n.bench.source ? ' · ' + T('eg.sc.source') + ': ' + n.bench.source : '') }));
    card.appendChild(manualForm(n));
    return card;
  }
  function manualForm(n) {
    var m = n.manual || {};
    var det = h('details', {}, [h('summary', { text: T('eg.sc.manual') })]);
    det.appendChild(h('div', { cls: 'eg-sub', style: 'margin-top:6px', text: T('eg.sc.manual.sub') }));
    var f = {
      followers: h('input', { cls: 'inp', type: 'number', min: 0, step: 1, value: m.followers == null ? '' : m.followers }),
      posts_28d: h('input', { cls: 'inp', type: 'number', min: 0, step: 1, value: m.posts_28d == null ? '' : m.posts_28d }),
      interactions_per_post: h('input', { cls: 'inp', type: 'number', min: 0, step: 'any', value: m.interactions_per_post == null ? '' : m.interactions_per_post }),
      denominator_per_post: h('input', { cls: 'inp', type: 'number', min: 0, step: 'any', value: m.denominator_per_post == null ? '' : m.denominator_per_post })
    };
    var g = h('div', { cls: 'eg-grid' }, [lbl('eg.sc.m.followers', f.followers), lbl('eg.sc.m.posts', f.posts_28d), lbl('eg.sc.m.inter', f.interactions_per_post)]);
    var basis = n.bench ? n.bench.basis : (n.basis || 'followers');
    if (basis !== 'followers') g.appendChild(lbl('eg.sc.m.denom', f.denominator_per_post));
    det.appendChild(g);
    async function put(body) {
      await api('/publish/scorecard/manual', { method: 'PUT', body: Object.assign({ brand: S.brand, connection_id: n.connection_id }, body) });
      AP.toast(T('eg.sc.m.saved')); S.card = null; draw();
    }
    var save = h('button', { cls: 'btn pri sm', type: 'button', text: T('eg.sc.m.save'), onclick: async function () {
      var body = {};
      Object.keys(f).forEach(function (k) { var v = f[k].value.trim(); if (v !== '') body[k] = Number(v); });
      save.disabled = true; try { await put(body); } catch (e) { save.disabled = false; }
    } });
    var clr = h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.sc.m.clear'), onclick: async function () { try { await put({}); } catch (e) { /* toasted */ } } });
    det.appendChild(h('div', { cls: 'eg-row', style: 'margin-top:12px' }, [save, Object.keys(m).length ? clr : null]));
    return det;
  }

  // ---- comment-to-DM ----
  async function loadDm() { S.dm = await api('/publish/dm-flows?brand=' + enc(S.brand), { quiet: true }); return S.dm; }
  async function drawDm(body) {
    clear(body);
    body.appendChild(h('div', { cls: 'eg-sub', text: T('eg.loading') }));
    var data;
    try { data = S.dm || await loadDm(); } catch (e) { clear(body); body.appendChild(h('div', { cls: 'eg-card', text: errText(e) })); return; }
    clear(body);
    var caps = data.capabilities || [];
    var card = h('div', { cls: 'eg-card' });
    card.appendChild(h('div', { cls: 'eg-row', style: 'justify-content:space-between' }, [h('h2', { text: T('eg.dm.title') }),
      caps.length ? h('button', { cls: 'btn pri sm', type: 'button', text: T('eg.dm.new'), onclick: function () { S.editing = { connection_id: caps[0].connection_id }; drawDm(body); } }) : null]));
    card.appendChild(h('div', { cls: 'eg-sub', style: 'margin-bottom:12px', text: T('eg.dm.sub') }));
    if (!caps.length) card.appendChild(h('div', { cls: 'eg-empty', text: T('eg.dm.cap.network') }));
    caps.forEach(function (c) { card.appendChild(capLine(c)); });
    card.appendChild(h('details', { style: 'margin-top:12px' }, [h('summary', { text: T('eg.dm.how') }),
      h('ol', { cls: 'eg-how', style: 'margin-top:8px' }, [h('li', { text: T('eg.dm.how.1') }), h('li', { text: T('eg.dm.how.2', { minutes: data.poll_minutes || 15 }) }), h('li', { text: T('eg.dm.how.3') })])]));
    body.appendChild(card);
    if (S.editing) { body.appendChild(await flowForm(S.editing, data, body)); }
    var list = h('div', { cls: 'eg-list' });
    body.appendChild(h('div', { cls: 'eg-lbl', style: 'font-size:11px', text: T('eg.dm.flows') }));
    body.appendChild(list);
    var flows = data.flows || [];
    if (!flows.length) { list.appendChild(h('div', { cls: 'eg-empty', style: 'grid-column:1/-1', text: T('eg.dm.empty') })); return; }
    flows.forEach(function (f) { list.appendChild(flowCard(f, body)); });
  }
  function capLine(c) {
    var name = netName(c.platform) + (c.name ? ' · ' + c.name : '');
    var missing = (c.missing || []).join(', ');
    if (c.usable) return h('div', { cls: 'eg-ok', style: 'margin-top:8px' }, [h('b', { text: name + ': ' }), T('eg.dm.cap.ok')]);
    var key = c.reason === 'platform' ? 'eg.dm.cap.platform' : c.reason === 'reconnect' ? 'eg.dm.cap.reconnect' : c.reason === 'not_connected' ? 'eg.dm.cap.not_connected' : 'eg.dm.cap.network';
    return h('div', { cls: 'eg-warn', style: 'margin-top:8px' }, [h('b', { text: name + ': ' }), T(key, { missing: missing })]);
  }
  function statusTag(f) { var st = f.status || 'active'; return h('span', { cls: 'eg-tag ' + st, text: T('eg.dm.st.' + st) }); }
  function flowCard(f, body) {
    var st = f.stats || {};
    var card = h('div', { cls: 'eg-flow' });
    card.appendChild(h('div', { cls: 'eg-row' }, [h('b', { style: 'margin-right:auto', text: f.name || '' }), statusTag(f)]));
    card.appendChild(h('div', { cls: 'eg-sub', text: netName(f.platform) + ' · ' + (f.post_id ? f.post_id : T('eg.dm.everyPost')) }));
    var kws = h('div', { cls: 'eg-kws' }); (f.keywords || []).forEach(function (k) { kws.appendChild(h('span', { cls: 'eg-kw', text: k })); }); card.appendChild(kws);
    card.appendChild(h('div', { cls: 'eg-sub', text: T('eg.dm.stats', { matched: st.matched || 0, replied: st.replied || 0, messaged: st.messaged || 0, failed: st.failed || 0 }) }));
    card.appendChild(h('div', { cls: 'eg-note', text: f.last_checked ? T('eg.dm.lastChecked', { when: when(f.last_checked) }) : T('eg.dm.never') }));
    if (f.status === 'needs_permission') card.appendChild(h('div', { cls: 'eg-warn', text: T('eg.dm.cap.missing', { missing: f.missing_permission || '' }) }));
    else if (f.last_error) card.appendChild(h('div', { cls: 'eg-warn', text: String(f.last_error) }));
    var acts = h('div', { cls: 'acts' });
    acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.dm.edit'), onclick: function () { S.editing = f; drawDm(body); window.scrollTo(0, 0); } }));
    var run = h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.dm.run'), onclick: async function () {
      run.disabled = true;
      try { var r = await api('/publish/dm-flows/' + enc(f.id) + '/run', { method: 'POST' }); var d = (r && r.run) || {}; AP.toast(T('eg.dm.ran', { comments: d.comments || 0, matched: d.matched || 0, messaged: d.messaged || 0 })); S.dm = null; drawDm(body); } catch (e) { run.disabled = false; }
    } });
    acts.appendChild(run);
    acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: f.enabled ? T('eg.dm.pause') : T('eg.dm.resume'), onclick: async function () {
      try { await api('/publish/dm-flows/' + enc(f.id), { method: 'PUT', body: { brand: S.brand, connection_id: f.connection_id, enabled: !f.enabled } }); S.dm = null; drawDm(body); } catch (e) { /* toasted */ }
    } }));
    acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.dm.delete'), onclick: async function () {
      if (!(await AP.confirm(T('eg.dm.confirmDelete'), T('eg.dm.delete'), true))) return;
      try { await api('/publish/dm-flows/' + enc(f.id), { method: 'DELETE' }); AP.toast(T('eg.dm.deleted')); S.dm = null; drawDm(body); } catch (e) { /* toasted */ }
    } }));
    card.appendChild(acts);
    return card;
  }
  async function flowForm(f, data, body) {
    var caps = data.capabilities || [];
    var card = h('div', { cls: 'eg-card', id: 'eg-flow-form' }, [h('h2', { text: f.id ? (f.name || T('eg.dm.edit')) : T('eg.dm.new') })]);
    var posts = [];
    try { var pr = await api('/publish/posts?brand=' + enc(S.brand) + '&status=posted', { quiet: true }); posts = (pr && (pr.posts || pr.items)) || (Array.isArray(pr) ? pr : []); } catch (e) { posts = []; }
    var x = {};
    x.conn = select(caps.map(function (c) { return { id: c.connection_id, label: netName(c.platform) + (c.name ? ' · ' + c.name : '') }; }), f.connection_id || (caps[0] || {}).connection_id, function () { paintPosts(); paintCap(); });
    x.post = h('select', { cls: 'inp' });
    function paintPosts() {
      clear(x.post);
      x.post.appendChild(h('option', { value: '', text: T('eg.dm.post.all', { days: data.watch_days || 14 }) }));
      posts.filter(function (p) { return p.connection_id === x.conn.value && (p.status || 'posted') === 'posted'; }).forEach(function (p) {
        x.post.appendChild(h('option', { value: p.id, text: (p.posted_at ? when(p.posted_at) + ' · ' : '') + String(p.caption || p.text || p.id || '').slice(0, 60) }));
      });
      x.post.value = f.post_id && posts.some(function (p) { return p.id === f.post_id; }) ? f.post_id : '';
    }
    var capBox = h('div', {});
    function paintCap() { clear(capBox); var c = caps.filter(function (k) { return k.connection_id === x.conn.value; })[0]; if (c) capBox.appendChild(capLine(c)); }
    paintPosts(); paintCap();
    x.keywords = h('input', { cls: 'inp', type: 'text', maxlength: 240, value: (f.keywords || []).join(', ') });
    x.offer = select(['guide', 'link', 'code', 'booking', 'waitlist'].map(function (o) { return { id: o, label: T('eg.dm.o.' + o) }; }), f.offer || 'guide');
    x.offerName = h('input', { cls: 'inp', type: 'text', maxlength: 60, value: f.offer_name || '' });
    x.url = h('input', { cls: 'inp', type: 'url', maxlength: 2048, value: f.url || '', placeholder: 'https://' });
    x.code = h('input', { cls: 'inp', type: 'text', maxlength: 40, value: f.code || '' });
    x.linkMode = select([{ id: 'button', label: T('eg.dm.lm.button') }, { id: 'text', label: T('eg.dm.lm.text') }], f.link_mode || 'button');
    x.pub = h('input', { type: 'checkbox', checked: f.public_reply !== false });
    x.replies = h('textarea', { cls: 'inp', rows: 3, maxlength: 4000, value: (f.replies || []).join('\n') });
    x.msg = h('textarea', { cls: 'inp', rows: 4, maxlength: 2000, value: f.dm_message || '' });
    x.btn = h('input', { cls: 'inp', type: 'text', maxlength: 60, value: f.dm_button || '' });
    x.name = h('input', { cls: 'inp', type: 'text', maxlength: 120, value: f.name || '' });
    x.samples = h('textarea', { cls: 'inp', rows: 3, placeholder: T('eg.dm.test.ph') });
    function lines(s) { return s.split('\n').map(function (t) { return t.trim(); }).filter(Boolean); }
    function payload() {
      return { brand: S.brand, connection_id: x.conn.value, post_id: x.post.value || null, keywords: x.keywords.value, offer: x.offer.value, offer_name: x.offerName.value.trim() || null,
        url: x.url.value.trim() || null, code: x.code.value.trim() || null, link_mode: x.linkMode.value, public_reply: x.pub.checked,
        replies: lines(x.replies.value), dm_message: x.msg.value.trim() || null, dm_button: x.btn.value.trim() || null,
        name: x.name.value.trim() || null, enabled: f.id ? f.enabled !== false : true };
    }
    var notes = h('div', { cls: 'eg-notes' });
    var test = h('div', { cls: 'eg-test' });
    function paintNotes(list) {
      clear(notes);
      (list || []).forEach(function (n) { notes.appendChild(h('div', { cls: 'eg-n ' + (n.level || 'info'), text: T('eg.dm.n.' + n.code, { keyword: n.keyword || '', other: n.other || '', n: n.n == null ? '' : n.n, limit: n.limit == null ? '' : n.limit, value: n.value || '' }) })); });
    }
    var draftBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.dm.draft'), onclick: async function () {
      try {
        var p = payload(); p.replies = []; p.dm_message = null; p.dm_button = null; p.name = null;
        var r = await api('/publish/dm-flows/preview', { method: 'POST', body: p });
        var d = (r && r.draft) || {};
        x.replies.value = (d.replies || []).join('\n'); x.msg.value = d.dm_message || ''; x.btn.value = d.dm_button || ''; if (!x.name.value.trim()) x.name.value = d.name || '';
        paintNotes(r.notes); AP.toast(T('eg.dm.drafted'));
      } catch (e) { /* toasted */ }
    } });
    var testBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: T('eg.dm.test.go'), onclick: async function () {
      var p = payload(); p.samples = lines(x.samples.value).slice(0, 50);
      try {
        var r = await api('/publish/dm-flows/preview', { method: 'POST', body: p });
        clear(test);
        (r.matches || []).forEach(function (m) { test.appendChild(h('div', { cls: 'r ' + (m.keyword ? 'hit' : 'miss') }, [h('span', { cls: 'm', text: m.keyword ? T('eg.dm.test.hit', { kw: m.keyword === '*' ? '∗' : m.keyword }) : T('eg.dm.test.miss') }), h('span', { text: m.text })])); });
        paintNotes(r.notes);
      } catch (e) { /* toasted */ }
    } });
    var save = h('button', { cls: 'btn pri', type: 'button', text: T('eg.dm.save'), onclick: async function () {
      save.disabled = true;
      try {
        await api(f.id ? '/publish/dm-flows/' + enc(f.id) : '/publish/dm-flows', { method: f.id ? 'PUT' : 'POST', body: payload() });
        AP.toast(T('eg.dm.saved')); S.editing = null; S.dm = null; drawDm(body);
      } catch (e) { save.disabled = false; var nl = errNotes(e); if (nl) paintNotes(nl); }
    } });
    var cancel = h('button', { cls: 'btn ghost', type: 'button', text: T('eg.dm.cancel'), onclick: function () { S.editing = null; drawDm(body); } });
    card.appendChild(h('div', { cls: 'eg-grid' }, [lbl('eg.dm.account', x.conn), lbl('eg.dm.post', x.post)]));
    card.appendChild(capBox);
    card.appendChild(h('div', { cls: 'eg-grid' }, [lbl('eg.dm.keywords', x.keywords), lbl('eg.dm.offer', x.offer), lbl('eg.dm.offerName', x.offerName)]));
    card.appendChild(h('div', { cls: 'eg-grid' }, [lbl('eg.dm.url', x.url), lbl('eg.dm.code', x.code), lbl('eg.dm.linkMode', x.linkMode)]));
    card.appendChild(h('div', { cls: 'eg-row' }, [h('label', { cls: 'eg-chk' }, [x.pub, T('eg.dm.publicReply')]), hint('eg.dm.publicReply.h', T('eg.dm.publicReply')), draftBtn]));
    card.appendChild(lbl('eg.dm.replies', x.replies));
    card.appendChild(h('div', { cls: 'eg-grid' }, [lbl('eg.dm.message', x.msg), h('div', {}, [lbl('eg.dm.button', x.btn), lbl('eg.dm.name', x.name)])]));
    card.appendChild(lbl('eg.dm.test', x.samples));
    card.appendChild(h('div', { cls: 'eg-row', style: 'margin-top:8px' }, [testBtn]));
    card.appendChild(test);
    card.appendChild(notes);
    card.appendChild(h('div', { cls: 'eg-row', style: 'margin-top:14px' }, [save, cancel]));
    return card;
  }

  function render(el) { S.root = el; draw(); }
  AP.registerView({ id: 'engage', label: 'eg.nav', icon: 'chart', order: 22, render: render });
  if (AP.on) {
    AP.on('brand:changed', function (b) { S.brands = null; var slug = b && (b.slug || b.brand || (typeof b === 'string' ? b : null)); if (slug) { S.brand = slug; S.card = null; S.dm = null; } });
    AP.on('locale:changed', function () { if (S.root && S.root.offsetParent !== null) draw(); });
  }
})(window.AdPilot);
