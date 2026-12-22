"""Romanian wording of the legal pages (same structure as en.py)."""

C = {
    "ui": {
        "draft": "Proiect — în curs de verificare juridică de către un avocat.",
        "toc": "Cuprins", "to_confirm": "de confirmat de operator", "and": " și ",
        "unlimited": "nelimitat", "on_request": "ofertă individuală", "once": "{n}, o singură dată",
        "price_fmt": "{net} fără TVA · {gross} cu TVA {rate}% ({country})",
        "plans_caption": ("Prețuri pe lună. TVA afișată pentru {country}; la plată se aplică TVA din țara adresei "
                          "de facturare."),
        "th_plan": "Plan", "th_month": "Facturare lunară", "th_year": "Facturare anuală (pe lună)",
        "th_credits": "Credite pe perioadă", "th_publishes": "Publicări pe perioadă", "th_brands": "Branduri",
        "th_seats": "Utilizatori", "th_byo": "Generări cu cheile proprii pe perioadă",
        "th_item": "Produs", "th_price": "Preț", "th_billing": "Facturare",
        "billing_once": "o singură dată", "billing_month": "lunar, pe unitate",
        "pack_credits": "{n} credite", "pack_publishes": "{n} publicări",
        "extra_brand": "Brand suplimentar", "extra_seat": "Utilizator suplimentar",
        "th_output": "Rezultat", "th_cost": "Credite",
        "w_image": "Imagine, {q}", "w_video": "Video, {q}, la fiecare {s} secunde",
        "w_motion": "Grafică animată (animație pe șablon, fără filmări AI), la fiecare {s} secunde",
        "w_copy": "Text publicitar",
        "q_standard": "standard", "q_premium": "premium", "q_4k": "4K", "q_draft": "schiță",
        "q_economy": "economic", "q_look": "look pentru geamăn (ținută sau decor)",
        "w_broll": "Cadru B-roll într-un clip cu geamăn (5 secunde)", "w_avatar": "Filmare geamăn (fața ta), {q}, la fiecare {s} secunde",
        "w_speech": "Voce geamăn, {q}, la fiecare 1.000 de caractere", "w_clone": "Configurarea vocii geamănului, {q} (o singură dată)",
        "q_cartoon": "stil desen animat", "q_remix": "remix de reclamă statică", "q_clone": "clonă de reclamă video, 720p",
        "q_clone_hd": "clonă de reclamă video, 1080p", "q_restyle": "restilizarea reclamei proprii, 720p",
        "q_restyle_hd": "restilizarea reclamei proprii, 1080p",
        "w_cast_mascot": "Fișă de mascotă a brandului (casting, o singură dată)",
        "w_cast_presenter": "Prezentator generat (casting, o singură dată)",
        "th_network": "Rețea", "th_scopes": "Permisiuni (scopuri OAuth)", "scopes_caption": "Permisiunile solicitate fiecărei rețele",
        "th_provider": "Furnizor", "th_purpose": "Scop", "th_location": "Locație",
        "th_safeguard": "Garanție pentru transferuri",
        "p_hosting": "Găzduire, livrarea conținutului și protecție împotriva atacurilor",
        "p_db": "Baza de date și stocarea fișierelor contului", "p_pay": "Plăți, facturi și calculul TVA",
        "p_mail": "E-mailuri de serviciu", "p_text": "Texte publicitare și analiza site-urilor",
        "p_openai": "Texte publicitare, imagini și voce", "p_google": "Texte publicitare, imagini și video",
        "p_router": "Direcționarea cererilor de text către modele AI", "p_fal": "Imagini și video",
        "p_video": "Video", "p_voice": "Voce", "p_image": "Imagini",
        "loc_us": "SUA", "loc_global": "Rețea mondială (companie din SUA)", "loc_stripe": "UE (Irlanda) și SUA",
        "loc_tbc": "În afara UE (de confirmat)",
        "sg_eu": "Nu este necesară (UE)",
        "sg_dpf": ("Cadrul UE–SUA privind protecția datelor, dacă furnizorul este certificat, altfel clauze "
                   "contractuale standard"),
        "th_name": "Nume", "th_type": "Tip", "th_duration": "Durată", "th_category": "Categorie",
        "t_cookie": "Cookie", "t_local": "Stocare locală", "t_session": "Stocare de sesiune",
        "cat_necessary": "Strict necesar", "cat_functional": "Funcțional (setările dumneavoastră, fără urmărire)",
        "s_session": ("Vă menține autentificat (HttpOnly, SameSite=Lax, Secure prin HTTPS). Se setează la "
                      "autentificare."),
        "s_consent": ("Reține, în timpul înregistrării, că ați acceptat termenii și politica de confidențialitate, "
                      "pentru ca acceptarea să fie înregistrată în noul cont. Se trimite doar paginilor de "
                      "înregistrare."),
        "s_ack": "Reține că ați închis notificarea despre cookie-uri.",
        "s_locale": "Limba aleasă pentru interfață.",
        "s_theme": "Aspectul ales pentru studio (Amurg sau Lumină de zi).",
        "s_rail": "Dacă păstrezi meniul lateral al studioului extins, cu etichete, sau restrâns la pictograme.",
        "s_panel": "Dacă ai lăsat panoul lateral al Agentului deschis sau închis.",
        "s_panel_w": "Lățimea pe care ai dat-o panoului lateral al Agentului pe un ecran de desktop.",
        "s_brand": "Brandul la care ați lucrat ultima dată în studio.",
        "s_ob": "Faptul că ați parcurs sau ați sărit prezentarea studioului.",
        "s_dash_stars": "Campaniile marcate cu stea pe panou. O listă pentru fiecare utilizator autentificat, denumită după ID-ul intern al contului (niciodată după e-mail).",
        "s_dash_pins": "Activitățile fixate pe panou. O listă pentru fiecare utilizator autentificat, denumită după ID-ul intern al contului (niciodată după e-mail).",
        "s_rlang": "Limba unei pagini de revizuire partajate.",
        "s_twin_selection": "Identificatorii geamănului și ai scenariului selectat, pentru a continua după reîncărcarea filei.",
        "s_rname": "Numele pe care îl introduceți pe o pagină de revizuire partajată.",
        "s_rtoken": "Cheia de acces a unui link de revizuire, cât timp pagina este deschisă.",
        "d_days": "{n} zile", "d_minutes": "{n} minute", "d_until_clear": "Până când ștergeți datele browserului",
        "d_tab": "Până când închideți fila",
        "media_keep": "păstrate până când le ștergeți pe ele sau contul",
        "media_days": "șterse automat la {n} zile de la creare sau mai devreme, dacă le ștergeți",
        "overage_on": ("Utilizarea peste alocare se facturează doar dacă titularul contului activează depășirile la "
                       "Facturare, cu un plafon lunar de cheltuieli între {min} € și {max} €; prețurile unitare sunt "
                       "afișate acolo înainte de activare. Implicit, depășirile sunt dezactivate."),
        "overage_off": ("Utilizarea peste alocare nu se facturează niciodată automat: când alocarea s-a epuizat, "
                        "puteți cumpăra un pachet sau schimba planul."),
        "dsa_langs": "engleză și greacă",
    },
    "legal": {
        "intro": [("company",)],
        "sections": [
            ("contact", "Contact", [
                ("E-mail: {email}. Mesajele sunt citite și primesc răspuns de la oameni, nu doar de la sisteme "
                 "automate."),
                "Sediul social: {office}.",
            ]),
            ("dsa", "Puncte de contact conform Regulamentului privind serviciile digitale", [
                ("Pentru autoritățile statelor membre, Comisia Europeană și Comitetul european pentru servicii "
                 "digitale (articolul 11 din Regulamentul (UE) 2022/2065), precum și pentru utilizatorii serviciului "
                 "(articolul 12): {email}. Limbi: {dsa_langs}."),
                "Pentru a semnala conținut pe care îl considerați ilegal, folosiți formularul de la {report}.",
            ]),
            ("disputes", "Reclamațiile consumatorilor și soluționarea litigiilor", [
                ("Reclamațiile pot fi trimise la {email}. Nu suntem obligați și nu ne-am angajat să participăm la "
                 "proceduri în fața unei entități de soluționare alternativă a litigiilor; dacă nu putem soluționa o "
                 "reclamație, vă comunicăm în scris entitatea competentă și dacă vom participa. Platforma UE de "
                 "soluționare online a litigiilor a fost închisă la 20 iulie 2025."),
            ]),
            ("documents", "Documente juridice", [
                ("ul", ["{terms}", "{privacy}", "{cookies}", "{accessibility}", "{withdraw}", "{report}"]),
            ]),
        ],
        "numbered": False,
    },
    "terms": {
        "meta": "Versiunea {terms_version}",
        "sections": [
            ("parties", "Cine suntem și cui se aplică acești termeni", [
                ("Acești termeni și condiții constituie contractul dintre {name}, {legal_form}, nr. de înregistrare "
                 "{reg}, cod de TVA {vat}, sediul social: {office} („noi”), și dumneavoastră, persoana sau "
                 "întreprinderea care își creează un cont AdPilot („dumneavoastră”). Contact: {email}."),
                ("Sunteți consumator dacă sunteți o persoană fizică ce folosește AdPilot în scopuri din afara "
                 "activității sale comerciale, industriale, meșteșugărești sau profesionale. Unele secțiuni oferă "
                 "consumatorilor drepturi suplimentare. Nimic din acești termeni nu limitează drepturile pe care vi "
                 "le conferă dreptul imperativ al protecției consumatorilor."),
                ("Contractul poate fi încheiat în engleză, română, greacă, franceză sau germană; toate versiunile au "
                 "același conținut. Versiunea acceptată este înregistrată în contul dumneavoastră; această pagină "
                 "afișează întotdeauna versiunea în vigoare, pe care o puteți salva sau tipări."),
            ]),
            ("service", "Serviciul", [
                ("AdPilot este un studio de publicitate online. Adăugați un brand prin site-ul său; AdPilot analizează "
                 "site-ul și generează texte publicitare, imagini și video cu ajutorul modelelor AI, vă permite să "
                 "editați rezultatele și să le descărcați sau să le publicați și programați în conturile de rețele "
                 "sociale pe care le conectați."),
                ("AdPilot este un serviciu digital furnizat continuu pe durata planului. Putem îmbunătăți sau "
                 "modifica funcțiile. Păstrăm caracteristicile principale ale unui plan plătit pentru perioada "
                 "plătită și anunțăm din timp modificările care vă dezavantajează (secțiunea „Modificarea acestor "
                 "termeni”)."),
            ]),
            ("account", "Încheierea contractului și contul dumneavoastră", [
                ("ul", [
                    ("Pentru a deschide un cont introduceți adresa de e-mail și o parolă și acceptați acești termeni "
                     "și {privacy}. Înainte de trimitere vă puteți corecta datele în formular. Contractul gratuit se "
                     "încheie la crearea contului."),
                    ("Pentru a cumpăra un plan sau un pachet, alegeți-l la Facturare în {studio}. Sunteți "
                     "redirecționat către pagina de plată a furnizorului nostru Stripe, unde vedeți prețul total cu "
                     "TVA, vă puteți corecta datele și confirmați cu butonul de plată. Contractul cu plată se încheie "
                     "la confirmarea plății. Vă trimitem apoi un e-mail cu detaliile contractului, acești termeni și "
                     "informațiile privind retragerea."),
                    ("Trebuie să aveți cel puțin 18 ani. Dacă acționați pentru o întreprindere, confirmați că o "
                     "puteți angaja."),
                    ("Păstrați datele de autentificare secrete. Titularul contului gestionează membrii și "
                     "drepturile lor, conturile sociale conectate, facturarea și datele contului."),
                ]),
            ]),
            ("plans", "Planuri, credite și publicări", [
                "Planurile și ce includ:",
                ("plans",),
                ("ul", [
                    ("Creditele plătesc generarea la furnizorii noștri de AI. Fiecare plan include credite și "
                     "publicări (postări care apar efectiv într-o rețea) pentru fiecare perioadă de facturare. Planul "
                     "Free include {free_credits} credite o singură dată și {free_publishes} publicări pe perioadă; "
                     "imaginile sale au filigran."),
                    ("Alocarea inclusă se reînnoiește la începutul fiecărei perioade de facturare. Creditele și "
                     "publicările incluse nefolosite nu se reportează."),
                    ("Creditele și publicările cumpărate ca pachete se adaugă în cont, se folosesc după alocarea "
                     "inclusă, nu se resetează la reînnoire și rămân disponibile cât timp există contul."),
                    "{overage}",
                ]),
                "Credite folosite pe rezultat:",
                ("weights",),
                "Pachete și opțiuni suplimentare:",
                ("packs",),
            ]),
            ("prices", "Prețuri, TVA și plată", [
                ("Prețurile noastre sunt stabilite fără TVA. Consumatorii din UE plătesc TVA din țara lor de "
                 "reședință; totalul cu TVA este afișat pe pagina de plată înainte să plătiți și pe factură. "
                 "Clienții persoane juridice cu un cod de TVA valabil din alt stat membru al UE sunt facturați fără "
                 "TVA, prin taxare inversă. TVA este calculată de Stripe Tax pe baza adresei de facturare și a "
                 "codului de TVA."),
                ("Tabelele din această secțiune arată prețul fără TVA și, pentru țara detectată din conexiunea "
                 "dumneavoastră, prețul cu TVA. Suma afișată pe pagina de plată este suma pe care o plătiți."),
                ("Plata se face prin Stripe, cu cardul sau cu altă metodă oferită pe pagina de plată. Datele cardului "
                 "ajung direct la Stripe și nu ajung niciodată pe serverele noastre. Facturile sunt disponibile la "
                 "Facturare."),
            ]),
            ("renewal", "Durată, reînnoire, perioadă de probă și anulare", [
                ("ul", [
                    ("Planurile durează o lună sau un an, după alegere, și se reînnoiesc automat pentru aceeași "
                     "perioadă, la prețul în vigoare atunci, până la anulare. Anunțăm modificările de preț cu cel "
                     "puțin 30 de zile înainte de reînnoirea la care se aplică."),
                    ("Puteți anula oricând la Facturare, cu butonul „Anulează abonamentul” (portalul de client "
                     "Stripe). Planul se încheie apoi la sfârșitul perioadei plătite: păstrați accesul până atunci și "
                     "nu mai sunteți taxat. După aceea, contul continuă cu planul Free."),
                    ("Planurile {trial_plans} pot fi încercate gratuit timp de {trial_days} zile, o singură dată pe "
                     "cont. La început introduceți o metodă de plată; prima plată se încasează la sfârșitul perioadei "
                     "de probă, dacă nu anulați înainte. Dacă la final nu există o metodă de plată, perioada de probă "
                     "se încheie fără costuri."),
                    ("Puteți schimba planul în portalul de client. Înainte să confirmați, portalul afișează diferența "
                     "de preț și momentul în care schimbarea intră în vigoare."),
                ]),
            ]),
            ("withdrawal", "Dreptul de retragere al consumatorilor", [
                ("Dacă sunteți consumator, vă puteți retrage dintr-un contract cu plată în termen de 14 zile, fără "
                 "a indica motivul. O puteți face online cu funcția „{withdraw}” (în subsolul fiecărei pagini și la "
                 "Facturare în studio, confirmată cu butonul „{confirm_label}”), cu formularul-tip de mai jos sau "
                 "cu orice altă declarație clară trimisă la {email}."),
                ("AdPilot este un serviciu digital. Începerea serviciului în perioada de retragere nu vă face să "
                 "pierdeți dreptul de retragere. Dacă vă retrageți după ce ne-ați cerut să începem, plătiți doar "
                 "partea din serviciu furnizată până când ne-ați informat, proporțional cu prețul total: pentru un "
                 "abonament, partea scursă din perioada plătită sau, dacă este mai mare, partea din creditele "
                 "incluse în perioadă pe care le folosiserăți când v-ați retras; pentru un pachet, partea din "
                 "credite sau publicări "
                 "deja folosită. Restul vi-l rambursăm (articolele 14 alineatul (3) și 16 litera (a) din Directiva "
                 "2011/83/UE, astfel cum au fost clarificate de Curtea de Justiție a Uniunii Europene în cauza "
                 "C-234/25)."),
                ("withdrawal",),
                ("Retragerea încheie contractul respectiv: un abonament se anulează imediat, iar contul continuă cu "
                 "planul Free; în cazul unui pachet, unitățile nefolosite sunt eliminate din cont."),
            ]),
            ("own-keys", "Cheile proprii ale furnizorilor de AI", [
                ("În planurile care permit acest lucru, titularul contului poate adăuga chei API ale propriilor "
                 "conturi la furnizori de AI. Generarea cu cheile dumneavoastră nu consumă credite, până la limita "
                 "pe perioadă a planului indicată mai sus; publicarea se scade în continuare din alocarea de "
                 "publicări."),
                ("Încheiați contractul direct cu acel furnizor, îi plătiți tarifele și răspundeți de respectarea "
                 "condițiilor sale. Stocăm cheile criptat, le folosim doar pentru cererile dumneavoastră și nu le mai "
                 "afișăm niciodată integral."),
            ]),
            ("social", "Conturile sociale conectate", [
                ("Când conectați o rețea socială (de exemplu Facebook, Instagram, Threads, LinkedIn, TikTok, YouTube, "
                 "Pinterest, X, Reddit, Snapchat sau Google Business Profile), autorizați AdPilot să publice în "
                 "numele conturilor selectate, conform condițiilor acelei rețele. Vă puteți deconecta oricând. "
                 "Rețelele pot limita, verifica sau respinge postări; nu putem garanta că o rețea acceptă sau "
                 "păstrează o postare."),
            ]),
            ("acceptable-use", "Utilizare acceptabilă, moderare și reclamații", [
                ("Nu puteți folosi AdPilot pentru conținut sau publicitate ilegală ori care încalcă drepturile altora "
                 "— de exemplu publicitate înșelătoare sau agresivă, afirmații ilegale privind sănătatea, finanțele "
                 "sau jocurile de noroc, discurs ilegal de incitare la ură, conținut care sexualizează minori, "
                 "încălcări ale drepturilor de autor, mărcilor, drepturilor de personalitate sau protecției datelor "
                 "— și nici pentru spam, programe malițioase sau încercări de a compromite, supraîncărca sau "
                 "decompila serviciul ori de a accesa datele altui cont."),
                ("Cum moderăm conținutul (articolul 14 din Regulamentul privind serviciile digitale): nu verificăm "
                 "conținutul înainte de publicare. La generare rulează verificări automate: verificările de "
                 "conformitate semnalează afirmațiile reglementate (de exemplu sănătate, finanțe, imobiliare, "
                 "alcool, jocuri de noroc și criptoactive) și adaugă mențiunile pe care le configurați sau pe care "
                 "le impune legea, iar un scor de calitate evaluează fiecare material. Aceste verificări vă "
                 "consiliază; nu elimină conținut. Furnizorii de AI pot refuza cereri conform propriilor politici "
                 "de utilizare."),
                ("Oricine poate semnala conținut pe care îl consideră ilegal prin formularul de la {report}. Tratăm "
                 "notificările fără întârzieri nejustificate, cu diligență și în mod obiectiv, și informăm "
                 "notificatorul și utilizatorul vizat despre decizia noastră. Dacă eliminăm sau blocăm conținut ori "
                 "suspendăm sau închidem un cont, utilizatorul vizat primește o expunere de motive, cu excepția "
                 "cazului în care legea interzice acest lucru."),
                ("Putem suspenda sau închide un cont care încalcă grav sau în mod repetat acești termeni ori legea "
                 "sau care nu plătește — după un avertisment, când acesta este rezonabil, și imediat în cazuri "
                 "urgente, cum ar fi un risc de securitate sau conținut vădit ilegal."),
                ("Puteți depune o reclamație privind o decizie de moderare sau orice alt aspect scriindu-ne la "
                 "{email} în termen de șase luni. Fiecare reclamație este analizată de o persoană și vă răspundem "
                 "în scris."),
            ]),
            ("ai-output", "Rezultate generate de AI", [
                ("Rezultatele sunt produse de modele AI. Pot fi inexacte, pot semăna cu conținut creat pentru alții "
                 "sau pot fi nepotrivite scopului dumneavoastră. Verificați fiecare material înainte de a-l folosi. "
                 "Răspundeți de ceea ce publicați, inclusiv de respectarea legislației privind publicitatea și a "
                 "politicilor fiecărei rețele."),
                ("Materialele cu imagini pe care AdPilot le compune folosind imagini generate de AI poartă marcaje "
                 "lizibile automat care le identifică drept generate de AI (metadate IPTC privind tipul sursei "
                 "digitale și, unde sunt activate, acreditări de conținut C2PA), iar la publicarea în numele "
                 "dumneavoastră setăm etichetele de conținut AI ale rețelelor. Nu eliminați aceste marcaje."),
                ("Dacă publicați imagini, conținut audio sau video care seamănă cu persoane, obiecte, locuri sau "
                 "evenimente reale și ar putea părea în mod fals autentice („deepfake”), trebuie să dezvăluiți că "
                 "au fost generate sau manipulate artificial (articolul 50 alineatul (4) din Regulamentul (UE) "
                 "2024/1689 privind inteligența artificială). Același lucru se aplică textelor generate de AI "
                 "publicate pentru a informa publicul cu privire la chestiuni de interes public, cu excepția cazului "
                 "în care o persoană le-a verificat și își asumă responsabilitatea editorială."),
                "AdPilot nu antrenează modele AI pe conținutul dumneavoastră.",
            ]),
            ("content", "Conținutul dumneavoastră, proprietate intelectuală și licență", [
                ("Păstrați toate drepturile asupra materialelor pe care le furnizați (logo-uri, imagini, texte, "
                 "conținutul site-ului). Pe durata contractului ne acordați o licență neexclusivă de a le găzdui, "
                 "prelucra și transmite și de a genera rezultate pe baza lor, exclusiv pentru a vă furniza "
                 "serviciul."),
                ("În raporturile dintre dumneavoastră și noi, rezultatele generate pentru dumneavoastră vă aparțin: "
                 "în măsura în care deținem drepturi asupra lor, vă acordăm o licență mondială, perpetuă și "
                 "nelimitată de a le folosi, modifica și publica, inclusiv în scop comercial. Dacă rezultatele AI "
                 "sunt protejate de drepturi de autor depinde de legea aplicabilă; nu garantăm acest lucru și nici "
                 "că sunt libere de drepturile terților — verificați rezultatele care seamănă cu mărci, opere sau "
                 "persoane existente."),
                ("Confirmați că dețineți drepturile asupra a tot ceea ce încărcați sau ne cereți să folosim. "
                 "Software-ul, studioul și marca noastră rămân ale noastre."),
            ]),
            ("export", "Exportul datelor și schimbarea furnizorului", [
                ("Titularii de cont pot exporta oricând și gratuit datele contului: o arhivă ZIP cu un fișier JSON "
                 "structurat (data.json) cu spațiul de lucru, brandurile, campaniile, seturile de anunțuri, "
                 "utilizatorii și celelalte înregistrări, plus fișierele media în formatele lor (imagini PNG, video "
                 "MP4). Secretele, cum ar fi tokenurile sociale, cheile API și secretele de autentificare în doi "
                 "pași, nu se exportă. Dacă un cont conține peste {max_media} fișiere media sau {max_media_gb} GB, "
                 "arhiva menționează acest lucru și furnizăm restul la cerere, la {email}."),
                ("Nu percepem taxe de schimbare a furnizorului sau de ieșire (Regulamentul (UE) 2023/2854 privind "
                 "datele). Încheierea unui plan plătit nu șterge nimic: contul continuă cu planul Free, iar datele "
                 "rămân disponibile pentru export până la ștergerea contului. Când titularul șterge contul, datele "
                 "acestuia sunt șterse (a se vedea {privacy}). La cerere, vă ajutăm la transferul datelor exportabile "
                 "către alt furnizor."),
            ]),
            ("liability", "Răspundere", [
                ("Răspundem nelimitat pentru intenție și culpă gravă, pentru vătămarea vieții, integrității corporale "
                 "sau sănătății și oriunde legea imperativă, inclusiv legea privind răspunderea pentru produse, "
                 "prevede acest lucru."),
                ("Pentru culpă ușoară răspundem doar pentru încălcarea obligațiilor contractuale esențiale — cele care "
                 "fac posibilă executarea corespunzătoare și pe care vă puteți baza — și doar pentru prejudiciul "
                 "tipic, previzibil la încheierea contractului. Față de clienții persoane juridice, această "
                 "răspundere este limitată suplimentar, pe an contractual, la sumele plătite în cele douăsprezece "
                 "luni anterioare evenimentului."),
                ("Urmărim o disponibilitate ridicată, dar nu putem garanta un serviciu neîntrerupt; lucrările de "
                 "întreținere și incidentele la furnizorii de găzduire, AI sau rețele pot provoca întreruperi."),
                ("Consumatorii își păstrează toate drepturile legale atunci când serviciul digital nu este conform "
                 "contractului, inclusiv aducerea în conformitate, reducerea prețului sau încetarea contractului "
                 "(Directiva (UE) 2019/770)."),
            ]),
            ("law", "Legea aplicabilă și instanțele competente", [
                ("Acești termeni sunt guvernați de legea Republicii Cipru, cu excluderea normelor sale privind "
                 "conflictul de legi și a Convenției ONU privind contractele de vânzare internațională de mărfuri. "
                 "Dacă sunteți consumator cu reședința în altă țară, beneficiați în continuare de protecția "
                 "dispozițiilor imperative ale legii țării de reședință (articolul 6 din Regulamentul (CE) nr. "
                 "593/2008, Roma I)."),
                ("Consumatorii pot introduce acțiuni la instanțele din țara de reședință sau din Cipru; noi putem "
                 "acționa un consumator în judecată doar la instanțele din țara sa de reședință (articolele 17 și 18 "
                 "din Regulamentul (UE) nr. 1215/2012, Bruxelles I bis). Pentru clienții persoane juridice, "
                 "instanțele Republicii Cipru au competență exclusivă."),
            ]),
            ("complaints", "Reclamații și soluționarea alternativă a litigiilor", [
                "Vă rugăm să trimiteți reclamațiile la {email}. Confirmăm primirea și răspundem în scris.",
                ("Nu suntem obligați și nu ne-am angajat să participăm la proceduri în fața unei entități de "
                 "soluționare alternativă a litigiilor. Dacă nu putem soluționa o reclamație împreună, vă comunicăm "
                 "pe un suport durabil entitatea competentă și dacă vom participa. Platforma UE de soluționare "
                 "online a litigiilor a fost închisă la 20 iulie 2025."),
            ]),
            ("changes", "Modificarea acestor termeni", [
                ("Putem modifica acești termeni din motive întemeiate, cum ar fi noi cerințe legale, funcții noi sau "
                 "nevoi de securitate. Informăm titularii de cont prin e-mail cu cel puțin 30 de zile înainte de "
                 "intrarea în vigoare a unei modificări și o descriem. Dacă nu sunteți de acord, puteți anula înainte "
                 "ca modificarea să se aplice; perioadele plătite deja începute continuă conform termenilor "
                 "anteriori."),
            ]),
            ("final", "Dispoziții finale", [
                ("Dacă o prevedere a acestor termeni este nulă, restul rămâne în vigoare. Datele noastre de contact "
                 "se află pe pagina {legal}."),
            ]),
        ],
    },
    "privacy": {
        "meta": "Versiunea {privacy_version}",
        "sections": [
            ("controller", "Operatorul și datele de contact", [
                ("{name}, {legal_form}, nr. de înregistrare {reg}, sediul social: {office}, este operatorul datelor "
                 "cu caracter personal descrise în această politică. Pentru orice întrebare privind protecția "
                 "datelor, inclusiv exercitarea drepturilor dumneavoastră, scrieți-ne la {email}."),
            ]),
            ("data", "Ce date prelucrăm", [
                ("ul", [
                    ("Date de cont: adresa de e-mail, numele, dacă îl indicați, un hash cu sare al parolei, contul, "
                     "rolul și drepturile, dovada acceptării termenilor și a acestei politici, precum și setările de "
                     "autentificare în doi pași, dacă o activați."),
                    ("Date despre brand și conținut: site-urile pe care le adăugați, detaliile de brand extrase din "
                     "acestea, materialele încărcate și textele, imaginile și videoclipurile pe care le generați, "
                     "editați, programați sau publicați."),
                    ("Conturi sociale conectate: tokenurile de acces și identificatorii pe care ni-i transmite rețeaua "
                     "la conectare (detalii pentru Facebook și Instagram mai jos)."),
                    ("Date de facturare: planul, starea abonamentului, facturile, plățile, rambursările și codul de "
                     "TVA, dacă îl indicați. Datele cardului sunt gestionate de Stripe și nu ajung niciodată pe "
                     "serverele noastre."),
                    ("Comunicări: e-mailurile pe care ni le trimiteți, declarațiile de retragere, notificările privind "
                     "conținut ilegal și reclamațiile, cu data și ora la care au fost făcute."),
                    ("Date tehnice: adresa IP, tipul browserului și jurnalele cererilor (metodă, cale, stare și durată "
                     "— niciodată parametrii din URL), folosite pentru securitate, limitarea cererilor și depanare."),
                    ("Linkuri de revizuire: numele pe care o persoană care revizuiește îl introduce pe o pagină de "
                     "revizuire partajată și comentariile sale."),
                ]),
            ]),
            ("purposes", "Scopuri și temeiuri juridice", [
                ("ul", [
                    ("Furnizarea serviciului, a contului și executarea contractului, inclusiv e-mailurile de serviciu, "
                     "cum ar fi confirmările, codurile de verificare și notificările privind perioada de probă sau "
                     "plățile — articolul 6 alineatul (1) litera (b) din RGPD (contract)."),
                    ("Plăți, facturi, TVA și contabilitate — articolul 6 alineatul (1) literele (b) și (c) din RGPD "
                     "(contract și obligații legale fiscale și contabile)."),
                    ("Tratarea declarațiilor de retragere, a reclamațiilor și a notificărilor privind conținut ilegal "
                     "— articolul 6 alineatul (1) litera (c) din RGPD (obligații din dreptul consumatorului și din "
                     "Regulamentul privind serviciile digitale)."),
                    ("Securitate, prevenirea abuzurilor și a fraudei, limitarea cererilor și jurnale — articolul 6 "
                     "alineatul (1) litera (f) din RGPD (interesul nostru legitim pentru un serviciu sigur și "
                     "fiabil)."),
                    ("Nu trimitem e-mailuri de marketing fără consimțământul dumneavoastră (articolul 6 alineatul (1) "
                     "litera (a) din RGPD), pe care îl puteți retrage oricând."),
                ]),
                ("Adresa de e-mail și o parolă sunt necesare pentru încheierea contractului; fără ele nu putem "
                 "furniza serviciul. Nu luăm decizii cu efecte juridice sau cu efecte similare semnificative bazate "
                 "exclusiv pe prelucrarea automată."),
            ]),
            ("meta", "Datele de pe Facebook și Instagram", [
                ("Când conectați Facebook sau Instagram, primim prin Facebook Login un token de acces pentru fiecare "
                 "pagină de Facebook aleasă și pentru contul profesional de Instagram asociat, ID-urile, numele și "
                 "numele de utilizator ale paginii și ale contului de Instagram, permisiunile acordate și ID-ul "
                 "dumneavoastră de utilizator Facebook specific aplicației. Nu primim parola de Facebook."),
                ("Folosim tokenurile doar pentru ceea ce ne cereți în AdPilot: listarea paginilor și conturilor de "
                 "Instagram în numele cărora puteți publica, publicarea sau programarea postărilor create, citirea ID-"
                 "ului și a linkului postării, verificarea conexiunii și ștergerea unei postări când o anulați. "
                 "Solicităm pages_show_list, pages_manage_posts, pages_read_engagement, business_management, "
                 "instagram_basic și instagram_content_publish doar în aceste scopuri. Nu vindem aceste date și nu "
                 "le folosim pentru profiluri publicitare."),
                ("Tokenurile sunt criptate în repaus (AES-256-GCM), nu sunt afișate niciodată în browser și nu sunt "
                 "scrise niciodată în jurnale."),
            ]),
            ("ads", "Datele privind publicitatea plătită (Meta Ads)", [
                ("Dacă proprietarul contului conectează un cont publicitar Meta pentru campanii plătite (o conexiune "
                 "separată de cea pentru publicare), primim prin Facebook Login un token de acces cu permisiunile "
                 "{ads_scopes}, precum și listele conturilor publicitare (ID, nume, monedă, stare, fus orar), ale "
                 "paginilor de Facebook (cu contul de Instagram asociat) și ale pixelilor la care are acces tokenul. "
                 "Alegeți apoi contul publicitar, pagina și pixelul pe care le folosește AdPilot."),
                ("Folosim această conexiune doar pentru ceea ce ne cereți: crearea, pornirea, întreruperea și "
                 "încheierea campaniilor pe care le lansați din AdPilot, în limita bugetului și a plafonului lunar de "
                 "cheltuieli stabilite de dumneavoastră. Pentru fiecare campanie lansată citim indicatorii raportați "
                 "de Meta pentru fiecare anunț și zi — afișări, acoperire, frecvență, clicuri, cheltuieli, conversii "
                 "și venituri — pentru a vă arăta rapoarte, a întrerupe campaniile când plafonul lunar de cheltuieli "
                 "este atins și a detecta anunțurile ale căror rezultate scad (oboseala anunțurilor). Acești "
                 "indicatori sunt statistici despre campaniile dumneavoastră; nu primim date despre persoanele care "
                 "au văzut anunțurile."),
                ("Temei juridic: articolul 6 alineatul (1) litera (b) din RGPD (contractul). Tokenul este criptat în "
                 "repaus (AES-256-GCM) și nu este afișat niciodată în browser. Deconectarea contului publicitar "
                 "șterge conexiunea și tokenul; indicatorii campaniilor rămân în contul dumneavoastră și sunt șterși "
                 "odată cu acesta."),
            ]),
            ("scopes", "Permisiunile solicitate fiecărei rețele", [
                ("Când conectați o rețea, AdPilot solicită doar permisiunile enumerate aici și le folosește doar în "
                 "scopurile descrise mai sus: listarea conturilor în numele cărora puteți publica, publicarea sau "
                 "programarea postărilor, citirea ID-ului și a linkului acestora, verificarea conexiunii și "
                 "ștergerea unei postări pe care o anulați."),
                ("scopes",),
            ]),
            ("recipients", "Destinatari și persoane împuternicite", [
                ("Acești furnizori de servicii prelucrează date cu caracter personal în numele nostru, conform "
                 "instrucțiunilor noastre (articolul 28 din RGPD). Furnizorii de AI primesc conținutul cererilor de "
                 "generare (de exemplu detaliile de brand, textele și imaginile implicate) doar atunci când cereți o "
                 "generare."),
                ("processors",),
                ("Rețelele sociale pe care le conectați primesc conținutul pe care îl publicați acolo și acționează "
                 "ca operatori separați, conform propriilor condiții. Când folosiți analiza concurenței, trimitem "
                 "termeni de căutare (cum ar fi nume de branduri) către biblioteca publică de anunțuri a Meta; "
                 "rezultatele sunt date publicitare publice. Divulgăm date autorităților doar când legea o impune."),
            ]),
            ("transfers", "Transferuri în afara UE", [
                ("Baza de date și fișierele contului dumneavoastră sunt găzduite de {hosting}. Mai mulți furnizori "
                 "din lista de mai sus au sediul în SUA sau prelucrează date în afara Spațiului Economic European. "
                 "Aceste transferuri se bazează pe Cadrul UE–SUA privind protecția datelor, dacă destinatarul este "
                 "certificat, altfel pe clauzele contractuale standard ale Comisiei Europene (articolul 46 alineatul "
                 "(2) litera (c) din RGPD). Puteți solicita o copie a garanțiilor la {email}."),
            ]),
            ("retention", "Cât timp păstrăm datele", [
                ("ul", [
                    "Date de cont: până la ștergerea contului.",
                    "Conținut de brand, materiale și fișiere media: {media_retention}.",
                    "Tokenurile conexiunilor sociale: până când deconectați contul sau ștergeți contul AdPilot.",
                    ("Sesiunea de autentificare: cookie-ul de sesiune expiră după perioada indicată în lista de "
                     "cookie-uri de mai jos."),
                    "Acceptarea termenilor și a acestei politici: păstrată în cont, ca dovadă.",
                    "Evidențe de facturare: pe perioadele cerute de legislația fiscală și contabilă din Cipru ({to_confirm}).",
                    ("Declarații de retragere, reclamații și notificări privind conținut ilegal: cât este necesar "
                     "pentru a dovedi modul de soluționare, cel mult până la prescrierea pretențiilor ({to_confirm})."),
                    "Jurnalele serverului: păstrate de furnizorul de găzduire pentru o perioadă scurtă ({to_confirm}).",
                    ("Codurile și linkurile de unică folosință (înregistrare, resetarea parolei, confirmarea "
                     "retragerii) expiră după scurt timp și sunt apoi eliminate."),
                    ("După ștergerea unui cont păstrăm doar o înregistrare de audit cu un hash unidirecțional al "
                     "identificatorului contului și data — fără date cu caracter personal."),
                ]),
            ]),
            ("rights", "Drepturile dumneavoastră", [
                ("Aveți dreptul de acces, rectificare, ștergere, restricționare a prelucrării și portabilitate a "
                 "datelor, precum și dreptul de a vă opune prelucrării bazate pe interese legitime (articolele 15-21 "
                 "din RGPD). Când prelucrarea se bazează pe consimțământ, îl puteți retrage oricând, cu efect pentru "
                 "viitor. Scrieți-ne la {email}; răspundem în termen de o lună."),
                ("Puteți depune și o plângere la o autoritate de supraveghere, în special în țara de reședință sau "
                 "în Cipru: Comisarul pentru protecția datelor cu caracter personal, {authority}."),
            ]),
            ("deletion", "Ștergerea datelor", [
                ("ul", [
                    "În AdPilot, deconectarea unui cont social îl elimină imediat, împreună cu tokenul său.",
                    ("Din Facebook: eliminați AdPilot din Setări → Aplicații și site-uri web. Facebook ne informează, "
                     "iar noi ștergem automat datele conexiunii legate de contul dumneavoastră de Facebook (apelul de "
                     "ștergere a datelor /meta/data-deletion); primiți un cod de confirmare și puteți verifica "
                     "starea la /meta/data-deletion/status."),
                    ("Titularul poate șterge întregul cont din setările studioului, după confirmarea cu parola. Un "
                     "abonament activ este mai întâi anulat, apoi datele, fișierele media, conexiunile și utilizatorii "
                     "contului sunt șterși."),
                    "Prin e-mail: scrieți-ne la {email} și vă ștergem contul cu tot conținutul său.",
                ]),
            ]),
            ("roles", "Conținutul brandului: operator și persoană împuternicită", [
                ("Pentru datele cu caracter personal conținute în materialele și conținutul pe care le încărcați sau "
                 "le creați pentru brandurile dumneavoastră (de exemplu fotografii cu persoane sau nume de clienți "
                 "în texte), dumneavoastră sunteți operatorul, iar noi le prelucrăm în numele dumneavoastră, ca "
                 "persoană împuternicită. La cerere, la {email}, vă oferim un acord de prelucrare a datelor conform "
                 "articolului 28 din RGPD."),
            ]),
            ("cookies", "Cookie-uri și stocare locală", [
                ("Folosim doar cookie-uri și stocare în browser strict necesare serviciului sau care rețin propriile "
                 "dumneavoastră setări — fără analiză, publicitate sau urmărire. Detalii pe pagina {cookies}:"),
                ("storage",),
            ]),
            ("security", "Securitate", [
                ("Criptare în tranzit; secrete precum tokenurile și cheile API criptate în repaus; separarea strictă "
                 "a datelor fiecărui cont; acces pe bază de roluri; și linkuri semnate, cu expirare, pentru fișierele "
                 "media descărcate de rețelele sociale."),
            ]),
            ("children", "Copii", [
                "AdPilot nu este destinat persoanelor sub 18 ani; trebuie să aveți cel puțin 18 ani pentru a deschide un cont.",
            ]),
            ("changes", "Modificarea acestei politici", [
                ("Publicăm modificările pe această pagină. Informăm titularii de cont prin e-mail despre modificările "
                 "importante înainte de intrarea lor în vigoare."),
            ]),
        ],
    },
    "cookies": {
        "intro": [
            ("Folosim în browserul dumneavoastră doar stocarea strict necesară pentru a furniza serviciul solicitat "
             "sau pentru a reține propriile setări. Nu există cookie-uri de analiză, publicitate sau urmărire și "
             "nici scripturi terțe pe paginile noastre, de aceea nu cerem consimțământ pentru cookie-uri "
             "(articolul 5 alineatul (3) din Directiva 2002/58/CE)."),
        ],
        "sections": [
            ("list", "Ce stocăm", [("storage",)]),
            ("stripe", "Plăți", [
                ("Când plătiți, folosiți pagina de plată și portalul de client Stripe, pe site-ul Stripe. Stripe "
                 "setează acolo propriile cookie-uri pentru procesarea plăților și prevenirea fraudei, conform "
                 "propriei politici privind cookie-urile."),
            ]),
            ("control", "Cum le ștergeți", [
                ("Deconectarea șterge cookie-ul de sesiune. Puteți șterge oricând toate cookie-urile și datele stocate "
                 "pentru acest site din setările browserului; va trebui apoi să vă autentificați din nou, iar setările "
                 "interfeței revin la valorile implicite."),
                "Mai multe despre modul în care tratăm datele cu caracter personal: {privacy}.",
            ]),
        ],
        "numbered": False,
    },
    "accessibility": {
        "meta": "Întocmită la {a11y_date}",
        "sections": [
            ("commitment", "Obiectivul nostru", [
                ("Ne dorim ca oricine să poată folosi AdPilot — paginile publice, înregistrarea, studioul, facturarea "
                 "și formularele de retragere și de notificare. Urmărim să respectăm Ghidul de accesibilitate a "
                 "conținutului web (WCAG) 2.1, nivelul AA, la care face trimitere standardul european EN 301 549."),
            ]),
            ("measures", "Ce facem", [
                ("ul", [
                    ("HTML semantic cu titluri, repere, câmpuri de formular etichetate și un link „Salt la "
                     "conținut”."),
                    ("Elementele interactive sunt concepute pentru a fi accesibile de la tastatură și au un indicator "
                     "de focalizare vizibil."),
                    ("Textele și comenzile sunt concepute cu un contrast suficient; animațiile respectă opțiunea "
                     "„reducerea mișcării”."),
                    "Paginile se adaptează ecranelor mici, până la lățimea unui telefon, și măririi textului.",
                    "Limba fiecărei pagini este declarată, iar paginile sunt disponibile în cinci limbi.",
                    "Formularele funcționează, unde este posibil, fără JavaScript și anunță erorile în text.",
                ]),
            ]),
            ("limits", "Limitări cunoscute", [
                ("ul", [
                    ("Nu a fost efectuat încă un audit independent de accesibilitate; această declarație este o "
                     "autoevaluare."),
                    ("Unele părți ale editorului din studio (aranjarea vizuală a materialelor) s-ar putea să nu poată "
                     "fi folosite pe deplin cu tastatura sau cu un cititor de ecran."),
                    ("Imaginile și videoclipurile generate de AI nu primesc automat texte alternative sau subtitrări; "
                     "vă rugăm să le adăugați înainte de publicare."),
                    ("Paginile de plată și paginile de autentificare ale rețelelor sociale sunt furnizate de terți și "
                     "nu se află sub controlul nostru."),
                ]),
            ]),
            ("feedback", "Feedback și contact", [
                ("Dacă ceva este greu de folosit sau aveți nevoie de conținut în alt format, scrieți-ne la {email}. "
                 "Vă răspundem și căutăm o soluție, inclusiv furnizarea informațiilor într-un format accesibil."),
            ]),
        ],
        "numbered": False,
    },
}
