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
        "video": "Video",
        "intelligence": "Inteligență",
        "publish": "Publicare",
        "team": "Agenție și echipă",
        "billing": "Cont și facturare",
        "account": "Încredere și siguranță",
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
                 "[[card.regen]] înlocuiește o reclamă cu una nouă și costă o imagine AI."),
            ],
            "notes": [
                ("Când nu mai aveți credite, AdPilot scrie în continuare textele și face, în locul imaginilor AI, "
                 "grafice gratuite cu brandul dumneavoastră. Textele nu costă niciodată credite."),
                ("Dacă adresa aparține deja unuia dintre brandurile dumneavoastră, acel brand este refolosit. Puteți "
                 "totuși să setați manual obiectivul, rețelele, între 1 și {max_variants} variante și limba înainte "
                 "de generare."),
            'Fiecare câmp de formular are un mic buton ? lângă eticheta lui. Vă spune ce să puneți în câmp, dă un exemplu și explică ce schimbă câmpul; „Citește mai mult în Ajutor” deschide articolul despre acea zonă. Pe telefon, atingeți-l; o atingere în afara lui sau Escape îl închide. Câmpurile de text liber (briefuri, scenarii, descrieri) afișează și exemple sub câmp: o atingere inserează un șablon pe care îl adaptați.',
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
                ("Logoul din kit apare pe fiecare imagine și pe cadrul final al videoclipului. Un logo găsit pe site este adăugat în kit când adăugați brandul; pentru un brand adăugat mai devreme, apăsați [[kit.useSiteLogo]] sub logo sau încărcați un PNG cu fundal transparent. Logoul site-ului este preluat în orice format vine (SVG, PNG, JPEG, WebP, ICO sau GIF); o insignă SVG este redată clar la orice mărime. Un brand fără un logo utilizabil în kit este căutat din nou pe site-ul său la următoarea imagine sau următorul videoclip generat, iar logoul găsit acolo este pus pe creație și păstrat în kit."),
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
                            ("[[ed.deleteAd]] din antetul editorului sau [[card.delete]] de pe reclamă elimină doar acea reclamă din campanie și din panou; ultima reclamă a rulării ia cu ea toată campania. Postările deja programate își păstrează imaginea."),
                ("Reclamele poster și tipografice stau pe un strat de culoare pe toată suprafața ([[ed.role.bg_gradient]] în [[ed.layers]]). Când alegeți o imagine în [[ed.background]], editorul face acel strat transparent ca imaginea să se vadă; pentru o reclamă mai veche, panoul oferă [[ed.bgReveal]]. Ștergeți stratul pentru imaginea simplă sau măriți-i opacitatea pentru o nuanță mai puternică."),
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
                ("[[vx.animate]] pe o reclamă îi dă viață imaginii: fotografia AI curată (niciodată reclama "
                 "finală, ca nimic să nu fie tăiat) se mișcă {animate_card_s} secunde cu titlul ca text pe "
                 "ecran în fontul brandului, apoi un cadru final de brand cu butonul și linkul, peste un fond "
                 "muzical. O imagine cu altă formă este încadrată întreagă în reel peste un fundal estompat, "
                 "niciodată tăiată. Taxat ca un interval video de {block_s} secunde, la calitate standard "
                 "({w_standard} credite) când este disponibilă. Clipul se deschide în [[vx.nav]], unde fiecare "
                 "text, cadrul final și muzica pot fi schimbate înainte de următoarea randare."),
                ("[[vx.pr]]: o persoană din fotografia dumneavoastră rostește scenariul (până la "
                 "{pr_chars} de caractere) cu o voce AdPilot. Spoturile cu prezentator rulează întotdeauna "
                 "pe credite AdPilot, niciodată pe cheile proprii: calitate standard, {w_standard} credite "
                 "pentru fiecare interval început de {block_s} secunde de vorbire."),
                ("[[vx.cast.tab]]: în loc de fotografie, descrieți un prezentator și AdPilot distribuie o "
                 "persoană sintetică pentru brand (patru portrete, {cast_credits} credite, o singură dată); "
                 "brandul păstrează atâția prezentatori cât permite planul și îi filmează din nou și din nou. "
                 "Nivelul premium ({w_premium} credite pentru fiecare interval început de {block_s} secunde) "
                 "este inclus începând cu planul Business."),
                ("Prezentatori incluși: șase persoane sintetice (marcate „[[vx.cast.houseTag]]”) sunt pregătite pentru "
                 "orice cont, fără taxă de casting — alegeți unul, scrieți scenariul și filmați. Sunt comuni tuturor "
                 "conturilor și nu pot fi redenumiți sau uitați; distribuiți propriul prezentator pentru un chip folosit "
                 "doar de brandul dumneavoastră."),
            ],
            "notes": [
                ("Înainte de pasul final, fiecare subtitrare este verificată: rămâne în zona sigură a platformei (unde "
                 "stau butoanele și descrierea aplicației pe un reel), păstrează o mărime și un contrast lizibile, nu "
                 "acoperă niciodată logoul, titlul sau filigranul și nu trece niciodată peste cadrul final. O subtitrare "
                 "care nu ar trece este mutată în următorul loc liber sau mărită, niciodată eliminată; previzualizarea "
                 "arată câte au fost mutate."),
                ("Titlul de pe ecran nu acoperă fețele: AdPilot se uită la filmarea fiecărei scene și pune titlul deasupra persoanei când este loc, altfel dedesubt, iar subtitrările ocolesc fața și titlul. Cadrul final arată replica de încheiere, butonul și domeniul o singură dată fiecare; o replică de încheiere care repetă textul butonului sau linkul este scurtată."),
                ("Subtitrările, textul de pe ecran și cadrul final folosesc fontul propriu al brandului din "
                 "[[nav.brandkit]], același ca la imagini, astfel încât un clip arată ca imaginile statice ale brandului. "
                 "Acolo unde acel font nu are litere pentru limbă (arabă, ebraică, hindi, thailandeză, chineză, japoneză, "
                 "coreeană), intervine un font inclus potrivit, iar rândurile de la dreapta la stânga sunt aranjate "
                 "corect; o subtitrare nu rămâne niciodată ca pătrate goale."),
                ("Un cadru pe care niciun motor video nu l-a putut realiza este înlocuit cu o culoare a brandului și "
                 "nu se taxează; dacă întreaga randare eșuează, creditele vă sunt returnate."),
                ("Fiecare videoclip generat poartă în fișierul MP4 marcajul AI care poate fi citit "
                 "automat. Un spot cu prezentator arată o persoană realistă care rostește cuvinte pe care "
                 "nu le-a spus niciodată, deci este un deepfake: la publicare trebuie să declarați că este "
                 "generat de AI (articolul 50 alineatul (4) din Regulamentul UE privind inteligența "
                 "artificială), de exemplu cu [[kit.aiLabel]] din [[nav.brandkit]]. Formularul pentru "
                 "prezentator arată dacă eticheta este activată pentru brand."),
            ('Șterge un videoclip cu × de pe card sau cu [[vx.delete]] din editor: fișierul, afișul și fiecare '
             'versiune salvată dispar după confirmare. Un videoclip care încă se randează nu poate fi șters până '
             'nu s-a terminat (sau a eșuat).'),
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
        "campaignos": {
            "title": "Echipa dumneavoastră de marketing: o lună planificată fără brief",
            "intro": ("[[tm.nav]] este o echipă de nouă specialiști care planifică singură o lună pentru un brand: cercetare, "
                      "o poziționare pe o pagină, zece idei punctate (două păstrate, una pilotată la scară mică), piloni de "
                      "conținut cu împărțirea brand–activare, un calendar datat pe 30 de zile la cadența publicată a fiecărei "
                      "rețele, specificații creative, reguli de publicare, praguri de măsurare și o buclă de împrospătare. "
                      "Fiecare recomandare citează studiul sau ghidul pe care se sprijină, ca să o puteți contesta."),
            "steps": [
                ("Deschideți [[tm.nav]] și răspundeți la singura întrebare: pentru cine este — o companie sau un brand, "
                 "dumneavoastră ca creator, o agenție pentru clienții ei sau altceva. Adăugați obiectivul următoarelor 30 de "
                 "zile dacă aveți unul; creatorii numesc și rețeaua principală și numărul de urmăritori. Apăsați [[tm.saveWho]]."),
                ("Alegeți brandul, obiectivul, rețelele și prima zi de postare, apoi apăsați [[tm.go]]. Echipa lucrează în "
                 "fundal; pasul fiecărui specialist apare în flux pe măsură ce se termină."),
                ("Citiți poziționarea și ideile păstrate. Editați orice text direct, scoateți o idee în care nu credeți sau "
                 "renunțați la un pilon; procentele se reechilibrează."),
                ("Verificați calendarul săptămână cu săptămână: fiecare postare are o zi în fereastra optimă a rețelei, un "
                 "format din mixul rețelei, un pilon, un tip de cârlig și o temă. Schimbați o temă sau un cârlig, săriți un "
                 "slot sau scoateți-l."),
                ("Apăsați [[tm.adopt]]: sloturile devin un plan de campanie, vizibil în [[pub.calendar]] și în [[cp.nav]], "
                 "unde fiecare este generat ca brief când îi vine ziua."),
                ("Lăsați [[tm.prod.title]] să le construiască: alegeți nivelul de filmare (schița este cea mai ieftină), "
                 "distribuiți geamănul dumneavoastră ca prezentator dacă aveți unul, citiți estimarea în credite, apoi apăsați "
                 "[[tm.prod.build]]. Imaginile trec prin rularea din Creează cu o rundă de critic (una slabă este refăcută o "
                 "dată), videoclipurile devin spoturi regizate, iar fiecare piesă terminată ajunge în rola de revizuire, "
                 "săptămână cu săptămână: aprobați-o, aprobați săptămâna sau cereți o refacere. Piesele aprobate sunt deja în "
                 "slotul lor din Calendar."),
                ("Păstrați la îndemână regulile de publicare și pragurile de măsurare: răspundeți într-o oră în primele șase "
                 "ore, promovați doar postările care depășesc mediana dumneavoastră, rotiți un creativ când costul pe rezultat "
                 "crește și acordați unui pilon trei săptămâni, iar formatului-serial opt, înainte de a le judeca."),
            ],
            "notes": [
                ("Echipa de producție taxează fiecare piesă ca studioul: o imagine standard per vizual, filmare schiță sau "
                 "standard la fiecare 15 secunde de video, blocurile de avatar și voce ale geamănului când prezintă. Estimarea "
                 "este plafonul; un slot pe care soldul nu îl mai acoperă este marcat și așteaptă o alimentare. Sloturile video "
                 "au nevoie de un plan cu video."),
                ("O rulare folosește o singură generare de text și niciun credit; nimic nu se publică și nicio imagine nu se "
                 "creează până nu generați un slot. Fără un scriitor AI, echipa planifică totuși din profilul brandului și din "
                 "referințe. Creatorii primesc un plan pe etape după numărul de urmăritori: video scurt zilnic pe o singură "
                 "rețea la început, apoi producție în serie, apoi o a doua rețea și colaborări."),
            ],
        },
        "twin": {
            "title": "Studio geamăn: fața și vocea dumneavoastră, cu consimțământ",
            "intro": ("[[tw.nav]] vă filmează fără zi de filmare: un portret și un clip scurt de consimțământ creează un "
                      "geamăn care spune orice text, în orice look, în cele cinci limbi ale studioului, cu vocea "
                      "dumneavoastră. Consimțământul se înregistrează pe cameră și se verifică înainte ca geamănul să "
                      "poată fi folosit; clipurile sunt marcate ca generate de AI, iar la publicare rețelele primesc "
                      "semnalele AI."),
            "steps": [
                ("Deschideți [[tw.nav]], dați-i geamănului un nume, alegeți limba clipului de consimțământ și o "
                 "fotografie clară, din față, apoi apăsați [[tw.create]]. Geamănul își afișează propoziția de "
                 "consimțământ cu un cod din patru cifre."),
                ("Înregistrați un clip de 10 până la 120 de secunde: citiți propoziția cu voce tare, codul cifră cu "
                 "cifră, apoi vorbiți natural încă vreo 30 de secunde. Alegeți fișierul și apăsați [[tw.consent.send]]. "
                 "Clipul se verifică: codul trebuie să se audă, iar durata să se încadreze. Înregistrarea devine și "
                 "referința vocii."),
                ("Adăugați look-uri cu [[tw.looks.add]]: o ținută, un decor sau o altă lumină, descrise în câteva "
                 "cuvinte; persoana rămâne aceeași. Fiecare look costă o taxă mică de imagine; un geamăn păstrează până "
                 "la douăsprezece."),
                ("Alegeți o voce cu [[tw.voice.use]]: vocea instant se clonează din înregistrare la fiecare randare; "
                 "clona HD se face o singură dată și apoi vorbește la calitate de studio (planurile cu prezentator "
                 "premium)."),
                ("Apăsați [[tw.scripts.new]], scrieți până la opt scene, alegeți un look pentru fiecare scenă și, dacă "
                 "doriți, un cadru B-roll. Alegeți nivelul filmării, formatele (9:16, 1:1, 16:9, 4:5) și stilul "
                 "subtitrărilor. Estimarea arată secundele și creditele înainte să apăsați [[tw.render]]."),
                ("Editați o scenă și randați din nou: doar scenele editate se filmează din nou, restul își păstrează "
                 "cadrele. Apăsați [[tw.translate.go]] pentru a dubla scenariul în altă limbă cu aceeași voce; clipurile "
                 "ajung în galerie, gata de publicat sau de pus într-un spot."),
            ],
            "notes": [
                ("Filmarea se taxează la fiecare 15 secunde începute pe nivelul ales, vorbirea la fiecare 1.000 de "
                 "caractere începute pe nivelul vocii, iar cadrul B-roll o dată pe scenă; look-urile și configurarea "
                 "vocii sunt taxe unice. Verificarea consimțământului nu costă nimic."),
                ("Se verifică codul rostit și durata clipului; potrivirea feței nu se verifică încă. Ștergerea unui "
                 "geamăn elimină look-urile, vocea și înregistrarea de referință; clipurile gata rămân în galerie. "
                 "Vocea nu este folosită niciodată pentru conținutul altui cont."),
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
        "fbproblems": {
            "title": "Probleme la publicarea pe Facebook și cum le rezolvați",
            "intro": ("Cele mai frecvente motive pentru care o postare pe Facebook nu pleacă sau pleacă fără creația "
                      "dumneavoastră pe cardul linkului, și pasul care rezolvă fiecare caz. [[pub.own.btn]] pe Pagină, în "
                      "[[pub.connections]], întreabă Facebook și numește pasul care lipsește."),
            "steps": [
                ("Cardul de sub imagine arată previzualizarea proprie a site-ului, nu creația dumneavoastră. Facebook "
                 "acceptă imaginea, titlul și descrierea dumneavoastră pe cardul linkului doar când Pagina deține domeniul "
                 "linkului: domeniul este verificat într-o afacere Meta, Pagina este o resursă a aceleiași afaceri, iar "
                 "Pagina este bifată la Conectează activele pe domeniu. Deschideți [[nav.settings]], [[pub.connections]], "
                 "apăsați [[pub.own.btn]] pe Pagină și citiți rândul cu care se încheie."),
                ("Verificarea spune că Pagina nu aparține niciunei afaceri: în Meta Business Manager "
                 "(business.facebook.com), Setări afacere, Conturi, Pagini, Adaugă, adăugați Pagina care publică la "
                 "afacerea în care domeniul este verificat. O Pagină abia adăugată poate afișa câteva zile mențiunea "
                 "'este necesară o analiză'; aceasta nu blochează publicarea."),
                ("Verificarea spune că domeniul este verificat în altă afacere sau în niciuna: verificați-l în afacerea "
                 "care deține Pagina care publică (Setări afacere, Siguranța brandului și adecvare, Domenii, Adaugă; "
                 "dovediți-l cu înregistrarea DNS, fișierul HTML sau eticheta meta oferite de Meta, apoi apăsați "
                 "Verifică)."),
                ("Verificarea spune că Facebook neagă în continuare deținerea deși ambele sunt la locul lor: deschideți "
                 "domeniul, apăsați Conectează activele și bifați exact Pagina arătată de verificare, cu același ID. "
                 "Facebook păstrează o vreme o citire veche a linkului: așteptați câteva minute și apăsați din nou "
                 "verificarea. Fiecare postare cu link cere oricum Facebook să recitească linkul înainte de a pleca."),
                ("Verificarea spune că domeniile verificate nu au putut fi citite: autentificarea nu are permisiunea de "
                 "afacere. Apăsați [[pub.disconnect]] pe Pagină, apoi din nou [[pub.connect]], acordați toate "
                 "permisiunile propuse de Facebook și alegeți Pagina care publică."),
                ("Conexiunea arată o eroare, 'invalid scopes' sau un token expirat, ori [[pub.checkConn]] eșuează: "
                 "Facebook încheie o autentificare când se schimbă parola, când se schimbă permisiunile aplicației sau "
                 "când persoana își pierde rolul pe Pagină. [[pub.disconnect]], din nou [[pub.connect]], apoi "
                 "[[pub.checkConn]]."),
                ("Imaginea de pe card este tăiată: titlul sau butonul lipsește. Facebook arată imaginea unui card de link la 1.91:1 (1200x628) și taie tot ce este mai înalt. De aceea fiecare creație generată pentru Facebook este aranjată a doua oară la dimensiunea cardului, cu titlul, eticheta, butonul și logoul înăuntru, iar publicarea trimite acea versiune ca imagine a cardului; versiunile 4:5 și 1:1 rămân pentru postările foto și Instagram. Previzualizarea din foaia de publicare arată imaginea la dimensiunea cardului și o spune sub card. O creație făcută înainte de această versiune primește imaginea la dimensiunea cardului la prima publicare. O imagine încărcată nu are un aranjament de refăcut: Facebook îi taie mijlocul, așa că încărcați o versiune 1200x628 sau publicați-o ca postare foto."),
                ("O postare a plecat ca postare foto în loc de postare cu link: deschideți-o în [[pub.calendar]]; "
                 "detaliile ei spun ce a plecat de fapt și motivul Facebook, cuvânt cu cuvânt. Rezolvați pasul numit "
                 "mai sus și publicați următoarea postare; o postare deja plecată nu se modifică."),
                ("Instagram nu are carduri de link: linkul rămâne în descriere și în primul comentariu. Publicarea "
                 "acolo cere un cont Instagram profesional (business sau creator) asociat Paginii; asociați-l în "
                 "setările Paginii pe Facebook, apoi reconectați aici."),
            ],
            "notes": [
                ("Adăugarea unei Pagini la o afacere nu schimbă niciun rol: aceleași persoane o administrează în "
                 "continuare. Doar un administrator al Paginii o poate conecta aici și doar un administrator al "
                 "afacerii poate adăuga Pagina sau verifica domeniul."),
                ("Facebook poate refuza o postare din motive proprii (o Pagină restricționată, un link semnalat de el, "
                 "o descriere respinsă de politicile sale); detaliile postării arată mesajul Facebook. Un domeniu "
                 "neverificat pentru afacerea Paginii arată pe card imaginea de previzualizare a site-ului, niciodată "
                 "un card gol."),
            ],
        },
        "sheet": {
            "title": "Fereastra de publicare: destinații, texte și ore",
            "intro": "Pentru control complet asupra unei reclame sau a unui set: unde merge, cu ce text și când.",
            "steps": [
                "Apăsați [[card.publish]] pe o reclamă sau [[res.publishMore]] deasupra rezultatelor.",
                ("[[pub.destinations]]: bifați conturile conectate. Un cont care trebuie reconectat sau care așteaptă "
                 "aprobarea partenerului arată motivul în locul căsuței."),
                ("Ajustați [[pub.caption]] pentru fiecare rețea. Contorul de sub text verifică lungimea așa cum o numără rețeaua "
                 "(X socotește un link 23 de caractere și un emoji 2), hashtagurile față de numărul recomandat (Instagram permite "
                 "cinci pe postare sau Reel din decembrie 2025; cele în plus pot fi eliminate) și vă spune când textul depășește punctul "
                 "în care feedul ascunde restul în spatele lui „… mai mult” (Instagram 125, TikTok 100, LinkedIn 210, Facebook 477 "
                 "de caractere), așa că hookul vine primul; previzualizarea din dreapta arată tăietura. Apoi alegeți "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] sau [[pub.fmt.story]], "
                 "după cum permite rețeaua. [[pub.fmt.link]] (Facebook, o singură imagine) este unitatea pe care o publică o agenție: imaginea cu cardul linkului sub ea (domeniul dumneavoastră, [[pub.headline]], [[pub.description]]) și un buton care urmează îndemnul reclamei; este aleasă de la sine imediat ce domeniul este verificat."),
                ("Alegeți [[pub.now]], [[pub.schedule]] cu o dată, o oră și [[pub.timezone]], sau [[pub.best]]: acesta pune primul slot "
                 "în fereastra de engagement cea mai bună a rețelei, pe ceasul publicului (marți–joi 9–11 pentru paginile Facebook, "
                 "11–18 pentru Instagram, 9–11 pentru LinkedIn, 16–20 pentru TikTok, miercuri și joi 15–18 pentru YouTube, serile "
                 "pentru Pinterest) și afișează sub oră fereastra fiecărei destinații și următoarea deschidere. Ferestrele provin "
                 "dintr-un studiu de engagement din 2026 pe aproape un milion de postări și sunt un punct de plecare: după ce un cont "
                 "are patru săptămâni de date proprii, postați când acesta arată cel mai mult engagement. "
                 "[[pub.allVariants]] trimite toate variantele setului."),
                ("[[pub.check]] arată o previzualizare pentru fiecare rețea, problemele fișierelor media și orele "
                 "planificate. Apoi apăsați [[pub.publish]]."),
            ],
            "notes": [
                ("Fiecare destinație este o postare și folosește o publicare. Postările Facebook planificate între "
                 "{fb_min} minute și {fb_max_days} de zile înainte sunt de regulă predate programatorului propriu al "
                 "Facebook ([[pub.status.scheduled_remote]]); pe celelalte le trimite programatorul AdPilot."),
                ("O postare cu imagine sau videoclip primește și linkul site-ului ca prim comentariu, în spatele textului de pe butonul reclamei (sau, fără buton, al unei formule pentru obiectiv: „Înscrie-te aici”, „Cumpără acum”, „Scrie-ne”, „Află mai multe”) în limba brandului, astfel încât linkul stă chiar sub postare, unde se uită cititorul mai departe; previzualizarea îl arată ca [[pub.firstComment]]. Comentariul are nevoie de permisiunea de comentare în aplicația Facebook a platformei; acolo unde nu este disponibilă, postarea pleacă fără comentariu, iar detaliile postării spun acest lucru. Postările predate programatorului propriu al Facebook nu primesc comentariu, pentru că nimic nu poate fi comentat înainte de a fi live."),
                ("Cardul linkului cu buton, sub imagine (doar Facebook). O postare foto nu arată niciodată card sau buton, orice ar scrie în text; doar o POSTARE CU LINK o face. Cu o singură imagine și un link, destinațiile Facebook primesc [[pub.fmt.link]]: imaginea este imaginea cardului, cu domeniul dvs., [[pub.headline]] (titlul reclamei, altfel prima linie a textului), [[pub.description]] și un buton ales după îndemnul reclamei (înscriere, cumpără acum, abonare, descarcă, rezervă, cere ofertă, urmărește, altfel află mai multe); linkul nu se repetă în text. Facebook acceptă imaginea, titlul și descrierea DVS. pe card numai când domeniul linkului este verificat pentru afacerea paginii și pagina este conectată la domeniu. Publicarea încearcă mereu întâi creația dvs. pe card și lasă Facebook să decidă: când Facebook o refuză, un [[pub.fmt.post]] pleacă drept postare foto (imagine, link în text și în primul comentariu), iar un [[pub.fmt.link]] ales de dvs. pleacă drept postare cu link al cărei card arată imaginea de previzualizare a site-ului, cu butonul în ambele cazuri. Previzualizarea avertizează dinainte cu motivul dat de Facebook, iar detaliile postării din [[pub.calendar]] spun ce a plecat cu adevărat și de ce. Pentru a verifica domeniul o singură dată: deschideți Meta Business Manager (business.facebook.com), Setări, Siguranța brandului și adecvare, Domenii, Adaugă; introduceți domeniul (mouflon.top, fără www) și dovediți-l cu una dintre cele trei metode oferite de Meta: o înregistrare DNS TXT (facebook-domain-verification=…) la registrarul domeniului, un fișier HTML încărcat în rădăcina site-ului sau eticheta meta în head-ul paginii principale; apoi apăsați Verifică. Apoi apăsați Conectează activele pe domeniu și bifați pagina care postează: Facebook raportează deținerea linkului doar unei pagini alocate domeniului. Pagina trebuie să fie un activ al aceleiași afaceri (Business Manager, Conturi, Pagini), iar contul conectat aici trebuie să fie acea pagină (reconectați dacă ați conectat alta). Facebook poate avea nevoie de ceva timp ca să observe o conexiune proaspătă: publicarea re-scanează linkul și întreabă din nou. De la următoarea postare, cardul arată creația dvs. cu butonul. Când Facebook refuză în continuare, apăsați [[pub.own.btn]] la Pagina din [[pub.connections]]: întreabă Facebook drept ce Pagină publică de fapt autentificarea (cu ID-ul ei), cărei afaceri îi aparține Pagina, ce domenii sunt verificate în acea afacere și dacă Facebook permite Paginii să personalizeze linkul site-ului dumneavoastră, și numește pasul care lipsește (Pagina nu aparține niciunei afaceri, domeniul este verificat în altă afacere sau la Conectează resurse nu este bifată exact această Pagină). Instagram nu are deloc carduri de link: acolo linkul rămâne în text și în primul comentariu."),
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
        "engage": {
            "title": "Engagement: scorecardul social media și automatizările comentariu către mesaj",
            "intro": ("[[eg.nav]] are două unelte pentru conturile pe care le-ați conectat. [[eg.tab.score]] citește "
                      "urmăritorii, postările din ultimele 28 de zile și interacțiunile pe postare ale fiecărui cont conectat, "
                      "cu permisiunea pe care contul o are deja, și le notează față de reperul publicat pentru 2026 al "
                      "fiecărei rețele. [[eg.tab.dm]] urmărește comentariile de la postările pe care le publicați: un "
                      "comentariu cu cuvântul dumneavoastră cheie primește un răspuns public și un mesaj privat cu linkul, "
                      "codul sau pagina de programare."),
            "steps": [
                ("Deschideți [[eg.nav]], alegeți brandul și citiți cardul: nota (de la A la F), scorul din 100 și cele trei "
                 "părți din spatele lui. Engagementul cântărește 55, cadența 30 și răspândirea 15; contează doar ce s-a putut "
                 "măsura. Caseta „Următoarea mutare” numește singura schimbare care aduce cele mai multe puncte."),
                ("Fiecare cont are cardul lui: urmăritorii și categoria de mărime, postările pe săptămână față de intervalul "
                 "recomandat, rata de engagement față de media rețelei și pragurile puternic și excelent, și rândul sursei "
                 "(citit din cont sau scris de mână). Apăsați [[eg.sc.refresh]] pentru a citi rețelele din nou; altfel cifrele "
                 "se păstrează o oră."),
                ("Acolo unde o rețea nu poate fi citită (o permisiune lipsă, un plan care nu returnează postările sau o rețea "
                 "fără cifre de cont), cardul o spune și oferă [[eg.sc.manual]]: scrieți urmăritorii, postările din ultimele "
                 "28 de zile, media interacțiunilor pe postare și, pentru TikTok, Threads, LinkedIn și Pinterest, media "
                 "vizualizărilor sau afișărilor. Cifrele citite din cont au întotdeauna prioritate față de cele scrise."),
                ("Deschideți [[eg.tab.dm]] și apăsați [[eg.dm.new]]. Alegeți pagina Facebook sau contul Instagram, o postare "
                 "publicată sau fiecare postare din ultimele două săptămâni, până la cinci cuvinte-cheie, ce primește persoana "
                 "și numele acestui lucru, linkul sau codul. [[eg.dm.draft]] scrie răspunsurile publice, mesajul privat și "
                 "butonul în limba brandului; editați-le liber. Lipiți câteva comentarii reale și apăsați [[eg.dm.test.go]] ca "
                 "să vedeți cărora le răspund cuvintele-cheie."),
                ("Apăsați [[eg.dm.save]]. La fiecare 15 minute automatizarea citește comentariile noi de la postările urmărite; un "
                 "comentariu cu un cuvânt-cheie (litere mari sau mici, fără diacritice) primește următorul răspuns public pe "
                 "rând și mesajul privat, comentariile dumneavoastră sunt sărite și fiecare comentariu primește un singur "
                 "răspuns. [[eg.dm.run]] verifică imediat; [[eg.dm.pause]] oprește automatizarea fără a o șterge."),
            ],
            "notes": [
                ("Automatizările au nevoie de permisiunile de mesagerie Meta pe conexiune (citirea comentariilor, răspunsul și "
                 "trimiterea răspunsurilor private). Rândul contului din [[eg.tab.dm]] spune dacă este gata, dacă are nevoie "
                 "de o reconectare pentru a le acorda sau dacă așteaptă ca platforma să le primească de la Meta. O automatizare care "
                 "întâlnește o permisiune lipsă se oprește singur și numește permisiunea."),
                ("Meta permite un singur răspuns privat per comentariu, în șapte zile, doar din pagina sau contul care deține "
                 "postarea. Pe Facebook linkul se deschide dintr-un buton; răspunsurile private Instagram nu au butoane, așa că "
                 "linkul este adăugat în text și se deschide din aplicație. Conversațiile în mai mulți pași nu fac parte de aici."),
                ("Reperele provin din studiile de industrie publicate pentru 2026 numite pe fiecare card (Socialinsider, Rival "
                 "IQ, Buffer, Hootsuite) și sunt împrospătate la fiecare versiune; ele descriu medii, nu plafonul publicului "
                 "dumneavoastră."),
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
            "title": "Clienți: de la primul contact la postări aprobate și programate",
            "intro": ("Pe {agency_plans}: o fișă de client pentru fiecare beneficiar (în limita brandurilor dumneavoastră), "
                      "cu brandurile pe care le gestionați pentru el și, dacă doriți, cu aprobarea lui înainte de orice "
                      "publicare. Fluxul este: Ciornă, Trimis, Vizualizat, Aprobat sau Modificări solicitate, Programat, "
                      "Publicat — cu un memento trimis în locul dumneavoastră."),
            "steps": [
                ("Adăugați clientul: deschideți [[ag.clients]], scrieți numele în [[ag.newClient]], bifați "
                 "[[ag.needsApproval]] dacă clientul trebuie să aprobe înainte de publicare și apăsați [[ag.add]]. "
                 "Atașați brandurile lui cu [[ag.addBrand]]; un membru restricționat la acest client vede doar aceste "
                 "branduri."),
                ("Contactul: completați pe fișa clientului numele persoanei de contact, adresa de email și limba (una "
                 "dintre cele cinci limbi ale studioului), astfel încât cererea de verificare să poată fi trimisă prin "
                 "email în limba sa. Completați-le pe rândul [[ag.newClient]] ([[ag.contactName]], [[ag.contactEmail]], "
                 "[[ag.lang]]) sau ulterior cu [[ag.editContact]] pe client; API-ul de clienți ([documentație](/docs#api)) "
                 "setează aceleași câmpuri."),
                ("Pregătiți ciornele: generați campania pentru brandul clientului în [[nav.studio]], editați, evaluați și "
                 "păstrați cele mai bune variante, apoi programați cu [[res.publishAll]] sau din foaia de publicare. "
                 "Pentru un client cu [[ag.needsApproval]] fiecare postare este creată în așteptare "
                 "([[pub.status.awaiting_approval]]) și se deschide o cerere de aprobare cu până la {review_items} "
                 "materiale în [[ag.approvals]]."),
                ("Trimiteți la verificare: în [[ag.approvals]] apăsați [[ag.sendReview]] — cererea este trimisă prin email "
                 "în numele agenției dumneavoastră, în limba clientului, cu linkul semnat (valabil între {link_min} oră "
                 "și {link_max} de zile, revocabil) doar în corpul mesajului; cel mult {send_per_hour} trimiteri pe oră. "
                 "[[ag.copyLink]] copiază același link, ca să îl lipiți în propriul email sau chat."),
                ("Clientul verifică: pagina se deschide fără cont, în cinci limbi și cu identitatea dumneavoastră "
                 "white-label. Clientul vede fiecare material exact așa cum a fost trimis, fixează comentarii pe un "
                 "punct din imagine sau pe un moment din video și alege [[ag.approve]] sau [[ag.requestChanges]]. Prima "
                 "vizită marchează cererea ca vizualizată."),
                ("Aprobat: postările reținute trec la programarea lor ([[pub.status.scheduled]]) și apar în "
                 "[[pub.calendar]]; se publică la ora planificată, așa că lăsați o zi sau două de rezervă pentru "
                 "verificare. Modificări solicitate: citiți comentariile, corectați ciornele și retrimiteți — cererea "
                 "primește o versiune nouă, iar clientul verifică doar pe aceea."),
                ("Mementouri: o cerere încă în așteptare {remind_h} de ore după trimitere primește automat un singur "
                 "email de reamintire. Materialele în așteptare apar și în clopoțelul studioului ([[acct.bell]]) și pe "
                 "panou; [[ag.pending]], [[ag.approved]] și [[ag.changes]] filtrează lista."),
            ],
            "notes": [
                ("Pagina de verificare afișează identitatea dumneavoastră white-label ([[ag.whitelabel]]). "
                 "[[ag.usageCsv]] exportă creditele, publicările și cheltuielile publicitare pe client și pe lună, "
                 "pentru facturile dumneavoastră. Gestionarea clienților necesită permisiunea [[perm.clients.manage]]; "
                 "deschiderea cererilor și a linkurilor necesită [[perm.campaigns.manage]]."),
                ("Fiecare cerere, vizualizare, comentariu, decizie și link este păstrat într-un jurnal de audit, cu "
                 "persoana care a acționat, astfel încât o neînțelegere se lămurește din înregistrări, nu din memorie."),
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
        "dashboard": {
            "title": "Studioul, filă cu filă, și o rutină care funcționează",
            "intro": ("Meniul din stânga (bara de file pe telefon) listează vizualizările în ordinea în care le folosiți: "
                      "configurați brandul, creați, publicați, apoi verificați. Iată la ce servește fiecare, urmată de "
                      "rutina care funcționează pentru un creator și pentru o agenție."),
            "steps": [
                ("[[nav.dashboard]]: pagina dumneavoastră de start. [[dash.curBrand]] cu [[dash.switchBrand]], "
                 "[[dash.qa]] ([[dash.qaCreate]], [[dash.qaPublish]] și altele), [[dash.nextPosts]], "
                 "[[dash.campaigns]] și [[dash.planUsage]]. Clopoțelul ([[acct.bell]]) adună aprobările și "
                 "notificările."),
                ("[[nav.studio]]: lipiți adresa unui site și apăsați [[qc.go]] pentru o campanie completă, sau setați "
                 "mai întâi manual [[ctrl.objective]], [[ctrl.platforms]], [[ctrl.variants]] și [[ctrl.language]]."),
                ("[[nav.brandkit]]: nume, voce, produse, cuvinte interzise, culori, fonturi și logo — ceea ce citește "
                 "fiecare generare. [[ip.nav.memory]] este stratul său mai profund: afirmații, mențiuni obligatorii, "
                 "concurenți și ceea ce a învățat brandul."),
                ("[[pub.calendar]] și [[cp.nav]]: tot ce este programat, pe lună sau pe săptămână, și planificatorul "
                 "care transformă un obiectiv, un buget și o perioadă în sloturi datate."),
                ("[[px.nav]], [[rx.nav]], [[ct.nav]] și [[vx.nav]]: fotografii de produs transformate în packshot-uri și "
                 "scene, remixuri ale reclamelor existente, imagini în stil desen animat și mascote, și spoturi video cu "
                 "voce și subtitrări."),
                ("[[intel.view]], [[ip.nav.radar]], [[ip.nav.markets]] și [[ip.nav.compliance]]: ce vinde cu adevărat "
                 "site-ul dumneavoastră, ce difuzează concurența, variante native pentru fiecare țară și afirmații "
                 "verificate pe fiecare piață."),
                ("[[ag.clients]] și [[ag.ads]] (planurile Agency): fișe de client cu aprobări și campanii plătite cu "
                 "plafoane de cheltuieli. [[bill.nav]]: plan, consum și facturi. [[nav.settings]]: conexiuni, motoare, "
                 "echipă și securitate. [[help.nav]]: acest ghid."),
                ("Rutina unui creator — zilnic, zece minute: deschideți [[nav.dashboard]], citiți [[dash.nextPosts]] și "
                 "clopoțelul și rezolvați ce a eșuat cu [[pub.retry]]. Săptămânal, o oră: o campanie pentru fiecare "
                 "ofertă în [[nav.studio]], evaluați variantele ([[ip.scoreTitle]]), păstrați-le pe cele mai bune și "
                 "apăsați [[res.publishAll]], ca săptămâna să fie programată la ore bine distanțate; apoi un spot în "
                 "[[vx.nav]] sau o sesiune în [[px.nav]] pentru produsul vedetă."),
                ("Rutina unei agenții — zilnic: mai întâi clopoțelul și [[ag.approvals]] (ce au aprobat sau au returnat "
                 "clienții), apoi [[pub.calendar]] cu [[pub.allBrandsFilter]] pentru eșecuri. Săptămânal, pentru fiecare "
                 "client: planificați luna în [[cp.nav]], generați sloturile săptămânii, trimiteți setul la verificare "
                 "și publicați doar ce este aprobat. Lunar: [[ip.r.scan]] în [[ip.nav.radar]] și [[ag.usageCsv]] pentru "
                 "factură."),
            ],
            "notes": [
                ("Vizualizările pe care nu le vedeți nu fac parte din planul sau din permisiunile dumneavoastră: tabelul "
                 "planurilor din [[bill.nav]] arată ce include fiecare plan, iar proprietarul acordă permisiuni în "
                 "[[set.team]]."),
                ("Pe telefon, primele patru vizualizări stau în bara de jos, iar restul sub butonul Mai multe; fiecare "
                 "vizualizare funcționează la lățimea telefonului."),
            ('Șterge ce nu mai ai nevoie: pe un card de campanie din [[nav.dashboard]], meniul de opțiuni are '
             '[[dash.delete]] — campania dispare din istoric împreună cu înregistrarea ei; imaginile pe care o '
             'postare programată le folosește deja îi rămân disponibile. În [[vx.nav]] fiecare card video are un '
             'buton de ștergere (iar editorul un buton [[vx.delete]]): fișierul, afișul și toate versiunile '
             'salvate dispar. Ambele cer confirmare și nu pot fi anulate; un videoclip care încă se randează '
             'așteaptă până se termină.'),
            ],
        },
        "memory": {
            "title": "Memoria brandului: ce completați în fiecare câmp",
            "intro": ("[[ip.nav.memory]] este briefingul pe care îl citește fiecare generare pentru brand înainte de a "
                      "scrie un cuvânt: voce, afirmații aprobate, mențiuni obligatorii, cuvinte interzise, concurenți, "
                      "produse și piețe, plus ceea ce a învățat brandul din aprobările și rezultatele dumneavoastră. "
                      "Completați-o o singură dată, cu grijă; fiecare campanie, video, remix și variantă de piață o "
                      "moștenește."),
            "steps": [
                ("Deschideți [[ip.nav.memory]] și alegeți brandul. [[ip.m.voice]]: două sau trei propoziții despre cum "
                 "vorbește brandul, ca un briefing pentru un copywriter — de exemplu „Direct și cald, propoziții "
                 "scurte, ne adresăm cu «dumneavoastră», fără semne de exclamare, niciodată «ieftin», întotdeauna «preț "
                 "corect».” [[ip.m.tone]]: mutați glisoarele ([[ip.t.casual]] spre [[ip.t.formal]], [[ip.t.playful]] "
                 "spre [[ip.t.serious]] și așa mai departe) acolo unde se află brandul."),
                ("[[ip.m.claims]]: o afirmație verificată pe fiecare rând, formulată așa cum poate apărea într-o reclamă "
                 "— „Livrare gratuită în UE de la 49 €”, „Fabricat în Portugalia din 1982”, „Retur în 30 de zile”. "
                 "Redactorul folosește doar aceste fapte; orice nu este listat este o presupunere pe care are "
                 "instrucțiunea să o evite."),
                ("[[ip.m.disclaimers]]: una pe rând, cu un prefix de piață atunci când se aplică doar anumitor țări — "
                 "„DE,AT: Preise inkl. MwSt.”, „*Rezultatele variază de la o persoană la alta”. Sunt adăugate la fiecare "
                 "reclamă pentru acele piețe, iar [[ip.nav.compliance]] semnalează textele care nu le conțin."),
                ("[[ip.m.banned]]: cuvinte și expresii separate prin virgulă pe care brandul nu le folosește niciodată — "
                 "„ieftin, garantat, cel mai bun din lume, nr. 1”. Împreună cu [[kit.banned]] din [[nav.brandkit]], "
                 "redactorul le evită, iar editorul vă avertizează când un text conține una."),
                ("[[ip.m.competitors]]: unul pe rând, în forma „Nume | domeniu | id-ul Paginii de Facebook”, de exemplu "
                 "„Acme Shoes | acmeshoes.com | 123456789012345”. Domeniul permite ca [[ip.nav.radar]] să le citească "
                 "site-ul; id-ul Paginii (numărul din adresa Ad Library a Paginii lor sau din secțiunea Despre a "
                 "Paginii) permite preluarea reclamelor lor curente. Numele singur este suficient pentru început; "
                 "adăugați restul când îl aveți."),
                ("[[ip.m.products]]: unul pe rând, în forma „nume | note” — „Trail runner X2 | produs vedetă, 129 €, "
                 "impermeabil, lansat în martie”. [[ip.m.style]]: o regulă vizuală pe rând — „lumină naturală de zi, fără "
                 "alb de studio”, „produsul întotdeauna în treimea dreaptă”. [[ip.m.markets]]: țările în care faceți "
                 "publicitate, sub formă de coduri („RO, DE, FR”). [[ip.m.regulated]]: bifați categoriile care se aplică, "
                 "pentru ca pachetele de reguli potrivite să ruleze."),
                ("Păstrați [[ip.m.learning]] activat: [[ip.approve]] și [[ip.reject]] pe reclamele evaluate, plus "
                 "rezultatele publicării, completează în timp [[ip.m.wins]] și [[ip.m.avoid]]. Salvați; "
                 "[[ip.m.versions]] păstrează fiecare versiune, iar [[ip.m.restore]] readuce una. [[ip.m.preview]] arată "
                 "exact blocul pe care îl citește redactorul."),
            ],
            "notes": [
                ("Regulă simplă: memoria conține fapte și reguli (ce este adevărat, ce este permis); kitul de brand "
                 "conține identitatea (nume, culori, fonturi, logo, propuneri de valoare). Când nu se potrivesc, "
                 "corectați mai întâi memoria — ea intră în fiecare prompt."),
                "Două persoane editează simultan: a doua salvare este refuzată și reîncărcată, ca nicio versiune să nu se piardă.",
            ],
        },
        "radar": {
            "title": "Radarul concurenței: ce scanează, de ce are nevoie, ce înseamnă rezultatele goale",
            "intro": ("[[ip.nav.radar]] adună ceea ce promovează concurenții dumneavoastră în acest moment, grupează "
                      "mesajele lor în unghiuri și arată care unghiuri le aparțin și care sunt libere pentru "
                      "dumneavoastră."),
            "steps": [
                ("Ce scanează: Meta Ad Library (fiecare reclamă activă a unei Pagini de Facebook, atunci când platforma a "
                 "conectat biblioteca) și până la {radar_sites} site-uri ale concurenților (titlurile, ofertele și "
                 "afirmațiile lor curente). O trecere AI grupează apoi fiecare reclamă după unghi — preț, calitate, "
                 "viteză, încredere, noutate și așa mai departe — și compară aceste unghiuri cu propriile variante "
                 "publicate."),
                ("De ce are nevoie: concurenți în [[ip.nav.memory]] ([[ip.m.competitors]], „Nume | domeniu | id-ul "
                 "Paginii de Facebook”). Id-urile de Pagină (cel mult {radar_pages} pe scanare) dau imaginea cea mai "
                 "completă; un domeniu permite citirea site-ului; numele singur este folosit ca termen de căutare în "
                 "bibliotecă."),
                ("Deschideți [[ip.nav.radar]], alegeți brandul, setați [[ip.r.countries]] (piețele ale căror reclame le "
                 "doriți, sub formă de coduri UE/UK), opțional [[ip.r.terms]] (o categorie de produs sau o afirmație de "
                 "căutat) și lăsați [[ip.r.sites]] activat. Apăsați [[ip.r.scan]]; o scanare durează cam un minut și nu "
                 "consumă credite."),
                ("Citiți rezultatul de sus în jos: [[ip.r.gaps]] listează unghiurile marcate [[ip.s.open]] (nimeni nu "
                 "le folosește — oportunitatea dumneavoastră), iar matricea arată pe fiecare unghi ce difuzează "
                 "[[ip.r.them]] față de ce difuzați [[ip.r.you]] ([[ip.s.contested]] când ambele părți o fac). "
                 "[[ip.r.clusters]] arată fiecare grup de mesaje cu o concluzie și numărul de reclame din spatele lui. "
                 "[[ip.r.ads]] arată reclamele în sine; [[ip.r.view]] deschide originalul în bibliotecă."),
                ("Acționați: [[ip.r.beat]] pe orice reclamă a concurenței scrie un contra-briefing pentru brandul "
                 "dumneavoastră (același unghi, faptele dumneavoastră, vocea dumneavoastră); [[ip.r.generate]] îl "
                 "transformă în variante în [[nav.studio]]. Luați mai întâi unghiul liber, apoi bateți-l pe cel mai "
                 "puternic dintre cele disputate."),
            ],
            "notes": [
                ("Rezultate goale sau sărace: [[ip.r.empty]] înseamnă că nu a rulat încă nicio scanare pentru acest "
                 "brand. [[ip.r.addComp]] înseamnă că memoria nu listează niciun concurent — adăugați-i mai întâi. "
                 "[[ip.r.noLib]] este o stare a platformei, nu o eroare a scanării dumneavoastră: până când operatorul "
                 "conectează biblioteca se citesc doar site-urile. Un concurent afișat cu un rând de eroare nu este un "
                 "site public sau a blocat cititorul nostru; verificați domeniul. Lipsa reclamelor pentru un id de "
                 "Pagină înseamnă de obicei că Pagina nu difuzează acum reclame în țările alese — extindeți "
                 "[[ip.r.countries]] sau adăugați [[ip.r.terms]]."),
                "Scanați o dată pe lună și înaintea fiecărei campanii mari. Ultima scanare se păstrează pe brand; una nouă o înlocuiește.",
            ],
        },
        "markets": {
            "title": "Piețe: variante native pentru fiecare țară",
            "intro": ("[[ip.nav.markets]] ia o reclamă și creează o versiune nativă pentru fiecare țară în care vindeți — "
                      "transcreată, nu tradusă: expresiile, registrul și referințele pe care le-ar folosi un copywriter "
                      "local, prețul în formatul local, mențiunile obligatorii ale pieței și o direcție vizuală adaptată "
                      "la decorurile locale și la sezon."),
            "steps": [
                ("Când o folosiți: o campanie care rulează în mai multe țări, o lansare sincronizată cu ocaziile locale "
                 "sau un brand care nu trebuie să sune tradus nicăieri. AdPilot acoperă {markets} piețe europene în "
                 "{languages} limbi."),
                ("Deschideți [[ip.nav.markets]], alegeți brandul și apăsați [[ip.x.fromLast]] pentru a porni de la "
                 "ultima reclamă generată, sau scrieți singuri reclama de bază: [[ip.x.headline]], [[ip.x.primary]], "
                 "[[ip.x.cta]] și [[ip.x.visual]] (imaginea pe care o aveți în minte, într-o propoziție)."),
                ("[[ip.x.price]] și [[ip.x.currency]]: introduceți prețul o singură dată; fiecare variantă îl arată în "
                 "formatul local, în aceeași monedă. Nimic nu se convertește, așa că indicați prețul pe care îl "
                 "practicați efectiv acolo."),
                ("Alegeți [[ip.x.markets]] (cel mult 10) și apăsați [[ip.x.go]]. Fiecare piață revine cu textul ei, "
                 "[[ip.x.holidays]] (următoarele ocazii locale care merită o postare) și [[ip.x.notes]] (ce să spuneți "
                 "sau să evitați acolo). [[ip.x.gen]] creează imaginile și setul complet de variante pentru acea piață în "
                 "stilul brandului."),
                ("Într-o campanie: planificați perioada în [[cp.nav]] cu aceleași piețe, localizați aici reclama vedetă "
                 "și generați variantele de piață cu două zile înaintea fiecărei ocazii locale arătate de planificator. "
                 "Publicați-le cu [[pub.schedule]] în fusul orar al pieței."),
            ],
            "notes": [
                ("Prețurile și mențiunile urmează [[ip.nav.memory]] atunci când sunt setate acolo (piețe, mențiuni "
                 "obligatorii cu prefix de țară). O variantă marcată ca netradusă înseamnă că niciun motor de limbă nu a "
                 "fost disponibil la acea trecere; rulați din nou mai târziu sau editați textul manual."),
                "Localizarea înseamnă o generare de text pe piață; imaginile se taxează doar când apăsați [[ip.x.gen]].",
            ],
        },
        "compliance": {
            "title": "Conformitate: etichete AI și afirmații verificate pe fiecare piață",
            "intro": ("[[ip.nav.compliance]] arată cum este marcat conținutul dumneavoastră ca generat de AI și verifică "
                      "un text față de regulile privind afirmațiile reglementate ale unei piețe și ale unei categorii "
                      "înainte de publicare. Folosiți-o pentru fiecare reclamă din sănătate, finanțe, imobiliare, "
                      "alcool, jocuri de noroc sau cripto și pentru orice reclamă cu o afirmație puternică."),
            "steps": [
                ("[[ip.k.c2pa]]: dacă platforma vă semnează fișierele cu acreditări de conținut sau doar le marchează în "
                 "metadate. Fiecare imagine și fiecare video generat poartă oricum marcajul AI citibil de mașină."),
                ("[[ip.k.flags]]: pentru fiecare rețea, dacă AdPilot setează eticheta AI proprie a rețelei prin "
                 "[[ip.k.api]] ({ai_label_networks}) sau rețeaua o citește [[ip.k.meta]]. O etichetă vizibilă în "
                 "descrieri este alegerea dumneavoastră: [[kit.aiLabel]] în [[nav.brandkit]]."),
                ("[[ip.k.check]]: lipiți [[ip.k.text]], alegeți [[ip.k.market]] și [[ip.k.lang]], bifați categoriile "
                 "care se aplică și apăsați butonul. Problemele revin cu o severitate și cu regula pe care se bazează; "
                 "[[ip.k.blocked]] înseamnă că categoria nu poate fi promovată deloc pe acea piață."),
                ("[[ip.k.fixed]] este același text cu mențiunile obligatorii adăugate și cu afirmațiile riscante "
                 "atenuate — [[ip.k.copy]] în reclamă, sau păstrați formularea dumneavoastră și adăugați ce cer "
                 "problemele semnalate."),
                ("Într-o campanie: setați o singură dată [[ip.m.regulated]] și mențiunile în [[ip.nav.memory]], astfel "
                 "încât fiecare generare să le conțină deja; apoi rulați verificarea pe textul final al fiecărei piețe "
                 "înainte de publicare și păstrați rezultatul împreună cu aprobarea clientului."),
            ],
            "notes": [
                ("Pachetele de reguli sunt o plasă de siguranță, nu consultanță juridică: ele codifică reguli cunoscute la "
                 "nivel UE și național și politicile rețelelor, iar regulile naționale se schimbă. Rândul "
                 "[[ip.c.policy]] din scorul creativ dă un prim avertisment pe fiecare reclamă, iar scutul refuză un "
                 "prompt de remix sau de mascotă care încalcă regulile brandului înainte ca vreun credit să se mute."),
            ],
        },
        "agent": {
            "title": "Agentul: întrebați consiliul de specialiști din orice ecran",
            "intro": ("[[ag2.nav]] este panoul lateral din dreapta fiecărui ecran (butonul din bara de sus sau Alt+A). "
                      "Răspunde la întrebări despre brand, campanie sau creativul selectat cu același consiliu de "
                      "specialiști care vă scrie reclamele și răspunde cu carduri: un text, o listă, o ciornă pe care o "
                      "puteți copia sau o notă care vă spune unde să vă uitați."),
            "steps": [
                ("Deschideți [[ag2.nav]]. Cipurile [[ag2.ctx]] arată ce vede Agentul: ecranul în care sunteți, brandul și "
                 "obiectul selectat (un creativ în editor, un slot din plan, o postare). Scoateți un cip ca să lăsați "
                 "partea aceea deoparte; Agentul nu citește niciodată ceva ce nu ați deschis. Cipul selecției arată "
                 "„[[ag2.ctx.none]]” până alegeți ceva într-un ecran; țineți cursorul pe el pentru explicație. Cu fiecare "
                 "mesaj Agentul primește și ce știe deja AdPilot despre brand: citirea site-ului cu produsele și prețurile, "
                 "kitul de brand, piețele, ultima scanare a radarului și memoria brandului, așa că nu vi le mai cere. Când "
                 "lipsește ceva, numește ecranul care îl adună și răspunde cu restul. Proprietarul platformei vede motivul "
                 "sub un răspuns eșuat; toți ceilalți doar mesajul că nu s-a taxat nimic."),
                ("Scrieți în [[ag2.ask]] în orice limbă și apăsați [[ag2.send]] (Enter). Tastați / pentru a alege o "
                 "abilitate: [[ag2.skill.market]], [[ag2.skill.competitors]], [[ag2.skill.audience]] și "
                 "[[ag2.skill.copy]] în orice plan, [[ag2.skill.analysis]] și [[ag2.skill.virality]] de la Creator; fără "
                 "una, Agentul alege abilitatea din mesajul dumneavoastră. Tastați @ pentru a indica un produs din memoria "
                 "brandului sau selecția."),
                ("Primul mesaj începe o conversație. [[ag2.chats]] listează conversațiile brandului; [[ag2.chats.new]] "
                 "începe alta, iar [[ag2.chats.del]] șterge una. Rândurile mai vechi sunt rezumate, astfel încât o "
                 "conversație lungă își păstrează esența."),
                ("Unele abilități propun și acțiuni, nu doar cuvinte: [[ag2.skill.variator]] și [[ag2.skill.recreate]] oferă o "
                 "imagine nouă din fotografia creativului selectat, [[ag2.skill.brief]] un plan pe 30 de zile de la echipa de "
                 "planificare sau o previzualizare a unui plan guvernat. Un card de acțiune arată mai întâi estimarea în credite "
                 "(prețul normal al ecranului, nimic în plus pentru Agent); [[ag2.act.run]] vă cere să confirmați un cost înainte "
                 "să înceapă ceva, iar rezultatul se deschide în ecranul lui. Publicarea nu rulează niciodată dintr-un card: planul "
                 "este doar previzualizat, iar Calendarul cu revizorul dumneavoastră îl execută. În planul Free propunerile apar "
                 "cu mesajul planului."),
                ("Panoul de bord poartă cardul zilnic al Agentului, [[ag2.day]]: cel mult trei pași pentru brandul selectat, "
                 "citiți în fiecare dimineață din ghidul de început, radarul concurenților, calendar, scorecard și creditele "
                 "dumneavoastră, gratuit în orice plan. Fiecare pas deschide ecranul care îl face, [[ag2.day.ask]] deschide "
                 "panoul cu întrebarea scrisă, iar [[ag2.day.done]] îl bifează pentru toți din cont. În planurile "
                 "{agent_daily_plans}, consiliul adaugă o notă despre de ce acești pași azi, iar [[ag2.day.refresh]] reface "
                 "cardul de cel mult trei ori pe zi."),
                ("Contorizare: un răspuns Standard costă un credit la fiecare {agent_per_credit} schimburi, iar contorul "
                 "de sub caseta de mesaj arată unde vă aflați în blocul curent. În fiecare lună planul dumneavoastră aduce "
                 "credite de Agent din partea casei ({agent_ladder}); ele se folosesc înaintea creditelor proprii și nu se "
                 "reportează."),
                ("[[ag2.tier.maxim]] (comutatorul [[ag2.tier]], în planurile {agent_maxim_plans}) folosește un model mai "
                 "puternic, cu răspunsuri mai lungi, și costă un credit pe schimb. Păstrați-l pentru deciziile care "
                 "contează."),
            ],
            "notes": [
                ("Un răspuns care eșuează nu se taxează niciodată: Agentul spune acest lucru, iar contorul nu se mișcă. "
                 "Răspunsurile sunt sugestii în limba brandului; nimic nu se publică sau nu se schimbă fără "
                 "dumneavoastră."),
                ("Spațiile de lucru care folosesc propriile chei AI într-un plan plătit: schimburile se numără, dar nu "
                 "costă credite. [[bill.nav]] arată creditele casei folosite în această perioadă lângă celelalte "
                 "contoare."),
            ],
        },
        "settings": {
            "title": "Setările, panou cu panou",
            "intro": ("[[nav.settings]] conține tot ce ține de spațiul de lucru, nu de o singură campanie. Panourile pe "
                      "care nu le puteți modifica apar estompate, cu nota [[set.ownerOnly]]: cereți proprietarului sau "
                      "solicitați permisiunea."),
            "steps": [
                ("[[set.team]]: cine lucrează aici și ce poate face fiecare (vedeți ghidul echipei). [[set.plan]]: "
                 "planul, creditele consumate în această perioadă și publicările rămase — aceleași cifre ca în "
                 "[[bill.nav]], dintr-o privire."),
                ("[[set.engines]]: motorul pentru [[set.image]] și [[set.video]], și [[set.yourKeys]] pe planurile cu "
                 "suport pentru chei proprii — imaginile, vocea și videoul pot rula pe cheia propriului cont în loc de "
                 "credite, în limita lunară pentru chei proprii a planului."),
                ("[[set.biz]]: numele firmei, adresa, contactul, codul de TVA și paginile de politici — ceea ce cer Meta, "
                 "TikTok și LinkedIn când înregistrați și verificați brandul. Preluate de pe site-ul brandului; "
                 "corectați-le o singură dată."),
                ("[[pub.connections]]: Paginile de Facebook și conturile Instagram, ce branduri deservește fiecare și "
                 "care este implicit. [[net.title]]: LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business "
                 "Profile, Reddit și Snapchat. [[intel.engines]]: modelele de imagine folosite și consumul AI din "
                 "această perioadă."),
                ("[[ag.adAccounts]], [[ag.whitelabel]] și [[ag.apiKeys]] (planurile Agency): contul publicitar Meta și "
                 "plafoanele lui de cheltuieli, numele și culorile dumneavoastră pe pagina de verificare a clientului și "
                 "cheile pentru API și MCP."),
                ("[[ops.security]]: parolă, autentificare în doi pași și deconectare de peste tot. [[ops.invites]]: "
                 "invitații prin email. [[ops.data]] (proprietar): exportați totul ca ZIP sau ștergeți spațiul de "
                 "lucru."),
                ("În meniul contului (numele dumneavoastră, dreapta sus): [[theme.title]] — [[theme.dusk]] sau "
                 "[[theme.day]] — și [[lang.label]] pentru limba studioului, ambele salvate doar în acest browser."),
            ],
            "notes": [
                ("Conexiunile, motoarele și cheile sunt doar pentru proprietar; un membru vede panourile, dar nu le poate "
                 "modifica. Cheile sunt stocate criptat și afișate doar ca setate sau nesetate."),
            ],
        },
        "quality": {
            "title": "Prompturi și calitate: ce scrieți, și 720p sau 4K",
            "intro": ("Două lucruri decid cât de bine arată o imagine sau un video generat: ce scrieți și nivelul de "
                      "calitate pe care îl alegeți. Acest ghid oferă o rețetă de prompt pentru fiecare loc în care puteți "
                      "scrie unul și o comparație simplă a nivelurilor video."),
            "steps": [
                ("Rețeta oricărui prompt de imagine: subiect + decor + lumină + atmosferă + ce nu trebuie să apară. „Pantoful "
                 "nostru de alergare X2 pe granit umed în zori, lumină laterală moale, ceață în vale, fără oameni, fără "
                 "text” bate „poză frumoasă cu pantof”. Numiți materiale și culori reale; culorile și notele de stil ale "
                 "brandului se adaugă automat."),
                ("Unde scrieți prompturi de imagine: [[ed.bgPrompt]] în editor ([[ed.bgGenerate]] creează un fundal fără "
                 "text, ca straturile dumneavoastră să rămână clare, {img_std} credit); [[px.custom]] în [[px.nav]] "
                 "pentru o scenă în jurul produsului real (o propoziție despre decor și lumină; produsul în sine este "
                 "păstrat); descrierea din [[rx.tab.static]] pentru ce trebuie să se schimbe într-o reclamă existentă."),
                ("Calitatea imaginilor: reclamele din [[nav.studio]] și fundalurile se creează la calitate standard "
                 "({img_std} credit fiecare). [[px.nav]] oferă [[px.qLow]] pentru explorare ieftină și [[px.qHigh]] "
                 "({img_prem} credite) pentru cadrele pe care le veți publica efectiv. Alegeți premium pentru "
                 "prim-planuri, piele, textile, metal și orice are text mic sau margini fine."),
                ("Briefingul video ([[vx.brief]]): oferta, singura frază care trebuie spusă, atmosfera și cine apare — "
                 "„Reduceri de primăvară, 20% la toți pantofii de alergare până duminică; trebuie spus «retur gratuit»; "
                 "energic, alergare matinală prin oraș, un singur alergător, fără logourile altor branduri.” Apoi, în "
                 "storyboard ([[vx.direct]]), rafinați fiecare scenă: [[vx.vo]] este ce se spune, [[vx.prompt]] este ce "
                 "se vede — un cadru, o acțiune, mișcarea de cameră numită („apropiere lentă”, „urmărire din mână”)."),
                ("Prezentator și casting: [[vx.pr.direction]] este interpretarea („cald, sigur, zâmbet ușor”), "
                 "[[vx.cast.brief]] este persoana („o femeie de treizeci și ceva de ani, păr scurt închis, cămașă de "
                 "in”). Scrieți scenariul ca limbă vorbită, o idee pe propoziție, 20–25 de cuvinte la 10 secunde."),
                ("Calitatea video ([[vx.quality]]), pe fiecare bloc de {block_s} secunde început: grafică animată "
                 "{w_motion} credite (imaginile și textul brandului, fără filmări AI), schiță {w_draft}, standard "
                 "{w_standard} ({res_std}), premium {w_premium} ({res_prem}) și 4K {w_4k} ({res_4k}). Alegeți cu "
                 "tabelul de mai jos; storyboard-ul arată costul exact înainte ca [[vx.render]] să taxeze ceva."),
                ("Indiferent de nivel: generați trei variante, evaluați-le ([[ip.scoreTitle]], [[ip.fixes]]), publicați-o "
                 "pe cea mai bună și lăsați brandul să învețe din aprobările dumneavoastră. Nicio setare de calitate nu "
                 "salvează un prompt vag; un prompt precis arată bine chiar și la standard."),
            ],
            "table": {
                "caption": "Standard ({res_std}) comparat cu 4K",
                "head": ["", "Standard · {res_std}", "4K"],
                "rows": [
                    ["Credite pe fiecare bloc de {block_s} secunde început", "{w_standard}", "{w_4k}"],
                    ["Arată bine pe", "Telefoane: feed, story-uri, reels, TikTok; majoritatea reclamelor sociale plătite",
                     "Ecrane mari: YouTube, televizoare conectate, ecrane din magazin, site-uri, prezentări"],
                    ["Alegeți-l pentru", ("Postări organice zilnice, teste de hook-uri și oferte, ciorne de arătat unui "
                                          "client, orice cu viață scurtă"),
                     ("Spoturi vedetă, lansări, campanii plătite de durată, prim-planuri cu detalii de produs, filmări pe "
                      "care le veți monta în alte videouri")],
                    ["Timp de randare", "Minute", "Vizibil mai lung; randați după ce storyboard-ul este final"],
                    ["Aceleași credite cumpără", "Cam {ratio4k} ori mai multe filmări",
                     "Un spot pe care îl puteți livra și redimensionat pentru fiecare plasament"],
                ],
            },
            "notes": [
                ("Premium ({res_prem}, {w_premium} credite) stă între cele două: alegerea pentru reclame sociale plătite "
                 "când telefoanele sunt ecranul principal, dar produsul are nevoie de detaliu. [[vx.saveRender]] reface "
                 "doar cadrele pe care le-ați schimbat, la același nivel."),
                ("Fiecare nivel poartă marcajul AI citibil de mașină, iar nivelul nu schimbă niciodată obligația de a "
                 "declara conținutul AI acolo unde legea o cere."),
            ],
        },
    },
}
