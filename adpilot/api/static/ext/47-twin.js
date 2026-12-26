// Twin Studio (track: twin). A person's own face and voice, with consent on camera: one
// portrait + a consent clip (the shown sentence with a random code, checked by the
// twin.verify job) -> looks (identity-kept edits), a voice (instant or HD clone) and the
// script studio: scenes the twin says, rendered per aspect by the twin.render job with
// only the edited scenes re-rendered; dubbing makes the same script in another language.
// Routes: /twins, /twins/{id}/consent|looks|voice, /twins/scripts/{id}[/render|/translate].
// Uses only the window.AdPilot API; the DOM is built with textContent, never innerHTML.
(function (AP) {
  if (!AP || typeof document === 'undefined' || !AP.registerView || !AP.i18n) return;

  var STR = {
    en: {

      'tw.replace': "Replace reference",
      'tw.removePhoto': "Remove photo",
      'tw.import': "Import appearance",
      'tw.frame': "Use a photo or pause a video on a clear frame. Only the frame is uploaded. Replacing keeps the old file in the gallery.",
      'tw.removeConfirm': "Delete this source photo from storage? Other projects using it may lose access. Saved looks and voice stay.",
      'tw.permission': "I have permission to use this likeness with this twin and voice.",
      'tw.makeDefault': "Make default",
      'tw.default': "Default",

      'tw.name.h': 'The name of the person this twin is. It is shown in the cast and on the AI label of the clips.',
      'tw.lang.h': 'The language the consent clip is spoken in. The clip is checked by speech recognition in this language.',
      'tw.portrait.h': 'A sharp, front-facing photo with the face clearly visible and a plain background. Looks and clips are derived from this exact face.',
      'tw.consent.pick.h': 'A short video of the person saying the consent sentence shown here, in one take, face visible. Without it no clip is rendered; it protects the person whose face is used.',
      'tw.script.title.h': 'A name for this script, to find it again: “March offer”, “Welcome video”.',
      'tw.script.lang.h': 'The language the twin speaks in this script. The cloned voice follows it; dub into other languages after rendering.',
      'tw.script.rung.h': 'Standard is a natural talking head; premium adds body motion and the most natural lip-sync. Credits per second differ.',
      'tw.script.captions.h': 'Burn captions into the clip from the script, in the brand font. Recommended: most viewers watch without sound.',
      'tw.direction': 'Presenter movement',
      'tw.direction.default': 'Automatic',
      'tw.direction.desk': 'News desk · small hand lift',
      'tw.direction.cafe': 'Café · gesture beside cup',
      'tw.costChanged': 'The estimate increased to {c} credits. Review it before rendering.',
      'tw.recaption': 'Rebuild captions from saved footage · 0 credits',
      'tw.direction.close': 'Close-up · subtle expression',
      'tw.direction.wide': 'Wide shot · open hand',
      'tw.direction.podcast': 'Podcast · gentle nod',
      'tw.direction.h': 'Automatic checks the framing, visible hands and nearby objects on this photo. Choose a movement to override it. Changes require a new render.',
      'tw.scene.look.h': 'Which saved look (outfit and setting) the twin wears in this scene. Change looks between scenes for variety.',
      'tw.scene.broll.h': 'Optional footage shown instead of the twin for part of the scene, for example the product in use, while the voice continues.',
      'tw.scene.ex.1.t': 'Hook',
      'tw.scene.ex.1.b': 'If you run a [business type], stop scrolling: this changes how you [task].',
      'tw.scene.ex.2.t': 'Offer',
      'tw.scene.ex.2.b': 'This week only, [offer] on [product]. Tap the link, it takes thirty seconds.',
      'tw.scene.ex.3.t': 'Close',
      'tw.scene.ex.3.b': 'That’s how we [result] for [customer type]. Send me a message if you want the same.',
      'tw.progress.voice': "Generating voice",
      'tw.progress.film': "Animating avatar",
      'tw.progress.done': "Scene complete",
      'tw.progress.load': "Preparing footage",
      'tw.progress.cut': "Formatting clips",
      'tw.progress.join': "Joining clips",
      'tw.progress.encode': "Encoding video and audio",
      'tw.progress.verify': "Checking audio timing",
      'tw.progress.store': "Saving export",
      'tw.progress.elapsed': "Elapsed",
      'tw.progress.slow': "This step is taking longer than usual.",
      'tw.progress.background': "You can leave and reopen this script later. No need to start again.",
      'tw.progress.offline': "Waiting for a server update.",
'tw.loading': "Loading saved work…", 'tw.readError': "Could not load saved work. Retry before creating anything new.", 'tw.retry': "Retry", 'tw.finish': "Finish saved footage · 0 credits", 'tw.hdGuide': "For HD, include the consent sentence and speak clearly for 20–30 seconds in a quiet room. A new recording must pass verification.", 'tw.replace': "Replace recording", 'tw.checking': "Checking progress…", 'tw.assembly': "Final assembly",
      'tw.checkHD': "Check HD recording · 0 credits", 'tw.hdPass': "{n} audible seconds. The recording passes the local length check. HD acceptance is still subject to the voice service.", 'tw.hdShort': "{n} audible seconds. Please record again with at least 10 seconds of clear speech.", 'tw.oldExport': "Previous export · the scene has changed", 'tw.chooseLook': "Choose a look", 'tw.useLook': "Use this look in a new script", 'tw.roMicro': "Spoken in Romanian as {speech}. Subtitles keep {display}.",
      'tw.nav': 'Twin Studio', 'tw.title': 'Twin Studio', 'tw.sub': 'Your own face and voice, with consent on camera: film yourself saying any script, in any look, in five languages — without a camera day.',
      'tw.unavailable': 'Twin Studio is not available right now.', 'tw.ai': 'Every clip is marked as AI-generated and the networks’ AI flags are set when you publish it.',
      'tw.new': 'New twin', 'tw.name': 'Name', 'tw.name.ph': 'e.g. Dana', 'tw.lang': 'Language of the consent clip',
      'tw.portrait': 'Portrait', 'tw.portrait.hint': 'A sharp, front-facing photo, the face clearly visible; a plain background works best.', 'tw.portrait.pick': 'Choose a photo',
      'tw.create': 'Create the twin', 'tw.creating': 'Creating…', 'tw.limit': 'Your plan keeps up to {n} twins.', 'tw.limit.none': 'Twins are not included in your plan.',
      'tw.empty': 'No twins yet. Add your first: one photo and a short consent clip.', 'tw.back': 'All twins', 'tw.delete': 'Delete twin',
      'tw.confirmDelete': 'Delete this twin? Its looks, voice and reference recording are deleted; finished clips stay in the gallery.',
      'tw.st.consent_pending': 'Consent needed', 'tw.st.checking': 'Checking the clip', 'tw.st.consent_failed': 'Check failed', 'tw.st.ready': 'Ready',
      'tw.consent.h': 'Consent on camera', 'tw.consent.sub': 'Record a clip of {min}–{max} seconds. Read the sentence below aloud, the code digit by digit, then keep talking naturally for about 30 seconds: that recording also becomes the voice reference.',
      'tw.consent.code': 'Your code', 'tw.consent.pick': 'Choose the clip (MP4, up to 32 MB)', 'tw.consent.send': 'Send the clip', 'tw.consent.sending': 'Uploading…',
      'tw.consent.checking': 'Checking the clip: the code must be heard…', 'tw.consent.ok': 'Consent recorded on {d}.', 'tw.consent.clip': 'Clip: {s} s', 'tw.consent.redo': 'Record again',
      'tw.consent.notChecked': 'The spoken code and the clip length are checked; the face match is not checked yet.',
      'tw.looks.h': 'Looks', 'tw.looks.sub': 'Outfit, setting or lighting variants of the portrait, identity kept. {n} credits each, up to {max}.', 'tw.looks.ph': 'e.g. navy blazer in a bright office',
      'tw.looks.add': 'Add a look', 'tw.looks.adding': 'Dressing…', 'tw.looks.portrait': 'Portrait', 'tw.looks.remove': 'Remove', 'tw.looks.failed': 'This look could not be made.',
      'tw.voice.h': 'Voice', 'tw.voice.sub': 'The voice comes from your consent recording.', 'tw.voice.economy': 'Instant voice',
      'tw.voice.economy.d': 'Cloned from the recording at every render. {n} credits once; speech {s} credit per 1,000 characters.', 'tw.voice.premium': 'HD voice clone',
      'tw.voice.replay': 'Play existing scene audio', 'tw.voice.preview': 'One AI audio preview · sends your voice to {provider} · $0.005', 'tw.voice.premium.d': 'A one-time HD clone, then studio-grade speech. {n} credits once; speech {s} credits per 1,000 characters.', 'tw.voice.use': 'Use this voice',
      'tw.voice.cloning': 'Learning the voice…', 'tw.voice.ready': 'Active', 'tw.voice.failed': 'The voice could not be made.', 'tw.voice.notInPlan': 'The HD voice needs a plan with the premium presenter tier.', 'tw.voice.forget': 'Forget the voice',
      'tw.scripts.h': 'Scripts', 'tw.scripts.sub': 'Scenes the twin says, rendered as a clip per cut. Only edited scenes re-render.', 'tw.scripts.new': 'New script', 'tw.scripts.empty': 'No scripts yet.',
      'tw.script.title': 'Title', 'tw.script.title.ph': 'e.g. Everyday bag', 'tw.script.lang': 'Language', 'tw.script.rung': 'Footage tier',
      'tw.rung.economy': 'Economy — {n} credits per 15 s', 'tw.rung.standard': 'Standard — {n} credits per 15 s', 'tw.rung.premium': 'Premium — {n} credits per 15 s',
      'tw.script.aspects': 'Cuts', 'tw.script.captions': 'Captions', 'tw.cap.off': 'Off', 'tw.cap.box': 'Box', 'tw.cap.highlight': 'Highlight', 'tw.cap.oneword': 'One word', 'tw.cap.slam': 'Slam', 'tw.cap.topline': 'Top line',
      'tw.scene': 'Scene {n}', 'tw.scene.ph': 'What the twin says in this scene (up to {n} characters)', 'tw.scene.look': 'Look', 'tw.scene.broll': 'B-roll cutaway (optional, {n} credits)', 'tw.scene.broll.ph': 'e.g. a hiking trail at dawn',
      'tw.scene.add': 'Add a scene', 'tw.scene.remove': 'Remove scene', 'tw.scene.current': 'Rendered', 'tw.scene.changed': 'Will re-render',
      'tw.est': 'About {s} s · {c} credits to render', 'tw.est.free': 'Nothing to re-render.', 'tw.save': 'Save', 'tw.saving': 'Saving…', 'tw.saved': 'Saved.',
      'tw.render': 'Render', 'tw.rendering': 'Rendering…', 'tw.render.done': 'Rendered — {c} credits.', 'tw.render.failed': 'The render failed: {e}',
      'tw.translate': 'Dub into', 'tw.translate.go': 'Make the dubbed script', 'tw.translated': 'Dubbed script created — review the scenes, then render.', 'tw.noLlm': 'Connect an AI writer under Settings to dub a script.',
      'tw.outputs': 'Clips', 'tw.download': 'Download', 'tw.delete.script': 'Delete script', 'tw.confirmDeleteScript': 'Delete this script? Its clips stay in the gallery.',
      'tw.sst.draft': 'Draft', 'tw.sst.rendering': 'Rendering', 'tw.sst.ready': 'Ready', 'tw.sst.failed': 'Failed',
      'tw.needVoice': 'Choose a voice before rendering.', 'tw.needReady': 'Finish the consent first.', 'tw.err.file': 'Choose a file first.', 'tw.err.big': 'The clip is larger than 32 MB.', 'tw.job.failed': 'The job failed.',
      'tw.l.en': 'English', 'tw.l.ro': 'Romanian', 'tw.l.el': 'Greek', 'tw.l.fr': 'French', 'tw.l.de': 'German'
    },
    ro: {

      'tw.replace': "Înlocuiește referința",
      'tw.removePhoto': "Șterge poza",
      'tw.import': "Importă aspectul",
      'tw.frame': "Alege o poză sau oprește videoclipul la un cadru clar. Se încarcă doar cadrul. La înlocuire, poza veche rămâne în galerie.",
      'tw.removeConfirm': "Ștergi poza din stocare? Alte proiecte pot pierde accesul. Aspectele și vocea se păstrează.",
      'tw.permission': "Am permisiunea să folosesc această imagine cu acest geamăn și această voce.",
      'tw.makeDefault': "Setează implicit",
      'tw.default': "Implicit",

      'tw.name.h': 'Numele persoanei al cărei geamăn e acesta. Apare în distribuție și pe eticheta AI a clipurilor.',
      'tw.lang.h': 'Limba în care e rostit clipul de consimțământ. Clipul e verificat prin recunoaștere vocală în această limbă.',
      'tw.portrait.h': 'O fotografie clară, din față, cu fața vizibilă și un fundal simplu. Înfățișările și clipurile sunt derivate exact din această față.',
      'tw.consent.pick.h': 'Un videoclip scurt în care persoana rostește propoziția de consimțământ afișată aici, dintr-o singură filmare, cu fața vizibilă. Fără el nu se randează niciun clip; protejează persoana a cărei față e folosită.',
      'tw.script.title.h': 'Un nume pentru acest scenariu, ca să-l regăsești: „Oferta de martie”, „Video de bun venit”.',
      'tw.script.lang.h': 'Limba în care vorbește geamănul în acest scenariu. Vocea clonată o urmează; dublează în alte limbi după randare.',
      'tw.script.rung.h': 'Standard e un cap vorbitor natural; premium adaugă mișcare a corpului și cea mai naturală sincronizare a buzelor. Creditele pe secundă diferă.',
      'tw.script.captions.h': 'Imprimă subtitrări în clip din scenariu, în fontul brandului. Recomandat: majoritatea privesc fără sunet.',
      'tw.direction': 'Mișcarea prezentatorului',
      'tw.direction.default': 'Automată',
      'tw.direction.desk': 'Știri la pupitru · gest discret',
      'tw.direction.cafe': 'Cafenea · gest lângă ceașcă',
      'tw.costChanged': 'Estimarea a crescut la {c} credite. Verifică înainte de randare.',
      'tw.recaption': 'Refă subtitrările din scenele salvate · 0 credite',
      'tw.direction.close': 'Prim-plan · expresie discretă',
      'tw.direction.wide': 'Plan larg · gest cu palma deschisă',
      'tw.direction.podcast': 'Podcast · ușoară înclinare a capului',
      'tw.direction.h': 'Opțiunea automată analizează încadrarea, mâinile vizibile și obiectele din fotografie. Poți alege manual mișcarea. Schimbarea necesită o nouă randare.',
      'tw.scene.look.h': 'Ce înfățișare salvată (ținută și decor) poartă geamănul în această scenă. Schimbă înfățișările între scene pentru varietate.',
      'tw.scene.broll.h': 'Filmare opțională arătată în locul geamănului pe o parte din scenă, de exemplu produsul în folosire, în timp ce vocea continuă.',
      'tw.scene.ex.1.t': 'Cârlig',
      'tw.scene.ex.1.b': 'Dacă ai un [tip de afacere], oprește-te din derulat: asta schimbă felul în care [sarcină].',
      'tw.scene.ex.2.t': 'Ofertă',
      'tw.scene.ex.2.b': 'Doar săptămâna asta, [oferta] la [produs]. Apasă pe link, durează treizeci de secunde.',
      'tw.scene.ex.3.t': 'Încheiere',
      'tw.scene.ex.3.b': 'Așa obținem [rezultat] pentru [tip de client]. Scrie-mi un mesaj dacă vrei la fel.',
      'tw.progress.voice': "Se generează vocea",
      'tw.progress.film': "Se animă avatarul",
      'tw.progress.done': "Scenă finalizată",
      'tw.progress.load': "Se pregătesc secvențele",
      'tw.progress.cut': "Se formatează clipurile",
      'tw.progress.join': "Se îmbină clipurile",
      'tw.progress.encode': "Se codifică imaginea și sunetul",
      'tw.progress.verify': "Se verifică sincronizarea audio",
      'tw.progress.store': "Se salvează exportul",
      'tw.progress.elapsed': "Timp scurs",
      'tw.progress.slow': "Această etapă durează mai mult decât de obicei.",
      'tw.progress.background': "Poți pleca și redeschide scenariul mai târziu. Nu trebuie să pornești din nou randarea.",
      'tw.progress.offline': "Se așteaptă un răspuns de la server.",
'tw.loading': "Se încarcă proiectele…", 'tw.readError': "Nu s-au încărcat proiectele. Încearcă din nou înainte de a crea altul.", 'tw.retry': "Reîncearcă", 'tw.finish': "Finalizează materialul salvat · 0 credite", 'tw.hdGuide': "Pentru HD, spune fraza de consimțământ și vorbește clar 20–30 de secunde într-o cameră liniștită. Noua înregistrare trebuie verificată.", 'tw.replace': "Înlocuiește înregistrarea", 'tw.checking': "Se verifică progresul…", 'tw.assembly': "Montaj final",
      'tw.checkHD': "Verifică înregistrarea HD · 0 credite", 'tw.hdPass': "{n} secunde audibile. Durata este suficientă la verificarea locală. Serviciul de voce va decide dacă acceptă înregistrarea.", 'tw.hdShort': "{n} secunde audibile. Înregistrează din nou cel puțin 10 secunde de vorbire clară.", 'tw.oldExport': "Export anterior · scena s-a schimbat", 'tw.chooseLook': "Alege o ținută", 'tw.useLook': "Folosește ținuta într-un scenariu nou", 'tw.roMicro': "În română se citește {speech}. Subtitrarea păstrează {display}.",
      'tw.nav': 'Studio geamăn', 'tw.title': 'Studio geamăn', 'tw.sub': 'Fața și vocea ta, cu consimțământ filmat: te filmezi spunând orice text, în orice look, în cinci limbi — fără zi de filmare.',
      'tw.unavailable': 'Studioul geamăn nu este disponibil acum.', 'tw.ai': 'Fiecare clip este marcat ca generat de AI, iar la publicare rețelele primesc semnalele AI.',
      'tw.new': 'Geamăn nou', 'tw.name': 'Nume', 'tw.name.ph': 'de ex. Dana', 'tw.lang': 'Limba clipului de consimțământ',
      'tw.portrait': 'Portret', 'tw.portrait.hint': 'O fotografie clară, din față, cu fața bine vizibilă; un fundal simplu merge cel mai bine.', 'tw.portrait.pick': 'Alege o fotografie',
      'tw.create': 'Creează geamănul', 'tw.creating': 'Se creează…', 'tw.limit': 'Planul tău păstrează până la {n} gemeni.', 'tw.limit.none': 'Gemenii nu sunt incluși în planul tău.',
      'tw.empty': 'Niciun geamăn încă. Adaugă-l pe primul: o fotografie și un clip scurt de consimțământ.', 'tw.back': 'Toți gemenii', 'tw.delete': 'Șterge geamănul',
      'tw.confirmDelete': 'Ștergi acest geamăn? Look-urile, vocea și înregistrarea de referință se șterg; clipurile gata rămân în galerie.',
      'tw.st.consent_pending': 'Consimțământ necesar', 'tw.st.checking': 'Se verifică clipul', 'tw.st.consent_failed': 'Verificare eșuată', 'tw.st.ready': 'Gata',
      'tw.consent.h': 'Consimțământ filmat', 'tw.consent.sub': 'Înregistrează un clip de {min}–{max} secunde. Citește propoziția de mai jos cu voce tare, codul cifră cu cifră, apoi vorbește natural încă vreo 30 de secunde: înregistrarea devine și referința vocii.',
      'tw.consent.code': 'Codul tău', 'tw.consent.pick': 'Alege clipul (MP4, până la 32 MB)', 'tw.consent.send': 'Trimite clipul', 'tw.consent.sending': 'Se încarcă…',
      'tw.consent.checking': 'Se verifică clipul: codul trebuie să se audă…', 'tw.consent.ok': 'Consimțământ înregistrat pe {d}.', 'tw.consent.clip': 'Clip: {s} s', 'tw.consent.redo': 'Înregistrează din nou',
      'tw.consent.notChecked': 'Se verifică codul rostit și durata clipului; potrivirea feței nu se verifică încă.',
      'tw.looks.h': 'Look-uri', 'tw.looks.sub': 'Variante de ținută, decor sau lumină ale portretului, cu identitatea păstrată. {n} credite fiecare, până la {max}.', 'tw.looks.ph': 'de ex. sacou bleumarin într-un birou luminos',
      'tw.looks.add': 'Adaugă un look', 'tw.looks.adding': 'Se îmbracă…', 'tw.looks.portrait': 'Portret', 'tw.looks.remove': 'Elimină', 'tw.looks.failed': 'Acest look nu a putut fi creat.',
      'tw.voice.h': 'Voce', 'tw.voice.sub': 'Vocea vine din înregistrarea de consimțământ.', 'tw.voice.economy': 'Voce instant',
      'tw.voice.economy.d': 'Clonată din înregistrare la fiecare randare. {n} credite o singură dată; vorbire {s} credit la 1.000 de caractere.', 'tw.voice.premium': 'Clonă de voce HD',
      'tw.voice.replay': 'Redă sunetul scenei existente', 'tw.voice.preview': 'O mostră vocală IA · trimite vocea la {provider} · 0,005 USD', 'tw.voice.premium.d': 'O clonă HD făcută o singură dată, apoi vorbire de studio. {n} de credite o singură dată; vorbire {s} credite la 1.000 de caractere.', 'tw.voice.use': 'Folosește această voce',
      'tw.voice.cloning': 'Se învață vocea…', 'tw.voice.ready': 'Activă', 'tw.voice.failed': 'Vocea nu a putut fi creată.', 'tw.voice.notInPlan': 'Vocea HD are nevoie de un plan cu nivelul premium pentru prezentatori.', 'tw.voice.forget': 'Uită vocea',
      'tw.scripts.h': 'Scenarii', 'tw.scripts.sub': 'Scene pe care geamănul le spune, randate ca un clip pentru fiecare format. Doar scenele editate se randează din nou.', 'tw.scripts.new': 'Scenariu nou', 'tw.scripts.empty': 'Niciun scenariu încă.',
      'tw.script.title': 'Titlu', 'tw.script.title.ph': 'de ex. Geanta de zi cu zi', 'tw.script.lang': 'Limbă', 'tw.script.rung': 'Nivelul filmării',
      'tw.rung.economy': 'Economic — {n} credite la 15 s', 'tw.rung.standard': 'Standard — {n} credite la 15 s', 'tw.rung.premium': 'Premium — {n} de credite la 15 s',
      'tw.script.aspects': 'Formate', 'tw.script.captions': 'Subtitrări', 'tw.cap.off': 'Oprite', 'tw.cap.box': 'Casetă', 'tw.cap.highlight': 'Evidențiere', 'tw.cap.oneword': 'Un cuvânt', 'tw.cap.slam': 'Impact', 'tw.cap.topline': 'Linie sus',
      'tw.scene': 'Scena {n}', 'tw.scene.ph': 'Ce spune geamănul în această scenă (până la {n} caractere)', 'tw.scene.look': 'Look', 'tw.scene.broll': 'Cadru B-roll (opțional, {n} credite)', 'tw.scene.broll.ph': 'de ex. un traseu montan în zori',
      'tw.scene.add': 'Adaugă o scenă', 'tw.scene.remove': 'Elimină scena', 'tw.scene.current': 'Randată', 'tw.scene.changed': 'Se va randa din nou',
      'tw.est': 'Circa {s} s · {c} credite pentru randare', 'tw.est.free': 'Nimic de randat din nou.', 'tw.save': 'Salvează', 'tw.saving': 'Se salvează…', 'tw.saved': 'Salvat.',
      'tw.render': 'Randează', 'tw.rendering': 'Se randează…', 'tw.render.done': 'Randat — {c} credite.', 'tw.render.failed': 'Randarea a eșuat: {e}',
      'tw.translate': 'Dublează în', 'tw.translate.go': 'Creează scenariul dublat', 'tw.translated': 'Scenariul dublat a fost creat — verifică scenele, apoi randează.', 'tw.noLlm': 'Conectează un scriitor AI în Setări ca să dublezi un scenariu.',
      'tw.outputs': 'Clipuri', 'tw.download': 'Descarcă', 'tw.delete.script': 'Șterge scenariul', 'tw.confirmDeleteScript': 'Ștergi acest scenariu? Clipurile lui rămân în galerie.',
      'tw.sst.draft': 'Ciornă', 'tw.sst.rendering': 'Se randează', 'tw.sst.ready': 'Gata', 'tw.sst.failed': 'Eșuat',
      'tw.needVoice': 'Alege o voce înainte de randare.', 'tw.needReady': 'Finalizează mai întâi consimțământul.', 'tw.err.file': 'Alege mai întâi un fișier.', 'tw.err.big': 'Clipul depășește 32 MB.', 'tw.job.failed': 'Sarcina a eșuat.',
      'tw.l.en': 'Engleză', 'tw.l.ro': 'Română', 'tw.l.el': 'Greacă', 'tw.l.fr': 'Franceză', 'tw.l.de': 'Germană'
    },
    el: {

      'tw.replace': "Αλλαγή αναφοράς",
      'tw.removePhoto': "Διαγραφή φωτογραφίας",
      'tw.import': "Εισαγωγή εμφάνισης",
      'tw.frame': "Επιλέξτε φωτογραφία ή παύστε το βίντεο σε καθαρό καρέ. Ανεβαίνει μόνο το καρέ. Η παλιά φωτογραφία μένει στη συλλογή μετά την αλλαγή.",
      'tw.removeConfirm': "Διαγραφή από τον χώρο αποθήκευσης; Άλλα έργα μπορεί να χάσουν πρόσβαση. Οι εμφανίσεις και η φωνή παραμένουν.",
      'tw.permission': "Έχω άδεια χρήσης αυτής της εικόνας με αυτό το είδωλο και τη φωνή.",
      'tw.makeDefault': "Ορισμός ως προεπιλογή",
      'tw.default': "Προεπιλογή",

      'tw.name.h': 'Το όνομα του προσώπου που είναι αυτός ο δίδυμος. Εμφανίζεται στο καστ και στην ένδειξη AI των κλιπ.',
      'tw.lang.h': 'Η γλώσσα στην οποία λέγεται το κλιπ συγκατάθεσης. Το κλιπ ελέγχεται με αναγνώριση ομιλίας σε αυτή τη γλώσσα.',
      'tw.portrait.h': 'Μια καθαρή, μετωπική φωτογραφία με το πρόσωπο ευδιάκριτο και απλό φόντο. Εμφανίσεις και κλιπ παράγονται ακριβώς από αυτό το πρόσωπο.',
      'tw.consent.pick.h': 'Ένα σύντομο βίντεο όπου το πρόσωπο λέει την πρόταση συγκατάθεσης που εμφανίζεται εδώ, σε μία λήψη, με ορατό πρόσωπο. Χωρίς αυτό δεν αποδίδεται κανένα κλιπ· προστατεύει το πρόσωπο του οποίου η όψη χρησιμοποιείται.',
      'tw.script.title.h': 'Ένα όνομα για αυτό το σενάριο, για να το ξαναβρίσκετε: «Προσφορά Μαρτίου», «Βίντεο καλωσορίσματος».',
      'tw.script.lang.h': 'Η γλώσσα στην οποία μιλά ο δίδυμος σε αυτό το σενάριο. Η κλωνοποιημένη φωνή την ακολουθεί· μεταγλωττίστε σε άλλες γλώσσες μετά την απόδοση.',
      'tw.script.rung.h': 'Το κανονικό είναι φυσικό talking head· το premium προσθέτει κίνηση σώματος και τον πιο φυσικό συγχρονισμό χειλιών. Οι μονάδες ανά δευτερόλεπτο διαφέρουν.',
      'tw.script.captions.h': 'Ενσωματώστε υπότιτλους στο κλιπ από το σενάριο, στη γραμματοσειρά της μάρκας. Συνιστάται: οι περισσότεροι βλέπουν χωρίς ήχο.',
      'tw.direction': 'Κίνηση παρουσιαστή',
      'tw.direction.default': 'Αυτόματα',
      'tw.direction.desk': 'Ειδήσεις · μικρή κίνηση χεριού',
      'tw.direction.cafe': 'Καφέ · κίνηση δίπλα στο φλιτζάνι',
      'tw.costChanged': 'Η εκτίμηση αυξήθηκε σε {c} μονάδες. Ελέγξτε την πριν την απόδοση.',
      'tw.recaption': 'Νέοι υπότιτλοι από αποθηκευμένες σκηνές · 0 μονάδες',
      'tw.direction.close': 'Κοντινό · διακριτική έκφραση',
      'tw.direction.wide': 'Γενικό πλάνο · ανοιχτή παλάμη',
      'tw.direction.podcast': 'Podcast · ελαφρύ νεύμα',
      'tw.direction.h': 'Η αυτόματη επιλογή ελέγχει το κάδρο, τα ορατά χέρια και τα αντικείμενα στη φωτογραφία. Μπορείτε να επιλέξετε κίνηση. Η αλλαγή απαιτεί νέα απόδοση.',
      'tw.scene.look.h': 'Ποια αποθηκευμένη εμφάνιση (ντύσιμο και χώρο) φορά ο δίδυμος σε αυτή τη σκηνή. Αλλάξτε εμφανίσεις μεταξύ σκηνών για ποικιλία.',
      'tw.scene.broll.h': 'Προαιρετικά πλάνα που εμφανίζονται αντί για τον δίδυμο σε μέρος της σκηνής, π.χ. το προϊόν σε χρήση, ενώ η φωνή συνεχίζει.',
      'tw.scene.ex.1.t': 'Άγκιστρο',
      'tw.scene.ex.1.b': 'Αν έχετε [τύπος επιχείρησης], σταματήστε το scroll: αυτό αλλάζει τον τρόπο που [εργασία].',
      'tw.scene.ex.2.t': 'Προσφορά',
      'tw.scene.ex.2.b': 'Μόνο αυτή την εβδομάδα, [προσφορά] στο [προϊόν]. Πατήστε τον σύνδεσμο, παίρνει τριάντα δευτερόλεπτα.',
      'tw.scene.ex.3.t': 'Κλείσιμο',
      'tw.scene.ex.3.b': 'Έτσι πετυχαίνουμε [αποτέλεσμα] για [τύπος πελάτη]. Στείλτε μου μήνυμα αν θέλετε το ίδιο.',
      'tw.progress.voice': "Δημιουργία φωνής",
      'tw.progress.film': "Κίνηση άβαταρ",
      'tw.progress.done': "Η σκηνή ολοκληρώθηκε",
      'tw.progress.load': "Προετοιμασία υλικού",
      'tw.progress.cut': "Μορφοποίηση κλιπ",
      'tw.progress.join': "Σύνδεση κλιπ",
      'tw.progress.encode': "Κωδικοποίηση εικόνας και ήχου",
      'tw.progress.verify': "Έλεγχος συγχρονισμού ήχου",
      'tw.progress.store': "Αποθήκευση βίντεο",
      'tw.progress.elapsed': "Χρόνος που πέρασε",
      'tw.progress.slow': "Αυτό το βήμα καθυστερεί.",
      'tw.progress.background': "Μπορείτε να ανοίξετε ξανά το σενάριο αργότερα χωρίς επανεκκίνηση.",
      'tw.progress.offline': "Αναμονή απάντησης από τον διακομιστή.",
'tw.loading': "Φόρτωση έργων…", 'tw.readError': "Αδυναμία φόρτωσης έργων. Δοκιμάστε ξανά πριν δημιουργήσετε νέο έργο.", 'tw.retry': "Νέα προσπάθεια", 'tw.finish': "Ολοκλήρωση με αποθηκευμένο υλικό · 0 μονάδες", 'tw.hdGuide': "Για HD, πείτε τη φράση συγκατάθεσης και μιλήστε καθαρά για 20–30 δευτερόλεπτα σε ήσυχο χώρο. Η νέα εγγραφή χρειάζεται επαλήθευση.", 'tw.replace': "Αντικατάσταση εγγραφής", 'tw.checking': "Έλεγχος προόδου…", 'tw.assembly': "Τελική σύνθεση",
      'tw.checkHD': "Έλεγχος εγγραφής HD · 0 μονάδες", 'tw.hdPass': "{n} δευτερόλεπτα ήχου. Η διάρκεια επαρκεί στον τοπικό έλεγχο. Η υπηρεσία φωνής θα ελέγξει την εγγραφή.", 'tw.hdShort': "{n} δευτερόλεπτα ήχου. Κάντε νέα εγγραφή με τουλάχιστον 10 δευτερόλεπτα καθαρής ομιλίας.", 'tw.oldExport': "Προηγούμενη εξαγωγή · η σκηνή άλλαξε", 'tw.chooseLook': "Επιλέξτε εμφάνιση", 'tw.useLook': "Χρήση της εμφάνισης σε νέο σενάριο", 'tw.roMicro': "Στα ρουμανικά ακούγεται ως {speech}. Οι υπότιτλοι διατηρούν το {display}.",
      'tw.nav': 'Στούντιο ειδώλου', 'tw.title': 'Στούντιο ειδώλου', 'tw.sub': 'Το δικό σας πρόσωπο και η δική σας φωνή, με συγκατάθεση στην κάμερα: γυρίστε τον εαυτό σας να λέει οποιοδήποτε κείμενο, με οποιαδήποτε εμφάνιση, σε πέντε γλώσσες — χωρίς ημέρα γυρισμάτων.',
      'tw.unavailable': 'Το στούντιο ειδώλου δεν είναι διαθέσιμο αυτή τη στιγμή.', 'tw.ai': 'Κάθε κλιπ επισημαίνεται ως παραγόμενο από AI και κατά τη δημοσίευση ενεργοποιούνται οι σχετικές ενδείξεις AI των δικτύων.',
      'tw.new': 'Νέο είδωλο', 'tw.name': 'Όνομα', 'tw.name.ph': 'π.χ. Ντάνα', 'tw.lang': 'Γλώσσα του κλιπ συγκατάθεσης',
      'tw.portrait': 'Πορτρέτο', 'tw.portrait.hint': 'Μια καθαρή, μετωπική φωτογραφία με το πρόσωπο ευδιάκριτο· ένα απλό φόντο λειτουργεί καλύτερα.', 'tw.portrait.pick': 'Επιλέξτε φωτογραφία',
      'tw.create': 'Δημιουργία ειδώλου', 'tw.creating': 'Δημιουργείται…', 'tw.limit': 'Το πρόγραμμά σας διατηρεί έως {n} είδωλα.', 'tw.limit.none': 'Τα είδωλα δεν περιλαμβάνονται στο πρόγραμμά σας.',
      'tw.empty': 'Δεν υπάρχουν είδωλα ακόμη. Προσθέστε το πρώτο: μία φωτογραφία και ένα σύντομο κλιπ συγκατάθεσης.', 'tw.back': 'Όλα τα είδωλα', 'tw.delete': 'Διαγραφή ειδώλου',
      'tw.confirmDelete': 'Να διαγραφεί αυτό το είδωλο; Οι εμφανίσεις, η φωνή και η ηχογράφηση αναφοράς διαγράφονται· τα ολοκληρωμένα κλιπ μένουν στη συλλογή.',
      'tw.st.consent_pending': 'Απαιτείται συγκατάθεση', 'tw.st.checking': 'Έλεγχος του κλιπ', 'tw.st.consent_failed': 'Ο έλεγχος απέτυχε', 'tw.st.ready': 'Έτοιμο',
      'tw.consent.h': 'Συγκατάθεση στην κάμερα', 'tw.consent.sub': 'Ηχογραφήστε ένα κλιπ {min}–{max} δευτερολέπτων. Διαβάστε δυνατά την παρακάτω πρόταση, τον κωδικό ψηφίο προς ψηφίο, και συνεχίστε να μιλάτε φυσικά για περίπου 30 δευτερόλεπτα: η ηχογράφηση γίνεται και η αναφορά της φωνής.',
      'tw.consent.code': 'Ο κωδικός σας', 'tw.consent.pick': 'Επιλέξτε το κλιπ (MP4, έως 32 MB)', 'tw.consent.send': 'Αποστολή του κλιπ', 'tw.consent.sending': 'Μεταφόρτωση…',
      'tw.consent.checking': 'Έλεγχος του κλιπ: ο κωδικός πρέπει να ακούγεται…', 'tw.consent.ok': 'Η συγκατάθεση καταγράφηκε στις {d}.', 'tw.consent.clip': 'Κλιπ: {s} δευτ.', 'tw.consent.redo': 'Νέα ηχογράφηση',
      'tw.consent.notChecked': 'Ελέγχονται ο εκφωνημένος κωδικός και η διάρκεια του κλιπ· η αντιστοίχιση προσώπου δεν ελέγχεται ακόμη.',
      'tw.looks.h': 'Εμφανίσεις', 'tw.looks.sub': 'Παραλλαγές ντυσίματος, σκηνικού ή φωτισμού του πορτρέτου, με την ταυτότητα αναλλοίωτη. {n} μονάδες η καθεμία, έως {max}.', 'tw.looks.ph': 'π.χ. σκούρο μπλε σακάκι σε φωτεινό γραφείο',
      'tw.looks.add': 'Προσθήκη εμφάνισης', 'tw.looks.adding': 'Προετοιμασία…', 'tw.looks.portrait': 'Πορτρέτο', 'tw.looks.remove': 'Αφαίρεση', 'tw.looks.failed': 'Αυτή η εμφάνιση δεν μπόρεσε να δημιουργηθεί.',
      'tw.voice.h': 'Φωνή', 'tw.voice.sub': 'Η φωνή προέρχεται από την ηχογράφηση συγκατάθεσης.', 'tw.voice.economy': 'Άμεση φωνή',
      'tw.voice.economy.d': 'Κλωνοποιείται από την ηχογράφηση σε κάθε απόδοση. {n} μονάδες εφάπαξ· ομιλία {s} μονάδα ανά 1.000 χαρακτήρες.', 'tw.voice.premium': 'Κλώνος φωνής HD',
      'tw.voice.replay': 'Αναπαραγωγή ήχου υπάρχουσας σκηνής', 'tw.voice.preview': 'Ένα δείγμα φωνής AI · αποστολή της φωνής στο {provider} · 0,005 USD', 'tw.voice.premium.d': 'Ένας εφάπαξ κλώνος HD και έπειτα ομιλία ποιότητας στούντιο. {n} μονάδες εφάπαξ· ομιλία {s} μονάδες ανά 1.000 χαρακτήρες.', 'tw.voice.use': 'Χρήση αυτής της φωνής',
      'tw.voice.cloning': 'Εκμάθηση της φωνής…', 'tw.voice.ready': 'Ενεργή', 'tw.voice.failed': 'Η φωνή δεν μπόρεσε να δημιουργηθεί.', 'tw.voice.notInPlan': 'Η φωνή HD απαιτεί πρόγραμμα με το premium επίπεδο παρουσιαστών.', 'tw.voice.forget': 'Διαγραφή της φωνής',
      'tw.scripts.h': 'Σενάρια', 'tw.scripts.sub': 'Σκηνές που λέει το είδωλο, αποδίδονται ως ένα κλιπ ανά μορφή. Μόνο οι σκηνές που αλλάξατε αποδίδονται ξανά.', 'tw.scripts.new': 'Νέο σενάριο', 'tw.scripts.empty': 'Δεν υπάρχουν σενάρια ακόμη.',
      'tw.script.title': 'Τίτλος', 'tw.script.title.ph': 'π.χ. Η καθημερινή τσάντα', 'tw.script.lang': 'Γλώσσα', 'tw.script.rung': 'Επίπεδο πλάνων',
      'tw.rung.economy': 'Οικονομικό — {n} μονάδες ανά 15 δευτ.', 'tw.rung.standard': 'Τυπικό — {n} μονάδες ανά 15 δευτ.', 'tw.rung.premium': 'Premium — {n} μονάδες ανά 15 δευτ.',
      'tw.script.aspects': 'Μορφές', 'tw.script.captions': 'Υπότιτλοι', 'tw.cap.off': 'Ανενεργοί', 'tw.cap.box': 'Πλαίσιο', 'tw.cap.highlight': 'Επισήμανση', 'tw.cap.oneword': 'Μία λέξη', 'tw.cap.slam': 'Έντονο', 'tw.cap.topline': 'Επάνω γραμμή',
      'tw.scene': 'Σκηνή {n}', 'tw.scene.ph': 'Τι λέει το είδωλο σε αυτή τη σκηνή (έως {n} χαρακτήρες)', 'tw.scene.look': 'Εμφάνιση', 'tw.scene.broll': 'Πλάνο B-roll (προαιρετικό, {n} μονάδες)', 'tw.scene.broll.ph': 'π.χ. ένα ορεινό μονοπάτι την αυγή',
      'tw.scene.add': 'Προσθήκη σκηνής', 'tw.scene.remove': 'Αφαίρεση σκηνής', 'tw.scene.current': 'Αποδόθηκε', 'tw.scene.changed': 'Θα αποδοθεί ξανά',
      'tw.est': 'Περίπου {s} δευτ. · {c} μονάδες για την απόδοση', 'tw.est.free': 'Τίποτα προς νέα απόδοση.', 'tw.save': 'Αποθήκευση', 'tw.saving': 'Αποθήκευση…', 'tw.saved': 'Αποθηκεύτηκε.',
      'tw.render': 'Απόδοση', 'tw.rendering': 'Απόδοση σε εξέλιξη…', 'tw.render.done': 'Αποδόθηκε — {c} μονάδες.', 'tw.render.failed': 'Η απόδοση απέτυχε: {e}',
      'tw.translate': 'Μεταγλώττιση σε', 'tw.translate.go': 'Δημιουργία μεταγλωττισμένου σεναρίου', 'tw.translated': 'Το μεταγλωττισμένο σενάριο δημιουργήθηκε — ελέγξτε τις σκηνές και έπειτα αποδώστε.', 'tw.noLlm': 'Συνδέστε έναν συγγραφέα AI στις Ρυθμίσεις για να μεταγλωττίσετε ένα σενάριο.',
      'tw.outputs': 'Κλιπ', 'tw.download': 'Λήψη', 'tw.delete.script': 'Διαγραφή σεναρίου', 'tw.confirmDeleteScript': 'Να διαγραφεί αυτό το σενάριο; Τα κλιπ του μένουν στη συλλογή.',
      'tw.sst.draft': 'Πρόχειρο', 'tw.sst.rendering': 'Απόδοση', 'tw.sst.ready': 'Έτοιμο', 'tw.sst.failed': 'Απέτυχε',
      'tw.needVoice': 'Επιλέξτε φωνή πριν από την απόδοση.', 'tw.needReady': 'Ολοκληρώστε πρώτα τη συγκατάθεση.', 'tw.err.file': 'Επιλέξτε πρώτα ένα αρχείο.', 'tw.err.big': 'Το κλιπ ξεπερνά τα 32 MB.', 'tw.job.failed': 'Η εργασία απέτυχε.',
      'tw.l.en': 'Αγγλικά', 'tw.l.ro': 'Ρουμανικά', 'tw.l.el': 'Ελληνικά', 'tw.l.fr': 'Γαλλικά', 'tw.l.de': 'Γερμανικά'
    },
    fr: {

      'tw.replace': "Remplacer la référence",
      'tw.removePhoto': "Supprimer la photo",
      'tw.import': "Importer une apparence",
      'tw.frame': "Choisissez une photo ou arrêtez la vidéo sur une image nette. Seule cette image est envoyée. Le remplacement conserve la photo précédente dans la galerie.",
      'tw.removeConfirm': "Supprimer la photo du stockage ? Les autres projets risquent de perdre leur accès. Les apparences et la voix restent disponibles.",
      'tw.permission': "Je peux utiliser cette image avec ce double et cette voix avec autorisation.",
      'tw.makeDefault': "Définir par défaut",
      'tw.default': "Par défaut",

      'tw.name.h': 'Le nom de la personne dont c’est le jumeau. Il apparaît dans le casting et sur l’étiquette IA des clips.',
      'tw.lang.h': 'La langue dans laquelle la vidéo de consentement est prononcée. Elle est vérifiée par reconnaissance vocale dans cette langue.',
      'tw.portrait.h': 'Une photo nette et de face, visage bien visible, fond uni. Les apparences et les clips sont dérivés exactement de ce visage.',
      'tw.consent.pick.h': 'Une courte vidéo où la personne prononce la phrase de consentement affichée ici, en une prise, visage visible. Sans elle aucun clip n’est rendu ; elle protège la personne dont le visage est utilisé.',
      'tw.script.title.h': 'Un nom pour ce script, pour le retrouver : « Offre de mars », « Vidéo de bienvenue ».',
      'tw.script.lang.h': 'La langue que parle le jumeau dans ce script. La voix clonée la suit ; doublez dans d’autres langues après le rendu.',
      'tw.script.rung.h': 'Standard : un buste parlant naturel ; premium : ajoute le mouvement du corps et la synchronisation labiale la plus naturelle. Les crédits par seconde diffèrent.',
      'tw.script.captions.h': 'Incruster les sous-titres du script dans le clip, dans la police de la marque. Recommandé : la plupart regardent sans le son.',
      'tw.direction': 'Gestuelle',
      'tw.direction.default': 'Automatique',
      'tw.direction.desk': 'Journal · geste discret',
      'tw.direction.cafe': 'Café · geste près de la tasse',
      'tw.costChanged': 'Le coût estimé passe à {c} crédits. Vérifiez-le avant le rendu.',
      'tw.recaption': 'Refaire les sous-titres des scènes enregistrées · 0 crédit',
      'tw.direction.close': 'Gros plan · expression discrète',
      'tw.direction.wide': 'Plan large · main ouverte',
      'tw.direction.podcast': 'Podcast · léger signe de tête',
      'tw.direction.h': 'Le mode automatique analyse le cadrage, les mains visibles et les objets de la photo. Vous pouvez choisir un mouvement. Tout changement nécessite un nouveau rendu.',
      'tw.scene.look.h': 'Quelle apparence enregistrée (tenue et décor) le jumeau porte dans cette scène. Changez d’apparence entre les scènes pour varier.',
      'tw.scene.broll.h': 'Plans facultatifs montrés à la place du jumeau pendant une partie de la scène, par exemple le produit en usage, tandis que la voix continue.',
      'tw.scene.ex.1.t': 'Accroche',
      'tw.scene.ex.1.b': 'Si vous gérez un [type d’entreprise], arrêtez de scroller : ceci change votre façon de [tâche].',
      'tw.scene.ex.2.t': 'Offre',
      'tw.scene.ex.2.b': 'Cette semaine seulement, [offre] sur [produit]. Touchez le lien, ça prend trente secondes.',
      'tw.scene.ex.3.t': 'Conclusion',
      'tw.scene.ex.3.b': 'Voilà comment nous obtenons [résultat] pour [type de client]. Envoyez-moi un message si vous voulez la même chose.',
      'tw.progress.voice': "Création de la voix",
      'tw.progress.film': "Animation de l’avatar",
      'tw.progress.done': "Scène terminée",
      'tw.progress.load': "Préparation des séquences",
      'tw.progress.cut': "Formatage des clips",
      'tw.progress.join': "Assemblage des clips",
      'tw.progress.encode': "Encodage vidéo et audio",
      'tw.progress.verify': "Vérification de la synchronisation audio",
      'tw.progress.store': "Enregistrement de la vidéo",
      'tw.progress.elapsed': "Temps écoulé",
      'tw.progress.slow': "Cette étape prend plus de temps que prévu.",
      'tw.progress.background': "Vous pouvez rouvrir le script plus tard sans relancer le rendu.",
      'tw.progress.offline': "En attente du serveur.",
'tw.loading': "Chargement des projets…", 'tw.readError': "Impossible de charger les projets. Réessayez avant de créer un autre projet.", 'tw.retry': "Réessayer", 'tw.finish': "Finaliser les séquences enregistrées · 0 crédit", 'tw.hdGuide': "Pour la HD, dites la phrase de consentement et parlez clairement pendant 20 à 30 secondes au calme. Le nouvel enregistrement doit être vérifié.", 'tw.replace': "Remplacer l’enregistrement", 'tw.checking': "Vérification en cours…", 'tw.assembly': "Montage final",
      'tw.checkHD': "Vérifier l’enregistrement HD · 0 crédit", 'tw.hdPass': "{n} secondes audibles. La durée est suffisante pour le contrôle local. Le service vocal doit encore accepter l’enregistrement.", 'tw.hdShort': "{n} secondes audibles. Enregistrez à nouveau au moins 10 secondes de parole claire.", 'tw.oldExport': "Export précédent · la scène a changé", 'tw.chooseLook': "Choisir une tenue", 'tw.useLook': "Utiliser cette tenue dans un nouveau script", 'tw.roMicro': "Prononcé {speech} en roumain. Les sous-titres conservent {display}.",
      'tw.nav': 'Studio jumeau', 'tw.title': 'Studio jumeau', 'tw.sub': 'Votre visage et votre voix, avec un consentement filmé : filmez-vous en train de dire n’importe quel texte, dans n’importe quel look, en cinq langues — sans journée de tournage.',
      'tw.unavailable': 'Le studio jumeau n’est pas disponible pour le moment.', 'tw.ai': 'Chaque clip est marqué comme généré par IA et les indicateurs IA des réseaux sont activés à la publication.',
      'tw.new': 'Nouveau jumeau', 'tw.name': 'Nom', 'tw.name.ph': 'p. ex. Dana', 'tw.lang': 'Langue du clip de consentement',
      'tw.portrait': 'Portrait', 'tw.portrait.hint': 'Une photo nette, de face, le visage bien visible ; un fond uni donne les meilleurs résultats.', 'tw.portrait.pick': 'Choisir une photo',
      'tw.create': 'Créer le jumeau', 'tw.creating': 'Création…', 'tw.limit': 'Votre offre conserve jusqu’à {n} jumeaux.', 'tw.limit.none': 'Les jumeaux ne sont pas inclus dans votre offre.',
      'tw.empty': 'Aucun jumeau pour l’instant. Ajoutez le premier : une photo et un court clip de consentement.', 'tw.back': 'Tous les jumeaux', 'tw.delete': 'Supprimer le jumeau',
      'tw.confirmDelete': 'Supprimer ce jumeau ? Ses looks, sa voix et l’enregistrement de référence sont supprimés ; les clips terminés restent dans la galerie.',
      'tw.st.consent_pending': 'Consentement requis', 'tw.st.checking': 'Vérification du clip', 'tw.st.consent_failed': 'Vérification échouée', 'tw.st.ready': 'Prêt',
      'tw.consent.h': 'Consentement filmé', 'tw.consent.sub': 'Enregistrez un clip de {min} à {max} secondes. Lisez la phrase ci-dessous à voix haute, le code chiffre par chiffre, puis continuez à parler naturellement pendant environ 30 secondes : cet enregistrement devient aussi la référence de la voix.',
      'tw.consent.code': 'Votre code', 'tw.consent.pick': 'Choisir le clip (MP4, jusqu’à 32 Mo)', 'tw.consent.send': 'Envoyer le clip', 'tw.consent.sending': 'Envoi…',
      'tw.consent.checking': 'Vérification du clip : le code doit être audible…', 'tw.consent.ok': 'Consentement enregistré le {d}.', 'tw.consent.clip': 'Clip : {s} s', 'tw.consent.redo': 'Réenregistrer',
      'tw.consent.notChecked': 'Le code prononcé et la durée du clip sont vérifiés ; la correspondance du visage ne l’est pas encore.',
      'tw.looks.h': 'Looks', 'tw.looks.sub': 'Variantes de tenue, de décor ou de lumière du portrait, identité conservée. {n} crédits chacune, jusqu’à {max}.', 'tw.looks.ph': 'p. ex. blazer bleu marine dans un bureau lumineux',
      'tw.looks.add': 'Ajouter un look', 'tw.looks.adding': 'Habillage…', 'tw.looks.portrait': 'Portrait', 'tw.looks.remove': 'Retirer', 'tw.looks.failed': 'Ce look n’a pas pu être créé.',
      'tw.voice.h': 'Voix', 'tw.voice.sub': 'La voix provient de votre enregistrement de consentement.', 'tw.voice.economy': 'Voix instantanée',
      'tw.voice.economy.d': 'Clonée à partir de l’enregistrement à chaque rendu. {n} crédits une fois ; parole {s} crédit par 1 000 caractères.', 'tw.voice.premium': 'Clone de voix HD',
      'tw.voice.replay': 'Écouter la scène existante', 'tw.voice.preview': 'Un extrait audio IA · envoie votre voix à {provider} · 0,005 USD', 'tw.voice.premium.d': 'Un clone HD unique, puis une parole de qualité studio. {n} crédits une fois ; parole {s} crédits par 1 000 caractères.', 'tw.voice.use': 'Utiliser cette voix',
      'tw.voice.cloning': 'Apprentissage de la voix…', 'tw.voice.ready': 'Active', 'tw.voice.failed': 'La voix n’a pas pu être créée.', 'tw.voice.notInPlan': 'La voix HD nécessite une offre avec le niveau présentateur premium.', 'tw.voice.forget': 'Oublier la voix',
      'tw.scripts.h': 'Scripts', 'tw.scripts.sub': 'Des scènes que le jumeau dit, rendues en un clip par format. Seules les scènes modifiées sont rendues à nouveau.', 'tw.scripts.new': 'Nouveau script', 'tw.scripts.empty': 'Aucun script pour l’instant.',
      'tw.script.title': 'Titre', 'tw.script.title.ph': 'p. ex. Le sac de tous les jours', 'tw.script.lang': 'Langue', 'tw.script.rung': 'Niveau des images',
      'tw.rung.economy': 'Économique — {n} crédits par 15 s', 'tw.rung.standard': 'Standard — {n} crédits par 15 s', 'tw.rung.premium': 'Premium — {n} crédits par 15 s',
      'tw.script.aspects': 'Formats', 'tw.script.captions': 'Sous-titres', 'tw.cap.off': 'Désactivés', 'tw.cap.box': 'Cadre', 'tw.cap.highlight': 'Surlignage', 'tw.cap.oneword': 'Un mot', 'tw.cap.slam': 'Impact', 'tw.cap.topline': 'Ligne haute',
      'tw.scene': 'Scène {n}', 'tw.scene.ph': 'Ce que dit le jumeau dans cette scène (jusqu’à {n} caractères)', 'tw.scene.look': 'Look', 'tw.scene.broll': 'Plan de coupe B-roll (facultatif, {n} crédits)', 'tw.scene.broll.ph': 'p. ex. un sentier de montagne à l’aube',
      'tw.scene.add': 'Ajouter une scène', 'tw.scene.remove': 'Retirer la scène', 'tw.scene.current': 'Rendue', 'tw.scene.changed': 'Sera rendue à nouveau',
      'tw.est': 'Environ {s} s · {c} crédits pour le rendu', 'tw.est.free': 'Rien à rendre à nouveau.', 'tw.save': 'Enregistrer', 'tw.saving': 'Enregistrement…', 'tw.saved': 'Enregistré.',
      'tw.render': 'Rendre', 'tw.rendering': 'Rendu en cours…', 'tw.render.done': 'Rendu — {c} crédits.', 'tw.render.failed': 'Le rendu a échoué : {e}',
      'tw.translate': 'Doubler en', 'tw.translate.go': 'Créer le script doublé', 'tw.translated': 'Script doublé créé — relisez les scènes, puis lancez le rendu.', 'tw.noLlm': 'Connectez un rédacteur IA dans les Réglages pour doubler un script.',
      'tw.outputs': 'Clips', 'tw.download': 'Télécharger', 'tw.delete.script': 'Supprimer le script', 'tw.confirmDeleteScript': 'Supprimer ce script ? Ses clips restent dans la galerie.',
      'tw.sst.draft': 'Brouillon', 'tw.sst.rendering': 'Rendu en cours', 'tw.sst.ready': 'Prêt', 'tw.sst.failed': 'Échoué',
      'tw.needVoice': 'Choisissez une voix avant le rendu.', 'tw.needReady': 'Terminez d’abord le consentement.', 'tw.err.file': 'Choisissez d’abord un fichier.', 'tw.err.big': 'Le clip dépasse 32 Mo.', 'tw.job.failed': 'La tâche a échoué.',
      'tw.l.en': 'Anglais', 'tw.l.ro': 'Roumain', 'tw.l.el': 'Grec', 'tw.l.fr': 'Français', 'tw.l.de': 'Allemand'
    },
    de: {

      'tw.replace': "Referenz ersetzen",
      'tw.removePhoto': "Foto löschen",
      'tw.import': "Look importieren",
      'tw.frame': "Foto wählen oder Video bei einem klaren Bild anhalten. Nur dieses Bild wird hochgeladen. Beim Ersetzen bleibt das alte Foto in der Galerie.",
      'tw.removeConfirm': "Foto aus dem Speicher löschen? Andere Projekte könnten den Zugriff verlieren. Looks und Stimme bleiben erhalten.",
      'tw.permission': "Ich darf dieses Bild mit diesem Zwilling und dieser Stimme verwenden.",
      'tw.makeDefault': "Als Standard festlegen",
      'tw.default': "Standard",

      'tw.name.h': 'Der Name der Person, deren Zwilling das ist. Er erscheint in der Besetzung und auf dem KI-Hinweis der Clips.',
      'tw.lang.h': 'Die Sprache, in der das Einwilligungsvideo gesprochen wird. Es wird per Spracherkennung in dieser Sprache geprüft.',
      'tw.portrait.h': 'Ein scharfes, frontales Foto mit gut sichtbarem Gesicht und ruhigem Hintergrund. Looks und Clips werden genau aus diesem Gesicht abgeleitet.',
      'tw.consent.pick.h': 'Ein kurzes Video, in dem die Person den hier gezeigten Einwilligungssatz spricht, in einer Aufnahme, Gesicht sichtbar. Ohne es wird kein Clip gerendert; es schützt die Person, deren Gesicht verwendet wird.',
      'tw.script.title.h': 'Ein Name für dieses Skript, zum Wiederfinden: „März-Angebot“, „Begrüßungsvideo“.',
      'tw.script.lang.h': 'Die Sprache, die der Zwilling in diesem Skript spricht. Die geklonte Stimme folgt ihr; in andere Sprachen synchronisieren Sie nach dem Render.',
      'tw.script.rung.h': 'Standard ist ein natürlicher sprechender Kopf; Premium ergänzt Körperbewegung und die natürlichste Lippensynchronisation. Die Credits pro Sekunde unterscheiden sich.',
      'tw.script.captions.h': 'Untertitel aus dem Skript in den Clip einbrennen, in der Markenschrift. Empfohlen: die meisten schauen ohne Ton.',
      'tw.direction': 'Bewegung',
      'tw.direction.default': 'Automatisch',
      'tw.direction.desk': 'Nachrichten · kleine Handbewegung',
      'tw.direction.cafe': 'Café · Geste neben der Tasse',
      'tw.costChanged': 'Die Schätzung ist auf {c} Credits gestiegen. Bitte vor dem Rendern prüfen.',
      'tw.recaption': 'Untertitel aus gespeicherten Szenen neu erstellen · 0 Credits',
      'tw.direction.close': 'Nahaufnahme · dezente Mimik',
      'tw.direction.wide': 'Totale · offene Hand',
      'tw.direction.podcast': 'Podcast · leichtes Nicken',
      'tw.direction.h': 'Die Automatik prüft Bildausschnitt, sichtbare Hände und Gegenstände auf dem Foto. Sie können die Bewegung selbst wählen. Änderungen erfordern ein neues Rendern.',
      'tw.scene.look.h': 'Welchen gespeicherten Look (Kleidung und Umgebung) der Zwilling in dieser Szene trägt. Zwischen Szenen den Look wechseln für Abwechslung.',
      'tw.scene.broll.h': 'Optionales Footage, das für einen Teil der Szene statt des Zwillings gezeigt wird, etwa das Produkt im Einsatz, während die Stimme weiterläuft.',
      'tw.scene.ex.1.t': 'Aufhänger',
      'tw.scene.ex.1.b': 'Wenn Sie ein [Geschäftstyp] führen, hören Sie auf zu scrollen: Das verändert, wie Sie [Aufgabe].',
      'tw.scene.ex.2.t': 'Angebot',
      'tw.scene.ex.2.b': 'Nur diese Woche: [Angebot] auf [Produkt]. Auf den Link tippen, dauert dreißig Sekunden.',
      'tw.scene.ex.3.t': 'Schluss',
      'tw.scene.ex.3.b': 'So erreichen wir [Ergebnis] für [Kundentyp]. Schreiben Sie mir, wenn Sie dasselbe wollen.',
      'tw.progress.voice': "Stimme wird erzeugt",
      'tw.progress.film': "Avatar wird animiert",
      'tw.progress.done': "Szene fertig",
      'tw.progress.load': "Material wird vorbereitet",
      'tw.progress.cut': "Clips werden formatiert",
      'tw.progress.join': "Clips werden verbunden",
      'tw.progress.encode': "Video und Ton werden kodiert",
      'tw.progress.verify': "Ton wird auf Synchronität geprüft",
      'tw.progress.store': "Export wird gespeichert",
      'tw.progress.elapsed': "Vergangene Zeit",
      'tw.progress.slow': "Dieser Schritt dauert länger als üblich.",
      'tw.progress.background': "Sie können das Skript später wieder öffnen. Kein Neustart nötig.",
      'tw.progress.offline': "Warten auf den Server.",
'tw.loading': "Projekte werden geladen…", 'tw.readError': "Projekte konnten nicht geladen werden. Versuchen Sie es erneut, bevor Sie ein neues Projekt erstellen.", 'tw.retry': "Erneut versuchen", 'tw.finish': "Gespeicherte Szenen fertigstellen · 0 Credits", 'tw.hdGuide': "Für HD sprechen Sie den Einwilligungssatz und reden Sie 20–30 Sekunden deutlich in einem ruhigen Raum. Die neue Aufnahme muss geprüft werden.", 'tw.replace': "Aufnahme ersetzen", 'tw.checking': "Fortschritt wird geprüft…", 'tw.assembly': "Endmontage",
      'tw.checkHD': "HD-Aufnahme prüfen · 0 Credits", 'tw.hdPass': "{n} hörbare Sekunden. Die Dauer reicht für die lokale Prüfung aus. Der Sprachdienst muss die Aufnahme noch akzeptieren.", 'tw.hdShort': "{n} hörbare Sekunden. Nehmen Sie mindestens 10 Sekunden mit klarer Sprache erneut auf.", 'tw.oldExport': "Früherer Export · Szene geändert", 'tw.chooseLook': "Look auswählen", 'tw.useLook': "Diesen Look in einem neuen Skript verwenden", 'tw.roMicro': "Auf Rumänisch als {speech} gesprochen. Im Untertitel bleibt {display}.",
      'tw.nav': 'Zwillingsstudio', 'tw.title': 'Zwillingsstudio', 'tw.sub': 'Ihr eigenes Gesicht und Ihre eigene Stimme, mit Einwilligung vor der Kamera: Filmen Sie sich mit jedem Text, in jedem Look, in fünf Sprachen — ohne Drehtag.',
      'tw.unavailable': 'Das Zwillingsstudio ist derzeit nicht verfügbar.', 'tw.ai': 'Jeder Clip wird als KI-generiert gekennzeichnet, und beim Veröffentlichen werden die KI-Kennzeichen der Netzwerke gesetzt.',
      'tw.new': 'Neuer Zwilling', 'tw.name': 'Name', 'tw.name.ph': 'z. B. Dana', 'tw.lang': 'Sprache des Einwilligungsclips',
      'tw.portrait': 'Porträt', 'tw.portrait.hint': 'Ein scharfes, frontales Foto mit gut sichtbarem Gesicht; ein ruhiger Hintergrund eignet sich am besten.', 'tw.portrait.pick': 'Foto auswählen',
      'tw.create': 'Zwilling anlegen', 'tw.creating': 'Wird angelegt…', 'tw.limit': 'Ihr Tarif umfasst bis zu {n} Zwillinge.', 'tw.limit.none': 'Zwillinge sind in Ihrem Tarif nicht enthalten.',
      'tw.empty': 'Noch keine Zwillinge. Legen Sie den ersten an: ein Foto und ein kurzer Einwilligungsclip.', 'tw.back': 'Alle Zwillinge', 'tw.delete': 'Zwilling löschen',
      'tw.confirmDelete': 'Diesen Zwilling löschen? Looks, Stimme und Referenzaufnahme werden gelöscht; fertige Clips bleiben in der Galerie.',
      'tw.st.consent_pending': 'Einwilligung erforderlich', 'tw.st.checking': 'Clip wird geprüft', 'tw.st.consent_failed': 'Prüfung fehlgeschlagen', 'tw.st.ready': 'Bereit',
      'tw.consent.h': 'Einwilligung vor der Kamera', 'tw.consent.sub': 'Nehmen Sie einen Clip von {min}–{max} Sekunden auf. Lesen Sie den Satz unten laut vor, den Code Ziffer für Ziffer, und sprechen Sie dann etwa 30 Sekunden natürlich weiter: Diese Aufnahme wird auch die Referenz für die Stimme.',
      'tw.consent.code': 'Ihr Code', 'tw.consent.pick': 'Clip auswählen (MP4, bis 32 MB)', 'tw.consent.send': 'Clip senden', 'tw.consent.sending': 'Wird hochgeladen…',
      'tw.consent.checking': 'Clip wird geprüft: Der Code muss zu hören sein…', 'tw.consent.ok': 'Einwilligung aufgezeichnet am {d}.', 'tw.consent.clip': 'Clip: {s} s', 'tw.consent.redo': 'Neu aufnehmen',
      'tw.consent.notChecked': 'Geprüft werden der gesprochene Code und die Cliplänge; der Gesichtsabgleich wird noch nicht geprüft.',
      'tw.looks.h': 'Looks', 'tw.looks.sub': 'Varianten des Porträts in Outfit, Umgebung oder Licht, Identität bleibt erhalten. {n} Credits je Look, bis zu {max}.', 'tw.looks.ph': 'z. B. dunkelblauer Blazer in einem hellen Büro',
      'tw.looks.add': 'Look hinzufügen', 'tw.looks.adding': 'Wird eingekleidet…', 'tw.looks.portrait': 'Porträt', 'tw.looks.remove': 'Entfernen', 'tw.looks.failed': 'Dieser Look konnte nicht erstellt werden.',
      'tw.voice.h': 'Stimme', 'tw.voice.sub': 'Die Stimme stammt aus Ihrer Einwilligungsaufnahme.', 'tw.voice.economy': 'Sofortstimme',
      'tw.voice.economy.d': 'Bei jedem Rendern aus der Aufnahme geklont. {n} Credits einmalig; Sprache {s} Credit je 1.000 Zeichen.', 'tw.voice.premium': 'HD-Stimmklon',
      'tw.voice.replay': 'Vorhandenen Szenenton abspielen', 'tw.voice.preview': 'Eine KI-Hörprobe · übermittelt Ihre Stimme an {provider} · 0,005 USD', 'tw.voice.premium.d': 'Ein einmaliger HD-Klon, danach Sprache in Studioqualität. {n} Credits einmalig; Sprache {s} Credits je 1.000 Zeichen.', 'tw.voice.use': 'Diese Stimme verwenden',
      'tw.voice.cloning': 'Stimme wird gelernt…', 'tw.voice.ready': 'Aktiv', 'tw.voice.failed': 'Die Stimme konnte nicht erstellt werden.', 'tw.voice.notInPlan': 'Die HD-Stimme braucht einen Tarif mit der Premium-Presenter-Stufe.', 'tw.voice.forget': 'Stimme vergessen',
      'tw.scripts.h': 'Skripte', 'tw.scripts.sub': 'Szenen, die der Zwilling spricht, gerendert als ein Clip je Format. Nur geänderte Szenen werden neu gerendert.', 'tw.scripts.new': 'Neues Skript', 'tw.scripts.empty': 'Noch keine Skripte.',
      'tw.script.title': 'Titel', 'tw.script.title.ph': 'z. B. Die Alltagstasche', 'tw.script.lang': 'Sprache', 'tw.script.rung': 'Aufnahmestufe',
      'tw.rung.economy': 'Economy — {n} Credits je 15 s', 'tw.rung.standard': 'Standard — {n} Credits je 15 s', 'tw.rung.premium': 'Premium — {n} Credits je 15 s',
      'tw.script.aspects': 'Formate', 'tw.script.captions': 'Untertitel', 'tw.cap.off': 'Aus', 'tw.cap.box': 'Kasten', 'tw.cap.highlight': 'Hervorhebung', 'tw.cap.oneword': 'Ein Wort', 'tw.cap.slam': 'Wucht', 'tw.cap.topline': 'Kopfzeile',
      'tw.scene': 'Szene {n}', 'tw.scene.ph': 'Was der Zwilling in dieser Szene sagt (bis zu {n} Zeichen)', 'tw.scene.look': 'Look', 'tw.scene.broll': 'B-Roll-Zwischenschnitt (optional, {n} Credits)', 'tw.scene.broll.ph': 'z. B. ein Bergpfad in der Morgendämmerung',
      'tw.scene.add': 'Szene hinzufügen', 'tw.scene.remove': 'Szene entfernen', 'tw.scene.current': 'Gerendert', 'tw.scene.changed': 'Wird neu gerendert',
      'tw.est': 'Etwa {s} s · {c} Credits für das Rendern', 'tw.est.free': 'Nichts neu zu rendern.', 'tw.save': 'Speichern', 'tw.saving': 'Wird gespeichert…', 'tw.saved': 'Gespeichert.',
      'tw.render': 'Rendern', 'tw.rendering': 'Wird gerendert…', 'tw.render.done': 'Gerendert — {c} Credits.', 'tw.render.failed': 'Das Rendern ist fehlgeschlagen: {e}',
      'tw.translate': 'Synchronisieren auf', 'tw.translate.go': 'Synchronisiertes Skript erstellen', 'tw.translated': 'Synchronisiertes Skript erstellt — prüfen Sie die Szenen und rendern Sie dann.', 'tw.noLlm': 'Verbinden Sie unter Einstellungen einen KI-Texter, um ein Skript zu synchronisieren.',
      'tw.outputs': 'Clips', 'tw.download': 'Herunterladen', 'tw.delete.script': 'Skript löschen', 'tw.confirmDeleteScript': 'Dieses Skript löschen? Seine Clips bleiben in der Galerie.',
      'tw.sst.draft': 'Entwurf', 'tw.sst.rendering': 'Wird gerendert', 'tw.sst.ready': 'Bereit', 'tw.sst.failed': 'Fehlgeschlagen',
      'tw.needVoice': 'Wählen Sie vor dem Rendern eine Stimme.', 'tw.needReady': 'Schließen Sie zuerst die Einwilligung ab.', 'tw.err.file': 'Wählen Sie zuerst eine Datei.', 'tw.err.big': 'Der Clip ist größer als 32 MB.', 'tw.job.failed': 'Die Aufgabe ist fehlgeschlagen.',
      'tw.l.en': 'Englisch', 'tw.l.ro': 'Rumänisch', 'tw.l.el': 'Griechisch', 'tw.l.fr': 'Französisch', 'tw.l.de': 'Deutsch'
    }
  };
  var renewal = {
    en: 'Private voice needs a fresh recording. Uploading one restarts the consent check and replaces the reference after verification.',
    ro: 'Vocea privată necesită o înregistrare nouă. Încărcarea reia verificarea acordului și înlocuiește referința după validare.',
    de: 'Für die private Stimme ist eine neue Aufnahme nötig. Sie startet die Einwilligungsprüfung erneut und ersetzt nach der Prüfung die Referenz.',
    fr: 'Un nouvel enregistrement est nécessaire pour la voix privée. Il relance le contrôle du consentement et remplace la référence après validation.',
    el: 'Η ιδιωτική φωνή απαιτεί νέα εγγραφή. Η μεταφόρτωση επανεκκινεί τον έλεγχο συναίνεσης και αντικαθιστά το δείγμα μετά την επαλήθευση.'
  };
  Object.keys(STR).forEach(function (l) { STR[l]['tw.consent.renew'] = renewal[l]; AP.i18n.add(l, STR[l]); });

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
  function lbl(key, input, vars) {
    var lab = h('label', { cls: 'tw-lbl', text: T(key, vars) });
    var q = (typeof AP.hint === 'function') ? AP.hint(key + '.h', T(key, vars)) : null;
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
  function tag(cls, text) { return h('span', { cls: 'tw-tag ' + cls, text: text }); }
  function dateOf(ts) {
    try { return new Date(Number(ts) * 1000).toLocaleDateString(AP.i18n.locale && AP.i18n.locale() || undefined, { day: 'numeric', month: 'short', year: 'numeric' }); }
    catch (_) { return ''; }
  }
  var LANGS = ['en', 'ro', 'el', 'fr', 'de'];
  var CAPS = ['box', 'highlight', 'oneword', 'slam', 'topline', 'off'];
  var VIDEO_MAX = 32 * 1048576;

  // AdPilot Glass, both themes: theme tokens only (studio.html :root). Cards are glass; the
  // accent is a fill, accent text is --accent2; the code is set in the mono label face.
  if (!document.getElementById('tw-css')) {
    document.head.appendChild(h('style', { id: 'tw-css', text:
      '.tw{max-width:none}.tw-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px}' +
      '.tw-head h1{font-family:var(--fd);font-size:24px;font-weight:800;letter-spacing:-.02em;margin-right:auto;min-width:0;overflow-wrap:anywhere}' +
      '.tw>.tw-sub{color:var(--ink);font-size:13.5px;max-width:760px;margin:-6px 0 14px}' +
      '.tw-card{background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-card);padding:20px 22px;margin-bottom:18px;box-shadow:var(--shadow);-webkit-backdrop-filter:var(--filter);backdrop-filter:var(--filter)}' +
      '.tw-card h2{font-family:var(--fd);font-size:16px;font-weight:700;margin-bottom:8px;position:relative;padding-bottom:9px}' +
      '.tw-card h2::after{content:"";position:absolute;left:0;bottom:0;width:26px;height:3px;border-radius:2px;background:linear-gradient(90deg,var(--accent),var(--clay))}' +
      '.tw-sub{font-size:12.5px;color:var(--muted)}.tw-note{font-size:12px;color:var(--muted);margin-top:6px}.tw-bad{font-size:12.5px;color:var(--bad-ink);margin-top:6px}.tw-ok{font-size:12.5px;color:var(--ok-ink);margin-top:6px}' +
      '.tw-lbl{display:block;font-family:var(--fm);font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:700;margin:12px 0 5px}' +
      '.tw .inp{font-size:13.5px}.tw select.inp{padding-right:30px}.tw textarea.inp{min-height:64px;resize:vertical}.tw input[type=checkbox]{accent-color:var(--accent)}' +
      '.tw-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:0 14px}' +
      '.tw-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px}.tw .tw-dub{width:auto;min-width:150px;flex:0 1 auto}.tw-chk{display:inline-flex;align-items:center;gap:6px;font-size:13px;min-height:32px;margin:2px 12px 2px 0}' +
      '.tw .btn.sm{padding:6px 12px;font-size:12.5px;min-height:34px}' +
      '.tw-tag{font-family:var(--fm);font-size:10px;letter-spacing:.05em;text-transform:uppercase;padding:3px 7px;border-radius:999px;background:var(--wash);color:var(--muted);white-space:nowrap}' +
      '.tw-tag.ready{background:var(--ok-soft);color:var(--ok-ink)}.tw-tag.checking,.tw-tag.rendering,.tw-tag.cloning,.tw-tag.queued,.tw-tag.running{background:var(--accent-soft);color:var(--accent2)}' +
      '.tw-tag.consent_failed,.tw-tag.failed{background:var(--bad-soft);color:var(--bad-ink)}' +
      '.tw-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px;margin-bottom:18px}' +
      '.tw-item{display:flex;gap:12px;align-items:center;background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:12px 14px;text-align:left;cursor:pointer;font-family:var(--fb);color:var(--ink);box-shadow:var(--shadow)}' +
      '.tw-item:hover{border-color:var(--accent-line)}.tw-item:focus-visible{outline:2px solid var(--focus);outline-offset:2px}.tw-item b{display:block;font-family:var(--fd);font-size:14.5px;margin-bottom:4px;overflow-wrap:anywhere}' +
      '.tw-face{width:52px;height:68px;border-radius:10px;object-fit:cover;background:var(--wash);flex:none}' +
      '.tw-code{font-family:var(--fm);font-size:28px;letter-spacing:.3em;font-weight:700;color:var(--accent2);margin:6px 0}' +
      '.tw-sentence{font-size:16px;line-height:1.5;padding:12px 14px;border:1px dashed var(--accent-line);border-radius:12px;background:var(--wash)}' +
      '.tw-looks{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;margin-top:10px}' +
      '.tw-look{position:relative;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--wash)}.tw-look img{display:block;width:100%;aspect-ratio:3/4;object-fit:cover}' +
      '.tw-look .cap{font-size:11px;color:var(--muted);padding:6px 8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.tw-look .x{position:absolute;top:6px;right:6px}' +
      '.tw-opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:8px}' +
      '.tw-opt{text-align:left;font-family:var(--fb);color:var(--ink);background:var(--panel);border:1px solid var(--glass-b);border-radius:var(--r-tile);padding:14px 16px;box-shadow:var(--shadow)}' +
      '.tw-opt.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}.tw-opt b{display:block;font-family:var(--fd);font-size:14.5px;margin-bottom:4px}' +
      '.tw-scene{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-top:10px}.tw-scene-h{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.tw-scene-h b{font-family:var(--fd);margin-right:auto}' +
      '.tw-est{font-family:var(--fm);font-size:12px;color:var(--accent2);margin-top:12px}' +
      '.tw-outs{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;margin-top:10px}.tw-out video{width:100%;border-radius:12px;background:var(--wash)}' +
      '.tw-bar{height:6px;border-radius:3px;background:var(--wash);overflow:hidden;margin-top:8px}.tw-bar>i{display:block;height:100%;background:var(--accent);width:4%;transition:width .4s}' +
      '@media (max-width:640px){.tw{max-width:none}.tw-card{padding:14px 14px}.tw-head h1{font-size:20px}.tw-code{font-size:22px}.tw-list{grid-template-columns:1fr}}'
    }));
  }

  var S = { root: null, cat: null, twins: [], twin: null, scripts: [], script: null, mode: 'list', timers: [] };

  var generation = 0;
  var STUDIO_SELECTION = 'adpilot.twin.selection';
  function remember(t, s) {
    if (!S.cat || !S.cat.studio_scope) return;
    try {
      if (t) sessionStorage.setItem(STUDIO_SELECTION + ':' + S.cat.studio_scope, JSON.stringify([t.id, s && s.id]));
      else sessionStorage.removeItem(STUDIO_SELECTION + ':' + S.cat.studio_scope);
    } catch (e) { /* storage disabled */ }
  }
  function readFailed() {
    stopTimers();
    clear(S.root);
    S.root.appendChild(h('div', { cls: 'tw-card', role: 'alert' }, [
      h('p', {text:T('tw.readError')}),
      h('button', {type:'button', cls:'btn sm', text:T('tw.retry'), onclick:function () { render(S.root); }})
    ]));
  }
  async function load() {
    var version = generation;
    var cat = await AP.api('/twins', { quiet: true });
    if (version !== generation || !cat || !Array.isArray(cat.twins)) throw new Error(T('tw.readError'));
    S.cat = cat;
    S.twins = cat.twins;
    if (S.twin) S.twin = S.twins.find(function (t) { return t.id === S.twin.id; }) || null;
  }
  async function loadScripts() {
    if (!S.twin) { S.scripts = []; S.script = null; return; }
    var version = generation, id = S.twin.id;
    var data = await AP.api('/twins/scripts?twin_id=' + enc(id), { quiet: true });
    if (version !== generation || !S.twin || id !== S.twin.id || !data || !Array.isArray(data.scripts)) throw new Error(T('tw.readError'));
    S.scripts = data.scripts.filter(function (s) { return s.twin_id === id; });
    if (S.script) S.script = S.scripts.find(function (s) { return s.id === S.script.id; }) || null;
  }
  function stopTimers() { generation++; S.timers.forEach(clearInterval); S.timers = []; }
  function watch(jobId, onTick, onDone) {
    var version = generation, busy = false, misses = 0;
    var timer = setInterval(async function () {
      if (busy) return;
      if (!S.root || !document.body.contains(S.root)) { clearInterval(timer); return; }
      busy = true;
      try {
        var j = await AP.api('/jobs/' + enc(jobId), { quiet: true });
        if (version !== generation) return;
        if (!j || !j.status) throw new Error();
        misses = 0;
        if (onTick) onTick(j);
        if (j.status === 'succeeded' || j.status === 'failed') { await onDone(j); clearInterval(timer); }
      } catch (e) { if (version === generation && (++misses >= 3 || e.status === 404)) readFailed(); }
      busy = false;
    }, 4000);
    S.timers.push(timer);
  }
  function readImage(file) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error(T('tw.err.file'))); return; }
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result || '')); };
      r.onerror = function () { reject(new Error(T('tw.err.file'))); };
      r.readAsDataURL(file);
    });
  }
  async function uploadVideo(file) {
    var r = await fetch('/media/upload-video', { method: 'POST', credentials: 'same-origin',
      headers: { 'content-type': 'video/mp4', 'accept': 'application/json' }, body: file });
    var raw = await r.text(); var data = null;
    try { data = JSON.parse(raw); } catch (e) { data = null; }
    if (!r.ok) {
      var d = data && data.detail; var msg = typeof d === 'string' ? d : ((d && d.message) || ('HTTP ' + r.status));
      throw new Error(msg);
    }
    return data;
  }
  function errText(e) { return (AP.errMsg && AP.errMsg(e)) || (e && e.message) || ''; }

  // ------------------------------------------------------------------ list
  function drawList() {
    remember(null);
    var el = S.root; if (!el) return;
    stopTimers();
    clear(el);
    el.classList.add('tw');
    var wrap = h('div', { cls: 'tw-head' }, [h('h1', { text: T('tw.title') })]);
    el.appendChild(wrap);
    el.appendChild(h('p', { cls: 'tw-sub', text: T('tw.sub') }));
    var cat = S.cat || {};
    if (cat.available === false) el.appendChild(h('div', { cls: 'tw-card' }, [h('div', { cls: 'tw-note', text: T('tw.unavailable') })]));
    var list = h('div', { cls: 'tw-list' });
    if (!S.twins.length) el.appendChild(h('div', { cls: 'tw-card' }, [h('div', { cls: 'tw-sub', text: T('tw.empty') })]));
    S.twins.forEach(function (t) {
      var cover = (t.looks || []).find(function (x) { return x.image_id && x.image_id === t.default_look_id; }) || t.portrait;
      var img = cover && cover.url ? h('img', { cls: 'tw-face', alt: '', src: AP.safeUrl(cover.url) }) : null;
      var item = h('button', { cls: 'tw-item', type: 'button', onclick: function () { openTwin(t.id); } }, [img,
        h('div', {}, [h('b', { text: t.name }), tag(t.status, T('tw.st.' + t.status))])]);
      list.appendChild(item);
    });
    el.appendChild(list);
    el.appendChild(newTwinCard());
    el.appendChild(h('p', { cls: 'tw-note', text: T('tw.ai') }));
  }
  function newTwinCard() {
    var cat = S.cat || {}, limit = cat.limit == null ? 0 : cat.limit;
    var card = h('div', { cls: 'tw-card' }, [h('h2', { text: T('tw.new') })]);
    if (limit === 0) { card.appendChild(h('div', { cls: 'tw-note', text: T('tw.limit.none') })); return card; }
    if (limit > 0) card.appendChild(h('div', { cls: 'tw-sub', text: T('tw.limit', { n: limit }) }));
    var name = h('input', { cls: 'inp', type: 'text', maxlength: '60', placeholder: T('tw.name.ph') });
    var lang = select(LANGS.map(function (l) { return { id: l, label: T('tw.l.' + l) }; }), (AP.i18n.locale && AP.i18n.locale() || 'en').slice(0, 2));
    if (LANGS.indexOf(lang.value) < 0) lang.value = 'en';
    var file = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp' });
    var msg = h('div', { cls: 'tw-note' });
    var btn = h('button', { cls: 'btn', type: 'button', text: T('tw.create'), onclick: async function () {
      if (!file.files || !file.files[0]) { AP.toast(T('tw.err.file'), true); return; }
      btn.disabled = true; btn.textContent = T('tw.creating');
      try {
        var dataUrl = await readImage(file.files[0]);
        var up = await AP.api('/media/upload', { method: 'POST', body: { image: dataUrl } });
        var t = await AP.api('/twins', { method: 'POST', body: { name: name.value || 'Me', portrait_image_id: up.id || up.image_id, language: lang.value } });
        await load();
        openTwin(t.id);
      } catch (e) { msg.textContent = errText(e); msg.className = 'tw-bad'; }
      btn.disabled = false; btn.textContent = T('tw.create');
    } });
    card.appendChild(h('div', { cls: 'tw-grid' }, [lbl('tw.name', name), lbl('tw.lang', lang)]));
    card.appendChild(lbl('tw.portrait', file));
    card.appendChild(h('div', { cls: 'tw-note', text: T('tw.portrait.hint') }));
    card.appendChild(h('div', { cls: 'tw-row' }, [btn]));
    card.appendChild(msg);
    return card;
  }

  // ------------------------------------------------------------------ twin
  async function openTwin(id) {
    S.twin = S.twins.filter(function (t) { return t.id === id; })[0] || null;
    S.script = null; S.mode = 'twin';
    stopTimers(); remember(S.twin);
    var version = generation;
    try { await loadScripts(); } catch (e) { if (version === generation) readFailed(); return; }
    drawTwin();
  }
  async function refreshTwin() {
    var version = generation;
    try { await load(); await loadScripts(); } catch (e) { if (version === generation) readFailed(); return; }
    if (S.mode === 'twin') drawTwin(); else if (S.mode === 'script') drawScript();
  }
  function drawTwin() {
    remember(S.twin);
    var el = S.root, t = S.twin; if (!el || !t) { drawList(); return; }
    t.portrait = t.portrait || {};
    stopTimers();
    clear(el);
    el.classList.add('tw');
    var head = h('div', { cls: 'tw-head' }, [h('h1', { text: t.name }), tag(t.status, T('tw.st.' + t.status)),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.back'), onclick: function () { S.twin = null; S.mode = 'list'; drawList(); } }),
      h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.delete'), onclick: async function () {
        if (!window.confirm(T('tw.confirmDelete'))) return;
        try { await AP.api('/twins/' + enc(t.id), { method: 'DELETE' }); await load(); S.twin = null; S.mode = 'list'; drawList(); } catch (e) { /* toasted */ }
      } })]);
    el.appendChild(head);
    el.appendChild(appearanceCard(t));
    el.appendChild(consentCard(t));
    if (t.status === 'ready') {
      el.appendChild(looksCard(t));
      el.appendChild(voiceCard(t));
      el.appendChild(scriptsCard(t));
    }
    el.appendChild(h('p', { cls: 'tw-note', text: T('tw.ai') }));
  }
  function consentCard(t) {
    var cat = S.cat || {}, c = t.consent || {}, cs = cat.consent || {};
    var card = h('div', { cls: 'tw-card' }, [h('h2', { text: T('tw.consent.h') })]);
    if (t.status === 'ready') {
      card.appendChild(h('div', { cls: 'tw-ok', text: T('tw.consent.ok', { d: dateOf(c.verified_at) }) + ' ' + T('tw.consent.clip', { s: c.clip_seconds || 0 }) }));
      card.appendChild(h('div', { cls: 'tw-note', text: T('tw.consent.notChecked') }));
      if (c.error) card.appendChild(h('div', {cls:'tw-bad', text:c.error}));
      if (!c.private_renewal && !S.replace) {
        card.appendChild(h('button', {cls:'btn ghost sm',type:'button',text:T('tw.replace'),onclick:function () {
          S.replace = true; drawTwin(); S.replace = false;
        }}));
        return card;
      }
      card.appendChild(h('p', {cls:'tw-note', text:T('tw.hdGuide')}));
      if (c.private_renewal)
      card.appendChild(h('p', { cls: 'tw-note', text: T('tw.consent.renew') }));
    }
    card.appendChild(h('div', { cls: 'tw-sub', text: T('tw.consent.sub', { min: cs.min_seconds || 10, max: cs.max_seconds || 120 }) }));
    card.appendChild(h('div', { cls: 'tw-lbl', text: T('tw.consent.code') }));
    card.appendChild(h('div', { cls: 'tw-code', text: String(c.code || '').split('').join(' ') }));
    card.appendChild(h('div', { cls: 'tw-sentence', text: c.sentence || '' }));
    if (t.status === 'checking') {
      card.appendChild(h('div', { cls: 'tw-note', text: T('tw.consent.checking') }));
      var bar = h('div', { cls: 'tw-bar' }, [h('i')]);
      card.appendChild(bar);
      if (t.job_id) watch(t.job_id, function (j) { bar.firstChild.style.width = Math.max(4, Math.min(100, parseFloat((j.progress || {}).pct) || 4)) + '%'; }, refreshTwin);
      return card;
    }
    if (t.status === 'consent_failed' && c.error) card.appendChild(h('div', { cls: 'tw-bad', text: c.error }));
    var file = h('input', { type: 'file', accept: 'video/mp4,video/quicktime,.mp4,.mov' });
    var msg = h('div', { cls: 'tw-note' });
    var btn = h('button', { cls: 'btn', type: 'button', text: T(t.status === 'consent_failed' ? 'tw.consent.redo' : 'tw.consent.send'), onclick: async function () {
      var f = file.files && file.files[0];
      if (!f) { AP.toast(T('tw.err.file'), true); return; }
      if (f.size > VIDEO_MAX) { AP.toast(T('tw.err.big'), true); return; }
      btn.disabled = true; btn.textContent = T('tw.consent.sending');
      try {
        var up = await uploadVideo(f);
        await AP.api('/twins/' + enc(t.id) + '/consent', { method: 'POST', body: { video_id: up.id } });
        await refreshTwin();
        return;
      } catch (e) { msg.textContent = errText(e); msg.className = 'tw-bad'; }
      btn.disabled = false; btn.textContent = T('tw.consent.send');
    } });
    card.appendChild(lbl('tw.consent.pick', file));
    card.appendChild(h('div', { cls: 'tw-row' }, [btn]));
    card.appendChild(msg);
    card.appendChild(h('div', { cls: 'tw-note', text: T('tw.consent.notChecked') }));
    return card;
  }
  function appearanceCard(t) {
    var card = h('div', {cls:'tw-card'}, [h('h2', {text:T('tw.portrait')})]);
    var row = h('div', {cls:'tw-row'}), source, blob;
    var file = h('input', {type:'file', accept:'image/png,image/jpeg,image/webp,video/mp4,video/webm,video/quicktime'});
    var display = h('div', {cls:'tw-row'});
    var note = h('div', {cls:'tw-note', role:'status'});
    var name = h('input', {cls:'inp', maxlength:80, placeholder:T('tw.name'), 'aria-label':T('tw.name')});
    function show(url, movie) {
      clear(display);
      source = h(movie ? 'video' : 'img', {controls:movie, playsinline:true, alt:t.name, style:'max-width:100%;max-height:300px'});
      source.onload = source.onloadeddata = source.onerror = function () {
        if (blob === url) { URL.revokeObjectURL(url); blob = null; }
      };
      source.src = url;
      display.appendChild(source);
    }
    if (t.portrait.url) show(AP.safeUrl(t.portrait.url), false);
    file.onchange = function () {
      if (blob) URL.revokeObjectURL(blob);
      var f = file.files[0];
      if (!f) return;
      blob = URL.createObjectURL(f);
      show(blob, f.type.indexOf('video/') === 0);
    };
    function action(label, op) {
      row.appendChild(h('button', {type:'button', cls:'btn ghost sm', text:T(label), onclick:async function () {
        var data = {action:op};
        if (op === 'remove' || op === 'replace') data.selected = (t.portrait || {}).image_id || '';
        if (op === 'remove') {
          if (!window.confirm(T('tw.removeConfirm'))) return;
        } else {
          if (!file.files[0] || !source || (source.tagName === 'VIDEO' && source.readyState < 2)) { note.textContent = T('tw.err.file'); return; }
          var w = source.videoWidth || source.naturalWidth, height = source.videoHeight || source.naturalHeight;
          if (!w || !height) { note.textContent = T('tw.err.file'); return; }
          if (source.pause) source.pause();
          if (!window.confirm(T('tw.permission'))) return;
          var canvas = document.createElement('canvas'), scale = Math.min(1,2048/Math.max(w,height));
          canvas.width = Math.round(w*scale); canvas.height = Math.round(height*scale);
          canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height);
          data.image = canvas.toDataURL('image/png');
          if (data.image.length > 12000000) data.image = canvas.toDataURL('image/webp', 0.96);
          data.name = name.value; data.authorized = true;
        }
        row.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
        try {
          await AP.api('/twins/'+enc(t.id)+'/appearance', {method:'POST', body:data});
          await refreshTwin();
        } catch (e) {
          note.textContent = errText(e);
          row.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
        }
      }}));
    }
    action('tw.replace','replace');
    if ((t.portrait || {}).image_id) action('tw.removePhoto','remove');
    if (t.status === 'ready') action('tw.import','import');
    [display,h('p',{cls:'tw-note',text:T('tw.frame')}),file,name,row,note].forEach(function (e) { card.appendChild(e); });
    return card;
  }
  function looksCard(t) {
    var cat = S.cat || {}, cr = cat.credits || {};
    var card = h('div', { cls: 'tw-card' }, [h('h2', { text: T('tw.looks.h') }), h('div', { cls: 'tw-sub', text: T('tw.looks.sub', { n: cr.look == null ? 3 : cr.look, max: t.looks_max || 12 }) })]);
    var grid = h('div', { cls: 'tw-looks' });
    if (t.portrait.url) grid.appendChild(h('div', { cls: 'tw-look' }, [h('img', { alt: '', src: AP.safeUrl(t.portrait && t.portrait.url || '') }), h('div', { cls: 'cap', text: T('tw.looks.portrait') })]));
    var pending = false;
    (t.looks || []).forEach(function (lk) {
      var box = h('div', { cls: 'tw-look' });
      if (lk.status === 'ready' && lk.url) box.appendChild(h('img', { alt: lk.prompt || '', src: AP.safeUrl(lk.url) }));
      else box.appendChild(h('div', { cls: 'cap', text: lk.status === 'failed' ? T('tw.looks.failed') : T('tw.looks.adding') }));
      if (lk.status !== 'ready' && lk.status !== 'failed') pending = true;
      box.appendChild(h('div', { cls: 'cap', text: (lk.prompt || '') }));
      box.appendChild(h('button', { cls: 'btn ghost sm x', type: 'button', text: T('tw.looks.remove'), onclick: async function () {
        try { await AP.api('/twins/' + enc(t.id) + '/looks/' + enc(lk.image_id || lk.id || ''), { method: 'DELETE' }); await refreshTwin(); } catch (e) { /* toasted */ }
      } }));
      if (lk.status === 'ready' && lk.image_id && lk.url) {
        box.appendChild(h('button', {type:'button', cls:'btn ghost sm', disabled:t.default_look_id === lk.image_id,
          text:T(t.default_look_id === lk.image_id ? 'tw.default' : 'tw.makeDefault'), onclick:async function () {
            try {
              await AP.api('/twins/'+enc(t.id)+'/appearance', {method:'POST', body:{action:'default',selected:lk.image_id}});
              await refreshTwin();
            } catch (e) { AP.toast(errText(e), true); }
          }}));
        box.appendChild(h('button', {type:'button', cls:'btn ghost sm', text:T('tw.useLook'),
          onclick:function () { newScript(t, lk.image_id); }}));
      }
      grid.appendChild(box);
    });
    card.appendChild(grid);
    if (pending) { var timer = setInterval(function () { if (!document.body.contains(card)) { clearInterval(timer); return; } refreshTwin(); }, 5000); S.timers.push(timer); }
    var prompt = h('input', { cls: 'inp', type: 'text', maxlength: '400', placeholder: T('tw.looks.ph') });
    var btn = h('button', { cls: 'btn sm', type: 'button', text: T('tw.looks.add'), onclick: async function () {
      if ((prompt.value || '').trim().length < 4) return;
      btn.disabled = true; btn.textContent = T('tw.looks.adding');
      try { await AP.api('/twins/' + enc(t.id) + '/looks', { method: 'POST', body: { prompt: prompt.value.trim() } }); await refreshTwin(); return; } catch (e) { /* toasted */ }
      btn.disabled = false; btn.textContent = T('tw.looks.add');
    } });
    if ((t.portrait || {}).image_id) card.appendChild(h('div', { cls: 'tw-row' }, [prompt, btn]));
    return card;
  }
  function voiceCard(t) {
    var cat = S.cat || {}, cr = cat.credits || {}, v = t.voice || {};
    var card = h('div', { cls: 'tw-card' }, [h('h2', { text: T('tw.voice.h') }), h('div', { cls: 'tw-sub', text: T('tw.voice.sub') })]);
    var opts = h('div', { cls: 'tw-opts' });
    [['economy', 'tw.voice.economy', 'tw.voice.economy.d'], ['premium', 'tw.voice.premium', 'tw.voice.premium.d']].forEach(function (o) {
      var rung = o[0], on = v.rung === rung && (v.status === 'ready' || v.status === 'cloning');
      var box = h('div', { cls: 'tw-opt' + (on ? ' on' : '') }, [h('b', { text: T(o[1]) }),
        h('div', { cls: 'tw-sub', text: T(o[2], { n: (cr.clone || {})[rung] == null ? '' : cr.clone[rung], s: (cr.speech_per_1k || {})[rung] == null ? '' : cr.speech_per_1k[rung] }) })]);
      var row = h('div', { cls: 'tw-row' });
      if (on && v.status === 'ready') row.appendChild(tag('ready', T('tw.voice.ready')));
      else if (on && v.status === 'cloning') { row.appendChild(tag('cloning', T('tw.voice.cloning'))); if (v.job_id || t.job_id) { /* polled below */ } }
      else if (rung === 'premium' && cat.premium_in_plan === false) row.appendChild(h('span', { cls: 'tw-note', text: T('tw.voice.notInPlan') }));
      else if (rung === 'premium' && cat.premium_voice === false) row.appendChild(h('span', { cls: 'tw-note', text: T('tw.unavailable') }));
      else if (rung === 'premium' && cat.owner_preview && v.error) {
        var task = h('input', {placeholder:'Task ID (optional)', 'aria-label':'Completed task ID', maxlength:32, autocomplete:'off'});
        var expected = h('input', {placeholder:'Voice ID (optional)', 'aria-label':'Expected voice ID', maxlength:23, autocomplete:'off'});
        var recover = h('button', {cls:'btn sm', type:'button', text:'Recover existing HD · 0 credits', onclick:async function () {
          recover.disabled = true;
          try {
            await AP.api('/twins/' + enc(t.id) + '/recover-hd', {method:'POST', body:{task:task.value.trim(), expected:expected.value.trim()}});
            await refreshTwin();
          } catch (e) { resultNote.textContent = errText(e); }
          finally { recover.disabled = false; }
        }});
        var resultNote = h('div', {role:'status', cls:'tw-note'});
        box.appendChild(h('div', {cls:'tw-note', text:'Search completed jobs automatically or verify the IDs from your provider receipt. No new clone will be ordered.'}));
        box.appendChild(task); box.appendChild(expected); box.appendChild(resultNote);
        row.appendChild(recover);
      }
      else row.appendChild(h('button', { cls: 'btn sm', type: 'button', text: T('tw.voice.use'), onclick: async function () {
        try { await AP.api('/twins/' + enc(t.id) + '/voice', { method: 'POST', body: { rung: rung } }); await refreshTwin(); } catch (e) { /* toasted */ }
      } }));
      box.appendChild(row);
      opts.appendChild(box);
    });
    card.appendChild(opts);
    card.appendChild(h('p', {cls:'tw-note', text:T('tw.hdGuide')}));
    if (cat.premium_in_plan && cat.premium_voice && v.status !== 'cloning') {
      var result = h('div', {cls:'tw-note', role:'status'});
      var check = h('button', {type:'button', cls:'btn ghost sm', text:T('tw.checkHD'), onclick:async function () {
        check.disabled = true; result.textContent = T('tw.checking');
        try {
          var report = await AP.api('/twins/' + enc(t.id) + '/hd-check', {method:'POST'});
          result.textContent = T(report.eligible ? 'tw.hdPass' : 'tw.hdShort', {n:report.audible_seconds});
        } catch (e) { result.textContent = errText(e); }
        finally { check.disabled = false; }
      }});
      card.appendChild(check); card.appendChild(result);
    }
    if (cat.owner_preview && v.status === 'ready' && v.rung === 'economy') {
      var replay = cat.owner_preview === 'replay';
      var preview = h('button', { type: 'button', cls: 'btn ghost sm', text: replay ? T('tw.voice.replay') : T('tw.voice.preview', {provider:cat.owner_preview}), onclick: async function () {
        preview.disabled = true;
        try {
          var audio = document.createElement('audio');
          audio.controls = true;
          if (replay) {
            audio.src = '/twins/' + enc(t.id) + '/scene-audio';
          } else {
            var response = await AP.api('/twins/' + enc(t.id) + '/economy-preview', { method: 'POST', body: {} });
            var raw = atob(response.mp3);
            var bytes = Uint8Array.from(raw, function (c) { return c.charCodeAt(0); });
            var url = URL.createObjectURL(new Blob([bytes], {type: raw.startsWith('RIFF') ? 'audio/wav' : 'audio/mpeg'}));
            audio.src = url;
            var observer = new MutationObserver(function () {
              if (!audio.isConnected) { URL.revokeObjectURL(url); observer.disconnect(); }
            });
            if (!card.isConnected) { URL.revokeObjectURL(url); return; }
            observer.observe(document.body, { childList: true, subtree: true });
          }
          audio.onerror = function () { card.appendChild(h('div', {cls:'tw-bad', text:T('tw.unavailable')})); };
          card.appendChild(audio);
        } catch (e) { /* API displays the error. Never auto-retry a generation. */ }
      } });
      card.appendChild(preview);
    }
    if (v.status === 'cloning') { var timer = setInterval(function () { if (!document.body.contains(card)) { clearInterval(timer); return; } refreshTwin(); }, 5000); S.timers.push(timer); }
    if (v.status === 'failed' || v.error) card.appendChild(h('div', { cls: 'tw-bad', text: v.error || T('tw.voice.failed') }));
    if (v.status === 'ready') card.appendChild(h('div', { cls: 'tw-row' }, [h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.voice.forget'), onclick: async function () {
      try { await AP.api('/twins/' + enc(t.id) + '/voice', { method: 'DELETE' }); await refreshTwin(); } catch (e) { /* toasted */ }
    } })]));
    return card;
  }
  function newScript(t, selected) {
      S.script = { id: null, twin_id: t.id, title: '', language: t.language || 'en', rung: 'economy', aspects: ['9:16'], caption_style: 'highlight',
        scenes: [{ id: null, text: '', look_id: selected, broll: '' }], status: 'draft', outputs: {} };
      S.mode = 'script'; drawScript();
  }
  function scriptsCard(t) {
    var card = h('div', { cls: 'tw-card' }, [h('h2', { text: T('tw.scripts.h') }), h('div', { cls: 'tw-sub', text: T('tw.scripts.sub') })]);
    var list = h('div', { cls: 'tw-list' });
    if (!S.scripts.length) card.appendChild(h('div', { cls: 'tw-note', text: T('tw.scripts.empty') }));
    S.scripts.forEach(function (s) {
      list.appendChild(h('button', { cls: 'tw-item', type: 'button', onclick: function () { S.script = s; S.mode = 'script'; drawScript(); } }, [
        h('div', {}, [h('b', { text: s.title || '' }), tag(s.status, T('tw.sst.' + s.status)), ' ', h('span', { cls: 'tw-sub', text: (s.language || '').toUpperCase() + ' · ' + (s.scenes || []).length })])]));
    });
    card.appendChild(list);
    card.appendChild(h('div', { cls: 'tw-row' }, [h('button', { cls: 'btn sm', type: 'button', text: T('tw.scripts.new'), onclick: function () {
      var looks = (t.looks || []).filter(function (l) { return l.status === 'ready' && l.image_id && l.url; });
      newScript(t, t.default_look_id || (looks.length === 1 ? looks[0].image_id : (looks.length || !(t.portrait || {}).image_id ? undefined : null)));
    } })]));
    return card;
  }

  // ------------------------------------------------------------------ script
  function sceneSeconds(text) { var w = (String(text || '').match(/\S+/g) || []).length; return Math.max(3, Math.round(w / 2.5)); }
  // Keep the speech key and hint in sync with scripts.spoken_text.
  function roSpeech(text, hint) {
    var normalized = String(text || '').normalize('NFC').replace(/[ŞşŢţ]/g, function (ch) {
      return 'ȘșȚț'['ŞşŢţ'.indexOf(ch)];
    });
    return normalized.replace(/(^|[^\p{L}\p{N}_@./])(micro(?![\p{L}\p{N}_]|\.[a-z])(?:([ \t\u00a0]+(?:3|trei))(?![\p{L}\p{N}_/–-]|[.,:]\p{N}))?)/giu,
      function (_, prefix, display, district) {
        var speech = district ? 'micro trei' : 'mi-cro';
        if (hint && (!hint.speech || district)) { hint.speech = speech; hint.display = display; }
        return prefix + speech;
      });
  }
  function localEstimate(s) {
    var cr = (S.cat && S.cat.credits) || {}, t = S.twin || {}, voice = (t.voice || {}).rung === 'premium' && (t.voice || {}).status === 'ready' ? 'premium' : 'economy';
    var perBlock = (cr.avatar_per_block || {})[s.rung] || 0, perK = (cr.speech_per_1k || {})[voice] || 0, broll = cr.broll_each || 0, bs = cr.block_seconds || 15;
    var secs = 0, credits = 0, spoken = new Set();
    (s.scenes || []).forEach(function (sc) {
      var text = String(sc.text || '').trim().replace(/\s+/g, ' ');
      if (!text) return;
      var n = (sc.current && sc.seconds) || sceneSeconds(text);
      secs += n;
      if (sc.current) return;
      credits += perBlock * Math.max(1, Math.ceil(n / bs));
      var take = s.language === 'ro' ? roSpeech(text) : null;
      if (!take || !spoken.has(take)) credits += perK * Math.max(1, Math.ceil(text.length / 1000));
      if (take) spoken.add(take);
      if (sc.broll && n >= 7) credits += broll;
    });
    return { seconds: secs, credits: credits };
  }
  function drawScript() {
    remember(S.twin, S.script);
    var el = S.root, s = S.script, t = S.twin; if (!el || !s || !t) { drawTwin(); return; }
    stopTimers();
    clear(el);
    el.classList.add('tw');
    var cat = S.cat || {}, cr = cat.credits || {}, lim = cat.limits || {};
    var ro = s.status === 'rendering';
    var head = h('div', { cls: 'tw-head' }, [h('h1', { text: s.title || T('tw.scripts.new') }), tag(s.status, T('tw.sst.' + s.status)),
      h('button', { cls: 'btn ghost sm', type: 'button', text: t.name, onclick: function () { S.script = null; S.mode = 'twin'; drawTwin(); } })]);
    if (s.id && !ro) head.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.delete.script'), onclick: async function () {
      if (!window.confirm(T('tw.confirmDeleteScript'))) return;
      try { await AP.api('/twins/scripts/' + enc(s.id), { method: 'DELETE' }); S.script = null; S.mode = 'twin'; await refreshTwin(); } catch (e) { /* toasted */ }
    } }));
    el.appendChild(head);
    var card = h('div', { cls: 'tw-card' });
    var title = h('input', { cls: 'inp', type: 'text', maxlength: '80', placeholder: T('tw.script.title.ph'), value: s.title || '', disabled: ro });
    var lang = select(LANGS.map(function (l) { return { id: l, label: T('tw.l.' + l) }; }), LANGS.indexOf(s.language) >= 0 ? s.language : 'en');
    lang.disabled = ro;
    var rung = select((lim.rungs || ['economy', 'standard', 'premium']).map(function (r) { return { id: r, label: T('tw.rung.' + r, { n: (cr.avatar_per_block || {})[r] || 0 }) }; }), s.rung || 'economy', function () { s.rung = rung.value; invalidateFootage(); });
    rung.disabled = ro;
    var caps = select(CAPS.map(function (c) { return { id: c, label: T('tw.cap.' + c) }; }), s.caption_style || 'highlight');
    caps.disabled = ro;
    card.appendChild(h('div', { cls: 'tw-grid' }, [lbl('tw.script.title', title), lbl('tw.script.lang', lang), lbl('tw.script.rung', rung), lbl('tw.script.captions', caps)]));
    var asp = h('div', { cls: 'tw-row' });
    var boxes = {};
    (lim.aspects || ['9:16', '1:1', '16:9', '4:5']).forEach(function (a) {
      var cb = h('input', { type: 'checkbox', checked: (s.aspects || []).indexOf(a) >= 0, disabled: ro });
      boxes[a] = cb;
      asp.appendChild(h('label', { cls: 'tw-chk' }, [cb, a]));
    });
    card.appendChild(h('div', {}, [h('div', { cls: 'tw-lbl', text: T('tw.script.aspects') }), asp]));
    // scenes
    var scenesHost = h('div', {});
    var est = h('div', { cls: 'tw-est' });
    function estText() {
      var e = localEstimate(s);
      if (!e.credits && s.language === 'ro' && s.id && (s.can_assemble || caps.value !== s.caption_style)) return T('tw.recaption');
      return e.credits ? T('tw.est', { s: e.seconds, c: e.credits }) : T('tw.est.free');
    }
    function lookOpts() {
      return [{ id: '?', label: T('tw.chooseLook') }].concat((t.portrait || {}).image_id ? [{ id: '', label: T('tw.looks.portrait') }] : []).concat((t.looks || []).filter(function (l) { return l.status === 'ready'; }).map(function (l) { return { id: l.image_id, label: l.prompt || l.image_id }; }));
    }
    function drawScenes() {
      clear(scenesHost);
      (s.scenes || []).forEach(function (sc, i) {
        var box = h('div', { cls: 'tw-scene' });
        var hd = h('div', { cls: 'tw-scene-h' }, [h('b', { text: T('tw.scene', { n: i + 1 }) })]);
        if (sc.id && sc.rendered != null && (!ro || sc.current)) hd.appendChild(tag(sc.current ? 'ready' : 'queued', T(sc.current ? 'tw.scene.current' : 'tw.scene.changed')));
        if (!ro && s.scenes.length > 1) hd.appendChild(h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.scene.remove'), onclick: function () { s.scenes.splice(i, 1); drawScenes(); est.textContent = estText(); } }));
        box.appendChild(hd);
        var ta = h('textarea', { cls: 'inp', maxlength: String(lim.scene_chars || 600), placeholder: T('tw.scene.ph', { n: lim.scene_chars || 600 }), disabled: ro,
          oninput: function () { sc.text = ta.value; sc.current = false; est.textContent = estText(); } });
        ta.value = sc.text || '';
        box.appendChild(ta);
        if (!ro && typeof AP.examples === 'function') { var exr = AP.examples('tw.scene', ta); if (exr) box.appendChild(exr); }
        var preview = h('div', {cls:'tw-look', style:'max-width:128px'});
        var speechHint = h('div', {cls:'tw-note'});
        function showPronunciation() {
          var hint = {};
          if (lang.value === 'ro') roSpeech(ta.value, hint);
          speechHint.textContent = hint.speech ? T('tw.roMicro', hint) : '';
        }
        ta.addEventListener('input', showPronunciation);
        showPronunciation();
        box.appendChild(speechHint);
        function showLook() {
          clear(preview);
          var lk = (t.looks || []).find(function (x) { return x.image_id === sc.look_id && x.status === 'ready'; });
          var url = sc.look_id === null ? (t.portrait || {}).url : lk && lk.url;
          if (url) preview.appendChild(h('img', {src:AP.safeUrl(url),alt:lk ? lk.prompt : T('tw.looks.portrait')}));
          else preview.appendChild(h('span', {cls:'tw-bad',text:T('tw.chooseLook')}));
        }
        var look = select(lookOpts(), sc.look_id === undefined ? '?' : (sc.look_id || ''), function () {
          sc.look_id = look.value === '?' ? undefined : (look.value || null);
          sc.current = false; showLook(); showMovement(); est.textContent = estText();
        });
        if (look.selectedIndex < 0) look.value = '?';
        showLook();
        box.appendChild(preview);
        look.disabled = ro;
        var direction = select(['default', 'close', 'wide', 'desk', 'cafe', 'podcast'].map(function (id) {
          return { id: id, label: T('tw.direction.' + id) };
        }), sc.direction || 'default', function () {
          sc.direction = direction.value;
          sc.current = false;
          drawScenes();
          est.textContent = estText();
        });
        function showMovement() {
          var source = sc.look_id === null ? t.portrait : (t.looks || []).find(function (x) {
            return x.status === 'ready' && x.image_id && x.image_id === sc.look_id;
          });
          var mode = source && source.auto_direction;
          var known = ['close', 'wide', 'desk', 'cafe', 'podcast'].indexOf(mode) >= 0;
          direction.options[0].textContent = T('tw.direction.default') +
            (known ? ' · ' + T('tw.direction.' + mode).split(' · ')[0] : '');
        }
        showMovement();
        direction.setAttribute('aria-label', T('tw.direction') + ' · ' + T('tw.scene', { n: i + 1 }));
        direction.disabled = ro;
        var broll = h('input', { cls: 'inp', type: 'text', maxlength: '200', placeholder: T('tw.scene.broll.ph'), value: sc.broll || '', disabled: ro,
          oninput: function () { sc.broll = broll.value; sc.current = false; est.textContent = estText(); } });
        box.appendChild(h('div', { cls: 'tw-grid' }, [lbl('tw.scene.look', look), lbl('tw.direction', direction), lbl('tw.scene.broll', broll, { n: cr.broll_each == null ? 10 : cr.broll_each })]));
        scenesHost.appendChild(box);
      });
    }
    drawScenes();
    function invalidateFootage() {
      s.scenes.forEach(function (sc) { sc.current = false; });
      drawScenes(); est.textContent = estText();
    }
    lang.addEventListener('change', function () { s.language = lang.value; invalidateFootage(); });
    caps.addEventListener('change', function () { est.textContent = estText(); });
    asp.addEventListener('change', function () {
      var primary = body().aspects[0] || '9:16';
      if (primary !== (s.aspects || [])[0]) invalidateFootage();
    });
    card.appendChild(scenesHost);
    if (!ro) card.appendChild(h('div', { cls: 'tw-row' }, [h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.scene.add'), onclick: function () {
      if ((s.scenes || []).length >= (lim.scenes || 8)) return;
      s.scenes.push({ id: null, text: '', look_id: s.scenes[s.scenes.length - 1].look_id, broll: '' }); drawScenes(); est.textContent = estText();
    } })]));
    est.textContent = estText();
    if (!ro) card.appendChild(est);
    var msg = h('div', { cls: 'tw-note' });
    function body() {
      return { title: title.value, language: lang.value, rung: rung.value, caption_style: caps.value,
        aspects: Object.keys(boxes).filter(function (a) { return boxes[a].checked; }),
        scenes: (s.scenes || []).filter(function (sc) { return (sc.text || '').trim(); }).map(function (sc) { return { id: sc.id || undefined, text: sc.text, look_id: sc.look_id || null, direction: sc.direction || 'default', broll: sc.broll || '' }; }) };
    }
    async function save() {
      if (s.scenes.some(function (sc) {
        return sc.look_id === null ? !(t.portrait || {}).image_id : !(t.looks || []).some(function (lk) { return lk.status === 'ready' && lk.image_id && lk.image_id === sc.look_id; });
      })) throw new Error(T('tw.chooseLook'));
      var b = body();
      if (!b.scenes.length) throw new Error(T('tw.scene.ph', { n: lim.scene_chars || 600 }));
      var out = s.id ? await AP.api('/twins/scripts/' + enc(s.id), { method: 'PATCH', body: b })
        : await AP.api('/twins/scripts', { method: 'POST', body: Object.assign({ twin_id: t.id }, b) });
      S.script = out; s.id = out.id; remember(t, out);
      return out;
    }
    var acts = h('div', { cls: 'tw-row' });
    if (!ro) {
      var saveBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.save'), onclick: async function () {
        saveBtn.disabled = true; saveBtn.textContent = T('tw.saving');
        try { await save(); await loadScripts(); drawScript(); AP.toast(T('tw.saved')); return; } catch (e) { msg.textContent = errText(e); msg.className = 'tw-bad'; }
        saveBtn.disabled = false; saveBtn.textContent = T('tw.save');
      } });
      acts.appendChild(saveBtn);
      var renderBtn = h('button', { cls: 'btn sm', type: 'button', text: T('tw.render'), onclick: async function () {
        if ((t.voice || {}).status !== 'ready') { AP.toast(T('tw.needVoice'), true); return; }
        renderBtn.disabled = true; renderBtn.textContent = T('tw.rendering');
        try {
          var displayed = localEstimate(s).credits;
          var saved = await save();
          if (saved.estimate && saved.estimate.credits > displayed) {
            drawScript();
            AP.toast(T('tw.costChanged', { c: saved.estimate.credits }), true);
            return;
          }
          var endpoint = saved.can_assemble && saved.estimate && saved.estimate.credits === 0
            ? '/render?assembly_only=true' : '/render';
          await AP.api('/twins/scripts/' + enc(saved.id) + endpoint, { method: 'POST' });
          await refreshTwin(); return;
        } catch (e) { msg.textContent = errText(e); msg.className = 'tw-bad'; }
        renderBtn.disabled = false; renderBtn.textContent = T('tw.render');
      } });
      if (s.can_assemble && s.status === 'failed') {
        var finish = h('button', {cls:'btn sm', type:'button', text:T('tw.finish'), onclick:async function () {
          finish.disabled = true; saveBtn.disabled = true;
          try {
            await AP.api('/twins/scripts/' + enc(s.id) + '/render?assembly_only=true', {method:'POST'});
            await refreshTwin();
          } catch (e) { readFailed(); }
        }});
        acts.appendChild(finish);
        function onEdit() { if (finish.parentNode) finish.replaceWith(renderBtn); }
        card.addEventListener('input', onEdit, {once:true});
        card.addEventListener('click', function (event) {
          if (event.target.closest('button') && event.target !== finish && event.target !== saveBtn) onEdit();
        });
      } else acts.appendChild(renderBtn);
      if (s.id) {
        var dubLangs = LANGS.filter(function (l) { return l !== s.language; });
        var dub = select(dubLangs.map(function (l) { return { id: l, label: T('tw.l.' + l) }; }), dubLangs[0]);
        dub.classList.add('tw-dub');
        var dubBtn = h('button', { cls: 'btn ghost sm', type: 'button', text: T('tw.translate.go'), onclick: async function () {
          dubBtn.disabled = true;
          try {
            var out = await AP.api('/twins/scripts/' + enc(s.id) + '/translate', { method: 'POST', body: { language: dub.value }, quiet: true });
            await loadScripts(); S.script = out; AP.toast(T('tw.translated')); drawScript(); return;
          } catch (e) { msg.textContent = (e && e.code === 'no_llm') ? T('tw.noLlm') : errText(e); msg.className = 'tw-bad'; }
          dubBtn.disabled = false;
        } });
        acts.appendChild(h('span', { cls: 'tw-sub', text: T('tw.translate') }));
        acts.appendChild(dub);
        acts.appendChild(dubBtn);
      }
    }
    card.appendChild(acts);
    card.appendChild(msg);
    if (ro) {
      var note = h('div', {cls:'tw-note',role:'status'});
      var bar = h('div', { cls: 'tw-bar', role:'progressbar', 'aria-label':T('tw.rendering') }, [h('i')]);
      var clock = h('div', {cls:'tw-sub'}), hint = h('div', {cls:'tw-note'});
      card.insertBefore(h('div', {cls:'tw-progress'}, [note, bar, clock, hint]), card.firstChild);
      var lastStage = '', changed = Date.now(), received = changed, started = null;
      function updateTime() {
        var now = Date.now(), seconds = Math.max(0, Math.floor((now - started) / 1000));
        if (started) clock.textContent = T('tw.progress.elapsed') + ' ' + Math.floor(seconds/60) + ':' + String(seconds%60).padStart(2,'0');
        var warning = now - received > 15000 ? T('tw.progress.offline') : now - changed >= 90000 ? T('tw.progress.slow') : '';
        hint.textContent = (warning ? warning + ' ' : '') + T('tw.progress.background');
      }
      function tick(j) {
        var progress = j.progress || {}, msg = progress.message || '';
        var pct = Math.min(99, Math.max(Number(s.progress) || 0, Number(progress.pct) || 0));
        var label = T(pct >= 80 ? 'tw.assembly' : 'tw.rendering');
        var scene = /^(voicing scene|filming scene|scene) (\d+) of (\d+)(?: done)?$/.exec(msg);
        var stage = /^twin\.(load|cut|join|encode|verify|store)( [0-9:/ ·]+)?$/.exec(msg);
        if (scene) label = T('tw.progress.' + (scene[1] === 'scene' ? 'done' : scene[1] === 'voicing scene' ? 'voice' : 'film')) + ' · ' + scene[2] + '/' + scene[3];
        if (stage) label = T('tw.progress.' + stage[1]) + (stage[2] || '');
        if (j.status) received = Date.now();
        if (Number(j.createdAt) > 0) started = Number(j.createdAt) * 1000;
        var summary = label + ' · ' + Math.round(pct) + ' %';
        if (summary !== lastStage) {
          changed = Date.now();
          lastStage = note.textContent = summary;
          bar.setAttribute('aria-valuenow', String(pct));
          bar.firstChild.style.width = pct + '%';
        }
        updateTime();
      }
      var clockTimer = setInterval(function () {
        if (!document.body.contains(clock)) clearInterval(clockTimer);
        else updateTime();
      }, 1000);
      S.timers.push(clockTimer);
      tick({});
      if (s.job_id) watch(s.job_id, tick, async function (j) {
        await refreshTwin();
        if (j.status === 'failed') AP.toast(T('tw.render.failed', { e: (S.script && S.script.error) || T('tw.job.failed') }), true);
        else AP.toast(T('tw.render.done', { c: (S.script && S.script.credits_used) || 0 }));
      });
    }
    if (s.status === 'failed' && s.error) card.appendChild(h('div', { cls: 'tw-bad', text: s.error }));
    if (s.status === 'ready' && s.credits_used != null) card.appendChild(h('div', { cls: 'tw-ok', text: T('tw.render.done', { c: s.credits_used }) }));
    el.appendChild(card);
    var outs = Object.keys(s.outputs || {});
    if (outs.length) {
      var oc = h('div', { cls: 'tw-card' }, [h('h2', { text: T(s.scenes.some(function (sc) { return !sc.current; }) ? 'tw.oldExport' : 'tw.outputs') })]);
      var grid = h('div', { cls: 'tw-outs' });
      outs.forEach(function (a) {
        var o = s.outputs[a], url = AP.safeUrl(o.url || '');
        var v = h('video', { controls: true, preload: 'metadata', playsinline: true, src: url });
        if (o.poster_url) v.setAttribute('poster', AP.safeUrl(o.poster_url));
        grid.appendChild(h('div', { cls: 'tw-out' }, [v, h('div', { cls: 'tw-row' }, [h('span', { cls: 'tw-sub', text: a + ' · ' + Math.round(o.duration || 0) + ' s' }),
          h('a', { cls: 'btn ghost sm', href: url, download: 'twin-' + a.replace(':', 'x') + '.mp4', text: T('tw.download') })])]));
      });
      oc.appendChild(grid);
      el.appendChild(oc);
    }
    el.appendChild(h('p', { cls: 'tw-note', text: T('tw.ai') }));
  }

  async function render(el) {
    stopTimers();
    var version = generation, ids = [];
    S.root = el; S.twin = S.script = S.cat = null; S.twins = []; S.scripts = []; S.mode = 'list';
    clear(el);
    el.appendChild(h('p', {role:'status',text:T('tw.loading')}));
    try {
      await load();
      try { if (S.cat.studio_scope) ids = JSON.parse(sessionStorage.getItem(STUDIO_SELECTION + ':' + S.cat.studio_scope)) || []; } catch (e) { /* optional */ }
      S.twin = S.twins.find(function (t) { return t.id === ids[0]; });
      if (!S.twin) { drawList(); return; }
      await loadScripts();
      S.script = S.scripts.find(function (s) { return s.id === ids[1]; });
      if (S.script) { S.mode = 'script'; drawScript(); }
      else { S.mode = 'twin'; drawTwin(); }
    } catch (e) { if (version === generation) readFailed(); }
  }
  AP.registerView({ id: 'twin', label: 'tw.nav', icon: 'twin', order: 20, render: render });
})(window.AdPilot);
