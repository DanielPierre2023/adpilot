"""Documentation text (``GET /docs``), Romanian. Same keys and list lengths as
:mod:`adpilot.docs_page.en`; ``{fact}`` placeholders, studio label keys in double square
brackets and ``[text](/path)`` link targets are kept exactly, as are product names, code
identifiers, routes and env variable names. Descriptive, impersonal tone, like the
studio's Romanian strings (no formal "dumneavoastră")."""

C = {
    "ui": {
        "title": "Documentație",
        "description": ("Documentația tehnică AdPilot: conturi și roluri, fluxul de creare, rețelele de publicare și "
                        "programarea, aprobările, reclamele plătite, planurile și facturarea, API-ul REST și serverul "
                        "MCP, securitatea și confidențialitatea."),
        "kick": "Documentație",
        "lead": ("Cum funcționează AdPilot, pentru administratori și dezvoltatori. Numerele, listele și limitele de pe "
                 "această pagină sunt citite din codul care le aplică."),
        "toc": "Cuprins",
        "nav_label": "Secțiunile documentației",
        "nav_home": "Acasă", "nav_help": "Centru de ajutor", "nav_pricing": "Prețuri",
        "nav_studio": "Deschide studioul",
        "lang_label": "Limbă",
        "skip": "Salt la conținut",
        "top": "Înapoi sus",
    },
    # table captions (also the accessible name of the scroll region) and column headers
    "tables": {
        "roles": {"caption": "Roluri", "cols": ["Rol", "Eticheta din studio", "Ce poate face"]},
        "perms": {"caption": "Permisiuni", "cols": ["Permisiune", "Eticheta din studio", "Ce permite"]},
        "networks": {"caption": "Rețele de publicare",
                     "cols": ["Rețea", "Publică pe", "Formate", "Scopuri OAuth", "Aprobarea partenerului",
                              "Setează eticheta AI"]},
        "statuses": {"caption": "Stările postărilor", "cols": ["Stare", "Eticheta din studio", "Ce înseamnă"]},
        "rest": {"caption": "Endpointuri REST", "cols": ["Endpoint", "Domeniu de acces", "Ce face"]},
        "mcp": {"caption": "Instrumente MCP", "cols": ["Instrument", "Domeniu de acces", "Ce face"]},
        "keys": {"caption": "Gestionarea cheilor (sesiune în studio)", "cols": ["Endpoint", "Permisiune", "Ce face"]},
    },
    # what each role can do (role keys: auth.ROLES)
    "roles": {
        "owner": "Toate permisiunile din spațiul de lucru.",
        "member": "Poate modifica date, doar cu permisiunile acordate explicit.",
        "viewer": "Doar citire: endpointurile de scriere cer cel puțin rangul de membru.",
    },
    # what each permission unlocks (keys: auth.PERMISSIONS; a test fails if one is missing)
    "perms": {
        "campaigns.manage": ("Generarea și editarea campaniilor, brandurilor și reclamelor; programarea și publicarea "
                             "postărilor."),
        "campaigns.view": "Vizualizarea campaniilor și a reclamelor.",
        "tokens.add": "Cumpărarea pachetelor de credite și a suplimentelor.",
        "billing.plan": ("Schimbarea sau anularea planului și retragerea din contract; activarea sau dezactivarea "
                         "depășirilor, când sunt oferite."),
        "members.manage": ("Invitarea, adăugarea și eliminarea membrilor și schimbarea permisiunilor lor (o acordă "
                           "doar proprietarul)."),
        "keys.manage": "Crearea și revocarea cheilor API; setarea cheilor proprii pentru furnizorii de AI (motoare).",
        "ads.spend": ("Conectarea conturilor de reclame, setarea limitelor de cheltuieli, lansarea și activarea "
                      "campaniilor plătite."),
        "clients.manage": ("Spațiile de lucru ale clienților, aprobările, linkurile de revizuire și setările "
                           "white-label."),
    },
    # what each post status means (keys: publish.scheduler.STATUSES)
    "statuses": {
        "pending": "Creată, își așteaptă ora.",
        "scheduled": "Planificată în programatorul AdPilot.",
        "retrying": "O eroare temporară; următoarea încercare este planificată.",
        "processing": "Rețeaua încă procesează fișierele media (containerele Instagram).",
        "publishing": "Se trimite chiar acum.",
        "posted": "Publicată pe rețea.",
        "scheduled_remote": "Predată programatorului propriu al Facebook.",
        "failed": ("Eroare permanentă, încercări epuizate sau trimitere întreruptă la jumătate (trebuie verificată și "
                   "reîncercată)."),
        "needs_reconnect": "Rețeaua a respins tokenul de acces; contul trebuie reconectat.",
        "awaiting_approval": "Reținută până când o aprobă clientul.",
        "canceled": "Anulată înainte de publicare.",
    },
    # what each REST route / MCP tool does (keys: the service function in api/agency_api.py)
    "api": {
        "list_brands": "Brandurile pe care le poate folosi cheia.",
        "create_campaign_kit": ("Pornește generarea unui kit de campanie (texte și imagini) pentru un brand; "
                                "returnează un job (202)."),
        "get_job": "Starea și rezultatul unui job de kit de campanie.",
        "list_localizations": "Listează până la 30 de traduceri video aprobate pentru un singur brand. Trimite identificatorul scurt în parametrul brand. Rezultatele conțin doar metadate.",
        "list_creatives": "Reclamele recente (texte și URL-urile imaginilor), opțional pentru un singur brand.",
        "request_approval": ("Cere clientului să aprobe anumite elemente; returnează aprobarea și un link de revizuire "
                             "semnat."),
        "schedule_post": ("Programează o postare organică (reținută pentru aprobare când clientul trebuie să își dea "
                          "acordul)."),
    },
    # key management routes, by HTTP method
    "keys": {
        "GET": "Listează cheile și domeniile lor de acces.",
        "POST": "Creează o cheie (secretul este afișat o singură dată).",
        "DELETE": "Revocă o cheie.",
    },
    # what a network connection posts to (keys: the network key; English equals the connector's target_label)
    "targets": {
        "meta": "Pagină de Facebook, cont profesional de Instagram",
        "linkedin": "Pagina companiei",
        "tiktok": "Cont de creator",
        "x": "Profil",
        "pinterest": "Panou",
        "youtube": "Canal",
        "threads": "Profil",
        "google_business": "Locația firmei",
        "reddit": "Profil",
        "snapchat": "Profil public",
    },
    # post formats (keys: kb.FORMATS labels)
    "formats": {"image": "imagine", "video": "video", "carousel": "carusel", "story": "story", "reel": "reel"},
    "sections": {
        "overview": {
            "title": "Prezentare generală",
            "p": [
                ("AdPilot este un studio de publicitate AI multi-tenant: un spațiu de lucru adaugă un brand după "
                 "adresa site-ului, AdPilot citește site-ul, salvează un kit de brand și generează texte publicitare, "
                 "imagini și video care pot fi editate, descărcate, programate și publicate pe rețelele sociale "
                 "conectate."),
                ("Serviciul este o aplicație FastAPI care rulează în Cloudflare Containers, în spatele Cloudflare "
                 "Workers; datele spațiilor de lucru sunt stocate de {host_provider} în UE ({host_location}, "
                 "{host_region}). Generarea de text, imagini și video folosește mai mulți furnizori de AI, cu trecere "
                 "automată la altul dacă unul eșuează; unii dintre ei prelucrează date în afara UE (detalii în "
                 "[politica de confidențialitate](/privacy))."),
                ("Această pagină descrie ce face codul. Ghidurile pas cu pas, în cinci limbi, sunt în "
                 "[centrul de ajutor](/help)."),
            ],
        },
        "accounts": {
            "title": "Conturi și spații de lucru",
            "p": [
                ("Primul cont creat pe o instalare nouă devine administratorul platformei (operatorul). Când "
                 "ADPILOT_SETUP_TOKEN este setat, această primă înregistrare trebuie să prezinte tokenul. "
                 "Administratorul platformei nu are abonament și este singurul utilizator care poate deschide /admin; "
                 "în producție, consola de administrare cere în plus o sesiune autentificată în doi pași "
                 "(ADPILOT_REQUIRE_ADMIN_MFA poate schimba acest comportament)."),
                ("Fiecare înregistrare ulterioară creează un spațiu de lucru nou și separat, pe planul Gratuit, cu "
                 "noul utilizator ca proprietar. Înregistrarea publică poate fi închisă cu ADPILOT_OPEN_SIGNUP=false. "
                 "Parolele trebuie să aibă cel puțin 8 caractere, iar acceptarea termenilor și a politicii de "
                 "confidențialitate este înregistrată odată cu contul."),
                ("Colegii intră într-un spațiu de lucru existent doar pe bază de invitație (rolurile membru sau "
                 "vizualizator; linkul este valabil {invite_days} zile, iar invitațiile în așteptare se numără în "
                 "limita de locuri) sau dacă îi adaugă cineva cu permisiunea [[perm.members.manage]]. O adresă de "
                 "e-mail care are deja un cont nu poate fi invitată într-un alt spațiu de lucru."),
                ("Pe planul Gratuit, poate fi necesară confirmarea adresei de e-mail cu un cod de {code_digits} cifre "
                 "(valabil {code_min} de minute) înainte de prima generare. Linkurile de resetare a parolei sunt "
                 "valabile {reset_min} de minute."),
            ],
        },
        "roles": {
            "title": "Roluri și permisiuni",
            "p": [
                ("Un spațiu de lucru are {roles} valori de rol; editor este o valoare veche, tratată ca membru. "
                 "Proprietarii au toate permisiunile; ceilalți utilizatori au doar permisiunile bifate pentru ei. "
                 "Nimeni nu poate acorda o permisiune pe care nu o are și nici nu își poate schimba propriile "
                 "permisiuni, doar proprietarul acordă permisiunea [[perm.members.manage]], iar fiecare modificare "
                 "este scrisă în jurnalul de audit al spațiului de lucru."),
            ],
        },
        "create": {
            "title": "Creare: campanii, editor, video, inteligență",
            "p": [
                ("În spatele fiecărei generări stă consiliul creativ AdPilot: un strateg de brand, un strateg de marketing, un specialist SEO și GEO, un specialist în social media și viralitate, un specialist în bugete media, un șef de copywriting, un analist de piețe și concurenți, un lingvist nativ pentru fiecare limbă oferită, un director artistic și fotograf, un regizor, un scenarist de comedie și designer de personaje, un coach pentru prezentatori și un consiliu de revizuire creativă. Au o singură ștachetă — nimic banal, o poveste cu o eliberare, concret și adevărat, nativ în limba țintă, potrivit rețelei — iar consiliul de revizuire rescrie tot ce ar fi putut scrie o agenție umană competentă."),
                ("Fluxul în două clicuri ([[nav.studio]] → [[qc.urlLabel]] → [[qc.go]]) citește site-ul, salvează "
                 "sau refolosește brandul și generează campania. Implicit: obiectivul dedus din site, până la două "
                 "rețele conectate (Meta, dacă nu este conectată niciuna), prima limbă a site-ului și până la trei "
                 "variante pe rețea, niciodată mai multe imagini AI decât acoperă creditele rămase. Opțiunile avansate "
                 "permit între 1 și {max_variants} variante."),
                ("Fiecare variantă apare imediat ce este gata; o variantă eșuată poate fi reîncercată separat. Când nu "
                 "mai rămân credite, textele se scriu în continuare, iar graficele cu brandul înlocuiesc imaginile AI. "
                 "Textele nu se taxează niciodată."),
                ("Spațiile de lucru pe planuri plătite își pot adăuga propriile chei de furnizor AI "
                 "([[perm.keys.manage]]) în [[nav.settings]], doar pentru patru furnizori: OpenAI sau Gemini "
                 "(imagini), ElevenLabs (voce) și fal.ai (video); orice alt furnizor este refuzat. Generările cu o "
                 "cheie proprie se scad din alocarea planului pentru chei proprii, nu din credite (vezi tabelul "
                 "planurilor). Spoturile cu prezentator nu folosesc niciodată o cheie proprie. Panoul de consum din "
                 "[[nav.settings]] arată [[usage.credits]], [[usage.own]] cu [[usage.saved]] (cât ar fi costat acele "
                 "generări în credite) și [[usage.publishes]] pentru perioada curentă."),
            ],
            "editor_h": "Editor",
            "editor": [
                ("Fiecare reclamă are patru dimensiuni (Feed 4:5, Pătrat 1:1, Story 9:16, Orizontal 1.91:1), fiecare "
                 "cu propriul document de straturi și propriul istoric de versiuni. Straturi: text, buton, logo, formă "
                 "și imagine; zone sigure pentru fiecare rețea; aplicarea aspectului la toate dimensiunile; contoare "
                 "de caractere pentru fiecare rețea; o verificare a regulilor brandului la [[ed.saveCopy]]; ca fundal, "
                 "o imagine încărcată, imaginea originală, o culoare a brandului sau [[ed.bgGenerate]] (un fundal AI "
                 "fără text, {img_std} credit). Exportul se face în PNG. Reclamele mai vechi, cu textul inclus în "
                 "imagine, pot fi refăcute pe straturi ([[ed.rebuild]])."),
            ],
            "photo_h": "Studio foto de produs",
            "photo": [
                ("[[px.nav]] transformă o singură fotografie de produs în 1 până la {px_scenes} scene pe rulare: "
                 "presetări (packshot, lifestyle, în aer liber, flat lay, premium, sezonier) sau o scenă descrisă în "
                 "cuvinte. [[px.modeComposite]] păstrează pixelii reali ai produsului pe o scenă generată; "
                 "[[px.modeEdit]] lasă un model de editare a imaginilor să redea scena în jurul produsului, iar "
                 "rezultatul este verificat ca produsul să nu se fi modificat (o editare respinsă este înlocuită cu o "
                 "scenă generată). Rulează ca job și se contorizează "
                 "ca imagini AI la calitatea aleasă: unitățile de care poate avea nevoie o rulare sunt rezervate mai "
                 "întâi (două pentru fiecare scenă editată), iar fiecare imagine AI generată efectiv se taxează, deci "
                 "o editare respinsă contează ca o imagine plus scena generată care o înlocuiește; restul este "
                 "eliberat. Cu o cheie proprie OpenAI sau Gemini, pe un plan care permite acest lucru, rularea "
                 "folosește doar acea cheie și alocarea pentru chei proprii."),
            ],
            "video_h": "Video",
            "video": [
                ("Spoturi de {min_s} până la {max_s} de secunde, cu voce, muzică, subtitrări și cadru final, editate "
                 "pe o cronologie. Credite pentru fiecare interval început de {block_s} secunde: grafică animată "
                 "{w_motion} (imagini statice și text, fără filmări AI), schiță {w_draft}, standard {w_standard}, "
                 "premium {w_premium}, 4K {w_4k}. O nouă randare taxează doar cadrele modificate; un cadru pe care "
                 "niciun motor nu l-a putut realiza este înlocuit cu o culoare a brandului și nu se taxează, iar "
                 "creditele unei randări eșuate sunt returnate. Video nu este disponibil pe planul Gratuit."),
                ("Subtitrările sunt desenate de compozitorul propriu AdPilot în cinci stiluri ([[vx.capStyle]]: "
                 "[[vx.cs.box]], [[vx.cs.highlight]], [[vx.cs.oneword]], [[vx.cs.slam]], [[vx.cs.topline]]), "
                 "sincronizate cuvânt cu cuvânt cu vocea AdPilot când există una și estimate din text în rest. "
                 "Înainte de pasul final, fiecare subtitrare este verificată față de zona sigură a platformei, o "
                 "mărime minimă, un contrast minim și logo, titlu, filigran și cadru final; o subtitrare care nu "
                 "trece este mutată în următorul loc liber sau mărită, niciodată eliminată, iar rezultatul randării "
                 "arată câte au fost mutate. "
                 "Titlul de pe ecran este plasat per scenă dintr-un cadru de probă al filmării: deasupra unei fețe detectate când există loc, altfel sub ea; banda titlului și fața sunt transmise planificatorului de subtitrări ca zone de evitat. Replica de încheiere a cadrului final este curățată de textul butonului și de link, pe care cardul le desenează singur, astfel încât niciunul nu apare de două ori."),
                ("[[vx.animate]] pe cardul unei reclame transformă imaginea ei salvată într-un singur clip video de "
                 "{animate_card_s} secunde generat din imagine, fără cadru final și fără sunet (POST /videos/animate "
                 "acceptă între {animate_min} și {animate_max} secunde și o calitate; cardul cere calitatea standard "
                 "când este disponibilă). Se taxează ca un interval de {block_s} secunde la acea calitate, pe cheia "
                 "proprie fal.ai a contului când planul permite, și se editează ca orice spot."),
                ("[[vx.pr]] (spot cu prezentator): persoana dintr-o fotografie rostește un scenariu de până la "
                 "{pr_chars} de caractere printr-un model de avatar vorbitor, cu o voce AdPilot, între {pr_min_s} și "
                 "{pr_max_s} de secunde de vorbire. Rulează doar pe motoarele AdPilot, niciodată pe o cheie proprie, "
                 "și se taxează ca video standard ({w_standard} de credite) pentru fiecare interval început de "
                 "{block_s} secunde de vorbire produsă. Rezultatul arată o persoană realistă care rostește cuvinte pe "
                 "care nu le-a spus niciodată, așa că studioul afișează lângă el nota de informare cerută de articolul "
                 "50 alineatul (4) (vezi secțiunea despre transparența AI). Două niveluri: standard și, de la planul "
                 "Business, premium ({w_premium} de credite pe interval) pe un motor de fidelitate mai mare; lanțul "
                 "standard are două motoare în ordine de rezervă (failover). Prezentatorii distribuiți (POST "
                 "/presenters/cast, GET /presenters) sunt persoane sintetice pe care un brand le păstrează: patru "
                 "portrete marcate ca AI, pentru o taxă unică de {cast_credits} credite, în număr per brand stabilit "
                 "de plan, apoi filmate cu presenter_id în loc de o fotografie."),
                ("[[rx.nav]] (remix de reclame, doar pe motoarele AdPilot): POST /remix/static editează una dintre "
                 "imaginile proprii ale contului pe baza unei descrieri (+ până la {remix_refs} imagini de referință "
                 "proprii), {remix_credits} credite de imagine; POST /remix/clone creează o reclamă nouă în formatul "
                 "unui videoclip de referință încărcat (POST /media/upload-video, MP4 de până la {video_upload_mb} MB; "
                 "între 8 și {clone_max_s} de secunde; descriere și/sau scenariu; până la {clone_refs} imagini de "
                 "produs), {clone_credits} de credite video pentru fiecare interval început de {block_s} secunde "
                 "({clone_hd_credits} în 1080p); POST /remix/restyle dă unui clip propriu al contului (până la "
                 "{restyle_max_s} secunde) un aspect nou, {restyle_credits} de credite ({restyle_hd_credits} în "
                 "1080p), iar sunetul original se păstrează, cu excepția cazului în care keep_audio este false. "
                 "Clonarea și restilizarea cer rights_confirmed: true (altfel 422 rights_required); fiecare descriere "
                 "și fiecare scenariu trec mai întâi prin scutul de conformitate cu regulile brandului (422 "
                 "compliance_blocked, cu problemele găsite; nu se rezervă nimic). GET /remix/runs listează rulările "
                 "împreună cu catalogul (ce include planul, disponibilitate, credite); o clonă este marcată "
                 "trainedAlgorithmicMedia, un remix static sau o restilizare compositeSynthetic."),
                ("[[ct.nav]] (pachet de stiluri desen animat, doar pe motoarele AdPilot): POST /cartoon/stills "
                 "redesenează una dintre imaginile proprii ale contului într-unul dintre cele {cartoon_styles} stiluri "
                 "(stilul, o notă opțională, formatul și, opțional, una dintre mascotele brandului), {cartoon_credits} "
                 "credite de imagine, cu două motoare de editare în ordine de rezervă; planul Gratuit oferă "
                 "{cartoon_trial} imagini de probă cu filigran (apoi 402 cartoon_trial). POST /mascots/cast creează o "
                 "mascotă a brandului dintr-un nume și o descriere (sau din desenul propriu al brandului, ca "
                 "image_id): o imagine de bază plus {mascot_poses} ipostaze ale aceluiași personaj, pe modelul de "
                 "personaje al AdPilot, {mascot_credits} credite o singură dată, în număr per brand stabilit de plan "
                 "(402 cast_limit); GET /mascots, PATCH /mascots/<id> (name, chosen_image_id), DELETE /mascots/<id>. "
                 "Notele și descrierile trec prin scutul de conformitate (422 compliance_blocked). GET /cartoon/runs "
                 "listează imaginile împreună cu catalogul (plan, disponibilitate, credite, stiluri, perioadă de "
                 "probă) și mascotele gata ale brandului; o imagine este marcată compositeSynthetic, o planșă de "
                 "mascotă trainedAlgorithmicMedia."),
            ],
            "intel_h": "Inteligență",
            "intel": [
                ("[[ip.scoreTitle]]: un scor de la 0 la 100, defalcat pe criterii, cu remedieri dintr-un clic; "
                 "aprobările și respingerile alimentează memoria brandului."),
                ("[[ip.nav.memory]]: voce, ton, afirmații aprobate, mențiuni obligatorii, cuvinte interzise, "
                 "concurenți, produse și piețe, cu istoric de versiuni, folosite la fiecare generare pentru brand."),
                ("[[ip.nav.radar]]: citește Meta Ad Library (când platforma a conectat-o) și site-urile concurenților, "
                 "le grupează mesajele și sugerează unghiuri neexploatate; [[ip.r.beat]] salvează un brief de "
                 "răspuns."),
                ("[[ip.nav.markets]]: campanii localizate pentru {markets} de piețe europene în {languages} de limbi, "
                 "cu sărbătorile locale; prețurile își păstrează moneda și nu sunt convertite niciodată."),
                ("[[ip.nav.compliance]]: verificarea afirmațiilor pe fiecare piață și etichetele de conținut AI ale "
                 "fiecărei rețele. [[intel.view]] citește de pe site-ul brandului produsele, prețurile, ofertele și "
                 "recenziile reale."),
            ],
        },
        "agent": {
            "title": "Agentul (panoul lateral)",
            "p": [
                ("Agentul este panoul lateral global al studioului (adpilot/agent/, adpilot/api/routes_agent.py). POST "
                 "/agent/messages primește brandul, mesajul (până la 4.000 de caractere), nivelul (standard sau maxim), "
                 "opțional o abilitate și un id de conversație, și contextul panoului: ecranul, tipul și id-ul obiectului "
                 "selectat și până la cinci mențiuni, doar ca id-uri. Backend-ul citește singur datele (documentul "
                 "creativului selectat, memoria brandului, ultima scanare radar, scorecard-ul din cache), elimină orice "
                 "marcaj și le încadrează într-un plafon de tokeni; browserul nu trimite niciodată text din pagină. GET "
                 "/agent/chats?brand=, GET și DELETE /agent/chats/ID, GET /agent/suggestions?brand=&view= și GET "
                 "/agent/usage completează API-ul; fiecare apel verifică brandul la fel ca celelalte rute de brand (un "
                 "brand necunoscut sau străin primește 404)."),
                ("Un schimb este un singur apel de model cu un catalog închis de abilități (cercetare de piață, analiza "
                 "concurenței, audiență, text de reclamă, analiză Instagram și TikTok, analiză de viralitate; urmează "
                 "variatorul de imagini, recrearea reclamelor și brieful creativ), fiecare un consiliu al specialiștilor "
                 "din pipeline-ul creativ. Fără abilitate, un apel mic de rutare alege una din mesaj. Răspunsul trebuie să "
                 "fie carduri tipizate (text, listă, ciornă cu cheie de copiere, eroare); proza sau un card invalid este "
                 "refuzat, rambursat și primește cardul de eroare agent_no_answer. Conversațiile se păstrează per brand și "
                 "cont (agent_chats), rețin ultimele 40 de rânduri și sunt rezumate după zece; rezumatele, nu "
                 "transcrierile, alimentează promptul următor."),
                ("Contorizare (entitlements.take_exchange): Standard costă un credit la {agent_per_credit} schimburi, "
                 "iar Maxim un credit pe schimb; primul schimb al unui bloc ia creditul, restul blocului este gratuit. "
                 "Fiecare plan aduce credite de Agent din partea casei pe perioadă ({agent_ladder}), folosite înaintea "
                 "creditelor proprii ale planului și niciodată reportate; Maxim are nevoie de un plan care îl include "
                 "({agent_maxim_plans}). Spațiile de lucru dintr-un plan cu chei proprii care dețin o cheie pentru un "
                 "model de text sunt numărate, dar nu taxate. Plafoane de prompt: Standard 1.500 de tokeni de prefix "
                 "stabil, 2.000 de context și istoric și 400 de răspuns; Maxim 2.000, 3.000 și 900. Nivelul Standard "
                 "rulează pe modelul de text de zi cu zi al casei, niciodată pe unul mai scump; modelul Maxim este stabilit "
                 "de operator."),
                ("Acțiuni (faza 3): o abilitate de fază 3 (variator, recreare, brief) poate răspunde cu carduri de acțiune "
                 "cu câmpurile type, title, action, args și estimate_credits. Serverul recalculează estimarea din aceleași "
                 "greutăți de credite ca ecranele, completează imaginea-sursă din creativul selectat și elimină propunerile "
                 "pe care abilitatea nu le poate face. POST /agent/actions cu brand, action, args și un chat_id opțional rulează una: "
                 "remix_static prin ruta de remix (funcția planului, proprietatea media, scutul de Conformitate, rezervarea "
                 "creditelor ca în ecranul Remix; 202 cu jobul), score_variant prin evaluator, team_intent prin rularea "
                 "echipei, plan_preview prin planificatorul guvernat cu issue=false (cel mult trei pași; executed_actions este "
                 "mereu 0, publicarea rămâne în Calendar, cu revizorul). Doar editori; un brand pe care contul nu îl vede "
                 "primește 404; planul Free primește codul 402 al ecranului."),
                ("Context (fiecare mesaj): promptul duce ce știe deja AdPilot despre brand, fiecare parte îngrădită ca "
                 "date: o linie KNOWN/UNKNOWN (citirea site-ului cu numărul de produse și moneda, limbile, harta brandului, "
                 "radarul, memoria, conturile conectate; o piesă lipsă e numită împreună cu ecranul care o adună), SITE "
                 "FACTS (produse cu prețuri reale, oferte, poziționare, audiențe, dovezi, obiecții), PROFILE din kitul de "
                 "brand (slogan, descriere, audiență, propuneri de valoare, ton, monedă, piețe), memoria brandului, "
                 "selecția, ultima scanare a radarului și scorecardul, în bugetul de tokeni, în această ordine. Regulile "
                 "interzic să ceară persoanei date deja deținute sau o scanare a unui site deja citit; un card de eroare "
                 "scris de model e aruncat, deci doar motorul ridică erori. Un răspuns eșuat poartă diag, motivul, doar "
                 "pentru administratorul platformei (eliminat pentru orice alt utilizator)."),
                ("Cardul zilnic (faza 4): GET /agent/daily cu brandul întoarce cardul de azi, construit la prima citire și "
                 "păstrat pe brand și pe zi în magazie; fiecare citire recitește semnalele gratuite, deci un pas a "
                 "cărui cauză a dispărut pleacă imediat (nota este apoi rescrisă unde planul o are): cel mult trei pași doar din date deja stocate (ghidul de început, "
                 "vechimea radarului, următoarele șapte zile din calendar, scorecard, soldul de credite; niciodată un apel în "
                 "rețea), fiecare cu ecranul și abilitatea din panou la care duce. În planurile cu agent_daily (Business și "
                 "mai sus) consiliul scrie o notă o singură dată, pe modelul rapid, în limite fixe, ca un cost al casei; o notă "
                 "eșuată păstrează pașii. POST /agent/daily cu brand și op (refresh, done, undo, dismiss, plus step pentru "
                 "bife) este pentru editori; refresh este limitat la trei pe zi pentru fiecare brand și răspunde 429 "
                 "agent_daily_limit peste limită."),
                ("Operatorul poate opri Agentul pentru toate spațiile de lucru scoțând agent din lista uneltelor de "
                 "inteligență; rutele răspund atunci 404 cu codul agent_disabled, iar panoul spune că Agentul este oprit. "
                 "Cererile sunt limitate ca ritm per cont."),
            ],
        },
        "publishing": {
            "title": "Publicare",
            "p": [
                ("Spațiile de lucru își conectează conturile prin OAuth, pe site-ul fiecărei rețele; nu creează "
                 "niciodată o aplicație de dezvoltator. Operatorul platformei înregistrează câte o aplicație pentru "
                 "fiecare rețea și îi setează datele de acces în backend. Tokenurile de acces sunt stocate criptat "
                 "(AES-256-GCM). Doar proprietarul spațiului de lucru poate conecta rețele."),
                ("POST /publish/all acceptă timing \"spaced\" (implicit: următoarele sloturi libere, distanțate, în fereastra generală "
                 "09:00-21:00) sau \"best\": fiecare postare ajunge în fereastra de engagement cea mai bună a rețelei sale, pe ceasul "
                 "publicului (publish/best_times.py: zile și ore locale per rețea dintr-un studiu de engagement din 2026, de ex. "
                 "paginile Facebook marți-joi 9-11, Instagram marți-joi 11-18, LinkedIn marți-joi 9-11), tot la două ore distanță per "
                 "destinație; rezumatul returnează timing. GET /publish/best-times?brand=SLUG&timezone=ZONE listează, per destinație "
                 "utilizabilă, fereastra (zile cu luni = 0, from, to, why, source), următoarea deschidere și primul slot din ea. "
                 "GET /publish/specs conține fold (unde feedul ascunde textul în spatele lui \"mai mult\"), hashtags_best (numărul "
                 "recomandat; Instagram impune cinci pe postare din decembrie 2025, deci mai multe dau avertismentul hashtags_many) și "
                 "weighted (X: linkuri 23, emoji 2, așa cum numără validatorul). Textele pierd caracterele invizibile înainte de "
                 "verificare sau trimitere."),
                ("O postare cu fotografie sau videoclip nu afișează un card de link, așa că linkul site-ului circulă de două ori: în text, în spatele unui scurt îndemn în limba brandului (publish/link_line.py), și ca PRIM COMENTARIU al postării, în spatele textului de pe butonul reclamei sau al unei formule pentru obiectiv (publish/first_comment.py: abonamente → înscrie-te, vânzări → cumpără acum, leaduri → scrie-ne, altfel află mai multe), publicat prin POST ../comments pe postare imediat ce postarea este live. POST /publish și /publish/all primesc cta și objective ale reclamei pentru asta; previzualizarea întoarce first_comment planificat pentru fiecare destinație. Comentariul are nevoie de pages_manage_engagement / instagram_manage_comments (cerute la conectare doar când aplicația Meta a platformei le are acordate, niciodată obligatorii pentru publicare): fără ele postarea pleacă, iar rezultatul ei înregistrează first_comment.ok=false. O postare predată programatorului nativ al Facebook nu primește comentariu."),
                ("POSTAREA CU LINK (publish/link_card.py, format \"link\", doar Facebook): o imagine plus un link se publică prin POST /PAGE-ID/feed ca postare cu link, imaginea fiind imaginea cardului, cu name (titlu), description și un buton call_to_action (tipul din textul butonului reclamei în EN/RO/EL/FR/DE sau din obiectiv: SIGN_UP, SHOP_NOW, SUBSCRIBE, DOWNLOAD, BOOK_TRAVEL, GET_QUOTE, WATCH_MORE, altfel LEARN_MORE); textul nu mai primește linia cu linkul. Facebook acceptă imagine/titlu/descriere personalizate doar când pagina deține linkul (domeniu verificat pentru afacerea paginii în Business Manager); conectorul citește GET /?id=LINK&fields=ownership_permissions, field can_customize_link_posts, înaintea fiecărei postări cu link (pre-scrape-ul cerut de referință), iar planul (previzualizare, memorat o oră per pagină și domeniu) întoarce link_card (domain, name, description, cta_type, verified, format). Planul face mereu dintr-o imagine plus un link o postare cu link, cu link_card.fallback 'photo' (un 'post' cerut) sau 'card' (formatul 'link' cerut) și photo_caption (textul postării foto, cu linia linkului); o preverificare negativă adaugă doar avertismentul domain_unverified cu motivul dat de Facebook. Conectorul întreabă din nou la publicare (un 'nu' îl face să re-scaneze URL-ul o dată, POST /?id=LINK&scrape=true, și să întrebe iar), trimite MEREU întâi cardul personalizat și lasă Facebook să decidă: refuzat cu fallback 'photo' publică POST /PAGE-ID/photos cu photo_caption; refuzat cu fallback 'card' retrimite postarea cu link fără câmpurile personalizate (cardul arată previzualizarea site-ului). Un buton refuzat se reîncearcă fără el. raw.link_card din rezultat spune ce a plecat: format ('link' sau 'post'), custom_picture, verified, button, reason, refused (mesajul Facebook) și note. Instagram nu are postări cu link. GET /publish/connections/CID/link-ownership?brand=SLUG (owner; sau link=URL) este autodiagnoza: cu tokenul Paginii citește GET /me (Pagina drept care publică tokenul), GET /PAGE-ID?fields=business, GET /BUSINESS-ID/owned_domains și ownership_permissions ale nodului URL (cu o rescanare la un nu) și întoarce page, business, domains, owned, reason, errors, un cod diagnosis (ok, unknown, page_mismatch, no_business, domain_not_in_business, page_not_connected, not_owned) și un summary în engleză care numește pasul lipsă."),
                            ("ENGAGEMENT (score/scorecard.py, publish/insights.py, publish/comment_dm.py). GET /publish/scorecard?brand"
                 "=SLUG citește, pentru fiecare destinație utilizabilă și cu tokenul propriu al conexiunii, urmăritorii, po"
                 "stările din ultimele 28 de zile și interacțiunile pe postare (pagină Facebook: followers_count și reacții"
                 "le, comentariile și distribuirile postărilor; Instagram: followers_count, like_count și comments_count; s"
                 "tatisticile YouTube Data API; LinkedIn networkSizes și organizationalEntityShareStatistics; Pinterest use"
                 "r_account analytics; Threads insights; X public_metrics), păstrează citirea o oră (refresh=true citește d"
                 "in nou) și notează fiecare rețea față de reperul ei publicat pentru 2026 (rata de engagement după urmărit"
                 "ori, vizualizări sau afișări; postările pe săptămână față de intervalul recomandat); cardul cântărește en"
                 "gagementul 55, cadența 30, răspândirea 15 și numește următoarea pârghie. O rețea care nu poate fi citită "
                 "răspunde cu reason permission, plan, no_insights, no_token sau error și permisiunea lipsă; PUT /publish/s"
                 "corecard/manual stochează cifre scrise de mână per brand și conexiune, contopite sub cifrele citite din r"
                 "ețea. Automatizările comentariu către mesaj (/publish/dm-flows, colecția dm_flows; preview, /publish/dm-flows/ID/run, PUT, DE"
                 "LETE) urmăresc comentariile postărilor publicate prin AdPilot pe o pagină Facebook sau un cont Instagram "
                 "pentru până la cinci cuvinte-cheie normalizate, publică un răspuns public (prin rotație) și un răspuns pr"
                 "ivat per comentariu (POST /TARGET-ID/messages cu recipient comment_id; un șablon cu buton pe Facebook, lin"
                 "kul în text pe Instagram), interogate de /publish/run-due la fiecare 15 minute, 14 zile per postare, fiec"
                 "are comentariu primind un singur răspuns. Capacitățile per conexiune provin din scopurile înregistrate la"
                 " conectare (pages_read_user_content, pages_manage_engagement, pages_messaging, instagram_manage_comments,"
                 " instagram_manage_messages); o automatizare care întâlnește o eroare de permisiune se oprește singur ca needs_pe"
                 "rmission. Comutatorul de operator META_DM_SCOPES=1 adaugă scopurile de mesagerie la autentificarea Facebo"
                 "ok după ce Meta le-a acordat aplicației."),
],
            "gate_pending": "încă neaprobată",
            "gate_ok": "aprobată",
            "ai_yes": "da",
            "gate": [
                ("O rețea cu un comutator de aprobare a partenerului refuză conexiunile și postările (înainte să se "
                 "rezerve o publicare) până când rețeaua a aprobat aplicația și operatorul a activat acel comutator."),
            ],
            "all_h": "Publicare totală, intervale orare și anulare",
            "all": [
                ("[[res.publishAll]] programează fiecare variantă doar pe conturile conectate ale propriei rețele. "
                 "Prima postare are loc peste cel puțin {lead} minute; apoi cel mult o postare la fiecare "
                 "{spacing} ore pe cont, doar între {win_start} și {win_end} în fusul orar al brandului (sau al "
                 "browserului), cu rețelele decalate cu {stagger} minute. [[pub.undo]] oprește tot ce nu a fost încă "
                 "publicat și eliberează publicările; postările deja publicate sau aflate în curs de trimitere rămân "
                 "și sunt raportate."),
            ],
            "sheet_h": "Fereastra de publicare",
            "sheet": [
                ("[[card.publish]] / [[res.publishMore]] deschide fereastra: destinații, text pentru fiecare rețea, cu "
                 "verificarea lungimii și a hashtagurilor, format (postare, carusel, reel, story, unde rețeaua le "
                 "acceptă), acum sau programat cu fus orar, toate variantele și o verificare prealabilă "
                 "([[pub.check]]) cu previzualizări pentru fiecare rețea."),
            ],
            "sched_h": "Programator și publicări",
            "sched": [
                ("Fiecare destinație înseamnă o postare și o publicare. O publicare se rezervă când postarea este "
                 "programată, în perioada de facturare în care postarea va fi publicată; anularea sau ștergerea "
                 "postării înainte de publicare (inclusiv prin Anulează), precum și o încercare eșuată, eliberează "
                 "rezervarea. Postările "
                 "reținute pentru aprobarea clientului își rețin și publicarea. Mutarea unei postări în calendar "
                 "într-o altă perioadă îi mută și rezervarea, sau este refuzată dacă acea perioadă este plină."),
                ("Erorile temporare și cele de limitare a numărului de cereri sunt reîncercate cu o pauză care se "
                 "dublează, pornind de la 60 de secunde (cel mult o oră), până la {retries} încercări; la o eroare de "
                 "autentificare, postarea se oprește în starea needs_reconnect. O postare întreruptă în timpul "
                 "trimiterii nu este niciodată retrimisă automat, pentru ca o rețea care o are deja să nu o primească "
                 "de două ori. Postările "
                 "Facebook planificate cu {fb_min} minute până la {fb_max_days} de zile înainte sunt predate "
                 "programatorului propriu al Facebook (ADPILOT_FB_NATIVE_SCHEDULE, activ implicit) și revin la "
                 "programatorul AdPilot dacă Facebook le refuză."),
            ],
            "calendar": [
                ("Calendarul de conținut ([[pub.calendar]]) arată fiecare postare pe lună sau pe săptămână, filtrează "
                 "după stare și brand, permite reprogramarea prin tragere și oferă, pentru fiecare postare, "
                 "reîncercare, reprogramare și ștergere."),
            ],
        },
        "clients": {
            "title": "Clienți, aprobări și white-label",
            "p": [
                ("Pe {agency_plans}: spații de lucru pentru clienți (în limita brandurilor), aprobare obligatorie "
                 "stabilită pentru fiecare client, linkuri de revizuire semnate, branding white-label și domenii de "
                 "revizuire proprii ({domains}). Gestionarea lor necesită permisiunea [[perm.clients.manage]]."),
                ("Când un client cere aprobare ([[ag.needsApproval]]), postările pentru brandurile acelui client sunt "
                 "create cu starea awaiting_approval și nu sunt trimise niciodată înainte de aprobare. Un link de "
                 "revizuire este semnat HMAC, valabil între {link_min} oră și {link_max} de zile (implicit "
                 "{link_default_days} zile), poate fi revocat și nu necesită cont; recenzentul poate fixa comentarii "
                 "pe un punct dintr-o imagine sau pe un moment dintr-un video și poate aproba sau cere modificări. "
                 "După aprobare, postările reținute se publică la ora programată. Pagina de revizuire este "
                 "disponibilă în cinci limbi."),
                "[[ag.usageCsv]] exportă creditele, publicările și cheltuielile publicitare pe client și pe lună.",
            ],
        },
        "ads": {
            "title": "Reclame plătite",
            "p": [
                ("Campaniile plătite pot fi lansate pe {paid_networks}. Spațiul de lucru își conectează propriul cont "
                 "de reclame Meta; Meta facturează cheltuielile publicitare în acel cont. O lansare necesită "
                 "permisiunea [[perm.ads.spend]], limite de cheltuieli setate în moneda contului de reclame (pe zi "
                 "pentru fiecare lansare, pe zi pentru toate campaniile, pe lună pentru toate campaniile), fraza de "
                 "confirmare tastată și parola utilizatorului. Fiecare campanie este creată în pauză; activarea cere "
                 "din nou parola și verifică din nou limitele. Atingerea limitei lunare pune în pauză campaniile "
                 "active."),
                ("Gestionarea oboselii reclamelor ([[ag.mode]]) are modurile: oprit, întreabă (variantele noi "
                 "așteaptă aprobarea) sau, pe {auto_plans}, autopilot (înlocuire automată; proprietarul confirmă "
                 "cu parola)."),
            ],
        },
        "plans": {
            "title": "Planuri, credite și facturare",
            "p": [
                ("Alocările planului se reînnoiesc în fiecare perioadă de facturare, iar cele nefolosite expiră; "
                 "planurile anuale se plătesc o dată pe an, cu o alocare lunară (până la {save_pct}% mai puțin decât "
                 "douăsprezece plăți lunare). Creditele și pachetele de publicări cumpărate se reportează. Pe planul "
                 "Gratuit, cele {free_credits} credite se acordă o singură dată, iar cele {free_publishes} publicări "
                 "se reînnoiesc lunar; imaginile create pe planul Gratuit au un filigran imprimat. Prețurile sunt pe "
                 "[pagina de prețuri](/#pricing)."),
            ],
            "trial": ("{trial_plans} includ o perioadă de probă de {trial_days} zile, o singură dată pentru fiecare "
                      "spațiu de lucru și doar dacă acesta nu a avut niciodată un abonament. Este necesar un card; "
                      "dacă la final nu este înregistrat niciunul, perioada de probă este anulată."),
            "ov_h": "Depășiri",
            "ov_on": ("Depășirile sunt oferite. Sunt dezactivate pentru fiecare spațiu de lucru până când proprietarul "
                      "(sau un membru cu permisiunea [[perm.billing.plan]]) le activează în [[bill.nav]], cu un plafon "
                      "lunar între {cap_min} și {cap_max}; peste alocare, unitățile suplimentare se facturează per "
                      "unitate, fără TVA, iar cererile se opresc la atingerea plafonului. Nu sunt niciodată "
                      "disponibile pe planul Gratuit."),
            "ov_off": ("Depășirile nu sunt oferite în prezent: când o alocare este epuizată, imaginile AI, video și "
                       "publicarea se opresc până la perioada următoare sau până la cumpărarea unui pachet, așa că "
                       "unui spațiu de lucru nu i se percepe niciodată mai mult decât planul și pachetele pe care le "
                       "cumpără. Dacă depășirile vor fi oferite mai târziu, rămân dezactivate pentru fiecare spațiu de "
                       "lucru până când proprietarul le activează, întotdeauna cu un plafon lunar între {cap_min} și "
                       "{cap_max}, și niciodată pe planul Gratuit."),
            "vat_h": "Prețuri și TVA",
            "vat": [
                ("Prețurile sunt stabilite în Stripe fără TVA. Pagina publică de prețuri le arată consumatorilor "
                 "totalul cu TVA-ul țării lor (cota din Cipru, {cy_rate}%, când țara nu este cunoscută); firmele pot "
                 "trece la prețurile fără TVA („{biz_toggle}”). La plată, Stripe calculează suma finală din adresa de "
                 "facturare și codul de TVA: un cod de TVA valabil dintr-o altă țară a UE beneficiază de taxare "
                 "inversă, iar firmele din Cipru plătesc TVA de {cy_rate}%. Lista planurilor din secțiunea "
                 "[[bill.nav]] a studioului funcționează la fel: implicit prețuri cu TVA-ul țării detectate, iar "
                 "prețuri fără TVA cu aceeași casetă „{biz_toggle}”."),
                ("Plățile, facturile și portalul de clienți ([[bill.manage]]) sunt gestionate de Stripe; o schimbare "
                 "de plan sau de credite intră în vigoare când webhookul semnat al Stripe confirmă plata."),
            ],
        },
        "api": {
            "title": "API și MCP",
            "p": [
                ("Pe {api_plans}: un API REST sub /api/v1 și un server MCP la /mcp (Streamable HTTP) pentru asistenți "
                 "AI. Cheile se creează în [[ag.apiKeys]] de utilizatorii cu permisiunea [[perm.keys.manage]] (sesiune "
                 "în studio), cu unul sau mai multe domenii de acces ({scopes}); un spațiu de lucru poate avea cel "
                 "mult {max_keys} de chei. O cheie acționează ca utilizatorul care a creat-o, niciodată dincolo de "
                 "permisiunile și accesul la clienți pe care acesta le are în prezent, și nu mai funcționează când "
                 "utilizatorul părăsește spațiul de lucru."),
                ("Cheia se trimite doar în antetul Authorization: Bearer, niciodată într-un URL. Fiecare cheie poate "
                 "face {api_rate} de cereri pe minut; încercările eșuate repetate sunt limitate pentru fiecare IP de "
                 "client."),
            ],
        },
        "security": {
            "title": "Securitate",
            "li": [
                ("Parole: PBKDF2-SHA256 cu {pbkdf2} de iterații și o sare proprie fiecărei parole; cel puțin 8 "
                 "caractere."),
                ("Sesiuni: un token semnat HS256, într-un cookie HttpOnly, SameSite=Lax (Secure prin HTTPS), timp de "
                 "{session_days} zile; [[ops.signOutAll]], schimbarea sau resetarea parolei și schimbarea rolului "
                 "invalidează toate sesiunile mai vechi."),
                ("Autentificare în doi pași: TOTP cu coduri de {mfa_digits} cifre și {recovery} coduri de recuperare "
                 "de unică folosință ([[ops.mfaSetup]]); obligatorie în producție pentru consola administratorului "
                 "platformei."),
                ("Secretele stocate (tokenurile de acces la rețele, cheile proprii ale furnizorilor) sunt criptate cu "
                 "AES-256-GCM; cheile API sunt stocate doar ca hash-uri și sunt afișate o singură dată."),
                ("Cererile făcute de server către URL-uri furnizate de utilizatori trec printr-o protecție SSRF: doar "
                 "adrese publice, conexiunea se face direct la IP-ul verificat (fără DNS rebinding), fiecare "
                 "redirecționare este verificată din nou, cu limite de dimensiune și de timp."),
                ("Paginile trimit un antet Content-Security-Policy cu un nonce de script nou la fiecare răspuns; "
                 "valorile pe care studioul le afișează ca HTML sunt escapate."),
            ],
        },
        "privacy": {
            "title": "Confidențialitate, date și cookie-uri",
            "p": [
                ("Datele spațiilor de lucru sunt stocate de {host_provider} în UE ({host_location}, {host_region}). "
                 "Instrucțiunile și materialele brandului sunt trimise furnizorilor de AI pentru a genera texte, "
                 "imagini și video; unii dintre ei se află în afara UE. Detalii, persoane împuternicite și drepturi: "
                 "[politica de confidențialitate](/privacy)."),
                ("Proprietarul poate exporta spațiul de lucru ([[ops.export]], o arhivă ZIP cu brandurile, campaniile, "
                 "postările și fișierele media) sau îl poate șterge ([[ops.delete]]: parola, cuvântul DELETE și, dacă "
                 "este activ, codul de autentificare în doi pași; membrii, brandurile, fișierele media și conexiunile "
                 "sunt șterse, iar abonamentul este anulat)."),
                ("AdPilot nu setează cookie-uri de urmărire, analiză sau publicitate, deci nu se cere niciun "
                 "consimțământ; o scurtă notificare anunță acest lucru. Ce stochează în browser:"),
            ],
        },
        "legal": {
            "title": "Retragere, raportări și transparență AI",
            "li": [
                ("Retragere (consumatori din UE, 14 zile): butonul „{withdraw_label}” din subsolul fiecărei pagini și "
                 "[[bill.withdraw]] din [[bill.nav]] deschid [pagina de retragere](/withdraw). Dacă consumatorul a "
                 "cerut începerea imediată, partea folosită din perioadă și creditele consumate se rețin, iar restul "
                 "se rambursează; spațiul de lucru trece apoi pe planul Gratuit."),
                ("Conținut ilegal (Regulamentul UE privind serviciile digitale): oricine îl poate raporta, fără cont, "
                 "pe [pagina de raportare](/report)."),
                ("Transparență AI (articolul 50 alineatul (2) din Regulamentul UE privind inteligența artificială): "
                 "reclamele cu o imagine generată de AI, fundalurile generate și fiecare videoclip randat cu filmări "
                 "AI, o imagine generată sau o voce sintetică poartă în metadatele XMP tipul de sursă digitală IPTC: "
                 "trainedAlgorithmicMedia pentru rezultatul brut al modelului (fundaluri, clipuri video generate, "
                 "clipul animat, spoturi cu prezentator) și compositeSynthetic pentru compozițiile cu o parte generată "
                 "(reclame, imagini din studioul foto de produs cu o scenă generată, spoturi asamblate). O imagine sau "
                 "un spot în care nu este nimic generat nu este marcat. Textele generate au o înregistrare de "
                 "proveniență (ai_generated, digitalSourceType, generator, created) în răspunsurile REST și MCP, în "
                 "descărcarea ZIP din studio (copy.csv și provenance.json) și în exportul de date; imaginile din "
                 "studioul foto de produs și videoclipurile randate au aceeași înregistrare în rezultatele jobului, "
                 "iar înregistrarea unui spot cu prezentator conține și deep_fake: true. La publicare se setează "
                 "eticheta proprie a rețelei pentru conținut AI acolo unde API-ul ei oferă una ({ai_label_networks})."),
                ("Etichetă vizibilă (articolul 50 alineatul (4)): obligația de a declara conținutul sintetic realist "
                 "îi revine celui care îl publică. [[kit.aiLabel]] din [[nav.brandkit]] (dezactivată implicit) adaugă "
                 "o etichetă la fiecare text pe care AdPilot îl pune în coada de publicare pentru acel brand, în prima "
                 "limbă a brandului sau cu textul propriu al brandului; cât timp este dezactivată, textele rămân "
                 "neschimbate. Formularul pentru prezentator arată dacă eticheta este activată pentru brandul ales."),
                ("Furnizor: {company}, {email}. Toate detaliile: [informații legale](/legal), "
                 "[termeni și condiții](/terms)."),
            ],
        },
    },
}
