// Placements: every size of a creative, and one edit that updates them all.
// Card action "Sizes & edit" on each generated creative. It shows the linked
// placements (feed 1:1 / 4:5, story and reel 9:16, landscape, Pinterest) with the
// network's safe zone, lets the user edit the overlay text, colours and post copy,
// and applies the edit to every size at once (POST /creatives/{concept_id}/apply).
// Uses only the window.AdPilot API (ARCHITECTURE.md, "Studio extensions").
(function (AP) {
  if (!AP) return;

  var STR = {
    en: {
      'xpl.action': 'Sizes & edit', 'xpl.title': 'Every placement',
      'xpl.sub': 'One edit updates every size. Text stays inside each network\'s safe zone.',
      'xpl.kicker': 'Kicker', 'xpl.headline': 'Headline', 'xpl.subhead': 'Subhead', 'xpl.cta': 'Button',
      'xpl.headColor': 'Headline colour', 'xpl.ctaColor': 'Button colour', 'xpl.primary': 'Post text',
      'xpl.hashtags': 'Hashtags', 'xpl.apply': 'Apply to all sizes', 'xpl.applying': 'Updating every size…',
      'xpl.applied': 'All sizes updated', 'xpl.nochange': 'Nothing changed yet', 'xpl.close': 'Close',
      'xpl.download': 'Download', 'xpl.usePrimary': 'Use for publishing', 'xpl.isPrimary': 'Used for publishing',
      'xpl.safe': 'Show safe zone', 'xpl.none': 'This creative was made before linked sizes. Generate it again to edit every size.',
      'xpl.blocked': 'Saved, but the compliance check blocks it:', 'xpl.review': 'To review:',
      'xpl.stale': 'This creative changed in another window. Close and reopen it to edit the latest version.',
      'xpl.truncated': 'Some text was shortened to fit. Try fewer words.', 'xpl.loading': 'Loading…'
    },
    ro: {
      'xpl.action': 'Formate și editare', 'xpl.title': 'Toate formatele',
      'xpl.sub': 'O singură modificare actualizează toate formatele. Textul rămâne în zona sigură a fiecărei rețele.',
      'xpl.kicker': 'Supratitlu', 'xpl.headline': 'Titlu', 'xpl.subhead': 'Subtitlu', 'xpl.cta': 'Buton',
      'xpl.headColor': 'Culoare titlu', 'xpl.ctaColor': 'Culoare buton', 'xpl.primary': 'Textul postării',
      'xpl.hashtags': 'Hashtaguri', 'xpl.apply': 'Aplică la toate formatele', 'xpl.applying': 'Se actualizează toate formatele…',
      'xpl.applied': 'Toate formatele au fost actualizate', 'xpl.nochange': 'Nu ai modificat nimic', 'xpl.close': 'Închide',
      'xpl.download': 'Descarcă', 'xpl.usePrimary': 'Folosește la publicare', 'xpl.isPrimary': 'Folosit la publicare',
      'xpl.safe': 'Arată zona sigură', 'xpl.none': 'Acest material a fost creat înainte de formatele legate. Generează-l din nou pentru a edita toate formatele.',
      'xpl.blocked': 'Salvat, dar verificarea de conformitate îl blochează:', 'xpl.review': 'De verificat:',
      'xpl.stale': 'Materialul a fost modificat în altă fereastră. Închide și redeschide pentru ultima versiune.',
      'xpl.truncated': 'Unele texte au fost scurtate ca să încapă. Încearcă mai puține cuvinte.', 'xpl.loading': 'Se încarcă…'
    },
    el: {
      'xpl.action': 'Μεγέθη και επεξεργασία', 'xpl.title': 'Όλες οι θέσεις',
      'xpl.sub': 'Μία αλλαγή ενημερώνει όλα τα μεγέθη. Το κείμενο μένει μέσα στη ζώνη ασφαλείας κάθε δικτύου.',
      'xpl.kicker': 'Επικεφαλίδα πάνω', 'xpl.headline': 'Τίτλος', 'xpl.subhead': 'Υπότιτλος', 'xpl.cta': 'Κουμπί',
      'xpl.headColor': 'Χρώμα τίτλου', 'xpl.ctaColor': 'Χρώμα κουμπιού', 'xpl.primary': 'Κείμενο ανάρτησης',
      'xpl.hashtags': 'Hashtags', 'xpl.apply': 'Εφαρμογή σε όλα τα μεγέθη', 'xpl.applying': 'Ενημέρωση όλων των μεγεθών…',
      'xpl.applied': 'Όλα τα μεγέθη ενημερώθηκαν', 'xpl.nochange': 'Δεν άλλαξε τίποτα ακόμα', 'xpl.close': 'Κλείσιμο',
      'xpl.download': 'Λήψη', 'xpl.usePrimary': 'Χρήση για δημοσίευση', 'xpl.isPrimary': 'Χρησιμοποιείται για δημοσίευση',
      'xpl.safe': 'Εμφάνιση ζώνης ασφαλείας', 'xpl.none': 'Αυτό το δημιουργικό φτιάχτηκε πριν από τα συνδεδεμένα μεγέθη. Δημιουργήστε το ξανά για να τα επεξεργαστείτε όλα.',
      'xpl.blocked': 'Αποθηκεύτηκε, αλλά ο έλεγχος συμμόρφωσης το μπλοκάρει:', 'xpl.review': 'Για έλεγχο:',
      'xpl.stale': 'Το δημιουργικό άλλαξε σε άλλο παράθυρο. Κλείστε και ανοίξτε το ξανά για την τελευταία έκδοση.',
      'xpl.truncated': 'Κάποιο κείμενο συντομεύτηκε για να χωρέσει. Δοκιμάστε λιγότερες λέξεις.', 'xpl.loading': 'Φόρτωση…'
    },
    fr: {
      'xpl.action': 'Formats et édition', 'xpl.title': 'Tous les emplacements',
      'xpl.sub': 'Une seule modification met à jour tous les formats. Le texte reste dans la zone sûre de chaque réseau.',
      'xpl.kicker': 'Surtitre', 'xpl.headline': 'Titre', 'xpl.subhead': 'Sous-titre', 'xpl.cta': 'Bouton',
      'xpl.headColor': 'Couleur du titre', 'xpl.ctaColor': 'Couleur du bouton', 'xpl.primary': 'Texte de la publication',
      'xpl.hashtags': 'Hashtags', 'xpl.apply': 'Appliquer à tous les formats', 'xpl.applying': 'Mise à jour de tous les formats…',
      'xpl.applied': 'Tous les formats sont à jour', 'xpl.nochange': 'Rien n\'a encore changé', 'xpl.close': 'Fermer',
      'xpl.download': 'Télécharger', 'xpl.usePrimary': 'Utiliser pour publier', 'xpl.isPrimary': 'Utilisé pour publier',
      'xpl.safe': 'Afficher la zone sûre', 'xpl.none': 'Ce visuel a été créé avant les formats liés. Générez-le à nouveau pour modifier tous les formats.',
      'xpl.blocked': 'Enregistré, mais le contrôle de conformité le bloque :', 'xpl.review': 'À vérifier :',
      'xpl.stale': 'Ce visuel a changé dans une autre fenêtre. Fermez-le et rouvrez-le pour obtenir la dernière version.',
      'xpl.truncated': 'Une partie du texte a été raccourcie. Essayez avec moins de mots.', 'xpl.loading': 'Chargement…'
    },
    de: {
      'xpl.action': 'Formate & bearbeiten', 'xpl.title': 'Alle Platzierungen',
      'xpl.sub': 'Eine Änderung aktualisiert alle Formate. Der Text bleibt im sicheren Bereich jedes Netzwerks.',
      'xpl.kicker': 'Dachzeile', 'xpl.headline': 'Überschrift', 'xpl.subhead': 'Unterzeile', 'xpl.cta': 'Button',
      'xpl.headColor': 'Farbe der Überschrift', 'xpl.ctaColor': 'Button-Farbe', 'xpl.primary': 'Beitragstext',
      'xpl.hashtags': 'Hashtags', 'xpl.apply': 'Auf alle Formate anwenden', 'xpl.applying': 'Alle Formate werden aktualisiert…',
      'xpl.applied': 'Alle Formate aktualisiert', 'xpl.nochange': 'Noch nichts geändert', 'xpl.close': 'Schließen',
      'xpl.download': 'Herunterladen', 'xpl.usePrimary': 'Zum Veröffentlichen verwenden', 'xpl.isPrimary': 'Wird veröffentlicht',
      'xpl.safe': 'Sicheren Bereich zeigen', 'xpl.none': 'Dieses Motiv entstand vor den verknüpften Formaten. Erzeugen Sie es neu, um alle Formate zu bearbeiten.',
      'xpl.blocked': 'Gespeichert, aber die Compliance-Prüfung blockiert es:', 'xpl.review': 'Zu prüfen:',
      'xpl.stale': 'Dieses Motiv wurde in einem anderen Fenster geändert. Schließen und öffnen Sie es neu für die aktuelle Version.',
      'xpl.truncated': 'Ein Teil des Textes wurde gekürzt. Versuchen Sie es mit weniger Wörtern.', 'xpl.loading': 'Wird geladen…'
    }
  };
  Object.keys(STR).forEach(function (l) { AP.i18n.add(l, STR[l]); });

  var CSS = [
    '.xpl-modal{position:fixed;inset:0;background:var(--scrim);display:flex;align-items:flex-start;justify-content:center;z-index:55;padding:16px;overflow:auto}',
    '.xpl-sheet{background:var(--pop);border:1px solid var(--line);border-radius:var(--r-card);width:980px;max-width:100%;padding:20px;box-shadow:var(--shadow-float);color:var(--ink)}',
    '.xpl-head{display:flex;align-items:flex-start;gap:12px;margin-bottom:12px}',
    '.xpl-head h2{font-family:var(--fd);font-size:19px;letter-spacing:-.02em;margin:0}',
    '.xpl-head p{font-size:13px;color:var(--muted);margin:3px 0 0}',
    '.xpl-x{margin-left:auto;flex:none;min-width:44px;min-height:44px;border:1px solid var(--line);border-radius:10px;background:var(--field);cursor:pointer;font-size:20px;line-height:1;color:var(--ink)}',
    '.xpl-tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}',
    '.xpl-tab{border:1px solid var(--line);border-radius:999px;padding:8px 12px;min-height:36px;font-size:12.5px;background:var(--field);cursor:pointer;color:var(--muted);font-family:inherit}',
    '.xpl-tab b{font-family:var(--fm);font-size:10.5px;font-weight:700;margin-left:6px;letter-spacing:.03em}',
    '.xpl-tab.on{background:var(--accent-soft);border-color:var(--accent);color:var(--accent2);font-weight:600}',
    '.xpl-grid{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;align-items:start}',
    '.xpl-stage{background-color:var(--work);background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);background-size:44px 44px;border:1px solid var(--line);border-radius:12px;padding:16px;display:flex;flex-direction:column;align-items:center;gap:10px}',
    '.xpl-frame{position:relative;width:100%;max-width:440px;max-height:62vh;background:var(--work2);border:1px solid var(--work-line);border-radius:8px;overflow:hidden;box-shadow:var(--shadow-btn)}',
    '.xpl-frame img{display:block;width:100%;height:100%;object-fit:contain}',
    '.xpl-zone{position:absolute;background:repeating-linear-gradient(45deg,rgba(239,68,68,.22) 0 6px,rgba(239,68,68,.08) 6px 12px);pointer-events:none}',
    '.xpl-meta{font-family:var(--fm);font-size:11px;color:var(--muted);letter-spacing:.03em;text-transform:uppercase}',
    '.xpl-row{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;align-items:center}',
    '.xpl-btn{border:1px solid var(--line);background:var(--field);border-radius:999px;padding:9px 13px;min-height:40px;font-size:13px;font-weight:600;font-family:inherit;color:var(--ink);cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:6px}',
    '.xpl-btn.pri{background:var(--accent);border-color:var(--accent);color:#fff}',
    '.xpl-btn[disabled]{opacity:.6;cursor:default}',
    '.xpl-chk{font-size:12.5px;color:var(--muted);display:inline-flex;align-items:center;gap:6px;min-height:40px}',
    '.xpl-form{display:flex;flex-direction:column;gap:11px}',
    '.xpl-f label{display:flex;justify-content:space-between;font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);font-weight:700;margin-bottom:5px}',
    '.xpl-f input[type=text],.xpl-f textarea{width:100%;box-sizing:border-box;border:1px solid var(--line);border-radius:9px;padding:9px 11px;font-size:14px;font-family:inherit;color:var(--ink);background:var(--field)}',
    '.xpl-f textarea{min-height:92px;resize:vertical}',
    '.xpl-f input:focus,.xpl-f textarea:focus{outline:2px solid var(--accent);outline-offset:1px}',
    '.xpl-colors{display:grid;grid-template-columns:1fr 1fr;gap:10px}',
    '.xpl-f input[type=color]{width:100%;height:40px;border:1px solid var(--line);border-radius:9px;background:var(--field);padding:3px}',
    '.xpl-note{font-size:12.5px;line-height:1.45;border-radius:9px;padding:9px 11px;background:var(--wash);color:var(--ink)}',
    '.xpl-note.bad{background:var(--bad-soft);color:var(--bad)}',
    '.xpl-note.warn{background:var(--warn-soft);color:var(--warn-ink)}',
    '@media (max-width:760px){.xpl-grid{grid-template-columns:1fr}.xpl-sheet{padding:14px}.xpl-frame{max-height:56vh}}'
  ].join('\n');

  function injectCss() {
    if (document.getElementById('xpl-css')) return;
    var st = document.createElement('style');
    st.id = 'xpl-css';
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  var catalogue = null;
  function loadCatalogue() {
    if (catalogue) return Promise.resolve(catalogue);
    return AP.api('/render/placements', { quiet: true }).then(function (r) {
      catalogue = {};
      (r.placements || []).forEach(function (p) { catalogue[p.key] = p; });
      return catalogue;
    }).catch(function () { catalogue = {}; return catalogue; });
  }

  function layerOf(doc, role) {
    return ((doc && doc.layers) || []).filter(function (l) { return l.role === role; })[0] || null;
  }

  function hex6(c, dflt) {
    var s = String(c || '');
    if (/^#[0-9a-fA-F]{6}$/.test(s)) return s.toLowerCase();
    if (/^#[0-9a-fA-F]{8}$/.test(s)) return s.slice(0, 7).toLowerCase();
    if (/^#[0-9a-fA-F]{3}$/.test(s)) return ('#' + s[1] + s[1] + s[2] + s[2] + s[3] + s[3]).toLowerCase();
    return dflt;
  }

  function splitTags(s) {
    return String(s || '').split(/[\s,]+/).map(function (t) { return t.trim(); })
      .filter(Boolean).slice(0, 30).map(function (t) { return t.charAt(0) === '#' ? t : '#' + t; });
  }

  function field(label, value, opts) {
    opts = opts || {};
    var wrap = el('div', 'xpl-f');
    var lab = el('label');
    var id = 'xpl-' + Math.random().toString(36).slice(2, 9);
    var name = el('span', null, AP.t(label));
    var count = el('span');
    lab.appendChild(name);
    lab.appendChild(count);
    lab.htmlFor = id;
    var input = opts.multi ? el('textarea') : el('input');
    if (!opts.multi) input.type = opts.type || 'text';
    input.id = id;
    input.value = value == null ? '' : String(value);
    if (opts.max) input.maxLength = opts.max;
    function upd() { if (opts.max && input.type !== 'color') count.textContent = input.value.length + '/' + opts.max; }
    input.addEventListener('input', upd);
    upd();
    wrap.appendChild(lab);
    wrap.appendChild(input);
    return { wrap: wrap, input: input };
  }

  function close(modal, onKey) {
    document.removeEventListener('keydown', onKey);
    if (modal && modal.parentNode) modal.parentNode.removeChild(modal);
  }

  function open(variant, ctx) {
    var copy = (variant && variant.ad_copy) || {};
    var x = copy.extra || (copy.extra = {});
    injectCss();

    var modal = el('div', 'xpl-modal');
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    var sheet = el('div', 'xpl-sheet');
    modal.appendChild(sheet);
    var head = el('div', 'xpl-head');
    var ht = el('div');
    var h2 = el('h2', null, AP.t('xpl.title'));
    h2.id = 'xpl-title';
    modal.setAttribute('aria-labelledby', 'xpl-title');
    ht.appendChild(h2);
    ht.appendChild(el('p', null, AP.t('xpl.sub')));
    head.appendChild(ht);
    var xbtn = el('button', 'xpl-x', '×');
    xbtn.type = 'button';
    xbtn.setAttribute('aria-label', AP.t('xpl.close'));
    head.appendChild(xbtn);
    sheet.appendChild(head);
    var body = el('div', null, AP.t('xpl.loading'));
    sheet.appendChild(body);

    function onKey(e) { if (e.key === 'Escape') close(modal, onKey); }
    xbtn.addEventListener('click', function () { close(modal, onKey); });
    modal.addEventListener('click', function (e) { if (e.target === modal) close(modal, onKey); });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(modal);
    xbtn.focus();

    var creatives = Array.isArray(x.creatives) ? x.creatives.slice() : [];
    var cid = x.concept_id;
    if (!cid || !creatives.length || !/^[A-Za-z0-9_-]{1,64}$/.test(String(cid))) {
      body.textContent = '';
      body.appendChild(el('div', 'xpl-note', AP.t('xpl.none')));
      return;
    }

    Promise.all([
      loadCatalogue(),
      AP.api('/creatives/concepts/' + encodeURIComponent(cid), { quiet: true }),
      AP.api('/creatives/' + encodeURIComponent(creatives[0].creative_doc_id), { quiet: true })
    ]).then(function (res) {
      build(res[0], res[1], res[2]);
    }).catch(function (e) {
      body.textContent = '';
      body.appendChild(el('div', 'xpl-note bad', (e && e.message) || 'Error'));
    });

    function build(cat, concept, firstDoc) {
      var versions = {};
      (concept.docs || []).forEach(function (d) { versions[d.id] = d.version; });
      var ccopy = concept.copy || {};
      var start = {
        kicker: (layerOf(firstDoc, 'kicker') || {}).text || '',
        headline: (layerOf(firstDoc, 'headline') || {}).text || '',
        subhead: (layerOf(firstDoc, 'subhead') || {}).text || '',
        cta: (layerOf(firstDoc, 'cta') || {}).text || ccopy.cta || copy.cta || '',
        headColor: hex6((layerOf(firstDoc, 'headline') || {}).color, '#ffffff'),
        ctaColor: hex6((layerOf(firstDoc, 'cta') || {}).background, '#0e7d9c'),
        primary: ccopy.primary_text != null ? ccopy.primary_text : (copy.primary_text || ''),
        hashtags: (ccopy.hashtags || x.hashtags || []).join(' ')
      };
      var hasLayer = {
        kicker: !!layerOf(firstDoc, 'kicker'), subhead: !!layerOf(firstDoc, 'subhead'),
        cta: !!layerOf(firstDoc, 'cta'), headline: !!layerOf(firstDoc, 'headline')
      };
      var active = 0;
      var primaryDoc = x.creative_doc_id || creatives[0].creative_doc_id;
      var showSafe = true;

      body.textContent = '';
      var tabs = el('div', 'xpl-tabs');
      tabs.setAttribute('role', 'tablist');
      body.appendChild(tabs);
      var grid = el('div', 'xpl-grid');
      body.appendChild(grid);
      var stage = el('div', 'xpl-stage');
      grid.appendChild(stage);
      var form = el('div', 'xpl-form');
      grid.appendChild(form);

      var frame = el('div', 'xpl-frame');
      var img = el('img');
      img.alt = '';
      frame.appendChild(img);
      var meta = el('div', 'xpl-meta');
      var row = el('div', 'xpl-row');
      var dl = el('a', 'xpl-btn', AP.t('xpl.download'));
      var usep = el('button', 'xpl-btn');
      usep.type = 'button';
      var chk = el('label', 'xpl-chk');
      var cb = el('input');
      cb.type = 'checkbox';
      cb.checked = true;
      chk.appendChild(cb);
      chk.appendChild(el('span', null, AP.t('xpl.safe')));
      row.appendChild(dl);
      row.appendChild(usep);
      row.appendChild(chk);
      stage.appendChild(frame);
      stage.appendChild(meta);
      stage.appendChild(row);

      function renderTabs() {
        tabs.textContent = '';
        creatives.forEach(function (c, i) {
          var p = cat[c.placement] || {};
          var b = el('button', 'xpl-tab' + (i === active ? ' on' : ''), p.label || c.placement);
          b.type = 'button';
          b.setAttribute('role', 'tab');
          b.setAttribute('aria-selected', i === active ? 'true' : 'false');
          b.appendChild(el('b', null, c.ratio || p.ratio || ''));
          b.addEventListener('click', function () { active = i; renderTabs(); renderStage(); });
          tabs.appendChild(b);
        });
      }

      function renderStage() {
        var c = creatives[active];
        var p = cat[c.placement] || {};
        var w = c.width || p.width || 1080, h = c.height || p.height || 1080;
        frame.style.aspectRatio = w + ' / ' + h;
        frame.style.width = h > w ? 'min(100%, calc(62vh * ' + (w / h).toFixed(4) + '))' : '100%';
        img.src = AP.safeUrl(c.image_url, 'img');
        meta.textContent = (p.label || c.placement) + ' · ' + w + '×' + h;
        [].slice.call(frame.querySelectorAll('.xpl-zone')).forEach(function (z) { z.parentNode.removeChild(z); });
        var sz = p.safe_zone || {};
        if (showSafe) {
          [['top', 0, 0, 100, sz.top], ['bottom', 0, null, 100, sz.bottom],
           ['left', 0, 0, sz.left, 100], ['right', null, 0, sz.right, 100]].forEach(function (z) {
            var v = z[0] === 'top' || z[0] === 'bottom' ? z[4] : z[3];
            if (!v || v <= 0) return;
            var d = el('div', 'xpl-zone');
            if (z[0] === 'top') { d.style.left = '0'; d.style.right = '0'; d.style.top = '0'; d.style.height = (v * 100) + '%'; }
            if (z[0] === 'bottom') { d.style.left = '0'; d.style.right = '0'; d.style.bottom = '0'; d.style.height = (v * 100) + '%'; }
            if (z[0] === 'left') { d.style.top = '0'; d.style.bottom = '0'; d.style.left = '0'; d.style.width = (v * 100) + '%'; }
            if (z[0] === 'right') { d.style.top = '0'; d.style.bottom = '0'; d.style.right = '0'; d.style.width = (v * 100) + '%'; }
            frame.appendChild(d);
          });
        }
        var url = AP.safeUrl(c.image_url, 'img');
        if (url) { dl.href = url; dl.setAttribute('download', (c.placement || 'creative') + '-' + w + 'x' + h + '.png'); }
        var isPrimary = c.creative_doc_id === primaryDoc;
        usep.textContent = AP.t(isPrimary ? 'xpl.isPrimary' : 'xpl.usePrimary');
        usep.disabled = isPrimary;
      }

      cb.addEventListener('change', function () { showSafe = cb.checked; renderStage(); });
      usep.addEventListener('click', function () {
        var c = creatives[active];
        primaryDoc = c.creative_doc_id;
        setPrimary(c);
        renderStage();
      });

      var f = {};
      if (hasLayer.kicker) f.kicker = field('xpl.kicker', start.kicker, { max: 120 });
      f.headline = field('xpl.headline', start.headline, { max: 300 });
      if (hasLayer.subhead) f.subhead = field('xpl.subhead', start.subhead, { max: 400 });
      if (hasLayer.cta) f.cta = field('xpl.cta', start.cta, { max: 80 });
      Object.keys(f).forEach(function (k) { form.appendChild(f[k].wrap); });
      var colors = el('div', 'xpl-colors');
      f.headColor = field('xpl.headColor', start.headColor, { type: 'color' });
      colors.appendChild(f.headColor.wrap);
      if (hasLayer.cta) {
        f.ctaColor = field('xpl.ctaColor', start.ctaColor, { type: 'color' });
        colors.appendChild(f.ctaColor.wrap);
      }
      form.appendChild(colors);
      if (concept.brand) {
        var proof = el('div', 'ap-proofs');
        form.appendChild(proof);
        var tokenPath = '/brands/' + encodeURIComponent(concept.brand) + '/design-tokens';
        AP.api('/intelligence/capabilities', { quiet: true }).then(function (caps) {
          if (!caps.tools.includes('design') || caps.role === 'viewer') return;
          var btn = el('button', 'xpl-btn ap-proof', AP.t('ws.design') + ' · ' + AP.t('ws.preview'));
          btn.type = 'button';
          proof.before(btn);
          btn.onclick = async function () {
            btn.disabled = true;
            try {
              var active = await AP.api(tokenPath);
              var sample = { headline: f.headline.input.value, cta: f.cta ? f.cta.input.value : 'Learn more', tokens: active.tokens };
              var data = await AP.api(tokenPath + '/preview', { method: 'POST', body: sample });
              proof.textContent = 'v' + active.version + ' · Aa ' + data.contrast + ' · ' + (data.issues.join(', ') || '✓');
              data.previews.forEach(function (item) {
                var img = el('img');
                img.alt = item.placement + ' · ' + sample.headline;
                img.src = AP.safeUrl(item.url, 'img');
                proof.appendChild(img);
              });
            } catch (e) { proof.textContent = e.message; }
            finally { btn.disabled = false; }
          };
        }).catch(function () {});
      }
      f.primary = field('xpl.primary', start.primary, { multi: true, max: 3000 });
      form.appendChild(f.primary.wrap);
      f.hashtags = field('xpl.hashtags', start.hashtags, { max: 600 });
      form.appendChild(f.hashtags.wrap);
      var notes = el('div', 'xpl-form');
      form.appendChild(notes);
      var applyBtn = el('button', 'xpl-btn pri', AP.t('xpl.apply'));
      applyBtn.type = 'button';
      form.appendChild(applyBtn);

      function val(k) { return f[k] ? f[k].input.value : start[k]; }

      function payload() {
        var layers = {}, cp = {};
        function lay(role, key, value) {
          (layers[role] = layers[role] || {})[key] = value;
        }
        ['kicker', 'headline', 'subhead', 'cta'].forEach(function (k) {
          if (f[k] && val(k) !== start[k]) lay(k, 'text', val(k));
        });
        if (val('headColor') !== start.headColor) lay('headline', 'color', val('headColor'));
        if (f.ctaColor && val('ctaColor') !== start.ctaColor) lay('cta', 'background', val('ctaColor'));
        if (val('primary') !== start.primary) cp.primary_text = val('primary');
        var tags = splitTags(val('hashtags'));
        if (tags.join(' ') !== splitTags(start.hashtags).join(' ')) cp.hashtags = tags;
        var out = { layers: layers, expected_versions: versions, render: true };
        if (Object.keys(cp).length) out.copy = cp;
        return Object.keys(layers).length || out.copy ? out : null;
      }

      function setPrimary(c) {
        x.creative_doc_id = c.creative_doc_id;
        x.placement = c.placement;
        x.image_id = c.image_id;
        x.image_url = c.image_url;
        x.image = c.image_url;
        var card = ctx && ctx.card;
        var cimg = card && card.querySelector('.imgwrap img');
        var u = AP.safeUrl(c.image_url, 'img');
        if (cimg && u) cimg.src = u;
        if (window.__imgs && ctx && window.__imgs[ctx.index] && u) window.__imgs[ctx.index].img = u;
      }

      function note(cls, text, list) {
        var n = el('div', 'xpl-note' + (cls ? ' ' + cls : ''), text);
        (list || []).forEach(function (s) { n.appendChild(el('div', null, '• ' + s)); });
        notes.appendChild(n);
      }

      applyBtn.addEventListener('click', function () {
        var req = payload();
        notes.textContent = '';
        if (!req) { AP.toast(AP.t('xpl.nochange')); return; }
        applyBtn.disabled = true;
        applyBtn.textContent = AP.t('xpl.applying');
        AP.api('/creatives/' + encodeURIComponent(cid) + '/apply', { method: 'POST', body: req, quiet: true })
          .then(function (out) {
            var byId = {};
            (out.docs || []).forEach(function (d) { byId[d.id] = d; versions[d.id] = d.version; });
            var truncated = false;
            creatives.forEach(function (c) {
              var d = byId[c.creative_doc_id];
              if (!d) return;
              c.version = d.version;
              if (d.url) { c.image_url = d.url; c.image_id = d.image_id; }
              c.warnings = d.warnings || [];
              if (c.warnings.some(function (w) { return w.code === 'text_truncated'; })) truncated = true;
              if (c.creative_doc_id === primaryDoc) setPrimary(c);
            });
            x.creatives = creatives;
            ['kicker', 'headline', 'subhead', 'cta', 'headColor', 'ctaColor', 'primary', 'hashtags'].forEach(function (k) {
              if (f[k]) start[k] = f[k].input.value;
            });
            var oc = out.copy || {};
            if (oc.primary_text != null) copy.primary_text = oc.primary_text;
            if (oc.cta) copy.cta = oc.cta;
            if (oc.hashtags) x.hashtags = oc.hashtags;
            if (out.overlay) x.overlay_lines = out.overlay;
            var card = ctx && ctx.card;
            if (card) {
              var pt = card.querySelector('.pt');
              if (pt && oc.primary_text != null) pt.textContent = oc.primary_text;
              var tg = card.querySelector('.tags');
              if (tg && oc.hashtags) tg.textContent = oc.hashtags.join(' ');
            }
            var qa = out.qa || {};
            if (qa.verdict === 'block') note('bad', AP.t('xpl.blocked'), qa.blocks || []);
            else if ((qa.issues || []).length) note('warn', AP.t('xpl.review'), qa.issues);
            if (truncated) note('warn', AP.t('xpl.truncated'));
            renderStage();
            AP.toast(AP.t('xpl.applied'));
          })
          .catch(function (e) {
            if (e && e.status === 409) note('bad', AP.t('xpl.stale'));
            else note('bad', (e && e.message) || 'Error');
          })
          .then(function () {
            applyBtn.disabled = false;
            applyBtn.textContent = AP.t('xpl.apply');
          });
      });

      active = Math.max(0, creatives.map(function (c) { return c.creative_doc_id; }).indexOf(primaryDoc));
      renderTabs();
      renderStage();
    }
  }

  AP.registerCardAction({ id: 'placements', label: 'xpl.action', order: 20, onClick: open });
})(window.AdPilot);
