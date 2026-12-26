// Intelligence extension: Creative Score badge + fix panel on every generated card,
// Brand Memory editor, Competitor radar, Market expansion and the EU compliance view.
// Uses only the window.AdPilot API (ARCHITECTURE.md > Extension contracts). Every DOM
// node is built with textContent / attributes (no innerHTML), listeners are attached
// with addEventListener, URLs go through AdPilot.safeUrl.
(function (AP) {
  if (!AP || !AP.i18n) return;

  var L = {
    en: {
      'ip.proof.evidence': 'Source reference',
      'ip.proof.product': 'Exact product name',
      'ip.proof.market': 'Market',
      'ip.proof.valid_until': 'Valid through (UTC)',
      'ip.proof.hint': 'Only claims with a source are eligible. Leave product blank for brand drafts only.',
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
      'ip.m.voice.h': 'How the brand sounds, in a sentence: “Confident and plain, like a good doctor explaining.” Every writer follows it.',
      'ip.m.claims.h': 'Claims you are allowed to make, one per line, each one you could prove on request: “Clinically tested on 120 people”. Ads use only these claims when the category is regulated.',
      'ip.m.disclaimers.h': 'Lines the law or your legal team require under an ad, one per line. Start a line with market codes and a colon to limit it: “DE,AT: Zu Risiken und Nebenwirkungen…”.',
      'ip.m.banned.h': 'Words and phrases that must never appear, separated by commas: competitor names, superlatives you cannot prove, slang you dislike. Every ad is checked against this list.',
      'ip.m.competitors.h': 'Who you compete with, one per line: name, website and their Facebook Page id, separated by “|”. Radar watches their ads; the Page id is in the About section of their Facebook page.',
      'ip.m.products.h': 'Your products, one per line: name, then “|”, then what matters (price, who it is for, the hero claim). Campaigns about a product read its line first.',
      'ip.m.style.h': 'How your pictures should look, one rule per line: “always natural light”, “no stock-photo smiles”, “product on the left third”. The art director applies them to every scene.',
      'ip.m.markets.h': 'The countries you sell in, as two-letter codes separated by commas (DE, AT, RO). Compliance rules, holidays and prices follow this list.',
      'ip.r.countries.h': 'The EU or UK countries whose ad libraries Radar searches. Two-letter codes; the more countries, the longer a scan takes.',
      'ip.r.terms.h': 'Words to search in the competitors’ ads, for example a product category or a claim. Leave it empty to scan by advertiser only.',
      'ip.x.headline.h': 'The headline to localise, as it runs in the source market. Keep it short; the translation keeps its length and punch.',
      'ip.x.primary.h': 'The main text of the ad to localise. Paste it whole; idioms and prices are adapted for each target country, not translated word by word.',
      'ip.x.cta.h': 'The button text as it runs now. Each market gets its own natural call to action, matched to what that network offers there.',
      'ip.x.visual.h': 'What the picture shows, in one line, so cultural details (people, food, settings) can be adapted for each country. Leave it empty to keep the visual as is.',
      'ip.x.price.h': 'The price in the source market, numbers only. It is converted and rounded to a natural local price for each target country.',
      'ip.x.currency.h': 'The currency of the price above (EUR, RON, GBP). Target prices use each market’s currency.',
      'ip.k.text.h': 'The full ad text to check: headline, primary text and any claims. The checker reports each risky sentence with the rule it may break.',
      'ip.k.market.h': 'The country the ad will run in. Rules differ by market: a claim allowed in one country may be banned in another.',
      'ip.k.lang.h': 'The language the ad is written in, so the checker reads idioms correctly and writes the compliant version in the same language.',
      'ip.m.voice.ex.1.t': 'Trusted friend',
      'ip.m.voice.ex.1.b': 'Confident and plain, like a knowledgeable friend explaining, never like a salesperson.',
      'ip.m.voice.ex.2.t': 'Expert',
      'ip.m.voice.ex.2.b': 'Precise and calm, the voice of a specialist who has seen this a hundred times.',
      'ip.m.voice.ex.3.t': 'Playful',
      'ip.m.voice.ex.3.b': 'Light and witty, short sentences, a wink in every third line, never silly.',
      'ip.m.claims.ex.1.t': 'Product',
      'ip.m.claims.ex.1.b': 'Clinically tested on 120 people\n100 % recycled cotton\nShips within 24 hours',
      'ip.m.claims.ex.2.t': 'Service',
      'ip.m.claims.ex.2.b': 'Over 2,000 projects delivered since 2015\nCertified [certification]\nResponse within one business day',
      'ip.m.claims.ex.3.t': 'App',
      'ip.m.claims.ex.3.b': 'Used by 50,000 people\nRated 4.8 on the App Store\nGDPR compliant, data stored in the EU',
      'ip.m.style.ex.1.t': 'Natural',
      'ip.m.style.ex.1.b': 'always natural light\nreal people, no stock-photo smiles\nproduct on the left third',
      'ip.m.style.ex.2.t': 'Studio',
      'ip.m.style.ex.2.b': 'clean studio backgrounds in brand colours\nsharp product focus\nno props except what we sell',
      'ip.m.style.ex.3.t': 'Editorial',
      'ip.m.style.ex.3.b': 'muted palette, film grain\nwide shots with space for copy\nno text inside the picture',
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
      'ip.gen.done': 'Variants generated',
      'ip.m.voice.ph': 'e.g. Warm and direct, a little witty — we talk like a knowledgeable friend, never like a salesperson.',
      'ip.m.voice.hint': 'Two or three sentences on how the brand speaks. Every generation for this brand starts from them.',
      'ip.m.tone.hint': 'Slide each pair towards the side you want; the centre means balanced.',
      'ip.m.claims.ph': '100% recycled cotton\nShips within 24 hours',
      'ip.m.claims.hint': 'One claim per line. Only these may appear in copy; anything stronger is flagged by the compliance check.',
      'ip.m.disclaimers.ph': 'DE,AT: Prices include VAT.\nOffer valid until 31 March',
      'ip.m.disclaimers.hint': 'One per line. Start a line with country codes and a colon to apply it to those markets only; the check appends missing ones.',
      'ip.m.banned.ph': 'cheap, guaranteed, best ever',
      'ip.m.banned.hint': 'Comma separated. Copy that uses one of these fails the pre-publish check.',
      'ip.m.competitors.ph': 'Acme | acme.com | 123456789\nglobex.com\nhttps://www.initech.com/',
      'ip.m.competitors.hint': 'One per line: name | website | Facebook Page id, separated by “|”. A website alone is enough — the name is taken from it. The radar reads the website and, when available, the Page’s ads.',
      'ip.m.products.ph': 'Linen shirt | best seller, three colours',
      'ip.m.products.hint': 'One per line: name | notes. Copy and the planner refer to the right product.',
      'ip.m.style.ph': 'Soft daylight, pastel backgrounds, no stock-photo smiles',
      'ip.m.style.hint': 'One note per line; every image brief follows them.',
      'ip.m.markets.ph': 'RO, DE, FR', 'ip.m.markets.hint': 'Two-letter country codes. The radar and the Markets tab start from these.',
      'ip.m.regulated.hint': 'Tick what applies: the compliance check applies the stricter rules of these categories.',
      'ip.m.comp.parsed': 'Understood as', 'ip.m.comp.noDomain': 'no website — the radar cannot read it', 'ip.m.comp.page': 'Page {id}',
      'ip.m.comp.none': 'Nothing yet — one competitor per line above.',
      'ip.r.intro.title': 'What the radar does',
      'ip.r.intro.body': 'It reads your competitors’ websites (the ones listed in Brand memory) and, where this platform has access to the Meta Ad Library, their ads running in the EU/UK. It groups the messages, shows which angles they own and which are still open, and writes a counter-brief you can generate from.',
      'ip.r.intro.how': 'Add competitors with a website in Brand memory, pick the countries, then scan.',
      'ip.r.toMemory': 'Open Brand memory',
      'ip.r.why.noComp': 'Nothing to scan yet: there is no competitor in Brand memory. Add at least one with a website.',
      'ip.r.why.noDomain': 'Your competitors are listed without a website, and the Meta Ad Library is not available on this platform — there is nothing the radar can read. Add their websites in Brand memory.',
      'ip.r.why.site': '{d} could not be read: not a public website, or it refused the request.',
      'ip.r.why.lib': 'The Meta Ad Library could not be queried this time: {e}',
      'ip.r.why.nothing': 'The scan reached the websites but found no usable message (no tagline or value proposition on the home page). Try adding the Page id or search terms.',
      'ip.r.last': 'Last scan {t} · {n} items',
      'ip.x.intro.title': 'What this tab does',
      'ip.x.intro.body': 'It takes one ad — headline, text, CTA, visual direction — and rewrites it for each country you tick: native copy, the price in the local number format (never converted), the local occasions of the coming weeks and cultural notes. The planner and the transcreation in Studio use the same per-market rules: language, currency, holidays and tone.',
      'ip.x.intro.how': 'Paste the ad or take the last generated one, tick up to ten countries, press Localise; then generate the variant you like straight from its card. Markets, languages, currencies and holidays come from the platform’s market table; the copy is written by the AI with your Brand memory applied.',
      'ip.x.empty': 'No variants yet — fill in the ad above (or take the last generated one), tick the countries and press Localise.',
      'ip.x.toStudio': 'Generate an ad in Studio first',
      'ip.k.intro.title': 'The pre-publish gate',
      'ip.k.intro.body': 'Every creative passes this check before it is published: AI marking (content credentials in the file plus the network’s own AI label, as the EU AI Act requires), the banned words and mandatory disclaimers from Brand memory, and the rules of the regulated categories — health, finance, real estate, alcohol, gambling, crypto — per market. A blocked text never leaves the studio; a fixable one comes back with the missing disclaimers appended.',
      'ip.k.intro.how': 'Paste a text below to check it by hand. To add a client’s own rules, fill in banned words, mandatory disclaimers and regulated categories in Brand memory — they apply to every check for that brand.',
      'ip.k.toMemory': 'Add the client’s rules in Brand memory',
      'ip.k.empty': 'Paste a text and press Check copy — the issues, the rules applied and a compliant version appear here.'
    },
    ro: {
      'ip.proof.evidence': 'Referință sursă',
      'ip.proof.product': 'Denumirea exactă a produsului',
      'ip.proof.market': 'Piață',
      'ip.proof.valid_until': 'Valabil până la (UTC)',
      'ip.proof.hint': 'Sunt eligibile doar afirmațiile cu sursă. Lasă produsul necompletat doar pentru schițele de brand.',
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
      'ip.m.voice.h': 'Cum sună brandul, într-o propoziție: „Sigur și simplu, ca un medic bun care explică.” Fiecare copywriter o urmează.',
      'ip.m.claims.h': 'Afirmații pe care ai voie să le faci, una pe linie, fiecare dovedibilă la cerere: „Testat clinic pe 120 de persoane”. Reclamele folosesc doar aceste afirmații când categoria e reglementată.',
      'ip.m.disclaimers.h': 'Mențiuni cerute de lege sau de echipa juridică sub o reclamă, una pe linie. Începe linia cu coduri de piață și două puncte ca s-o limitezi: „DE,AT: Zu Risiken und Nebenwirkungen…”.',
      'ip.m.banned.h': 'Cuvinte și expresii care nu trebuie să apară niciodată, separate prin virgulă: nume de concurenți, superlative nedovedibile, argou care nu-ți place. Fiecare reclamă e verificată pe această listă.',
      'ip.m.competitors.h': 'Cu cine concurezi, unul pe linie: nume, site și ID-ul paginii lor de Facebook, separate prin „|”. Radarul le urmărește reclamele; ID-ul paginii e în secțiunea Despre a paginii lor de Facebook.',
      'ip.m.products.h': 'Produsele tale, unul pe linie: numele, apoi „|”, apoi ce contează (preț, pentru cine e, afirmația principală). Campaniile despre un produs îi citesc linia mai întâi.',
      'ip.m.style.h': 'Cum trebuie să arate imaginile tale, o regulă pe linie: „mereu lumină naturală”, „fără zâmbete de stock”, „produsul în treimea stângă”. Directorul artistic le aplică la fiecare scenă.',
      'ip.m.markets.h': 'Țările în care vinzi, coduri de două litere separate prin virgulă (RO, DE, AT). Regulile de conformitate, sărbătorile și prețurile urmează această listă.',
      'ip.r.countries.h': 'Țările din UE sau UK ale căror biblioteci de reclame le caută Radarul. Coduri de două litere; cu cât mai multe țări, cu atât scanarea durează mai mult.',
      'ip.r.terms.h': 'Cuvinte de căutat în reclamele concurenților, de exemplu o categorie de produs sau o afirmație. Lasă gol ca să scanezi doar după advertiser.',
      'ip.x.headline.h': 'Titlul de localizat, așa cum rulează pe piața sursă. Scurt; traducerea îi păstrează lungimea și forța.',
      'ip.x.primary.h': 'Textul principal al reclamei de localizat. Lipește-l întreg; expresiile și prețurile sunt adaptate pentru fiecare țară țintă, nu traduse cuvânt cu cuvânt.',
      'ip.x.cta.h': 'Textul butonului așa cum rulează acum. Fiecare piață primește propriul îndemn natural, potrivit cu ce oferă rețeaua acolo.',
      'ip.x.visual.h': 'Ce arată imaginea, într-o linie, ca detaliile culturale (oameni, mâncare, decoruri) să poată fi adaptate pentru fiecare țară. Lasă gol ca să păstrezi vizualul neschimbat.',
      'ip.x.price.h': 'Prețul pe piața sursă, doar cifre. E convertit și rotunjit la un preț local natural pentru fiecare țară țintă.',
      'ip.x.currency.h': 'Moneda prețului de mai sus (EUR, RON, GBP). Prețurile țintă folosesc moneda fiecărei piețe.',
      'ip.k.text.h': 'Textul complet al reclamei de verificat: titlu, text principal și orice afirmații. Verificarea raportează fiecare propoziție riscantă cu regula pe care o poate încălca.',
      'ip.k.market.h': 'Țara în care va rula reclama. Regulile diferă de la o piață la alta: o afirmație permisă într-o țară poate fi interzisă în alta.',
      'ip.k.lang.h': 'Limba în care e scrisă reclama, ca verificarea să citească expresiile corect și să scrie versiunea conformă în aceeași limbă.',
      'ip.m.voice.ex.1.t': 'Prieten de încredere',
      'ip.m.voice.ex.1.b': 'Sigur și simplu, ca un prieten priceput care explică, niciodată ca un vânzător.',
      'ip.m.voice.ex.2.t': 'Expert',
      'ip.m.voice.ex.2.b': 'Precis și calm, vocea unui specialist care a mai văzut asta de o sută de ori.',
      'ip.m.voice.ex.3.t': 'Jucăuș',
      'ip.m.voice.ex.3.b': 'Ușor și spiritual, propoziții scurte, o clipire din ochi la fiecare a treia replică, niciodată prostesc.',
      'ip.m.claims.ex.1.t': 'Produs',
      'ip.m.claims.ex.1.b': 'Testat clinic pe 120 de persoane\nBumbac 100 % reciclat\nExpediere în 24 de ore',
      'ip.m.claims.ex.2.t': 'Servicii',
      'ip.m.claims.ex.2.b': 'Peste 2.000 de proiecte livrate din 2015\nCertificat [certificare]\nRăspuns într-o zi lucrătoare',
      'ip.m.claims.ex.3.t': 'Aplicație',
      'ip.m.claims.ex.3.b': 'Folosită de 50.000 de oameni\nNotă 4,8 în App Store\nConformă GDPR, date stocate în UE',
      'ip.m.style.ex.1.t': 'Natural',
      'ip.m.style.ex.1.b': 'mereu lumină naturală\noameni reali, fără zâmbete de stock\nprodusul în treimea stângă',
      'ip.m.style.ex.2.t': 'Studio',
      'ip.m.style.ex.2.b': 'fundaluri de studio curate în culorile brandului\nprodus clar în focus\nfără recuzită în afară de ce vindem',
      'ip.m.style.ex.3.t': 'Editorial',
      'ip.m.style.ex.3.b': 'paletă estompată, granulație de film\ncadre largi cu loc pentru text\nfără text în imagine',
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
      'ip.gen.done': 'Variante generate',
      'ip.m.voice.ph': 'ex. Cald și direct, cu puțin umor — vorbim ca un prieten care știe, niciodată ca un vânzător.',
      'ip.m.voice.hint': 'Două–trei propoziții despre cum vorbește brandul. Fiecare generare pentru acest brand pornește de la ele.',
      'ip.m.tone.hint': 'Trage fiecare pereche spre partea pe care o vrei; mijlocul înseamnă echilibrat.',
      'ip.m.claims.ph': 'Bumbac 100% reciclat\nLivrare în 24 de ore',
      'ip.m.claims.hint': 'O afirmație pe linie. Doar acestea pot apărea în text; orice afirmație mai tare este semnalată la verificarea de conformitate.',
      'ip.m.disclaimers.ph': 'DE,AT: Prețurile includ TVA.\nOferta este valabilă până la 31 martie',
      'ip.m.disclaimers.hint': 'Una pe linie. Începe linia cu coduri de țară și două puncte ca să se aplice doar acelor piețe; verificarea le adaugă pe cele lipsă.',
      'ip.m.banned.ph': 'ieftin, garantat, cel mai bun',
      'ip.m.banned.hint': 'Separate prin virgulă. Un text care folosește unul dintre ele nu trece verificarea dinaintea publicării.',
      'ip.m.competitors.ph': 'Acme | acme.com | 123456789\nglobex.com\nhttps://www.initech.com/',
      'ip.m.competitors.hint': 'Unul pe linie: nume | site | ID pagină Facebook, separate prin „|”. Un site singur e suficient — numele se ia din el. Radarul citește site-ul și, când e disponibil, reclamele paginii.',
      'ip.m.products.ph': 'Cămașă de in | cel mai vândut, trei culori',
      'ip.m.products.hint': 'Unul pe linie: nume | note. Textele și planificatorul se referă la produsul corect.',
      'ip.m.style.ph': 'Lumină naturală blândă, fundaluri pastel, fără zâmbete de stoc',
      'ip.m.style.hint': 'O notă pe linie; fiecare brief de imagine le respectă.',
      'ip.m.markets.ph': 'RO, DE, FR', 'ip.m.markets.hint': 'Coduri de țară din două litere. Radarul și fila Piețe pornesc de la ele.',
      'ip.m.regulated.hint': 'Bifează ce se aplică: verificarea de conformitate aplică regulile mai stricte ale acestor categorii.',
      'ip.m.comp.parsed': 'Am înțeles', 'ip.m.comp.noDomain': 'fără site — radarul nu îl poate citi', 'ip.m.comp.page': 'Pagina {id}',
      'ip.m.comp.none': 'Nimic încă — un concurent pe linie, mai sus.',
      'ip.r.intro.title': 'Ce face radarul',
      'ip.r.intro.body': 'Citește site-urile concurenților tăi (cele din Memoria brandului) și, acolo unde platforma are acces la Meta Ad Library, reclamele lor active în UE/UK. Grupează mesajele, arată ce unghiuri dețin ei și care sunt încă libere și scrie un contra-brief din care poți genera.',
      'ip.r.intro.how': 'Adaugă în Memoria brandului concurenți cu site, alege țările, apoi scanează.',
      'ip.r.toMemory': 'Deschide Memoria brandului',
      'ip.r.why.noComp': 'Nimic de scanat încă: nu există niciun concurent în Memoria brandului. Adaugă cel puțin unul cu site.',
      'ip.r.why.noDomain': 'Concurenții tăi sunt trecuți fără site, iar Meta Ad Library nu este disponibilă pe această platformă — radarul nu are ce citi. Adaugă site-urile lor în Memoria brandului.',
      'ip.r.why.site': '{d} nu a putut fi citit: nu este un site public sau a refuzat cererea.',
      'ip.r.why.lib': 'Meta Ad Library nu a putut fi interogată de data aceasta: {e}',
      'ip.r.why.nothing': 'Scanarea a ajuns la site-uri, dar nu a găsit niciun mesaj utilizabil (fără slogan sau propunere de valoare pe prima pagină). Încearcă să adaugi ID-ul paginii sau termeni de căutare.',
      'ip.r.last': 'Ultima scanare {t} · {n} elemente',
      'ip.x.intro.title': 'Ce face această filă',
      'ip.x.intro.body': 'Ia o reclamă — titlu, text, CTA, direcție vizuală — și o rescrie pentru fiecare țară bifată: text nativ, prețul în formatul local al numerelor (niciodată convertit), ocaziile locale din săptămânile următoare și note culturale. Planificatorul și transcrearea din Studio folosesc aceleași reguli pe piață: limbă, monedă, sărbători și ton.',
      'ip.x.intro.how': 'Lipește reclama sau ia-o pe ultima generată, bifează până la zece țări, apasă Localizează; apoi generează varianta care îți place direct din cardul ei. Piețele, limbile, monedele și sărbătorile vin din tabelul de piețe al platformei; textul e scris de AI cu Memoria brandului aplicată.',
      'ip.x.empty': 'Nicio variantă încă — completează reclama de mai sus (sau ia-o pe ultima generată), bifează țările și apasă Localizează.',
      'ip.x.toStudio': 'Generează mai întâi o reclamă în Studio',
      'ip.k.intro.title': 'Poarta dinaintea publicării',
      'ip.k.intro.body': 'Fiecare creativ trece prin această verificare înainte de publicare: marcajul AI (credențiale de conținut în fișier plus eticheta AI a rețelei, cum cere AI Act-ul UE), cuvintele interzise și mențiunile obligatorii din Memoria brandului și regulile categoriilor reglementate — sănătate, finanțe, imobiliare, alcool, jocuri de noroc, cripto — pe fiecare piață. Un text blocat nu iese niciodată din studio; unul reparabil se întoarce cu mențiunile lipsă adăugate.',
      'ip.k.intro.how': 'Lipește un text mai jos ca să-l verifici manual. Pentru regulile proprii ale unui client, completează cuvintele interzise, mențiunile obligatorii și categoriile reglementate în Memoria brandului — se aplică la fiecare verificare pentru acel brand.',
      'ip.k.toMemory': 'Adaugă regulile clientului în Memoria brandului',
      'ip.k.empty': 'Lipește un text și apasă Verifică textul — problemele, regulile aplicate și o versiune conformă apar aici.'
    },
    el: {
      'ip.proof.evidence': 'Πηγή',
      'ip.proof.product': 'Ακριβές όνομα προϊόντος',
      'ip.proof.market': 'Αγορά',
      'ip.proof.valid_until': 'Ισχύει έως (UTC)',
      'ip.proof.hint': 'Χρειάζεται πηγή. Αφήστε κενό το προϊόν μόνο για κείμενα επωνυμίας.',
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
      'ip.m.voice.h': 'Πώς ακούγεται η μάρκα, σε μία πρόταση: «Σίγουρη και απλή, σαν καλός γιατρός που εξηγεί.» Κάθε κειμενογράφος την ακολουθεί.',
      'ip.m.claims.h': 'Ισχυρισμοί που επιτρέπεται να κάνετε, ένας ανά γραμμή, καθένας αποδείξιμος κατόπιν αιτήματος: «Κλινικά δοκιμασμένο σε 120 άτομα». Οι διαφημίσεις χρησιμοποιούν μόνο αυτούς όταν η κατηγορία είναι ρυθμιζόμενη.',
      'ip.m.disclaimers.h': 'Γραμμές που απαιτεί ο νόμος ή η νομική ομάδα κάτω από διαφήμιση, μία ανά γραμμή. Ξεκινήστε με κωδικούς αγορών και άνω-κάτω τελεία για να την περιορίσετε: «DE,AT: Zu Risiken und Nebenwirkungen…».',
      'ip.m.banned.h': 'Λέξεις και φράσεις που δεν πρέπει ποτέ να εμφανιστούν, χωρισμένες με κόμμα: ονόματα ανταγωνιστών, μη αποδείξιμα υπερθετικά, αργκό που δεν θέλετε. Κάθε διαφήμιση ελέγχεται με αυτή τη λίστα.',
      'ip.m.competitors.h': 'Με ποιους ανταγωνίζεστε, ένας ανά γραμμή: όνομα, ιστότοπος και το αναγνωριστικό της σελίδας τους στο Facebook, χωρισμένα με «|». Το Ραντάρ παρακολουθεί τις διαφημίσεις τους· το αναγνωριστικό βρίσκεται στην ενότητα Πληροφορίες της σελίδας τους.',
      'ip.m.products.h': 'Τα προϊόντα σας, ένα ανά γραμμή: όνομα, μετά «|», μετά ό,τι μετράει (τιμή, για ποιον είναι, ο κύριος ισχυρισμός). Οι καμπάνιες για ένα προϊόν διαβάζουν πρώτα τη γραμμή του.',
      'ip.m.style.h': 'Πώς πρέπει να δείχνουν οι εικόνες σας, ένας κανόνας ανά γραμμή: «πάντα φυσικό φως», «όχι χαμόγελα stock», «προϊόν στο αριστερό τρίτο». Ο art director τους εφαρμόζει σε κάθε σκηνή.',
      'ip.m.markets.h': 'Οι χώρες όπου πουλάτε, διψήφιοι κωδικοί χωρισμένοι με κόμμα (GR, CY, DE). Κανόνες συμμόρφωσης, αργίες και τιμές ακολουθούν αυτή τη λίστα.',
      'ip.r.countries.h': 'Οι χώρες ΕΕ ή ΗΒ στις βιβλιοθήκες διαφημίσεων των οποίων ψάχνει το Ραντάρ. Διψήφιοι κωδικοί· όσο περισσότερες χώρες, τόσο περισσότερο διαρκεί η σάρωση.',
      'ip.r.terms.h': 'Λέξεις προς αναζήτηση στις διαφημίσεις των ανταγωνιστών, π.χ. κατηγορία προϊόντος ή ισχυρισμός. Αφήστε το κενό για σάρωση μόνο κατά διαφημιζόμενο.',
      'ip.x.headline.h': 'Ο τίτλος προς τοπικοποίηση, όπως τρέχει στην αγορά προέλευσης. Σύντομος· η μετάφραση κρατά το μήκος και τη δύναμή του.',
      'ip.x.primary.h': 'Το κύριο κείμενο της διαφήμισης προς τοπικοποίηση. Επικολλήστε το ολόκληρο· ιδιωματισμοί και τιμές προσαρμόζονται για κάθε χώρα-στόχο, όχι λέξη προς λέξη.',
      'ip.x.cta.h': 'Το κείμενο του κουμπιού όπως τρέχει τώρα. Κάθε αγορά παίρνει τη δική της φυσική πρόσκληση σε δράση, ανάλογα με ό,τι προσφέρει το δίκτυο εκεί.',
      'ip.x.visual.h': 'Τι δείχνει η εικόνα, σε μία γραμμή, ώστε πολιτισμικές λεπτομέρειες (άνθρωποι, φαγητό, χώροι) να προσαρμοστούν για κάθε χώρα. Αφήστε το κενό για να μείνει το οπτικό ως έχει.',
      'ip.x.price.h': 'Η τιμή στην αγορά προέλευσης, μόνο αριθμοί. Μετατρέπεται και στρογγυλοποιείται σε φυσική τοπική τιμή για κάθε χώρα-στόχο.',
      'ip.x.currency.h': 'Το νόμισμα της παραπάνω τιμής (EUR, RON, GBP). Οι τιμές-στόχοι χρησιμοποιούν το νόμισμα κάθε αγοράς.',
      'ip.k.text.h': 'Το πλήρες κείμενο της διαφήμισης προς έλεγχο: τίτλος, κύριο κείμενο και ισχυρισμοί. Ο έλεγχος αναφέρει κάθε επικίνδυνη πρόταση με τον κανόνα που μπορεί να παραβιάζει.',
      'ip.k.market.h': 'Η χώρα όπου θα τρέξει η διαφήμιση. Οι κανόνες διαφέρουν ανά αγορά: ισχυρισμός επιτρεπτός σε μία χώρα μπορεί να απαγορεύεται σε άλλη.',
      'ip.k.lang.h': 'Η γλώσσα στην οποία είναι γραμμένη η διαφήμιση, ώστε ο έλεγχος να διαβάζει σωστά τους ιδιωματισμούς και να γράφει τη συμμορφούμενη εκδοχή στην ίδια γλώσσα.',
      'ip.m.voice.ex.1.t': 'Έμπιστος φίλος',
      'ip.m.voice.ex.1.b': 'Σίγουρη και απλή, σαν γνώστης φίλος που εξηγεί, ποτέ σαν πωλητής.',
      'ip.m.voice.ex.2.t': 'Ειδικός',
      'ip.m.voice.ex.2.b': 'Ακριβής και ήρεμη, η φωνή ενός ειδικού που το έχει δει εκατό φορές.',
      'ip.m.voice.ex.3.t': 'Παιχνιδιάρικη',
      'ip.m.voice.ex.3.b': 'Ελαφριά και πνευματώδης, σύντομες προτάσεις, ένα κλείσιμο του ματιού κάθε τρίτη γραμμή, ποτέ ανόητη.',
      'ip.m.claims.ex.1.t': 'Προϊόν',
      'ip.m.claims.ex.1.b': 'Κλινικά δοκιμασμένο σε 120 άτομα\n100 % ανακυκλωμένο βαμβάκι\nΑποστολή εντός 24 ωρών',
      'ip.m.claims.ex.2.t': 'Υπηρεσίες',
      'ip.m.claims.ex.2.b': 'Πάνω από 2.000 έργα από το 2015\nΠιστοποίηση [πιστοποίηση]\nΑπάντηση εντός μίας εργάσιμης ημέρας',
      'ip.m.claims.ex.3.t': 'Εφαρμογή',
      'ip.m.claims.ex.3.b': 'Τη χρησιμοποιούν 50.000 άνθρωποι\nΒαθμολογία 4,8 στο App Store\nΣυμμόρφωση με GDPR, δεδομένα στην ΕΕ',
      'ip.m.style.ex.1.t': 'Φυσικό',
      'ip.m.style.ex.1.b': 'πάντα φυσικό φως\nαληθινοί άνθρωποι, όχι χαμόγελα stock\nτο προϊόν στο αριστερό τρίτο',
      'ip.m.style.ex.2.t': 'Στούντιο',
      'ip.m.style.ex.2.b': 'καθαρά φόντα στούντιο στα χρώματα της μάρκας\nκαθαρή εστίαση στο προϊόν\nχωρίς αντικείμενα εκτός από όσα πουλάμε',
      'ip.m.style.ex.3.t': 'Εκδοτικό',
      'ip.m.style.ex.3.b': 'μουντή παλέτα, κόκκος φιλμ\nευρεία πλάνα με χώρο για κείμενο\nχωρίς κείμενο μέσα στην εικόνα',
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
      'ip.gen.done': 'Οι παραλλαγές δημιουργήθηκαν',
      'ip.m.voice.ph': 'π.χ. Ζεστή και άμεση, με λίγο χιούμορ — μιλάμε σαν φίλος που ξέρει, ποτέ σαν πωλητής.',
      'ip.m.voice.hint': 'Δύο–τρεις προτάσεις για το πώς μιλά η μάρκα. Κάθε δημιουργία για αυτή τη μάρκα ξεκινά από αυτές.',
      'ip.m.tone.hint': 'Σύρετε κάθε ζεύγος προς την πλευρά που θέλετε· το κέντρο σημαίνει ισορροπημένο.',
      'ip.m.claims.ph': '100% ανακυκλωμένο βαμβάκι\nΑποστολή εντός 24 ωρών',
      'ip.m.claims.hint': 'Ένας ισχυρισμός ανά γραμμή. Μόνο αυτοί μπορούν να εμφανίζονται στο κείμενο· οτιδήποτε ισχυρότερο επισημαίνεται από τον έλεγχο συμμόρφωσης.',
      'ip.m.disclaimers.ph': 'DE,AT: Οι τιμές περιλαμβάνουν ΦΠΑ.\nΗ προσφορά ισχύει έως 31 Μαρτίου',
      'ip.m.disclaimers.hint': 'Μία ανά γραμμή. Ξεκινήστε τη γραμμή με κωδικούς χωρών και άνω-κάτω τελεία για να ισχύει μόνο σε αυτές τις αγορές· ο έλεγχος προσθέτει όσες λείπουν.',
      'ip.m.banned.ph': 'φθηνό, εγγυημένο, το καλύτερο',
      'ip.m.banned.hint': 'Χωρισμένες με κόμμα. Κείμενο που χρησιμοποιεί μία από αυτές δεν περνά τον έλεγχο πριν τη δημοσίευση.',
      'ip.m.competitors.ph': 'Acme | acme.com | 123456789\nglobex.com\nhttps://www.initech.com/',
      'ip.m.competitors.hint': 'Ένας ανά γραμμή: όνομα | ιστότοπος | ID σελίδας Facebook, χωρισμένα με «|». Ένας ιστότοπος μόνος αρκεί — το όνομα προκύπτει από αυτόν. Το ραντάρ διαβάζει τον ιστότοπο και, όταν είναι διαθέσιμες, τις διαφημίσεις της σελίδας.',
      'ip.m.products.ph': 'Λινό πουκάμισο | το πιο δημοφιλές, τρία χρώματα',
      'ip.m.products.hint': 'Ένα ανά γραμμή: όνομα | σημειώσεις. Τα κείμενα και ο σχεδιασμός αναφέρονται στο σωστό προϊόν.',
      'ip.m.style.ph': 'Απαλό φως ημέρας, παστέλ φόντα, χωρίς ψεύτικα χαμόγελα',
      'ip.m.style.hint': 'Μία σημείωση ανά γραμμή· κάθε brief εικόνας τις ακολουθεί.',
      'ip.m.markets.ph': 'RO, DE, FR', 'ip.m.markets.hint': 'Διγράμματοι κωδικοί χωρών. Το ραντάρ και η καρτέλα Αγορές ξεκινούν από αυτούς.',
      'ip.m.regulated.hint': 'Επιλέξτε όσες ισχύουν: ο έλεγχος συμμόρφωσης εφαρμόζει τους αυστηρότερους κανόνες αυτών των κατηγοριών.',
      'ip.m.comp.parsed': 'Έγινε κατανοητό ως', 'ip.m.comp.noDomain': 'χωρίς ιστότοπο — το ραντάρ δεν μπορεί να το διαβάσει', 'ip.m.comp.page': 'Σελίδα {id}',
      'ip.m.comp.none': 'Τίποτα ακόμη — ένας ανταγωνιστής ανά γραμμή παραπάνω.',
      'ip.r.intro.title': 'Τι κάνει το ραντάρ',
      'ip.r.intro.body': 'Διαβάζει τους ιστοτόπους των ανταγωνιστών σας (όσους έχετε στη Μνήμη μάρκας) και, όπου η πλατφόρμα έχει πρόσβαση στη Meta Ad Library, τις διαφημίσεις τους που τρέχουν σε ΕΕ/ΗΒ. Ομαδοποιεί τα μηνύματα, δείχνει ποιες οπτικές κατέχουν και ποιες μένουν ελεύθερες και γράφει ένα αντι-brief από το οποίο μπορείτε να δημιουργήσετε.',
      'ip.r.intro.how': 'Προσθέστε στη Μνήμη μάρκας ανταγωνιστές με ιστότοπο, επιλέξτε τις χώρες και σαρώστε.',
      'ip.r.toMemory': 'Άνοιγμα Μνήμης μάρκας',
      'ip.r.why.noComp': 'Δεν υπάρχει τίποτα για σάρωση ακόμη: κανένας ανταγωνιστής στη Μνήμη μάρκας. Προσθέστε τουλάχιστον έναν με ιστότοπο.',
      'ip.r.why.noDomain': 'Οι ανταγωνιστές σας είναι καταχωρισμένοι χωρίς ιστότοπο και η Meta Ad Library δεν είναι διαθέσιμη σε αυτή την πλατφόρμα — το ραντάρ δεν έχει τίποτα να διαβάσει. Προσθέστε τους ιστοτόπους τους στη Μνήμη μάρκας.',
      'ip.r.why.site': 'Ο ιστότοπος {d} δεν μπόρεσε να διαβαστεί: δεν είναι δημόσιος ή απέρριψε το αίτημα.',
      'ip.r.why.lib': 'Η Meta Ad Library δεν μπόρεσε να ερωτηθεί αυτή τη φορά: {e}',
      'ip.r.why.nothing': 'Η σάρωση έφτασε στους ιστοτόπους αλλά δεν βρήκε αξιοποιήσιμο μήνυμα (ούτε σλόγκαν ούτε πρόταση αξίας στην αρχική σελίδα). Δοκιμάστε να προσθέσετε το ID σελίδας ή όρους αναζήτησης.',
      'ip.r.last': 'Τελευταία σάρωση {t} · {n} στοιχεία',
      'ip.x.intro.title': 'Τι κάνει αυτή η καρτέλα',
      'ip.x.intro.body': 'Παίρνει μία διαφήμιση — τίτλο, κείμενο, CTA, οπτική κατεύθυνση — και την ξαναγράφει για κάθε χώρα που επιλέγετε: εγγενές κείμενο, την τιμή στην τοπική μορφή αριθμών (ποτέ μετατρεπόμενη), τις τοπικές περιστάσεις των επόμενων εβδομάδων και πολιτισμικές σημειώσεις. Ο σχεδιασμός και η μεταδημιουργία στο Studio χρησιμοποιούν τους ίδιους κανόνες ανά αγορά: γλώσσα, νόμισμα, αργίες και τόνο.',
      'ip.x.intro.how': 'Επικολλήστε τη διαφήμιση ή πάρτε την τελευταία που δημιουργήθηκε, επιλέξτε έως δέκα χώρες, πατήστε Τοπικοποίηση· έπειτα δημιουργήστε την παραλλαγή που θέλετε απευθείας από την κάρτα της. Αγορές, γλώσσες, νομίσματα και αργίες προέρχονται από τον πίνακα αγορών της πλατφόρμας· το κείμενο το γράφει η AI με εφαρμοσμένη τη Μνήμη μάρκας.',
      'ip.x.empty': 'Καμία παραλλαγή ακόμη — συμπληρώστε τη διαφήμιση παραπάνω (ή πάρτε την τελευταία που δημιουργήθηκε), επιλέξτε χώρες και πατήστε Τοπικοποίηση.',
      'ip.x.toStudio': 'Δημιουργήστε πρώτα μια διαφήμιση στο Studio',
      'ip.k.intro.title': 'Η πύλη πριν τη δημοσίευση',
      'ip.k.intro.body': 'Κάθε δημιουργικό περνά από αυτόν τον έλεγχο πριν δημοσιευτεί: σήμανση AI (διαπιστευτήρια περιεχομένου στο αρχείο και η ετικέτα AI του δικτύου, όπως απαιτεί ο AI Act της ΕΕ), οι απαγορευμένες λέξεις και οι υποχρεωτικές δηλώσεις από τη Μνήμη μάρκας, και οι κανόνες των ρυθμιζόμενων κατηγοριών — υγεία, χρηματοοικονομικά, ακίνητα, αλκοόλ, τυχερά παιχνίδια, κρυπτο — ανά αγορά. Ένα μπλοκαρισμένο κείμενο δεν βγαίνει ποτέ από το στούντιο· ένα διορθώσιμο επιστρέφει με τις δηλώσεις που έλειπαν προσαρτημένες.',
      'ip.k.intro.how': 'Επικολλήστε ένα κείμενο παρακάτω για να το ελέγξετε χειροκίνητα. Για τους δικούς κανόνες ενός πελάτη, συμπληρώστε απαγορευμένες λέξεις, υποχρεωτικές δηλώσεις και ρυθμιζόμενες κατηγορίες στη Μνήμη μάρκας — ισχύουν σε κάθε έλεγχο για αυτή τη μάρκα.',
      'ip.k.toMemory': 'Προσθήκη των κανόνων του πελάτη στη Μνήμη μάρκας',
      'ip.k.empty': 'Επικολλήστε ένα κείμενο και πατήστε Έλεγχος κειμένου — τα ζητήματα, οι κανόνες που εφαρμόστηκαν και μια συμμορφωμένη εκδοχή εμφανίζονται εδώ.'
    },
    fr: {
      'ip.proof.evidence': 'Référence source',
      'ip.proof.product': 'Nom exact du produit',
      'ip.proof.market': 'Marché',
      'ip.proof.valid_until': 'Valable au (UTC)',
      'ip.proof.hint': 'Seules les affirmations avec source sont retenues. Sans produit, usage réservé à la marque.',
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
      'ip.m.voice.h': 'Comment sonne la marque, en une phrase : « Sûre et simple, comme un bon médecin qui explique. » Chaque rédacteur la suit.',
      'ip.m.claims.h': 'Les affirmations que vous avez le droit de faire, une par ligne, chacune prouvable sur demande : « Testé cliniquement sur 120 personnes ». Les publicités n’utilisent que celles-ci quand la catégorie est réglementée.',
      'ip.m.disclaimers.h': 'Mentions exigées par la loi ou votre service juridique sous une publicité, une par ligne. Commencez une ligne par des codes de marché et deux-points pour la limiter : « DE,AT: Zu Risiken und Nebenwirkungen… ».',
      'ip.m.banned.h': 'Mots et expressions à ne jamais faire apparaître, séparés par des virgules : noms de concurrents, superlatifs non prouvables, argot que vous refusez. Chaque publicité est vérifiée contre cette liste.',
      'ip.m.competitors.h': 'Vos concurrents, un par ligne : nom, site et identifiant de leur page Facebook, séparés par « | ». Radar surveille leurs publicités ; l’identifiant se trouve dans la section À propos de leur page.',
      'ip.m.products.h': 'Vos produits, un par ligne : le nom, puis « | », puis ce qui compte (prix, pour qui, promesse phare). Les campagnes sur un produit lisent d’abord sa ligne.',
      'ip.m.style.h': 'L’aspect voulu de vos images, une règle par ligne : « toujours en lumière naturelle », « pas de sourires de banque d’images », « produit dans le tiers gauche ». Le directeur artistique les applique à chaque scène.',
      'ip.m.markets.h': 'Les pays où vous vendez, codes à deux lettres séparés par des virgules (FR, BE, CH). Règles de conformité, fêtes et prix suivent cette liste.',
      'ip.r.countries.h': 'Les pays de l’UE ou du Royaume-Uni dont Radar fouille les bibliothèques publicitaires. Codes à deux lettres ; plus il y a de pays, plus l’analyse est longue.',
      'ip.r.terms.h': 'Mots à chercher dans les publicités des concurrents, par exemple une catégorie de produit ou une promesse. Laissez vide pour analyser par annonceur seulement.',
      'ip.x.headline.h': 'Le titre à localiser, tel qu’il est diffusé sur le marché d’origine. Court ; la traduction garde sa longueur et son impact.',
      'ip.x.primary.h': 'Le texte principal de la publicité à localiser. Collez-le en entier ; expressions et prix sont adaptés à chaque pays cible, pas traduits mot à mot.',
      'ip.x.cta.h': 'Le texte du bouton tel qu’il est diffusé. Chaque marché reçoit son propre appel à l’action naturel, adapté à ce que le réseau y propose.',
      'ip.x.visual.h': 'Ce que montre l’image, en une ligne, pour adapter les détails culturels (personnes, nourriture, décors) à chaque pays. Laissez vide pour garder le visuel tel quel.',
      'ip.x.price.h': 'Le prix sur le marché d’origine, chiffres uniquement. Il est converti et arrondi à un prix local naturel pour chaque pays cible.',
      'ip.x.currency.h': 'La devise du prix ci-dessus (EUR, RON, GBP). Les prix cibles utilisent la devise de chaque marché.',
      'ip.k.text.h': 'Le texte complet de la publicité à vérifier : titre, texte principal et affirmations. Le contrôle signale chaque phrase à risque avec la règle qu’elle peut enfreindre.',
      'ip.k.market.h': 'Le pays où la publicité sera diffusée. Les règles varient selon le marché : une affirmation permise dans un pays peut être interdite dans un autre.',
      'ip.k.lang.h': 'La langue dans laquelle la publicité est écrite, pour que le contrôle lise correctement les expressions et rédige la version conforme dans la même langue.',
      'ip.m.voice.ex.1.t': 'Ami de confiance',
      'ip.m.voice.ex.1.b': 'Assurée et simple, comme un ami qui s’y connaît et explique, jamais comme un vendeur.',
      'ip.m.voice.ex.2.t': 'Expert',
      'ip.m.voice.ex.2.b': 'Précise et calme, la voix d’un spécialiste qui a vu ça cent fois.',
      'ip.m.voice.ex.3.t': 'Enjouée',
      'ip.m.voice.ex.3.b': 'Légère et spirituelle, phrases courtes, un clin d’œil toutes les trois lignes, jamais niaise.',
      'ip.m.claims.ex.1.t': 'Produit',
      'ip.m.claims.ex.1.b': 'Testé cliniquement sur 120 personnes\nCoton 100 % recyclé\nExpédié sous 24 heures',
      'ip.m.claims.ex.2.t': 'Services',
      'ip.m.claims.ex.2.b': 'Plus de 2 000 projets livrés depuis 2015\nCertifié [certification]\nRéponse sous un jour ouvré',
      'ip.m.claims.ex.3.t': 'Application',
      'ip.m.claims.ex.3.b': 'Utilisée par 50 000 personnes\nNotée 4,8 sur l’App Store\nConforme au RGPD, données hébergées dans l’UE',
      'ip.m.style.ex.1.t': 'Naturel',
      'ip.m.style.ex.1.b': 'toujours en lumière naturelle\nde vraies personnes, pas de sourires de banque d’images\nle produit dans le tiers gauche',
      'ip.m.style.ex.2.t': 'Studio',
      'ip.m.style.ex.2.b': 'fonds studio épurés aux couleurs de la marque\nnetteté sur le produit\naucun accessoire hormis ce que nous vendons',
      'ip.m.style.ex.3.t': 'Éditorial',
      'ip.m.style.ex.3.b': 'palette sourde, grain de film\nplans larges avec de l’espace pour le texte\npas de texte dans l’image',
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
      'ip.gen.done': 'Variantes générées',
      'ip.m.voice.ph': 'ex. Chaleureuse et directe, avec une pointe d’humour — nous parlons comme un ami qui s’y connaît, jamais comme un vendeur.',
      'ip.m.voice.hint': 'Deux ou trois phrases sur la façon dont la marque parle. Chaque génération pour cette marque part de là.',
      'ip.m.tone.hint': 'Glissez chaque paire vers le côté voulu ; le centre signifie équilibré.',
      'ip.m.claims.ph': 'Coton 100 % recyclé\nExpédié sous 24 h',
      'ip.m.claims.hint': 'Une allégation par ligne. Seules celles-ci peuvent apparaître dans le texte ; toute allégation plus forte est signalée par le contrôle de conformité.',
      'ip.m.disclaimers.ph': 'DE,AT : Prix TTC.\nOffre valable jusqu’au 31 mars',
      'ip.m.disclaimers.hint': 'Une par ligne. Commencez la ligne par des codes pays et deux-points pour la limiter à ces marchés ; le contrôle ajoute celles qui manquent.',
      'ip.m.banned.ph': 'pas cher, garanti, le meilleur',
      'ip.m.banned.hint': 'Séparés par des virgules. Un texte qui en utilise un échoue au contrôle avant publication.',
      'ip.m.competitors.ph': 'Acme | acme.com | 123456789\nglobex.com\nhttps://www.initech.com/',
      'ip.m.competitors.hint': 'Un par ligne : nom | site web | ID de Page Facebook, séparés par « | ». Un site seul suffit — le nom en est déduit. Le radar lit le site et, quand elles sont disponibles, les publicités de la Page.',
      'ip.m.products.ph': 'Chemise en lin | meilleure vente, trois coloris',
      'ip.m.products.hint': 'Un par ligne : nom | notes. Les textes et le planificateur désignent le bon produit.',
      'ip.m.style.ph': 'Lumière du jour douce, fonds pastel, pas de sourires de banque d’images',
      'ip.m.style.hint': 'Une note par ligne ; chaque brief d’image les suit.',
      'ip.m.markets.ph': 'RO, DE, FR', 'ip.m.markets.hint': 'Codes pays à deux lettres. Le radar et l’onglet Marchés partent de là.',
      'ip.m.regulated.hint': 'Cochez ce qui s’applique : le contrôle de conformité applique les règles plus strictes de ces catégories.',
      'ip.m.comp.parsed': 'Compris comme', 'ip.m.comp.noDomain': 'sans site — le radar ne peut pas le lire', 'ip.m.comp.page': 'Page {id}',
      'ip.m.comp.none': 'Rien pour l’instant — un concurrent par ligne ci-dessus.',
      'ip.r.intro.title': 'Ce que fait le radar',
      'ip.r.intro.body': 'Il lit les sites de vos concurrents (ceux listés dans la Mémoire de marque) et, là où la plateforme a accès à la Meta Ad Library, leurs publicités diffusées dans l’UE et au Royaume-Uni. Il regroupe les messages, montre les angles qu’ils occupent et ceux encore libres, et rédige un contre-brief à partir duquel vous pouvez générer.',
      'ip.r.intro.how': 'Ajoutez dans la Mémoire de marque des concurrents avec un site, choisissez les pays, puis lancez l’analyse.',
      'ip.r.toMemory': 'Ouvrir la Mémoire de marque',
      'ip.r.why.noComp': 'Rien à analyser pour l’instant : aucun concurrent dans la Mémoire de marque. Ajoutez-en au moins un avec un site.',
      'ip.r.why.noDomain': 'Vos concurrents sont listés sans site, et la Meta Ad Library n’est pas disponible sur cette plateforme — le radar n’a rien à lire. Ajoutez leurs sites dans la Mémoire de marque.',
      'ip.r.why.site': '{d} n’a pas pu être lu : ce n’est pas un site public, ou il a refusé la requête.',
      'ip.r.why.lib': 'La Meta Ad Library n’a pas pu être interrogée cette fois : {e}',
      'ip.r.why.nothing': 'L’analyse a atteint les sites mais n’a trouvé aucun message exploitable (ni slogan ni promesse sur la page d’accueil). Essayez d’ajouter l’ID de Page ou des termes de recherche.',
      'ip.r.last': 'Dernière analyse {t} · {n} éléments',
      'ip.x.intro.title': 'Ce que fait cet onglet',
      'ip.x.intro.body': 'Il prend une publicité — titre, texte, CTA, direction visuelle — et la réécrit pour chaque pays coché : texte natif, prix au format numérique local (jamais converti), occasions locales des prochaines semaines et notes culturelles. Le planificateur et la transcréation du Studio appliquent les mêmes règles par marché : langue, devise, fêtes et ton.',
      'ip.x.intro.how': 'Collez la publicité ou reprenez la dernière générée, cochez jusqu’à dix pays, appuyez sur Localiser ; puis générez la variante qui vous plaît directement depuis sa carte. Marchés, langues, devises et fêtes viennent de la table des marchés de la plateforme ; le texte est écrit par l’IA avec votre Mémoire de marque appliquée.',
      'ip.x.empty': 'Aucune variante pour l’instant — renseignez la publicité ci-dessus (ou reprenez la dernière générée), cochez les pays et appuyez sur Localiser.',
      'ip.x.toStudio': 'Générez d’abord une publicité dans le Studio',
      'ip.k.intro.title': 'Le contrôle avant publication',
      'ip.k.intro.body': 'Chaque création passe ce contrôle avant d’être publiée : marquage IA (identifiants de contenu dans le fichier plus l’étiquette IA du réseau, comme l’exige l’AI Act de l’UE), mots interdits et mentions obligatoires de la Mémoire de marque, et règles des catégories réglementées — santé, finance, immobilier, alcool, jeux d’argent, crypto — par marché. Un texte bloqué ne quitte jamais le studio ; un texte corrigeable revient avec les mentions manquantes ajoutées.',
      'ip.k.intro.how': 'Collez un texte ci-dessous pour le vérifier à la main. Pour les règles propres à un client, renseignez les mots interdits, les mentions obligatoires et les catégories réglementées dans la Mémoire de marque — elles s’appliquent à chaque contrôle pour cette marque.',
      'ip.k.toMemory': 'Ajouter les règles du client dans la Mémoire de marque',
      'ip.k.empty': 'Collez un texte et appuyez sur Vérifier le texte — les problèmes, les règles appliquées et une version conforme apparaissent ici.'
    },
    de: {
      'ip.proof.evidence': 'Quellenangabe',
      'ip.proof.product': 'Genauer Produktname',
      'ip.proof.market': 'Markt',
      'ip.proof.valid_until': 'Gültig bis (UTC)',
      'ip.proof.hint': 'Nur Aussagen mit Quelle sind zulässig. Produkt nur für Markenentwürfe leer lassen.',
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
      'ip.m.voice.h': 'Wie die Marke klingt, in einem Satz: „Souverän und schlicht, wie eine gute Ärztin, die erklärt.“ Jeder Texter folgt ihm.',
      'ip.m.claims.h': 'Aussagen, die Sie machen dürfen, eine pro Zeile, jede auf Nachfrage belegbar: „Klinisch an 120 Personen getestet“. Anzeigen nutzen nur diese, wenn die Kategorie reguliert ist.',
      'ip.m.disclaimers.h': 'Zeilen, die Gesetz oder Rechtsabteilung unter einer Anzeige verlangen, eine pro Zeile. Beginnen Sie eine Zeile mit Marktcodes und Doppelpunkt, um sie einzugrenzen: „DE,AT: Zu Risiken und Nebenwirkungen …“.',
      'ip.m.banned.h': 'Wörter und Wendungen, die nie vorkommen dürfen, durch Kommas getrennt: Namen von Wettbewerbern, unbelegbare Superlative, unerwünschter Slang. Jede Anzeige wird gegen diese Liste geprüft.',
      'ip.m.competitors.h': 'Ihre Wettbewerber, einer pro Zeile: Name, Website und die ID ihrer Facebook-Seite, getrennt durch „|“. Radar beobachtet deren Anzeigen; die Seiten-ID steht im Bereich Info ihrer Facebook-Seite.',
      'ip.m.products.h': 'Ihre Produkte, eines pro Zeile: Name, dann „|“, dann was zählt (Preis, für wen, die Kernaussage). Kampagnen zu einem Produkt lesen zuerst dessen Zeile.',
      'ip.m.style.h': 'Wie Ihre Bilder aussehen sollen, eine Regel pro Zeile: „immer natürliches Licht“, „keine Stockfoto-Lächeln“, „Produkt im linken Drittel“. Die Art-Direktion wendet sie auf jede Szene an.',
      'ip.m.markets.h': 'Die Länder, in denen Sie verkaufen, als Zwei-Buchstaben-Codes mit Kommas (DE, AT, CH). Compliance-Regeln, Feiertage und Preise folgen dieser Liste.',
      'ip.r.countries.h': 'Die EU- oder UK-Länder, deren Anzeigenbibliotheken Radar durchsucht. Zwei-Buchstaben-Codes; je mehr Länder, desto länger dauert ein Scan.',
      'ip.r.terms.h': 'Wörter, nach denen in den Anzeigen der Wettbewerber gesucht wird, etwa eine Produktkategorie oder eine Aussage. Leer lassen, um nur nach Werbetreibendem zu scannen.',
      'ip.x.headline.h': 'Die zu lokalisierende Headline, wie sie im Ausgangsmarkt läuft. Kurz; die Übersetzung behält Länge und Schlagkraft.',
      'ip.x.primary.h': 'Der Haupttext der Anzeige, der lokalisiert wird. Ganz einfügen; Redewendungen und Preise werden für jedes Zielland angepasst, nicht Wort für Wort übersetzt.',
      'ip.x.cta.h': 'Der Button-Text, wie er jetzt läuft. Jeder Markt bekommt seine eigene natürliche Handlungsaufforderung, passend zu dem, was das Netzwerk dort anbietet.',
      'ip.x.visual.h': 'Was das Bild zeigt, in einer Zeile, damit kulturelle Details (Menschen, Essen, Orte) für jedes Land angepasst werden können. Leer lassen, um das Motiv unverändert zu behalten.',
      'ip.x.price.h': 'Der Preis im Ausgangsmarkt, nur Zahlen. Er wird für jedes Zielland umgerechnet und auf einen natürlichen lokalen Preis gerundet.',
      'ip.x.currency.h': 'Die Währung des Preises oben (EUR, RON, GBP). Zielpreise nutzen die Währung des jeweiligen Markts.',
      'ip.k.text.h': 'Der vollständige Anzeigentext zur Prüfung: Headline, Haupttext und alle Aussagen. Die Prüfung meldet jeden riskanten Satz mit der Regel, die er verletzen könnte.',
      'ip.k.market.h': 'Das Land, in dem die Anzeige laufen wird. Die Regeln unterscheiden sich je Markt: eine in einem Land erlaubte Aussage kann in einem anderen verboten sein.',
      'ip.k.lang.h': 'Die Sprache, in der die Anzeige geschrieben ist, damit die Prüfung Redewendungen richtig liest und die konforme Fassung in derselben Sprache schreibt.',
      'ip.m.voice.ex.1.t': 'Vertrauter Freund',
      'ip.m.voice.ex.1.b': 'Souverän und schlicht, wie ein kundiger Freund, der erklärt, nie wie ein Verkäufer.',
      'ip.m.voice.ex.2.t': 'Experte',
      'ip.m.voice.ex.2.b': 'Präzise und ruhig, die Stimme eines Spezialisten, der das schon hundertmal gesehen hat.',
      'ip.m.voice.ex.3.t': 'Verspielt',
      'ip.m.voice.ex.3.b': 'Leicht und witzig, kurze Sätze, ein Augenzwinkern in jeder dritten Zeile, nie albern.',
      'ip.m.claims.ex.1.t': 'Produkt',
      'ip.m.claims.ex.1.b': 'Klinisch an 120 Personen getestet\n100 % recycelte Baumwolle\nVersand innerhalb von 24 Stunden',
      'ip.m.claims.ex.2.t': 'Dienstleistung',
      'ip.m.claims.ex.2.b': 'Über 2.000 Projekte seit 2015\nZertifiziert nach [Zertifizierung]\nAntwort innerhalb eines Werktags',
      'ip.m.claims.ex.3.t': 'App',
      'ip.m.claims.ex.3.b': 'Von 50.000 Menschen genutzt\n4,8 Sterne im App Store\nDSGVO-konform, Daten in der EU gespeichert',
      'ip.m.style.ex.1.t': 'Natürlich',
      'ip.m.style.ex.1.b': 'immer natürliches Licht\nechte Menschen, keine Stockfoto-Lächeln\nProdukt im linken Drittel',
      'ip.m.style.ex.2.t': 'Studio',
      'ip.m.style.ex.2.b': 'saubere Studiohintergründe in Markenfarben\nscharfer Produktfokus\nkeine Requisiten außer dem, was wir verkaufen',
      'ip.m.style.ex.3.t': 'Editorial',
      'ip.m.style.ex.3.b': 'gedämpfte Palette, Filmkorn\nweite Einstellungen mit Platz für Text\nkein Text im Bild',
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
      'ip.gen.done': 'Varianten generiert',
      'ip.m.voice.ph': 'z. B. Warm und direkt, mit etwas Witz — wir sprechen wie ein Freund, der sich auskennt, nie wie ein Verkäufer.',
      'ip.m.voice.hint': 'Zwei bis drei Sätze dazu, wie die Marke spricht. Jede Generierung für diese Marke beginnt damit.',
      'ip.m.tone.hint': 'Schieben Sie jedes Paar zur gewünschten Seite; die Mitte bedeutet ausgewogen.',
      'ip.m.claims.ph': '100 % recycelte Baumwolle\nVersand innerhalb von 24 Stunden',
      'ip.m.claims.hint': 'Eine Aussage pro Zeile. Nur diese dürfen im Text vorkommen; alles Stärkere markiert die Compliance-Prüfung.',
      'ip.m.disclaimers.ph': 'DE,AT: Preise inkl. MwSt.\nAngebot gültig bis 31. März',
      'ip.m.disclaimers.hint': 'Einer pro Zeile. Beginnen Sie die Zeile mit Ländercodes und Doppelpunkt, damit er nur für diese Märkte gilt; die Prüfung ergänzt fehlende Hinweise.',
      'ip.m.banned.ph': 'billig, garantiert, das Beste',
      'ip.m.banned.hint': 'Durch Komma getrennt. Ein Text mit einem dieser Wörter fällt bei der Prüfung vor der Veröffentlichung durch.',
      'ip.m.competitors.ph': 'Acme | acme.com | 123456789\nglobex.com\nhttps://www.initech.com/',
      'ip.m.competitors.hint': 'Einer pro Zeile: Name | Website | Facebook-Seiten-ID, getrennt durch „|“. Eine Website allein genügt — der Name wird daraus abgeleitet. Das Radar liest die Website und, wenn verfügbar, die Anzeigen der Seite.',
      'ip.m.products.ph': 'Leinenhemd | Bestseller, drei Farben',
      'ip.m.products.hint': 'Eines pro Zeile: Name | Notizen. Texte und Planer beziehen sich auf das richtige Produkt.',
      'ip.m.style.ph': 'Weiches Tageslicht, Pastellhintergründe, keine Stockfoto-Lächeln',
      'ip.m.style.hint': 'Eine Notiz pro Zeile; jedes Bild-Briefing folgt ihnen.',
      'ip.m.markets.ph': 'RO, DE, FR', 'ip.m.markets.hint': 'Zweibuchstabige Ländercodes. Radar und der Tab Märkte gehen davon aus.',
      'ip.m.regulated.hint': 'Markieren Sie, was zutrifft: Die Compliance-Prüfung wendet die strengeren Regeln dieser Kategorien an.',
      'ip.m.comp.parsed': 'Verstanden als', 'ip.m.comp.noDomain': 'ohne Website — das Radar kann ihn nicht lesen', 'ip.m.comp.page': 'Seite {id}',
      'ip.m.comp.none': 'Noch nichts — ein Wettbewerber pro Zeile oben.',
      'ip.r.intro.title': 'Was das Radar macht',
      'ip.r.intro.body': 'Es liest die Websites Ihrer Wettbewerber (die im Markengedächtnis stehen) und, wo diese Plattform Zugang zur Meta Ad Library hat, deren in EU/UK laufende Anzeigen. Es gruppiert die Botschaften, zeigt, welche Ansätze sie besetzen und welche noch frei sind, und schreibt ein Gegen-Briefing, aus dem Sie generieren können.',
      'ip.r.intro.how': 'Fügen Sie im Markengedächtnis Wettbewerber mit Website hinzu, wählen Sie die Länder und starten Sie den Scan.',
      'ip.r.toMemory': 'Markengedächtnis öffnen',
      'ip.r.why.noComp': 'Noch nichts zu scannen: Im Markengedächtnis steht kein Wettbewerber. Fügen Sie mindestens einen mit Website hinzu.',
      'ip.r.why.noDomain': 'Ihre Wettbewerber sind ohne Website eingetragen, und die Meta Ad Library ist auf dieser Plattform nicht verfügbar — das Radar hat nichts zu lesen. Tragen Sie ihre Websites im Markengedächtnis ein.',
      'ip.r.why.site': '{d} konnte nicht gelesen werden: keine öffentliche Website, oder sie hat die Anfrage abgelehnt.',
      'ip.r.why.lib': 'Die Meta Ad Library konnte diesmal nicht abgefragt werden: {e}',
      'ip.r.why.nothing': 'Der Scan hat die Websites erreicht, aber keine verwertbare Botschaft gefunden (kein Slogan, kein Nutzenversprechen auf der Startseite). Versuchen Sie es mit der Seiten-ID oder Suchbegriffen.',
      'ip.r.last': 'Letzter Scan {t} · {n} Einträge',
      'ip.x.intro.title': 'Was dieser Tab macht',
      'ip.x.intro.body': 'Er nimmt eine Anzeige — Überschrift, Text, CTA, Bildsprache — und schreibt sie für jedes angehakte Land neu: muttersprachlicher Text, der Preis im lokalen Zahlenformat (nie umgerechnet), die lokalen Anlässe der nächsten Wochen und kulturelle Hinweise. Planer und Transkreation im Studio nutzen dieselben Regeln pro Markt: Sprache, Währung, Feiertage und Tonalität.',
      'ip.x.intro.how': 'Fügen Sie die Anzeige ein oder übernehmen Sie die letzte generierte, haken Sie bis zu zehn Länder an, drücken Sie Lokalisieren; dann generieren Sie die gewünschte Variante direkt aus ihrer Karte. Märkte, Sprachen, Währungen und Feiertage stammen aus der Markttabelle der Plattform; den Text schreibt die KI mit Ihrem Markengedächtnis.',
      'ip.x.empty': 'Noch keine Varianten — füllen Sie die Anzeige oben aus (oder übernehmen Sie die letzte generierte), haken Sie Länder an und drücken Sie Lokalisieren.',
      'ip.x.toStudio': 'Generieren Sie zuerst eine Anzeige im Studio',
      'ip.k.intro.title': 'Die Prüfung vor der Veröffentlichung',
      'ip.k.intro.body': 'Jedes Creative durchläuft diese Prüfung, bevor es veröffentlicht wird: KI-Kennzeichnung (Content Credentials in der Datei plus das KI-Label des Netzwerks, wie der EU AI Act es verlangt), die verbotenen Wörter und Pflichthinweise aus dem Markengedächtnis sowie die Regeln der regulierten Kategorien — Gesundheit, Finanzen, Immobilien, Alkohol, Glücksspiel, Krypto — pro Markt. Ein blockierter Text verlässt das Studio nie; ein korrigierbarer kommt mit den fehlenden Hinweisen zurück.',
      'ip.k.intro.how': 'Fügen Sie unten einen Text ein, um ihn von Hand zu prüfen. Für die eigenen Regeln eines Kunden tragen Sie verbotene Wörter, Pflichthinweise und regulierte Kategorien im Markengedächtnis ein — sie gelten für jede Prüfung dieser Marke.',
      'ip.k.toMemory': 'Kundenregeln im Markengedächtnis eintragen',
      'ip.k.empty': 'Fügen Sie einen Text ein und drücken Sie Text prüfen — die Probleme, die angewandten Regeln und eine konforme Fassung erscheinen hier.'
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
  function field(label, input, hint, key) {
    var lab = h('label', { text: label });
    var q = (key && typeof AP.hint === 'function') ? AP.hint(key + '.h', label) : null;
    var ex = (key && typeof AP.examples === 'function') ? AP.examples(key, input) : null;
    return h('div', { cls: 'ip-field' }, [q ? h('div', { cls: 'kh' }, [lab, q]) : lab, input, ex, hint ? h('small', { cls: 'ip-hint', text: hint }) : null]);
  }
  // field() by string key: the label text and its "?" explanation (<key>.h)
  function fieldK(key, input, hint) { return field(T(key), input, hint, key); }
  // T with {name} placeholders filled in
  function TV(k, vars) {
    var s = T(k);
    Object.keys(vars || {}).forEach(function (v) { s = s.split('{' + v + '}').join(String(vars[v])); });
    return s;
  }
  // an intro card: what the view does, where its data comes from, how an agency uses it; an optional action
  function intro(titleKey, paraKeys, action) {
    var p = h('div', { cls: 'ip-panel ip-intro' }, [h('div', { cls: 'ip-k', style: 'margin-top:0', text: T(titleKey) })]);
    paraKeys.forEach(function (k) { p.appendChild(h('p', { text: T(k) })); });
    if (action) p.appendChild(h('div', { cls: 'ip-row', style: 'margin-top:10px' }, [action]));
    return p;
  }
  function viewLink(key, hash) { return h('a', { cls: 'ip-btn ghost', href: hash, text: T(key) }); }

  // ---- competitors: one per line, in any of the forms a client types -------------------
  //   "Acme | acme.com | 123456789"  "Acme | acme.com"  "acme.com"  "https://www.acme.com/"  "Acme, acme.com"
  // -> {name, domain, page_id}; the scheme, "www." and any path are stripped from the domain
  // and the name is derived from the domain when it is missing.
  var HOST = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
  var GENERIC_LABELS = ['www', 'shop', 'store', 'app', 'm', 'web', 'en', 'de', 'fr', 'ro', 'el', 'it', 'es'];
  function hostOf(s) {
    var v = String(s || '').trim().toLowerCase().replace(/^[a-z][a-z0-9+.-]*:\/\//, '');
    v = v.split(/[\/?#]/)[0].split('@').pop().split(':')[0];
    return v.indexOf('www.') === 0 ? v.slice(4) : v;
  }
  function isHost(s) { return HOST.test(hostOf(s)); }
  function nameOf(domain) {
    var labels = domain.split('.');
    var l = labels.filter(function (x, i) { return i < labels.length - 1 && GENERIC_LABELS.indexOf(x) < 0; })[0] || labels[0];
    return l.charAt(0).toUpperCase() + l.slice(1);
  }
  function parseCompetitorLines(text) {
    return lines(text).map(function (line) {
      var parts = (line.indexOf('|') >= 0 ? line.split('|') : (line.indexOf(',') >= 0 ? line.split(',') : [line]))
        .map(function (x) { return x.trim(); }).filter(Boolean);
      var pid = '', rest = [];
      parts.forEach(function (p) { if (!pid && /^\d{1,20}$/.test(p)) pid = p; else rest.push(p); });
      // the domain: a later URL/hostname part wins over the first one (a name may contain a dot)
      var di = -1;
      rest.forEach(function (p, i) { if (isHost(p) && (di < 0 || di === 0)) di = i; });
      var domain = di >= 0 ? hostOf(rest[di]) : '';
      var name = rest.filter(function (p, i) { return i !== di; })[0] || '';
      if (!name) name = domain ? nameOf(domain) : pid;
      return { name: name.slice(0, 80), domain: domain.slice(0, 253), page_id: pid };
    }).filter(function (c) { return c.name; });
  }
  // the studio freezes window.AdPilot; on an open AP (tests, other hosts) the parser is exposed for reuse
  if (!Object.isFrozen(AP)) AP.parseCompetitorLines = parseCompetitorLines;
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
    var voice = h('textarea', { value: mem.voice || '', maxlength: 1200, placeholder: T('ip.m.voice.ph') });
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
    var claims = h('textarea', { value: (mem.approved_claims || []).map(function (c) { return c.text; }).join('\n'), placeholder: T('ip.m.claims.ph') });
    var proofBox = h('div', { cls: 'ip-field' });
    var rows = new Map();
    function proofRow(c) {
      var row = h('fieldset', { cls: 'ip-grid' }, [h('legend', { text: c.text })]);
      var inputs = {};
      [['evidence', 300], ['product', 120], ['market', 2], ['valid_until', 10]].forEach(function (item) {
        var k = item[0], label = T('ip.proof.' + k);
        inputs[k] = h('input', { type: k === 'valid_until' ? 'date' : 'text', value: c[k] || '',
          placeholder: { evidence: 'SKU-42 / 2026-03', product: 'Pro Plus', market: 'RO', valid_until: '2030-06-30' }[k],
          maxlength: item[1], 'aria-label': label + ' · ' + c.text });
        row.appendChild(field(label, inputs[k]));
      });
      return { node: row, read: function () {
        return { text: c.text, evidence: inputs.evidence.value.trim(), product: inputs.product.value.trim(),
          market: inputs.market.value.trim().toUpperCase(), valid_until: inputs.valid_until.value };
      } };
    }
    function syncProof() {
      var next = new Map();
      clear(proofBox);
      lines(claims.value).slice(0, 50).forEach(function (text, index) {
        // Preserve only identical text, including separate occurrences across markets.
        var key = JSON.stringify([text, lines(claims.value).slice(0, index).filter(function (x) { return x === text; }).length]);
        var entry = rows.get(key) || proofRow({ text: text });
        next.set(key, entry); proofBox.appendChild(entry.node);
      });
      rows = next;
    }
    (mem.approved_claims || []).forEach(function (c, i, all) {
      var n = all.slice(0, i).filter(function (x) { return x.text === c.text; }).length;
      rows.set(JSON.stringify([c.text, n]), proofRow(c));
    });
    claims.addEventListener('input', syncProof);
    syncProof();
    var discl = h('textarea', { value: (mem.disclaimers || []).map(discLine).join('\n'), placeholder: T('ip.m.disclaimers.ph') });
    var banned = h('input', { type: 'text', value: (mem.banned_words || []).join(', '), placeholder: T('ip.m.banned.ph') });
    var comps = h('textarea', { value: (mem.competitors || []).map(function (c) { return [c.name, c.domain || '', c.page_id || ''].join(' | '); }).join('\n'),
      placeholder: T('ip.m.competitors.ph') });
    // what the competitor lines were understood as, chip by chip, as the user types
    var compOut = h('div', { cls: 'ip-chips', 'aria-live': 'polite' });
    function paintComps() {
      clear(compOut);
      var list = parseCompetitorLines(comps.value);
      if (!list.length) { compOut.appendChild(h('span', { cls: 'ip-hint', text: T('ip.m.comp.none') })); return; }
      compOut.appendChild(h('span', { cls: 'ip-hint', text: T('ip.m.comp.parsed') + ':' }));
      list.forEach(function (c) {
        compOut.appendChild(chip(c.name + ' · ' + (c.domain || T('ip.m.comp.noDomain')) + (c.page_id ? ' · ' + TV('ip.m.comp.page', { id: c.page_id }) : ''),
          c.domain ? 'ok' : 'warn'));
      });
    }
    comps.addEventListener('input', paintComps);
    paintComps();
    var prods = h('textarea', { value: (mem.product_refs || []).map(function (p) { return p.name + (p.notes ? ' | ' + p.notes : ''); }).join('\n'), placeholder: T('ip.m.products.ph') });
    var style = h('textarea', { value: (mem.style_refs || []).filter(function (s) { return s.note; }).map(function (s) { return s.note; }).join('\n'), placeholder: T('ip.m.style.ph') });
    var markets = h('input', { type: 'text', value: (mem.markets || []).join(', '), placeholder: T('ip.m.markets.ph') });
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
      fieldK('ip.m.voice', voice, T('ip.m.voice.hint')),
      h('div', { cls: 'ip-k', text: T('ip.m.tone') }), h('small', { cls: 'ip-hint', text: T('ip.m.tone.hint') }), toneBox,
      h('div', { cls: 'ip-grid', style: 'margin-top:12px' }, [fieldK('ip.m.claims', claims, T('ip.proof.hint')), fieldK('ip.m.disclaimers', discl, T('ip.m.disclaimers.hint'))]),
      proofBox,
      fieldK('ip.m.banned', banned, T('ip.m.banned.hint')),
      h('div', { cls: 'ip-grid' }, [h('div', {}, [fieldK('ip.m.competitors', comps, T('ip.m.competitors.hint')), compOut]), fieldK('ip.m.products', prods, T('ip.m.products.hint'))]),
      h('div', { cls: 'ip-grid' }, [fieldK('ip.m.style', style, T('ip.m.style.hint')), fieldK('ip.m.markets', markets, T('ip.m.markets.hint'))]),
      h('div', { cls: 'ip-k', text: T('ip.m.regulated') }), h('small', { cls: 'ip-hint', text: T('ip.m.regulated.hint') }), catBox,
      h('div', { cls: 'ip-checks', style: 'margin-top:10px' }, [h('label', {}, [learning, T('ip.m.learning')])])
    ]);
    wrap.appendChild(form);

    function body() {
      syncProof();
      var oldP = Object.create(null);
      (mem.product_refs || []).forEach(function (p) { oldP[p.name] = p; });
      var tone = {};
      Object.keys(tones).forEach(function (k) { tone[k] = parseInt(tones[k].value, 10); });
      return {
        voice: voice.value.trim(), tone: tone,
        approved_claims: Array.from(rows.values(), function (row) { return row.read(); })
          .concat(lines(claims.value).slice(50).map(function (text) { return { text: text }; })),
        disclaimers: lines(discl.value).map(parseDisc),
        banned_words: csv(banned.value),
        competitors: parseCompetitorLines(comps.value),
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
    var comps = mem.competitors || [];
    var readable = comps.filter(function (c) { return c.domain; });
    wrap.appendChild(intro('ip.r.intro.title', ['ip.r.intro.body', 'ip.r.intro.how'],
      comps.length ? null : viewLink('ip.r.toMemory', '#ext-ip-memory')));
    var panel = h('div', { cls: 'ip-panel' }, [
      data.ad_library ? null : h('div', { cls: 'ip-issue medium', text: T('ip.r.noLib') }),
      comps.length ? null : h('div', { cls: 'ip-issue', text: T('ip.r.addComp') }),
      h('div', { cls: 'ip-grid' }, [fieldK('ip.r.countries', countries), fieldK('ip.r.terms', terms)]),
      h('div', { cls: 'ip-checks' }, [h('label', {}, [sites, T('ip.r.sites')])]),
      h('div', { cls: 'ip-row', style: 'margin-top:10px' }, [scan])
    ]);
    wrap.appendChild(panel);
    var sc = data.scan;
    // the honest empty state: why there is nothing to show, in the user's words
    function emptyState(texts) {
      var p = h('div', { cls: 'ip-panel' }, texts.map(function (x) { return h('div', { cls: 'ip-empty', text: x }); }));
      if (!comps.length || !readable.length) p.appendChild(h('div', { cls: 'ip-row' }, [viewLink('ip.r.toMemory', '#ext-ip-memory')]));
      if (p.firstChild) wrap.appendChild(p);
    }
    if (!sc) {
      emptyState([T(!comps.length ? 'ip.r.why.noComp' : (!readable.length && !data.ad_library ? 'ip.r.why.noDomain' : 'ip.r.empty'))]);
      return;
    }
    // the scan's own errors, translated: "<domain>: not a public site" from the site reader, the rest from the ads archive
    var reasons = (sc.errors || []).map(function (e) {
      var m = /^(.+): not a public site$/.exec(String(e || ''));
      return m ? TV('ip.r.why.site', { d: m[1] }) : TV('ip.r.why.lib', { e: String(e || '') });
    });
    reasons.forEach(function (r) { panel.appendChild(h('div', { cls: 'ip-issue', text: r })); });
    var when = sc.scanned_at ? new Date(Number(sc.scanned_at) * 1000) : null;
    panel.appendChild(h('div', { cls: 'ip-sub', style: 'margin:10px 0 0', text: TV('ip.r.last', {
      t: when && !isNaN(when) ? when.toLocaleString(AP.i18n && AP.i18n.locale ? AP.i18n.locale() : undefined) : '—', n: (sc.ads || []).length }) }));
    if (!(sc.ads || []).length) {
      if (!reasons.length) emptyState([T(!readable.length && !data.ad_library ? 'ip.r.why.noDomain' : 'ip.r.why.nothing')]);
      else emptyState([]);
      return;
    }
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
    wrap.appendChild(intro('ip.x.intro.title', ['ip.x.intro.body', 'ip.x.intro.how']));
    // until the first localisation: what will appear here, and the way to an ad when there is none yet
    var out = h('div', {}, [h('div', { cls: 'ip-panel' }, [h('div', { cls: 'ip-empty', text: T('ip.x.empty') }),
      state.lastAdset ? null : h('div', { cls: 'ip-row' }, [viewLink('ip.x.toStudio', '#studio')])])]);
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
      fieldK('ip.x.headline', head), fieldK('ip.x.primary', prim),
      h('div', { cls: 'ip-grid' }, [fieldK('ip.x.cta', cta), fieldK('ip.x.price', price), fieldK('ip.x.currency', currency)]),
      fieldK('ip.x.visual', vis),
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
    wrap.appendChild(intro('ip.k.intro.title', ['ip.k.intro.body', 'ip.k.intro.how'], viewLink('ip.k.toMemory', '#ext-ip-memory')));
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
    var out = h('div', {}, [h('div', { cls: 'ip-empty', text: T('ip.k.empty') })]);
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
      fieldK('ip.k.text', text),
      h('div', { cls: 'ip-grid' }, [fieldK('ip.k.market', market), fieldK('ip.k.lang', lang)]),
      catBox, h('div', { cls: 'ip-row', style: 'margin-top:12px' }, [check]), out
    ]));
  }

  AP.registerView({ id: 'ip-memory', label: 'ip.nav.memory', icon: 'brain', order: 60, render: renderMemory });
  AP.registerView({ id: 'ip-radar', label: 'ip.nav.radar', icon: 'radar', order: 61, render: renderRadar });
  AP.registerView({ id: 'ip-markets', label: 'ip.nav.markets', icon: 'globe', order: 62, render: renderMarkets });
  AP.registerView({ id: 'ip-compliance', label: 'ip.nav.compliance', icon: 'shield', order: 63, render: renderCompliance });
})(window.AdPilot);
