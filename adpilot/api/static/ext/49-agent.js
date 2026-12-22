// The Agent (track: agent) — the studio's global side panel (AdPilot.registerSidePanel):
// a conversation with the specialist council about the brand, the view and the object
// the person has selected. Phase 1 (this file): the panel shell with its context chips
// (view, brand, selection), the empty state and a composer that opens in phase 2
// (docs/superpowers/specs/2026-12-22-agent-panel-design.md). Only the window.AdPilot
// API; the DOM is built with textContent, never innerHTML.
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
      'ag2.empty': 'No conversation yet.', 'ag2.soon': 'The conversation opens in the next release: for now the panel shows what the Agent will see.',
      'ag2.ask': 'Your message', 'ag2.ask.h': 'Write in any language. Type / to pick a skill (market research, competitors, audience, ad copy, analysis) or @ to point at a product, a creative or a plan slot. Standard answers cost 1 credit per 5 exchanges; your plan brings a few from the house each month.',
      'ag2.ask.ph': 'Ask anything about this brand…', 'ag2.send': 'Send'
    },
    ro: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Întreabă consiliul de specialiști despre brand, campanie sau creativul selectat. Răspunde cu carduri pe care poți acționa.',
      'ag2.ctx': 'Lucrezi la', 'ag2.ctx.h': 'Ce vede Agentul: ecranul în care ești, brandul și obiectul selectat. Scoate un cip ca să îl lași în afara conversației.',
      'ag2.ctx.view': 'Ecran', 'ag2.ctx.brand': 'Brand', 'ag2.ctx.sel': 'Selectat', 'ag2.ctx.none': 'Nimic selectat', 'ag2.ctx.noBrand': 'Niciun brand încă',
      'ag2.ctx.remove': 'Lasă {what} deoparte', 'ag2.ctx.restore': 'Include contextul din nou',
      'ag2.sel.creative': 'Creativ', 'ag2.sel.slot': 'Slot din plan', 'ag2.sel.post': 'Postare', 'ag2.sel.flow': 'Automatizare',
      'ag2.empty': 'Nicio conversație încă.', 'ag2.soon': 'Conversația se deschide în versiunea următoare: deocamdată panoul arată ce va vedea Agentul.',
      'ag2.ask': 'Mesajul tău', 'ag2.ask.h': 'Scrie în orice limbă. Tastează / ca să alegi o abilitate (cercetare de piață, concurenți, audiență, text de reclamă, analiză) sau @ ca să indici un produs, un creativ sau un slot din plan. Răspunsurile Standard costă 1 credit la 5 schimburi; planul tău aduce câteva din partea casei în fiecare lună.',
      'ag2.ask.ph': 'Întreabă orice despre acest brand…', 'ag2.send': 'Trimite'
    },
    el: {
      'ag2.nav': 'Πράκτορας', 'ag2.title': 'Πράκτορας',
      'ag2.intro': 'Ρωτήστε το συμβούλιο ειδικών για τη μάρκα, την καμπάνια ή το δημιουργικό που έχετε επιλέξει. Απαντά με κάρτες στις οποίες μπορείτε να δράσετε.',
      'ag2.ctx': 'Εργάζεστε σε', 'ag2.ctx.h': 'Τι βλέπει ο Πράκτορας: την προβολή στην οποία βρίσκεστε, τη μάρκα και το αντικείμενο που επιλέξατε. Αφαιρέστε ένα τσιπ για να μείνει έξω από τη συζήτηση.',
      'ag2.ctx.view': 'Προβολή', 'ag2.ctx.brand': 'Μάρκα', 'ag2.ctx.sel': 'Επιλεγμένο', 'ag2.ctx.none': 'Τίποτα επιλεγμένο', 'ag2.ctx.noBrand': 'Καμία μάρκα ακόμη',
      'ag2.ctx.remove': 'Παράλειψη: {what}', 'ag2.ctx.restore': 'Συμπερίληψη του πλαισίου ξανά',
      'ag2.sel.creative': 'Δημιουργικό', 'ag2.sel.slot': 'Θέση πλάνου', 'ag2.sel.post': 'Ανάρτηση', 'ag2.sel.flow': 'Ροή',
      'ag2.empty': 'Καμία συζήτηση ακόμη.', 'ag2.soon': 'Η συζήτηση ανοίγει στην επόμενη έκδοση: προς το παρόν ο πίνακας δείχνει τι θα βλέπει ο Πράκτορας.',
      'ag2.ask': 'Το μήνυμά σας', 'ag2.ask.h': 'Γράψτε σε όποια γλώσσα θέλετε. Πληκτρολογήστε / για να επιλέξετε μια δεξιότητα (έρευνα αγοράς, ανταγωνιστές, κοινό, διαφημιστικό κείμενο, ανάλυση) ή @ για να δείξετε ένα προϊόν, ένα δημιουργικό ή μια θέση πλάνου. Οι απαντήσεις Standard κοστίζουν 1 μονάδα ανά 5 ανταλλαγές· το πλάνο σας προσφέρει μερικές από το σπίτι κάθε μήνα.',
      'ag2.ask.ph': 'Ρωτήστε οτιδήποτε για αυτή τη μάρκα…', 'ag2.send': 'Αποστολή'
    },
    fr: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Interrogez le conseil de spécialistes sur la marque, la campagne ou la création sélectionnée. Il répond par des cartes sur lesquelles vous pouvez agir.',
      'ag2.ctx': 'En cours', 'ag2.ctx.h': 'Ce que voit l’Agent : la vue où vous êtes, la marque et l’objet sélectionné. Retirez une puce pour la laisser hors de la conversation.',
      'ag2.ctx.view': 'Vue', 'ag2.ctx.brand': 'Marque', 'ag2.ctx.sel': 'Sélection', 'ag2.ctx.none': 'Rien de sélectionné', 'ag2.ctx.noBrand': 'Aucune marque pour l’instant',
      'ag2.ctx.remove': 'Laisser {what} de côté', 'ag2.ctx.restore': 'Réintégrer le contexte',
      'ag2.sel.creative': 'Création', 'ag2.sel.slot': 'Créneau du plan', 'ag2.sel.post': 'Publication', 'ag2.sel.flow': 'Automatisation',
      'ag2.empty': 'Aucune conversation pour l’instant.', 'ag2.soon': 'La conversation s’ouvre dans la prochaine version : pour l’instant le panneau montre ce que l’Agent verra.',
      'ag2.ask': 'Votre message', 'ag2.ask.h': 'Écrivez dans la langue de votre choix. Tapez / pour choisir une compétence (étude de marché, concurrents, audience, texte publicitaire, analyse) ou @ pour désigner un produit, une création ou un créneau du plan. Les réponses Standard coûtent 1 crédit pour 5 échanges ; votre forfait en offre quelques-uns chaque mois.',
      'ag2.ask.ph': 'Posez une question sur cette marque…', 'ag2.send': 'Envoyer'
    },
    de: {
      'ag2.nav': 'Agent', 'ag2.title': 'Agent',
      'ag2.intro': 'Fragen Sie den Expertenrat zur Marke, zur Kampagne oder zum ausgewählten Motiv. Er antwortet mit Karten, auf die Sie reagieren können.',
      'ag2.ctx': 'Gerade dran', 'ag2.ctx.h': 'Was der Agent sieht: die Ansicht, in der Sie sind, die Marke und das ausgewählte Objekt. Entfernen Sie einen Chip, um ihn aus dem Gespräch herauszuhalten.',
      'ag2.ctx.view': 'Ansicht', 'ag2.ctx.brand': 'Marke', 'ag2.ctx.sel': 'Ausgewählt', 'ag2.ctx.none': 'Nichts ausgewählt', 'ag2.ctx.noBrand': 'Noch keine Marke',
      'ag2.ctx.remove': '{what} weglassen', 'ag2.ctx.restore': 'Kontext wieder einbeziehen',
      'ag2.sel.creative': 'Motiv', 'ag2.sel.slot': 'Planplatz', 'ag2.sel.post': 'Beitrag', 'ag2.sel.flow': 'Ablauf',
      'ag2.empty': 'Noch kein Gespräch.', 'ag2.soon': 'Das Gespräch öffnet sich mit der nächsten Version: vorerst zeigt der Bereich, was der Agent sehen wird.',
      'ag2.ask': 'Ihre Nachricht', 'ag2.ask.h': 'Schreiben Sie in jeder Sprache. Tippen Sie / für eine Fähigkeit (Marktforschung, Wettbewerber, Zielgruppe, Anzeigentext, Analyse) oder @, um auf ein Produkt, ein Motiv oder einen Planplatz zu zeigen. Standard-Antworten kosten 1 Credit je 5 Austausche; Ihr Plan bringt jeden Monat einige vom Haus mit.',
      'ag2.ask.ph': 'Fragen Sie alles zu dieser Marke…', 'ag2.send': 'Senden'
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
  (function css() {
    if (document.getElementById('ag2-css')) return;
    var ln = document.createElement('link');
    ln.id = 'ag2-css'; ln.rel = 'stylesheet'; ln.href = typeof AP.cssHref === 'function' ? AP.cssHref('/static/ext/49-agent.css') : '/static/ext/49-agent.css';
    document.head.appendChild(ln);
  })();

  // ---- state ----------------------------------------------------------------------------
  var S = { host: null, api: null, ctx: { view: null, brand: null, selection: { kind: null, id: null } }, off: {}, els: {} };

  // the label of a view: the rail link's text (built by the shell with textContent)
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
  }

  function draw() {
    var host = S.host; if (!host) return;
    clear(host);
    var head = h('div', { cls: 'ag2-intro' }, [h('p', { text: T('ag2.intro') })]);
    var ctxHead = h('div', { cls: 'kh ag2-ctxhead' }, [h('span', { cls: 'mono', text: T('ag2.ctx') }), hint('ag2.ctx.h', T('ag2.ctx'))]);
    S.els.chips = h('div', { cls: 'ag2-chips', role: 'group', 'aria-label': T('ag2.ctx') });
    var thread = h('div', { cls: 'ag2-thread', 'aria-live': 'polite' }, [
      h('div', { cls: 'ag2-empty' }, [h('p', { text: T('ag2.empty') }), h('p', { cls: 'ag2-soon', text: T('ag2.soon') })])]);
    var ta = h('textarea', { cls: 'inp ag2-ta', id: 'ag2Ask', rows: '2', placeholder: T('ag2.ask.ph'), disabled: true });
    var send = h('button', { type: 'button', cls: 'btn primary ag2-send', text: T('ag2.send'), disabled: true });
    var composer = h('div', { cls: 'ag2-composer' }, [lbl('ag2.ask', ta), h('div', { cls: 'ag2-row' }, [send])]);
    host.appendChild(head); host.appendChild(ctxHead); host.appendChild(S.els.chips); host.appendChild(thread); host.appendChild(composer);
    var slot = document.getElementById('sidePanelHint');
    if (slot) { clear(slot); var q = hint('top.panel.h', T('ag2.title')); if (q) slot.appendChild(q); }
    refreshCtx();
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
