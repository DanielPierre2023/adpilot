"""Centrul de ajutor, română (registru formal). Marcaje: ``{fact}``, ``[[cheie.studio]]``,
``[text](/cale)`` (vezi :mod:`adpilot.kb`). Aceleași chei ca ``en.py``."""

C = {
    "ui": {
        "title": "Centru de ajutor",
        "description": ("Ajutor AdPilot: ghiduri pas cu pas pentru crearea, editarea și publicarea campaniilor, echipe "
                        "și clienți, facturare și TVA, contul și datele dumneavoastră."),
        "kick": "Centru de ajutor",
        "lead": ("Ghiduri scurte, pas cu pas, pentru studio. Numele butoanelor și ale meniurilor sunt scrise exact "
                 "cum apar în studio în limba dumneavoastră."),
        "toc": "Pe această pagină",
        "nav_label": "Secțiunile ajutorului",
        "nav_home": "Acasă", "nav_docs": "Documentație", "nav_pricing": "Prețuri", "nav_studio": "Deschideți studioul",
        "lang_label": "Limbă",
        "steps": "Pași",
        "skip": "Salt la conținut",
        "networks_h": "Rețele pe care puteți publica",
        "partner_note": "după ce rețeaua aprobă AdPilot",
        "perms_h": "Permisiuni pe care le puteți acorda",
        "statuses_h": "Stările postărilor",
        "storage_h": "Ce păstrează AdPilot în browserul dumneavoastră",
        "addons_h": "Pachete de credite și suplimente",
        "addons_note": ("Prețurile cu TVA pentru țara dumneavoastră sunt pe [pagina de prețuri](/#pricing). Un brand "
                        "sau un loc suplimentar necesită un plan plătit."),
        "more_docs": "Detalii tehnice: [documentația](/docs).",
        "top": "Înapoi sus",
    },
    "groups": {
        "start": "Primii pași",
        "create": "Crearea reclamelor",
        "publish": "Publicare",
        "team": "Echipă și clienți",
        "billing": "Planuri și facturare",
        "account": "Cont, confidențialitate și siguranță",
    },
    "articles": {
        "account": {
            "title": "Creați un cont și autentificați-vă",
            "intro": ("Fiecare cont nou primește propriul spațiu de lucru privat, pe planul Free, cu dumneavoastră ca "
                      "proprietar. Colegii intră în spațiul dumneavoastră de lucru pe bază de invitație."),
            "steps": [
                "Deschideți [studioul](/app) și alegeți [[auth.createOne]].",
                ("Introduceți numele, adresa de e-mail și o parolă de cel puțin 8 caractere, bifați căsuța prin care "
                 "acceptați termenii și politica de confidențialitate, apoi apăsați [[auth.signupBtn]]."),
                ("Pe planul Free vi se poate cere să vă confirmați adresa de e-mail cu un cod de {code_digits} cifre "
                 "înainte de prima campanie. Codul este valabil {code_min} de minute."),
                ("Data viitoare, autentificați-vă cu [[auth.loginBtn]]. Dacă ați uitat parola, alegeți "
                 "[[ops.forgot]]: vă trimitem pe e-mail un link valabil {reset_min} de minute."),
                ("Dacă autentificarea în doi pași este activă, introduceți codul din aplicația de autentificare în "
                 "[[ops.mfaCode]]."),
            ],
            "notes": [
                ("Ați fost invitat de un coleg? Deschideți linkul din e-mailul de invitație (valabil {invite_days} "
                 "zile), alegeți-vă numele și parola și apăsați [[ops.join]]. O adresă de e-mail care are deja un "
                 "cont AdPilot nu poate fi invitată într-un alt spațiu de lucru."),
            ],
        },
        "first": {
            "title": "Prima campanie în două clicuri",
            "intro": ("Lipiți adresa site-ului și apăsați un singur buton. AdPilot citește site-ul, salvează brandul "
                      "și scrie și proiectează reclamele."),
            "steps": [
                "Deschideți [[nav.studio]] din meniu.",
                "Lipiți adresa în [[qc.urlLabel]] și apăsați [[qc.go]].",
                ("Un panou de progres arată fiecare etapă: [[run.stage.read]], [[run.stage.save]], "
                 "[[run.stage.plan]] și [[run.stage.write]]. [[run.stop]] anulează cererile care nu s-au terminat."),
                ("AdPilot alege obiectivul pe baza site-ului, până la două dintre rețelele conectate (Meta, dacă nu "
                 "este conectată niciuna), prima limbă a site-ului și până la trei variante pe rețea, fără să "
                 "depășească numărul de imagini AI acoperit de creditele dumneavoastră."),
                ("Fiecare reclamă apare imediat ce este gata. Dacă una eșuează, apăsați [[slot.retry]] pe ea. "
                 "[[card.regen]] înlocuiește o reclamă cu una nouă și folosește cel mult un credit."),
            ],
            "notes": [
                ("Când nu mai aveți credite, AdPilot scrie în continuare textele și face, în locul imaginilor AI, "
                 "grafice gratuite cu brandul dumneavoastră. Textele nu costă niciodată credite."),
                ("Dacă adresa aparține deja unuia dintre brandurile dumneavoastră, acel brand este refolosit. Puteți "
                 "totuși să setați manual obiectivul, rețelele, între 1 și {max_variants} variante și limba înainte "
                 "de generare."),
            ],
        },
        "publishall": {
            "title": "Publicare totală și anulare",
            "intro": "Un singur clic programează fiecare variantă pe conturile rețelei sale, la ore bine distanțate.",
            "steps": [
                "Când reclamele sunt gata, apăsați [[res.publishAll]] deasupra rezultatelor.",
                ("Fiecare variantă merge doar la conturile conectate ale propriei rețele: o variantă Meta pe Pagina "
                 "de Facebook și pe contul de Instagram, o variantă LinkedIn doar pe LinkedIn."),
                ("Prima postare este programată la cel puțin {lead} minute de acum, apoi cel mult o postare la "
                 "{spacing} ore pe cont, doar între {win_start} și {win_end} în fusul orar al brandului (sau al "
                 "browserului), cu rețelele decalate cu {stagger} minute."),
                ("Un mesaj vă spune câte postări au fost programate și când pleacă prima, cu [[pub.undo]] și "
                 "[[pub.viewCalendar]]."),
                ("[[pub.undo]] anulează tot ce nu este încă publicat și vă returnează publicările. Postările deja "
                 "publicate sau aflate în curs de trimitere rămân, iar mesajul vă spune acest lucru."),
            ],
            "notes": [
                ("Variantele sunt omise când nu este conectat niciun cont pentru rețeaua lor, când rețeaua trebuie "
                 "încă să aprobe AdPilot sau când s-a atins limita de publicări a planului; mesajul indică motivul. "
                 "Aveți nevoie de permisiunea [[perm.campaigns.manage]]."),
            ],
        },
        "brandkit": {
            "title": "Kitul de brand",
            "intro": ("Tot ce folosește AdPilot ca să sune și să arate ca dumneavoastră. Modificările se aplică de la "
                      "următoarea campanie."),
            "steps": [
                "Deschideți [[nav.brandkit]] din meniu.",
                "[[kit.identity]]: nume, site, slogan, descriere și public.",
                ("[[kit.voice]]: tonul vocii, [[kit.valueProps]], [[kit.products]], [[kit.banned]] și "
                 "[[kit.notes]]."),
                ("[[kit.look]]: culorile principală, de accent, de fundal și a textului, fonturile pentru titluri și "
                 "text, și logoul ([[kit.uploadLogo]])."),
                "Apăsați [[kit.save]].",
            ],
            "notes": [
                ("Redactorul evită cuvintele din [[kit.banned]], iar editorul vă avertizează când un text folosește "
                 "unul dintre ele."),
            ],
        },
        "editor": {
            "title": "Editarea unei reclame: straturi, dimensiuni, text și fundal",
            "intro": ("Fiecare reclamă vine în patru dimensiuni: Feed 4:5, Pătrat 1:1, Story 9:16 și Peisaj 1,91:1. "
                      "Fiecare dimensiune se salvează separat, cu propriul istoric de versiuni."),
            "steps": [
                "Apăsați [[card.edit]] pe o reclamă.",
                ("[[ed.design]]: mutați și editați straturile de text, buton, logo, formă și imagine. [[ed.safe]] "
                 "arată unde poate acoperi fiecare rețea imaginea, iar [[ed.applyAll]] copiază aranjamentul pe "
                 "toate celelalte dimensiuni."),
                ("[[ed.copy]]: titlu, text principal, descriere, buton și hashtaguri, cu contoarele de caractere ale "
                 "fiecărei rețele. [[ed.saveCopy]] verifică din nou textul față de regulile brandului."),
                ("[[ed.background]]: [[ed.bgUpload]], [[ed.bgOriginal]], o culoare a brandului sau "
                 "[[ed.bgGenerate]] pentru un nou fundal AI fără text ({img_std} credit sau din cota propriei chei)."),
                ("[[ed.history]] listează versiunile salvate, ca să puteți reveni. Apăsați [[ed.save]], apoi "
                 "[[ed.export]] pentru a descărca imaginea."),
            ],
            "notes": [
                ("Direct pe reclamă: [[xpl.action]] editează toate dimensiunile odată, [[ext.copyCaption]] copiază "
                 "textul, iar [[ip.scoreTitle]] notează reclama de la 0 la 100, cu [[ip.fixes]]. O reclamă mai veche, "
                 "la care textul face parte din imagine, poate fi transformată în straturi cu [[ed.rebuild]]."),
            ],
        },
        "product": {
            "title": "Studio foto de produs",
            "intro": ("O singură fotografie de produs devine packshot-uri și scene lifestyle pentru "
                      "reclamele dumneavoastră, cu produsul real păstrat."),
            "steps": [
                "Deschideți [[px.nav]] și, opțional, alegeți brandul.",
                "[[px.photo]]: apăsați [[px.pick]] și încărcați o fotografie clară a produsului.",
                ("[[px.scenes]]: alegeți până la {px_scenes} scene predefinite sau descrieți o scenă în "
                 "[[px.custom]]."),
                ("[[px.mode]]: [[px.modeComposite]] păstrează pixelii reali ai produsului pe o scenă "
                 "generată; [[px.modeEdit]] lasă un model de imagine să picteze scena în jurul produsului, "
                 "iar un rezultat care schimbă produsul este înlocuit cu o scenă generată."),
                ("Apăsați [[px.make]]. Imaginile apar la [[px.results]] și în fișierele media; "
                 "[[px.download]] salvează o imagine."),
            ],
            "notes": [
                ("Fiecare imagine AI realizată de o rulare se taxează ca o imagine AI la calitatea aleasă; o "
                 "scenă eșuată nu costă nimic. În [[px.modeEdit]], o editare respinsă pentru că a schimbat "
                 "produsul se taxează ca o imagine plus scena generată care o înlocuiește (două imagini "
                 "pentru acea scenă). Ce nu folosește o rulare vă este returnat. Cu propria cheie OpenAI sau Gemini pe un plan "
                 "plătit, rularea folosește doar cheia dumneavoastră și alocarea pentru chei proprii."),
                ("Imaginile cu o scenă generată poartă în fișier marcajul AI care poate fi citit automat "
                 "(tipul de sursă digitală IPTC compositeSynthetic)."),
            ],
        },
        "remix": {
            "title": "Remix de reclame",
            "intro": ("O reclamă nouă dintr-una pe care o aveți deja: restilizați una dintre imaginile dumneavoastră, "
                      "clonați formatul unui videoclip de referință cu propriul produs sau dați clipului propriu un "
                      "aspect nou. Remixurile rulează întotdeauna pe creditele AdPilot, niciodată pe cheile proprii."),
            "steps": [
                "Deschideți [[rx.nav]] și alegeți [[rx.tab.static]], [[rx.tab.clone]] sau [[rx.tab.restyle]].",
                ("[[rx.tab.static]]: încărcați una dintre imaginile dumneavoastră, descrieți ce trebuie să se schimbe "
                 "și, opțional, adăugați până la {remix_refs} imagini de produs pe care motorul trebuie să le păstreze "
                 "fidel. {remix_credits} credite per imagine."),
                ("[[rx.tab.clone]]: încărcați un videoclip de referință (MP4, până la {video_upload_mb} MB), descrieți "
                 "noua reclamă sau scrieți scriptul, alegeți durata (până la {clone_max_s} secunde) și bifați "
                 "confirmarea drepturilor. {clone_credits} credite per bloc început de {block_s} secunde, "
                 "{clone_hd_credits} în HD."),
                ("[[rx.tab.restyle]]: încărcați propriul clip (se folosesc până la {restyle_max_s} secunde), descrieți "
                 "noul aspect și bifați confirmarea drepturilor. {restyle_credits} credite, {restyle_hd_credits} în HD; "
                 "sunetul original rămâne dacă nu dezactivați [[rx.keepAudio]]."),
                ("Apăsați butonul. Descrierea și scriptul trec mai întâi prin scutul de conformitate cu regulile "
                 "brandului: un text blocat este refuzat înainte ca vreun credit să se mute, cu motivele listate. "
                 "Rezultatul apare la [[rx.recent]] și în galerie sau la videoclipuri; un remix eșuat este rambursat."),
            ],
            "notes": [
                ("Clonați doar reclame pe care le dețineți sau pentru care aveți licență; confirmarea este stocată "
                 "împreună cu remixul. O clonă este material AI nou și poartă marcajul AI citibil de mașină în fișier "
                 "(trainedAlgorithmicMedia); un clip restilizat sau o imagine remixată este marcată ca editare a "
                 "propriului material (compositeSynthetic). Când publicați o clonă, menționați că este generată cu AI."),
                "Remixul de imagine este inclus de la planul Creator, clonarea și restilizarea de la planul Business.",
            ],
        },
        "cartoon": {
            "title": "Stil desen animat și mascote",
            "intro": ("Oricare dintre imaginile dumneavoastră redesenată ca desen animat — {cartoon_styles} stiluri, cu "
                      "produsul și textul păstrate — și o mascotă originală pe care brandul dumneavoastră o păstrează "
                      "și o poate pune în orice imagine. Ambele rulează pe credite AdPilot, niciodată pe cheile "
                      "dumneavoastră."),
            "steps": [
                "Deschideți [[ct.nav]] și alegeți [[ct.tab.still]] sau [[ct.tab.mascots]].",
                ("[[ct.tab.still]]: încărcați una dintre imaginile dumneavoastră, alegeți un stil, adăugați opțional "
                 "o notă scurtă și un format și alegeți o mascotă la [[ct.mascot]] dacă brandul are una. "
                 "{cartoon_credits} credite per imagine; rezultatul apare la [[ct.recent]] și în galerie."),
                ("[[ct.tab.mascots]]: dați mascotei un nume, descrieți-o (sau încărcați un desen pe care îl aveți "
                 "deja) și apăsați butonul. Motorul desenează o imagine de bază și încă {mascot_poses} ipostaze ale "
                 "aceluiași personaj — {mascot_credits} credite, o singură dată per mascotă. Apăsați pe o imagine "
                 "din planșă ca să devină cea pe care o copiază fiecare imagine ([[ct.m.useRef]])."),
                ("Nota dumneavoastră și descrierea mascotei trec mai întâi prin scutul de conformitate cu regulile "
                 "brandului: un text blocat este refuzat înainte să se mute vreun credit, cu motivele listate. O "
                 "imagine sau o mascotă eșuată este rambursată."),
            ],
            "notes": [
                ("Planul Free include {cartoon_trial} imagini desen animat de probă; ca și celelalte imagini ale "
                 "lui, poartă un filigran. Mascotele sunt incluse de la planul Creator, cu un număr pe brand stabilit "
                 "de plan."),
                ("Două motoare ale casei desenează imaginile, în ordine de rezervă; o planșă de mascotă este "
                 "grafică sintetică nouă și poartă marcajul AI citibil de mașină în fiecare fișier "
                 "(trainedAlgorithmicMedia), iar o imagine desen animat este marcată ca editare a imaginii "
                 "dumneavoastră (compositeSynthetic)."),
            ],
        },
        "video": {
            "title": "Spoturi video",
            "intro": ("Videoclipuri de {min_s} până la {max_s} secunde, cu voce, muzică, subtitrări și cadru final, "
                      "editate pe o cronologie. Video este inclus în planurile plătite, nu și în Free."),
            "steps": [
                "Deschideți [[vx.nav]] și apăsați [[vx.new]].",
                ("Alegeți brandul, platforma, durata, formatul și calitatea și, opțional, vocea, muzica și o scurtă "
                 "descriere, apoi apăsați [[vx.direct]] pentru a verifica mai întâi storyboard-ul sau "
                 "[[vx.create]] pentru a randa direct."),
                ("În [[vx.sb.title]] nimic nu este încă randat sau facturat: modificați textul de pe ecran, vocea "
                 "și prompturile cadrelor fiecărei scene, reordonați sau ștergeți scene, apoi apăsați [[vx.render]]. "
                 "Subsolul arată cât va costa prima randare."),
                ("Credite pentru fiecare interval început de {block_s} secunde: grafică animată {w_motion} (imagini "
                 "și text ale brandului, fără filmare AI), schiță {w_draft}, standard {w_standard}, premium "
                 "{w_premium}, 4K {w_4k}."),
                ("În [[vx.timeline]] din editor, trageți scenele pentru a le reordona și modificați textul, replica "
                 "vocii, descrierea cadrului și durata fiecărei scene; adăugați [[vx.captions]] și setați "
                 "[[vx.endCard]]."),
                ("[[vx.capStyle]] de sub [[vx.captions]] alege cum sunt desenate: [[vx.cs.box]] (fraze întregi pe o "
                 "casetă închisă), [[vx.cs.highlight]] (cuvântul rostit se aprinde în culoarea de accent), "
                 "[[vx.cs.oneword]] (un singur cuvânt mare pe rând), [[vx.cs.slam]] (două cuvinte uriașe cu majuscule, "
                 "centrate) și [[vx.cs.topline]] (o linie discretă în partea de sus, cu cuvântul-cheie în culoarea de "
                 "accent). Cu o voce AdPilot, cuvintele urmează vorbirea; altfel, sincronizarea este estimată din text."),
                ("[[vx.saveRender]] reface doar cadrele modificate și taxează doar pentru acestea. Modificările de "
                 "text sau de ordine sunt gratuite."),
                ("[[vx.animate]] pe o reclamă transformă imaginea ei într-un clip de {animate_card_s} "
                 "secunde, fără cadru final și fără sunet, taxat ca un interval video de {block_s} "
                 "secunde, la calitate standard ({w_standard} credite) când este disponibilă. Clipul se "
                 "deschide în [[vx.nav]]."),
                ("[[vx.pr]]: o persoană din fotografia dumneavoastră rostește scenariul (până la "
                 "{pr_chars} de caractere) cu o voce AdPilot. Spoturile cu prezentator rulează întotdeauna "
                 "pe credite AdPilot, niciodată pe cheile proprii: calitate standard, {w_standard} credite "
                 "pentru fiecare interval început de {block_s} secunde de vorbire."),
                ("[[vx.cast.tab]]: în loc de fotografie, descrieți un prezentator și AdPilot distribuie o "
                 "persoană sintetică pentru brand (patru portrete, {cast_credits} credite, o singură dată); "
                 "brandul păstrează atâția prezentatori cât permite planul și îi filmează din nou și din nou. "
                 "Nivelul premium ({w_premium} credite pentru fiecare interval început de {block_s} secunde) "
                 "este inclus începând cu planul Business."),
            ],
            "notes": [
                ("Înainte de pasul final, fiecare subtitrare este verificată: rămâne în zona sigură a platformei (unde "
                 "stau butoanele și descrierea aplicației pe un reel), păstrează o mărime și un contrast lizibile, nu "
                 "acoperă niciodată logoul, titlul sau filigranul și nu trece niciodată peste cadrul final. O subtitrare "
                 "care nu ar trece este mutată în următorul loc liber sau mărită, niciodată eliminată; previzualizarea "
                 "arată câte au fost mutate."),
                ("Un cadru pe care niciun motor video nu l-a putut realiza este înlocuit cu o culoare a brandului și "
                 "nu se taxează; dacă întreaga randare eșuează, creditele vă sunt returnate."),
                ("Fiecare videoclip generat poartă în fișierul MP4 marcajul AI care poate fi citit "
                 "automat. Un spot cu prezentator arată o persoană realistă care rostește cuvinte pe care "
                 "nu le-a spus niciodată, deci este un deepfake: la publicare trebuie să declarați că este "
                 "generat de AI (articolul 50 alineatul (4) din Regulamentul UE privind inteligența "
                 "artificială), de exemplu cu [[kit.aiLabel]] din [[nav.brandkit]]. Formularul pentru "
                 "prezentator arată dacă eticheta este activată pentru brand."),
            ],
        },
        "intel": {
            "title": "Scor, memoria brandului, radar, piețe și conformitate",
            "intro": "Instrumente care vă verifică reclamele și învață ce funcționează pentru fiecare brand.",
            "steps": [
                ("[[ip.scoreTitle]]: un scor de la 0 la 100, cu detalii și [[ip.fixes]]. Aprobarea sau respingerea "
                 "unei reclame alimentează memoria brandului."),
                ("[[ip.nav.memory]]: voce, ton, afirmații aprobate, mențiuni obligatorii, cuvinte interzise, "
                 "concurenți, produse și piețe. Fiecare generare pentru brand o citește; [[ip.m.versions]] vă permite "
                 "să restaurați o versiune anterioară, iar [[ip.m.preview]] arată ce citește redactorul."),
                ("[[ip.nav.radar]]: [[ip.r.scan]] citește Meta Ad Library (când platforma a conectat-o) și site-urile "
                 "concurenților, le grupează mesajele și arată unghiurile libere. [[ip.r.beat]] salvează un brief de "
                 "răspuns din care puteți genera."),
                ("[[ip.nav.markets]]: campanii localizate pentru {markets} de piețe europene în {languages} de limbi, "
                 "cu sărbătorile locale. Prețurile rămân în moneda lor; nimic nu se convertește."),
                ("[[ip.nav.compliance]]: verifică afirmațiile pe fiecare piață și arată etichetele de conținut AI ale "
                 "fiecărei rețele. [[intel.view]] citește de pe site produsele, prețurile, ofertele și recenziile "
                 "reale ([[intel.read]])."),
            ],
            "notes": [],
        },
        "plan": {
            "title": "Planificați o campanie: obiectiv, buget, perioadă și piețe",
            "intro": ("[[cp.nav]] transformă un obiectiv într-un plan datat de creative. Dați un obiectiv, un buget, o "
                      "perioadă, rețelele și piețele; AdPilot așază sloturile în trei faze (lansare, construire, impuls), "
                      "pune un creativ două zile înaintea fiecărei sărbători locale și împarte bugetul pe sloturi."),
            "steps": [
                ("Deschideți [[cp.nav]], apăsați [[cp.new]], alegeți brandul și completați [[cp.objective]], "
                 "[[cp.budget]], perioada, [[cp.cadence]], rețelele și până la opt piețe. Apăsați [[cp.make]]."),
                ("Verificați sloturile: fiecare are o zi, o rețea, un format, o temă și un cârlig. Le puteți schimba "
                 "direct în listă; mutarea unei date păstrează planul ordonat. [[cp.skip]] scoate un slot fără a-l șterge."),
                ("Când se apropie ziua unui slot, apăsați [[cp.generate]]: slotul devine un brief și creativele sunt "
                 "generate pentru acea rețea și piață, în limba brandului. [[cp.openCreate]] le arată în Creează pentru "
                 "editare, programare sau publicare."),
                ("Fiecare slot planificat apare și în [[pub.calendar]] ca o etichetă punctată. Trageți-o pe altă zi "
                 "pentru a o muta; apăsați pe ea pentru a deschide planul la acel slot."),
            ],
            "notes": [
                ("Planificarea folosește o singură generare de text; creativele se taxează când le generați, slot cu slot, "
                 "astfel încât un plan nu consumă niciodată alocarea în avans. Bugetele apar în moneda brandului și sunt o "
                 "împărțire a cheltuielilor dumneavoastră media; AdPilot nu le cheltuiește."),
            ],
        },
        "connect": {
            "title": "Conectarea conturilor sociale",
            "intro": ("Vă autentificați pe site-ul fiecărei rețele; AdPilot nu vă vede niciodată parola și păstrează "
                      "criptat tokenurile de acces. Nu trebuie să creați nicio aplicație de dezvoltator: o oferă "
                      "platforma."),
            "steps": [
                ("Facebook și Instagram: deschideți [[nav.settings]], apoi [[pub.connections]], și apăsați "
                 "[[pub.connect]]. Pagina și contul profesional de Instagram asociat se conectează împreună."),
                ("Atribuiți fiecare cont brandurilor care îl folosesc (un cont fără branduri servește toate "
                 "brandurile), alegeți [[pub.makeDefault]] și folosiți [[pub.checkConn]] pentru a testa conexiunea."),
                ("Alte rețele: deschideți [[net.title]] în [[nav.settings]], apăsați [[net.connect]] lângă rețea, "
                 "autentificați-vă acolo, apoi alegeți pagina, panoul, canalul sau locația în care se publică."),
                "[[pub.disconnect]] sau [[net.disconnect]] elimină o conexiune.",
            ],
            "notes": [
                ("{gated_networks} trebuie mai întâi să aprobe AdPilot. Până atunci, panoul arată că este necesară "
                 "aprobarea în locul butonului [[net.connect]], iar postările către ele sunt refuzate înainte de a "
                 "consuma o publicare. [[net.unavailable]] înseamnă că platforma nu a activat încă rețeaua. Doar "
                 "proprietarul contului poate conecta rețele."),
            ],
        },
        "sheet": {
            "title": "Fereastra de publicare: destinații, texte și ore",
            "intro": "Pentru control complet asupra unei reclame sau a unui set: unde merge, cu ce text și când.",
            "steps": [
                "Apăsați [[card.publish]] pe o reclamă sau [[res.publishMore]] deasupra rezultatelor.",
                ("[[pub.destinations]]: bifați conturile conectate. Un cont care trebuie reconectat sau care așteaptă "
                 "aprobarea partenerului arată motivul în locul căsuței."),
                ("Ajustați [[pub.caption]] pentru fiecare rețea (lungimea și hashtagurile sunt verificate) și alegeți "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] sau [[pub.fmt.story]], "
                 "după cum permite rețeaua."),
                ("Alegeți [[pub.now]] sau [[pub.schedule]] cu o dată, o oră și [[pub.timezone]]. "
                 "[[pub.allVariants]] trimite toate variantele setului."),
                ("[[pub.check]] arată o previzualizare pentru fiecare rețea, problemele fișierelor media și orele "
                 "planificate. Apoi apăsați [[pub.publish]]."),
            ],
            "notes": [
                ("Fiecare destinație este o postare și folosește o publicare. Postările Facebook planificate între "
                 "{fb_min} minute și {fb_max_days} de zile înainte sunt de regulă predate programatorului propriu al "
                 "Facebook ([[pub.status.scheduled_remote]]); pe celelalte le trimite programatorul AdPilot."),
            ],
        },
        "calendar": {
            "title": "Calendarul de conținut",
            "intro": "Tot ce este planificat și publicat, pe lună sau pe săptămână.",
            "steps": [
                ("Deschideți [[pub.calendar]]. Comutați între [[pub.month]] și [[pub.week]] și filtrați după stare "
                 "sau după [[pub.thisBrand]] / [[pub.allBrandsFilter]]."),
                ("Trageți o postare în altă zi pentru a o reprograma. Dacă noua zi este într-o altă perioadă de "
                 "facturare, publicarea ei se mută odată cu ea, iar mutarea este refuzată dacă acea perioadă este "
                 "plină."),
                ("Faceți clic pe o postare pentru a vedea starea și încercările, deschideți-o cu [[pub.viewPost]] "
                 "sau folosiți [[pub.retry]], [[pub.reschedule]] și [[pub.delete]]."),
            ],
            "notes": [
                ("O trimitere care eșuează dintr-un motiv temporar este reîncercată automat, până la {retries} "
                 "încercări, cu pauze tot mai lungi. O postare programată pe Facebook este eliminată doar după ce "
                 "Facebook confirmă."),
            ],
        },
        "holds": {
            "title": "Cum se numără publicările",
            "intro": ("O publicare este o postare către o destinație. Planul dumneavoastră include un număr de "
                      "publicări pe perioadă."),
            "steps": [
                ("O publicare se rezervă când programați o postare, în perioada de facturare în care postarea apare. "
                 "Postările planificate pentru luna viitoare nu folosesc publicările din luna aceasta."),
                ("Anularea, revocarea sau ștergerea unei postări înainte de a apărea îi returnează publicarea, la fel "
                 "și o încercare eșuată."),
                ("Postările care așteaptă aprobarea unui client își păstrează și ele publicarea până când sunt "
                 "aprobate sau anulate."),
                ("[[bill.nav]] arată câte publicări sunt folosite și câte sunt deja programate în această perioadă și "
                 "în cele următoare."),
            ],
            "notes": [
                ("Planul Free include {free_publishes} publicări pe lună. Publicările planului se reînnoiesc în "
                 "fiecare perioadă; un pachet cumpărat de 100 de publicări se reportează."),
            ],
        },
        "ads": {
            "title": "Reclame plătite pe Meta",
            "intro": ("Campaniile plătite pot fi lansate astăzi pe {paid_networks}. Fiecare campanie este creată în "
                      "pauză și nu se cheltuiește nimic până nu o activați."),
            "steps": [
                ("Deschideți [[nav.settings]], apoi [[ag.adAccounts]]: conectați contul de publicitate Meta și "
                 "alegeți contul de publicitate, Pagina și pixelul."),
                ("Setați limitele de cheltuieli în moneda contului de publicitate: pe lansare pe zi, pentru toate "
                 "campaniile pe zi și pe lună. O lansare este refuzată până când limitele sunt setate."),
                ("În [[ag.ads]], apăsați [[ag.launch]], completați brandul, obiectivul, bugetul zilnic, țările, "
                 "pagina de destinație și textul și verificați previzualizarea."),
                ("Confirmați cu fraza afișată, tastată, și cu parola ([[ag.confirmLaunch]]). [[ag.activate]] vă cere "
                 "din nou parola și verifică limitele."),
            ],
            "notes": [
                ("[[ag.mode]]: [[ag.modeOff]], [[ag.modeAsk]] sau [[ag.modeAuto]] pe {auto_plans} (proprietarul "
                 "confirmă cu parola). Când se atinge limita lunară, campaniile active sunt puse în pauză. Meta "
                 "facturează cheltuielile publicitare în propriul dumneavoastră cont de publicitate. Aveți nevoie de "
                 "permisiunea [[perm.ads.spend]]."),
            ],
        },
        "team": {
            "title": "Membrii echipei și permisiuni",
            "intro": ("Un spațiu de lucru are un proprietar și, pe planurile cu mai multe locuri, membri și "
                      "observatori. Locurile pentru fiecare plan sunt în tabelul planurilor din [[bill.nav]]."),
            "steps": [
                ("Invitați prin e-mail: deschideți [[nav.settings]], apoi [[ops.invites]], completați "
                 "[[ops.inviteEmail]] și apăsați [[ops.sendInvite]]. Linkul este valabil {invite_days} zile; "
                 "invitațiile în așteptare se numără ca locuri și pot fi retrase cu [[ops.revoke]]."),
                ("Sau adăugați pe cineva direct în [[set.team]] cu [[team.invite]] și o primă parolă, pe care "
                 "persoana o schimbă după autentificare."),
                ("Bifați permisiunile pe care le primește fiecare membru. [[role.owner]]: totul. [[role.member]]: "
                 "lucrează în studio cu permisiunile bifate. [[role.viewer]]: poate vedea, nu poate modifica."),
            ],
            "notes": [
                ("Puteți acorda doar permisiuni pe care le aveți dumneavoastră, nimeni nu și le poate schimba pe ale "
                 "sale, iar doar proprietarul acordă [[perm.members.manage]]. Fiecare modificare este înregistrată în "
                 "jurnalul de audit al spațiului de lucru."),
            ],
        },
        "clients": {
            "title": "Clienți, aprobări și linkuri de revizuire",
            "intro": ("Pe {agency_plans}: un spațiu pentru fiecare client (în limita brandurilor dumneavoastră), cu "
                      "aprobarea clientului înainte de publicarea oricărui conținut."),
            "steps": [
                ("Deschideți [[ag.clients]], apăsați [[ag.newClient]], atașați brandurile clientului și, dacă doriți, "
                 "bifați [[ag.needsApproval]]."),
                ("Postările pentru brandurile acelui client sunt apoi create în așteptare "
                 "([[pub.status.awaiting_approval]]) și nu sunt trimise niciodată înainte de aprobare."),
                ("În [[ag.approvals]], apăsați [[ag.reviewLink]]: linkul semnat este valabil între {link_min} oră și "
                 "{link_max} de zile și poate fi revocat."),
                ("Clientul deschide linkul fără cont, fixează comentarii pe un punct din imagine sau pe un moment din "
                 "video și alege [[ag.approve]] sau [[ag.requestChanges]]. Aprobarea eliberează postările conform "
                 "programării."),
            ],
            "notes": [
                ("Pagina de revizuire este disponibilă în cinci limbi și afișează identitatea dumneavoastră "
                 "white-label. [[ag.usageCsv]] exportă creditele, publicările și cheltuielile publicitare pe client și "
                 "pe lună. Gestionarea clienților necesită permisiunea [[perm.clients.manage]]."),
            ],
        },
        "whitelabel": {
            "title": "White-label și domenii de revizuire",
            "intro": "Pe {agency_plans}: propriul nume, propriile culori și propriul domeniu pe pagina de revizuire.",
            "steps": [
                ("Deschideți [[nav.settings]], apoi [[ag.whitelabel]]: setați [[ag.wlName]], culorile, logoul, "
                 "[[ag.support]] și, dacă doriți, [[ag.hidePowered]]."),
                ("[[ag.domain]]: introduceți un nume de gazdă și adăugați înregistrările DNS afișate în panou. "
                 "Număr de domenii: {domains}."),
                "Linkurile de revizuire se deschid pe domeniul dumneavoastră după ce acesta este verificat.",
            ],
            "notes": [],
        },
        "api": {
            "title": "Chei API și MCP",
            "intro": ("Pe {api_plans}: un API REST și un server MCP pentru asistenți AI, cu chei limitate la ce are "
                      "voie să facă fiecare integrare."),
            "steps": [
                ("Deschideți [[nav.settings]], apoi [[ag.apiKeys]]. Dați cheii un nume, alegeți domeniile de acces "
                 "({scopes}) și creați-o."),
                "Copiați cheia imediat: este afișată o singură dată.",
                ("Trimiteți-o doar în antetul Authorization: Bearer, niciodată într-un URL. Fiecare cheie poate face "
                 "{api_rate} de cereri pe minut; un spațiu de lucru poate avea cel mult {max_keys} de chei."),
            ],
            "notes": [
                ("O cheie acționează ca persoana care a creat-o, niciodată dincolo de permisiunile și accesul la "
                 "clienți pe care aceasta le are în prezent, și nu mai funcționează când persoana părăsește spațiul de "
                 "lucru. Crearea cheilor necesită permisiunea [[perm.keys.manage]]. Endpointuri și instrumente: "
                 "[documentație](/docs#api)."),
            ],
        },
        "billing": {
            "title": "Planuri, credite și secțiunea de facturare",
            "intro": ("Creditele plătesc imaginile AI și video; textele sunt gratuite. O publicare este o postare "
                      "către o destinație."),
            "steps": [
                ("Deschideți [[bill.nav]]: [[bill.current]], cu starea și data următoare, și [[bill.usage]] pentru "
                 "credite, publicări, generări cu cheie proprie, branduri și locuri."),
                ("[[bill.plans]] cu facturare [[bill.monthly]] sau [[bill.annual]] (până la {save_pct}% mai puțin pe "
                 "an) și [[bill.addons]] pentru pachete de credite, publicări, branduri și locuri suplimentare."),
                ("Plata se face prin Stripe. Planul sau creditele se modifică după ce Stripe a confirmat plata, de "
                 "obicei în câteva secunde."),
                ("[[bill.invoices]] listează facturile. [[bill.manage]] deschide portalul de clienți Stripe pentru "
                 "metoda de plată, facturi, codul fiscal și schimbarea planului."),
            ],
            "notes": [
                ("Creditele și publicările planului se reînnoiesc în fiecare perioadă, iar cele nefolosite expiră. "
                 "Planurile anuale se plătesc o dată pe an, iar cota se reînnoiește lunar. Creditele cumpărate se "
                 "reportează. Pe planul Free, cele {free_credits} credite se acordă o singură dată, iar cele "
                 "{free_publishes} publicări se reînnoiesc lunar."),
                ("Când creditele se termină, textele și graficele cu brandul funcționează în continuare; imaginile AI "
                 "și video așteaptă perioada următoare sau un pachet de credite. Schimbarea planului necesită "
                 "permisiunea [[perm.billing.plan]], iar cumpărarea de credite [[perm.tokens.add]]."),
                ("[[nav.settings]] arată consumul perioadei curente: [[usage.credits]], [[usage.own]], "
                 "[[usage.saved]] (cât ar fi costat aceste generări în credite) și [[usage.publishes]]. "
                 "Cheile proprii sunt acceptate doar pentru OpenAI sau Gemini (imagini), ElevenLabs (voce) "
                 "și fal.ai (video)."),
            ],
            "trial": ("{trial_plans} încep cu o perioadă de probă de {trial_days} zile, o singură dată pentru fiecare "
                      "spațiu de lucru și doar dacă acesta nu a avut niciodată un abonament. Este necesar un card; "
                      "dacă la sfârșitul perioadei de probă nu există niciunul, perioada de probă este anulată."),
        },
        "vat": {
            "title": "Prețuri și TVA",
            "intro": ("Prețurile planurilor sunt stabilite fără TVA; se adaugă TVA-ul țării dumneavoastră. "
                      "Consumatorii văd întotdeauna totalul cu TVA înainte de plată."),
            "steps": [
                ("[Pagina de prețuri](/#pricing) arată prețurile cu TVA-ul țării pe care o alegeți (cota din Cipru, "
                 "{cy_rate}%, când țara nu poate fi detectată)."),
                ("Cumpărați pentru o firmă? Bifați „{biz_toggle}”. Cu un cod de TVA valabil dintr-o altă țară a UE "
                 "se aplică taxarea inversă; firmele din Cipru plătesc TVA de {cy_rate}%."),
                ("La plată, Stripe calculează suma finală din adresa de facturare și codul de TVA, iar factura "
                 "arată TVA-ul."),
            ],
            "notes": [
                ("Și lista planurilor din secțiunea [[bill.nav]] a studioului arată prețurile cu TVA-ul țării "
                 "detectate; bifați aceeași casetă „{biz_toggle}” pentru a vedea prețurile fără TVA."),
            ],
        },
        "overage": {
            "title": "Depășiri",
            "intro_off": ("Depășirile nu sunt oferite în prezent. Când cota este epuizată, imaginile AI, video și "
                          "publicarea se opresc până la perioada următoare sau până cumpărați un pachet, așa că nu "
                          "plătiți niciodată mai mult decât planul și pachetele cumpărate."),
            "intro_on": ("Depășirile vă permit să generați și să publicați în continuare peste cotă, cu plată pe "
                         "fiecare unitate suplimentară, până la o limită lunară stabilită de dumneavoastră. Sunt "
                         "dezactivate până le activați."),
            "steps_on": [
                ("În [[bill.nav]], proprietarul sau un membru cu [[perm.billing.plan]] activează [[bill.ov.toggle]] "
                 "și setează [[bill.ov.cap]] între {cap_min} și {cap_max}."),
                ("Peste cotă, unitățile suplimentare se plătesc la bucată, la prețurile afișate în secțiunea de "
                 "facturare, fără TVA."),
                "La atingerea limitei, cererile se opresc cu un mesaj că limita lunară de depășire a fost atinsă.",
            ],
            "steps_off": [],
            "notes": [
                ("Dacă depășirile vor fi oferite mai târziu, rămân dezactivate pentru fiecare spațiu de lucru până "
                 "când proprietarul le activează, întotdeauna cu o limită lunară între {cap_min} și {cap_max}. Nu sunt "
                 "niciodată disponibile pe planul Free."),
            ],
        },
        "cancel": {
            "title": "Anulare sau retragere",
            "intro": ("Puteți încheia un abonament oricând, iar în calitate de consumator vă puteți retrage în termen "
                      "de 14 zile."),
            "steps": [
                ("Anulare: în [[bill.nav]], alegeți [[bill.cancelSub]]. Planul rămâne activ până la sfârșitul "
                 "perioadei plătite și apoi nu se mai reînnoiește. Puteți anula și din [[bill.manage]]."),
                ("Retragere (consumatori, în termen de 14 zile de la cumpărare): folosiți [[bill.withdraw]] din "
                 "[[bill.nav]] sau butonul „{withdraw_label}” din partea de jos a fiecărei pagini "
                 "([pagina de retragere](/withdraw))."),
                ("Dacă ați cerut să începem imediat, plătiți partea din perioadă pe care ați folosit-o și creditele "
                 "consumate; restul vi se rambursează pe metoda de plată. După retragerea dintr-un abonament, spațiul "
                 "de lucru trece pe planul Free."),
            ],
            "notes": [],
        },
        "security": {
            "title": "Parola și autentificarea în doi pași",
            "intro": "Protejați-vă contul cu o aplicație de autentificare, ca al doilea pas.",
            "steps": [
                "Deschideți [[nav.settings]], apoi [[ops.security]].",
                ("[[ops.changePw]] necesită parola actuală. [[ops.signOutAll]] încheie toate sesiunile, inclusiv pe "
                 "aceasta."),
                ("[[ops.mfaSetup]]: adăugați cheia în aplicația de autentificare, introduceți codul de {mfa_digits} "
                 "cifre și păstrați cele {recovery} coduri de recuperare într-un loc sigur; fiecare funcționează o "
                 "singură dată."),
                "De atunci, autentificarea cere codul după parolă.",
            ],
            "notes": [
                ("O sesiune durează {session_days} zile. Parolele sunt păstrate doar ca hash-uri PBKDF2-SHA256 cu "
                 "{pbkdf2} de iterații. Autentificarea în doi pași este obligatorie pentru administratorii "
                 "platformei."),
            ],
        },
        "data": {
            "title": "Exportul sau ștergerea datelor",
            "intro": "Vă puteți lua datele cu dumneavoastră sau puteți șterge singur spațiul de lucru.",
            "steps": [
                "Deschideți [[nav.settings]], apoi [[ops.data]] (doar proprietarul).",
                "[[ops.export]] descarcă un fișier ZIP cu brandurile, campaniile, postările și fișierele media.",
                ("[[ops.delete]] vă cere parola, cuvântul DELETE și, dacă este activ, codul de autentificare în doi "
                 "pași. Șterge membrii, brandurile, fișierele media și conexiunile și anulează abonamentul. Acțiunea "
                 "nu poate fi anulată."),
            ],
            "notes": [
                ("Datele spațiului de lucru sunt stocate de {host_provider} în UE ({host_location}, {host_region}). "
                 "Pentru a crea texte, imagini și video, instrucțiunile și materialele brandului sunt trimise "
                 "furnizorilor de AI, unii dintre ei în afara UE. Detalii și drepturile dumneavoastră: "
                 "[politica de confidențialitate](/privacy)."),
            ],
        },
        "ai": {
            "title": "Conținut generat de AI: ce trebuie verificat",
            "intro": ("Textele, imaginile și video din AdPilot sunt create de modele AI. Verificați-le înainte de "
                      "publicare: AI poate greși fapte, prețuri sau detalii."),
            "steps": [
                "Citiți fiecare afirmație, preț și dată și comparați-le cu oferta dumneavoastră.",
                ("Materialele cu o imagine generată de AI poartă în fișier un marcaj care poate fi citit automat "
                 "(tipul de sursă digitală IPTC, în metadatele XMP)."),
                ("Videoclipurile generate (cu filmări AI, o imagine generată sau o voce sintetică) poartă același "
                 "marcaj în fișierul MP4. Textele generate nu au un fișier propriu, așa că răspunsurile API și MCP și "
                 "exporturile includ o înregistrare de proveniență care poate fi citită automat (ai_generated, "
                 "digitalSourceType)."),
                ("O etichetă vizibilă este opțională: activați [[kit.aiLabel]] în [[nav.brandkit]], iar AdPilot o "
                 "adaugă la fiecare text pe care îl publică pentru acel brand. Este dezactivată implicit, iar textele "
                 "nu se schimbă cât timp este dezactivată."),
                ("La publicare, AdPilot setează eticheta proprie a rețelei pentru conținut AI acolo unde API-ul ei "
                 "oferă una: {ai_label_networks}."),
                ("Conform articolului 50 alineatul (4) din Regulamentul UE privind inteligența artificială, "
                 "conținutul care arată persoane, locuri sau evenimente realiste ce ar putea fi luate drept reale "
                 "trebuie declarat ca fiind generat sau manipulat de AI. Această obligație vă revine ca editor."),
                ("Imaginile din studioul de produs cu o scenă generată, clipurile animate și spoturile cu "
                 "prezentator poartă același marcaj. Înregistrările lor din API spun și ce a fost generat, "
                 "iar înregistrarea unui spot cu prezentator îl marchează ca deepfake."),
            ],
            "notes": [
                "Imaginile create pe planul Free au un filigran.",
            ],
        },
        "cookies": {
            "title": "Cookie-uri și stocare locală",
            "intro": ("AdPilot folosește doar ce îi trebuie pentru a funcționa: fără cookie-uri de urmărire, analiză "
                      "sau publicitate, deci nu există nimic la care să vă dați consimțământul."),
            "steps": [
                "Cookie-ul de autentificare vă păstrează conectat timp de cel mult {session_days} zile.",
                ("Un cookie scurt ({consent_min} de minute) păstrează acceptarea termenilor pe parcursul "
                 "înregistrării."),
                ("Stocarea locală reține limba, ultimul brand, dacă ați terminat prezentarea și dacă ați închis "
                 "notificarea despre cookie-uri. Pe pagina de revizuire pentru clienți, fila browserului păstrează și "
                 "numele recenzentului și linkul până la închiderea ei."),
            ],
            "notes": [
                "Lista completă, cu duratele de păstrare, este pe [pagina despre cookie-uri](/cookies).",
            ],
        },
        "problems": {
            "title": "Raportarea unei probleme sau a unui conținut ilegal",
            "intro": "Două canale diferite: unul pentru defecțiunile studioului, unul pentru conținutul ilegal.",
            "steps": [
                ("Ceva nu funcționează? Apăsați [[bug.link]] din meniu, descrieți ce s-a întâmplat, alegeți gravitatea "
                 "și apăsați [[bug.send]]. Raportul ajunge direct la echipa AdPilot."),
                ("Conținutul ilegal creat cu AdPilot sau publicat prin AdPilot poate fi raportat de oricine, fără "
                 "cont, pe [pagina de raportare](/report) (Regulamentul UE privind serviciile digitale)."),
                "Alte întrebări: scrieți la {email}.",
            ],
            "notes": [],
        },
    },
}
