// Site intelligence + Product Lock + image router status (track: engine-intel).
// Uses only the window.AdPilot API (see ARCHITECTURE.md). DOM is built with
// textContent; the few innerHTML writes go through AP.esc().
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.on) return;

  AP.i18n.add('en', {
    'intel.view': 'Site intel', 'intel.noBrand': 'Select a brand in Studio first.',
    'intel.read': 'Read site', 'intel.reread': 'Read again', 'intel.reading': 'Reading the site…',
    'intel.none': 'Not read yet. "Read site" pulls real products, prices, offers and reviews from the website.',
    'intel.platform': 'Platform', 'intel.currency': 'Currency', 'intel.products': 'Products',
    'intel.offers': 'Offers', 'intel.guarantees': 'Guarantees', 'intel.usps': 'Selling points',
    'intel.rating': 'Rating', 'intel.trust': 'Trust signals', 'intel.rendered': 'Rendered (JS site)',
    'intel.curHint': 'The site prices in', 'intel.homeAction': 'The homepage is where customers act (single-page site)',
    'intel.saved': 'Saved', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Keeps the real product pixels; only the scene is generated.',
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
    'intel.view': 'Date site', 'intel.noBrand': 'Alege mai întâi un brand în Studio.',
    'intel.read': 'Citește site-ul', 'intel.reread': 'Citește din nou', 'intel.reading': 'Citim site-ul…',
    'intel.none': 'Încă necitit. „Citește site-ul” preia produsele, prețurile, ofertele și recenziile reale.',
    'intel.platform': 'Platformă', 'intel.currency': 'Monedă', 'intel.products': 'Produse',
    'intel.offers': 'Oferte', 'intel.guarantees': 'Garanții', 'intel.usps': 'Argumente',
    'intel.rating': 'Rating', 'intel.trust': 'Semne de încredere', 'intel.rendered': 'Randat (site JS)',
    'intel.curHint': 'Site-ul afișează prețuri în', 'intel.homeAction': 'Pagina principală este locul unde clienții acționează (site cu o pagină)',
    'intel.saved': 'Salvat', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Păstrează pixelii reali ai produsului; doar decorul este generat.',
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
    'intel.view': 'Στοιχεία ιστότοπου', 'intel.noBrand': 'Επιλέξτε πρώτα μια μάρκα στο Studio.',
    'intel.read': 'Ανάγνωση ιστότοπου', 'intel.reread': 'Νέα ανάγνωση', 'intel.reading': 'Διαβάζουμε τον ιστότοπο…',
    'intel.none': 'Δεν έχει διαβαστεί. Η «Ανάγνωση ιστότοπου» φέρνει πραγματικά προϊόντα, τιμές, προσφορές και κριτικές.',
    'intel.platform': 'Πλατφόρμα', 'intel.currency': 'Νόμισμα', 'intel.products': 'Προϊόντα',
    'intel.offers': 'Προσφορές', 'intel.guarantees': 'Εγγυήσεις', 'intel.usps': 'Πλεονεκτήματα',
    'intel.rating': 'Βαθμολογία', 'intel.trust': 'Σήματα εμπιστοσύνης', 'intel.rendered': 'Αποδόθηκε (ιστότοπος JS)',
    'intel.curHint': 'Ο ιστότοπος τιμολογεί σε', 'intel.homeAction': 'Η αρχική σελίδα είναι εκεί όπου δρουν οι πελάτες (ιστότοπος μίας σελίδας)',
    'intel.saved': 'Αποθηκεύτηκε', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Κρατά τα πραγματικά pixel του προϊόντος· μόνο το σκηνικό δημιουργείται.',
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
    'intel.view': 'Infos du site', 'intel.noBrand': 'Choisissez d’abord une marque dans le Studio.',
    'intel.read': 'Lire le site', 'intel.reread': 'Relire', 'intel.reading': 'Lecture du site…',
    'intel.none': 'Pas encore lu. « Lire le site » récupère les vrais produits, prix, offres et avis.',
    'intel.platform': 'Plateforme', 'intel.currency': 'Devise', 'intel.products': 'Produits',
    'intel.offers': 'Offres', 'intel.guarantees': 'Garanties', 'intel.usps': 'Arguments',
    'intel.rating': 'Note', 'intel.trust': 'Signes de confiance', 'intel.rendered': 'Rendu (site JS)',
    'intel.curHint': 'Le site affiche ses prix en', 'intel.homeAction': 'La page d’accueil est l’endroit où les clients agissent (site d’une page)',
    'intel.saved': 'Enregistré', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Garde les vrais pixels du produit ; seul le décor est généré.',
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
    'intel.view': 'Website-Daten', 'intel.noBrand': 'Wählen Sie zuerst eine Marke im Studio.',
    'intel.read': 'Website lesen', 'intel.reread': 'Erneut lesen', 'intel.reading': 'Website wird gelesen…',
    'intel.none': 'Noch nicht gelesen. „Website lesen“ holt echte Produkte, Preise, Angebote und Bewertungen.',
    'intel.platform': 'Plattform', 'intel.currency': 'Währung', 'intel.products': 'Produkte',
    'intel.offers': 'Angebote', 'intel.guarantees': 'Garantien', 'intel.usps': 'Verkaufsargumente',
    'intel.rating': 'Bewertung', 'intel.trust': 'Vertrauenssignale', 'intel.rendered': 'Gerendert (JS-Seite)',
    'intel.curHint': 'Die Website zeigt Preise in', 'intel.homeAction': 'Die Startseite ist der Ort, an dem Kunden handeln (One-Pager)',
    'intel.saved': 'Gespeichert', 'intel.lock': 'Product Lock',
    'intel.lockSub': 'Behält die echten Produktpixel; nur die Szene wird generiert.',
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
  }

  function lockForm(host) {
    var card = el('div', 'ix-card');
    card.appendChild(el('h3', '', AP.t('intel.lock')));
    card.appendChild(el('p', 'ix-sub', AP.t('intel.lockSub')));
    var form = el('div', 'ix-form');
    function field(label, input) {
      var w = el('label', 'fld');
      w.appendChild(el('div', 'ix-k', AP.t(label)));
      w.appendChild(input);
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
    [['intel.mode', res.mode], ['intel.credits', String(res.credits_units || 0)],
     ['', (res.provider || '')], ['', (res.flags || []).join(', ')]].forEach(function (r) {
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
