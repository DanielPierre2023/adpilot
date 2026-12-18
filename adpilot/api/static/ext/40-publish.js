// Publishing in the studio: the Publish sheet (from each creative card and from the
// video result), the Content calendar view, and the Publishing connections panel.
// Backend: adpilot/api/routes_publish.py (/publish*, /publish/connections*) and
// adpilot/api/routes_connect.py (/connect/meta/start). DOM is built with
// createElement/textContent only; listeners via addEventListener; no eval.
(function (AP) {
  if (!AP) return;
  var W = typeof window !== 'undefined' ? window : {};

  // ------------------------------------------------------------------ i18n --
  var L = {
    en: {
      'pub.publish': 'Publish', 'pub.destinations': 'Destinations',
      'pub.noDest': 'No connected accounts for this brand yet.',
      'pub.connect': 'Connect Facebook & Instagram', 'pub.reconnect': 'Reconnect',
      'pub.caption': 'Caption', 'pub.format': 'Format',
      'pub.fmt.post': 'Post', 'pub.fmt.link': 'Link post', 'pub.fmt.carousel': 'Carousel', 'pub.fmt.reel': 'Reel', 'pub.fmt.story': 'Story',
      'pub.card': 'Link card', 'pub.card.h': 'Facebook shows this under the picture: your domain, the headline, the description and a button. The button follows the ad’s call to action. Instagram has no link cards: there the link goes into the caption and the first comment.',
      'pub.headline': 'Headline', 'pub.description': 'Description', 'pub.card.ok': '{domain} is verified for this Page: the card shows your creative, with the button.',
      'pub.card.unverified': 'Facebook says this Page does not own {domain} yet ({reason}). The publish still tries your creative on the card with the button; if Facebook refuses it, this goes out as a photo post (picture, link in the caption and first comment) and the post’s details show Facebook’s answer. In Meta Business Manager: verify the domain, press Connect assets on it and tick this Page; the Page must belong to the same business.',
      'pub.card.unverifiedLink': 'Facebook says this Page does not own {domain} yet ({reason}). The publish still tries your creative on the card; if Facebook refuses it, the card shows the website’s own preview picture and title, with the button. In Meta Business Manager: verify the domain, press Connect assets on it and tick this Page; the Page must belong to the same business.',
      'pub.card.unknown': 'Facebook could not be asked whether this Page owns {domain} ({reason}). The publish still tries your creative on the card with the button; if Facebook refuses it, the post goes out as a photo post. Press Check again in a moment; if it persists, reconnect the Page.',
      'pub.card.went.link': 'Published as a link post: your creative on the card, with the {button} button.', 'pub.card.went.plain': 'Published as a link post with the website’s own preview picture: Facebook refused your creative on the card ({reason}).',
      'pub.card.went.photo': 'Published as a photo post: Facebook refused your creative on the link card ({reason}). In Meta Business Manager verify the domain, press Connect assets on it and tick this Page, then publish again.', 'pub.card.went.nobtn': 'Facebook refused the button ({reason}).',
      'pub.card.how': 'How to verify the domain', 'pub.card.wide': 'The card shows the card-size version of your creative ({w}×{h}, 1.91:1), laid out for Facebook’s card: headline, button and logo stay in the picture, nothing is cut.', 'pub.card.crop': 'This picture is {w}×{h}; Facebook shows a link card picture at 1.91:1 (1200×628) and cuts the rest. Creatives generated in the studio get a card-size version on their own; for an uploaded picture use a 1200×628 version or publish it as a photo post.', 'pub.btn.LEARN_MORE': 'Learn more', 'pub.btn.SIGN_UP': 'Sign up', 'pub.btn.SHOP_NOW': 'Shop now', 'pub.btn.SUBSCRIBE': 'Subscribe', 'pub.btn.DOWNLOAD': 'Download', 'pub.btn.BOOK_TRAVEL': 'Book now', 'pub.btn.GET_QUOTE': 'Get quote', 'pub.btn.WATCH_MORE': 'Watch more',
      'pub.when': 'When', 'pub.now': 'Post now', 'pub.schedule': 'Schedule', 'pub.timezone': 'Time zone',
      'pub.best': 'Best time', 'pub.bestOpenNow': 'the window is open now',
      'pub.bestNote': '{net}: {days}, {from}–{to} on the audience’s clock ({tz}). Next window: {next}.',
      'pub.bestNone': '{net}: no study covers it; the general posting window applies ({from}–{to}).',
      'pub.bestWhy': 'From a 2026 engagement study of about a million posts. Your own results come first: once an account has four weeks of data, post when it shows the most engagement.',
      'pub.count.fold': 'the feed shows {fold} characters before “… more”, so the hook goes first', 'pub.count.x': 'as X counts (links 23, emoji 2)',
      'pub.count.tags': '# {n} / {best} recommended',
      'pub.tagsMany.instagram': 'Instagram limits a post or Reel to {best} hashtags since December 2025 ({n} here): the extra ones may be dropped.',
      'pub.tagsMany.x': 'X posts do best with {best} hashtags at most ({n} here).',
      'pub.allVariants': 'Publish all variants', 'pub.allVariantsNote': 'Each variant goes out with its own caption and image.',
      'pub.check': 'Check', 'pub.preview': 'Preview', 'pub.firstComment': 'First comment', 'pub.sending': 'Publishing…',
      'pub.pickDest': 'Choose at least one destination', 'pub.pickTime': 'Pick a date and time',
      'pub.pastTime': 'That time is in the past', 'pub.noMedia': 'This creative has no saved image, so it will be posted as text.',
      'pub.viewPost': 'View post', 'pub.calendar': 'Calendar', 'pub.month': 'Month', 'pub.week': 'Week',
      'pub.today': 'Today', 'pub.focusDay': 'Selected day', 'pub.prev': 'Previous', 'pub.next': 'Next', 'pub.allStatuses': 'All statuses',
      'pub.thisBrand': 'This brand', 'pub.allBrandsFilter': 'All brands',
      'pub.status.pending': 'Pending', 'pub.status.scheduled': 'Scheduled', 'pub.status.scheduled_remote': 'Scheduled on Facebook',
      'pub.status.processing': 'Processing', 'pub.status.publishing': 'Publishing', 'pub.status.retrying': 'Retrying',
      'pub.status.posted': 'Posted', 'pub.status.failed': 'Failed', 'pub.status.needs_reconnect': 'Needs reconnect',
      'pub.status.awaiting_approval': 'Awaiting client approval', 'pub.status.canceled': 'Cancelled', 'pub.heldForApproval': 'Sent to the client for approval; it posts once approved.',
      'pub.retry': 'Retry', 'pub.delete': 'Delete', 'pub.reschedule': 'Reschedule', 'pub.save': 'Save', 'pub.close': 'Close',
      'pub.confirmDelete': 'Delete this post? If Facebook holds it as scheduled, it is cancelled there too.',
      'pub.confirmForce': 'The network did not confirm the removal. Remove it from AdPilot anyway?',
      'pub.deleted': 'Deleted', 'pub.moved': 'Rescheduled', 'pub.planned': 'Planned creative', 'pub.planMoved': 'Slot moved', 'pub.empty': 'Nothing planned in this period.',
      'pub.notMovable': 'This post can no longer be moved.', 'pub.dragHint': 'Drag a post to another day to reschedule it.',
      'pub.connections': 'Publishing connections',
      'pub.connSub': 'Facebook Pages and Instagram accounts AdPilot can publish to. Map each one to the brands that use it; an unmapped account is available to every brand.',
      'pub.own.btn': 'Link card check', 'pub.own.hint': 'Asks Facebook why your creative may not go on the link card of this Page and names the missing step in Meta Business Manager.', 'pub.own.loading': 'Asking Facebook…', 'pub.own.brand': 'Website of',
      'pub.own.page': 'Posts as Page', 'pub.own.business': 'Business', 'pub.own.none': 'none',
      'pub.own.domains': 'Domains verified in the business', 'pub.own.unreadable': 'could not be read (the sign-in lacks the business permission; reconnect Facebook)',
      'pub.own.site': 'Website', 'pub.own.yes': 'Facebook: this Page owns it', 'pub.own.no': 'Facebook: this Page does not own it', 'pub.own.unknown': 'Facebook could not be asked',
      'pub.own.d.ok': 'All set: {page} ({id}) owns {domain}. Your creative goes on the link card with the button.',
      'pub.own.d.unknown': 'Facebook could not be asked whether {page} owns {domain}: {reason}. Try again in a minute, or reconnect Facebook.',
      'pub.own.d.page_mismatch': 'The stored sign-in posts as another Page ({page}, {id}), not as this one. Reconnect Facebook and pick the right Page.',
      'pub.own.d.no_business': '{page} ({id}) belongs to no Meta business, so no verified domain can be connected to it. In Meta Business Manager, Business settings, Accounts, Pages: add this Page to the business where {domain} is verified. Then open the domain, press Connect assets and tick the Page.',
      'pub.own.d.domain_not_in_business': '{page} belongs to the business {business}, whose verified domains are: {domains}. {domain} is not among them. Verify {domain} in THAT business (Business settings, Brand safety and suitability, Domains), then press Connect assets and tick the Page.',
      'pub.own.d.page_not_connected': '{domain} is verified in the business {business} and {page} ({id}) belongs to it, but Facebook still says the Page does not own the link ({reason}). On the domain press Connect assets and make sure exactly this Page, ID {id}, is ticked. The link was just re-scraped; wait a few minutes and press the check again.',
      'pub.own.d.not_owned': 'Facebook says {page} does not own {domain} ({reason}). In Meta Business Manager verify the domain, press Connect assets on it and tick this Page (ID {id}); the Page must be an asset of the same business.',
      'pub.checkConn': 'Check', 'pub.disconnect': 'Disconnect', 'pub.default': 'Default', 'pub.makeDefault': 'Make default',
      'pub.brands': 'Brands', 'pub.expires': 'Token expires', 'pub.missingScopes': 'Missing permissions',
      'pub.conn.connected': 'Connected', 'pub.conn.expiring': 'Expiring soon', 'pub.conn.needs_reconnect': 'Needs reconnect', 'pub.conn.pending': 'Pending',
      'pub.warnScheduler': 'Scheduled posting is paused until the scheduler secret is set on the server.',
      'pub.warnOrigin': 'The public address for media is not set, so Instagram cannot fetch images yet.',
      'pub.warnApp': 'The Meta app is not configured on this platform yet.',
      'pub.connectedOk': 'Accounts connected', 'pub.connectFailed': 'Connecting did not complete. Please try again.',
      'pub.confirmDisconnect': 'Disconnect this account? Posts scheduled to it will wait until you reconnect.',
      'pub.liveNote': 'This post is already live, so it cannot be moved to another day: the network does not allow re-dating a published post. Drag only scheduled posts (and planned creatives) in the calendar; to run this one again, publish the creative on the new day.',
      'pub.saved': 'Saved', 'pub.attempts': 'Attempts', 'pub.noConn': 'No accounts connected yet.',
      'pub.videoCaption': 'Write a caption for the video', 'pub.queued': 'Queued: it will go out within a minute.',
      'pub.connectFirst': 'Connect a social account first: your posts go out there.',
      'pub.allDone.one': '{n} post scheduled, first at {first}.',
      'pub.allDone.few': '{n} posts scheduled, first at {first}.',
      'pub.allDone.other': '{n} posts scheduled, first at {first}.',
      'pub.allHeld.one': '{n} post sent to the client for approval.',
      'pub.allHeld.few': '{n} posts sent to the client for approval.',
      'pub.allHeld.other': '{n} posts sent to the client for approval.',
      'pub.allLimited.one': '{n} more did not fit your plan’s publishing limit.',
      'pub.allLimited.few': '{n} more did not fit your plan’s publishing limit.',
      'pub.allLimited.other': '{n} more did not fit your plan’s publishing limit.',
      'pub.allCapLimited.one': '{n} more did not fit your monthly overage cap.',
      'pub.allCapLimited.few': '{n} more did not fit your monthly overage cap.',
      'pub.allCapLimited.other': '{n} more did not fit your monthly overage cap.',
      'pub.noVariantForDest': 'None of the variants is for the networks you picked. Untick “Publish all variants” to post this creative there.',
      'pub.allSkipped.one': '{n} variant has no connected account for its network.',
      'pub.allSkipped.few': '{n} variants have no connected account for their network.',
      'pub.allSkipped.other': '{n} variants have no connected account for their network.',
      'pub.undo': 'Undo', 'pub.undone': 'Cancelled: nothing will be posted.',
      'pub.undoneKept.one': 'Cancelled {canceled}; {n} post was already live or on its way and could not be cancelled.',
      'pub.undoneKept.few': 'Cancelled {canceled}; {n} posts were already live or on their way and could not be cancelled.',
      'pub.undoneKept.other': 'Cancelled {canceled}; {n} posts were already live or on their way and could not be cancelled.',
      'pub.viewCalendar': 'View calendar', 'pub.failed': 'Publishing failed. Please try again.'
    },
    ro: {
      'pub.publish': 'Publică', 'pub.destinations': 'Destinații',
      'pub.noDest': 'Niciun cont conectat pentru acest brand.',
      'pub.connect': 'Conectează Facebook și Instagram', 'pub.reconnect': 'Reconectează',
      'pub.caption': 'Text', 'pub.format': 'Format',
      'pub.fmt.post': 'Postare', 'pub.fmt.link': 'Postare cu link', 'pub.fmt.carousel': 'Carusel', 'pub.fmt.reel': 'Reel', 'pub.fmt.story': 'Story',
      'pub.card': 'Cardul linkului', 'pub.card.h': 'Facebook arată sub imagine: domeniul tău, titlul, descrierea și un buton. Butonul urmează îndemnul reclamei. Instagram nu are carduri de link: acolo linkul intră în text și în primul comentariu.',
      'pub.headline': 'Titlu', 'pub.description': 'Descriere', 'pub.card.ok': '{domain} este verificat pentru această pagină: cardul arată creația ta, cu butonul.',
      'pub.card.unverified': 'Facebook spune că această pagină nu deține încă {domain} ({reason}). Publicarea încearcă oricum creația ta pe card, cu butonul; dacă Facebook o refuză, postarea pleacă drept postare foto (imagine, link în descriere și în primul comentariu), iar detaliile postării arată răspunsul Facebook. În Meta Business Manager: verifică domeniul, apasă Conectează activele pe el și bifează această pagină; pagina trebuie să aparțină aceleiași afaceri.',
      'pub.card.unverifiedLink': 'Facebook spune că această pagină nu deține încă {domain} ({reason}). Publicarea încearcă oricum creația ta pe card; dacă Facebook o refuză, cardul arată imaginea și titlul de previzualizare ale site-ului, cu butonul. În Meta Business Manager: verifică domeniul, apasă Conectează activele pe el și bifează această pagină; pagina trebuie să aparțină aceleiași afaceri.',
      'pub.card.unknown': 'Facebook nu a putut fi întrebat dacă această pagină deține {domain} ({reason}). Publicarea încearcă oricum creația ta pe card, cu butonul; dacă Facebook o refuză, postarea pleacă drept postare foto. Apasă din nou Verifică peste puțin timp; dacă persistă, reconectează pagina.',
      'pub.card.went.link': 'Publicată ca postare cu link: creația ta pe card, cu butonul {button}.', 'pub.card.went.plain': 'Publicată ca postare cu link, cu imaginea de previzualizare a site-ului: Facebook a refuzat creația ta pe card ({reason}).',
      'pub.card.went.photo': 'Publicată ca postare foto: Facebook a refuzat creația ta pe cardul de link ({reason}). În Meta Business Manager verifică domeniul, apasă Conectează activele pe el și bifează această pagină, apoi publică din nou.', 'pub.card.went.nobtn': 'Facebook a refuzat butonul ({reason}).',
      'pub.card.how': 'Cum verifici domeniul', 'pub.card.wide': 'Cardul arată versiunea la dimensiunea cardului a creației tale ({w}×{h}, 1.91:1), aranjată pentru cardul Facebook: titlul, butonul și logoul rămân în imagine, nimic nu e tăiat.', 'pub.card.crop': 'Această imagine are {w}×{h}; Facebook arată imaginea cardului de link la 1.91:1 (1200×628) și taie restul. Creațiile generate în studio primesc singure o versiune la dimensiunea cardului; pentru o imagine încărcată folosește o versiune 1200×628 sau public-o ca postare foto.', 'pub.btn.LEARN_MORE': 'Află mai multe', 'pub.btn.SIGN_UP': 'Înscrie-te', 'pub.btn.SHOP_NOW': 'Cumpără acum', 'pub.btn.SUBSCRIBE': 'Abonează-te', 'pub.btn.DOWNLOAD': 'Descarcă', 'pub.btn.BOOK_TRAVEL': 'Rezervă', 'pub.btn.GET_QUOTE': 'Cere ofertă', 'pub.btn.WATCH_MORE': 'Vezi mai mult',
      'pub.when': 'Când', 'pub.now': 'Publică acum', 'pub.schedule': 'Programează', 'pub.timezone': 'Fus orar',
      'pub.best': 'Cel mai bun moment', 'pub.bestOpenNow': 'fereastra e deschisă acum',
      'pub.bestNote': '{net}: {days}, {from}–{to} pe ceasul publicului ({tz}). Următoarea fereastră: {next}.',
      'pub.bestNone': '{net}: niciun studiu nu o acoperă; se aplică fereastra generală de postare ({from}–{to}).',
      'pub.bestWhy': 'Dintr-un studiu de engagement din 2026 pe aproape un milion de postări. Rezultatele tale contează mai mult: după patru săptămâni de date ale contului, postează când acesta arată cel mai mult engagement.',
      'pub.count.fold': 'feedul arată {fold} caractere înainte de „… mai mult”, așa că hookul vine primul', 'pub.count.x': 'cum numără X (linkuri 23, emoji 2)',
      'pub.count.tags': '# {n} / {best} recomandate',
      'pub.tagsMany.instagram': 'Instagram limitează o postare sau un Reel la {best} hashtaguri din decembrie 2025 ({n} aici): cele în plus pot fi eliminate.',
      'pub.tagsMany.x': 'Postările pe X merg cel mai bine cu cel mult {best} hashtaguri ({n} aici).',
      'pub.allVariants': 'Publică toate variantele', 'pub.allVariantsNote': 'Fiecare variantă pleacă cu textul și imaginea ei.',
      'pub.check': 'Verifică', 'pub.preview': 'Previzualizare', 'pub.firstComment': 'Primul comentariu', 'pub.sending': 'Se publică…',
      'pub.pickDest': 'Alege cel puțin o destinație', 'pub.pickTime': 'Alege data și ora',
      'pub.pastTime': 'Ora aleasă este în trecut', 'pub.noMedia': 'Această creație nu are o imagine salvată, așa că va fi publicată ca text.',
      'pub.viewPost': 'Vezi postarea', 'pub.calendar': 'Calendar', 'pub.month': 'Lună', 'pub.week': 'Săptămână',
      'pub.today': 'Azi', 'pub.focusDay': 'Ziua aleasă', 'pub.prev': 'Înapoi', 'pub.next': 'Înainte', 'pub.allStatuses': 'Toate stările',
      'pub.thisBrand': 'Acest brand', 'pub.allBrandsFilter': 'Toate brandurile',
      'pub.status.pending': 'În așteptare', 'pub.status.scheduled': 'Programată', 'pub.status.scheduled_remote': 'Programată pe Facebook',
      'pub.status.processing': 'Se procesează', 'pub.status.publishing': 'Se publică', 'pub.status.retrying': 'Se reîncearcă',
      'pub.status.posted': 'Publicată', 'pub.status.failed': 'Eșuată', 'pub.status.needs_reconnect': 'Necesită reconectare',
      'pub.status.awaiting_approval': 'Așteaptă aprobarea clientului', 'pub.status.canceled': 'Anulată', 'pub.heldForApproval': 'Trimisă clientului spre aprobare; se publică după aprobare.',
      'pub.retry': 'Reîncearcă', 'pub.delete': 'Șterge', 'pub.reschedule': 'Reprogramează', 'pub.save': 'Salvează', 'pub.close': 'Închide',
      'pub.confirmDelete': 'Ștergi această postare? Dacă Facebook o are programată, este anulată și acolo.',
      'pub.confirmForce': 'Rețeaua nu a confirmat ștergerea. O elimini oricum din AdPilot?',
      'pub.deleted': 'Șters', 'pub.moved': 'Reprogramat', 'pub.planned': 'Creativ planificat', 'pub.planMoved': 'Slot mutat', 'pub.empty': 'Nimic planificat în această perioadă.',
      'pub.notMovable': 'Această postare nu mai poate fi mutată.', 'pub.dragHint': 'Trage o postare în altă zi pentru a o reprograma.',
      'pub.connections': 'Conexiuni de publicare',
      'pub.connSub': 'Paginile Facebook și conturile Instagram în care AdPilot poate publica. Asociază fiecare cont cu brandurile care îl folosesc; un cont neasociat e disponibil pentru toate brandurile.',
      'pub.own.btn': 'Verifică cardul linkului', 'pub.own.hint': 'Întreabă Facebook de ce creația ta nu poate apărea pe cardul linkului acestei Pagini și numește pasul care lipsește în Meta Business Manager.', 'pub.own.loading': 'Întreb Facebook…', 'pub.own.brand': 'Site-ul pentru',
      'pub.own.page': 'Publică drept Pagina', 'pub.own.business': 'Afacere', 'pub.own.none': 'niciuna',
      'pub.own.domains': 'Domenii verificate în afacere', 'pub.own.unreadable': 'nu au putut fi citite (autentificarea nu are permisiunea de afacere; reconectează Facebook)',
      'pub.own.site': 'Site', 'pub.own.yes': 'Facebook: această Pagină îl deține', 'pub.own.no': 'Facebook: această Pagină nu îl deține', 'pub.own.unknown': 'Facebook nu a putut fi întrebat',
      'pub.own.d.ok': 'Totul e gata: {page} ({id}) deține {domain}. Creația ta apare pe cardul linkului, cu buton.',
      'pub.own.d.unknown': 'Facebook nu a putut fi întrebat dacă {page} deține {domain}: {reason}. Încearcă din nou peste un minut sau reconectează Facebook.',
      'pub.own.d.page_mismatch': 'Autentificarea salvată publică drept altă Pagină ({page}, {id}), nu drept aceasta. Reconectează Facebook și alege Pagina corectă.',
      'pub.own.d.no_business': '{page} ({id}) nu aparține niciunei afaceri Meta, deci niciun domeniu verificat nu poate fi conectat la ea. În Meta Business Manager, Setări afacere, Conturi, Pagini: adaugă această Pagină la afacerea în care {domain} este verificat. Apoi deschide domeniul, apasă Conectează resurse și bifează Pagina.',
      'pub.own.d.domain_not_in_business': '{page} aparține afacerii {business}, ale cărei domenii verificate sunt: {domains}. {domain} nu se află printre ele. Verifică {domain} în ACEA afacere (Setări afacere, Siguranța brandului, Domenii), apoi apasă Conectează resurse și bifează Pagina.',
      'pub.own.d.page_not_connected': '{domain} este verificat în afacerea {business} și {page} ({id}) îi aparține, dar Facebook spune în continuare că Pagina nu deține linkul ({reason}). La domeniu apasă Conectează resurse și asigură-te că exact această Pagină, ID {id}, este bifată. Linkul tocmai a fost rescanat; așteaptă câteva minute și apasă din nou verificarea.',
      'pub.own.d.not_owned': 'Facebook spune că {page} nu deține {domain} ({reason}). În Meta Business Manager verifică domeniul, apasă Conectează resurse la el și bifează această Pagină (ID {id}); Pagina trebuie să fie o resursă a aceleiași afaceri.',
      'pub.checkConn': 'Verifică', 'pub.disconnect': 'Deconectează', 'pub.default': 'Implicit', 'pub.makeDefault': 'Setează implicit',
      'pub.brands': 'Branduri', 'pub.expires': 'Tokenul expiră', 'pub.missingScopes': 'Permisiuni lipsă',
      'pub.conn.connected': 'Conectat', 'pub.conn.expiring': 'Expiră curând', 'pub.conn.needs_reconnect': 'Necesită reconectare', 'pub.conn.pending': 'În așteptare',
      'pub.warnScheduler': 'Publicarea programată e oprită până când secretul planificatorului este setat pe server.',
      'pub.warnOrigin': 'Adresa publică pentru media nu este setată, așa că Instagram nu poate prelua încă imaginile.',
      'pub.warnApp': 'Aplicația Meta nu este încă configurată pe platformă.',
      'pub.connectedOk': 'Conturi conectate', 'pub.connectFailed': 'Conectarea nu s-a încheiat. Încearcă din nou.',
      'pub.confirmDisconnect': 'Deconectezi acest cont? Postările programate pe el vor aștepta până te reconectezi.',
      'pub.liveNote': 'Această postare este deja publicată, așa că nu poate fi mutată în altă zi: rețeaua nu permite redatarea unei postări publicate. Trage în calendar doar postările programate (și creativele planificate); ca să o rulezi din nou, publică creativul în ziua nouă.',
      'pub.saved': 'Salvat', 'pub.attempts': 'Încercări', 'pub.noConn': 'Niciun cont conectat încă.',
      'pub.videoCaption': 'Scrie un text pentru video', 'pub.queued': 'În coadă: pleacă în cel mult un minut.',
      'pub.connectFirst': 'Conectează mai întâi un cont social: acolo pleacă postările.',
      'pub.allDone.one': '{n} postare programată, prima la {first}.',
      'pub.allDone.few': '{n} postări programate, prima la {first}.',
      'pub.allDone.other': '{n} de postări programate, prima la {first}.',
      'pub.allHeld.one': '{n} postare trimisă clientului spre aprobare.',
      'pub.allHeld.few': '{n} postări trimise clientului spre aprobare.',
      'pub.allHeld.other': '{n} de postări trimise clientului spre aprobare.',
      'pub.allLimited.one': 'Încă {n} nu a încăput în limita de publicare a planului.',
      'pub.allLimited.few': 'Încă {n} nu au încăput în limita de publicare a planului.',
      'pub.allLimited.other': 'Încă {n} nu au încăput în limita de publicare a planului.',
      'pub.allCapLimited.one': 'Încă {n} nu a încăput în plafonul lunar pentru depășiri.',
      'pub.allCapLimited.few': 'Încă {n} nu au încăput în plafonul lunar pentru depășiri.',
      'pub.allCapLimited.other': 'Încă {n} nu au încăput în plafonul lunar pentru depășiri.',
      'pub.noVariantForDest': 'Niciuna dintre variante nu este pentru rețelele alese. Debifează „Publică toate variantele” ca să publici această creație acolo.',
      'pub.allSkipped.one': '{n} variantă nu are un cont conectat pentru rețeaua ei.',
      'pub.allSkipped.few': '{n} variante nu au un cont conectat pentru rețeaua lor.',
      'pub.allSkipped.other': '{n} de variante nu au un cont conectat pentru rețeaua lor.',
      'pub.undo': 'Anulează', 'pub.undone': 'Anulat: nu se va posta nimic.',
      'pub.undoneKept.one': 'Anulate: {canceled}; {n} postare era deja publicată sau pe drum și nu a putut fi anulată.',
      'pub.undoneKept.few': 'Anulate: {canceled}; {n} postări erau deja publicate sau pe drum și nu au putut fi anulate.',
      'pub.undoneKept.other': 'Anulate: {canceled}; {n} de postări erau deja publicate sau pe drum și nu au putut fi anulate.',
      'pub.viewCalendar': 'Vezi calendarul', 'pub.failed': 'Publicarea a eșuat. Încearcă din nou.'
    },
    el: {
      'pub.publish': 'Δημοσίευση', 'pub.destinations': 'Προορισμοί',
      'pub.noDest': 'Δεν υπάρχουν συνδεδεμένοι λογαριασμοί για αυτή τη μάρκα.',
      'pub.connect': 'Σύνδεση Facebook & Instagram', 'pub.reconnect': 'Επανασύνδεση',
      'pub.caption': 'Κείμενο', 'pub.format': 'Μορφή',
      'pub.fmt.post': 'Ανάρτηση', 'pub.fmt.link': 'Ανάρτηση με σύνδεσμο', 'pub.fmt.carousel': 'Καρουζέλ', 'pub.fmt.reel': 'Reel', 'pub.fmt.story': 'Story',
      'pub.card': 'Κάρτα συνδέσμου', 'pub.card.h': 'Το Facebook δείχνει κάτω από την εικόνα: τον ιστότοπό σας, τον τίτλο, την περιγραφή και ένα κουμπί. Το κουμπί ακολουθεί το κάλεσμα της διαφήμισης. Το Instagram δεν έχει κάρτες συνδέσμου: εκεί ο σύνδεσμος μπαίνει στο κείμενο και στο πρώτο σχόλιο.',
      'pub.headline': 'Τίτλος', 'pub.description': 'Περιγραφή', 'pub.card.ok': 'Το {domain} είναι επαληθευμένο για αυτή τη σελίδα: η κάρτα δείχνει το δημιουργικό σας, με το κουμπί.',
      'pub.card.unverified': 'Το Facebook λέει ότι αυτή η σελίδα δεν κατέχει ακόμη το {domain} ({reason}). Η δημοσίευση δοκιμάζει έτσι κι αλλιώς το δημιουργικό σας στην κάρτα, με το κουμπί· αν το Facebook το απορρίψει, η ανάρτηση φεύγει ως ανάρτηση φωτογραφίας (εικόνα, σύνδεσμος στη λεζάντα και στο πρώτο σχόλιο) και οι λεπτομέρειες της ανάρτησης δείχνουν την απάντηση του Facebook. Στο Meta Business Manager: επαληθεύστε τον τομέα, πατήστε Σύνδεση στοιχείων σε αυτόν και τσεκάρετε αυτή τη σελίδα· η σελίδα πρέπει να ανήκει στην ίδια επιχείρηση.',
      'pub.card.unverifiedLink': 'Το Facebook λέει ότι αυτή η σελίδα δεν κατέχει ακόμη το {domain} ({reason}). Η δημοσίευση δοκιμάζει έτσι κι αλλιώς το δημιουργικό σας στην κάρτα· αν το Facebook το απορρίψει, η κάρτα δείχνει την εικόνα και τον τίτλο προεπισκόπησης του ιστότοπου, με το κουμπί. Στο Meta Business Manager: επαληθεύστε τον τομέα, πατήστε Σύνδεση στοιχείων σε αυτόν και τσεκάρετε αυτή τη σελίδα· η σελίδα πρέπει να ανήκει στην ίδια επιχείρηση.',
      'pub.card.unknown': 'Δεν ήταν δυνατό να ρωτηθεί το Facebook αν αυτή η σελίδα κατέχει το {domain} ({reason}). Η δημοσίευση δοκιμάζει έτσι κι αλλιώς το δημιουργικό σας στην κάρτα, με το κουμπί· αν το Facebook το απορρίψει, η ανάρτηση φεύγει ως ανάρτηση φωτογραφίας. Πατήστε ξανά Έλεγχος σε λίγο· αν επιμένει, συνδέστε ξανά τη σελίδα.',
      'pub.card.went.link': 'Δημοσιεύτηκε ως ανάρτηση συνδέσμου: το δημιουργικό σας στην κάρτα, με το κουμπί {button}.', 'pub.card.went.plain': 'Δημοσιεύτηκε ως ανάρτηση συνδέσμου με την εικόνα προεπισκόπησης του ιστότοπου: το Facebook απέρριψε το δημιουργικό σας στην κάρτα ({reason}).',
      'pub.card.went.photo': 'Δημοσιεύτηκε ως ανάρτηση φωτογραφίας: το Facebook απέρριψε το δημιουργικό σας στην κάρτα συνδέσμου ({reason}). Στο Meta Business Manager επαληθεύστε τον τομέα, πατήστε Σύνδεση στοιχείων σε αυτόν και τσεκάρετε αυτή τη σελίδα, και δημοσιεύστε ξανά.', 'pub.card.went.nobtn': 'Το Facebook απέρριψε το κουμπί ({reason}).',
      'pub.card.how': 'Πώς επαληθεύετε τον ιστότοπο', 'pub.card.wide': 'Η κάρτα δείχνει την έκδοση του δημιουργικού σας στο μέγεθος της κάρτας ({w}×{h}, 1.91:1), στημένη για την κάρτα του Facebook: τίτλος, κουμπί και λογότυπο μένουν μέσα στην εικόνα, τίποτα δεν κόβεται.', 'pub.card.crop': 'Αυτή η εικόνα είναι {w}×{h}· το Facebook δείχνει την εικόνα της κάρτας συνδέσμου σε 1.91:1 (1200×628) και κόβει το υπόλοιπο. Τα δημιουργικά που παράγονται στο στούντιο αποκτούν μόνα τους μια έκδοση στο μέγεθος της κάρτας· για μια εικόνα που ανεβάσατε, χρησιμοποιήστε μια έκδοση 1200×628 ή δημοσιεύστε την ως ανάρτηση φωτογραφίας.', 'pub.btn.LEARN_MORE': 'Μάθετε περισσότερα', 'pub.btn.SIGN_UP': 'Εγγραφείτε', 'pub.btn.SHOP_NOW': 'Αγοράστε τώρα', 'pub.btn.SUBSCRIBE': 'Γίνετε συνδρομητής', 'pub.btn.DOWNLOAD': 'Λήψη', 'pub.btn.BOOK_TRAVEL': 'Κράτηση', 'pub.btn.GET_QUOTE': 'Ζητήστε προσφορά', 'pub.btn.WATCH_MORE': 'Δείτε περισσότερα',
      'pub.when': 'Πότε', 'pub.now': 'Δημοσίευση τώρα', 'pub.schedule': 'Προγραμματισμός', 'pub.timezone': 'Ζώνη ώρας',
      'pub.best': 'Καλύτερη ώρα', 'pub.bestOpenNow': 'το παράθυρο είναι ανοιχτό τώρα',
      'pub.bestNote': '{net}: {days}, {from}–{to} στην ώρα του κοινού ({tz}). Επόμενο παράθυρο: {next}.',
      'pub.bestNone': '{net}: καμία μελέτη δεν το καλύπτει· ισχύει το γενικό παράθυρο δημοσίευσης ({from}–{to}).',
      'pub.bestWhy': 'Από μελέτη αλληλεπίδρασης του 2026 σε περίπου ένα εκατομμύριο αναρτήσεις. Τα δικά σας αποτελέσματα προηγούνται: μόλις ένας λογαριασμός έχει τέσσερις εβδομάδες δεδομένων, δημοσιεύστε όταν δείχνει τη μεγαλύτερη αλληλεπίδραση.',
      'pub.count.fold': 'η ροή δείχνει {fold} χαρακτήρες πριν το «… περισσότερα», άρα το άγκιστρο μπαίνει πρώτο', 'pub.count.x': 'όπως μετρά το X (σύνδεσμοι 23, emoji 2)',
      'pub.count.tags': '# {n} / {best} προτεινόμενα',
      'pub.tagsMany.instagram': 'Το Instagram περιορίζει μια ανάρτηση ή ένα Reel σε {best} hashtags από τον Δεκέμβριο του 2025 ({n} εδώ): τα επιπλέον μπορεί να αφαιρεθούν.',
      'pub.tagsMany.x': 'Οι αναρτήσεις στο X αποδίδουν καλύτερα με το πολύ {best} hashtags ({n} εδώ).',
      'pub.allVariants': 'Δημοσίευση όλων των παραλλαγών', 'pub.allVariantsNote': 'Κάθε παραλλαγή φεύγει με το δικό της κείμενο και εικόνα.',
      'pub.check': 'Έλεγχος', 'pub.preview': 'Προεπισκόπηση', 'pub.firstComment': 'Πρώτο σχόλιο', 'pub.sending': 'Δημοσίευση…',
      'pub.pickDest': 'Επιλέξτε τουλάχιστον έναν προορισμό', 'pub.pickTime': 'Επιλέξτε ημερομηνία και ώρα',
      'pub.pastTime': 'Η ώρα αυτή έχει περάσει', 'pub.noMedia': 'Αυτό το δημιουργικό δεν έχει αποθηκευμένη εικόνα, οπότε θα δημοσιευτεί ως κείμενο.',
      'pub.viewPost': 'Προβολή ανάρτησης', 'pub.calendar': 'Ημερολόγιο', 'pub.month': 'Μήνας', 'pub.week': 'Εβδομάδα',
      'pub.today': 'Σήμερα', 'pub.focusDay': 'Επιλεγμένη ημέρα', 'pub.prev': 'Προηγούμενο', 'pub.next': 'Επόμενο', 'pub.allStatuses': 'Όλες οι καταστάσεις',
      'pub.thisBrand': 'Αυτή η μάρκα', 'pub.allBrandsFilter': 'Όλες οι μάρκες',
      'pub.status.pending': 'Σε αναμονή', 'pub.status.scheduled': 'Προγραμματισμένη', 'pub.status.scheduled_remote': 'Προγραμματισμένη στο Facebook',
      'pub.status.processing': 'Σε επεξεργασία', 'pub.status.publishing': 'Δημοσιεύεται', 'pub.status.retrying': 'Νέα προσπάθεια',
      'pub.status.posted': 'Δημοσιεύτηκε', 'pub.status.failed': 'Απέτυχε', 'pub.status.needs_reconnect': 'Θέλει επανασύνδεση',
      'pub.status.awaiting_approval': 'Αναμένει έγκριση πελάτη', 'pub.status.canceled': 'Ακυρώθηκε', 'pub.heldForApproval': 'Στάλθηκε στον πελάτη για έγκριση· δημοσιεύεται μόλις εγκριθεί.',
      'pub.retry': 'Ξανά', 'pub.delete': 'Διαγραφή', 'pub.reschedule': 'Αλλαγή ώρας', 'pub.save': 'Αποθήκευση', 'pub.close': 'Κλείσιμο',
      'pub.confirmDelete': 'Διαγραφή αυτής της ανάρτησης; Αν είναι προγραμματισμένη στο Facebook, ακυρώνεται κι εκεί.',
      'pub.confirmForce': 'Το δίκτυο δεν επιβεβαίωσε τη διαγραφή. Να αφαιρεθεί από το AdPilot ούτως ή άλλως;',
      'pub.deleted': 'Διαγράφηκε', 'pub.moved': 'Η ώρα άλλαξε', 'pub.planned': 'Προγραμματισμένο δημιουργικό', 'pub.planMoved': 'Η θέση μετακινήθηκε', 'pub.empty': 'Τίποτα προγραμματισμένο σε αυτό το διάστημα.',
      'pub.notMovable': 'Αυτή η ανάρτηση δεν μπορεί πια να μετακινηθεί.', 'pub.dragHint': 'Σύρετε μια ανάρτηση σε άλλη μέρα για να αλλάξετε την ώρα της.',
      'pub.connections': 'Συνδέσεις δημοσίευσης',
      'pub.connSub': 'Σελίδες Facebook και λογαριασμοί Instagram όπου μπορεί να δημοσιεύει το AdPilot. Αντιστοιχίστε τον καθένα με τις μάρκες που τον χρησιμοποιούν· ένας λογαριασμός χωρίς αντιστοίχιση είναι διαθέσιμος σε όλες.',
      'pub.own.btn': 'Έλεγχος κάρτας συνδέσμου', 'pub.own.hint': 'Ρωτά το Facebook γιατί το δημιουργικό σας ίσως δεν μπαίνει στην κάρτα συνδέσμου αυτής της Σελίδας και ονομάζει το βήμα που λείπει στο Meta Business Manager.', 'pub.own.loading': 'Ερώτηση στο Facebook…', 'pub.own.brand': 'Ιστότοπος της μάρκας',
      'pub.own.page': 'Δημοσιεύει ως Σελίδα', 'pub.own.business': 'Επιχείρηση', 'pub.own.none': 'καμία',
      'pub.own.domains': 'Επαληθευμένοι τομείς στην επιχείρηση', 'pub.own.unreadable': 'δεν ήταν δυνατή η ανάγνωση (η σύνδεση δεν έχει το δικαίωμα επιχείρησης· συνδεθείτε ξανά στο Facebook)',
      'pub.own.site': 'Ιστότοπος', 'pub.own.yes': 'Facebook: αυτή η Σελίδα τον κατέχει', 'pub.own.no': 'Facebook: αυτή η Σελίδα δεν τον κατέχει', 'pub.own.unknown': 'Δεν ήταν δυνατή η ερώτηση στο Facebook',
      'pub.own.d.ok': 'Όλα έτοιμα: η {page} ({id}) κατέχει το {domain}. Το δημιουργικό σας μπαίνει στην κάρτα συνδέσμου με το κουμπί.',
      'pub.own.d.unknown': 'Δεν ήταν δυνατό να ρωτηθεί το Facebook αν η {page} κατέχει το {domain}: {reason}. Δοκιμάστε ξανά σε ένα λεπτό ή συνδεθείτε ξανά στο Facebook.',
      'pub.own.d.page_mismatch': 'Η αποθηκευμένη σύνδεση δημοσιεύει ως άλλη Σελίδα ({page}, {id}), όχι ως αυτή. Συνδεθείτε ξανά στο Facebook και επιλέξτε τη σωστή Σελίδα.',
      'pub.own.d.no_business': 'Η {page} ({id}) δεν ανήκει σε καμία επιχείρηση Meta, άρα κανένας επαληθευμένος τομέας δεν μπορεί να συνδεθεί μαζί της. Στο Meta Business Manager, Ρυθμίσεις επιχείρησης, Λογαριασμοί, Σελίδες: προσθέστε αυτή τη Σελίδα στην επιχείρηση όπου είναι επαληθευμένο το {domain}. Έπειτα ανοίξτε τον τομέα, πατήστε Σύνδεση στοιχείων και τσεκάρετε τη Σελίδα.',
      'pub.own.d.domain_not_in_business': 'Η {page} ανήκει στην επιχείρηση {business}, της οποίας οι επαληθευμένοι τομείς είναι: {domains}. Το {domain} δεν είναι ανάμεσά τους. Επαληθεύστε το {domain} σε ΕΚΕΙΝΗ την επιχείρηση (Ρυθμίσεις επιχείρησης, Ασφάλεια μάρκας, Τομείς), μετά πατήστε Σύνδεση στοιχείων και τσεκάρετε τη Σελίδα.',
      'pub.own.d.page_not_connected': 'Το {domain} είναι επαληθευμένο στην επιχείρηση {business} και η {page} ({id}) της ανήκει, αλλά το Facebook λέει ακόμη ότι η Σελίδα δεν κατέχει τον σύνδεσμο ({reason}). Στον τομέα πατήστε Σύνδεση στοιχείων και βεβαιωθείτε ότι είναι τσεκαρισμένη ακριβώς αυτή η Σελίδα, ID {id}. Ο σύνδεσμος μόλις σαρώθηκε ξανά· περιμένετε λίγα λεπτά και πατήστε ξανά τον έλεγχο.',
      'pub.own.d.not_owned': 'Το Facebook λέει ότι η {page} δεν κατέχει το {domain} ({reason}). Στο Meta Business Manager επαληθεύστε τον τομέα, πατήστε Σύνδεση στοιχείων σε αυτόν και τσεκάρετε αυτή τη Σελίδα (ID {id})· η Σελίδα πρέπει να είναι στοιχείο της ίδιας επιχείρησης.',
      'pub.checkConn': 'Έλεγχος', 'pub.disconnect': 'Αποσύνδεση', 'pub.default': 'Προεπιλογή', 'pub.makeDefault': 'Ορισμός ως προεπιλογή',
      'pub.brands': 'Μάρκες', 'pub.expires': 'Το token λήγει', 'pub.missingScopes': 'Άδειες που λείπουν',
      'pub.conn.connected': 'Συνδεδεμένο', 'pub.conn.expiring': 'Λήγει σύντομα', 'pub.conn.needs_reconnect': 'Θέλει επανασύνδεση', 'pub.conn.pending': 'Σε αναμονή',
      'pub.warnScheduler': 'Οι προγραμματισμένες αναρτήσεις είναι σε παύση μέχρι να οριστεί το μυστικό του χρονοπρογραμματιστή στον διακομιστή.',
      'pub.warnOrigin': 'Η δημόσια διεύθυνση για τα πολυμέσα δεν έχει οριστεί, οπότε το Instagram δεν μπορεί ακόμη να πάρει τις εικόνες.',
      'pub.warnApp': 'Η εφαρμογή Meta δεν έχει ρυθμιστεί ακόμη στην πλατφόρμα.',
      'pub.connectedOk': 'Οι λογαριασμοί συνδέθηκαν', 'pub.connectFailed': 'Η σύνδεση δεν ολοκληρώθηκε. Δοκιμάστε ξανά.',
      'pub.confirmDisconnect': 'Αποσύνδεση αυτού του λογαριασμού; Οι προγραμματισμένες αναρτήσεις θα περιμένουν μέχρι να συνδεθείτε ξανά.',
      'pub.liveNote': 'Αυτή η δημοσίευση είναι ήδη σε ζωντανή προβολή, άρα δεν μπορεί να μετακινηθεί σε άλλη ημέρα: το δίκτυο δεν επιτρέπει αλλαγή ημερομηνίας σε δημοσιευμένη ανάρτηση. Σύρετε στο ημερολόγιο μόνο προγραμματισμένες δημοσιεύσεις (και σχεδιασμένα δημιουργικά). Για να τρέξει ξανά, δημοσιεύστε το δημιουργικό τη νέα ημέρα.',
      'pub.saved': 'Αποθηκεύτηκε', 'pub.attempts': 'Προσπάθειες', 'pub.noConn': 'Δεν υπάρχουν ακόμη συνδεδεμένοι λογαριασμοί.',
      'pub.videoCaption': 'Γράψτε κείμενο για το βίντεο', 'pub.queued': 'Στην ουρά: θα δημοσιευτεί μέσα σε ένα λεπτό.',
      'pub.connectFirst': 'Συνδέστε πρώτα έναν λογαριασμό κοινωνικού δικτύου: εκεί θα δημοσιευτούν οι αναρτήσεις.',
      'pub.allDone.one': '{n} ανάρτηση προγραμματίστηκε, πρώτη στις {first}.',
      'pub.allDone.few': '{n} αναρτήσεις προγραμματίστηκαν, πρώτη στις {first}.',
      'pub.allDone.other': '{n} αναρτήσεις προγραμματίστηκαν, πρώτη στις {first}.',
      'pub.allHeld.one': '{n} ανάρτηση στάλθηκε στον πελάτη για έγκριση.',
      'pub.allHeld.few': '{n} αναρτήσεις στάλθηκαν στον πελάτη για έγκριση.',
      'pub.allHeld.other': '{n} αναρτήσεις στάλθηκαν στον πελάτη για έγκριση.',
      'pub.allLimited.one': 'Ακόμη {n} δεν χώρεσε στο όριο δημοσιεύσεων του προγράμματός σας.',
      'pub.allLimited.few': 'Ακόμη {n} δεν χώρεσαν στο όριο δημοσιεύσεων του προγράμματός σας.',
      'pub.allLimited.other': 'Ακόμη {n} δεν χώρεσαν στο όριο δημοσιεύσεων του προγράμματός σας.',
      'pub.allCapLimited.one': 'Ακόμη {n} δεν χώρεσε στο μηνιαίο όριο υπέρβασης.',
      'pub.allCapLimited.few': 'Ακόμη {n} δεν χώρεσαν στο μηνιαίο όριο υπέρβασης.',
      'pub.allCapLimited.other': 'Ακόμη {n} δεν χώρεσαν στο μηνιαίο όριο υπέρβασης.',
      'pub.noVariantForDest': 'Καμία παραλλαγή δεν είναι για τα δίκτυα που επιλέξατε. Καταργήστε την επιλογή «Δημοσίευση όλων των παραλλαγών» για να δημοσιεύσετε εκεί αυτό το δημιουργικό.',
      'pub.allSkipped.one': '{n} παραλλαγή δεν έχει συνδεδεμένο λογαριασμό για το δίκτυό της.',
      'pub.allSkipped.few': '{n} παραλλαγές δεν έχουν συνδεδεμένο λογαριασμό για το δίκτυό τους.',
      'pub.allSkipped.other': '{n} παραλλαγές δεν έχουν συνδεδεμένο λογαριασμό για το δίκτυό τους.',
      'pub.undo': 'Αναίρεση', 'pub.undone': 'Ακυρώθηκε: δεν θα δημοσιευτεί τίποτα.',
      'pub.undoneKept.one': 'Ακυρώθηκαν {canceled}· {n} ανάρτηση είχε ήδη δημοσιευτεί ή ήταν καθ’ οδόν και δεν ακυρώθηκε.',
      'pub.undoneKept.few': 'Ακυρώθηκαν {canceled}· {n} αναρτήσεις είχαν ήδη δημοσιευτεί ή ήταν καθ’ οδόν και δεν ακυρώθηκαν.',
      'pub.undoneKept.other': 'Ακυρώθηκαν {canceled}· {n} αναρτήσεις είχαν ήδη δημοσιευτεί ή ήταν καθ’ οδόν και δεν ακυρώθηκαν.',
      'pub.viewCalendar': 'Προβολή ημερολογίου', 'pub.failed': 'Η δημοσίευση απέτυχε. Δοκιμάστε ξανά.'
    },
    fr: {
      'pub.publish': 'Publier', 'pub.destinations': 'Destinations',
      'pub.noDest': 'Aucun compte connecté pour cette marque.',
      'pub.connect': 'Connecter Facebook et Instagram', 'pub.reconnect': 'Reconnecter',
      'pub.caption': 'Texte', 'pub.format': 'Format',
      'pub.fmt.post': 'Publication', 'pub.fmt.link': 'Publication avec lien', 'pub.fmt.carousel': 'Carrousel', 'pub.fmt.reel': 'Reel', 'pub.fmt.story': 'Story',
      'pub.card': 'Carte du lien', 'pub.card.h': 'Facebook affiche sous l’image : votre domaine, le titre, la description et un bouton. Le bouton suit l’appel à l’action de la publicité. Instagram n’a pas de carte de lien : le lien y va dans le texte et dans le premier commentaire.',
      'pub.headline': 'Titre', 'pub.description': 'Description', 'pub.card.ok': '{domain} est vérifié pour cette Page : la carte montre votre création, avec le bouton.',
      'pub.card.unverified': 'Facebook indique que cette Page ne possède pas encore {domain} ({reason}). La publication tente quand même votre création sur la carte, avec le bouton ; si Facebook la refuse, le post part en publication photo (image, lien dans la légende et dans le premier commentaire) et le détail du post montre la réponse de Facebook. Dans Meta Business Manager : vérifiez le domaine, appuyez sur Connecter les ressources et cochez cette Page ; la Page doit appartenir à la même entreprise.',
      'pub.card.unverifiedLink': 'Facebook indique que cette Page ne possède pas encore {domain} ({reason}). La publication tente quand même votre création sur la carte ; si Facebook la refuse, la carte affiche l’image et le titre d’aperçu du site, avec le bouton. Dans Meta Business Manager : vérifiez le domaine, appuyez sur Connecter les ressources et cochez cette Page ; la Page doit appartenir à la même entreprise.',
      'pub.card.unknown': 'Facebook n’a pas pu être interrogé pour savoir si cette Page possède {domain} ({reason}). La publication tente quand même votre création sur la carte, avec le bouton ; si Facebook la refuse, le post part en publication photo. Appuyez de nouveau sur Vérifier dans un instant ; si cela persiste, reconnectez la Page.',
      'pub.card.went.link': 'Publié en post avec lien : votre création sur la carte, avec le bouton {button}.', 'pub.card.went.plain': 'Publié en post avec lien et l’image d’aperçu du site : Facebook a refusé votre création sur la carte ({reason}).',
      'pub.card.went.photo': 'Publié en publication photo : Facebook a refusé votre création sur la carte de lien ({reason}). Dans Meta Business Manager, vérifiez le domaine, appuyez sur Connecter les ressources et cochez cette Page, puis publiez à nouveau.', 'pub.card.went.nobtn': 'Facebook a refusé le bouton ({reason}).',
      'pub.card.how': 'Comment vérifier le domaine', 'pub.card.wide': 'La carte montre la version au format carte de votre création ({w}×{h}, 1.91:1), mise en page pour la carte Facebook : le titre, le bouton et le logo restent dans l’image, rien n’est coupé.', 'pub.card.crop': 'Cette image fait {w}×{h} ; Facebook affiche l’image d’une carte de lien en 1.91:1 (1200×628) et coupe le reste. Les créations générées dans le studio reçoivent d’elles-mêmes une version au format carte ; pour une image importée, utilisez une version 1200×628 ou publiez-la en publication photo.', 'pub.btn.LEARN_MORE': 'En savoir plus', 'pub.btn.SIGN_UP': 'S’inscrire', 'pub.btn.SHOP_NOW': 'Acheter', 'pub.btn.SUBSCRIBE': 'S’abonner', 'pub.btn.DOWNLOAD': 'Télécharger', 'pub.btn.BOOK_TRAVEL': 'Réserver', 'pub.btn.GET_QUOTE': 'Demander un devis', 'pub.btn.WATCH_MORE': 'Voir plus',
      'pub.when': 'Quand', 'pub.now': 'Publier maintenant', 'pub.schedule': 'Programmer', 'pub.timezone': 'Fuseau horaire',
      'pub.best': 'Meilleur moment', 'pub.bestOpenNow': 'la fenêtre est ouverte maintenant',
      'pub.bestNote': '{net} : {days}, {from}–{to} à l’heure de l’audience ({tz}). Prochaine fenêtre : {next}.',
      'pub.bestNone': '{net} : aucune étude ne le couvre ; la fenêtre de publication générale s’applique ({from}–{to}).',
      'pub.bestWhy': 'D’après une étude d’engagement 2026 portant sur près d’un million de publications. Vos propres résultats priment : dès qu’un compte a quatre semaines de données, publiez quand il montre le plus d’engagement.',
      'pub.count.fold': 'le fil affiche {fold} caractères avant « … plus », l’accroche vient donc en premier', 'pub.count.x': 'tel que X compte (liens 23, emoji 2)',
      'pub.count.tags': '# {n} / {best} recommandés',
      'pub.tagsMany.instagram': 'Instagram limite une publication ou un Reel à {best} hashtags depuis décembre 2025 ({n} ici) : les hashtags en trop peuvent être supprimés.',
      'pub.tagsMany.x': 'Les publications X fonctionnent mieux avec {best} hashtags au plus ({n} ici).',
      'pub.allVariants': 'Publier toutes les variantes', 'pub.allVariantsNote': 'Chaque variante part avec son propre texte et son image.',
      'pub.check': 'Vérifier', 'pub.preview': 'Aperçu', 'pub.firstComment': 'Premier commentaire', 'pub.sending': 'Publication…',
      'pub.pickDest': 'Choisissez au moins une destination', 'pub.pickTime': 'Choisissez une date et une heure',
      'pub.pastTime': 'Cette heure est déjà passée', 'pub.noMedia': 'Cette création n’a pas d’image enregistrée : elle sera publiée en texte.',
      'pub.viewPost': 'Voir la publication', 'pub.calendar': 'Calendrier', 'pub.month': 'Mois', 'pub.week': 'Semaine',
      'pub.today': 'Aujourd’hui', 'pub.focusDay': 'Jour sélectionné', 'pub.prev': 'Précédent', 'pub.next': 'Suivant', 'pub.allStatuses': 'Tous les statuts',
      'pub.thisBrand': 'Cette marque', 'pub.allBrandsFilter': 'Toutes les marques',
      'pub.status.pending': 'En attente', 'pub.status.scheduled': 'Programmée', 'pub.status.scheduled_remote': 'Programmée sur Facebook',
      'pub.status.processing': 'En traitement', 'pub.status.publishing': 'Publication en cours', 'pub.status.retrying': 'Nouvel essai',
      'pub.status.posted': 'Publiée', 'pub.status.failed': 'Échec', 'pub.status.needs_reconnect': 'Reconnexion requise',
      'pub.status.awaiting_approval': 'En attente de validation client', 'pub.status.canceled': 'Annulée', 'pub.heldForApproval': 'Envoyée au client pour validation ; elle sera publiée une fois validée.',
      'pub.retry': 'Réessayer', 'pub.delete': 'Supprimer', 'pub.reschedule': 'Reprogrammer', 'pub.save': 'Enregistrer', 'pub.close': 'Fermer',
      'pub.confirmDelete': 'Supprimer cette publication ? Si Facebook la détient en programmation, elle y est aussi annulée.',
      'pub.confirmForce': 'Le réseau n’a pas confirmé la suppression. La retirer d’AdPilot quand même ?',
      'pub.deleted': 'Supprimée', 'pub.moved': 'Reprogrammée', 'pub.planned': 'Création planifiée', 'pub.planMoved': 'Créneau déplacé', 'pub.empty': 'Rien de prévu sur cette période.',
      'pub.notMovable': 'Cette publication ne peut plus être déplacée.', 'pub.dragHint': 'Faites glisser une publication vers un autre jour pour la reprogrammer.',
      'pub.connections': 'Connexions de publication',
      'pub.connSub': 'Les Pages Facebook et comptes Instagram sur lesquels AdPilot peut publier. Associez chacun aux marques qui l’utilisent ; un compte non associé est disponible pour toutes les marques.',
      'pub.own.btn': 'Vérifier la carte du lien', 'pub.own.hint': 'Cette vérification interroge Facebook sur la raison pour laquelle votre création ne peut pas aller sur la carte du lien de cette Page, et nomme l’étape manquante dans Meta Business Manager.', 'pub.own.loading': 'Question à Facebook…', 'pub.own.brand': 'Site web de',
      'pub.own.page': 'Publie en tant que Page', 'pub.own.business': 'Entreprise', 'pub.own.none': 'aucune',
      'pub.own.domains': 'Domaines vérifiés dans l’entreprise', 'pub.own.unreadable': 'illisibles (la connexion n’a pas l’autorisation entreprise ; reconnectez Facebook)',
      'pub.own.site': 'Site web', 'pub.own.yes': 'Facebook : cette Page en est propriétaire', 'pub.own.no': 'Facebook : cette Page n’en est pas propriétaire', 'pub.own.unknown': 'Facebook n’a pas pu être interrogé',
      'pub.own.d.ok': 'Tout est prêt : {page} ({id}) est propriétaire de {domain}. Votre création part sur la carte du lien, avec le bouton.',
      'pub.own.d.unknown': 'Facebook n’a pas pu être interrogé sur la propriété de {domain} par {page} : {reason}. Réessayez dans une minute ou reconnectez Facebook.',
      'pub.own.d.page_mismatch': 'La connexion enregistrée publie en tant qu’une autre Page ({page}, {id}), pas celle-ci. Reconnectez Facebook et choisissez la bonne Page.',
      'pub.own.d.no_business': '{page} ({id}) n’appartient à aucune entreprise Meta ; aucun domaine vérifié ne peut donc lui être connecté. Dans Meta Business Manager, Paramètres de l’entreprise, Comptes, Pages : ajoutez cette Page à l’entreprise où {domain} est vérifié. Ouvrez ensuite le domaine, appuyez sur Connecter des ressources et cochez la Page.',
      'pub.own.d.domain_not_in_business': '{page} appartient à l’entreprise {business}, dont les domaines vérifiés sont : {domains}. {domain} n’en fait pas partie. Vérifiez {domain} dans CETTE entreprise (Paramètres de l’entreprise, Sécurité de la marque, Domaines), puis appuyez sur Connecter des ressources et cochez la Page.',
      'pub.own.d.page_not_connected': '{domain} est vérifié dans l’entreprise {business} et {page} ({id}) lui appartient, mais Facebook dit encore que la Page n’est pas propriétaire du lien ({reason}). Sur le domaine, appuyez sur Connecter des ressources et vérifiez que c’est exactement cette Page, ID {id}, qui est cochée. Le lien vient d’être réanalysé ; attendez quelques minutes et relancez la vérification.',
      'pub.own.d.not_owned': 'Facebook dit que {page} n’est pas propriétaire de {domain} ({reason}). Dans Meta Business Manager, vérifiez le domaine, appuyez sur Connecter des ressources et cochez cette Page (ID {id}) ; la Page doit être une ressource de la même entreprise.',
      'pub.checkConn': 'Vérifier', 'pub.disconnect': 'Déconnecter', 'pub.default': 'Par défaut', 'pub.makeDefault': 'Définir par défaut',
      'pub.brands': 'Marques', 'pub.expires': 'Le jeton expire', 'pub.missingScopes': 'Autorisations manquantes',
      'pub.conn.connected': 'Connecté', 'pub.conn.expiring': 'Expire bientôt', 'pub.conn.needs_reconnect': 'Reconnexion requise', 'pub.conn.pending': 'En attente',
      'pub.warnScheduler': 'Les publications programmées sont en pause tant que le secret du planificateur n’est pas défini sur le serveur.',
      'pub.warnOrigin': 'L’adresse publique des médias n’est pas définie : Instagram ne peut pas encore récupérer les images.',
      'pub.warnApp': 'L’application Meta n’est pas encore configurée sur la plateforme.',
      'pub.connectedOk': 'Comptes connectés', 'pub.connectFailed': 'La connexion n’a pas abouti. Réessayez.',
      'pub.confirmDisconnect': 'Déconnecter ce compte ? Les publications programmées attendront votre reconnexion.',
      'pub.liveNote': 'Cette publication est déjà en ligne : elle ne peut pas être déplacée vers un autre jour, le réseau n’autorise pas de redater une publication parue. Dans le calendrier, ne déplacez que les publications programmées (et les créations planifiées) ; pour la rediffuser, publiez la création au nouveau jour.',
      'pub.saved': 'Enregistré', 'pub.attempts': 'Tentatives', 'pub.noConn': 'Aucun compte connecté pour l’instant.',
      'pub.videoCaption': 'Écrivez un texte pour la vidéo', 'pub.queued': 'En file : elle partira dans la minute.',
      'pub.connectFirst': 'Connectez d’abord un compte social : vos publications partiront là.',
      'pub.allDone.one': '{n} publication programmée, la première à {first}.',
      'pub.allDone.few': '{n} publications programmées, la première à {first}.',
      'pub.allDone.other': '{n} publications programmées, la première à {first}.',
      'pub.allHeld.one': '{n} publication envoyée au client pour approbation.',
      'pub.allHeld.few': '{n} publications envoyées au client pour approbation.',
      'pub.allHeld.other': '{n} publications envoyées au client pour approbation.',
      'pub.allLimited.one': '{n} de plus ne tenait pas dans la limite de publication de votre offre.',
      'pub.allLimited.few': '{n} de plus ne tenaient pas dans la limite de publication de votre offre.',
      'pub.allLimited.other': '{n} de plus ne tenaient pas dans la limite de publication de votre offre.',
      'pub.allCapLimited.one': '{n} de plus ne tenait pas dans votre plafond mensuel de dépassement.',
      'pub.allCapLimited.few': '{n} de plus ne tenaient pas dans votre plafond mensuel de dépassement.',
      'pub.allCapLimited.other': '{n} de plus ne tenaient pas dans votre plafond mensuel de dépassement.',
      'pub.noVariantForDest': 'Aucune variante n’est destinée aux réseaux choisis. Décochez « Publier toutes les variantes » pour y publier cette création.',
      'pub.allSkipped.one': '{n} variante n’a pas de compte connecté pour son réseau.',
      'pub.allSkipped.few': '{n} variantes n’ont pas de compte connecté pour leur réseau.',
      'pub.allSkipped.other': '{n} variantes n’ont pas de compte connecté pour leur réseau.',
      'pub.undo': 'Annuler', 'pub.undone': 'Annulé : rien ne sera publié.',
      'pub.undoneKept.one': '{canceled} annulée(s) ; {n} publication était déjà en ligne ou en cours d’envoi et n’a pas pu être annulée.',
      'pub.undoneKept.few': '{canceled} annulée(s) ; {n} publications étaient déjà en ligne ou en cours d’envoi et n’ont pas pu être annulées.',
      'pub.undoneKept.other': '{canceled} annulée(s) ; {n} publications étaient déjà en ligne ou en cours d’envoi et n’ont pas pu être annulées.',
      'pub.viewCalendar': 'Voir le calendrier', 'pub.failed': 'La publication a échoué. Réessayez.'
    },
    de: {
      'pub.publish': 'Veröffentlichen', 'pub.destinations': 'Ziele',
      'pub.noDest': 'Für diese Marke sind noch keine Konten verbunden.',
      'pub.connect': 'Facebook & Instagram verbinden', 'pub.reconnect': 'Neu verbinden',
      'pub.caption': 'Text', 'pub.format': 'Format',
      'pub.fmt.post': 'Beitrag', 'pub.fmt.link': 'Link-Beitrag', 'pub.fmt.carousel': 'Karussell', 'pub.fmt.reel': 'Reel', 'pub.fmt.story': 'Story',
      'pub.card': 'Link-Karte', 'pub.card.h': 'Facebook zeigt unter dem Bild: Ihre Domain, die Überschrift, die Beschreibung und einen Button. Der Button folgt dem Handlungsaufruf der Anzeige. Instagram hat keine Link-Karten: dort kommt der Link in den Text und in den ersten Kommentar.',
      'pub.headline': 'Überschrift', 'pub.description': 'Beschreibung', 'pub.card.ok': '{domain} ist für diese Seite verifiziert: die Karte zeigt Ihr Motiv, mit dem Button.',
      'pub.card.unverified': 'Facebook sagt, diese Seite besitzt {domain} noch nicht ({reason}). Die Veröffentlichung versucht Ihr Motiv trotzdem auf der Karte, mit dem Button; lehnt Facebook es ab, geht der Beitrag als Fotobeitrag hinaus (Bild, Link in der Beschreibung und im ersten Kommentar), und die Beitragsdetails zeigen Facebooks Antwort. Im Meta Business Manager: Domain verifizieren, dort auf Assets verbinden drücken und diese Seite anhaken; die Seite muss zum selben Unternehmen gehören.',
      'pub.card.unverifiedLink': 'Facebook sagt, diese Seite besitzt {domain} noch nicht ({reason}). Die Veröffentlichung versucht Ihr Motiv trotzdem auf der Karte; lehnt Facebook es ab, zeigt die Karte Vorschaubild und Titel der Website, mit dem Button. Im Meta Business Manager: Domain verifizieren, dort auf Assets verbinden drücken und diese Seite anhaken; die Seite muss zum selben Unternehmen gehören.',
      'pub.card.unknown': 'Facebook konnte nicht gefragt werden, ob diese Seite {domain} besitzt ({reason}). Die Veröffentlichung versucht Ihr Motiv trotzdem auf der Karte, mit dem Button; lehnt Facebook es ab, geht der Beitrag als Fotobeitrag hinaus. Drücken Sie gleich noch einmal Prüfen; bleibt es so, verbinden Sie die Seite neu.',
      'pub.card.went.link': 'Als Link-Beitrag veröffentlicht: Ihr Motiv auf der Karte, mit dem Button {button}.', 'pub.card.went.plain': 'Als Link-Beitrag mit dem Vorschaubild der Website veröffentlicht: Facebook hat Ihr Motiv auf der Karte abgelehnt ({reason}).',
      'pub.card.went.photo': 'Als Fotobeitrag veröffentlicht: Facebook hat Ihr Motiv auf der Link-Karte abgelehnt ({reason}). Verifizieren Sie im Meta Business Manager die Domain, drücken Sie dort auf Assets verbinden und haken Sie diese Seite an, dann erneut veröffentlichen.', 'pub.card.went.nobtn': 'Facebook hat den Button abgelehnt ({reason}).',
      'pub.card.how': 'So verifizieren Sie die Domain', 'pub.card.wide': 'Die Karte zeigt die Kartenversion Ihres Motivs ({w}×{h}, 1.91:1), gesetzt für die Facebook-Karte: Überschrift, Button und Logo bleiben im Bild, nichts wird abgeschnitten.', 'pub.card.crop': 'Dieses Bild hat {w}×{h}; Facebook zeigt das Bild einer Link-Karte in 1.91:1 (1200×628) und schneidet den Rest ab. Im Studio erzeugte Motive erhalten von selbst eine Kartenversion; für ein hochgeladenes Bild verwenden Sie eine Version mit 1200×628 oder veröffentlichen es als Fotobeitrag.', 'pub.btn.LEARN_MORE': 'Mehr erfahren', 'pub.btn.SIGN_UP': 'Registrieren', 'pub.btn.SHOP_NOW': 'Jetzt kaufen', 'pub.btn.SUBSCRIBE': 'Abonnieren', 'pub.btn.DOWNLOAD': 'Herunterladen', 'pub.btn.BOOK_TRAVEL': 'Jetzt buchen', 'pub.btn.GET_QUOTE': 'Angebot anfordern', 'pub.btn.WATCH_MORE': 'Mehr ansehen',
      'pub.when': 'Wann', 'pub.now': 'Jetzt posten', 'pub.schedule': 'Planen', 'pub.timezone': 'Zeitzone',
      'pub.best': 'Beste Zeit', 'pub.bestOpenNow': 'das Fenster ist jetzt offen',
      'pub.bestNote': '{net}: {days}, {from}–{to} nach der Uhr des Publikums ({tz}). Nächstes Fenster: {next}.',
      'pub.bestNone': '{net}: keine Studie deckt es ab; es gilt das allgemeine Veröffentlichungsfenster ({from}–{to}).',
      'pub.bestWhy': 'Aus einer Engagement-Studie von 2026 über rund eine Million Beiträge. Ihre eigenen Ergebnisse gehen vor: Sobald ein Konto vier Wochen Daten hat, veröffentlichen Sie dann, wenn es das meiste Engagement zeigt.',
      'pub.count.fold': 'der Feed zeigt {fold} Zeichen vor „… mehr“, der Aufhänger kommt also zuerst', 'pub.count.x': 'wie X zählt (Links 23, Emoji 2)',
      'pub.count.tags': '# {n} / {best} empfohlen',
      'pub.tagsMany.instagram': 'Instagram begrenzt einen Beitrag oder ein Reel seit Dezember 2025 auf {best} Hashtags ({n} hier): die übrigen können entfallen.',
      'pub.tagsMany.x': 'Beiträge auf X funktionieren am besten mit höchstens {best} Hashtags ({n} hier).',
      'pub.allVariants': 'Alle Varianten veröffentlichen', 'pub.allVariantsNote': 'Jede Variante geht mit ihrem eigenen Text und Bild raus.',
      'pub.check': 'Prüfen', 'pub.preview': 'Vorschau', 'pub.firstComment': 'Erster Kommentar', 'pub.sending': 'Wird veröffentlicht…',
      'pub.pickDest': 'Wählen Sie mindestens ein Ziel', 'pub.pickTime': 'Wählen Sie Datum und Uhrzeit',
      'pub.pastTime': 'Dieser Zeitpunkt liegt in der Vergangenheit', 'pub.noMedia': 'Dieses Creative hat kein gespeichertes Bild und wird als Text gepostet.',
      'pub.viewPost': 'Beitrag ansehen', 'pub.calendar': 'Kalender', 'pub.month': 'Monat', 'pub.week': 'Woche',
      'pub.today': 'Heute', 'pub.focusDay': 'Ausgewählter Tag', 'pub.prev': 'Zurück', 'pub.next': 'Weiter', 'pub.allStatuses': 'Alle Status',
      'pub.thisBrand': 'Diese Marke', 'pub.allBrandsFilter': 'Alle Marken',
      'pub.status.pending': 'Ausstehend', 'pub.status.scheduled': 'Geplant', 'pub.status.scheduled_remote': 'Bei Facebook geplant',
      'pub.status.processing': 'In Verarbeitung', 'pub.status.publishing': 'Wird veröffentlicht', 'pub.status.retrying': 'Neuer Versuch',
      'pub.status.posted': 'Veröffentlicht', 'pub.status.failed': 'Fehlgeschlagen', 'pub.status.needs_reconnect': 'Neu verbinden nötig',
      'pub.status.awaiting_approval': 'Wartet auf Kundenfreigabe', 'pub.status.canceled': 'Abgebrochen', 'pub.heldForApproval': 'Zur Freigabe an den Kunden gesendet; wird nach der Freigabe veröffentlicht.',
      'pub.retry': 'Erneut versuchen', 'pub.delete': 'Löschen', 'pub.reschedule': 'Neu planen', 'pub.save': 'Speichern', 'pub.close': 'Schließen',
      'pub.confirmDelete': 'Diesen Beitrag löschen? Wenn Facebook ihn geplant hat, wird er auch dort storniert.',
      'pub.confirmForce': 'Das Netzwerk hat das Löschen nicht bestätigt. Trotzdem aus AdPilot entfernen?',
      'pub.deleted': 'Gelöscht', 'pub.moved': 'Neu geplant', 'pub.planned': 'Geplantes Creative', 'pub.planMoved': 'Slot verschoben', 'pub.empty': 'In diesem Zeitraum ist nichts geplant.',
      'pub.notMovable': 'Dieser Beitrag kann nicht mehr verschoben werden.', 'pub.dragHint': 'Ziehen Sie einen Beitrag auf einen anderen Tag, um ihn neu zu planen.',
      'pub.connections': 'Veröffentlichungs-Verbindungen',
      'pub.connSub': 'Facebook-Seiten und Instagram-Konten, auf denen AdPilot veröffentlichen kann. Ordnen Sie jedes Konto den Marken zu, die es nutzen; ein nicht zugeordnetes Konto steht allen Marken zur Verfügung.',
      'pub.own.btn': 'Link-Karte prüfen', 'pub.own.hint': 'Fragt Facebook, warum Ihr Motiv nicht auf die Link-Karte dieser Seite darf, und nennt den fehlenden Schritt im Meta Business Manager.', 'pub.own.loading': 'Facebook wird gefragt…', 'pub.own.brand': 'Website von',
      'pub.own.page': 'Veröffentlicht als Seite', 'pub.own.business': 'Unternehmen', 'pub.own.none': 'keines',
      'pub.own.domains': 'Im Unternehmen verifizierte Domains', 'pub.own.unreadable': 'nicht lesbar (die Anmeldung hat keine Unternehmensberechtigung; Facebook neu verbinden)',
      'pub.own.site': 'Website', 'pub.own.yes': 'Facebook: diese Seite besitzt sie', 'pub.own.no': 'Facebook: diese Seite besitzt sie nicht', 'pub.own.unknown': 'Facebook konnte nicht gefragt werden',
      'pub.own.d.ok': 'Alles bereit: {page} ({id}) besitzt {domain}. Ihr Motiv kommt mit dem Button auf die Link-Karte.',
      'pub.own.d.unknown': 'Facebook konnte nicht gefragt werden, ob {page} {domain} besitzt: {reason}. Versuchen Sie es in einer Minute erneut oder verbinden Sie Facebook neu.',
      'pub.own.d.page_mismatch': 'Die gespeicherte Anmeldung veröffentlicht als eine andere Seite ({page}, {id}), nicht als diese. Verbinden Sie Facebook neu und wählen Sie die richtige Seite.',
      'pub.own.d.no_business': '{page} ({id}) gehört zu keinem Meta-Unternehmen, daher kann keine verifizierte Domain damit verbunden werden. Im Meta Business Manager, Unternehmenseinstellungen, Konten, Seiten: fügen Sie diese Seite dem Unternehmen hinzu, in dem {domain} verifiziert ist. Öffnen Sie dann die Domain, drücken Sie Assets verbinden und haken Sie die Seite an.',
      'pub.own.d.domain_not_in_business': '{page} gehört zum Unternehmen {business}, dessen verifizierte Domains sind: {domains}. {domain} ist nicht darunter. Verifizieren Sie {domain} in DIESEM Unternehmen (Unternehmenseinstellungen, Markensicherheit, Domains), drücken Sie dann Assets verbinden und haken Sie die Seite an.',
      'pub.own.d.page_not_connected': '{domain} ist im Unternehmen {business} verifiziert und {page} ({id}) gehört dazu, doch Facebook sagt weiterhin, die Seite besitze den Link nicht ({reason}). Drücken Sie bei der Domain Assets verbinden und stellen Sie sicher, dass genau diese Seite, ID {id}, angehakt ist. Der Link wurde gerade neu gescannt; warten Sie einige Minuten und prüfen Sie erneut.',
      'pub.own.d.not_owned': 'Facebook sagt, {page} besitze {domain} nicht ({reason}). Verifizieren Sie im Meta Business Manager die Domain, drücken Sie dort Assets verbinden und haken Sie diese Seite an (ID {id}); die Seite muss ein Asset desselben Unternehmens sein.',
      'pub.checkConn': 'Prüfen', 'pub.disconnect': 'Trennen', 'pub.default': 'Standard', 'pub.makeDefault': 'Als Standard setzen',
      'pub.brands': 'Marken', 'pub.expires': 'Token läuft ab', 'pub.missingScopes': 'Fehlende Berechtigungen',
      'pub.conn.connected': 'Verbunden', 'pub.conn.expiring': 'Läuft bald ab', 'pub.conn.needs_reconnect': 'Neu verbinden nötig', 'pub.conn.pending': 'Ausstehend',
      'pub.warnScheduler': 'Geplante Beiträge pausieren, bis das Scheduler-Secret auf dem Server gesetzt ist.',
      'pub.warnOrigin': 'Die öffentliche Adresse für Medien ist nicht gesetzt, daher kann Instagram die Bilder noch nicht abrufen.',
      'pub.warnApp': 'Die Meta-App ist auf der Plattform noch nicht konfiguriert.',
      'pub.connectedOk': 'Konten verbunden', 'pub.connectFailed': 'Die Verbindung wurde nicht abgeschlossen. Bitte erneut versuchen.',
      'pub.confirmDisconnect': 'Dieses Konto trennen? Geplante Beiträge warten, bis Sie es neu verbinden.',
      'pub.liveNote': 'Dieser Beitrag ist bereits live und kann daher nicht auf einen anderen Tag verschoben werden: Das Netzwerk erlaubt kein Umdatieren eines veröffentlichten Beitrags. Ziehen Sie im Kalender nur geplante Beiträge (und geplante Creatives); um ihn erneut zu bringen, veröffentlichen Sie das Creative am neuen Tag.',
      'pub.saved': 'Gespeichert', 'pub.attempts': 'Versuche', 'pub.noConn': 'Noch keine Konten verbunden.',
      'pub.videoCaption': 'Schreiben Sie einen Text für das Video', 'pub.queued': 'In der Warteschlange: geht innerhalb einer Minute raus.',
      'pub.connectFirst': 'Verbinden Sie zuerst ein Social-Media-Konto: Dort erscheinen Ihre Beiträge.',
      'pub.allDone.one': '{n} Beitrag geplant, der erste um {first}.',
      'pub.allDone.few': '{n} Beiträge geplant, der erste um {first}.',
      'pub.allDone.other': '{n} Beiträge geplant, der erste um {first}.',
      'pub.allHeld.one': '{n} Beitrag wurde dem Kunden zur Freigabe gesendet.',
      'pub.allHeld.few': '{n} Beiträge wurden dem Kunden zur Freigabe gesendet.',
      'pub.allHeld.other': '{n} Beiträge wurden dem Kunden zur Freigabe gesendet.',
      'pub.allLimited.one': '{n} weiterer passte nicht mehr in das Veröffentlichungslimit Ihres Tarifs.',
      'pub.allLimited.few': '{n} weitere passten nicht mehr in das Veröffentlichungslimit Ihres Tarifs.',
      'pub.allLimited.other': '{n} weitere passten nicht mehr in das Veröffentlichungslimit Ihres Tarifs.',
      'pub.allCapLimited.one': '{n} weiterer passte nicht mehr in Ihr monatliches Limit für Mehrverbrauch.',
      'pub.allCapLimited.few': '{n} weitere passten nicht mehr in Ihr monatliches Limit für Mehrverbrauch.',
      'pub.allCapLimited.other': '{n} weitere passten nicht mehr in Ihr monatliches Limit für Mehrverbrauch.',
      'pub.noVariantForDest': 'Keine Variante ist für die gewählten Netzwerke. Deaktivieren Sie „Alle Varianten veröffentlichen“, um dieses Creative dort zu posten.',
      'pub.allSkipped.one': '{n} Variante hat kein verbundenes Konto für ihr Netzwerk.',
      'pub.allSkipped.few': '{n} Varianten haben kein verbundenes Konto für ihr Netzwerk.',
      'pub.allSkipped.other': '{n} Varianten haben kein verbundenes Konto für ihr Netzwerk.',
      'pub.undo': 'Rückgängig', 'pub.undone': 'Abgebrochen: Es wird nichts veröffentlicht.',
      'pub.undoneKept.one': '{canceled} abgebrochen; {n} Beitrag war schon live oder unterwegs und konnte nicht abgebrochen werden.',
      'pub.undoneKept.few': '{canceled} abgebrochen; {n} Beiträge waren schon live oder unterwegs und konnten nicht abgebrochen werden.',
      'pub.undoneKept.other': '{canceled} abgebrochen; {n} Beiträge waren schon live oder unterwegs und konnten nicht abgebrochen werden.',
      'pub.viewCalendar': 'Kalender ansehen', 'pub.failed': 'Veröffentlichen fehlgeschlagen. Bitte erneut versuchen.'
    }
  };
  Object.keys(L).forEach(function (lang) { if (AP.i18n && AP.i18n.add) AP.i18n.add(lang, L[lang]); });
  function t(k) { return AP.t ? AP.t(k) : k; }
  // A refused publish, kept in the sheet: in the current language (a coded API error is
  // rebuilt from its code), and again after every language switch.
  function refusalText(e) {
    if (!(e && e.status && e.message)) return t('pub.failed');
    var m = AP.errMsg ? AP.errMsg(e) : e.message;
    return String(m || e.message).slice(0, 300);
  }
  // Text that stays on screen after it was written (a refusal in the sheet, the "Publish
  // all" toast): each entry repaints itself after a language switch while it is shown.
  var liveText = [];
  function attached(el) { for (var n = el; n; n = n.parentNode) { if (n === document.body) return true; } return false; }
  function keepTranslated(el, paint) { liveText.push({ el: el, paint: paint }); }
  if (AP.on) AP.on('locale:changed', function () {
    liveText = liveText.filter(function (r) { return attached(r.el); });
    liveText.forEach(function (r) { r.paint(); });
  });
  // "Needs Snap partner approval" (the networks panel's strings), else the generic note
  function gateNote(platform) {
    var k = 'net.approval.' + String(platform || '').toLowerCase(), s = t(k);
    return s && s !== k ? s : t('net.approval');
  }

  // -------------------------------------------------------- pure helpers --
  var TZ_CACHE = {};
  function tzParts(ts, tz) {
    var f = TZ_CACHE[tz] || (TZ_CACHE[tz] = new Intl.DateTimeFormat('en-US', {
      timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    }));
    var o = {};
    f.formatToParts(new Date(ts)).forEach(function (p) { if (p.type !== 'literal') o[p.type] = parseInt(p.value, 10); });
    if (o.hour === 24) o.hour = 0;
    return o;
  }
  function tzOffset(ts, tz) {           // ms the zone is ahead of UTC at instant ts
    var p = tzParts(ts, tz);
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ts / 1000) * 1000;
  }
  // 'YYYY-MM-DDTHH:MM' wall time in an IANA zone -> epoch ms (null when unparseable)
  function zonedToUtc(local, tz) {
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(String(local || ''));
    if (!m) return null;
    var guess = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
    try {
      var ts = guess - tzOffset(guess, tz);
      return guess - tzOffset(ts, tz);
    } catch (_) { return null; }
  }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  // epoch ms -> 'YYYY-MM-DDTHH:MM' wall time in the zone (for datetime-local inputs)
  function utcToZoned(ts, tz) {
    var p = tzParts(ts, tz);
    return p.year + '-' + pad(p.month) + '-' + pad(p.day) + 'T' + pad(p.hour) + ':' + pad(p.minute);
  }
  function localTz() {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'; } catch (_) { return 'UTC'; }
  }
  function timezones() {
    try { if (Intl.supportedValuesOf) return Intl.supportedValuesOf('timeZone'); } catch (_) {}
    return ['UTC', 'Europe/London', 'Europe/Bucharest', 'Europe/Athens', 'Europe/Paris', 'Europe/Berlin',
      'America/New_York', 'America/Chicago', 'America/Los_Angeles', 'Asia/Dubai', 'Asia/Singapore', 'Australia/Sydney'];
  }
  // A same-origin media URL becomes its path (/gallery/<id>, /video/file/<id>); data: URLs
  // and non-https URLs are not publishable.
  function mediaPath(u, origin) {
    var s = String(u || '').trim();
    if (!s || /^data:/i.test(s) || /^blob:/i.test(s)) return null;
    origin = origin || (W.location && W.location.origin) || 'http://localhost';
    try {
      var p = new URL(s, origin);
      if (p.origin === origin) return p.pathname;
      if (p.protocol === 'https:' && !p.username && !p.password) return p.href;
    } catch (_) {}
    return null;
  }
  function fromVariant(v) {
    var c = (v && v.ad_copy) || {};
    var x = c.extra || {};
    var tags = (x.hashtags || []).join(' ');
    var caption = [c.headline, c.primary_text, tags].filter(function (p) { return p; }).join('\n\n');
    var img = mediaPath(x.image || x.image_url);
    var cid = /^[A-Za-z0-9_-]{1,64}$/.test(x.concept_id || '') ? x.concept_id : null;
    return { caption: caption, link: x.link || null, media: img ? [{ type: 'image', url: img }] : [],
      cta: c.cta || null, objective: x.objective || null, headline: c.headline || '', description: c.primary_text || '',
      concept_id: cid };
  }
  function countHashtags(s) { return (String(s || '').match(/(^|\s)#[^\s#]+/g) || []).length; }
  // The weighted length X charges: every link 23 (t.co), every emoji sequence 2, code
  // points outside the Latin/Greek/Cyrillic/Hebrew/Arabic ranges 2, the rest 1
  // (publish/specs.py x_length does the same on the server).
  var X_URL = /https?:\/\/[^\s<>"]+|(?<![\w@.\/])(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|co|ai|app|dev|me|ly|gg|tv|uk|de|fr|es|it|nl|ro|gr|ca|au|us|info|biz|xyz|shop|blog|news|link|top)\b(?:\/[^\s<>"]*)?/gi;
  var X_EMOJI = /(?:\p{Regional_Indicator}{2})|(?:[#*0-9]\uFE0F?\u20E3)|(?:\p{Extended_Pictographic}(?:\uFE0F|\p{Emoji_Modifier})*(?:\u200D\p{Extended_Pictographic}(?:\uFE0F|\p{Emoji_Modifier})*)*)/gu;
  function xLength(text) {
    var total = 0;
    var plain = String(text || '').normalize('NFC').replace(X_URL, function () { total += 23; return '\u0000'; });
    var rest = plain.replace(X_EMOJI, function () { total += 2; return ''; });
    Array.from(rest).forEach(function (ch) {
      var cp = ch.codePointAt(0);
      if (cp === 0) return;
      total += (cp <= 0x10ff || (cp >= 0x2000 && cp <= 0x200d) || (cp >= 0x2010 && cp <= 0x201f) || (cp >= 0x2032 && cp <= 0x2037)) ? 1 : 2;
    });
    return total;
  }
  // what the network counts for a caption: X's weighted length, code points elsewhere
  function captionLength(text, sp) { return sp && sp.weighted ? xLength(text) : Array.from(String(text || '')).length; }
  // "Tue–Thu" / "Mon, Wed" from weekday indexes (Mon = 0), in the UI language
  function dayNames(days, loc) {
    var names = (days || []).map(function (d) {
      try { return new Date(Date.UTC(2024, 0, 1 + d)).toLocaleDateString(loc, { weekday: 'short', timeZone: 'UTC' }); } catch (_) { return String(d); }
    });
    if (!names.length) return '';
    if (names.length >= 7) return names[0] + '–' + names[6];
    var run = days.every(function (d, i) { return i === 0 || d === days[i - 1] + 1; });
    return run && names.length > 2 ? names[0] + '–' + names[names.length - 1] : names.join(', ');
  }
  function hh(n) { return (n < 10 ? '0' : '') + n + ':00'; }
  function randKey() {
    var a = new Uint8Array(8);
    if (W.crypto && W.crypto.getRandomValues) W.crypto.getRandomValues(a);
    else for (var i = 0; i < a.length; i++) a[i] = Math.floor(Math.random() * 256);
    return 'ui-' + Array.prototype.map.call(a, function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join('');
  }

  // A network's badge from the connector registry (GET /publish/specs -> labels, or a
  // destination's network_short/network_label): never a hard-coded FB/IG guess.
  function netInfo(platform, labels, d) {
    var p = String(platform || '').toLowerCase();
    var m = (labels && Object.prototype.hasOwnProperty.call(labels, p) && labels[p]) || {};
    var short = m.short || (d && d.network_short) || (p === 'facebook' ? 'FB' : p.slice(0, 2).toUpperCase()) || '?';
    var label = m.label || (d && d.network_label) || platform || '';
    var color = [m.brand_color, d && d.brand_color].filter(function (c) { return /^#[0-9A-Fa-f]{6}$/.test(c || ''); })[0] || '';
    return { short: String(short).slice(0, 4), label: String(label), color: color };
  }

  var util = { zonedToUtc: zonedToUtc, utcToZoned: utcToZoned, mediaPath: mediaPath,
    fromVariant: fromVariant, countHashtags: countHashtags, xLength: xLength, dayNames: dayNames, netInfo: netInfo,
    keys: function () { return L; } };

  if (typeof document === 'undefined' || !document.createElement) {
    W.AdPilotPublish = Object.freeze({ util: util });
    return;
  }

  // ------------------------------------------------------------------ DOM --
  function h(tag, attrs, kids) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k === 'text') e.textContent = String(v);
      else if (k === 'cls') e.className = v;
      else if (k.indexOf('on') === 0) { if (typeof v === 'function') e.addEventListener(k.slice(2), v); }
      else e.setAttribute(k, v === true ? '' : String(v));
    });
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function clear(e) { while (e && e.firstChild) e.removeChild(e.firstChild); }
  function safe(u, kind) { var s = AP.safeUrl ? AP.safeUrl(u, kind) : ''; return s || null; }
  function api(path, opts) { return AP.api(path, opts); }
  function fmtTime(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    // in the UI language, not the browser's: the toast sentence around it is translated
    try { return d.toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' }); } catch (_) { return d.toISOString(); }
  }
  function brandNow() {
    if (state.brand) return state.brand;
    try { /* global current */ return typeof current !== 'undefined' ? current : null; } catch (_) { return null; }
  }
  var state = { brand: null, specs: null, labels: {} };
  if (AP.on) AP.on('brand:changed', function (b) { state.brand = b || null; });
  function specs() {
    if (state.specs) return Promise.resolve(state.specs);
    return api('/publish/specs', { quiet: true }).then(function (r) {
      state.specs = (r && r.networks) || {}; state.labels = (r && r.labels) || {}; return state.specs;
    }, function () { return {}; });
  }
  function netBadge(platform, d) {
    var n = netInfo(platform, state.labels, d);
    var b = h('span', { cls: 'appub-net', text: n.short, title: n.label, 'aria-label': n.label });
    if (n.color && b.style && b.style.setProperty) b.style.setProperty('box-shadow', 'inset 3px 0 0 ' + n.color);
    return b;
  }

  var css = '' +
    '.appub-ov{position:fixed;inset:0;background:var(--scrim);display:flex;align-items:center;justify-content:center;z-index:60;padding:16px}' +
    '.appub-sheet{background:var(--pop);-webkit-backdrop-filter:blur(20px);backdrop-filter:blur(20px);border:1px solid var(--glass-b);border-radius:var(--r-card);width:min(980px,100%);max-height:92vh;overflow:auto;box-shadow:var(--shadow-float);display:flex;flex-direction:column;color:var(--ink)}' +
    '.appub-sheet.sm{width:min(560px,100%)}' +
    '.appub-sheet:focus{outline:none}' +
    '.appub-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:14px 18px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--pop-solid);z-index:1}' +
    '.appub-head h2{font-family:var(--fd);font-size:17px;font-weight:700;letter-spacing:-.01em}' +
    '.appub-body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;padding:16px 18px}' +
    '.appub-body.one{grid-template-columns:minmax(0,1fr)}' +
    '.appub-k{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:12px 0 6px}' +
    '.appub-dest{display:flex;align-items:center;gap:9px;border:1px solid var(--line);border-radius:12px;padding:9px 11px;margin-bottom:6px;font-size:13.5px;cursor:pointer;background:var(--tile)}' +
    '.appub-dest input{width:16px;height:16px;accent-color:var(--accent)}' +
    '.appub-dest.off{opacity:.6;cursor:default}' +
    '.appub-dest .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
    '.appub-net{font-family:var(--fm);font-size:10px;font-weight:700;padding:2px 6px;border-radius:5px;background:var(--accent-soft);color:var(--accent2);flex:none}' +
    '.appub-ta{width:100%;min-height:96px;border:1px solid var(--field-b);border-radius:12px;padding:9px 11px;font:inherit;font-size:13.5px;resize:vertical;background-color:var(--field);color:var(--ink)}' +
    '.appub-count{font-family:var(--fm);font-size:10.5px;color:var(--muted);text-align:right;margin-top:3px}' +
    '.appub-count.bad{color:var(--bad)}' +
    '.appub-count.warn{color:var(--clay)}' +
    '.appub-best{font-size:12.5px;color:var(--muted);line-height:1.5;margin-top:8px}.appub-best div+div{margin-top:4px}.appub-best .why{font-size:11.5px;opacity:.85}' +
    '.appub-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}' +
    '.appub-row select,.appub-row input[type=datetime-local]{border:1px solid var(--field-b);border-radius:12px;padding:8px 10px;font:inherit;font-size:13.5px;background-color:var(--field);color:var(--ink);max-width:100%;min-height:40px}' +
    '.appub-row select{padding-right:30px}' +
    '.appub-seg{display:inline-flex;border:1px solid var(--field-b);border-radius:999px;overflow:hidden;background:var(--field)}' +
    '.appub-seg button{border:0;background:transparent;padding:8px 14px;min-height:38px;font:inherit;font-size:13px;cursor:pointer;color:var(--muted)}' +
    '.appub-seg button.on{background:var(--accent);color:#fff}' +
    '.appub-pv{border:1px solid var(--work-line);border-radius:14px;margin-bottom:12px;overflow:hidden;background:var(--work);color:var(--ink)}' +
    '.appub-pv .ph{display:flex;align-items:center;gap:8px;padding:9px 11px;font-size:13px;font-weight:600}' +
    '.appub-pv .av{width:26px;height:26px;border-radius:50%;background:linear-gradient(135deg,var(--teal),var(--clay));flex:none}' +
    '.appub-pv .md{background:#0f1016;display:flex;align-items:center;justify-content:center;max-height:280px;overflow:hidden}' +
    '.appub-pv .md img,.appub-pv .md video{max-width:100%;max-height:280px;display:block}' +
    '.appub-pv .md.story{max-height:360px}' +
    '.appub-pv .md.wide{aspect-ratio:1.91/1;max-height:none}.appub-pv .md.wide img{width:100%;height:100%;object-fit:cover;max-height:none}' +
    '.appub-pv .cp{padding:9px 11px;font-size:13px;white-space:pre-wrap;word-break:break-word}' +
    '.appub-pv .cp .more{color:var(--muted)}' +
    '.appub-pv .lc{border-top:1px solid var(--work-line);border-bottom:1px solid var(--work-line);background:var(--inner);padding:9px 11px}' +
    '.appub-pv .lc .dom{font-family:var(--fm);font-size:10.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);font-weight:700;margin-bottom:3px;word-break:break-all}' +
    '.appub-pv .lc .row{display:flex;align-items:center;gap:10px}.appub-pv .lc .txt{flex:1;min-width:0}' +
    '.appub-pv .lc .hl{font-weight:700;font-size:13.5px;line-height:1.25}.appub-pv .lc .ds{font-size:12.5px;color:var(--muted);line-height:1.35;margin-top:2px}' +
    '.appub-pv .lc .ctab{flex:none;border:1px solid var(--line2,var(--work-line));border-radius:8px;padding:7px 12px;font-size:12.5px;font-weight:700;background:var(--panel,#fff);color:var(--ink);white-space:nowrap;max-width:46%;overflow:hidden;text-overflow:ellipsis}' +
    '.appub-pv .lcs{padding:6px 11px 0;font-size:12px;line-height:1.4}.appub-pv .lcs.ok{color:var(--ok-ink)}.appub-pv .lcs.warn{color:var(--warn-ink)}' +
    '.appub-pv .lcs a{color:inherit;font-weight:700;text-decoration:underline;margin-left:4px}' +
    '.appub-card{margin-top:4px}.appub-card input{display:block;width:100%;box-sizing:border-box;margin-top:6px;border:1px solid var(--field-b);border-radius:12px;padding:8px 10px;font:inherit;font-size:13.5px;background-color:var(--field);color:var(--ink);min-height:40px}' +
    '.appub-hint{font-size:12px;color:var(--muted);line-height:1.4;margin-top:4px}' +
    '.appub-pv .fc{padding:0 11px 10px;font-size:12.5px;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;word-break:break-word}' +
    '.appub-pv .fc .k{font-family:var(--fm);font-size:10.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);font-weight:700;flex:none}' +
    '.appub-iss{padding:0 11px 9px;font-size:12px}' +
    '.appub-iss div{margin-top:3px}' +
    '.appub-iss .error{color:var(--bad)}.appub-iss .warning{color:var(--warn-ink)}' +
    '.appub-foot{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap;padding:12px 18px;border-top:1px solid var(--line);position:sticky;bottom:0;background:var(--pop-solid)}' +
    '.appub-res{font-size:13px;margin-top:10px}' +
    '.appub-res div{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:6px}' +
    '.appub-st{font-family:var(--fm);font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.03em;padding:2px 7px;border-radius:999px;background:var(--wash);color:var(--muted)}' +
    '.appub-st.posted,.appub-st.connected{background:var(--ok-soft);color:var(--ok-ink)}' +
    '.appub-st.scheduled,.appub-st.scheduled_remote,.appub-st.pending{background:var(--accent-soft);color:var(--accent2)}' +
    '.appub-st.failed,.appub-st.needs_reconnect{background:var(--bad-soft);color:var(--bad)}' +
    '.appub-st.awaiting_approval{background:var(--warn-soft);color:var(--warn-ink)}.appub-st.canceled{background:var(--wash);color:var(--muted)}' +
    '.appub-st.retrying,.appub-st.processing,.appub-st.publishing,.appub-st.expiring{background:var(--warn-soft);color:var(--warn-ink)}' +
    '.appub-note{font-size:12.5px;color:var(--muted);margin-top:6px}' +
    /* text that sits straight on the scene (under the calendar) needs the stronger soft ink */
    '.appub-cal>.appub-note{color:var(--ink)}' +
    '.appub-warn{font-size:12.5px;background:var(--warn-soft);color:var(--warn-ink);border-radius:9px;padding:8px 11px;margin-bottom:8px}' +
    '.appub-cal-tb{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:14px}' +
    '.appub-cal-tb h2{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.02em;margin-right:auto}' +
    '.appub-cal-tb .btn.sm{min-height:40px;min-width:40px;padding:0 14px;border-radius:999px;font-size:13px;justify-content:center}' +
    '.appub-cal-tb .btn.sm.nav{flex:0 0 40px;width:40px;padding:0;font-size:17px;line-height:1}' +
    '.appub-cal-tb select{border:1px solid var(--field-b);border-radius:999px;padding:7px 12px;font:inherit;font-size:13px;background-color:var(--field);color:var(--ink);min-height:40px}' +
    '.appub-cal-tb select{padding-right:32px}' +
    '.appub-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));border-top:1px solid var(--line);border-left:1px solid var(--line);background:var(--panel);border-radius:var(--r-card);overflow:hidden;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
    '.appub-dow{font-family:var(--fm);font-size:10px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);padding:9px 10px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);background:var(--inner)}' +
    '.appub-day{min-height:110px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);padding:6px;display:flex;flex-direction:column;gap:4px;min-width:0;background:var(--tile)}' +
    '.appub-grid.week .appub-day{min-height:260px}' +
    '.appub-day.out{background:repeating-linear-gradient(135deg,transparent 0 7px,var(--inner) 7px 8px)}.appub-day.out .dn{color:var(--muted)}' +
    '.appub-day.today{box-shadow:inset 0 0 0 1.5px var(--accent-line)}' +
    '.appub-day.today .dn{background:var(--accent);color:#fff;border-radius:999px;padding:1px 7px}' +
    '.appub-day.focus{box-shadow:inset 0 0 0 2px var(--accent2);background:var(--accent-soft)}' +
    '.appub-day.over{outline:2px dashed var(--accent);outline-offset:-3px}' +
    '.appub-day .dn{font-family:var(--fm);font-size:11px;font-weight:700;color:var(--ink);align-self:flex-start}' +
    /* post chips: status shown by a tinted fill + left bar (the dashboard calendar colours) */
    '.appub-chip{--st:var(--muted);--st-bg:var(--inner2);display:flex;gap:5px;align-items:center;border:0;border-left:3px solid var(--st);background:var(--st-bg);color:var(--ink);border-radius:8px;padding:5px 6px;font:inherit;font-size:11.5px;text-align:left;cursor:pointer;min-width:0;width:100%;transition:filter var(--speed) var(--ease)}' +
    '.appub-chip:hover{filter:brightness(1.08)}' +
    '.appub-chip:focus-visible{outline:2px solid var(--focus);outline-offset:1px}' +
    '.appub-chip[draggable=true]{cursor:grab}' +
    '.appub-chip .tm{font-family:var(--fm);font-size:10px;color:var(--ink-soft);flex:none}' +
    '.appub-chip .appub-net{background:transparent;border:1px solid var(--line2);color:var(--ink);padding:0 5px}' +
    '.appub-chip .tx{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}' +
    '.appub-chip.posted{--st:var(--ok);--st-bg:var(--ok-soft)}.appub-chip.failed,.appub-chip.needs_reconnect{--st:var(--bad);--st-bg:var(--bad-soft)}' +
    '.appub-chip.scheduled,.appub-chip.scheduled_remote,.appub-chip.pending{--st:var(--teal);--st-bg:var(--accent-soft)}' +
    '.appub-chip.awaiting_approval,.appub-chip.retrying,.appub-chip.processing,.appub-chip.publishing{--st:var(--clay);--st-bg:var(--warn-soft)}' +
    '.appub-legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:12px;font-size:12px;color:var(--ink)}' +
    '.appub-legend span{display:inline-flex;align-items:center;gap:6px}' +
    '.appub-legend i{width:10px;height:10px;border-radius:3px;background:var(--st)}' +
    '.appub-legend .scheduled{--st:var(--teal)}.appub-legend .posted{--st:var(--ok)}.appub-legend .awaiting_approval{--st:var(--clay)}.appub-legend .failed{--st:var(--bad)}' +
    '.appub-legend .planned i{background:transparent;border:1.5px dashed var(--accent2)}' +   // a campaign-plan slot (dashed chip)
    '.appub-conn{border:1px solid var(--line);border-radius:var(--r-row);padding:12px 14px;margin-bottom:10px;background:var(--tile)}' +
    '.appub-chip.planned{--st:var(--accent2);--st-bg:transparent;border:1px dashed var(--accent2);border-left:3px solid var(--accent2)}' +
    '.appub-chip.planned.generated,.appub-chip.planned.scheduled,.appub-chip.planned.done{--st:var(--ok);--st-bg:var(--ok-soft);border-style:solid;border-color:var(--ok)}' +
    '.appub-conn .top{display:flex;align-items:center;gap:9px;flex-wrap:wrap}' +
    '.appub-conn .top .nm{font-weight:600;flex:1;min-width:140px}' +
    '.appub-conn details{margin-top:8px;font-size:13px}' +
    '.appub-conn summary{cursor:pointer;color:var(--muted);font-size:12.5px}' +
    '.appub-conn label{display:inline-flex;gap:6px;align-items:center;margin:6px 12px 0 0;font-size:13px}' +
    '.appub-conn input[type=checkbox],.appub-adv input[type=checkbox]{accent-color:var(--accent)}' +
    '.appub-adv{margin-top:6px;font-size:13px}' +
    '.appub-adv summary{cursor:pointer;color:var(--muted);font-size:12.5px;min-height:32px;display:flex;align-items:center}' +
    '.appub-tok{border:1px dashed var(--line2,var(--line));border-radius:12px;padding:12px 14px;margin-top:10px}' +
    '.appub-tok .nm{font-weight:600;margin-bottom:8px}' +
    '.appub-tokrow{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;margin-bottom:8px}' +
    '.appub-tokrow .inp{min-width:0;width:100%}' +
    '.btn.sm{padding:6px 11px;font-size:12.5px}' +
    '.appub-toast{flex-wrap:wrap;align-items:flex-start}' +
    '.appub-toast .appub-tmsg{flex:1 1 220px;min-width:0;line-height:1.4}' +
    '.appub-toast .appub-tmsg small{display:block;opacity:.8;margin-top:3px}' +
    '.appub-toast .appub-tacts{display:flex;gap:6px;flex-wrap:wrap}' +
    '.appub-toast .appub-tacts button{min-height:44px;min-width:44px;padding:6px 12px;font-family:var(--fm);font-size:12px;letter-spacing:.02em}' +
    '.appub-toast .appub-tacts .appub-undo{background:var(--accent);color:#fff}' +
    '@media (max-width:640px){' +
    '.appub-ov{padding:0;align-items:stretch}' +
    '.appub-sheet{border-radius:0;border:0;max-height:100vh;height:100%;background:var(--pop-solid)}' +
    '.appub-foot{margin-top:auto}' +
    '.appub-body{grid-template-columns:minmax(0,1fr);padding:12px}' +
    '.appub-grid{grid-template-columns:minmax(0,1fr)}' +
    '.appub-dow{display:none}' +
    '.appub-day{min-height:0}.appub-grid.week .appub-day{min-height:0}' +
    '.appub-day.empty{display:none}' +
    '.appub-cal-tb h2{width:100%;font-size:21px}' +
    '}';
  document.head.appendChild(h('style', { id: 'appub-css', text: css }));

  var FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),' +
    'textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
  function overlay(sheetCls) {
    var ov = h('div', { cls: 'appub-ov', role: 'dialog', 'aria-modal': 'true' });
    var sh = h('div', { cls: 'appub-sheet ' + (sheetCls || ''), tabindex: '-1' });
    ov.appendChild(sh);
    // keyboard: focus moves into the sheet, Tab stays inside it, Esc closes it and focus
    // goes back to whatever opened it
    var opener = document.activeElement;
    function focusables() {
      return [].filter.call(ov.querySelectorAll(FOCUSABLE), function (x) { return x.offsetParent !== null; });
    }
    function isTop() { var all = document.querySelectorAll('.appub-ov'); return all[all.length - 1] === ov; }
    function close() {
      if (!ov.parentNode) return;
      ov.parentNode.removeChild(ov); document.removeEventListener('keydown', onKey);
      if (opener && opener.focus && document.contains(opener)) opener.focus();
    }
    function onKey(e) {
      if (!ov.parentNode || !isTop()) return;
      if (e.key === 'Escape') { close(); return; }
      if (e.key !== 'Tab') return;
      var f = focusables(), a = document.activeElement;
      if (!f.length) { e.preventDefault(); sh.focus(); return; }
      var first = f[0], last = f[f.length - 1];
      if (!ov.contains(a)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); }
      else if (e.shiftKey && (a === first || a === sh)) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && a === last) { e.preventDefault(); first.focus(); }
    }
    ov.addEventListener('click', function (e) { if (e.target === ov) close(); });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(ov);
    setTimeout(function () {
      if (ov.parentNode && !ov.contains(document.activeElement)) (focusables()[0] || sh).focus();
    }, 0);
    return { ov: ov, sheet: sh, close: close };
  }
  function statusPill(st, prefix) {
    return h('span', { cls: 'appub-st ' + (st || ''), text: t((prefix || 'pub.status.') + st) });
  }
  function startConnect() {
    api('/connect/meta/start').then(function (r) {
      if (r && r.url && /^https:\/\/www\.facebook\.com\//.test(r.url)) W.location.href = r.url;
    }, function () {});
  }

  // ------------------------------------------------------- Publish sheet --
  // ctx: {brand, caption, link, media:[{type,url}], variants?:[variant], kind:'variant'|'video'}
  function openSheet(ctx) {
    ctx = ctx || {};
    var brand = ctx.brand || brandNow();
    if (!brand || !brand.slug) { AP.toast(t('pub.noDest'), true); return; }
    var ui = overlay();
    var key = randKey();
    var st = { dests: [], picked: {}, captions: {}, edited: {}, fmt: 'post', mode: 'now', headline: ctx.headline || '', description: ctx.description || '',
      tz: localTz(), local: '', all: !!(ctx.all && ctx.variants && ctx.variants.length > 1), specs: {}, plan: null, busy: false,
      best: false, bestInfo: null };
    var closeBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.close'), onclick: ui.close });
    ui.sheet.appendChild(h('div', { cls: 'appub-head' }, [h('h2', { text: t('pub.publish') + ' · ' + (brand.name || brand.slug) }), closeBtn]));
    var left = h('div'), right = h('div');
    ui.sheet.appendChild(h('div', { cls: 'appub-body' }, [left, right]));
    var result = h('div', { cls: 'appub-res' });
    var errBox = null;
    var checkBtn = h('button', { cls: 'btn ghost', type: 'button', text: t('pub.check') });
    var goBtn = h('button', { cls: 'btn pri', type: 'button', text: t('pub.now') });
    ui.sheet.appendChild(h('div', { cls: 'appub-foot' }, [checkBtn, goBtn]));

    function nets() {
      var seen = {};
      st.dests.forEach(function (d) { if (st.picked[d.id]) seen[d.platform] = d.network_label || d.platform; });
      return seen;
    }
    function captionFor(net) { return st.edited[net] ? st.captions[net] : (ctx.caption || ''); }
    function scheduledIso() {
      if (st.mode !== 'schedule') return null;
      var ms = zonedToUtc(st.local, st.tz);
      return ms == null ? '' : new Date(ms).toISOString();
    }
    function payload(variantCtx, i) {
      var v = variantCtx || ctx;
      var caps = {};
      Object.keys(nets()).forEach(function (n) { caps[n] = variantCtx ? v.caption : captionFor(n); });
      return { brand: brand.slug, caption: v.caption || '', captions: caps, link: v.link || null,
        cta: v.cta || null, objective: v.objective || null,
        headline: (variantCtx ? v.headline : st.headline) || null, description: (variantCtx ? v.description : st.description) || null,
        media: v.media || [], format: st.fmt, concept_id: v.concept_id || null,
        destinations: Object.keys(st.picked).filter(function (k) { return st.picked[k]; }),
        scheduled_for: scheduledIso(), timezone: st.mode === 'schedule' ? st.tz : null,
        idempotency_key: key + (i == null ? '' : '-' + i) };
    }

    // one line per picked destination: its window, in the UI language, and the next opening
    function bestNotes() {
      var info = st.bestInfo || {}, tz = info.timezone || st.tz, loc = locale();
      var box = h('div', { cls: 'appub-best' });
      st.dests.forEach(function (d) {
        if (!st.picked[d.id]) return;
        var e = (info.destinations || []).filter(function (x) { return x.connection_id === d.id; })[0];
        if (!e) return;
        var net = e.network_label || d.network_label || d.platform;
        if (e.window) {
          var next = e.open ? t('pub.bestOpenNow') : '';
          if (!next) { try { next = new Date(e.next).toLocaleString(loc, { weekday: 'long', hour: '2-digit', minute: '2-digit', timeZone: tz }); } catch (_) { next = e.next || ''; } }
          box.appendChild(h('div', { text: t('pub.bestNote').replace('{net}', net).replace('{days}', dayNames(e.window.days, loc))
            .replace('{from}', hh(e.window.from)).replace('{to}', hh(e.window.to)).replace('{tz}', tz).replace('{next}', next) }));
        } else {
          var g = info.general || { from: 9, to: 21 };
          box.appendChild(h('div', { text: t('pub.bestNone').replace('{net}', net).replace('{from}', hh(g.from)).replace('{to}', hh(g.to)) }));
        }
      });
      box.appendChild(h('div', { cls: 'why', text: t('pub.bestWhy') }));
      return box;
    }
    // "Best time": the earliest best slot among the picked destinations, in the brand's zone
    function pickBest() {
      var picked = Object.keys(st.picked).filter(function (k) { return st.picked[k]; });
      return api('/publish/best-times?brand=' + encodeURIComponent(brand.slug) + '&timezone=' + encodeURIComponent(st.tz), { quiet: true }).then(function (r) {
        st.bestInfo = r || null;
        var rows = ((r && r.destinations) || []).filter(function (e) { return !picked.length || picked.indexOf(e.connection_id) >= 0; });
        var slots = rows.map(function (e) { return Date.parse(e.slot); }).filter(function (x) { return !isNaN(x); }).sort(function (a, b) { return a - b; });
        if (r && r.timezone) st.tz = r.timezone;
        st.mode = 'schedule'; st.best = true;
        st.local = utcToZoned(slots.length ? slots[0] : Math.ceil((Date.now() + 3600e3) / 900e3) * 900e3, st.tz);
        renderLeft(); syncGo(); schedulePreview();
        return r;
      }, function (e) { AP.toast(e && e.message ? e : t('pub.failed'), true); return null; });
    }
    function renderLeft() {
      clear(left);
      left.appendChild(h('div', { cls: 'appub-k', text: t('pub.destinations') }));
      if (!st.dests.length) {
        left.appendChild(h('div', { cls: 'appub-note', text: t('pub.noDest') }));
        left.appendChild(h('button', { cls: 'btn pri sm', type: 'button', text: t('pub.connect'), onclick: startConnect }));
      }
      st.dests.forEach(function (d) {
        var cb = h('input', { type: 'checkbox', disabled: !d.usable });
        cb.checked = !!st.picked[d.id];
        cb.addEventListener('change', function () { st.picked[d.id] = cb.checked; renderLeft(); renderRight(); schedulePreview(); });
        var row = h('label', { cls: 'appub-dest' + (d.usable ? '' : ' off') }, [cb,
          netBadge(d.platform, d),
          h('span', { cls: 'nm', text: d.name || d.username || d.target || d.id })]);
        if (!d.usable && d.availability === 'approval_required') {
          // a partner-gated network not approved yet: say why, reconnecting would not help
          row.appendChild(h('span', { cls: 'appub-note', text: gateNote(d.platform) }));
        } else if (!d.usable) {
          row.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.reconnect'), onclick: function (e) { e.preventDefault(); startConnect(); } }));
        }
        left.appendChild(row);
      });
      var ns = nets();
      Object.keys(ns).forEach(function (n) {
        var sp = st.specs[n] || {};
        left.appendChild(h('div', { cls: 'appub-k', text: ns[n] + ' · ' + t('pub.caption') }));
        var ta = h('textarea', { cls: 'appub-ta', placeholder: ctx.kind === 'video' ? t('pub.videoCaption') : null });
        ta.value = captionFor(n);
        var cnt = h('div', { cls: 'appub-count' });
        function upd() {
          // what the network counts, the hashtags against the recommended (and hard) count, and the fold
          var len = captionLength(ta.value, sp), max = sp.caption_max || 0, tags = countHashtags(ta.value);
          var parts = [len + (max ? ' / ' + max : '') + (sp.weighted ? ' ' + t('pub.count.x') : '')];
          var warn = false;
          if (sp.hashtags_best) {
            parts.push(t('pub.count.tags').replace('{n}', String(tags)).replace('{best}', String(sp.hashtags_best)));
            if (tags > sp.hashtags_best) warn = true;
          } else if (sp.hashtags_max) parts.push('# ' + tags + ' / ' + sp.hashtags_max);
          if (sp.fold && len > sp.fold) { parts.push(t('pub.count.fold').replace('{fold}', String(sp.fold))); warn = true; }
          cnt.textContent = parts.join('  ·  ');
          var bad = (max && len > max) || (sp.hashtags_max && tags > sp.hashtags_max);
          cnt.className = 'appub-count' + (bad ? ' bad' : warn ? ' warn' : '');
        }
        ta.addEventListener('input', function () { st.captions[n] = ta.value; st.edited[n] = true; upd(); renderRight(); schedulePreview(); });
        ta.disabled = st.all;
        upd();
        left.appendChild(ta); left.appendChild(cnt);
      });
      // format
      var allowed = {};
      Object.keys(ns).forEach(function (n) { ((st.specs[n] || {}).formats || ['post']).forEach(function (f) { allowed[f] = true; }); });
      if (!Object.keys(allowed).length) allowed.post = true;
      if (!allowed[st.fmt]) st.fmt = 'post';
      var fsel = h('select');
      ['post', 'link', 'carousel', 'reel', 'story'].forEach(function (f) {
        if (allowed[f]) { var o = h('option', { value: f, text: t('pub.fmt.' + f) }); if (f === st.fmt) o.selected = true; fsel.appendChild(o); }
      });
      fsel.addEventListener('change', function () { st.fmt = fsel.value; renderRight(); schedulePreview(); });
      left.appendChild(h('div', { cls: 'appub-k', text: t('pub.format') }));
      left.appendChild(h('div', { cls: 'appub-row' }, [fsel]));
      // the link card (Facebook, one picture): headline + description under the picture
      var m0 = (ctx.media || []);
      if (allowed.link && m0.length === 1 && m0[0].type !== 'video' && !st.all) {
        left.appendChild(h('div', { cls: 'appub-k', text: t('pub.card') }));
        var hl = h('input', { type: 'text', maxlength: '200', placeholder: t('pub.headline'), 'aria-label': t('pub.headline') });
        hl.value = st.headline;
        hl.addEventListener('input', function () { st.headline = hl.value; schedulePreview(); });
        var ds = h('input', { type: 'text', maxlength: '400', placeholder: t('pub.description'), 'aria-label': t('pub.description') });
        ds.value = st.description;
        ds.addEventListener('input', function () { st.description = ds.value; schedulePreview(); });
        left.appendChild(h('div', { cls: 'appub-card' }, [hl, ds, h('div', { cls: 'appub-hint', text: t('pub.card.h') })]));
      }
      // when
      left.appendChild(h('div', { cls: 'appub-k', text: t('pub.when') }));
      var bNow = h('button', { type: 'button', cls: st.mode === 'now' ? 'on' : '', text: t('pub.now') });
      var bSch = h('button', { type: 'button', cls: st.mode === 'schedule' && !st.best ? 'on' : '', text: t('pub.schedule') });
      // the network's best engagement window on the audience's clock (GET /publish/best-times)
      var bBest = h('button', { type: 'button', cls: st.mode === 'schedule' && st.best ? 'on' : '', text: t('pub.best'), 'data-act': 'best' });
      bNow.addEventListener('click', function () { st.mode = 'now'; st.best = false; renderLeft(); syncGo(); schedulePreview(); });
      bSch.addEventListener('click', function () {
        st.mode = 'schedule'; st.best = false;
        if (!st.local) st.local = utcToZoned(Math.ceil((Date.now() + 3600e3) / 900e3) * 900e3, st.tz);
        renderLeft(); syncGo(); schedulePreview();
      });
      bBest.addEventListener('click', function () { pickBest(); });
      left.appendChild(h('div', { cls: 'appub-row' }, [h('div', { cls: 'appub-seg' }, [bNow, bSch, bBest])]));
      if (st.mode === 'schedule') {
        var dt = h('input', { type: 'datetime-local', step: '60' });
        dt.value = st.local;
        dt.addEventListener('change', function () { st.local = dt.value; st.best = false; renderLeft(); schedulePreview(); });
        var tzs = h('select', { 'aria-label': t('pub.timezone') });
        var list = timezones();
        if (list.indexOf(st.tz) < 0) list = [st.tz].concat(list);
        list.forEach(function (z) { var o = h('option', { value: z, text: z }); if (z === st.tz) o.selected = true; tzs.appendChild(o); });
        tzs.addEventListener('change', function () { st.tz = tzs.value; st.best = false; st.bestInfo = null; renderLeft(); schedulePreview(); });
        left.appendChild(h('div', { cls: 'appub-row', style: 'margin-top:8px' }, [dt, tzs]));
        if (st.bestInfo) left.appendChild(bestNotes());
      }
      if (ctx.variants && ctx.variants.length > 1) {
        var all = h('input', { type: 'checkbox' });
        all.checked = st.all;
        all.addEventListener('change', function () { st.all = all.checked; renderLeft(); syncGo(); });
        left.appendChild(h('label', { cls: 'appub-dest', style: 'margin-top:12px' }, [all,
          h('span', { cls: 'nm', text: t('pub.allVariants') + ' (' + (Object.keys(nets()).length ? variantJobs().length : ctx.variants.length) + ')' })]));
        if (st.all) left.appendChild(h('div', { cls: 'appub-note', text: t('pub.allVariantsNote') }));
      } else if (ctx.waiting) {
        left.appendChild(h('div', { cls: 'appub-note', text: t('pub.allVariants') + ': ' + t('res.publishWait') }));
      }
      if (ctx.kind !== 'video' && !(ctx.media || []).length) left.appendChild(h('div', { cls: 'appub-note', text: t('pub.noMedia') }));
      left.appendChild(result);
    }

    // the server's final caption for a destination (website link line, AI label), once checked
    function plannedCaption(id) {
      var p = st.plan && (st.plan.destinations || []).filter(function (d) { return d.connection && d.connection.id === id; })[0];
      return p && typeof p.caption === 'string' ? p.caption : '';
    }
    // the first comment the server will post under the live post (link + call to action)
    function plannedComment(id) {
      var p = st.plan && (st.plan.destinations || []).filter(function (d) { return d.connection && d.connection.id === id; })[0];
      return p && typeof p.first_comment === 'string' && !p.native_schedule ? p.first_comment : '';
    }
    function issuesFor(id) {
      var p = st.plan && (st.plan.destinations || []).filter(function (d) { return d.connection && d.connection.id === id; })[0];
      // the domain note is rendered as the card's own status line, in the studio language
      return p ? (p.issues || []).filter(function (i) { return i.code !== 'domain_unverified' && i.code !== 'card_crop'; }) : [];
    }
    function planFor(id) {
      return st.plan && (st.plan.destinations || []).filter(function (d) { return d.connection && d.connection.id === id; })[0] || null;
    }
    // the link card Facebook renders under the picture (domain, headline, description, button)
    // and its status: verified domain = the creative is the card picture
    // the picture Facebook puts on the card: the creative's 1.91:1 rendition when the
    // plan has one (nothing cut), else the creative itself
    function cardPicture(p) {
      var c = p && p.link_card;
      return c && p.format === 'link' && c.picture ? safe(c.picture, 'img') : null;
    }
    function cardEls(p) {
      var c = p && p.link_card;
      if (!c) return [];
      var out = [];
      if (p.format === 'link') {
        out.push(h('div', { cls: 'lc' }, [h('div', { cls: 'dom', text: c.domain || '' }),
          h('div', { cls: 'row' }, [h('div', { cls: 'txt' }, [h('div', { cls: 'hl', text: c.name || '' }), c.description ? h('div', { cls: 'ds', text: c.description }) : null]),
            h('span', { cls: 'ctab', text: t('pub.btn.' + (c.cta_type || 'LEARN_MORE')) })])]));
        var sz = c.picture_size || [];
        var m0 = (st.plan && st.plan.media || [])[0] || {};
        if (c.picture) out.push(h('div', { cls: 'lcs ok', text: '✓ ' + t('pub.card.wide').replace('{w}', String(sz[0] || 1200)).replace('{h}', String(sz[1] || 628)) }));
        else if ((p.issues || []).some(function (i) { return i.code === 'card_crop'; })) {
          out.push(h('div', { cls: 'lcs warn', text: '⚠ ' + t('pub.card.crop').replace('{w}', String(m0.width || '?')).replace('{h}', String(m0.height || '?')) }));
        }
      }
      var dom = c.domain || '';
      if (c.verified === true) out.push(h('div', { cls: 'lcs ok', text: '✓ ' + t('pub.card.ok').replace('{domain}', dom) }));
      else out.push(h('div', { cls: 'lcs warn' }, [h('span', { text: '⚠ ' + (c.verified === null || c.verified === undefined
          ? t('pub.card.unknown').replace('{domain}', dom).replace('{reason}', c.reason || '…')
          : t(c.fallback === 'card' ? 'pub.card.unverifiedLink' : 'pub.card.unverified').replace('{domain}', dom).replace('{reason}', c.reason || '…')) }),
        h('a', { href: '#help/publish', text: t('pub.card.how'), onclick: function () { ui.close(); } })]));
      return out;
    }
    function renderRight() {
      clear(right);
      right.appendChild(h('div', { cls: 'appub-k', text: t('pub.preview') }));
      var m = (ctx.media || [])[0];
      st.dests.forEach(function (d) {
        if (!st.picked[d.id]) return;
        var cap = plannedCaption(d.id) || captionFor(d.platform);
        var pl = planFor(d.id), fmt = (pl && pl.format) || st.fmt;
        var spd = st.specs[d.platform] || {};
        var limit = spd.fold || (d.platform === 'instagram' ? 125 : 480);   // where the feed hides the rest behind “more”
        var chars = Array.from(cap);
        var cp = h('div', { cls: 'cp' }, [chars.slice(0, limit).join('')]);
        if (chars.length > limit) cp.appendChild(h('span', { cls: 'more', text: '… ' }));
        var md = null;
        var wide = cardPicture(pl);
        if (wide) {                                   // a link post shows only its card: the card-size picture
          md = h('div', { cls: 'md wide' }, [h('img', { src: wide, alt: m && m.alt || '' })]);
        } else if (m) {
          var src = safe(m.url, m.type === 'video' ? null : 'img');
          if (src) md = h('div', { cls: 'md' + (fmt === 'story' ? ' story' : '') }, [
            m.type === 'video' ? h('video', { src: src, muted: true, playsinline: true, controls: true, preload: 'metadata' }) : h('img', { src: src, alt: m.alt || '' })]);
        }
        var fc = plannedComment(d.id);
        var fcEl = fc ? h('div', { cls: 'fc' }, [h('span', { cls: 'k', text: t('pub.firstComment') }), h('span', { text: fc })]) : null;
        var iss = h('div', { cls: 'appub-iss' });
        issuesFor(d.id).forEach(function (i) {
          var msg = i.message;
          if (i.code === 'hashtags_many' && spd.hashtags_best && AP.t && AP.t('pub.tagsMany.' + d.platform) !== 'pub.tagsMany.' + d.platform) {
            msg = t('pub.tagsMany.' + d.platform).replace('{best}', String(spd.hashtags_best)).replace('{n}', String(countHashtags(cap)));
          }
          iss.appendChild(h('div', { cls: i.level, text: msg }));
        });
        var name = d.platform === 'instagram' ? (d.username || d.name) : (d.name || d.target);
        var parts = fmt === 'story' ? [md] : (d.platform === 'instagram' ? [md, cp] : [cp, md]);
        right.appendChild(h('div', { cls: 'appub-pv' }, [h('div', { cls: 'ph' }, [h('span', { cls: 'av' }),
          h('span', { text: name || '' }), h('span', { cls: 'appub-net', text: (d.network_label || d.platform) + ' · ' + t('pub.fmt.' + fmt) })])]
          .concat(parts).concat(cardEls(pl)).concat([fcEl, iss])));
      });
    }
    // "Publish all variants": each variant goes only to the picked destinations of its
    // own network (a LinkedIn variant never lands on a Facebook Page).
    function sameNetwork(vp, dp) {
      vp = String(vp || '').toLowerCase(); dp = String(dp || '').toLowerCase();
      if (!vp) return true;                     // a variant without a network goes everywhere picked
      if (vp === 'meta') return dp === 'meta' || dp === 'facebook' || dp === 'instagram';
      return vp === dp;
    }
    function variantJobs() {
      var out = [];
      (ctx.variants || []).forEach(function (v, i) {
        var p = payload(fromVariant(v), i);
        p.destinations = p.destinations.filter(function (id) {
          var d = st.dests.filter(function (x) { return x.id === id; })[0];
          return d && sameNetwork(v.platform, d.platform);
        });
        if (p.destinations.length) out.push(p);
      });
      return out;
    }
    function syncGo() { goBtn.textContent = st.mode === 'schedule' ? t('pub.schedule') : t('pub.now'); }

    var pvTimer = null, pvSeq = 0;
    function schedulePreview() {
      if (pvTimer) clearTimeout(pvTimer);
      pvTimer = setTimeout(runPreview, 450);
    }
    function runPreview() {
      var p = payload();
      if (!p.destinations.length || p.scheduled_for === '') { st.plan = null; renderRight(); return Promise.resolve(null); }
      var seq = ++pvSeq;
      return api('/publish/preview', { method: 'POST', body: p, quiet: true }).then(function (r) {
        if (seq === pvSeq) { st.plan = r; renderRight(); }
        return r;
      }, function (e) {
        if (seq === pvSeq) { st.plan = null; renderRight(); clear(result); result.appendChild(h('div', { cls: 'appub-iss' }, [h('div', { cls: 'error', text: e.message })])); }
        return null;
      });
    }
    function showResults(list) {
      clear(result);
      list.forEach(function (p) {
        if (!p) return;
        var row = h('div', null, [statusPill(p.status), h('span', { text: (p.target_name || p.platform || '') })]);
        var link = safe(p.permalink);
        if (link) row.appendChild(h('a', { href: link, target: '_blank', rel: 'noopener noreferrer', text: t('pub.viewPost') }));
        if (p.status === 'pending' || p.status === 'retrying' || p.status === 'processing') row.appendChild(h('span', { cls: 'appub-note', text: t('pub.queued') }));
        if (p.error) row.appendChild(h('span', { cls: 'appub-note', text: String(p.error).slice(0, 300) }));
        result.appendChild(row);
      });
    }
    function validate() {
      var p = payload();
      if (!p.destinations.length) { AP.toast(t('pub.pickDest'), true); return false; }
      if (st.mode === 'schedule') {
        var ms = zonedToUtc(st.local, st.tz);
        if (ms == null) { AP.toast(t('pub.pickTime'), true); return false; }
        if (ms < Date.now() + 60e3) { AP.toast(t('pub.pastTime'), true); return false; }
      }
      return true;
    }
    checkBtn.addEventListener('click', function () { if (validate()) runPreview(); });
    goBtn.addEventListener('click', function () {
      if (st.busy || !validate()) return;
      st.busy = true; goBtn.disabled = true; checkBtn.disabled = true; goBtn.textContent = t('pub.sending');
      var jobs = st.all ? variantJobs() : [payload()];
      if (!jobs.length) {
        // destinations are picked, but none of them is a network any variant is for
        AP.toast(t(st.all && payload().destinations.length ? 'pub.noVariantForDest' : 'pub.pickDest'), true);
        st.busy = false; goBtn.disabled = false; checkBtn.disabled = false; syncGo(); return;
      }
      var posts = [];
      var chain = Promise.resolve();
      if (errBox && errBox.parentNode) errBox.parentNode.removeChild(errBox);
      errBox = null;
      jobs.forEach(function (body) {
        chain = chain.then(function () {
          // quiet: a refusal is shown once, in the sheet (below), not again as a toast
          // that would sit over the sheet's own message and buttons
          return api('/publish', { method: 'POST', body: body, quiet: true }).then(function (r) {
            posts = posts.concat((r && r.posts) || []); showResults(posts);
            if (r && r.held_for_approval) st.held = true;
          }, function (e) {
            if (e && e.data && e.data.detail && e.data.detail.destinations) { st.plan = { destinations: e.data.detail.destinations }; renderRight(); }
            throw e;
          });
        });
      });
      chain.then(function () {
        AP.toast(st.held ? t('pub.heldForApproval')
          : st.mode === 'schedule' ? t('pub.status.scheduled') : t('pub.publish') + ' ✓');
        st.held = false;
        key = randKey();
        if (calendar.refresh) calendar.refresh();
      }, function (e) {
        // keep the reason in the sheet (the toast fades): e.g. the plan's publish limit
        var line = h('div', { cls: 'error', role: 'alert', text: refusalText(e) });
        errBox = h('div', { cls: 'appub-iss' }, [line]);
        result.appendChild(errBox);
        keepTranslated(line, function () { line.textContent = refusalText(e); });
      }).then(function () { st.busy = false; goBtn.disabled = false; checkBtn.disabled = false; syncGo(); });
    });

    Promise.all([specs(), api('/publish/destinations?brand=' + encodeURIComponent(brand.slug), { quiet: true }).catch(function () { return {}; })])
      .then(function (res) {
        st.specs = res[0] || {};
        var r = res[1] || {};
        st.dests = r.destinations || [];
        if (r.timezone) st.tz = r.timezone;
        st.dests.forEach(function (d) { if (d.last_used && d.usable) st.picked[d.id] = true; });
        var usable = st.dests.filter(function (d) { return d.usable; });
        if (!Object.keys(st.picked).length && usable.length === 1) st.picked[usable[0].id] = true;
        renderLeft(); renderRight(); syncGo(); schedulePreview();
      });
    renderLeft(); renderRight(); syncGo();
    return ui;
  }

  // Hook the studio's Publish buttons (cards and the video result call the global pub()).
  var lastClick = null;
  document.addEventListener('click', function (e) { lastClick = e.target; }, true);
  function openFromClick(target) {
    var brand = brandNow();
    var card = target && target.closest && target.closest('#results .card');
    if (card) {
      var cards = Array.prototype.slice.call(document.querySelectorAll('#results .card'));
      var vs = W.__variants || [];
      var v = vs[cards.indexOf(card)];
      if (v) {
        var c = fromVariant(v);
        // while the studio is still generating, "Publish all variants" would send only the
        // finished ones: offer this card's variant alone until the run is over
        var waiting = typeof AP.generating === 'function' && !!AP.generating();
        return openSheet({ brand: brand, caption: c.caption, link: c.link, media: c.media, cta: c.cta, objective: c.objective,
                           headline: c.headline, description: c.description, concept_id: c.concept_id,
                           variants: waiting ? [v] : vs, kind: 'variant', waiting: waiting });
      }
    }
    var vbox = target && target.closest && target.closest('#vidOut');
    if (vbox) {
      var vid = vbox.querySelector('video');
      var path = vid && mediaPath(vid.getAttribute('src'));
      return openSheet({ brand: brand, caption: '', media: path ? [{ type: 'video', url: path }] : [], kind: 'video' });
    }
    return openSheet({ brand: brand, caption: '', media: [] });
  }
  W.pub = function () { var tgt = lastClick; lastClick = null; return openFromClick(tgt); };

  // ----------------------------------------------------- Content calendar --
  var MOVABLE = ['pending', 'scheduled', 'retrying', 'scheduled_remote', 'failed', 'needs_reconnect'];
  var calendar = { mode: 'month', cursor: new Date(), status: '', scope: 'brand', host: null, refresh: null, focus: '' };
  // The dashboard's mini calendar opens this view on a day: {date:'YYYY-MM-DD'} moves the
  // cursor there (month or week) and marks that day until the user navigates away.
  if (AP.on) AP.on('calendar:goto', function (d) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String((d && d.date) || ''));
    if (!m) return;
    var day = new Date(+m[1], +m[2] - 1, +m[3]);
    if (isNaN(day.getTime()) || day.getDate() !== +m[3]) return;
    calendar.cursor = day; calendar.focus = m[0];
    if (d.scope === 'all' || d.scope === 'brand') calendar.scope = d.scope;
  });
  function startOfDay(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }
  function addDays(d, n) { return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, d.getHours(), d.getMinutes()); }
  function weekStart(d) { var s = startOfDay(d); return addDays(s, -((s.getDay() + 6) % 7)); }   // Monday
  function dayKey(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function postTime(p) { return p.scheduled_for || p.posted_at || p.created_at; }
  function range() {
    if (calendar.mode === 'week') { var s = weekStart(calendar.cursor); return [s, addDays(s, 7)]; }
    var first = new Date(calendar.cursor.getFullYear(), calendar.cursor.getMonth(), 1);
    var s2 = weekStart(first);
    return [s2, addDays(s2, 42)];
  }
  function locale() { try { return (AP.i18n && AP.i18n.locale && AP.i18n.locale()) || undefined; } catch (_) { return undefined; } }

  function renderCalendar(host) {
    calendar.host = host;
    clear(host);
    if (host.classList) host.classList.add('appub-cal');
    var r = range();
    var title = calendar.mode === 'week'
      ? r[0].toLocaleDateString(locale(), { day: 'numeric', month: 'short' }) + ' – ' + addDays(r[1], -1).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' })
      : calendar.cursor.toLocaleDateString(locale(), { month: 'long', year: 'numeric' });
    function nav(n) {
      return function () {
        var c = calendar.cursor;
        calendar.focus = '';
        calendar.cursor = calendar.mode === 'week' ? addDays(c, 7 * n) : new Date(c.getFullYear(), c.getMonth() + n, 1);
        renderCalendar(host);
      };
    }
    var seg = h('div', { cls: 'appub-seg' }, ['month', 'week'].map(function (m) {
      return h('button', { type: 'button', cls: calendar.mode === m ? 'on' : '', text: t('pub.' + m),
        onclick: function () { calendar.mode = m; renderCalendar(host); } });
    }));
    var stSel = h('select', { 'aria-label': t('pub.allStatuses') });
    [''].concat(['scheduled', 'scheduled_remote', 'pending', 'processing', 'retrying', 'posted', 'failed', 'needs_reconnect']).forEach(function (s) {
      var o = h('option', { value: s, text: s ? t('pub.status.' + s) : t('pub.allStatuses') });
      if (s === calendar.status) o.selected = true; stSel.appendChild(o);
    });
    stSel.addEventListener('change', function () { calendar.status = stSel.value; renderCalendar(host); });
    var scSel = h('select');
    [['brand', t('pub.thisBrand')], ['all', t('pub.allBrandsFilter')]].forEach(function (x) {
      var o = h('option', { value: x[0], text: x[1] }); if (x[0] === calendar.scope) o.selected = true; scSel.appendChild(o);
    });
    scSel.addEventListener('change', function () { calendar.scope = scSel.value; renderCalendar(host); });
    host.appendChild(h('div', { cls: 'appub-cal-tb' }, [h('h2', { text: title }),
      h('button', { cls: 'btn ghost sm nav', type: 'button', text: '‹', title: t('pub.prev'), 'aria-label': t('pub.prev'), onclick: nav(-1) }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.today'), onclick: function () { calendar.cursor = new Date(); renderCalendar(host); } }),
      h('button', { cls: 'btn ghost sm nav', type: 'button', text: '›', title: t('pub.next'), 'aria-label': t('pub.next'), onclick: nav(1) }),
      seg, scSel, stSel]));
    var grid = h('div', { cls: 'appub-grid' + (calendar.mode === 'week' ? ' week' : '') });
    host.appendChild(grid);
    // status key, in the same colours as the chips (and the dashboard's mini calendar)
    host.appendChild(h('div', { cls: 'appub-legend' }, ['scheduled', 'posted', 'awaiting_approval', 'failed', 'planned'].map(function (s) {
      return h('span', { cls: s }, [h('i'), t(s === 'planned' ? 'pub.planned' : 'pub.status.' + s)]);
    })));
    host.appendChild(h('div', { cls: 'appub-note', text: t('pub.dragHint') }));
    var monday = weekStart(new Date());
    for (var i = 0; i < 7; i++) grid.appendChild(h('div', { cls: 'appub-dow', text: addDays(monday, i).toLocaleDateString(locale(), { weekday: 'short' }) }));
    var days = {};
    var today = dayKey(new Date());
    for (var d = r[0]; d < r[1]; d = addDays(d, 1)) {
      var out = calendar.mode === 'month' && d.getMonth() !== calendar.cursor.getMonth();
      var cell = h('div', { cls: 'appub-day empty' + (out ? ' out' : '') + (dayKey(d) === today ? ' today' : '') },
        [h('span', { cls: 'dn', text: calendar.mode === 'week' || window.innerWidth <= 640
          ? d.toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'short' }) : String(d.getDate()) })]);
      cell.dataset.day = dayKey(d);
      // aria-current="date" means today; the day the dashboard opened is named in hidden text
      if (dayKey(d) === today) cell.setAttribute('aria-current', 'date');
      if (calendar.focus && dayKey(d) === calendar.focus) {
        cell.classList.add('focus');
        cell.appendChild(h('span', { cls: 'sr-only', text: t('pub.focusDay') }));
      }
      wireDrop(cell, new Date(d.getTime()));
      days[dayKey(d)] = cell;
      grid.appendChild(cell);
    }
    var b = brandNow();
    var q = '/publish/posts?start=' + encodeURIComponent(r[0].toISOString()) + '&end=' + encodeURIComponent(r[1].toISOString());
    if (calendar.scope === 'brand' && b && b.slug) q += '&brand=' + encodeURIComponent(b.slug);
    if (calendar.status) q += '&status=' + encodeURIComponent(calendar.status);
    // planned creatives (campaign planner slots) sit beside the real posts
    var pq = '/campaign-plans/slots?start=' + dayKey(r[0]) + '&end=' + dayKey(addDays(r[1], -1));
    if (calendar.scope === 'brand' && b && b.slug) pq += '&brand=' + encodeURIComponent(b.slug);
    var planned = api(pq, { quiet: true }).then(null, function () { return { slots: [] }; });
    Promise.all([api(q, { quiet: true }), specs(), planned]).then(function (all) {
      var res = all[0];
      var posts = ((res && res.posts) || []).slice().sort(function (a, c) { return String(postTime(a)).localeCompare(String(postTime(c))); });
      var any = false;
      posts.forEach(function (p) {
        var when = new Date(postTime(p));
        if (isNaN(when.getTime())) return;
        var cell = days[dayKey(when)];
        if (!cell) return;
        any = true;
        cell.classList.remove('empty');
        cell.appendChild(chip(p, when));
      });
      ((all[2] && all[2].slots) || []).forEach(function (sl) {
        var cell = days[sl.date];
        if (!cell || sl.status === 'skipped') return;
        any = true;
        cell.classList.remove('empty');
        cell.appendChild(planChip(sl));
      });
      if (!any) grid.appendChild(h('div', { cls: 'appub-note', style: 'grid-column:1/-1;padding:10px', text: t('pub.empty') }));
    }, function (e) { host.appendChild(h('div', { cls: 'appub-warn', text: e.message })); });
  }
  calendar.refresh = function () { if (calendar.host && calendar.host.isConnected) renderCalendar(calendar.host); };

  function chip(p, when) {
    var movable = MOVABLE.indexOf(p.status) >= 0;
    var c = h('div', { role: 'button', tabindex: '0', cls: 'appub-chip ' + (p.status || ''), draggable: movable ? 'true' : null,
      title: t('pub.status.' + p.status) + ' · ' + (p.target_name || p.platform || '') },
      [h('span', { cls: 'tm', text: when.toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit' }) }),
        netBadge(p.platform),
        h('span', { cls: 'tx', text: p.caption || p.target_name || '' })]);
    c.addEventListener('click', function () { openPost(p); });
    c.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openPost(p); } });
    if (movable) c.addEventListener('dragstart', function (e) {
      e.dataTransfer.setData('text/plain', p.id);
      e.dataTransfer.effectAllowed = 'move';
      calendar.drag = p;
    });
    return c;
  }
  // a campaign-plan slot: opens the plan at that slot; dragging it moves the slot's day
  function planChip(sl) {
    var c = h('div', { role: 'button', tabindex: '0', cls: 'appub-chip planned ' + (sl.status || ''), draggable: 'true',
      title: t('pub.planned') + ' · ' + (sl.platform || '') + (sl.holiday ? ' · ' + sl.holiday : '') },
      [h('span', { cls: 'tm', text: '◇' }), netBadge(sl.platform), h('span', { cls: 'tx', text: sl.theme || sl.hook || '' })]);
    function go() { if (W.AdPilotPlanner) W.AdPilotPlanner.open(sl.plan_id, sl.sid); }
    c.addEventListener('click', go);
    c.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    c.addEventListener('dragstart', function (e) { e.dataTransfer.setData('text/plain', sl.sid); e.dataTransfer.effectAllowed = 'move'; calendar.drag = sl; });
    return c;
  }
  function wireDrop(cell, day) {
    cell.addEventListener('dragover', function (e) { if (calendar.drag) { e.preventDefault(); cell.classList.add('over'); } });
    cell.addEventListener('dragleave', function () { cell.classList.remove('over'); });
    cell.addEventListener('drop', function (e) {
      e.preventDefault(); cell.classList.remove('over');
      var p = calendar.drag; calendar.drag = null;
      if (!p) return;
      if (p.plan_id) {                                   // a planned creative: move its day
        var nk = dayKey(day);
        if (nk === p.date) return;
        api('/campaign-plans/' + encodeURIComponent(p.plan_id) + '/slots/' + encodeURIComponent(p.sid),
          { method: 'PATCH', body: { date: nk } })
          .then(function () { AP.toast(t('pub.planMoved')); calendar.refresh(); }, function () { calendar.refresh(); });
        return;
      }
      var old = new Date(postTime(p));
      var nd = new Date(day.getFullYear(), day.getMonth(), day.getDate(), old.getHours(), old.getMinutes());
      if (dayKey(nd) === dayKey(old)) return;
      if (nd.getTime() < Date.now() + 60e3) { AP.toast(t('pub.pastTime'), true); return; }
      reschedule(p, nd.toISOString(), p.timezone || null);
    });
  }
  function reschedule(p, iso, tz) {
    return api('/publish/posts/' + encodeURIComponent(p.id), { method: 'PATCH', body: { scheduled_for: iso, timezone: tz } })
      .then(function () { AP.toast(t('pub.moved')); calendar.refresh(); return true; }, function () { calendar.refresh(); return false; });
  }

  function openPost(p) {
    var ui = overlay('sm');
    ui.sheet.appendChild(h('div', { cls: 'appub-head' }, [h('h2', { text: (p.target_name || p.platform || '') }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.close'), onclick: ui.close })]));
    var body = h('div', { cls: 'appub-body one' });
    ui.sheet.appendChild(body);
    var lc = p.result && p.result.raw && p.result.raw.link_card;
    body.appendChild(h('div', { cls: 'appub-row' }, [statusPill(p.status), h('span', { cls: 'appub-net', text: t('pub.fmt.' + ((lc && lc.format) || p.format || 'post')) }),
      h('span', { cls: 'appub-note', text: fmtTime(postTime(p)) + (p.timezone ? ' · ' + p.timezone : '') })]));
    var m = (p.media || [])[0];
    var src = m && safe(m.url || (m.media_id ? (m.type === 'video' ? '/video/file/' : '/gallery/') + m.media_id : ''), m.type === 'video' ? null : 'img');
    if (src) body.appendChild(h('div', { cls: 'appub-pv' }, [h('div', { cls: 'md' }, [m.type === 'video'
      ? h('video', { src: src, controls: true, playsinline: true, preload: 'metadata' }) : h('img', { src: src, alt: m.alt || '' })])]));
    if (p.caption) body.appendChild(h('div', { cls: 'appub-pv' }, [h('div', { cls: 'cp', text: p.caption })]));
    if (p.error) body.appendChild(h('div', { cls: 'appub-warn', text: String(p.error) }));
    if (p.attempts) body.appendChild(h('div', { cls: 'appub-note', text: t('pub.attempts') + ': ' + p.attempts }));
    if (lc) {                                   // the link card: what Facebook really published
      var why = lc.refused || lc.reason || '…';
      var went = lc.format === 'post' ? t('pub.card.went.photo') : (lc.custom_picture ? t('pub.card.went.link') : t('pub.card.went.plain'));
      went = went.replace('{button}', t('pub.btn.' + (lc.button || 'LEARN_MORE'))).replace('{reason}', why);
      if (!lc.button && lc.note && /button/i.test(lc.note)) went += ' ' + t('pub.card.went.nobtn').replace('{reason}', lc.note.replace(/^[^:]*:\s*/, ''));
      body.appendChild(h('div', { cls: lc.custom_picture ? 'appub-note' : 'appub-warn', text: went }));
    }
    // a live post is not draggable (the network cannot re-date it): say so instead of leaving a silent chip
    if (MOVABLE.indexOf(p.status) < 0) body.appendChild(h('div', { cls: 'appub-warn', text: t('pub.liveNote') }));
    var link = safe(p.permalink);
    var acts = h('div', { cls: 'appub-foot' });
    if (link) acts.appendChild(h('a', { cls: 'btn ghost', href: link, target: '_blank', rel: 'noopener noreferrer', text: t('pub.viewPost') }));
    if (['failed', 'needs_reconnect', 'retrying'].indexOf(p.status) >= 0) {
      acts.appendChild(h('button', { cls: 'btn ghost', type: 'button', text: t('pub.retry'), onclick: function () {
        api('/publish/posts/' + encodeURIComponent(p.id) + '/retry', { method: 'POST' }).then(function (np) {
          AP.toast(t('pub.status.' + ((np && np.status) || 'pending'))); ui.close(); calendar.refresh();
        }, function () {});
      } }));
    }
    if (p.status === 'needs_reconnect') acts.appendChild(h('button', { cls: 'btn ghost', type: 'button', text: t('pub.reconnect'), onclick: startConnect }));
    if (MOVABLE.indexOf(p.status) >= 0) {
      var tz = p.timezone || localTz();
      var base = Date.parse(postTime(p));
      if (!(base > Date.now())) base = Math.ceil((Date.now() + 3600e3) / 900e3) * 900e3;
      var dt = h('input', { type: 'datetime-local', step: '60' });
      dt.value = utcToZoned(base, tz);
      body.appendChild(h('div', { cls: 'appub-k', text: t('pub.reschedule') + ' (' + tz + ')' }));
      body.appendChild(h('div', { cls: 'appub-row' }, [dt, h('button', { cls: 'btn pri sm', type: 'button', text: t('pub.save'), onclick: function () {
        var ms = zonedToUtc(dt.value, tz);
        if (ms == null) { AP.toast(t('pub.pickTime'), true); return; }
        if (ms < Date.now() + 60e3) { AP.toast(t('pub.pastTime'), true); return; }
        reschedule(p, new Date(ms).toISOString(), tz).then(function (ok) { if (ok) ui.close(); });
      } })]));
    }
    if (p.status !== 'publishing') {
      acts.appendChild(h('button', { cls: 'btn ghost', type: 'button', text: t('pub.delete'), onclick: function () {
        if (!W.confirm(t('pub.confirmDelete'))) return;
        var path = '/publish/posts/' + encodeURIComponent(p.id);
        api(path, { method: 'DELETE', quiet: true }).then(null, function (e) {
          if (e && e.status === 502 && W.confirm(t('pub.confirmForce'))) return api(path + '?force=true', { method: 'DELETE' });
          AP.toast(e, true); throw e;
        }).then(function () { AP.toast(t('pub.deleted')); ui.close(); calendar.refresh(); }, function () {});
      } }));
    }
    ui.sheet.appendChild(acts);
  }

  if (AP.registerView) AP.registerView({ id: 'calendar', label: 'pub.calendar', icon: 'calendar', order: 20, render: renderCalendar });

  // -------------------------------------------------- Connections panel --
  function renderConnections(host) {
    clear(host);
    host.appendChild(h('p', { cls: 'sub', text: t('pub.connSub') }));
    var warn = h('div'), list = h('div');
    host.appendChild(warn);
    host.appendChild(h('div', { cls: 'appub-row', style: 'margin-bottom:12px' }, [
      h('button', { cls: 'btn pri', type: 'button', text: t('pub.connect'), onclick: startConnect })]));
    host.appendChild(list);
    api('/publish/status', { quiet: true }).then(function (s) {
      if (!s) return;
      if (!s.meta_app_configured) warn.appendChild(h('div', { cls: 'appub-warn', text: t('pub.warnApp') }));
      if (!s.public_origin_configured) warn.appendChild(h('div', { cls: 'appub-warn', text: t('pub.warnOrigin') }));
      if (!s.scheduler_configured) warn.appendChild(h('div', { cls: 'appub-warn', text: t('pub.warnScheduler') }));
    }, function () {});
    Promise.all([api('/publish/connections', { quiet: true }), api('/brands', { quiet: true }).catch(function () { return []; })])
      .then(function (res) {
        var conns = (res[0] && res[0].connections) || [];
        ((res[0] && res[0].networks) || []).forEach(function (n) {
          if (n && n.name) { state.labels = state.labels || {}; state.labels[n.name] = state.labels[n.name] || n; }
        });
        var brands = Array.isArray(res[1]) ? res[1] : [];
        if (!conns.length) list.appendChild(h('div', { cls: 'appub-note', text: t('pub.noConn') }));
        conns.forEach(function (c) { list.appendChild(connRow(c, brands, host)); });
      }, function (e) { list.appendChild(h('div', { cls: 'appub-warn', text: e.message })); });
    host.appendChild(tokenForm(host));
  }
  // Advanced, moved here from the old core "Social accounts" panel so each network has one
  // place in Settings: connect a Facebook Page or an Instagram business account with its ID
  // and an access token pasted by hand (POST /connections/{meta|instagram}). The token is
  // write-only (never read back); the account then appears in the list above, with Check,
  // Default, brand mapping and Disconnect like any other.
  var TOKEN_TARGETS = [['meta', 'Facebook Page', 'conn.pageId', 'conn.pageHint'],
    ['instagram', 'Instagram', 'conn.igId', 'conn.igHint']];
  function tokenForm(host) {
    var det = h('details', { cls: 'appub-adv' }, [h('summary', { text: t('conn.advanced') })]);
    TOKEN_TARGETS.forEach(function (d) {
      var target = h('input', { cls: 'inp', type: 'text', inputmode: 'numeric', placeholder: t(d[2]), 'aria-label': t(d[2]), autocomplete: 'off' });
      var token = h('input', { cls: 'inp', type: 'password', placeholder: t('conn.token'), 'aria-label': t('conn.token'), autocomplete: 'off' });
      var save = h('button', { cls: 'btn pri sm', type: 'button', text: t('conn.connect'), onclick: function () {
        var id = target.value.trim(), tok = token.value.trim();
        if (!id) { AP.toast(t('conn.idFirst'), true); target.focus(); return; }
        api('/connections/' + encodeURIComponent(d[0]), { method: 'POST', body: { target: id, token: tok || undefined } })
          .then(function () { AP.toast(t('conn.saved')); renderConnections(host); }, function () {});
      } });
      det.appendChild(h('div', { cls: 'appub-tok' }, [h('div', { cls: 'nm', text: d[1] }),
        h('div', { cls: 'appub-tokrow' }, [target, token]),
        h('div', { cls: 'appub-note', text: t(d[3]) }),
        h('div', { cls: 'appub-row', style: 'margin-top:8px' }, [save])]));
    });
    return det;
  }
  function connRow(c, brands, host) {
    var stName = c.connected ? (c.status || 'connected') : 'needs_reconnect';
    var top = h('div', { cls: 'top' }, [netBadge(c.platform, c),
      h('span', { cls: 'nm', text: (c.name || c.username || c.target || c.id) + (c.username && c.name && c.username !== c.name ? ' · @' + c.username : '') }),
      statusPill(stName, 'pub.conn.')]);
    if (c.primary) top.appendChild(h('span', { cls: 'pillx', text: t('pub.default') }));
    var row = h('div', { cls: 'appub-conn' }, [top]);
    var meta = [];
    if (c.expires_at) meta.push(t('pub.expires') + ': ' + fmtTime(c.expires_at));
    if ((c.missing_scopes || []).length) meta.push(t('pub.missingScopes') + ': ' + c.missing_scopes.join(', '));
    if (c.status_reason) meta.push(String(c.status_reason));
    if (meta.length) row.appendChild(h('div', { cls: 'appub-note', text: meta.join(' · ') }));
    var acts = h('div', { cls: 'appub-row', style: 'margin-top:8px' });
    if (stName === 'needs_reconnect' || stName === 'expiring') acts.appendChild(h('button', { cls: 'btn pri sm', type: 'button', text: t('pub.reconnect'), onclick: startConnect }));
    acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.checkConn'), onclick: function () {
      api('/publish/connections/' + encodeURIComponent(c.id) + '/check', { method: 'POST' }).then(function () { renderConnections(host); }, function () {});
    } }));
    if (!c.primary) acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.makeDefault'), onclick: function () {
      api('/publish/connections/' + encodeURIComponent(c.id), { method: 'PUT', body: { primary: true } }).then(function () { renderConnections(host); }, function () {});
    } }));
    acts.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.disconnect'), onclick: function () {
      if (!W.confirm(t('pub.confirmDisconnect'))) return;
      api('/publish/connections/' + encodeURIComponent(c.id), { method: 'DELETE' }).then(function () { renderConnections(host); }, function () {});
    } }));
    row.appendChild(acts);
    if (c.platform === 'meta' && c.connected) row.appendChild(ownershipCheck(c, brands));
    if (brands.length) {
      var det = h('details', null, [h('summary', { text: t('pub.brands') + ' (' + ((c.brands || []).length || '∗') + ')' })]);
      var boxes = brands.map(function (b) {
        var cb = h('input', { type: 'checkbox', value: b.slug });
        cb.checked = (c.brands || []).indexOf(b.slug) >= 0;
        det.appendChild(h('label', null, [cb, b.name || b.slug]));
        return cb;
      });
      det.appendChild(h('div', { style: 'margin-top:8px' }, [h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.save'), onclick: function () {
        var sel = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
        api('/publish/connections/' + encodeURIComponent(c.id), { method: 'PUT', body: { brands: sel } })
          .then(function () { AP.toast(t('pub.saved')); renderConnections(host); }, function () {});
      } })]));
      row.appendChild(det);
    }
    return row;
  }
  // Why Facebook refuses the creative on the link card (GET /publish/connections/{id}/
  // link-ownership): the Page the sign-in posts as, its business, the domains verified
  // there, Facebook's own answer for the brand's website and the one step that is
  // missing (pub.own.d.<diagnosis>). Owner-only like the rest of the panel.
  function ownershipCheck(c, brands) {
    var box = h('div', { cls: 'appub-own' });
    var mapped = (c.brands && c.brands.length) ? brands.filter(function (b) { return c.brands.indexOf(b.slug) >= 0; }) : brands;
    if (!mapped.length) mapped = brands;
    var sel = null;
    if (mapped.length > 1) {
      sel = h('select', { cls: 'inp sm', 'aria-label': t('pub.own.brand'), title: t('pub.own.brand') });
      mapped.forEach(function (b) { sel.appendChild(h('option', { value: b.slug, text: b.name || b.slug })); });
      var cur = brandNow();     // the brand open in the studio first, when the Page may post for it
      if (cur && cur.slug && mapped.some(function (b) { return b.slug === cur.slug; })) sel.value = cur.slug;
    }
    var out = h('div');
    var btn = h('button', { cls: 'btn ghost sm', type: 'button', text: t('pub.own.btn'), title: t('pub.own.hint'), onclick: function () {
      var slug = sel ? sel.value : (mapped[0] && mapped[0].slug);
      clear(out); out.appendChild(h('div', { cls: 'appub-note', text: t('pub.own.loading') }));
      btn.disabled = true;
      api('/publish/connections/' + encodeURIComponent(c.id) + '/link-ownership' + (slug ? '?brand=' + encodeURIComponent(slug) : ''), { quiet: true })
        .then(function (d) { btn.disabled = false; clear(out); out.appendChild(ownershipView(d || {})); },
          function (e) { btn.disabled = false; clear(out); out.appendChild(h('div', { cls: 'appub-warn', text: (e && e.message) || t('pub.own.unknown') })); });
    } });
    var line = h('div', { cls: 'appub-row', style: 'margin-top:8px' }, [btn]);
    if (sel) line.appendChild(sel);
    box.appendChild(line);
    box.appendChild(h('div', { cls: 'appub-note', text: t('pub.own.hint') }));
    box.appendChild(out);
    return box;
  }
  function ownershipView(d) {
    var page = d.page || {}, biz = d.business || {};
    var dl = h('div', { cls: 'appub-note' });
    function kv(k, v) { dl.appendChild(h('div', null, [h('b', { text: t(k) + ': ' }), String(v)])); }
    kv('pub.own.page', page.id ? (page.name || '') + ' (' + page.id + ')' : (d.connection_page_id || '—'));
    kv('pub.own.business', biz.id ? (biz.name || '') + ' (' + biz.id + ')' : t('pub.own.none'));
    if (biz.id) kv('pub.own.domains', d.domains == null ? t('pub.own.unreadable') : (d.domains.length ? d.domains.join(', ') : t('pub.own.none')));
    var answer = d.owned === true ? 'pub.own.yes' : d.owned === false ? 'pub.own.no' : 'pub.own.unknown';
    kv('pub.own.site', (d.domain || d.link || '—') + ' · ' + t(answer) + (d.reason && d.owned !== true ? ' (' + d.reason + ')' : ''));
    var code = String(d.diagnosis || 'unknown');
    if (!/^[a-z_]+$/.test(code) || t('pub.own.d.' + code) === 'pub.own.d.' + code) code = 'unknown';
    var vars = { page: page.name || t('pub.own.page'), id: page.id || d.connection_page_id || '?', business: biz.name ? biz.name + ' (' + biz.id + ')' : t('pub.own.none'),
      domains: (d.domains && d.domains.length) ? d.domains.join(', ') : t('pub.own.none'), domain: d.domain || d.link || '?', reason: d.reason || '' };
    var wrap = h('div');
    wrap.appendChild(dl);
    wrap.appendChild(h('div', { cls: code === 'ok' ? 'appub-note' : 'appub-warn', text: tv('pub.own.d.' + code, vars) }));
    return wrap;
  }
  if (AP.registerSettingsPanel) AP.registerSettingsPanel({ id: 'publish-connections', title: 'pub.connections', order: 10, render: renderConnections });

  // Back from the Meta login: /app?connect=meta&status=connected|denied|badstate|error
  try {
    var qs = new URLSearchParams(W.location.search);
    if (qs.get('connect') === 'meta' || qs.get('connect') === 'instagram') {
      var ok = qs.get('status') === 'connected';
      AP.toast(ok ? t('pub.connectedOk') : t('pub.connectFailed'), !ok);
      qs.delete('connect'); qs.delete('status');
      var rest = qs.toString();
      if (W.history && W.history.replaceState) W.history.replaceState(null, '', W.location.pathname + (rest ? '?' + rest : '') + W.location.hash);
    }
  } catch (_) {}

  // ------------------------------------------- one click: "Publish all" (R3) --
  // Every generated variant goes to every connected destination of its own network at
  // the server's smart default times (POST /publish/all, rule in publish/slots.py). No
  // mode or confirm step: the toast that follows carries Undo (cancels the batch) and a
  // link to the calendar. Nothing connected yet -> the connect flow instead.
  function tv(k, vars) {
    var s = AP.t ? AP.t(k, vars) : k;
    return String(s).replace(/\{(\w+)\}/g, function (m, n) { return vars && vars[n] != null ? String(vars[n]) : m; });
  }
  function plural(base, n, vars) {
    var form = 'other';
    try { form = new Intl.PluralRules((AP.i18n && AP.i18n.locale && AP.i18n.locale()) || 'en').select(Number(n) || 0); } catch (_) {}
    var k = base + '.' + form;
    if (!AP.t || AP.t(k) === k) k = base + '.other';
    return tv(k, Object.assign({ n: n }, vars || {}));
  }
  function openCalendar() { if (W.switchView) W.switchView('ext-calendar'); }
  function openConnect() {
    AP.toast(t('pub.connectFirst'));
    if (W.switchView) W.switchView('settings');
    setTimeout(function () {
      var el = document.querySelector('#ext-set-publish-connections') || document.querySelector('#ext-set-networks');
      var still = false;   // reduced motion: an explicit 'smooth' would ignore the CSS rule
      try { still = !!(W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (_) {}
      if (el && el.scrollIntoView) el.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
      var b = el && el.querySelector && el.querySelector('button');
      if (b && b.focus) b.focus();
    }, 60);
  }
  function batchMessage(res) {
    var sm = (res && res.summary) || {};
    var n = sm.count || ((res && res.posts) || []).length;
    var main = res && res.held_for_approval ? plural('pub.allHeld', n)
      : plural('pub.allDone', n, { first: fmtTime(sm.first) });
    var notes = [];
    var nets = Object.keys(sm.networks || {}).map(function (p) { return netInfo(p, state.labels).label + ' ' + sm.networks[p]; });
    if (nets.length) notes.push(nets.join(' · '));
    if (sm.limited_by_quota) notes.push(plural(sm.limited_by === 'overage_cap' ? 'pub.allCapLimited' : 'pub.allLimited', sm.limited_by_quota));
    if ((sm.skipped || []).length) notes.push(plural('pub.allSkipped', sm.skipped.length));
    return { main: main, notes: notes };
  }
  function batchToast(res) {
    var host = document.querySelector('#toasts') || document.body;
    var box = h('div', { cls: 'toast appub-toast', role: 'status', 'aria-live': 'polite' });
    var msg = h('div', { cls: 'appub-tmsg' });
    function paintMsg() {
      var mm = batchMessage(res);
      while (msg.firstChild) msg.removeChild(msg.firstChild);
      msg.appendChild(h('span', { text: mm.main }));
      mm.notes.forEach(function (x) { msg.appendChild(h('small', { text: x })); });
    }
    paintMsg();
    var timer = null;
    // Keyboard users: the toast sits at the end of the page, dozens of Tabs away, and goes
    // in 15 s. When Publish all was pressed from the keyboard, focus moves to the toast
    // (one Tab to Undo); the timer waits while focus or the pointer is on it, and closing
    // it returns focus to the button.
    var opener = document.activeElement;
    var byKeys = false;
    try { byKeys = !!(opener && opener.matches && opener.matches(':focus-visible')); } catch (_) { byKeys = false; }
    function arm() { if (timer) clearTimeout(timer); timer = setTimeout(dismiss, 15000); }
    function pause() { if (timer) clearTimeout(timer); timer = null; }
    function dismiss() {
      if (timer) clearTimeout(timer);
      var had = box.contains(document.activeElement);
      if (box.parentNode) box.parentNode.removeChild(box);
      if (had && opener && opener.focus && document.contains(opener)) opener.focus();
    }
    var undo = h('button', { cls: 'appub-undo', type: 'button', text: t('pub.undo'), onclick: function () {
      undo.disabled = true;
      api('/publish/groups/' + encodeURIComponent(res.group_id), { method: 'DELETE' }).then(function (r) {
        dismiss();
        // the server lists the posts it could not cancel (live, being sent, or kept by the network)
        var kept = r && Array.isArray(r.kept) ? r.kept.length : 0;
        AP.toast(kept ? plural('pub.undoneKept', kept, { canceled: (r && r.canceled) || 0 }) : t('pub.undone'));
      }, function () { undo.disabled = false; });
    } });
    var cal = h('button', { type: 'button', text: t('pub.viewCalendar'), onclick: function () { dismiss(); openCalendar(); } });
    var close = h('button', { type: 'button', text: '×', 'aria-label': t('pub.close'), onclick: dismiss });
    var acts = h('div', { cls: 'appub-tacts' }, [undo, cal, close]);
    box.appendChild(msg); box.appendChild(acts);
    keepTranslated(box, function () {
      paintMsg();
      undo.textContent = t('pub.undo'); cal.textContent = t('pub.viewCalendar'); close.setAttribute('aria-label', t('pub.close'));
    });
    host.appendChild(box);
    box.addEventListener('focusin', pause);
    box.addEventListener('focusout', function (e) { if (!box.contains(e.relatedTarget)) arm(); });
    box.addEventListener('mouseenter', pause);
    box.addEventListener('mouseleave', function () { if (!box.contains(document.activeElement)) arm(); });
    box.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.preventDefault(); dismiss(); } });
    arm();                                       // Undo stays possible later from the calendar
    if (byKeys) { box.setAttribute('tabindex', '-1'); box.focus(); }
    return box;
  }
  var allBusy = false;
  function publishAll(ctx) {
    ctx = ctx || {};
    var brand = ctx.brand || brandNow();
    var vs = (ctx.variants || []).slice(0, 60);
    if (!brand || !brand.slug) { AP.toast(t('pub.noDest'), true); return Promise.resolve(null); }
    if (!vs.length || allBusy) return Promise.resolve(null);
    allBusy = true;
    return Promise.all([api('/publish/destinations?brand=' + encodeURIComponent(brand.slug), { quiet: true }), specs()]).then(function (rs) {
      var usable = ((rs[0] && rs[0].destinations) || []).filter(function (d) { return d.usable; });
      if (!usable.length) { openConnect(); return null; }
      var body = { brand: brand.slug, timezone: localTz(), idempotency_key: randKey(),
        variants: vs.map(function (v) {
          var c = fromVariant(v);
          return { platform: String((v && v.platform) || ''), caption: c.caption, link: c.link, media: c.media,
            cta: c.cta, objective: c.objective };
        }) };
      return api('/publish/all', { method: 'POST', body: body, quiet: true }).then(function (res) {
        batchToast(res);
        return res;
      });
    }).then(function (x) { allBusy = false; return x; }, function (e) {
      allBusy = false;
      if (e && e.code === 'no_destination_connected') { openConnect(); return null; }
      AP.toast(e && e.message ? e : t('pub.failed'), true);
      return null;
    });
  }

  W.AdPilotPublish = Object.freeze({ open: openSheet, openCalendar: openCalendar, publishAll: publishAll, util: util });
})(window.AdPilot);
