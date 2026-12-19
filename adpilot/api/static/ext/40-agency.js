// Agency studio extension: Clients & approvals, Ads & analytics (paid launches with
// explicit confirmation, campaign controls, creative report with charts), and settings
// panels for ad accounts / spend caps, white-label + review domains, and API keys.
// DOM is built with createElement/textContent only (no innerHTML with data, no inline
// handlers, no eval). Uses only the window.AdPilot API.
(function (AP) {
  if (!AP || typeof AP.registerView !== 'function' || typeof AP.registerSettingsPanel !== 'function' ||
      typeof AP.api !== 'function' || !AP.i18n) return;

  // ---- i18n (EN/RO/EL/FR/DE kept in sync) -----------------------------------------
  var S = {
    en: {
      "ag.ctrl.title": "Tool governance",
      "ag.ctrl.policy": "Versioned policy (JSON)",
      "ag.ctrl.reviewer": "Reviewer ID",
      "ag.ctrl.units": "Units used today",
      "ag.ctrl.json": "Review confirmation JSON",
      "ag.ctrl.inspect": "Validate and inspect",
      "ag.ctrl.approve": "Approve and submit once",
      "ag.ctrl.invalid": "Invalid JSON",
      "ag.ctrl.frozen": "Writes frozen",
      "ag.ctrl.catalog": "Tool catalog",
      "ag.ctrl.sent": "Submitted",
      "ag.ctrl.previous": "Previous version to restore",
      "ag.ctrl.restore": "Restore as new version",
      'ag.clients': 'Clients', 'ag.ads': 'Ads & analytics', 'ag.newClient': 'New client', 'ag.name': 'Name',
      'ag.needsApproval': 'Posts need client approval', 'ag.add': 'Add', 'ag.save': 'Save', 'ag.remove': 'Remove',
      'ag.brands': 'Brands', 'ag.addBrand': 'Add brand…', 'ag.usageCsv': 'Usage CSV', 'ag.month': 'Month',
      'ag.approvals': 'Approvals', 'ag.status': 'Status', 'ag.all': 'All', 'ag.pending': 'Pending',
      'ag.approved': 'Approved', 'ag.changes': 'Changes requested', 'ag.canceled': 'Canceled',
      'ag.reviewLink': 'Review link', 'ag.approve': 'Approve', 'ag.requestChanges': 'Request changes',
      'ag.linkReady': 'Review link created — copied', 'ag.none': 'Nothing here yet.',
      'ag.agencyOnly': 'Client workspaces are part of the Agency plans.',
      'ag.launch': 'Launch a paid campaign', 'ag.brand': 'Brand', 'ag.objective': 'Objective',
      'ag.budget': 'Daily budget', 'ag.countries': 'Countries (e.g. RO, DE)', 'ag.landing': 'Landing URL',
      'ag.headline': 'Headline', 'ag.primary': 'Primary text', 'ag.imageId': 'Image id (optional)',
      'ag.preview': 'Preview', 'ag.problems': 'Fix before launching', 'ag.typePhrase': 'Type to confirm',
      'ag.password': 'Your password', 'ag.confirmLaunch': 'Create (paused)', 'ag.launched': 'Created — paused until you activate it',
      'ag.campaigns': 'Campaigns', 'ag.activate': 'Activate', 'ag.pause': 'Pause', 'ag.sync': 'Sync',
      'ag.spend': 'Spend', 'ag.impr': 'Impressions', 'ag.ctr': 'CTR', 'ag.conv': 'Conversions', 'ag.roas': 'ROAS',
      'ag.creatives': 'Creatives', 'ag.fatigue': 'Fatigue', 'ag.daily': 'Daily spend and clicks',
      'ag.clicks': 'Clicks', 'ag.passwordPrompt': 'Confirm with your password to start spending',
      'ag.adAccounts': 'Ad accounts & spend caps', 'ag.connect': 'Connect', 'ag.connected': 'Connected',
      'ag.notAvailable': 'Not available yet', 'ag.notInPlan': 'Not in your plan', 'ag.adAccount': 'Ad account',
      'ag.page': 'Facebook Page', 'ag.pixel': 'Pixel', 'ag.currency': 'Currency', 'ag.capLaunch': 'Max per launch / day',
      'ag.capDay': 'Max all campaigns / day', 'ag.capMonth': 'Max per month', 'ag.mode': 'Fresh variants when ads fatigue',
      'ag.modeOff': 'Off', 'ag.modeAsk': 'Ask (queue for approval)', 'ag.modeAuto': 'Autopilot (swap automatically)',
      'ag.saved': 'Saved', 'ag.disconnect': 'Disconnect',
      'ag.whitelabel': 'White-label & review domains', 'ag.wlName': 'Agency name', 'ag.accent': 'Accent colour',
      'ag.ink': 'Text colour', 'ag.logoId': 'Logo image id', 'ag.hidePowered': 'Hide "Powered by AdPilot"',
      'ag.support': 'Support email', 'ag.domain': 'Custom review domain', 'ag.refresh': 'Refresh',
      'ag.dns': 'Add these DNS records at your DNS provider:',
      'ag.domainPending': 'Not live yet: review links open on this domain once it is verified.',
      'ag.apiKeys': 'API keys & MCP', 'ag.scope.read': 'Read', 'ag.scope.generate': 'Generate', 'ag.scope.publish': 'Publish', 'ag.scope.approvals': 'Approvals', 'ag.revoked': 'revoked', 'ag.keyName': 'Key name', 'ag.scopes': 'Scopes', 'ag.create': 'Create key',
      'ag.keyOnce': 'Copy this key now — it is shown only once:', 'ag.revoke': 'Revoke', 'ag.lastUsed': 'Last used',
      'ag.mcpHelp': 'MCP endpoint (Streamable HTTP), header Authorization: Bearer <key>:'
    },
    ro: {
      "ag.ctrl.title": "Controlul instrumentelor",
      "ag.ctrl.policy": "Politică versionată (JSON)",
      "ag.ctrl.reviewer": "ID evaluator",
      "ag.ctrl.units": "Unități folosite azi",
      "ag.ctrl.json": "Date de confirmare JSON",
      "ag.ctrl.inspect": "Validează și verifică",
      "ag.ctrl.approve": "Aprobă și trimite o dată",
      "ag.ctrl.invalid": "JSON nevalid",
      "ag.ctrl.frozen": "Scriere suspendată",
      "ag.ctrl.catalog": "Catalog de instrumente",
      "ag.ctrl.sent": "Trimis",
      "ag.ctrl.previous": "Versiune de restaurat",
      "ag.ctrl.restore": "Restaurează ca versiune nouă",
      'ag.clients': 'Clienți', 'ag.ads': 'Reclame și analiză', 'ag.newClient': 'Client nou', 'ag.name': 'Nume',
      'ag.needsApproval': 'Postările necesită aprobarea clientului', 'ag.add': 'Adaugă', 'ag.save': 'Salvează', 'ag.remove': 'Elimină',
      'ag.brands': 'Branduri', 'ag.addBrand': 'Adaugă brand…', 'ag.usageCsv': 'Consum CSV', 'ag.month': 'Luna',
      'ag.approvals': 'Aprobări', 'ag.status': 'Stare', 'ag.all': 'Toate', 'ag.pending': 'În așteptare',
      'ag.approved': 'Aprobat', 'ag.changes': 'Modificări cerute', 'ag.canceled': 'Anulat',
      'ag.reviewLink': 'Link de revizuire', 'ag.approve': 'Aprobă', 'ag.requestChanges': 'Cere modificări',
      'ag.linkReady': 'Link creat — copiat', 'ag.none': 'Nimic aici încă.',
      'ag.agencyOnly': 'Spațiile pentru clienți fac parte din planurile Agency.',
      'ag.launch': 'Lansează o campanie plătită', 'ag.brand': 'Brand', 'ag.objective': 'Obiectiv',
      'ag.budget': 'Buget zilnic', 'ag.countries': 'Țări (ex. RO, DE)', 'ag.landing': 'URL destinație',
      'ag.headline': 'Titlu', 'ag.primary': 'Text principal', 'ag.imageId': 'ID imagine (opțional)',
      'ag.preview': 'Previzualizare', 'ag.problems': 'De rezolvat înainte de lansare', 'ag.typePhrase': 'Tastează pentru confirmare',
      'ag.password': 'Parola ta', 'ag.confirmLaunch': 'Creează (pe pauză)', 'ag.launched': 'Creată — pe pauză până o activezi',
      'ag.campaigns': 'Campanii', 'ag.activate': 'Activează', 'ag.pause': 'Pauză', 'ag.sync': 'Sincronizează',
      'ag.spend': 'Cheltuieli', 'ag.impr': 'Afișări', 'ag.ctr': 'CTR', 'ag.conv': 'Conversii', 'ag.roas': 'ROAS',
      'ag.creatives': 'Creații', 'ag.fatigue': 'Oboseală', 'ag.daily': 'Cheltuieli și clicuri zilnice',
      'ag.clicks': 'Clicuri', 'ag.passwordPrompt': 'Confirmă cu parola pentru a începe cheltuielile',
      'ag.adAccounts': 'Conturi de reclame și limite', 'ag.connect': 'Conectează', 'ag.connected': 'Conectat',
      'ag.notAvailable': 'Indisponibil încă', 'ag.notInPlan': 'Nu e în planul tău', 'ag.adAccount': 'Cont de reclame',
      'ag.page': 'Pagină Facebook', 'ag.pixel': 'Pixel', 'ag.currency': 'Monedă', 'ag.capLaunch': 'Max. pe lansare / zi',
      'ag.capDay': 'Max. toate campaniile / zi', 'ag.capMonth': 'Max. pe lună', 'ag.mode': 'Variante noi când reclamele obosesc',
      'ag.modeOff': 'Oprit', 'ag.modeAsk': 'Întreabă (spre aprobare)', 'ag.modeAuto': 'Autopilot (înlocuiește automat)',
      'ag.saved': 'Salvat', 'ag.disconnect': 'Deconectează',
      'ag.whitelabel': 'White-label și domenii de revizuire', 'ag.wlName': 'Numele agenției', 'ag.accent': 'Culoare accent',
      'ag.ink': 'Culoare text', 'ag.logoId': 'ID imagine logo', 'ag.hidePowered': 'Ascunde „Powered by AdPilot”',
      'ag.support': 'Email suport', 'ag.domain': 'Domeniu propriu de revizuire', 'ag.refresh': 'Reîmprospătează',
      'ag.dns': 'Adaugă aceste înregistrări DNS la furnizorul tău:',
      'ag.domainPending': 'Încă inactiv: linkurile de revizuire se deschid pe acest domeniu după verificare.',
      'ag.apiKeys': 'Chei API și MCP', 'ag.scope.read': 'Citire', 'ag.scope.generate': 'Generare', 'ag.scope.publish': 'Publicare', 'ag.scope.approvals': 'Aprobări', 'ag.revoked': 'revocată', 'ag.keyName': 'Numele cheii', 'ag.scopes': 'Permisiuni', 'ag.create': 'Creează cheia',
      'ag.keyOnce': 'Copiază cheia acum — apare o singură dată:', 'ag.revoke': 'Revocă', 'ag.lastUsed': 'Ultima folosire',
      'ag.mcpHelp': 'Endpoint MCP (Streamable HTTP), antet Authorization: Bearer <cheie>:'
    },
    el: {
      "ag.ctrl.title": "Έλεγχος εργαλείων",
      "ag.ctrl.policy": "Πολιτική με έκδοση (JSON)",
      "ag.ctrl.reviewer": "ID ελεγκτή",
      "ag.ctrl.units": "Μονάδες σήμερα",
      "ag.ctrl.json": "JSON επιβεβαίωσης",
      "ag.ctrl.inspect": "Επικύρωση και έλεγχος",
      "ag.ctrl.approve": "Έγκριση και μία υποβολή",
      "ag.ctrl.invalid": "Μη έγκυρο JSON",
      "ag.ctrl.frozen": "Αναστολή εγγραφών",
      "ag.ctrl.catalog": "Κατάλογος εργαλείων",
      "ag.ctrl.sent": "Υποβλήθηκε",
      "ag.ctrl.previous": "Έκδοση για επαναφορά",
      "ag.ctrl.restore": "Επαναφορά σε νέα έκδοση",
      'ag.clients': 'Πελάτες', 'ag.ads': 'Διαφημίσεις & αναλύσεις', 'ag.newClient': 'Νέος πελάτης', 'ag.name': 'Όνομα',
      'ag.needsApproval': 'Οι αναρτήσεις χρειάζονται έγκριση πελάτη', 'ag.add': 'Προσθήκη', 'ag.save': 'Αποθήκευση', 'ag.remove': 'Αφαίρεση',
      'ag.brands': 'Μάρκες', 'ag.addBrand': 'Προσθήκη μάρκας…', 'ag.usageCsv': 'Χρήση CSV', 'ag.month': 'Μήνας',
      'ag.approvals': 'Εγκρίσεις', 'ag.status': 'Κατάσταση', 'ag.all': 'Όλες', 'ag.pending': 'Σε αναμονή',
      'ag.approved': 'Εγκρίθηκε', 'ag.changes': 'Ζητήθηκαν αλλαγές', 'ag.canceled': 'Ακυρώθηκε',
      'ag.reviewLink': 'Σύνδεσμος αξιολόγησης', 'ag.approve': 'Έγκριση', 'ag.requestChanges': 'Αίτημα αλλαγών',
      'ag.linkReady': 'Ο σύνδεσμος δημιουργήθηκε — αντιγράφηκε', 'ag.none': 'Τίποτα ακόμη.',
      'ag.agencyOnly': 'Οι χώροι πελατών ανήκουν στα προγράμματα Agency.',
      'ag.launch': 'Έναρξη πληρωμένης καμπάνιας', 'ag.brand': 'Μάρκα', 'ag.objective': 'Στόχος',
      'ag.budget': 'Ημερήσιος προϋπολογισμός', 'ag.countries': 'Χώρες (π.χ. GR, CY)', 'ag.landing': 'URL προορισμού',
      'ag.headline': 'Τίτλος', 'ag.primary': 'Κύριο κείμενο', 'ag.imageId': 'ID εικόνας (προαιρετικό)',
      'ag.preview': 'Προεπισκόπηση', 'ag.problems': 'Διορθώστε πριν την έναρξη', 'ag.typePhrase': 'Πληκτρολογήστε για επιβεβαίωση',
      'ag.password': 'Ο κωδικός σας', 'ag.confirmLaunch': 'Δημιουργία (σε παύση)', 'ag.launched': 'Δημιουργήθηκε — σε παύση μέχρι να την ενεργοποιήσετε',
      'ag.campaigns': 'Καμπάνιες', 'ag.activate': 'Ενεργοποίηση', 'ag.pause': 'Παύση', 'ag.sync': 'Συγχρονισμός',
      'ag.spend': 'Δαπάνη', 'ag.impr': 'Εμφανίσεις', 'ag.ctr': 'CTR', 'ag.conv': 'Μετατροπές', 'ag.roas': 'ROAS',
      'ag.creatives': 'Δημιουργικά', 'ag.fatigue': 'Κόπωση', 'ag.daily': 'Ημερήσια δαπάνη και κλικ',
      'ag.clicks': 'Κλικ', 'ag.passwordPrompt': 'Επιβεβαιώστε με τον κωδικό σας για να ξεκινήσει η δαπάνη',
      'ag.adAccounts': 'Λογαριασμοί διαφημίσεων & όρια', 'ag.connect': 'Σύνδεση', 'ag.connected': 'Συνδεδεμένο',
      'ag.notAvailable': 'Μη διαθέσιμο ακόμη', 'ag.notInPlan': 'Εκτός προγράμματος', 'ag.adAccount': 'Λογαριασμός διαφημίσεων',
      'ag.page': 'Σελίδα Facebook', 'ag.pixel': 'Pixel', 'ag.currency': 'Νόμισμα', 'ag.capLaunch': 'Μέγ. ανά έναρξη / ημέρα',
      'ag.capDay': 'Μέγ. όλες οι καμπάνιες / ημέρα', 'ag.capMonth': 'Μέγ. ανά μήνα', 'ag.mode': 'Νέες παραλλαγές όταν κουράζονται οι διαφημίσεις',
      'ag.modeOff': 'Ανενεργό', 'ag.modeAsk': 'Ερώτηση (για έγκριση)', 'ag.modeAuto': 'Autopilot (αυτόματη αλλαγή)',
      'ag.saved': 'Αποθηκεύτηκε', 'ag.disconnect': 'Αποσύνδεση',
      'ag.whitelabel': 'White-label & τομείς αξιολόγησης', 'ag.wlName': 'Όνομα εταιρείας', 'ag.accent': 'Χρώμα έμφασης',
      'ag.ink': 'Χρώμα κειμένου', 'ag.logoId': 'ID εικόνας λογότυπου', 'ag.hidePowered': 'Απόκρυψη «Powered by AdPilot»',
      'ag.support': 'Email υποστήριξης', 'ag.domain': 'Δικός σας τομέας αξιολόγησης', 'ag.refresh': 'Ανανέωση',
      'ag.dns': 'Προσθέστε αυτές τις εγγραφές DNS στον πάροχό σας:',
      'ag.domainPending': 'Δεν είναι ακόμη ενεργό: οι σύνδεσμοι αξιολόγησης ανοίγουν σε αυτόν τον τομέα μετά την επαλήθευση.',
      'ag.apiKeys': 'Κλειδιά API & MCP', 'ag.scope.read': 'Ανάγνωση', 'ag.scope.generate': 'Δημιουργία', 'ag.scope.publish': 'Δημοσίευση', 'ag.scope.approvals': 'Εγκρίσεις', 'ag.revoked': 'ανακλήθηκε', 'ag.keyName': 'Όνομα κλειδιού', 'ag.scopes': 'Δικαιώματα', 'ag.create': 'Δημιουργία κλειδιού',
      'ag.keyOnce': 'Αντιγράψτε το κλειδί τώρα — εμφανίζεται μόνο μία φορά:', 'ag.revoke': 'Ανάκληση', 'ag.lastUsed': 'Τελευταία χρήση',
      'ag.mcpHelp': 'Endpoint MCP (Streamable HTTP), κεφαλίδα Authorization: Bearer <κλειδί>:'
    },
    fr: {
      "ag.ctrl.title": "Contrôle des outils",
      "ag.ctrl.policy": "Politique versionnée (JSON)",
      "ag.ctrl.reviewer": "ID du réviseur",
      "ag.ctrl.units": "Unités utilisées ce jour",
      "ag.ctrl.json": "Confirmation JSON",
      "ag.ctrl.inspect": "Valider et examiner",
      "ag.ctrl.approve": "Approuver et envoyer une fois",
      "ag.ctrl.invalid": "JSON invalide",
      "ag.ctrl.frozen": "Écritures suspendues",
      "ag.ctrl.catalog": "Catalogue des outils",
      "ag.ctrl.sent": "Envoyé",
      "ag.ctrl.previous": "Version à restaurer",
      "ag.ctrl.restore": "Restaurer comme nouvelle version",
      'ag.clients': 'Clients', 'ag.ads': 'Publicités et analyses', 'ag.newClient': 'Nouveau client', 'ag.name': 'Nom',
      'ag.needsApproval': 'Les posts exigent la validation du client', 'ag.add': 'Ajouter', 'ag.save': 'Enregistrer', 'ag.remove': 'Retirer',
      'ag.brands': 'Marques', 'ag.addBrand': 'Ajouter une marque…', 'ag.usageCsv': 'Consommation CSV', 'ag.month': 'Mois',
      'ag.approvals': 'Validations', 'ag.status': 'Statut', 'ag.all': 'Toutes', 'ag.pending': 'En attente',
      'ag.approved': 'Validé', 'ag.changes': 'Modifications demandées', 'ag.canceled': 'Annulé',
      'ag.reviewLink': 'Lien de relecture', 'ag.approve': 'Valider', 'ag.requestChanges': 'Demander des modifications',
      'ag.linkReady': 'Lien créé — copié', 'ag.none': 'Rien pour le moment.',
      'ag.agencyOnly': 'Les espaces clients font partie des offres Agency.',
      'ag.launch': 'Lancer une campagne payante', 'ag.brand': 'Marque', 'ag.objective': 'Objectif',
      'ag.budget': 'Budget quotidien', 'ag.countries': 'Pays (ex. FR, BE)', 'ag.landing': 'URL de destination',
      'ag.headline': 'Titre', 'ag.primary': 'Texte principal', 'ag.imageId': 'ID image (facultatif)',
      'ag.preview': 'Aperçu', 'ag.problems': 'À corriger avant le lancement', 'ag.typePhrase': 'Saisissez pour confirmer',
      'ag.password': 'Votre mot de passe', 'ag.confirmLaunch': 'Créer (en pause)', 'ag.launched': 'Créée — en pause jusqu’à activation',
      'ag.campaigns': 'Campagnes', 'ag.activate': 'Activer', 'ag.pause': 'Pause', 'ag.sync': 'Synchroniser',
      'ag.spend': 'Dépense', 'ag.impr': 'Impressions', 'ag.ctr': 'CTR', 'ag.conv': 'Conversions', 'ag.roas': 'ROAS',
      'ag.creatives': 'Créations', 'ag.fatigue': 'Usure', 'ag.daily': 'Dépense et clics par jour',
      'ag.clicks': 'Clics', 'ag.passwordPrompt': 'Confirmez avec votre mot de passe pour commencer à dépenser',
      'ag.adAccounts': 'Comptes publicitaires et plafonds', 'ag.connect': 'Connecter', 'ag.connected': 'Connecté',
      'ag.notAvailable': 'Pas encore disponible', 'ag.notInPlan': 'Hors de votre offre', 'ag.adAccount': 'Compte publicitaire',
      'ag.page': 'Page Facebook', 'ag.pixel': 'Pixel', 'ag.currency': 'Devise', 'ag.capLaunch': 'Max. par lancement / jour',
      'ag.capDay': 'Max. toutes campagnes / jour', 'ag.capMonth': 'Max. par mois', 'ag.mode': 'Nouvelles variantes quand les pubs s’usent',
      'ag.modeOff': 'Désactivé', 'ag.modeAsk': 'Demander (à valider)', 'ag.modeAuto': 'Autopilote (remplacement auto)',
      'ag.saved': 'Enregistré', 'ag.disconnect': 'Déconnecter',
      'ag.whitelabel': 'Marque blanche et domaines de relecture', 'ag.wlName': 'Nom de l’agence', 'ag.accent': 'Couleur d’accent',
      'ag.ink': 'Couleur du texte', 'ag.logoId': 'ID image du logo', 'ag.hidePowered': 'Masquer « Powered by AdPilot »',
      'ag.support': 'Email de support', 'ag.domain': 'Domaine de relecture personnalisé', 'ag.refresh': 'Actualiser',
      'ag.dns': 'Ajoutez ces enregistrements DNS chez votre fournisseur :',
      'ag.domainPending': 'Pas encore actif : les liens de relecture s’ouvrent sur ce domaine une fois vérifié.',
      'ag.apiKeys': 'Clés API et MCP', 'ag.scope.read': 'Lecture', 'ag.scope.generate': 'Génération', 'ag.scope.publish': 'Publication', 'ag.scope.approvals': 'Validations', 'ag.revoked': 'révoquée', 'ag.keyName': 'Nom de la clé', 'ag.scopes': 'Portées', 'ag.create': 'Créer la clé',
      'ag.keyOnce': 'Copiez cette clé maintenant — elle n’est affichée qu’une fois :', 'ag.revoke': 'Révoquer', 'ag.lastUsed': 'Dernière utilisation',
      'ag.mcpHelp': 'Endpoint MCP (Streamable HTTP), en-tête Authorization: Bearer <clé> :'
    },
    de: {
      "ag.ctrl.title": "Werkzeugsteuerung",
      "ag.ctrl.policy": "Versionierte Richtlinie (JSON)",
      "ag.ctrl.reviewer": "Prüfer-ID",
      "ag.ctrl.units": "Einheiten heute",
      "ag.ctrl.json": "Bestätigung als JSON",
      "ag.ctrl.inspect": "Validieren und prüfen",
      "ag.ctrl.approve": "Freigeben und einmal senden",
      "ag.ctrl.invalid": "Ungültiges JSON",
      "ag.ctrl.frozen": "Schreibzugriffe gesperrt",
      "ag.ctrl.catalog": "Werkzeugkatalog",
      "ag.ctrl.sent": "Gesendet",
      "ag.ctrl.previous": "Vorherige Version",
      "ag.ctrl.restore": "Als neue Version wiederherstellen",
      'ag.clients': 'Kunden', 'ag.ads': 'Anzeigen & Analysen', 'ag.newClient': 'Neuer Kunde', 'ag.name': 'Name',
      'ag.needsApproval': 'Beiträge brauchen Kundenfreigabe', 'ag.add': 'Hinzufügen', 'ag.save': 'Speichern', 'ag.remove': 'Entfernen',
      'ag.brands': 'Marken', 'ag.addBrand': 'Marke hinzufügen…', 'ag.usageCsv': 'Verbrauch CSV', 'ag.month': 'Monat',
      'ag.approvals': 'Freigaben', 'ag.status': 'Status', 'ag.all': 'Alle', 'ag.pending': 'Offen',
      'ag.approved': 'Freigegeben', 'ag.changes': 'Änderungen angefragt', 'ag.canceled': 'Abgebrochen',
      'ag.reviewLink': 'Review-Link', 'ag.approve': 'Freigeben', 'ag.requestChanges': 'Änderungen anfragen',
      'ag.linkReady': 'Link erstellt — kopiert', 'ag.none': 'Noch nichts hier.',
      'ag.agencyOnly': 'Kunden-Workspaces gehören zu den Agency-Tarifen.',
      'ag.launch': 'Bezahlte Kampagne starten', 'ag.brand': 'Marke', 'ag.objective': 'Ziel',
      'ag.budget': 'Tagesbudget', 'ag.countries': 'Länder (z. B. DE, AT)', 'ag.landing': 'Ziel-URL',
      'ag.headline': 'Überschrift', 'ag.primary': 'Haupttext', 'ag.imageId': 'Bild-ID (optional)',
      'ag.preview': 'Vorschau', 'ag.problems': 'Vor dem Start beheben', 'ag.typePhrase': 'Zur Bestätigung eintippen',
      'ag.password': 'Ihr Passwort', 'ag.confirmLaunch': 'Erstellen (pausiert)', 'ag.launched': 'Erstellt — pausiert bis zur Aktivierung',
      'ag.campaigns': 'Kampagnen', 'ag.activate': 'Aktivieren', 'ag.pause': 'Pausieren', 'ag.sync': 'Synchronisieren',
      'ag.spend': 'Ausgaben', 'ag.impr': 'Impressionen', 'ag.ctr': 'CTR', 'ag.conv': 'Conversions', 'ag.roas': 'ROAS',
      'ag.creatives': 'Creatives', 'ag.fatigue': 'Ermüdung', 'ag.daily': 'Tägliche Ausgaben und Klicks',
      'ag.clicks': 'Klicks', 'ag.passwordPrompt': 'Mit Passwort bestätigen, um Ausgaben zu starten',
      'ag.adAccounts': 'Werbekonten & Ausgabenlimits', 'ag.connect': 'Verbinden', 'ag.connected': 'Verbunden',
      'ag.notAvailable': 'Noch nicht verfügbar', 'ag.notInPlan': 'Nicht in Ihrem Tarif', 'ag.adAccount': 'Werbekonto',
      'ag.page': 'Facebook-Seite', 'ag.pixel': 'Pixel', 'ag.currency': 'Währung', 'ag.capLaunch': 'Max. pro Start / Tag',
      'ag.capDay': 'Max. alle Kampagnen / Tag', 'ag.capMonth': 'Max. pro Monat', 'ag.mode': 'Neue Varianten bei Anzeigenermüdung',
      'ag.modeOff': 'Aus', 'ag.modeAsk': 'Fragen (zur Freigabe)', 'ag.modeAuto': 'Autopilot (automatisch tauschen)',
      'ag.saved': 'Gespeichert', 'ag.disconnect': 'Trennen',
      'ag.whitelabel': 'White-Label & Review-Domains', 'ag.wlName': 'Agenturname', 'ag.accent': 'Akzentfarbe',
      'ag.ink': 'Textfarbe', 'ag.logoId': 'Logo-Bild-ID', 'ag.hidePowered': '„Powered by AdPilot“ ausblenden',
      'ag.support': 'Support-E-Mail', 'ag.domain': 'Eigene Review-Domain', 'ag.refresh': 'Aktualisieren',
      'ag.dns': 'Fügen Sie diese DNS-Einträge bei Ihrem Anbieter hinzu:',
      'ag.domainPending': 'Noch nicht aktiv: Review-Links öffnen sich auf dieser Domain, sobald sie verifiziert ist.',
      'ag.apiKeys': 'API-Schlüssel & MCP', 'ag.scope.read': 'Lesen', 'ag.scope.generate': 'Generieren', 'ag.scope.publish': 'Veröffentlichen', 'ag.scope.approvals': 'Freigaben', 'ag.revoked': 'widerrufen', 'ag.keyName': 'Schlüsselname', 'ag.scopes': 'Berechtigungen', 'ag.create': 'Schlüssel erstellen',
      'ag.keyOnce': 'Kopieren Sie den Schlüssel jetzt — er wird nur einmal angezeigt:', 'ag.revoke': 'Widerrufen', 'ag.lastUsed': 'Zuletzt genutzt',
      'ag.mcpHelp': 'MCP-Endpunkt (Streamable HTTP), Header Authorization: Bearer <Schlüssel>:'
    }
  };
  Object.keys(S).forEach(function (l) { AP.i18n.add(l, S[l]); });
  var t = AP.t;

  // ---- client pipeline strings (Clients view: contact, send for review, status strip) ----
  var SP = {
    en: {
      'ag.howTitle': 'How the client pipeline works',
      'ag.how1': 'Add the client with a contact email and the language they read.',
      'ag.how2': 'Assign the client’s brands; tick “Posts need client approval” so nothing goes live without their sign-off.',
      'ag.how3': 'Create the drafts (posts, creatives, videos): for those brands they appear below as approvals.',
      'ag.how4': 'Send for review: the client gets an email with a link that works without an account, comments and approves or requests changes. After 48 hours without an answer one reminder goes out automatically.',
      'ag.how5': 'Approved posts go to the queue and are published; requested changes come back to you to redo and resend.',
      'ag.contactName': 'Contact name', 'ag.contactEmail': 'Contact email', 'ag.lang': 'Email language',
      'ag.editContact': 'Edit contact', 'ag.contactNone': 'No contact email yet — add one to send reviews by email.',
      'ag.copyLink': 'Copy link', 'ag.sendReview': 'Send for review', 'ag.sentOk': 'Review sent to the client',
      'ag.stDraft': 'Draft', 'ag.stSent': 'Sent', 'ag.stViewed': 'Viewed', 'ag.stDecision': 'Decision',
      'ag.stQueue': 'Scheduled / Published', 'ag.stScheduled': 'Scheduled', 'ag.stPublished': 'Published',
      'ag.reminded': 'Reminder sent',
      'ag.lang.en': 'English', 'ag.lang.ro': 'Română', 'ag.lang.el': 'Ελληνικά', 'ag.lang.fr': 'Français', 'ag.lang.de': 'Deutsch'
    },
    ro: {
      'ag.howTitle': 'Cum funcționează fluxul cu clientul',
      'ag.how1': 'Adaugă clientul cu un email de contact și limba în care citește.',
      'ag.how2': 'Atribuie brandurile clientului; bifează „Postările necesită aprobarea clientului” ca nimic să nu apară public fără acordul lui.',
      'ag.how3': 'Creează schițele (postări, creații, videouri): pentru acele branduri apar mai jos ca aprobări.',
      'ag.how4': 'Trimite spre revizuire: clientul primește un email cu un link care merge fără cont, comentează și aprobă sau cere modificări. După 48 de ore fără răspuns pleacă automat un singur memento.',
      'ag.how5': 'Postările aprobate intră în coadă și se publică; modificările cerute se întorc la tine ca să le refaci și să le retrimiți.',
      'ag.contactName': 'Nume contact', 'ag.contactEmail': 'Email contact', 'ag.lang': 'Limba emailurilor',
      'ag.editContact': 'Editează contactul', 'ag.contactNone': 'Niciun email de contact încă — adaugă unul ca să trimiți revizuirile pe email.',
      'ag.copyLink': 'Copiază linkul', 'ag.sendReview': 'Trimite spre revizuire', 'ag.sentOk': 'Revizuirea a fost trimisă clientului',
      'ag.stDraft': 'Schiță', 'ag.stSent': 'Trimis', 'ag.stViewed': 'Văzut', 'ag.stDecision': 'Decizie',
      'ag.stQueue': 'Programat / Publicat', 'ag.stScheduled': 'Programat', 'ag.stPublished': 'Publicat',
      'ag.reminded': 'Memento trimis',
      'ag.lang.en': 'English', 'ag.lang.ro': 'Română', 'ag.lang.el': 'Ελληνικά', 'ag.lang.fr': 'Français', 'ag.lang.de': 'Deutsch'
    },
    el: {
      'ag.howTitle': 'Πώς λειτουργεί η ροή με τον πελάτη',
      'ag.how1': 'Προσθέστε τον πελάτη με email επικοινωνίας και τη γλώσσα που διαβάζει.',
      'ag.how2': 'Αντιστοιχίστε τις μάρκες του· με «Οι αναρτήσεις χρειάζονται έγκριση πελάτη» τίποτα δεν δημοσιεύεται χωρίς την έγκρισή του.',
      'ag.how3': 'Δημιουργήστε τα προσχέδια (αναρτήσεις, δημιουργικά, βίντεο): για αυτές τις μάρκες εμφανίζονται παρακάτω ως εγκρίσεις.',
      'ag.how4': 'Αποστολή για έλεγχο: ο πελάτης λαμβάνει email με σύνδεσμο που λειτουργεί χωρίς λογαριασμό, σχολιάζει και εγκρίνει ή ζητά αλλαγές. Μετά από 48 ώρες χωρίς απάντηση φεύγει αυτόματα μία μόνο υπενθύμιση.',
      'ag.how5': 'Οι εγκεκριμένες αναρτήσεις μπαίνουν στην ουρά και δημοσιεύονται· οι ζητούμενες αλλαγές επιστρέφουν σε εσάς για διόρθωση και νέα αποστολή.',
      'ag.contactName': 'Όνομα επαφής', 'ag.contactEmail': 'Email επαφής', 'ag.lang': 'Γλώσσα των email',
      'ag.editContact': 'Επεξεργασία επαφής', 'ag.contactNone': 'Δεν υπάρχει ακόμη email επαφής — προσθέστε ένα για να στέλνετε τους ελέγχους με email.',
      'ag.copyLink': 'Αντιγραφή συνδέσμου', 'ag.sendReview': 'Αποστολή για έλεγχο', 'ag.sentOk': 'Ο έλεγχος στάλθηκε στον πελάτη',
      'ag.stDraft': 'Προσχέδιο', 'ag.stSent': 'Στάλθηκε', 'ag.stViewed': 'Προβλήθηκε', 'ag.stDecision': 'Απόφαση',
      'ag.stQueue': 'Προγραμματισμένο / Δημοσιευμένο', 'ag.stScheduled': 'Προγραμματισμένο', 'ag.stPublished': 'Δημοσιευμένο',
      'ag.reminded': 'Η υπενθύμιση στάλθηκε',
      'ag.lang.en': 'English', 'ag.lang.ro': 'Română', 'ag.lang.el': 'Ελληνικά', 'ag.lang.fr': 'Français', 'ag.lang.de': 'Deutsch'
    },
    fr: {
      'ag.howTitle': 'Comment fonctionne le circuit client',
      'ag.how1': 'Ajoutez le client avec un email de contact et la langue qu’il lit.',
      'ag.how2': 'Attribuez-lui ses marques ; cochez « Les posts exigent la validation du client » pour que rien ne soit publié sans son accord.',
      'ag.how3': 'Créez les brouillons (posts, créations, vidéos) : pour ces marques, ils apparaissent ci-dessous comme validations.',
      'ag.how4': 'Envoyez pour relecture : le client reçoit un email avec un lien qui fonctionne sans compte, commente, puis valide ou demande des modifications. Après 48 heures sans réponse, un seul rappel part automatiquement.',
      'ag.how5': 'Les posts validés rejoignent la file et sont publiés ; les modifications demandées vous reviennent pour les refaire et les renvoyer.',
      'ag.contactName': 'Nom du contact', 'ag.contactEmail': 'Email du contact', 'ag.lang': 'Langue des emails',
      'ag.editContact': 'Modifier le contact', 'ag.contactNone': 'Pas encore d’email de contact — ajoutez-en un pour envoyer les relectures par email.',
      'ag.copyLink': 'Copier le lien', 'ag.sendReview': 'Envoyer pour relecture', 'ag.sentOk': 'Relecture envoyée au client',
      'ag.stDraft': 'Brouillon', 'ag.stSent': 'Envoyé', 'ag.stViewed': 'Consulté', 'ag.stDecision': 'Décision',
      'ag.stQueue': 'Planifié / Publié', 'ag.stScheduled': 'Planifié', 'ag.stPublished': 'Publié',
      'ag.reminded': 'Rappel envoyé',
      'ag.lang.en': 'English', 'ag.lang.ro': 'Română', 'ag.lang.el': 'Ελληνικά', 'ag.lang.fr': 'Français', 'ag.lang.de': 'Deutsch'
    },
    de: {
      'ag.howTitle': 'So funktioniert der Kundenablauf',
      'ag.how1': 'Legen Sie den Kunden mit einer Kontakt-E-Mail und seiner Sprache an.',
      'ag.how2': 'Ordnen Sie dem Kunden seine Marken zu; mit „Beiträge brauchen Kundenfreigabe“ geht nichts ohne seine Freigabe live.',
      'ag.how3': 'Erstellen Sie die Entwürfe (Beiträge, Creatives, Videos): für diese Marken erscheinen sie unten als Freigaben.',
      'ag.how4': 'Zur Freigabe senden: der Kunde erhält eine E-Mail mit einem Link, der ohne Konto funktioniert, kommentiert und gibt frei oder fordert Änderungen an. Nach 48 Stunden ohne Antwort geht automatisch eine einzige Erinnerung hinaus.',
      'ag.how5': 'Freigegebene Beiträge gehen in die Warteschlange und werden veröffentlicht; angefragte Änderungen kommen zu Ihnen zurück, zum Überarbeiten und erneuten Senden.',
      'ag.contactName': 'Name des Ansprechpartners', 'ag.contactEmail': 'Kontakt-E-Mail', 'ag.lang': 'Sprache der E-Mails',
      'ag.editContact': 'Kontakt bearbeiten', 'ag.contactNone': 'Noch keine Kontakt-E-Mail — fügen Sie eine hinzu, um Freigaben per E-Mail zu senden.',
      'ag.copyLink': 'Link kopieren', 'ag.sendReview': 'Zur Freigabe senden', 'ag.sentOk': 'Freigabeanfrage an den Kunden gesendet',
      'ag.stDraft': 'Entwurf', 'ag.stSent': 'Gesendet', 'ag.stViewed': 'Angesehen', 'ag.stDecision': 'Entscheidung',
      'ag.stQueue': 'Geplant / Veröffentlicht', 'ag.stScheduled': 'Geplant', 'ag.stPublished': 'Veröffentlicht',
      'ag.reminded': 'Erinnerung gesendet',
      'ag.lang.en': 'English', 'ag.lang.ro': 'Română', 'ag.lang.el': 'Ελληνικά', 'ag.lang.fr': 'Français', 'ag.lang.de': 'Deutsch'
    }
  };
  Object.keys(SP).forEach(function (l) { AP.i18n.add(l, SP[l]); });

  // ---- tiny DOM helpers ------------------------------------------------------------
  function h(tag, attrs, kids) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k === 'text') el.textContent = String(v);
      else if (k === 'cls') el.className = v;
      else if (k === 'on') Object.keys(v).forEach(function (ev) { el.addEventListener(ev, v[ev]); });
      else if (k === 'value') el.value = v;
      else if (k === 'checked') el.checked = !!v;
      else el.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) { if (c != null) el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return el;
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }
  function fld(label, input) { return h('label', { cls: 'fld ag-fld' }, [h('span', { cls: 'k', text: t(label) }), input]); }
  function inp(attrs) { return h('input', Object.assign({ cls: 'inp' }, attrs || {})); }
  function btn(label, onClick, pri) { return h('button', { cls: 'btn ' + (pri ? 'pri' : 'ghost'), type: 'button', text: t(label), on: { click: onClick } }); }
  function sel(options, value) {
    var s = h('select', { cls: 'inp' });
    options.forEach(function (o) { var op = h('option', { value: o[0], text: o[1] }); if (String(o[0]) === String(value || '')) op.selected = true; s.appendChild(op); });
    return s;
  }
  function panel(title, sub) {
    var p = h('div', { cls: 'panel ag-panel' }, [h('h2', { text: t(title) })]);
    if (sub) p.appendChild(h('p', { cls: 'sub', text: sub }));
    return p;
  }
  function num(v, d) { var n = Number(v); return isFinite(n) ? n.toFixed(d == null ? 0 : d) : '—'; }
  function money(v, cur) { return v == null ? '—' : num(v, 2) + ' ' + (cur || ''); }
  function copy(text) { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text); }
  function when(ts) { if (!ts) return '—'; var d = new Date(typeof ts === 'number' ? ts * 1000 : ts); return isNaN(d) ? '—' : d.toLocaleString(AP.i18n.locale ? AP.i18n.locale() : undefined); }
  function table(head, rows) {
    var tb = h('table', { cls: 'memtab' }, [h('tr', {}, head.map(function (x) { return h('th', { text: x }); }))]);
    rows.forEach(function (r) { tb.appendChild(h('tr', {}, r.map(function (c) { return h('td', {}, [c == null ? '—' : (typeof c === 'object' ? c : String(c))]); }))); });
    return h('div', { cls: 'ag-scroll' }, [tb]);
  }

  var css = '.ag-scroll{overflow-x:auto;max-width:100%;position:relative}.ag-row{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin:10px 0}' +
    '.ag-row .ag-fld{flex:1 1 160px;min-width:0}.ag-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(160px,100%),1fr));gap:12px;margin:12px 0;align-items:end}' +
    '.ag-wide .inp,.ag-wide select,.ag-panel .inp,.ag-panel select{max-width:100%;min-width:0;box-sizing:border-box}.ag-row>*{max-width:100%;min-width:0}' +
    '.ag-badge{display:inline-block;font-family:var(--fm);font-size:10px;letter-spacing:.04em;text-transform:uppercase;border:1px solid var(--line);border-radius:999px;padding:2px 8px;margin:2px 4px 2px 0;color:var(--muted)}' +
    '.ag-badge.ok{color:var(--ok-ink);border-color:var(--ok);background:var(--ok-soft)}.ag-badge.bad{color:var(--bad);border-color:var(--bad-line);background:transparent}.ag-badge.acc{color:var(--accent2);border-color:var(--accent-line);background:var(--accent-soft)}.ag-badge:empty{display:none}' +
    '.ag-row:has(>strong){align-items:center;min-height:44px;margin:4px 0}.ag-row>strong{min-width:110px}' +
    '.ag-panel input[type=checkbox],.ag-wide input[type=checkbox]{accent-color:var(--accent);width:16px;height:16px;vertical-align:-3px}' +
    '.ag-panel input[type=color].inp{padding:5px 6px;cursor:pointer}' +
    '.ag-chart{width:100%;max-width:760px;height:auto;display:block;background:var(--tile);border:1px solid var(--line);border-radius:var(--r-tile);margin:6px 0 4px}' +
    '.ag-panel .stats{grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr))}' +
    '.ag-panel>h2~h2{margin-top:22px}.ag-panel>.stat-k{margin-top:16px}' +
    '.ag-list>div>strong{margin-right:8px}' +
    /* colour pickers (white-label settings): a full rounded swatch instead of a thin strip */
    '.ag-panel input[type=color].inp,[id^=ext-set-ag-] input[type=color].inp{height:40px;min-height:40px;padding:4px 5px;cursor:pointer}' +
    '.ag-panel input[type=color]::-webkit-color-swatch-wrapper,[id^=ext-set-ag-] input[type=color]::-webkit-color-swatch-wrapper{padding:0}' +
    '.ag-panel input[type=color]::-webkit-color-swatch,[id^=ext-set-ag-] input[type=color]::-webkit-color-swatch{border:0;border-radius:8px}' +
    '.ag-panel input[type=color]::-moz-color-swatch,[id^=ext-set-ag-] input[type=color]::-moz-color-swatch{border:0;border-radius:8px}' +
    '.ag-chart .ag-c-grid{stroke:var(--line)}.ag-chart .ag-c-s{stroke:var(--accent2)}.ag-chart .ag-c-c{stroke:var(--clay)}' +
    '.ag-chart .ag-c-ax{fill:var(--muted)}.ag-chart .ag-c-ls{fill:var(--accent2)}.ag-chart .ag-c-lc{fill:var(--warn-ink)}' +
    '.ag-key{font-family:var(--fm);font-size:12px;word-break:break-all;background:var(--accent-soft);border:1px solid var(--accent-line);color:var(--ink);padding:10px 12px;border-radius:12px;margin:8px 0}' +
    '.ag-panel{max-width:960px}.ag-list>div{border-top:1px solid var(--line);padding:10px 0}.ag-list>div:first-child{border-top:0}' +
    '.ag-mono{font-family:var(--fm);font-size:11px;color:var(--muted)}.ag-wide>*{max-width:none}' +
    '@media (max-width:480px){.ag-panel{padding:16px 14px}.ag-row .ag-fld{flex-basis:100%}' +
    '.ag-chart text{font-size:20px}}';   /* the SVG scales down on phones: larger user units keep labels ~10px */
  document.head.appendChild(h('style', { text: css }));

  // ---- shared data -----------------------------------------------------------------
  function brandsList() { return AP.api('/brands', { quiet: true }).then(function (b) { return Array.isArray(b) ? b : (b && b.brands) || []; }).catch(function () { return []; }); }

  // ======================================================================== Clients
  // pipeline strip, "how it works" card and the contact editor (theme tokens only)
  var cssPipe = '.ag-how ol{margin:6px 0 0;padding-left:22px}.ag-how li{margin:6px 0;line-height:1.45}.ag-how li::marker{font-family:var(--fm);color:var(--accent2)}' +
    '.ag-pipe{display:flex;flex-wrap:wrap;align-items:center;gap:4px 2px;margin:6px 0}.ag-arrow{color:var(--muted);font-size:11px;margin:0 2px}' +
    '.ag-step{display:inline-block;font-family:var(--fm);font-size:10px;letter-spacing:.03em;text-transform:uppercase;border:1px solid var(--line);border-radius:999px;padding:2px 8px;color:var(--muted);max-width:100%;overflow-wrap:anywhere}' +
    '.ag-step.done{color:var(--ok-ink);border-color:var(--ok);background:var(--ok-soft)}.ag-step.now{color:var(--accent2);border-color:var(--accent-line);background:var(--accent-soft)}' +
    '.ag-step.bad{color:var(--bad);border-color:var(--bad-line)}.ag-contact[hidden]{display:none}.ag-pipe .ag-mono{flex-basis:100%}';
  document.head.appendChild(h('style', { text: cssPipe }));
  var LANGS = ['en', 'ro', 'el', 'fr', 'de'];
  function langSel(v) { return sel(LANGS.map(function (l) { return [l, t('ag.lang.' + l)]; }), v || 'en'); }

  function renderClients(host) {
    clear(host); host.classList.add('ag-wide');
    var how = panel('ag.howTitle'), cp = panel('ag.clients'), ap = panel('ag.approvals');
    how.classList.add('ag-how');
    how.appendChild(h('ol', {}, [1, 2, 3, 4, 5].map(function (i) { return h('li', { text: t('ag.how' + i) }); })));
    host.appendChild(how); host.appendChild(cp); host.appendChild(ap);
    Promise.all([AP.api('/agency/clients', { quiet: true }).catch(function (e) { return { error: e }; }), brandsList()]).then(function (res) {
      var data = res[0], brands = res[1];
      if (data.error || !data.enabled) { cp.appendChild(h('p', { cls: 'sub', text: t('ag.agencyOnly') })); }
      else drawClients(cp, data.clients || [], brands);
    });
    drawApprovals(ap, '');
  }

  function drawClients(cp, clients, brands) {
    var name = inp({ placeholder: t('ag.name'), maxlength: 120 });
    var cname = inp({ placeholder: t('ag.contactName'), maxlength: 80, autocomplete: 'off' });
    var cmail = inp({ type: 'email', placeholder: t('ag.contactEmail'), maxlength: 254, autocomplete: 'off' });
    var clang = langSel('en');
    var req = h('input', { type: 'checkbox' });
    cp.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.newClient', name), fld('ag.contactName', cname),
      fld('ag.contactEmail', cmail), fld('ag.lang', clang),
      h('label', { cls: 'ag-mono' }, [req, ' ' + t('ag.needsApproval')]),
      btn('ag.add', function () {
        AP.api('/agency/clients', { method: 'POST', body: { name: name.value, requireApproval: req.checked, contactName: cname.value,
          contactEmail: cmail.value, contactLang: clang.value } })
          .then(function () { AP.toast(t('ag.saved')); renderClients(cp.parentNode); }).catch(function () {});
      }, true)]));
    var month = inp({ type: 'month', value: new Date().toISOString().slice(0, 7) });
    cp.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.month', month),
      btn('ag.usageCsv', function () {
        var m = /^\d{4}-\d{2}$/.test(month.value) ? month.value : '';
        window.location.assign('/agency/usage.csv' + (m ? '?month=' + encodeURIComponent(m) : ''));
      })]));
    var list = h('div', { cls: 'ag-list' });
    if (!clients.length) list.appendChild(h('p', { cls: 'empty', text: t('ag.none') }));
    clients.forEach(function (c) {
      var chips = h('div', {}, (c.brands || []).map(function (b) {
        return h('button', { cls: 'chip on', type: 'button', title: t('ag.remove'), 'aria-label': t('ag.remove') + ': ' + b, text: b + ' ×', on: { click: function () {
          AP.api('/agency/clients/' + encodeURIComponent(c.id) + '/brands/' + encodeURIComponent(b), { method: 'DELETE' })
            .then(function () { renderClients(document.getElementById('view-ext-ag-clients')); });
        } } });
      }));
      var pick = sel([['', t('ag.addBrand')]].concat(brands.map(function (b) { return [b.slug, b.name || b.slug]; })), '');
      pick.addEventListener('change', function () {
        if (!pick.value) return;
        AP.api('/agency/clients/' + encodeURIComponent(c.id) + '/brands', { method: 'POST', body: { brand: pick.value } })
          .then(function () { renderClients(document.getElementById('view-ext-ag-clients')); });
      });
      // the contact who receives review emails: shown as text, edited in a row that unfolds
      var contact = c.contactEmail
        ? h('span', { cls: 'ag-mono', text: (c.contactName ? c.contactName + ' · ' : '') + c.contactEmail + ' · ' + t('ag.lang.' + (LANGS.indexOf(c.contactLang) >= 0 ? c.contactLang : 'en')) })
        : h('span', { cls: 'ag-mono', text: t('ag.contactNone') });
      var en = inp({ value: c.contactName || '', placeholder: t('ag.contactName'), maxlength: 80, autocomplete: 'off' });
      var ee = inp({ type: 'email', value: c.contactEmail || '', placeholder: t('ag.contactEmail'), maxlength: 254, autocomplete: 'off' });
      var el = langSel(c.contactLang);
      var edit = h('div', { cls: 'ag-row ag-contact', hidden: true }, [fld('ag.contactName', en), fld('ag.contactEmail', ee), fld('ag.lang', el),
        btn('ag.save', function () {
          AP.api('/agency/clients/' + encodeURIComponent(c.id), { method: 'PUT', body: { contactName: en.value, contactEmail: ee.value, contactLang: el.value } })
            .then(function () { AP.toast(t('ag.saved')); renderClients(document.getElementById('view-ext-ag-clients')); }).catch(function () {});
        }, true)]);
      list.appendChild(h('div', {}, [
        h('strong', { text: c.name }), ' ',
        c.requireApproval ? h('span', { cls: 'ag-badge acc', text: t('ag.needsApproval') }) : null,
        h('div', { cls: 'ag-row' }, [contact, btn('ag.editContact', function () { edit.hidden = !edit.hidden; })]),
        edit,
        h('div', { cls: 'ag-row' }, [chips, pick])]));
    });
    cp.appendChild(list);
  }

  var STATUS = { pending: 'ag.pending', approved: 'ag.approved', changes_requested: 'ag.changes', canceled: 'ag.canceled' };
  function drawApprovals(ap, status) {
    var box = ap.querySelector('.ag-box') || ap.appendChild(h('div', { cls: 'ag-box' }));
    clear(box);
    var filter = sel([['', t('ag.all')], ['pending', t('ag.pending')], ['approved', t('ag.approved')],
      ['changes_requested', t('ag.changes')], ['canceled', t('ag.canceled')]], status);
    filter.addEventListener('change', function () { drawApprovals(ap, filter.value); });
    box.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.status', filter)]));
    AP.api('/approvals' + (status ? '?status=' + encodeURIComponent(status) : ''), { quiet: true }).then(function (d) {
      var rows = (d && d.approvals) || [];
      if (!rows.length) { box.appendChild(h('p', { cls: 'empty', text: t('ag.none') })); return; }
      var list = h('div', { cls: 'ag-list' });
      rows.forEach(function (a) {
        var acts = h('div', { cls: 'ag-row' }, [
          btn('ag.copyLink', function () {
            AP.api('/approvals/' + encodeURIComponent(a.id) + '/links', { method: 'POST', body: { label: a.brand } })
              .then(function (l) { if (l && l.url) { copy(l.url); AP.toast(t('ag.linkReady')); } });
          })]);
        if (a.status === 'pending') {
          acts.appendChild(btn('ag.sendReview', function () {
            AP.api('/approvals/' + encodeURIComponent(a.id) + '/send', { method: 'POST', body: {} })
              .then(function () { AP.toast(t('ag.sentOk')); drawApprovals(ap, status); }).catch(function () {});
          }, true));
          acts.appendChild(btn('ag.approve', function () { decide(a.id, 'approve'); }));
          acts.appendChild(btn('ag.requestChanges', function () { decide(a.id, 'request_changes'); }));
        }
        list.appendChild(h('div', {}, [h('strong', { text: a.title || a.id }), ' ',
          h('span', { cls: 'ag-badge' + (a.status === 'approved' ? ' ok' : a.status === 'changes_requested' ? ' bad' : ''), text: t(STATUS[a.status] || a.status) }),
          h('span', { cls: 'ag-mono', text: ' ' + (a.brand || '') + ' · v' + (a.version || 1) + ' · ' + (a.items || 0) + ' · ' + when(a.createdAt) }),
          pipe(a), acts]));
      });
      box.appendChild(list);
    }).catch(function () {});
    function decide(id, d) {
      AP.api('/approvals/' + encodeURIComponent(id) + '/decision', { method: 'POST', body: { decision: d } })
        .then(function () { AP.toast(t('ag.saved')); drawApprovals(ap, status); });
    }
    // Draft -> Sent (date, to) -> Viewed -> Approved / Changes requested -> Scheduled / Published
    function step(label, state) { return h('span', { cls: 'ag-step' + (state ? ' ' + state : ''), text: label }); }
    function pipe(a) {
      var steps = [step(t('ag.stDraft'), 'done')];
      steps.push(a.sentAt ? step(t('ag.stSent') + ' · ' + when(a.sentAt) + (a.sentTo ? ' · ' + a.sentTo : ''), 'done')
                          : step(t('ag.stSent'), a.status === 'pending' ? 'now' : ''));
      steps.push(a.viewedAt ? step(t('ag.stViewed') + ' · ' + when(a.viewedAt), 'done') : step(t('ag.stViewed'), ''));
      if (a.status === 'approved') steps.push(step(t('ag.approved') + (a.decidedAt ? ' · ' + when(a.decidedAt) : ''), 'done'));
      else if (a.status === 'changes_requested') steps.push(step(t('ag.changes') + (a.decidedAt ? ' · ' + when(a.decidedAt) : ''), 'bad'));
      else if (a.status === 'canceled') steps.push(step(t('ag.canceled'), 'bad'));
      else steps.push(step(t('ag.stDecision'), a.sentAt ? 'now' : ''));
      if (a.publishState === 'published') steps.push(step(t('ag.stPublished'), 'done'));
      else if (a.publishState === 'scheduled') steps.push(step(t('ag.stScheduled'), 'done'));
      else steps.push(step(t('ag.stQueue'), ''));
      var row = h('div', { cls: 'ag-pipe' });
      steps.forEach(function (st, i) { if (i) row.appendChild(h('span', { cls: 'ag-arrow', text: '→', 'aria-hidden': 'true' })); row.appendChild(st); });
      if (a.remindedAt) row.appendChild(h('span', { cls: 'ag-mono', text: t('ag.reminded') + ' · ' + when(a.remindedAt) }));
      return row;
    }
  }

  // ===================================================================== Ads & analytics
  function renderAds(host) {
    clear(host); host.classList.add('ag-wide');
    // "where will the data come from?" — the intro card's strings live with the view that owns them
    var INTRO = {
      en: {
        'ag.adsIntro.title': 'Where the data comes from',
        'ag.adsIntro.source': 'The figures come from the ad account you connect under Settings → Ad accounts & spend caps (Meta today; other networks follow). Campaigns created here run on your own ad account, with your own credentials.',
        'ag.adsIntro.sync': 'Insights are pulled automatically several times a day — hourly while a campaign is active — one row per ad and day: impressions, reach, frequency, clicks, spend, conversions, revenue.',
        'ag.adsIntro.fatigue': 'The fatigue detector flags an ad when its 7-day frequency gets too high, its click-through rate of the last three days drops against the earlier days, or its cost per conversion rises.',
        'ag.adsIntro.loop': 'Fresh variants: when an ad fatigues, the loop writes new copy from the campaign’s winner (same image and CTA). In Ask mode they wait for your approval; in Autopilot they replace the tired ad on their own; Off only reports.',
        'ag.adsIntro.caps': 'Nothing spends without spend caps and a password confirmation: campaigns are created paused.',
        'ag.adsIntro.connect': 'Connect an ad account',
        'ag.adsIntro.waiting': 'Connected — figures appear after the first campaign has run and the first sync has come in.'
      },
      ro: {
        'ag.adsIntro.title': 'De unde vin datele',
        'ag.adsIntro.source': 'Cifrele vin din contul de reclame pe care îl conectezi în Setări → Conturi de reclame și plafoane de cheltuieli (Meta deocamdată; urmează alte rețele). Campaniile create aici rulează pe contul tău de reclame, cu acreditările tale.',
        'ag.adsIntro.sync': 'Datele se preiau automat de câteva ori pe zi — din oră în oră cât o campanie e activă — un rând pe reclamă și zi: afișări, acoperire, frecvență, clicuri, cheltuieli, conversii, venit.',
        'ag.adsIntro.fatigue': 'Detectorul de oboseală semnalează o reclamă când frecvența pe 7 zile crește prea mult, rata de clic din ultimele trei zile scade față de zilele dinainte sau costul pe conversie urcă.',
        'ag.adsIntro.loop': 'Variante noi: când o reclamă obosește, bucla scrie text nou pornind de la câștigătorul campaniei (aceeași imagine și același CTA). În modul Întreabă așteaptă aprobarea ta; în Autopilot înlocuiesc singure reclama obosită; Oprit doar raportează.',
        'ag.adsIntro.caps': 'Nimic nu se cheltuiește fără plafoane și fără confirmare cu parola: campaniile se creează în pauză.',
        'ag.adsIntro.connect': 'Conectează un cont de reclame',
        'ag.adsIntro.waiting': 'Conectat — cifrele apar după ce prima campanie a rulat și a venit prima sincronizare.'
      },
      el: {
        'ag.adsIntro.title': 'Από πού προέρχονται τα δεδομένα',
        'ag.adsIntro.source': 'Τα στοιχεία προέρχονται από τον διαφημιστικό λογαριασμό που συνδέετε στις Ρυθμίσεις → Διαφημιστικοί λογαριασμοί & όρια δαπανών (Meta προς το παρόν· ακολουθούν άλλα δίκτυα). Οι καμπάνιες που δημιουργούνται εδώ τρέχουν στον δικό σας διαφημιστικό λογαριασμό, με τα δικά σας διαπιστευτήρια.',
        'ag.adsIntro.sync': 'Τα δεδομένα αντλούνται αυτόματα αρκετές φορές την ημέρα — κάθε ώρα όσο μια καμπάνια είναι ενεργή — μία γραμμή ανά διαφήμιση και ημέρα: εμφανίσεις, απήχηση, συχνότητα, κλικ, δαπάνη, μετατροπές, έσοδα.',
        'ag.adsIntro.fatigue': 'Ο ανιχνευτής κόπωσης επισημαίνει μια διαφήμιση όταν η συχνότητα 7 ημερών ανεβαίνει υπερβολικά, το ποσοστό κλικ των τριών τελευταίων ημερών πέφτει σε σχέση με τις προηγούμενες ή το κόστος ανά μετατροπή αυξάνεται.',
        'ag.adsIntro.loop': 'Νέες παραλλαγές: όταν μια διαφήμιση κουράζεται, ο κύκλος γράφει νέο κείμενο από τη νικήτρια διαφήμιση της καμπάνιας (ίδια εικόνα και CTA). Στη λειτουργία Ερώτηση περιμένουν την έγκρισή σας· στον Αυτόματο πιλότο αντικαθιστούν μόνες τους την κουρασμένη διαφήμιση· Ανενεργό μόνο αναφέρει.',
        'ag.adsIntro.caps': 'Τίποτα δεν δαπανάται χωρίς όρια δαπανών και επιβεβαίωση με κωδικό: οι καμπάνιες δημιουργούνται σε παύση.',
        'ag.adsIntro.connect': 'Σύνδεση διαφημιστικού λογαριασμού',
        'ag.adsIntro.waiting': 'Συνδεδεμένο — τα στοιχεία εμφανίζονται αφού τρέξει η πρώτη καμπάνια και έρθει ο πρώτος συγχρονισμός.'
      },
      fr: {
        'ag.adsIntro.title': 'D’où viennent les données',
        'ag.adsIntro.source': 'Les chiffres proviennent du compte publicitaire que vous connectez dans Paramètres → Comptes publicitaires et plafonds de dépenses (Meta aujourd’hui ; d’autres réseaux suivront). Les campagnes créées ici tournent sur votre propre compte publicitaire, avec vos propres identifiants.',
        'ag.adsIntro.sync': 'Les données sont récupérées automatiquement plusieurs fois par jour — toutes les heures tant qu’une campagne est active — une ligne par publicité et par jour : impressions, couverture, répétition, clics, dépenses, conversions, revenus.',
        'ag.adsIntro.fatigue': 'Le détecteur de fatigue signale une publicité lorsque sa répétition sur 7 jours devient trop élevée, que son taux de clics des trois derniers jours baisse par rapport aux jours précédents ou que son coût par conversion augmente.',
        'ag.adsIntro.loop': 'Variantes fraîches : quand une publicité fatigue, la boucle écrit un nouveau texte à partir de la gagnante de la campagne (même image, même CTA). En mode Demander, elles attendent votre validation ; en Autopilote, elles remplacent d’elles-mêmes la publicité fatiguée ; Désactivé se contente de signaler.',
        'ag.adsIntro.caps': 'Rien n’est dépensé sans plafonds de dépenses ni confirmation par mot de passe : les campagnes sont créées en pause.',
        'ag.adsIntro.connect': 'Connecter un compte publicitaire',
        'ag.adsIntro.waiting': 'Connecté — les chiffres apparaissent après la première campagne et la première synchronisation.'
      },
      de: {
        'ag.adsIntro.title': 'Woher die Daten kommen',
        'ag.adsIntro.source': 'Die Zahlen stammen aus dem Werbekonto, das Sie unter Einstellungen → Werbekonten & Ausgabenlimits verbinden (derzeit Meta; weitere Netzwerke folgen). Hier erstellte Kampagnen laufen auf Ihrem eigenen Werbekonto mit Ihren eigenen Zugangsdaten.',
        'ag.adsIntro.sync': 'Die Insights werden automatisch mehrmals täglich abgerufen — stündlich, solange eine Kampagne aktiv ist — eine Zeile pro Anzeige und Tag: Impressionen, Reichweite, Frequenz, Klicks, Ausgaben, Conversions, Umsatz.',
        'ag.adsIntro.fatigue': 'Der Ermüdungsdetektor markiert eine Anzeige, wenn ihre 7-Tage-Frequenz zu hoch wird, ihre Klickrate der letzten drei Tage gegenüber den Vortagen fällt oder ihre Kosten pro Conversion steigen.',
        'ag.adsIntro.loop': 'Frische Varianten: Ermüdet eine Anzeige, schreibt die Schleife neuen Text auf Basis des Gewinners der Kampagne (gleiches Bild, gleicher CTA). Im Modus Fragen warten sie auf Ihre Freigabe; im Autopilot ersetzen sie die müde Anzeige selbst; Aus meldet nur.',
        'ag.adsIntro.caps': 'Ohne Ausgabenlimits und Passwortbestätigung wird nichts ausgegeben: Kampagnen werden pausiert erstellt.',
        'ag.adsIntro.connect': 'Werbekonto verbinden',
        'ag.adsIntro.waiting': 'Verbunden — Zahlen erscheinen, sobald die erste Kampagne gelaufen ist und der erste Abruf vorliegt.'
      }
    };
    if (!renderAds.i18nDone) { renderAds.i18nDone = true; Object.keys(INTRO).forEach(function (l) { AP.i18n.add(l, INTRO[l]); }); }
    var ip = panel('ag.adsIntro.title');
    ['ag.adsIntro.source', 'ag.adsIntro.sync', 'ag.adsIntro.fatigue', 'ag.adsIntro.loop', 'ag.adsIntro.caps'].forEach(function (k) {
      ip.appendChild(h('p', { cls: 'sub', text: t(k) }));
    });
    var act = h('div', { cls: 'ag-row' });
    ip.appendChild(act);
    // no ad account yet: the way to Settings → Ad accounts; connected but no figures: say what to wait for
    function introAction(a, r) {
      var connected = ((a && a.networks) || []).some(function (n) { return n.connection; });
      if (!connected) {
        var go = h('a', { cls: 'btn pri', href: '#settings', text: t('ag.adsIntro.connect') });
        go.addEventListener('click', function () {
          setTimeout(function () { var p = document.getElementById('ext-set-ag-adaccounts'); if (p && p.scrollIntoView) p.scrollIntoView({ block: 'start' }); }, 250);
        });
        act.appendChild(go);
      } else if (!Object.keys((r && r.totals) || {}).length) act.appendChild(h('p', { cls: 'sub', text: t('ag.adsIntro.waiting') }));
    }
    var accounts = AP.api('/ads/accounts', { quiet: true }).catch(function () { return null; });
    var rp = panel('ag.ads'), lp = panel('ag.launch'), cp = panel('ag.campaigns');
    host.appendChild(ip); host.appendChild(rp); host.appendChild(cp); host.appendChild(lp);
    AP.api('/ads/report', { quiet: true })
      .then(function (r) { drawReport(rp, r || {}); drawCampaigns(cp, (r && r.campaigns) || []); return accounts.then(function (a) { introAction(a, r); }); })
      .catch(function (e) { rp.appendChild(h('p', { cls: 'sub', text: e.message })); accounts.then(function (a) { introAction(a, null); }); });
    brandsList().then(function (b) { drawLaunch(lp, b); });
  }

  function drawReport(rp, r) {
    var totals = r.totals || {};
    var curs = Object.keys(totals);
    var grid = h('div', { cls: 'stats' });
    curs.forEach(function (c) {
      var x = totals[c];
      var ctr = x.impressions ? (100 * x.clicks / x.impressions) : 0;
      [['ag.spend', money(x.spend, c)], ['ag.impr', num(x.impressions)], ['ag.ctr', num(ctr, 2) + '%'],
       ['ag.conv', num(x.conversions, 1)], ['ag.roas', x.spend ? num(x.revenue / x.spend, 2) + '×' : '—']].forEach(function (k) {
        grid.appendChild(h('div', { cls: 'stat' }, [h('div', { cls: 'stat-k', text: t(k[0]) }), h('div', { cls: 'stat-v', text: k[1] })]));
      });
    });
    if (!curs.length) rp.appendChild(h('p', { cls: 'empty', text: t('ag.none') }));
    rp.appendChild(grid);
    if ((r.series || []).length) { rp.appendChild(h('div', { cls: 'stat-k', text: t('ag.daily') })); rp.appendChild(chart(r.series)); }
    var cr = (r.creatives || []).slice(0, 50);
    if (cr.length) {
      rp.appendChild(h('h2', { text: t('ag.creatives') }));
      rp.appendChild(table([t('ag.headline'), t('ag.status'), t('ag.impr'), t('ag.ctr'), t('ag.spend'), 'CPA', t('ag.fatigue')],
        cr.map(function (c) {
          var m = c.metrics || {};
          var fat = h('span', {}, (c.fatigue || []).map(function (f) { return h('span', { cls: 'ag-badge bad', text: f.replace('_', ' ') }); }));
          return [c.headline || c.adId, c.status, num(m.impressions), num(100 * (m.ctr || 0), 2) + '%', money(m.spend, c.currency),
            m.cpa == null ? '—' : money(m.cpa, c.currency), fat];
        })));
    }
  }

  // two-series line chart (spend left axis, clicks right axis) as SVG built with DOM calls
  function chart(series) {
    var NS = 'http://www.w3.org/2000/svg', W = 640, H = 220, P = 34;
    var cur = series[0].currency, pts = series.filter(function (s) { return s.currency === cur; });
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('class', 'ag-chart'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', t('ag.daily'));
    function el(n, a) { var e = document.createElementNS(NS, n); Object.keys(a).forEach(function (k) { e.setAttribute(k, a[k]); }); svg.appendChild(e); return e; }
    var maxS = Math.max.apply(null, pts.map(function (p) { return p.spend; }).concat([1]));
    var maxC = Math.max.apply(null, pts.map(function (p) { return p.clicks; }).concat([1]));
    var n = Math.max(pts.length - 1, 1);
    for (var g = 0; g <= 4; g++) { var y = P + (H - 2 * P) * g / 4; el('line', { x1: P, x2: W - P, y1: y, y2: y, stroke: 'rgba(127,140,160,.28)', 'stroke-width': 1, 'class': 'ag-c-grid' }); }
    function line(key, max, color, dash, cls) {
      var d = pts.map(function (p, i) { var x = P + (W - 2 * P) * i / n, y = H - P - (H - 2 * P) * (p[key] / max); return (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1); }).join(' ');
      el('path', { d: d, fill: 'none', stroke: color, 'stroke-width': 2.5, 'stroke-dasharray': dash || 'none', 'stroke-linejoin': 'round', 'class': cls });
    }
    line('spend', maxS, '#0E7D9C', null, 'ag-c-s'); line('clicks', maxC, '#C2905A', '6 4', 'ag-c-c');
    [[pts[0], 'start'], [pts[pts.length - 1], 'end']].forEach(function (q, i) {
      var tx = el('text', { x: i ? W - P : P, y: H - 10, 'font-size': 11, fill: '#5C6473', 'text-anchor': q[1], 'font-family': 'Space Mono, monospace', 'class': 'ag-c-ax' });
      tx.textContent = q[0].date.slice(5);
    });
    var l1 = el('text', { x: P, y: 18, 'font-size': 11, fill: '#0E7D9C', 'font-family': 'Space Mono, monospace', 'class': 'ag-c-ls' }); l1.textContent = t('ag.spend') + ' (' + cur + ') max ' + num(maxS, 2);
    var l2 = el('text', { x: W - P, y: 18, 'font-size': 11, fill: '#A0703A', 'text-anchor': 'end', 'font-family': 'Space Mono, monospace', 'class': 'ag-c-lc' }); l2.textContent = t('ag.clicks') + ' max ' + num(maxC);
    return svg;
  }

  function askPassword(cb) {
    var pw = inp({ type: 'password', autocomplete: 'current-password' });
    var wrap = h('div', { cls: 'ag-row' }, [fld('ag.password', pw), btn('ag.activate', function () { var v = pw.value; wrap.remove(); cb(v); }, true)]);
    return wrap;
  }

  function drawCampaigns(cp, rows) {
    if (!rows.length) { cp.appendChild(h('p', { cls: 'empty', text: t('ag.none') })); return; }
    var list = h('div', { cls: 'ag-list' });
    rows.forEach(function (c) {
      var line = h('div', {});
      var acts = h('div', { cls: 'ag-row' });
      function reload() { renderAds(document.getElementById('view-ext-ag-ads')); }
      if (c.status !== 'active') acts.appendChild(btn('ag.activate', function () {
        line.appendChild(h('p', { cls: 'sub', text: t('ag.passwordPrompt') }));
        line.appendChild(askPassword(function (pw) {
          AP.api('/ads/campaigns/' + encodeURIComponent(c.id) + '/activate', { method: 'POST', body: { password: pw } }).then(reload);
        }));
      }, true));
      else acts.appendChild(btn('ag.pause', function () { AP.api('/ads/campaigns/' + encodeURIComponent(c.id) + '/pause', { method: 'POST' }).then(reload); }));
      acts.appendChild(btn('ag.sync', function () { AP.api('/ads/campaigns/' + encodeURIComponent(c.id) + '/sync', { method: 'POST' }).then(reload); }));
      var tot = c.totals || {};
      line.appendChild(h('strong', { text: (c.brand || '') + ' · ' + (c.objective || '') }));
      line.appendChild(h('span', { cls: 'ag-badge' + (c.status === 'active' ? ' ok' : ''), text: c.status }));
      (c.fatigue || []).forEach(function (f) { line.appendChild(h('span', { cls: 'ag-badge bad', text: f.replace('_', ' ') })); });
      line.appendChild(h('div', { cls: 'ag-mono', text: money(c.dailyBudget, c.currency) + '/day · ' + t('ag.spend') + ' ' + money(tot.spend, c.currency) + ' · ' + (c.platform || '') + ' ' + (c.externalId || '') }));
      line.appendChild(acts);
      list.appendChild(line);
    });
    cp.appendChild(list);
  }

  function drawLaunch(lp, brands) {
    var brand = sel(brands.map(function (b) { return [b.slug, b.name || b.slug]; }), '');
    var obj = sel([['traffic', 'traffic'], ['awareness', 'awareness'], ['engagement', 'engagement'], ['leads', 'leads'], ['sales', 'sales']], 'traffic');
    var budget = inp({ type: 'number', min: '1', step: '0.01', value: '10' });
    var countries = inp({ placeholder: 'RO, DE', maxlength: 200 });
    var landing = inp({ type: 'url', placeholder: 'https://', maxlength: 2048 });
    var head = inp({ maxlength: 255 }), prim = h('textarea', { cls: 'inp', rows: '3', maxlength: 2000 }), img = inp({ maxlength: 128 });
    var out = h('div', {});
    lp.appendChild(h('div', { cls: 'ag-grid' }, [fld('ag.brand', brand), fld('ag.objective', obj), fld('ag.budget', budget),
      fld('ag.countries', countries), fld('ag.landing', landing), fld('ag.headline', head), fld('ag.primary', prim), fld('ag.imageId', img)]));
    lp.appendChild(h('div', { cls: 'ag-row' }, [btn('ag.preview', function () {
      var body = { brand: brand.value, objective: obj.value, daily_budget: Number(budget.value), platforms: ['meta'],
        countries: countries.value.split(/[\s,;]+/).filter(Boolean), landing_url: landing.value,
        ads: [{ headline: head.value, primary_text: prim.value, image_id: img.value || undefined }] };
      AP.api('/ads/launch/preview', { method: 'POST', body: body }).then(function (pv) { drawPreview(out, pv); });
    }, true)]));
    lp.appendChild(out);
  }

  function drawPreview(out, pv) {
    clear(out);
    var s = pv.summary || {};
    out.appendChild(h('p', { cls: 'ag-mono', text: [s.brand, s.objective, money(s.daily_budget, s.currency) + '/day', (s.countries || []).join(' '), s.starts].join(' · ') }));
    if (!pv.ready) {
      out.appendChild(h('h2', { text: t('ag.problems') }));
      out.appendChild(h('ul', {}, (pv.problems || []).map(function (p) { return h('li', { text: p }); })));
      return;
    }
    var phrase = inp({ placeholder: pv.phrase, autocomplete: 'off' }), pw = inp({ type: 'password', autocomplete: 'current-password' });
    out.appendChild(h('p', { cls: 'ag-key', text: pv.phrase }));
    out.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.typePhrase', phrase), fld('ag.password', pw),
      btn('ag.confirmLaunch', function () {
        AP.api('/ads/launch/confirm', { method: 'POST', body: { intent_id: pv.intent_id, phrase: phrase.value, password: pw.value } })
          .then(function (r) {
            var bad = ((r && r.results) || []).filter(function (x) { return !x.ok; });
            if (bad.length) AP.toast(bad.map(function (x) { return x.platform + ': ' + x.error; }).join(' · '), true);
            else { AP.toast(t('ag.launched')); renderAds(document.getElementById('view-ext-ag-ads')); }
          });
      }, true)]));
  }

  AP.registerView({ id: 'ag-clients', label: 'ag.clients', icon: 'users', order: 60, render: renderClients });
  AP.registerView({ id: 'ag-ads', label: 'ag.ads', icon: 'chart', order: 61, render: renderAds });

  // ===================================================================== Settings panels
  AP.registerSettingsPanel({ id: 'ag-adaccounts', title: 'ag.adAccounts', order: 60, render: renderAdAccounts });
  function renderAdAccounts(el) {
    clear(el);
    Promise.all([AP.api('/ads/accounts', { quiet: true }), AP.api('/ads/settings', { quiet: true })]).then(function (r) {
      var nets = (r[0] && r[0].networks) || [], st = r[1] || {};
      nets.forEach(function (n) {
        var c = n.connection;
        var row = h('div', { cls: 'ag-row' }, [h('strong', { text: n.display }),
          h('span', { cls: 'ag-badge' + (c && c.ready ? ' ok' : ''), text: c ? t('ag.connected') : (!n.available ? t('ag.notAvailable') : (!n.in_plan ? t('ag.notInPlan') : '')) })]);
        if (n.available && n.in_plan && n.connect) row.appendChild(h('a', { cls: 'btn ghost', href: n.connect, text: t('ag.connect') }));
        if (c) row.appendChild(btn('ag.disconnect', function () { AP.api('/ads/accounts/' + encodeURIComponent(n.network), { method: 'DELETE' }).then(function () { _rerender(el); }); }));
        el.appendChild(row);
        if (c && n.network === 'meta') {
          var sl = c.selected || {};
          var acct = sel([['', '—']].concat((c.adAccounts || []).map(function (a) { return [a.id, a.name + ' (' + (a.currency || '') + ')']; })), sl.ad_account_id);
          var page = sel([['', '—']].concat((c.pages || []).map(function (p) { return [p.id, p.name]; })), sl.page_id);
          var pix = sel([['', '—']].concat((c.pixels || []).map(function (p) { return [p.id, p.name || p.id]; })), sl.pixel_id);
          el.appendChild(h('div', { cls: 'ag-grid' }, [fld('ag.adAccount', acct), fld('ag.page', page), fld('ag.pixel', pix)]));
          el.appendChild(btn('ag.save', function () {
            AP.api('/ads/accounts/meta', { method: 'PUT', body: { ad_account_id: acct.value, page_id: page.value, pixel_id: pix.value } })
              .then(function () { AP.toast(t('ag.saved')); _rerender(el); });
          }, true));
        }
      });
      var cur = inp({ maxlength: 3, value: st.currency || '', placeholder: 'EUR' });
      var c1 = inp({ type: 'number', min: '0', step: '0.01', value: st.maxDailyPerLaunch == null ? '' : st.maxDailyPerLaunch });
      var c2 = inp({ type: 'number', min: '0', step: '0.01', value: st.maxDailyTotal == null ? '' : st.maxDailyTotal });
      var c3 = inp({ type: 'number', min: '0', step: '0.01', value: st.maxMonthly == null ? '' : st.maxMonthly });
      var mode = sel([['off', t('ag.modeOff')], ['ask', t('ag.modeAsk')], ['auto', t('ag.modeAuto')]], st.mode || 'off');
      var pw = inp({ type: 'password', autocomplete: 'current-password', placeholder: t('ag.password') });
      el.appendChild(h('div', { cls: 'ag-grid' }, [fld('ag.currency', cur), fld('ag.capLaunch', c1), fld('ag.capDay', c2), fld('ag.capMonth', c3), fld('ag.mode', mode), fld('ag.password', pw)]));
      el.appendChild(btn('ag.save', function () {
        var body = { currency: cur.value.toUpperCase(), maxDailyPerLaunch: c1.value === '' ? null : Number(c1.value),
          maxDailyTotal: c2.value === '' ? null : Number(c2.value), maxMonthly: c3.value === '' ? null : Number(c3.value), mode: mode.value };
        if (mode.value === 'auto' && st.mode !== 'auto') body.password = pw.value;
        if (mode.value === st.mode) delete body.mode;
        AP.api('/ads/settings', { method: 'PUT', body: body }).then(function () { AP.toast(t('ag.saved')); _rerender(el); });
      }, true));
    }).catch(function () {});
  }

  AP.registerSettingsPanel({ id: 'ag-whitelabel', title: 'ag.whitelabel', order: 61, render: renderWhitelabel });
  function renderWhitelabel(el) {
    clear(el);
    AP.api('/agency/whitelabel', { quiet: true }).then(function (w) {
      w = w || {}; var b = w.branding || {};
      var name = inp({ maxlength: 80, value: b.name || '' }), acc = inp({ type: 'color', value: /^#[0-9a-fA-F]{6}$/.test(b.accent || '') ? b.accent : '#0E7D9C' });
      var ink = inp({ type: 'color', value: /^#[0-9a-fA-F]{6}$/.test(b.ink || '') ? b.ink : '#13172A' });
      var logo = inp({ maxlength: 128, value: b.logoId || '' }), sup = inp({ type: 'email', maxlength: 200, value: b.supportEmail || '' });
      var hide = h('input', { type: 'checkbox', checked: !!b.hidePoweredBy });
      el.appendChild(h('div', { cls: 'ag-grid' }, [fld('ag.wlName', name), fld('ag.accent', acc), fld('ag.ink', ink), fld('ag.logoId', logo), fld('ag.support', sup)]));
      el.appendChild(h('label', { cls: 'ag-mono' }, [hide, ' ' + t('ag.hidePowered')]));
      el.appendChild(h('div', { cls: 'ag-row' }, [btn('ag.save', function () {
        AP.api('/agency/whitelabel', { method: 'PUT', body: { name: name.value, accent: acc.value, ink: ink.value, logoId: logo.value, supportEmail: sup.value, hidePoweredBy: hide.checked } })
          .then(function () { AP.toast(t('ag.saved')); });
      }, true)]));
    }).catch(function (e) { el.appendChild(h('p', { cls: 'sub', text: e.message })); });
    var dom = inp({ maxlength: 253, placeholder: 'review.youragency.com' }), dl = h('div', { cls: 'ag-list' });
    el.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.domain', dom), btn('ag.add', function () {
      AP.api('/agency/domains', { method: 'POST', body: { hostname: dom.value } }).then(function () { _rerender(el); });
    })]));
    el.appendChild(dl);
    AP.api('/agency/domains', { quiet: true }).then(function (d) {
      ((d && d.domains) || []).forEach(function (x) {
        var v = x.verification || {}, recs = [];
        if (x.status !== 'active') recs.push(h('div', { cls: 'ag-mono', text: 'CNAME  ' + x.hostname + '  →  ' + window.location.hostname }));
        if (v.txt_name) recs.push(h('div', { cls: 'ag-mono', text: 'TXT  ' + v.txt_name + '  →  ' + (v.txt_value || '') }));
        (x.errors || []).forEach(function (e) { recs.push(h('div', { cls: 'ag-mono', text: e })); });
        dl.appendChild(h('div', {}, [h('strong', { text: x.hostname }), ' ', h('span', { cls: 'ag-badge' + (x.verified ? ' ok' : ''), text: x.status }),
          x.verified ? null : h('p', { cls: 'sub', text: t('ag.domainPending') }),
          recs.length ? h('p', { cls: 'sub', text: t('ag.dns') }) : null].concat(recs).concat([h('div', { cls: 'ag-row' }, [
          btn('ag.refresh', function () { AP.api('/agency/domains/' + encodeURIComponent(x.hostname) + '/refresh', { method: 'POST' }).then(function () { _rerender(el); }); }),
          btn('ag.remove', function () { AP.api('/agency/domains/' + encodeURIComponent(x.hostname), { method: 'DELETE' }).then(function () { _rerender(el); }); })])])));
      });
    }).catch(function () {});
  }

  AP.registerSettingsPanel({ id: 'ag-apikeys', title: 'ag.apiKeys', order: 62, render: renderApiKeys });
  // The key stays with the automation client. Only the authenticated owner
  // reviews the server-validated envelope. Never trust a pasted tool label.
  async function renderControl(box) {
    clear(box);
    var state = h('p', { cls: 'sub', role: 'status' });
    box.appendChild(state);
    function fail(e) { state.textContent = e instanceof SyntaxError ? t('ag.ctrl.invalid') : e.message; }
    try {
      var data = await AP.api('/actions/policy');
      var initial = { brands: [], roles: ['member'], tools: ['create_campaign_kit'],
        data_classes: ['brand'], max_units: 2, daily_units: 10, separate_reviewer: true, ttl_seconds: 300 };
      var editor = h('textarea', { cls: 'inp', rows: 10, spellcheck: 'false', value: JSON.stringify(data.policy || initial, null, 2) });
      var previous = inp({ type: 'number', min: 1, max: data.version });
      var envelope = h('textarea', { cls: 'inp', rows: 4, spellcheck: 'false', maxlength: 70000 });
      var review = h('div', {});
      var serial = 0;
      envelope.addEventListener('input', function () { serial++; clear(review); });
      function update(path, method, value) {
        AP.api(path, { method: method, body: Object.assign({expected_version: data.version}, value) })
          .then(function () { renderControl(box); }).catch(fail);
      }
      box.appendChild(h('div', { cls: 'ag-card' }, [
        h('h3', { text: t('ag.ctrl.title') + ' · v' + data.version }),
        h('p', { cls: 'ag-mono', text: t('ag.ctrl.reviewer') + ' ' + data.reviewer_id }),
        h('p', { text: t('ag.ctrl.units') + ' ' + data.used_units }),
        fld('ag.ctrl.policy', editor),
        btn('ag.save', function () {
          try { update('/actions/policy', 'PUT', {policy: JSON.parse(editor.value)}); } catch (e) { fail(e); }
        }),
        data.version > 1 ? h('div', { cls: 'ag-row' }, [fld('ag.ctrl.previous', previous),
          btn('ag.ctrl.restore', function () { update('/actions/policy/restore', 'POST', {from_version: Number(previous.value)}); })]) : null,
        data.frozen ? h('strong', { text: t('ag.ctrl.frozen') }) : fld('ag.ctrl.json', envelope),
        data.frozen ? null : btn('ag.ctrl.inspect', async function () {
          var attempt = ++serial;
          clear(review);
          try {
            var body = JSON.parse(envelope.value);
            var verified = await AP.api('/actions/inspect', { method: 'POST', body: body });
            if (attempt !== serial) return;
            var summary = h('pre', { text: JSON.stringify(verified, null, 2) });
            summary.style.whiteSpace = 'pre-wrap';
            summary.style.overflowWrap = 'anywhere';
            review.appendChild(summary);
            var submit = btn('ag.ctrl.approve', async function () {
              if (attempt !== serial || submit.disabled) return;
              submit.disabled = true;
              try {
                var response = await AP.api('/actions/confirm', { method: 'POST', body: body });
                envelope.value = '';
                clear(review);
                state.textContent = t('ag.ctrl.sent') + ' · ' + response.action_id;
                if (response.result && response.result.review_url) review.appendChild(h('div', { cls: 'ag-key', text: response.result.review_url }));
              } catch (e) { fail(e); }
            }, true);
            review.appendChild(submit);
          } catch (e) { fail(e); }
        }), review
      ]));
    } catch (e) { fail(e); }
  }
  function renderApiKeys(el) {
    clear(el);
    AP.api('/account/api-keys', { quiet: true }).then(function (d) {
      if (d && d.catalog) el.appendChild(h('p', { cls: 'ag-mono', text: t('ag.ctrl.catalog') + ' · GET /api/v1/tool-catalog' }));
      if (d && d.control) {
        var controls = h('div', {});
        el.appendChild(controls);
        renderControl(controls);
      }
      var scopes = (d && d.scopes) || [];
      var name = inp({ maxlength: 80, placeholder: t('ag.keyName') });
      // the raw scope stays the value sent to the API; the label is translated
      var scopeLabel = function (s) { var k = 'ag.scope.' + s, v = t(k); return v && v !== k ? v : s; };
      var boxes = scopes.map(function (s) { return [s, h('input', { type: 'checkbox', checked: s === 'read', value: s })]; });
      var shown = h('div', {});
      el.appendChild(h('div', { cls: 'ag-row' }, [fld('ag.keyName', name)].concat(boxes.map(function (b) { return h('label', { cls: 'ag-mono' }, [b[1], ' ' + scopeLabel(b[0])]); }))
        .concat([btn('ag.create', function () {
          var sc = boxes.filter(function (b) { return b[1].checked; }).map(function (b) { return b[0]; });
          AP.api('/account/api-keys', { method: 'POST', body: { name: name.value, scopes: sc } }).then(function (k) {
            clear(shown); shown.appendChild(h('p', { cls: 'sub', text: t('ag.keyOnce') }));
            shown.appendChild(h('div', { cls: 'ag-key', text: k.key }));
            copy(k.key);
          });
        }, true)])));
      el.appendChild(shown);
      el.appendChild(table([t('ag.keyName'), t('ag.scopes'), t('ag.lastUsed'), ''], ((d && d.keys) || []).map(function (k) {
        return [k.name + ' (' + k.prefix + '…)', (k.scopes || []).map(scopeLabel).join(', '), when(k.lastUsedAt),
          k.revoked ? h('span', { cls: 'ag-badge bad', text: t('ag.revoked') }) : btn('ag.revoke', function () {
            AP.api('/account/api-keys/' + encodeURIComponent(k.id), { method: 'DELETE' }).then(function () { _rerender(el); });
          })];
      })));
      el.appendChild(h('p', { cls: 'sub', text: t('ag.mcpHelp') }));
      el.appendChild(h('div', { cls: 'ag-key', text: window.location.origin + '/mcp' }));
    }).catch(function (e) { el.appendChild(h('p', { cls: 'sub', text: e.message })); });
  }

  // re-render a settings panel body after a change
  function _rerender(el) {
    var id = el && el.parentNode && el.parentNode.id;
    var fn = { 'ext-set-ag-adaccounts': renderAdAccounts, 'ext-set-ag-whitelabel': renderWhitelabel,
      'ext-set-ag-apikeys': renderApiKeys }[id];
    if (fn) fn(el);
  }
})(window.AdPilot);
