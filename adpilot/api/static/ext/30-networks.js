// Social networks: a Settings panel that lists every network AdPilot can publish to
// (GET /networks: LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business
// Profile, Reddit, Snapchat), with Connect / Disconnect and a picker for the page, board, channel or
// location each connection posts to. Connecting runs the generic OAuth routes
// (/connect/{network}/start). The return from the network (?connect=&status=) shows
// a toast. A partner-gated network the platform is not yet approved for
// (availability = approval_required) shows that note instead of a Connect button.
// DOM is built with textContent only; no inline handlers.
(function (AP) {
  if (!AP || !AP.i18n) return;
  AP.i18n.add('en', {
    'net.approval': 'Needs partner approval from the network',
    'net.approval.snapchat': 'Needs Snap partner approval',
    'net.approval.reddit': 'Needs Reddit API approval',
    'net.title': 'Social networks',
    'net.intro': 'Connect the accounts AdPilot publishes to. Each network asks you to sign in on its own site; AdPilot never sees your password.',
    'net.connect': 'Connect', 'net.reconnect': 'Reconnect', 'net.disconnect': 'Disconnect',
    'net.choose': 'Change', 'net.save': 'Use this', 'net.cancel': 'Cancel',
    'net.connectedAs': 'Posting as', 'net.notConnected': 'Not connected',
    'net.needsReconnect': 'Sign-in expired: reconnect', 'net.unavailable': 'Not available yet',
    'net.loading': 'Loading…', 'net.none': 'Nothing found to post to',
    'net.confirmDisconnect': 'Disconnect this network? Scheduled posts to it will fail until you reconnect.',
    'net.done.connected': 'Connected', 'net.done.denied': 'Connection cancelled',
    'net.done.badstate': 'That sign-in link expired. Please try again.',
    'net.done.error': 'The network refused the connection. Please try again.',
    'net.saved': 'Saved', 'net.disconnected': 'Disconnected',
    'net.ownerOnly': 'Only the account owner can connect or change networks.'
  });
  AP.i18n.add('ro', {
    'net.approval': 'Necesită aprobarea rețelei ca partener',
    'net.approval.snapchat': 'Necesită aprobarea Snap ca partener',
    'net.approval.reddit': 'Necesită aprobarea Reddit pentru API',
    'net.title': 'Rețele sociale',
    'net.intro': 'Conectează conturile în care publică AdPilot. Fiecare rețea îți cere autentificarea pe site-ul ei; AdPilot nu vede niciodată parola ta.',
    'net.connect': 'Conectează', 'net.reconnect': 'Reconectează', 'net.disconnect': 'Deconectează',
    'net.choose': 'Schimbă', 'net.save': 'Folosește', 'net.cancel': 'Anulează',
    'net.connectedAs': 'Publică ca', 'net.notConnected': 'Neconectat',
    'net.needsReconnect': 'Autentificarea a expirat: reconectează', 'net.unavailable': 'Încă indisponibil',
    'net.loading': 'Se încarcă…', 'net.none': 'Nu am găsit unde să public',
    'net.confirmDisconnect': 'Deconectezi această rețea? Postările programate pentru ea vor eșua până la reconectare.',
    'net.done.connected': 'Conectat', 'net.done.denied': 'Conectare anulată',
    'net.done.badstate': 'Linkul de autentificare a expirat. Încearcă din nou.',
    'net.done.error': 'Rețeaua a refuzat conectarea. Încearcă din nou.',
    'net.saved': 'Salvat', 'net.disconnected': 'Deconectat',
    'net.ownerOnly': 'Doar proprietarul contului poate conecta sau modifica rețelele.'
  });
  AP.i18n.add('el', {
    'net.approval': 'Απαιτείται έγκριση συνεργάτη από το δίκτυο',
    'net.approval.snapchat': 'Απαιτείται έγκριση συνεργάτη από τη Snap',
    'net.approval.reddit': 'Απαιτείται έγκριση API από το Reddit',
    'net.title': 'Κοινωνικά δίκτυα',
    'net.intro': 'Συνδέστε τους λογαριασμούς όπου δημοσιεύει το AdPilot. Κάθε δίκτυο ζητά σύνδεση στη δική του σελίδα· το AdPilot δεν βλέπει ποτέ τον κωδικό σας.',
    'net.connect': 'Σύνδεση', 'net.reconnect': 'Επανασύνδεση', 'net.disconnect': 'Αποσύνδεση',
    'net.choose': 'Αλλαγή', 'net.save': 'Χρήση', 'net.cancel': 'Άκυρο',
    'net.connectedAs': 'Δημοσίευση ως', 'net.notConnected': 'Δεν έχει συνδεθεί',
    'net.needsReconnect': 'Η σύνδεση έληξε: συνδεθείτε ξανά', 'net.unavailable': 'Δεν είναι ακόμη διαθέσιμο',
    'net.loading': 'Φόρτωση…', 'net.none': 'Δεν βρέθηκε πού να δημοσιευτεί',
    'net.confirmDisconnect': 'Αποσύνδεση αυτού του δικτύου; Οι προγραμματισμένες αναρτήσεις θα αποτυγχάνουν μέχρι να συνδεθείτε ξανά.',
    'net.done.connected': 'Συνδέθηκε', 'net.done.denied': 'Η σύνδεση ακυρώθηκε',
    'net.done.badstate': 'Ο σύνδεσμος σύνδεσης έληξε. Δοκιμάστε ξανά.',
    'net.done.error': 'Το δίκτυο αρνήθηκε τη σύνδεση. Δοκιμάστε ξανά.',
    'net.saved': 'Αποθηκεύτηκε', 'net.disconnected': 'Αποσυνδέθηκε',
    'net.ownerOnly': 'Μόνο ο κάτοχος του λογαριασμού μπορεί να συνδέσει ή να αλλάξει δίκτυα.'
  });
  AP.i18n.add('fr', {
    'net.approval': 'Nécessite l’approbation partenaire du réseau',
    'net.approval.snapchat': 'Nécessite l’approbation partenaire de Snap',
    'net.approval.reddit': 'Nécessite l’approbation de l’API Reddit',
    'net.title': 'Réseaux sociaux',
    'net.intro': 'Connectez les comptes sur lesquels AdPilot publie. Chaque réseau vous demande de vous connecter sur son propre site ; AdPilot ne voit jamais votre mot de passe.',
    'net.connect': 'Connecter', 'net.reconnect': 'Reconnecter', 'net.disconnect': 'Déconnecter',
    'net.choose': 'Modifier', 'net.save': 'Utiliser', 'net.cancel': 'Annuler',
    'net.connectedAs': 'Publie en tant que', 'net.notConnected': 'Non connecté',
    'net.needsReconnect': 'Connexion expirée : reconnectez', 'net.unavailable': 'Pas encore disponible',
    'net.loading': 'Chargement…', 'net.none': 'Aucune destination trouvée',
    'net.confirmDisconnect': 'Déconnecter ce réseau ? Les publications programmées échoueront jusqu’à la reconnexion.',
    'net.done.connected': 'Connecté', 'net.done.denied': 'Connexion annulée',
    'net.done.badstate': 'Ce lien de connexion a expiré. Réessayez.',
    'net.done.error': 'Le réseau a refusé la connexion. Réessayez.',
    'net.saved': 'Enregistré', 'net.disconnected': 'Déconnecté',
    'net.ownerOnly': 'Seul le propriétaire du compte peut connecter ou modifier les réseaux.'
  });
  AP.i18n.add('de', {
    'net.approval': 'Partnerfreigabe des Netzwerks erforderlich',
    'net.approval.snapchat': 'Snap-Partnerfreigabe erforderlich',
    'net.approval.reddit': 'Reddit-API-Freigabe erforderlich',
    'net.title': 'Soziale Netzwerke',
    'net.intro': 'Verbinden Sie die Konten, in denen AdPilot veröffentlicht. Jedes Netzwerk fragt die Anmeldung auf seiner eigenen Seite ab; AdPilot sieht Ihr Passwort nie.',
    'net.connect': 'Verbinden', 'net.reconnect': 'Neu verbinden', 'net.disconnect': 'Trennen',
    'net.choose': 'Ändern', 'net.save': 'Verwenden', 'net.cancel': 'Abbrechen',
    'net.connectedAs': 'Veröffentlicht als', 'net.notConnected': 'Nicht verbunden',
    'net.needsReconnect': 'Anmeldung abgelaufen: neu verbinden', 'net.unavailable': 'Noch nicht verfügbar',
    'net.loading': 'Wird geladen…', 'net.none': 'Kein Ziel zum Veröffentlichen gefunden',
    'net.confirmDisconnect': 'Dieses Netzwerk trennen? Geplante Beiträge schlagen fehl, bis Sie es neu verbinden.',
    'net.done.connected': 'Verbunden', 'net.done.denied': 'Verbindung abgebrochen',
    'net.done.badstate': 'Der Anmeldelink ist abgelaufen. Bitte erneut versuchen.',
    'net.done.error': 'Das Netzwerk hat die Verbindung abgelehnt. Bitte erneut versuchen.',
    'net.saved': 'Gespeichert', 'net.disconnected': 'Getrennt',
    'net.ownerOnly': 'Nur der Kontoinhaber kann Netzwerke verbinden oder ändern.'
  });

  var NAME_RE = /^[a-z][a-z0-9_]{0,31}$/;
  var COLOR_RE = /^#[0-9a-fA-F]{3,8}$/;

  // true for a light #rgb / #rrggbb colour, where white badge text would be unreadable
  function isLight(hex) {
    var h = String(hex || '').replace('#', '');
    if (h.length === 3 || h.length === 4) h = h.charAt(0) + h.charAt(0) + h.charAt(1) + h.charAt(1) + h.charAt(2) + h.charAt(2);
    if (!/^[0-9a-fA-F]{6}/.test(h)) return false;
    var r = parseInt(h.substr(0, 2), 16), g = parseInt(h.substr(2, 2), 16), b = parseInt(h.substr(4, 2), 16);
    return (0.299 * r + 0.587 * g + 0.114 * b) > 170;
  }

  // The badge's fill and text colour. A light brand colour keeps its fill and gets dark
  // text; any other fill is darkened (same hue) until white text reaches WCAG AA 4.5:1
  // (Reddit orange was 3.4:1, YouTube red 4.0:1, Facebook blue 4.2:1).
  function relLum(r, g, b) {
    function f(v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function badgeColors(hex) {
    if (isLight(hex)) return { bg: hex, fg: '#0F172A' };     // e.g. Snapchat yellow
    var h = String(hex || '').replace('#', '');
    if (h.length === 3 || h.length === 4) h = h.charAt(0) + h.charAt(0) + h.charAt(1) + h.charAt(1) + h.charAt(2) + h.charAt(2);
    if (!/^[0-9a-fA-F]{6}/.test(h)) return { bg: hex, fg: null };
    var rgb = [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); });
    var pct = 100;
    while (pct > 30 && 1.05 / (relLum(rgb[0] * pct / 100, rgb[1] * pct / 100, rgb[2] * pct / 100) + 0.05) < 4.5) pct -= 2;
    if (pct === 100) return { bg: hex, fg: null };
    return { bg: '#' + rgb.map(function (v) { var x = Math.round(v * pct / 100).toString(16); return x.length < 2 ? '0' + x : x; }).join(''), fg: null };
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }

  function btn(label, cls) {
    var b = el('button', 'btn ' + (cls || 'ghost'), AP.t(label));
    b.type = 'button';
    return b;
  }

  function injectCss() {
    if (typeof document === 'undefined' || document.getElementById('net-ext-css')) return;
    var s = document.createElement('style');
    s.id = 'net-ext-css';
    s.textContent = [
      '.net-intro{font-size:13.5px;color:var(--muted);margin:0 0 14px}',
      '.net-row{display:flex;align-items:center;gap:12px;padding:12px 0;border-top:1px solid var(--line);flex-wrap:wrap}',
      '.net-badge{width:36px;height:36px;border-radius:9px;display:flex;align-items:center;justify-content:center;',
      'color:#fff;font-family:var(--fm);font-weight:700;font-size:13px;flex:none;background:var(--side)}',
      '.net-main{flex:1;min-width:160px}',
      '.net-name{font-family:var(--fd);font-weight:700;font-size:14.5px;letter-spacing:-.01em}',
      '.net-state{font-family:var(--fm);font-size:10.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin-top:3px;overflow-wrap:anywhere}',
      '.net-state.ok{color:var(--ok)} .net-state.bad{color:var(--bad)}',
      '.net-acts{display:flex;gap:8px;flex-wrap:wrap}',
      '.net-pick{display:flex;gap:8px;flex-wrap:wrap;width:100%;padding-left:48px}',
      '.net-pick select{flex:1;min-width:0;max-width:100%;border:1px solid var(--line);border-radius:9px;padding:8px 30px 8px 10px;font-family:var(--fb);font-size:13.5px;background-color:var(--field);color:var(--ink)}',
      '@media (max-width:480px){.net-pick{padding-left:0}.net-pick select{flex:1 1 100%}.net-acts{width:100%}.net-acts .btn{flex:1;justify-content:center}}'
    ].join('');
    document.head.appendChild(s);
  }

  // the network's own note key when the panel has one, else the generic one
  function approvalText(n) {
    var k = 'net.approval.' + n.name, t = AP.t(k);
    return t && t !== k ? t : AP.t('net.approval');
  }

  function stateOf(n) {
    var c = n.connection;
    if (n.availability === 'approval_required') {
      // an existing connection (made while the network had approved the app) can still be
      // disconnected: the stored tokens must not be stranded; nothing else is offered
      if (c && c.connected) return { cls: 'bad', text: approvalText(n), on: true, approval: true };
      return { cls: '', text: approvalText(n), on: false, off: true };
    }
    if (c && c.connected && c.status === 'needs_reconnect') return { cls: 'bad', text: AP.t('net.needsReconnect'), on: true, stale: true };
    if (c && c.connected) return { cls: 'ok', text: AP.t('net.connectedAs') + ' ' + (c.name || c.username || c.target || ''), on: true };
    if (!n.configured) return { cls: '', text: AP.t('net.unavailable'), on: false, off: true };
    return { cls: '', text: AP.t('net.notConnected'), on: false };
  }

  function connect(n) {
    AP.api('/connect/' + encodeURIComponent(n.name) + '/start').then(function (d) {
      var url = d && d.url;
      if (typeof url === 'string' && /^https:\/\//.test(url)) window.location.assign(url);
    }).catch(function () {});
  }

  function picker(n, row, reload) {
    var old = row.querySelector('.net-pick');
    if (old) { old.parentNode.removeChild(old); return; }
    var box = el('div', 'net-pick');
    box.appendChild(el('span', 'net-state', AP.t('net.loading')));
    row.appendChild(box);
    AP.api('/networks/' + encodeURIComponent(n.name) + '/targets').then(function (d) {
      box.textContent = '';
      var rows = (d && d.targets) || [];
      if (!rows.length) { box.appendChild(el('span', 'net-state', AP.t('net.none'))); return; }
      var sel = el('select');
      sel.setAttribute('aria-label', String(d.target_label || n.target_label || ''));
      rows.forEach(function (t) {
        var o = el('option', null, t.name || t.id);
        o.value = String(t.id);
        if (t.selected) o.selected = true;
        sel.appendChild(o);
      });
      var save = btn('net.save', 'pri'), cancel = btn('net.cancel');
      save.addEventListener('click', function () {
        save.disabled = true;
        AP.api('/networks/' + encodeURIComponent(n.name) + '/target', { method: 'POST', body: { id: sel.value } })
          .then(function () { AP.toast(AP.t('net.saved')); reload(); })
          .catch(function () { save.disabled = false; });
      });
      cancel.addEventListener('click', function () { if (box.parentNode) box.parentNode.removeChild(box); });
      box.appendChild(sel); box.appendChild(save); box.appendChild(cancel);
    }).catch(function () { if (box.parentNode) box.parentNode.removeChild(box); });
  }

  function renderRow(n, list, reload, canManage) {
    if (!n || !NAME_RE.test(String(n.name || ''))) return;
    var st = stateOf(n);
    var row = el('div', 'net-row');
    row.setAttribute('data-network', n.name);
    var badge = el('div', 'net-badge', String(n.glyph || n.display || n.name).slice(0, 2));
    if (COLOR_RE.test(String(n.brand_color || ''))) {
      var bc = badgeColors(n.brand_color);
      badge.style.background = bc.bg;
      if (bc.fg) badge.style.color = bc.fg;
    }
    badge.setAttribute('aria-hidden', 'true');
    var main = el('div', 'net-main');
    main.appendChild(el('div', 'net-name', n.display || n.name));
    main.appendChild(el('div', 'net-state ' + st.cls, st.text));
    var acts = el('div', 'net-acts');
    if (!st.off && canManage) {
      if ((!st.on || st.stale) && !st.approval) {
        var c = btn(st.stale ? 'net.reconnect' : 'net.connect', 'pri');
        c.addEventListener('click', function () { connect(n); });
        acts.appendChild(c);
      }
      if (st.on && !st.stale && !st.approval) {
        var ch = btn('net.choose');
        ch.addEventListener('click', function () { picker(n, row, reload); });
        acts.appendChild(ch);
      }
      if (st.on) {
        var dc = btn('net.disconnect');
        dc.addEventListener('click', function () {
          if (typeof window.confirm === 'function' && !window.confirm(AP.t('net.confirmDisconnect'))) return;
          AP.api('/networks/' + encodeURIComponent(n.name) + '/connections', { method: 'DELETE' })
            .then(function () { AP.toast(AP.t('net.disconnected')); reload(); }).catch(function () {});
        });
        acts.appendChild(dc);
      }
    }
    row.appendChild(badge); row.appendChild(main); row.appendChild(acts);
    list.appendChild(row);
  }

  function render(host) {
    injectCss();
    host.textContent = '';
    host.appendChild(el('p', 'net-intro', AP.t('net.intro')));
    var list = el('div', 'net-list');
    list.appendChild(el('div', 'net-state', AP.t('net.loading')));
    host.appendChild(list);
    function reload() { render(host); }
    AP.api('/networks', { quiet: true }).then(function (d) {
      list.textContent = '';
      // the connect / change / disconnect routes are owner-only: other roles see the state
      var canManage = !(d && d.can_manage === false);
      if (!canManage) list.appendChild(el('p', 'net-intro', AP.t('net.ownerOnly')));
      ((d && d.networks) || []).forEach(function (n) { renderRow(n, list, reload, canManage); });
    }).catch(function () { list.textContent = ''; });
  }

  // the return from a network's consent screen: /app?connect=<network>&status=<s>
  function announceReturn() {
    if (typeof window === 'undefined' || !window.location || typeof URLSearchParams === 'undefined') return;
    var q = new URLSearchParams(window.location.search || '');
    var net = q.get('connect'), status = q.get('status');
    if (!net || !NAME_RE.test(net) || ['connected', 'denied', 'badstate', 'error'].indexOf(status) < 0) return;
    AP.toast(AP.t('net.done.' + status), status !== 'connected');
    if (window.history && typeof window.history.replaceState === 'function') {
      q.delete('connect'); q.delete('status');
      var rest = q.toString();
      window.history.replaceState(null, '', window.location.pathname + (rest ? '?' + rest : '') + (window.location.hash || ''));
    }
  }

  if (typeof AP.registerSettingsPanel === 'function') {
    AP.registerSettingsPanel({ id: 'networks', title: 'net.title', order: 30, render: render });
    announceReturn();
  }
})(window.AdPilot);
