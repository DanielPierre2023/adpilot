// Account security and data (track "ops"): consent at sign-up, "forgot password",
// reset / invite links (#reset=… / #invite=…), the two-factor code at sign-in, and
// Settings panels for security (password, sessions, two-factor), team invitations
// and your data (export, delete). Uses only the window.AdPilot API; every value is
// rendered with textContent (never as HTML) and listeners are attached with
// addEventListener (no inline handlers).
(function (AP) {
  if (!AP || typeof document === 'undefined' || typeof AP.registerSettingsPanel !== 'function') return;

  // ------------------------------------------------------------------ i18n
  var S = {
    en: {
      'ops.consent': 'I agree to the terms of service and the privacy policy',
      'ops.privacyLink': 'Read the privacy policy',
      'ops.forgot': 'Forgot password?',
      'ops.forgotNeedEmail': 'Enter your email above first.',
      'ops.resetTitle': 'Choose a new password',
      'ops.newPw': 'New password',
      'ops.save': 'Save',
      'ops.inviteTitle': 'Join your team on AdPilot',
      'ops.inviteFor': 'Invitation for',
      'ops.workspace': 'Workspace',
      'ops.yourName': 'Your name',
      'ops.choosePw': 'Choose a password',
      'ops.join': 'Join workspace',
      'ops.mfaCode': 'Authentication code',
      'ops.verify': 'Verify',
      'ops.security': 'Security',
      'ops.changePw': 'Change password',
      'ops.currentPw': 'Current password',
      'ops.signOutAll': 'Sign out everywhere',
      'ops.signOutAllHint': 'Ends every session, including this one.',
      'ops.mfa': 'Two-factor sign-in',
      'ops.mfaOn': 'On',
      'ops.mfaOff': 'Off',
      'ops.mfaSetup': 'Set up two-factor sign-in',
      'ops.mfaDisable': 'Turn off two-factor sign-in',
      'ops.mfaScan': 'Add this key to your authenticator app (or open the link on your phone), then enter the 6-digit code it shows.',
      'ops.mfaKey': 'Setup key',
      'ops.mfaRecovery': 'Recovery codes. Store them somewhere safe: each one works once if you lose your phone.',
      'ops.mfaRequired': 'Required for platform admins.',
      'ops.password': 'Password',
      'ops.data': 'Your data',
      'ops.export': 'Export workspace data',
      'ops.exportHint': 'A ZIP file with your brands, campaigns, posts and media.',
      'ops.exportWorking': 'Preparing your export… this can take a minute for large workspaces.',
      'ops.exportReady': 'Your export is ready — the download has started.',
      'ops.exportFailed': 'The export could not be prepared. Please try again later.',
      'ops.exportExpired': 'This export has expired — prepare a new one.',
      'ops.exportAgain': 'Download again',
      'ops.delete': 'Delete workspace',
      'ops.deleteHint': 'Deletes the workspace with its members, brands, media and connections, and cancels the subscription. This cannot be undone.',
      'ops.typeDelete': 'Type DELETE to confirm',
      'ops.invites': 'Invitations',
      'ops.inviteEmail': "Teammate's email",
      'ops.sendInvite': 'Send invitation',
      'ops.revoke': 'Revoke',
      'ops.noInvites': 'No pending invitations.',
      'ops.inviteSent': 'Invitation sent.',
      'ops.inviteNoEmail': 'Invitation created, but the email could not be sent. Check the email settings.',
      'ops.expires': 'expires',
      'ops.done': 'Done'
    },
    ro: {
      'ops.consent': 'Sunt de acord cu termenii serviciului și politica de confidențialitate',
      'ops.privacyLink': 'Citește politica de confidențialitate',
      'ops.forgot': 'Ai uitat parola?',
      'ops.forgotNeedEmail': 'Introdu mai întâi adresa de email.',
      'ops.resetTitle': 'Alege o parolă nouă',
      'ops.newPw': 'Parola nouă',
      'ops.save': 'Salvează',
      'ops.inviteTitle': 'Alătură-te echipei tale pe AdPilot',
      'ops.inviteFor': 'Invitație pentru',
      'ops.workspace': 'Spațiu de lucru',
      'ops.yourName': 'Numele tău',
      'ops.choosePw': 'Alege o parolă',
      'ops.join': 'Intră în spațiul de lucru',
      'ops.mfaCode': 'Cod de autentificare',
      'ops.verify': 'Verifică',
      'ops.security': 'Securitate',
      'ops.changePw': 'Schimbă parola',
      'ops.currentPw': 'Parola actuală',
      'ops.signOutAll': 'Deconectează-te peste tot',
      'ops.signOutAllHint': 'Închide toate sesiunile, inclusiv aceasta.',
      'ops.mfa': 'Autentificare în doi pași',
      'ops.mfaOn': 'Activă',
      'ops.mfaOff': 'Inactivă',
      'ops.mfaSetup': 'Activează autentificarea în doi pași',
      'ops.mfaDisable': 'Dezactivează autentificarea în doi pași',
      'ops.mfaScan': 'Adaugă această cheie în aplicația de autentificare (sau deschide linkul pe telefon), apoi introdu codul de 6 cifre afișat.',
      'ops.mfaKey': 'Cheie de configurare',
      'ops.mfaRecovery': 'Coduri de recuperare. Păstrează-le în siguranță: fiecare funcționează o singură dată dacă pierzi telefonul.',
      'ops.mfaRequired': 'Obligatorie pentru administratorii platformei.',
      'ops.password': 'Parolă',
      'ops.data': 'Datele tale',
      'ops.export': 'Exportă datele spațiului de lucru',
      'ops.exportHint': 'Un fișier ZIP cu brandurile, campaniile, postările și fișierele media.',
      'ops.exportWorking': 'Pregătim exportul… poate dura un minut pentru spații mari.',
      'ops.exportReady': 'Exportul este gata — descărcarea a început.',
      'ops.exportFailed': 'Exportul nu a putut fi pregătit. Încearcă din nou mai târziu.',
      'ops.exportExpired': 'Acest export a expirat — pregătește unul nou.',
      'ops.exportAgain': 'Descarcă din nou',
      'ops.delete': 'Șterge spațiul de lucru',
      'ops.deleteHint': 'Șterge spațiul de lucru cu membrii, brandurile, fișierele media și conexiunile și anulează abonamentul. Acțiunea este ireversibilă.',
      'ops.typeDelete': 'Scrie DELETE pentru confirmare',
      'ops.invites': 'Invitații',
      'ops.inviteEmail': 'Emailul colegului',
      'ops.sendInvite': 'Trimite invitația',
      'ops.revoke': 'Revocă',
      'ops.noInvites': 'Nicio invitație în așteptare.',
      'ops.inviteSent': 'Invitație trimisă.',
      'ops.inviteNoEmail': 'Invitația a fost creată, dar emailul nu a putut fi trimis. Verifică setările de email.',
      'ops.expires': 'expiră',
      'ops.done': 'Gata'
    },
    el: {
      'ops.consent': 'Συμφωνώ με τους όρους χρήσης και την πολιτική απορρήτου',
      'ops.privacyLink': 'Διαβάστε την πολιτική απορρήτου',
      'ops.forgot': 'Ξεχάσατε τον κωδικό;',
      'ops.forgotNeedEmail': 'Εισαγάγετε πρώτα το email σας.',
      'ops.resetTitle': 'Επιλέξτε νέο κωδικό',
      'ops.newPw': 'Νέος κωδικός',
      'ops.save': 'Αποθήκευση',
      'ops.inviteTitle': 'Μπείτε στην ομάδα σας στο AdPilot',
      'ops.inviteFor': 'Πρόσκληση για',
      'ops.workspace': 'Χώρος εργασίας',
      'ops.yourName': 'Το όνομά σας',
      'ops.choosePw': 'Επιλέξτε κωδικό',
      'ops.join': 'Είσοδος στον χώρο εργασίας',
      'ops.mfaCode': 'Κωδικός επαλήθευσης',
      'ops.verify': 'Επαλήθευση',
      'ops.security': 'Ασφάλεια',
      'ops.changePw': 'Αλλαγή κωδικού',
      'ops.currentPw': 'Τρέχων κωδικός',
      'ops.signOutAll': 'Αποσύνδεση από παντού',
      'ops.signOutAllHint': 'Τερματίζει όλες τις συνεδρίες, και αυτήν.',
      'ops.mfa': 'Σύνδεση δύο βημάτων',
      'ops.mfaOn': 'Ενεργή',
      'ops.mfaOff': 'Ανενεργή',
      'ops.mfaSetup': 'Ενεργοποίηση σύνδεσης δύο βημάτων',
      'ops.mfaDisable': 'Απενεργοποίηση σύνδεσης δύο βημάτων',
      'ops.mfaScan': 'Προσθέστε αυτό το κλειδί στην εφαρμογή επαλήθευσης (ή ανοίξτε τον σύνδεσμο στο κινητό) και εισαγάγετε τον 6ψήφιο κωδικό.',
      'ops.mfaKey': 'Κλειδί ρύθμισης',
      'ops.mfaRecovery': 'Κωδικοί ανάκτησης. Φυλάξτε τους με ασφάλεια: ο καθένας λειτουργεί μία φορά αν χάσετε το κινητό.',
      'ops.mfaRequired': 'Υποχρεωτική για διαχειριστές πλατφόρμας.',
      'ops.password': 'Κωδικός',
      'ops.data': 'Τα δεδομένα σας',
      'ops.export': 'Εξαγωγή δεδομένων χώρου εργασίας',
      'ops.exportHint': 'Ένα αρχείο ZIP με μάρκες, καμπάνιες, αναρτήσεις και πολυμέσα.',
      'ops.exportWorking': 'Ετοιμάζουμε την εξαγωγή… μπορεί να πάρει ένα λεπτό για μεγάλους χώρους.',
      'ops.exportReady': 'Η εξαγωγή είναι έτοιμη — η λήψη ξεκίνησε.',
      'ops.exportFailed': 'Η εξαγωγή δεν ήταν δυνατή. Δοκιμάστε ξανά αργότερα.',
      'ops.exportExpired': 'Αυτή η εξαγωγή έληξε — ετοιμάστε μια νέα.',
      'ops.exportAgain': 'Λήψη ξανά',
      'ops.delete': 'Διαγραφή χώρου εργασίας',
      'ops.deleteHint': 'Διαγράφει τον χώρο εργασίας με τα μέλη, τις μάρκες, τα πολυμέσα και τις συνδέσεις και ακυρώνει τη συνδρομή. Δεν αναιρείται.',
      'ops.typeDelete': 'Πληκτρολογήστε DELETE για επιβεβαίωση',
      'ops.invites': 'Προσκλήσεις',
      'ops.inviteEmail': 'Email συναδέλφου',
      'ops.sendInvite': 'Αποστολή πρόσκλησης',
      'ops.revoke': 'Ανάκληση',
      'ops.noInvites': 'Δεν υπάρχουν εκκρεμείς προσκλήσεις.',
      'ops.inviteSent': 'Η πρόσκληση στάλθηκε.',
      'ops.inviteNoEmail': 'Η πρόσκληση δημιουργήθηκε, αλλά το email δεν στάλθηκε. Ελέγξτε τις ρυθμίσεις email.',
      'ops.expires': 'λήγει',
      'ops.done': 'Τέλος'
    },
    fr: {
      'ops.consent': "J'accepte les conditions d'utilisation et la politique de confidentialité",
      'ops.privacyLink': 'Lire la politique de confidentialité',
      'ops.forgot': 'Mot de passe oublié ?',
      'ops.forgotNeedEmail': "Saisissez d'abord votre e-mail.",
      'ops.resetTitle': 'Choisissez un nouveau mot de passe',
      'ops.newPw': 'Nouveau mot de passe',
      'ops.save': 'Enregistrer',
      'ops.inviteTitle': 'Rejoignez votre équipe sur AdPilot',
      'ops.inviteFor': 'Invitation pour',
      'ops.workspace': 'Espace de travail',
      'ops.yourName': 'Votre nom',
      'ops.choosePw': 'Choisissez un mot de passe',
      'ops.join': "Rejoindre l'espace de travail",
      'ops.mfaCode': "Code d'authentification",
      'ops.verify': 'Vérifier',
      'ops.security': 'Sécurité',
      'ops.changePw': 'Changer le mot de passe',
      'ops.currentPw': 'Mot de passe actuel',
      'ops.signOutAll': 'Se déconnecter partout',
      'ops.signOutAllHint': 'Ferme toutes les sessions, y compris celle-ci.',
      'ops.mfa': 'Connexion en deux étapes',
      'ops.mfaOn': 'Activée',
      'ops.mfaOff': 'Désactivée',
      'ops.mfaSetup': 'Activer la connexion en deux étapes',
      'ops.mfaDisable': 'Désactiver la connexion en deux étapes',
      'ops.mfaScan': "Ajoutez cette clé à votre application d'authentification (ou ouvrez le lien sur votre téléphone), puis saisissez le code à 6 chiffres affiché.",
      'ops.mfaKey': 'Clé de configuration',
      'ops.mfaRecovery': 'Codes de secours. Conservez-les en lieu sûr : chacun fonctionne une fois si vous perdez votre téléphone.',
      'ops.mfaRequired': 'Obligatoire pour les administrateurs de la plateforme.',
      'ops.password': 'Mot de passe',
      'ops.data': 'Vos données',
      'ops.export': "Exporter les données de l'espace",
      'ops.exportHint': 'Un fichier ZIP avec vos marques, campagnes, publications et médias.',
      'ops.exportWorking': 'Préparation de votre export… cela peut prendre une minute pour les grands espaces.',
      'ops.exportReady': 'Votre export est prêt — le téléchargement a commencé.',
      'ops.exportFailed': "L'export n'a pas pu être préparé. Réessayez plus tard.",
      'ops.exportExpired': 'Cet export a expiré — préparez-en un nouveau.',
      'ops.exportAgain': 'Télécharger à nouveau',
      'ops.delete': "Supprimer l'espace de travail",
      'ops.deleteHint': "Supprime l'espace avec ses membres, marques, médias et connexions, et résilie l'abonnement. Action irréversible.",
      'ops.typeDelete': 'Tapez DELETE pour confirmer',
      'ops.invites': 'Invitations',
      'ops.inviteEmail': 'E-mail du collègue',
      'ops.sendInvite': "Envoyer l'invitation",
      'ops.revoke': 'Révoquer',
      'ops.noInvites': 'Aucune invitation en attente.',
      'ops.inviteSent': 'Invitation envoyée.',
      'ops.inviteNoEmail': "Invitation créée, mais l'e-mail n'a pas pu être envoyé. Vérifiez les réglages e-mail.",
      'ops.expires': 'expire le',
      'ops.done': 'Terminé'
    },
    de: {
      'ops.consent': 'Ich stimme den Nutzungsbedingungen und der Datenschutzerklärung zu',
      'ops.privacyLink': 'Datenschutzerklärung lesen',
      'ops.forgot': 'Passwort vergessen?',
      'ops.forgotNeedEmail': 'Geben Sie zuerst Ihre E-Mail-Adresse ein.',
      'ops.resetTitle': 'Neues Passwort wählen',
      'ops.newPw': 'Neues Passwort',
      'ops.save': 'Speichern',
      'ops.inviteTitle': 'Treten Sie Ihrem Team bei AdPilot bei',
      'ops.inviteFor': 'Einladung für',
      'ops.workspace': 'Arbeitsbereich',
      'ops.yourName': 'Ihr Name',
      'ops.choosePw': 'Passwort wählen',
      'ops.join': 'Arbeitsbereich beitreten',
      'ops.mfaCode': 'Bestätigungscode',
      'ops.verify': 'Bestätigen',
      'ops.security': 'Sicherheit',
      'ops.changePw': 'Passwort ändern',
      'ops.currentPw': 'Aktuelles Passwort',
      'ops.signOutAll': 'Überall abmelden',
      'ops.signOutAllHint': 'Beendet alle Sitzungen, auch diese.',
      'ops.mfa': 'Zwei-Faktor-Anmeldung',
      'ops.mfaOn': 'Aktiv',
      'ops.mfaOff': 'Aus',
      'ops.mfaSetup': 'Zwei-Faktor-Anmeldung einrichten',
      'ops.mfaDisable': 'Zwei-Faktor-Anmeldung ausschalten',
      'ops.mfaScan': 'Fügen Sie diesen Schlüssel Ihrer Authenticator-App hinzu (oder öffnen Sie den Link auf dem Handy) und geben Sie den 6-stelligen Code ein.',
      'ops.mfaKey': 'Einrichtungsschlüssel',
      'ops.mfaRecovery': 'Wiederherstellungscodes. Bewahren Sie sie sicher auf: Jeder funktioniert einmal, falls Sie Ihr Handy verlieren.',
      'ops.mfaRequired': 'Pflicht für Plattform-Admins.',
      'ops.password': 'Passwort',
      'ops.data': 'Ihre Daten',
      'ops.export': 'Daten des Arbeitsbereichs exportieren',
      'ops.exportHint': 'Eine ZIP-Datei mit Marken, Kampagnen, Beiträgen und Medien.',
      'ops.exportWorking': 'Export wird vorbereitet … bei großen Arbeitsbereichen kann das eine Minute dauern.',
      'ops.exportReady': 'Der Export ist fertig — der Download hat begonnen.',
      'ops.exportFailed': 'Der Export konnte nicht vorbereitet werden. Bitte später erneut versuchen.',
      'ops.exportExpired': 'Dieser Export ist abgelaufen — bitte einen neuen vorbereiten.',
      'ops.exportAgain': 'Erneut herunterladen',
      'ops.delete': 'Arbeitsbereich löschen',
      'ops.deleteHint': 'Löscht den Arbeitsbereich mit Mitgliedern, Marken, Medien und Verbindungen und kündigt das Abo. Das kann nicht rückgängig gemacht werden.',
      'ops.typeDelete': 'Zur Bestätigung DELETE eingeben',
      'ops.invites': 'Einladungen',
      'ops.inviteEmail': 'E-Mail der Kollegin / des Kollegen',
      'ops.sendInvite': 'Einladung senden',
      'ops.revoke': 'Widerrufen',
      'ops.noInvites': 'Keine offenen Einladungen.',
      'ops.inviteSent': 'Einladung gesendet.',
      'ops.inviteNoEmail': 'Einladung erstellt, aber die E-Mail konnte nicht gesendet werden. Prüfen Sie die E-Mail-Einstellungen.',
      'ops.expires': 'läuft ab',
      'ops.done': 'Fertig'
    }
  };
  Object.keys(S).forEach(function (lang) { AP.i18n.add(lang, S[lang]); });
  var t = AP.t;

  // ------------------------------------------------------------------ DOM helpers
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') n.textContent = attrs[k];
      else if (k === 'cls') n.className = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  function field(label, attrs) {
    var inp = el('input', Object.assign({ cls: 'inp' }, attrs || {}));
    return { row: el('div', { cls: 'ops-f' }, [el('label', { cls: 'k', text: label }), inp]), input: inp };
  }
  function btn(label, primary) {
    return el('button', { cls: 'btn ' + (primary ? 'pri' : 'ghost'), type: 'button', text: label });
  }
  function note(text, cls) { return el('p', { cls: 'ops-note' + (cls ? ' ' + cls : ''), text: text }); }
  async function busy(button, fn) {
    var o = button.textContent; button.disabled = true; button.textContent = '…';
    try { return await fn(); } finally { button.disabled = false; button.textContent = o; }
  }

  var css = el('style', { text:
    '.ops-f{margin-top:2px}.ops-note{font-size:12.5px;color:var(--muted);margin:8px 0;line-height:1.5}' +
    '.ops-note.bad{color:var(--bad)}.ops-note.ok{color:var(--ok)}' +
    '.ops-bar{height:6px;border-radius:99px;background:var(--bg);border:1px solid var(--line);overflow:hidden;margin:10px 0 2px}.ops-bar i{display:block;height:100%;background:var(--accent);transition:width .4s}.ops-bar[hidden]{display:none}' +
    '.ops-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}' +
    '.ops-sec{border-top:1px solid var(--line);padding-top:14px;margin-top:16px}.ops-sec:first-child{border-top:0;margin-top:0;padding-top:0}' +
    '.ops-sec h3{font-size:14px;margin-bottom:4px}' +
    '.ops-code{font-family:var(--fm),monospace;font-size:13px;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px 10px;word-break:break-all;user-select:all}' +
    '.ops-codes{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:6px;margin-top:8px}' +
    '.ops-check{display:flex;gap:8px;align-items:flex-start;font-size:12.5px;color:var(--muted);margin-top:12px;line-height:1.45}' +
    '.ops-check input{margin-top:2px;flex:none}.ops-link{font-size:12.5px;margin-top:10px;display:inline-block;cursor:pointer;color:var(--accent2)}' +
    '.ops-inv{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;padding:8px 0;border-bottom:1px solid var(--line);font-size:13px}' +
    '.ops-inv span{word-break:break-all}.ops-max{max-width:420px}' +
    '.ops-check[hidden],.ops-link[hidden],.panel[hidden]{display:none!important}' +
    '.ops-max{min-width:0}.ops-max .btn,.ops-row .btn{max-width:100%;white-space:normal;text-align:center;justify-content:center}'
  });
  document.head.appendChild(css);

  // ------------------------------------------------------------------ sign-in card
  var authErr = document.getElementById('authErr');
  var authPw = document.getElementById('auth_pw');
  var authEmail = document.getElementById('auth_email');
  var nameRow = document.getElementById('authNameRow');
  var setupRow = document.getElementById('authSetupRow');

  function signupMode() { return !!nameRow && nameRow.style.display !== 'none'; }
  // first run (the platform owner's own account) needs no consent to its own terms
  function setupMode() { return !!setupRow && setupRow.style.display !== 'none'; }

  if (authErr && authPw && authEmail) {
    // consent (sign-up only): a short-lived signed cookie the sign-up request carries
    var box = el('input', { type: 'checkbox', id: 'ops_consent' });
    var privacy = el('a', { href: '/privacy', target: '_blank', rel: 'noopener', text: t('ops.privacyLink') });
    var consentRow = el('label', { cls: 'ops-check', 'for': 'ops_consent' },
      [box, el('span', {}, [document.createTextNode(t('ops.consent') + ' · '), privacy])]);
    authErr.parentNode.insertBefore(consentRow, authErr);
    // one consent box: this server-recorded one replaces the studio's built-in checkbox
    var coreConsent = document.getElementById('authConsent');
    if (coreConsent) { coreConsent.dataset.replaced = 'ops'; coreConsent.style.display = 'none'; }
    box.addEventListener('change', function () {
      AP.api('/auth/consent', { method: 'POST', body: { accept: box.checked }, quiet: true }).catch(function () {});
    });

    // forgot password (sign-in only)
    var forgot = el('a', { cls: 'ops-link', role: 'button', tabindex: '0', text: t('ops.forgot') });
    var authBtn = document.getElementById('authBtn');
    if (authBtn && authBtn.parentNode) authBtn.parentNode.appendChild(forgot);
    async function sendReset() {
      var email = (authEmail.value || '').trim();
      if (!email) { authErr.textContent = t('ops.forgotNeedEmail'); return; }
      try {
        var r = await AP.api('/auth/password/forgot', { method: 'POST', body: { email: email }, quiet: true });
        authErr.textContent = '';
        AP.toast((r && r.detail) || t('ops.done'));
      } catch (e) { authErr.textContent = e.message; }
    }
    forgot.addEventListener('click', sendReset);
    forgot.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') sendReset(); });

    // two-factor code: revealed when the server asks for it
    var code = field(t('ops.mfaCode'), { id: 'ops_mfa', inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '20' });
    var verify = btn(t('ops.verify'), true);
    var mfaBox = el('div', { hidden: 'hidden' }, [code.row, el('div', { cls: 'ops-row' }, [verify])]);
    authPw.parentNode.insertBefore(mfaBox, authErr);
    async function sendCode() {
      authErr.textContent = '';
      await busy(verify, async function () {
        try {
          await AP.api('/auth/login', { method: 'POST', quiet: true,
            body: { email: authEmail.value.trim(), password: authPw.value, code: code.input.value.trim() } });
          location.reload();
        } catch (e) { authErr.textContent = e.message; }
      });
    }
    verify.addEventListener('click', sendCode);
    code.input.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') sendCode(); });

    function sync() {
      var signup = signupMode();
      consentRow.hidden = !signup || setupMode();
      forgot.hidden = signup;
      var ask = /authenticator/i.test(authErr.textContent || '') && !signup;
      if (ask && mfaBox.hidden) { mfaBox.hidden = false; setTimeout(function () { code.input.focus(); }, 30); }
      if (signup) mfaBox.hidden = true;
    }
    new MutationObserver(sync).observe(authErr, { childList: true, characterData: true, subtree: true });
    if (nameRow) new MutationObserver(sync).observe(nameRow, { attributes: true, attributeFilter: ['style'] });
    sync();
  }

  // ------------------------------------------------------------------ #reset= / #invite= links
  function overlay(title, children) {
    var card = el('div', { cls: 'authcard' }, [el('h2', { text: title })].concat(children));
    var wrap = el('div', { cls: 'authwrap on', role: 'dialog', 'aria-modal': 'true' }, [card]);
    document.body.appendChild(wrap);
    return wrap;
  }
  function clearHash() { try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} }

  function resetFlow(token) {
    var pw = field(t('ops.newPw'), { type: 'password', autocomplete: 'new-password' });
    var msg = note('');
    var save = btn(t('ops.save'), true);
    overlay(t('ops.resetTitle'), [pw.row, msg, el('div', { cls: 'ops-row' }, [save])]);
    save.addEventListener('click', function () {
      busy(save, async function () {
        try {
          var r = await AP.api('/auth/password/reset', { method: 'POST', quiet: true, body: { token: token, password: pw.input.value } });
          clearHash();
          msg.className = 'ops-note ok'; msg.textContent = (r && r.detail) || t('ops.done');
          setTimeout(function () { location.reload(); }, 1500);
        } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
      });
    });
  }

  async function inviteFlow(token) {
    var who = note(''), msg = note('');
    var name = field(t('ops.yourName'), { autocomplete: 'name' });
    var pw = field(t('ops.choosePw'), { type: 'password', autocomplete: 'new-password' });
    var join = btn(t('ops.join'), true);
    overlay(t('ops.inviteTitle'), [who, name.row, pw.row, msg, el('div', { cls: 'ops-row' }, [join])]);
    try {
      var p = await AP.api('/auth/invite/preview', { method: 'POST', quiet: true, body: { token: token } });
      who.textContent = t('ops.inviteFor') + ' ' + (p.email || '') + ' · ' + t('ops.workspace') + ': ' + (p.workspace || '');
    } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; join.disabled = true; return; }
    join.addEventListener('click', function () {
      busy(join, async function () {
        try {
          await AP.api('/auth/invite/accept', { method: 'POST', quiet: true,
            body: { token: token, password: pw.input.value, name: name.input.value.trim() } });
          clearHash(); location.reload();
        } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
      });
    });
  }

  function fromHash() {
    var m = /^#(reset|invite)=([A-Za-z0-9_-]{16,200})$/.exec(location.hash || '');
    if (!m) return;
    if (m[1] === 'reset') resetFlow(m[2]); else inviteFlow(m[2]);
  }
  fromHash();
  window.addEventListener('hashchange', fromHash);

  // ------------------------------------------------------------------ Settings: security
  async function me() { try { return await AP.api('/auth/me', { quiet: true }); } catch (e) { return null; } }

  AP.registerSettingsPanel({
    id: 'ops-security', title: 'ops.security', order: 80,
    render: async function (host) {
      host.textContent = '';
      var wrap = el('div', { cls: 'ops-max' }); host.appendChild(wrap);
      var st;
      try { st = await AP.api('/auth/security', { quiet: true }); } catch (e) { wrap.appendChild(note(e.message, 'bad')); return; }

      // password
      var cur = field(t('ops.currentPw'), { type: 'password', autocomplete: 'current-password' });
      var nw = field(t('ops.newPw'), { type: 'password', autocomplete: 'new-password' });
      var change = btn(t('ops.changePw'), true);
      var pwMsg = note('');
      wrap.appendChild(el('div', { cls: 'ops-sec' }, [el('h3', { text: t('ops.changePw') }), cur.row, nw.row, pwMsg, el('div', { cls: 'ops-row' }, [change])]));
      change.addEventListener('click', function () {
        busy(change, async function () {
          try {
            var r = await AP.api('/auth/password/change', { method: 'POST', quiet: true,
              body: { current_password: cur.input.value, new_password: nw.input.value } });
            cur.input.value = nw.input.value = '';
            pwMsg.className = 'ops-note ok'; pwMsg.textContent = (r && r.detail) || t('ops.done');
          } catch (e) { pwMsg.className = 'ops-note bad'; pwMsg.textContent = e.message; }
        });
      });

      // two-factor
      var mfaSec = el('div', { cls: 'ops-sec' }); wrap.appendChild(mfaSec);
      function drawMfa(state) {
        mfaSec.textContent = '';
        var on = state && state.mfa && state.mfa.enabled;
        mfaSec.appendChild(el('h3', { text: t('ops.mfa') + ': ' + (on ? t('ops.mfaOn') : t('ops.mfaOff')) }));
        if (state && state.mfa_required) mfaSec.appendChild(note(t('ops.mfaRequired')));
        var pw = field(t('ops.password'), { type: 'password', autocomplete: 'current-password' });
        var msg = note('');
        if (!on) {
          var setup = btn(t('ops.mfaSetup'), true);
          mfaSec.appendChild(pw.row); mfaSec.appendChild(msg); mfaSec.appendChild(el('div', { cls: 'ops-row' }, [setup]));
          setup.addEventListener('click', function () {
            busy(setup, async function () {
              try {
                var s = await AP.api('/auth/mfa/setup', { method: 'POST', quiet: true, body: { password: pw.input.value } });
                mfaSec.textContent = '';
                mfaSec.appendChild(el('h3', { text: t('ops.mfaSetup') }));
                mfaSec.appendChild(note(t('ops.mfaScan')));
                mfaSec.appendChild(el('label', { cls: 'k', text: t('ops.mfaKey') }));
                mfaSec.appendChild(el('div', { cls: 'ops-code', text: String(s.secret || '').replace(/(.{4})/g, '$1 ').trim() }));
                var uri = String(s.otpauth_uri || '');
                if (/^otpauth:\/\/totp\//.test(uri)) mfaSec.appendChild(el('a', { cls: 'ops-link', href: uri, text: 'otpauth://' }));
                var c = field(t('ops.mfaCode'), { inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '6' });
                var go = btn(t('ops.verify'), true), m2 = note('');
                mfaSec.appendChild(c.row); mfaSec.appendChild(m2); mfaSec.appendChild(el('div', { cls: 'ops-row' }, [go]));
                go.addEventListener('click', function () {
                  busy(go, async function () {
                    try {
                      var a = await AP.api('/auth/mfa/activate', { method: 'POST', quiet: true, body: { code: c.input.value.trim() } });
                      mfaSec.textContent = '';
                      mfaSec.appendChild(el('h3', { text: t('ops.mfa') + ': ' + t('ops.mfaOn') }));
                      mfaSec.appendChild(note(t('ops.mfaRecovery')));
                      var grid = el('div', { cls: 'ops-codes' });
                      (a.recovery_codes || []).forEach(function (rc) { grid.appendChild(el('div', { cls: 'ops-code', text: rc })); });
                      mfaSec.appendChild(grid);
                    } catch (e) { m2.className = 'ops-note bad'; m2.textContent = e.message; }
                  });
                });
              } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
            });
          });
        } else if (!(state && state.mfa_required)) {
          var c2 = field(t('ops.mfaCode'), { inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '20' });
          var off = btn(t('ops.mfaDisable'), false);
          mfaSec.appendChild(pw.row); mfaSec.appendChild(c2.row); mfaSec.appendChild(msg);
          mfaSec.appendChild(el('div', { cls: 'ops-row' }, [off]));
          off.addEventListener('click', function () {
            busy(off, async function () {
              try {
                await AP.api('/auth/mfa/disable', { method: 'POST', quiet: true, body: { password: pw.input.value, code: c2.input.value.trim() } });
                drawMfa({ mfa: { enabled: false } });
              } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
            });
          });
        }
      }
      drawMfa(st);

      // sessions
      var all = btn(t('ops.signOutAll'), false);
      wrap.appendChild(el('div', { cls: 'ops-sec' }, [el('h3', { text: t('ops.signOutAll') }), note(t('ops.signOutAllHint')), el('div', { cls: 'ops-row' }, [all])]));
      all.addEventListener('click', function () {
        busy(all, async function () {
          try { await AP.api('/auth/logout-all', { method: 'POST', body: {} }); location.reload(); } catch (e) {}
        });
      });
    }
  });

  // ------------------------------------------------------------------ Settings: invitations
  AP.registerSettingsPanel({
    id: 'ops-invites', title: 'ops.invites', order: 81,
    render: async function (host) {
      host.textContent = '';
      var data;
      try { data = await AP.api('/account/invites', { quiet: true }); }
      catch (e) { var p = host.closest('.panel'); if (p) p.hidden = true; return; }   // no permission
      var wrap = el('div', { cls: 'ops-max' }); host.appendChild(wrap);
      var email = field(t('ops.inviteEmail'), { type: 'email', autocomplete: 'off' });
      var send = btn(t('ops.sendInvite'), true), msg = note('');
      var list = el('div');
      wrap.appendChild(email.row); wrap.appendChild(msg); wrap.appendChild(el('div', { cls: 'ops-row' }, [send])); wrap.appendChild(list);
      function draw(invites) {
        list.textContent = '';
        var pend = (invites || []).filter(function (i) { return i.status === 'pending'; });
        if (!pend.length) { list.appendChild(note(t('ops.noInvites'))); return; }
        pend.forEach(function (inv) {
          var rv = btn(t('ops.revoke'), false);
          list.appendChild(el('div', { cls: 'ops-inv' }, [
            el('span', { text: inv.email + ' · ' + t('ops.expires') + ' ' + String(inv.expiresAt || '').slice(0, 10) }), rv]));
          rv.addEventListener('click', function () {
            busy(rv, async function () {
              try {
                await AP.api('/account/invites/' + encodeURIComponent(inv.id), { method: 'DELETE' });
                draw((await AP.api('/account/invites', { quiet: true })).invites);
              } catch (e) {}
            });
          });
        });
      }
      draw(data.invites);
      send.addEventListener('click', function () {
        busy(send, async function () {
          try {
            var r = await AP.api('/account/invites', { method: 'POST', quiet: true, body: { email: email.input.value.trim() } });
            email.input.value = '';
            msg.className = 'ops-note ' + (r.email_sent ? 'ok' : 'bad');
            msg.textContent = r.email_sent ? t('ops.inviteSent') : t('ops.inviteNoEmail');
            draw((await AP.api('/account/invites', { quiet: true })).invites);
          } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
        });
      });
    }
  });

  // ------------------------------------------------------------------ Settings: your data
  AP.registerSettingsPanel({
    id: 'ops-data', title: 'ops.data', order: 82,
    render: async function (host) {
      host.textContent = '';
      var u = await me();
      var p = host.closest('.panel');
      if (!u || u.role !== 'owner') { if (p) p.hidden = true; return; }
      var wrap = el('div', { cls: 'ops-max' }); host.appendChild(wrap);
      var exp = btn(t('ops.export'), false), xmsg = note(''), bar = el('div', { cls: 'ops-bar' }, [el('i')]);
      bar.hidden = true;
      var again = el('a', { cls: 'ops-link', text: t('ops.exportAgain') }); again.hidden = true;
      wrap.appendChild(el('div', { cls: 'ops-sec' }, [el('h3', { text: t('ops.export') }), note(t('ops.exportHint')),
        el('div', { cls: 'ops-row' }, [exp]), bar, xmsg, again]));
      // a browser download starts only once the server confirms the ZIP exists (HEAD):
      // an error reply is shown as text, never saved to disk as a file
      async function download(url, name) {
        var r = await fetch(url, { method: 'HEAD', credentials: 'same-origin' });
        if (!r.ok) throw new Error(r.status === 410 ? t('ops.exportExpired') : t('ops.exportFailed'));
        var a = el('a', { href: url, download: name || 'adpilot-export.zip' });
        document.body.appendChild(a); a.click(); a.remove();
        again.setAttribute('href', url); again.setAttribute('download', name || 'adpilot-export.zip'); again.hidden = false;
      }
      exp.addEventListener('click', function () {
        busy(exp, async function () {
          xmsg.className = 'ops-note'; xmsg.textContent = t('ops.exportWorking'); bar.hidden = false; bar.firstChild.style.width = '4%';
          again.hidden = true;
          try {
            var st = await AP.api('/account/export', { method: 'POST', quiet: true });
            var done = false, j;
            while (!done) {
              await new Promise(function (ok) { setTimeout(ok, 2500); });
              if (!document.body.contains(exp)) return;
              try { j = await AP.api(st.statusUrl, { quiet: true }); } catch (e) { continue; }
              var p = j.progress || {};
              bar.firstChild.style.width = Math.max(4, Math.min(100, parseFloat(p.pct) || 4)) + '%';
              done = j.status === 'succeeded' || j.status === 'failed';
            }
            if (j.status !== 'succeeded' || !j.result || !j.result.downloadUrl) throw new Error(t('ops.exportFailed'));
            await download(j.result.downloadUrl, j.result.filename);
            xmsg.className = 'ops-note ok'; xmsg.textContent = t('ops.exportReady');
          } catch (e) { xmsg.className = 'ops-note bad'; xmsg.textContent = e.message || t('ops.exportFailed'); }
          finally { bar.hidden = true; }
        });
      });
      if (u.platformAdmin) return;                    // the operator account is not self-deletable
      var pw = field(t('ops.password'), { type: 'password', autocomplete: 'current-password' });
      var conf = field(t('ops.typeDelete'), { autocomplete: 'off' });
      var code = field(t('ops.mfaCode') + ' (2FA)', { inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '20' });
      var del = btn(t('ops.delete'), false), msg = note('');
      del.style.color = 'var(--bad)';
      wrap.appendChild(el('div', { cls: 'ops-sec' }, [el('h3', { text: t('ops.delete') }), note(t('ops.deleteHint')),
        pw.row, conf.row, code.row, msg, el('div', { cls: 'ops-row' }, [del])]));
      del.addEventListener('click', function () {
        if (conf.input.value !== 'DELETE') { msg.className = 'ops-note bad'; msg.textContent = t('ops.typeDelete'); return; }
        busy(del, async function () {
          try {
            await AP.api('/account', { method: 'DELETE', quiet: true,
              body: { password: pw.input.value, confirm: conf.input.value, code: code.input.value.trim() } });
            location.href = '/';
          } catch (e) { msg.className = 'ops-note bad'; msg.textContent = e.message; }
        });
      });
    }
  });
})(window.AdPilot);
