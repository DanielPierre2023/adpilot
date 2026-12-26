"""Dokumentation (``GET /docs``), Deutsch (Sie-Form).

Auszeichnung: ``{fact}``, ein Studio-Label-Schlüssel in doppelten eckigen Klammern und
``[Text](/pfad)`` (siehe :mod:`adpilot.kb`). Dieselben Schlüssel und dieselbe Anzahl von
Einträgen in jeder Liste wie :mod:`adpilot.docs_page.en`. Produktnamen (AdPilot, Stripe,
Meta, Instagram …), Code-Bezeichner, Routen und Namen von Umgebungsvariablen bleiben
unverändert; die Begriffe folgen dem Studio und dem Hilfe-Center
(:mod:`adpilot.help_center.de`).
"""

C = {
    "ui": {
        "title": "Dokumentation",
        "description": ("Technische Dokumentation zu AdPilot: Konten und Rollen, der Ablauf beim Erstellen, Netzwerke "
                        "für Veröffentlichungen und die Planung, Freigaben, bezahlte Anzeigen, Tarife und Abrechnung, "
                        "die REST-API und der MCP-Server, Sicherheit und Datenschutz."),
        "kick": "Dokumentation",
        "lead": ("So funktioniert AdPilot – für Administratoren und Entwickler. Zahlen, Listen und Limits auf dieser "
                 "Seite stammen direkt aus dem Code, der sie durchsetzt."),
        "toc": "Inhalt",
        "nav_label": "Abschnitte der Dokumentation",
        "nav_home": "Startseite", "nav_help": "Hilfe-Center", "nav_pricing": "Preise", "nav_studio": "Studio öffnen",
        "lang_label": "Sprache",
        "skip": "Zum Inhalt springen",
        "top": "Nach oben",
    },
    # Tabellentitel (zugleich der zugängliche Name des Scrollbereichs) und Spaltenköpfe
    "tables": {
        "roles": {"caption": "Rollen", "cols": ["Rolle", "Bezeichnung im Studio", "Darf"]},
        "perms": {"caption": "Berechtigungen", "cols": ["Berechtigung", "Bezeichnung im Studio", "Ermöglicht"]},
        "networks": {"caption": "Netzwerke für Veröffentlichungen",
                     "cols": ["Netzwerk", "Veröffentlicht auf", "Formate", "OAuth-Scopes", "Partnerfreigabe",
                              "KI-Kennzeichnung"]},
        "statuses": {"caption": "Status von Beiträgen", "cols": ["Status", "Bezeichnung im Studio", "Bedeutung"]},
        "rest": {"caption": "REST-Endpunkte", "cols": ["Endpunkt", "Bereich", "Zweck"]},
        "mcp": {"caption": "MCP-Werkzeuge", "cols": ["Werkzeug", "Bereich", "Zweck"]},
        "keys": {"caption": "Schlüsselverwaltung (Studio-Sitzung)", "cols": ["Endpunkt", "Berechtigung", "Zweck"]},
    },
    # was jede Rolle darf (Rollenschlüssel: auth.ROLES)
    "roles": {
        "owner": "Alle Berechtigungen im Arbeitsbereich.",
        "member": "Kann Daten ändern, beschränkt auf die ausdrücklich vergebenen Berechtigungen.",
        "viewer": "Nur Lesezugriff: Schreibende Endpunkte erfordern mindestens die Stufe Mitglied.",
    },
    # was jede Berechtigung ermöglicht (Schlüssel: auth.PERMISSIONS)
    "perms": {
        "campaigns.manage": ("Kampagnen, Marken und Creatives generieren und bearbeiten; Beiträge planen und "
                             "veröffentlichen."),
        "campaigns.view": "Kampagnen und Creatives ansehen.",
        "tokens.add": "Credit-Pakete und Zusatzoptionen kaufen.",
        "billing.plan": ("Tarif wechseln, kündigen oder widerrufen; Mehrverbrauch ein- oder ausschalten, sofern "
                         "angeboten."),
        "members.manage": ("Mitglieder einladen, hinzufügen und entfernen und ihre Berechtigungen ändern (nur der "
                           "Inhaber vergibt diese Berechtigung)."),
        "keys.manage": "API-Schlüssel erstellen und widerrufen; eigene Schlüssel für KI-Anbieter (Engines) hinterlegen.",
        "ads.spend": ("Werbekonten verbinden, Ausgabenlimits festlegen, bezahlte Kampagnen starten und "
                      "aktivieren."),
        "clients.manage": "Kundenbereiche, Freigaben, Prüf-Links und White-Label-Einstellungen.",
    },
    # was jeder Beitragsstatus bedeutet (Schlüssel: publish.scheduler.STATUSES)
    "statuses": {
        "pending": "Angelegt, wartet auf den geplanten Zeitpunkt.",
        "scheduled": "Im Planer von AdPilot eingeplant.",
        "retrying": "Vorübergehender Fehler; der nächste Versuch ist eingeplant.",
        "processing": "Das Netzwerk verarbeitet die Medien noch (Instagram-Container).",
        "publishing": "Wird gerade gesendet.",
        "posted": "Im Netzwerk online.",
        "scheduled_remote": "An den eigenen Planer von Facebook übergeben.",
        "failed": ("Dauerhafter Fehler, keine Versuche mehr übrig oder während des Sendens unterbrochen (prüfen und "
                   "erneut versuchen)."),
        "needs_reconnect": "Das Netzwerk hat das Zugriffstoken abgelehnt; verbinden Sie das Konto neu.",
        "awaiting_approval": "Zurückgehalten, bis der Kunde freigibt.",
        "canceled": "Storniert, bevor der Beitrag online ging.",
    },
    # was jede REST-Route bzw. jedes MCP-Werkzeug tut (Schlüssel: die Servicefunktion in api/agency_api.py)
    "api": {
        "list_brands": "Die Marken, die der Schlüssel nutzen darf.",
        "create_campaign_kit": ("Startet die Generierung eines Kampagnen-Kits (Texte und Bilder) für eine Marke; "
                                "liefert einen Job (202)."),
        "get_job": "Status und Ergebnis eines Kampagnen-Kit-Jobs.",
        "list_localizations": "Bis zu 30 freigegebene Videoübersetzungen für eine Marke auflisten. Den Markenslug im Parameter brand übergeben. Die Ergebnisse enthalten nur Metadaten.",
        "list_creatives": "Neueste Creatives (Texte und Bild-URLs), optional für eine Marke.",
        "request_approval": "Bittet den Kunden um Freigabe; liefert die Freigabe und einen signierten Prüf-Link.",
        "schedule_post": ("Plant einen organischen Beitrag (zurückgehalten, wenn der Kunde eine Freigabe "
                          "verlangt)."),
    },
    # Routen der Schlüsselverwaltung, nach HTTP-Methode
    "keys": {
        "GET": "Schlüssel und Bereiche auflisten.",
        "POST": "Einen Schlüssel erstellen (der geheime Wert wird nur einmal angezeigt).",
        "DELETE": "Einen Schlüssel widerrufen.",
    },
    # wohin eine Netzwerkverbindung veröffentlicht (Schlüssel: der Netzwerkschlüssel)
    "targets": {
        "meta": "Facebook-Seite, professionelles Instagram-Konto",
        "linkedin": "Unternehmensseite",
        "tiktok": "Creator-Konto",
        "x": "Profil",
        "pinterest": "Pinnwand",
        "youtube": "Kanal",
        "threads": "Profil",
        "google_business": "Unternehmensstandort",
        "reddit": "Profil",
        "snapchat": "Öffentliches Profil",
    },
    # Beitragsformate (Schlüssel: kb.FORMATS)
    "formats": {"image": "Bild", "video": "Video", "carousel": "Karussell", "story": "Story", "reel": "Reel"},
    "sections": {
        "overview": {
            "title": "Überblick",
            "p": [
                ("AdPilot ist ein mandantenfähiges KI-Werbestudio: Ein Arbeitsbereich fügt eine Marke über die Adresse "
                 "ihrer Website hinzu, AdPilot liest die Website, speichert ein Markenkit und generiert Anzeigentexte, "
                 "Bilder und Videos, die sich bearbeiten, herunterladen, planen und in den verbundenen sozialen "
                 "Netzwerken veröffentlichen lassen."),
                ("Der Dienst ist eine FastAPI-Anwendung, die in Cloudflare Containers hinter Cloudflare Workers läuft; "
                 "die Daten der Arbeitsbereiche speichert {host_provider} in der EU ({host_location}, {host_region}). "
                 "Für die Generierung von Text, Bildern und Video werden mehrere KI-Anbieter mit automatischem Failover "
                 "genutzt; einige davon verarbeiten Daten außerhalb der EU (siehe [Datenschutz](/privacy))."),
                ("Diese Seite beschreibt, was der Code tut. Schritt-für-Schritt-Anleitungen in fünf Sprachen finden "
                 "Sie im [Hilfe-Center](/help)."),
            ],
        },
        "accounts": {
            "title": "Konten und Arbeitsbereiche",
            "p": [
                ("Das allererste Konto einer neuen Installation wird zum Plattform-Administrator (dem Betreiber). Ist "
                 "ADPILOT_SETUP_TOKEN gesetzt, muss diese erste Registrierung das Token vorlegen. Der "
                 "Plattform-Administrator hat kein Abonnement und ist der einzige Nutzer, der /admin öffnen kann; in "
                 "der Produktion verlangt die Admin-Konsole zusätzlich eine Sitzung mit bestandener "
                 "Zwei-Faktor-Anmeldung (ADPILOT_REQUIRE_ADMIN_MFA kann dies übersteuern)."),
                ("Jede spätere Registrierung legt einen neuen, eigenständigen Arbeitsbereich im Tarif Free an, dessen "
                 "Inhaber der neue Nutzer ist. Die öffentliche Registrierung lässt sich mit ADPILOT_OPEN_SIGNUP=false "
                 "schließen. Passwörter brauchen mindestens 8 Zeichen, und die Zustimmung zu den AGB und zur "
                 "Datenschutzerklärung wird mit dem Konto gespeichert."),
                ("Kolleginnen und Kollegen treten einem bestehenden Arbeitsbereich nur per Einladung bei (Rolle "
                 "Mitglied oder Betrachter; der Link ist {invite_days} Tage gültig, und offene Einladungen werden auf "
                 "das Platzlimit angerechnet) oder werden von jemandem mit der Berechtigung [[perm.members.manage]] "
                 "hinzugefügt. Eine E-Mail-Adresse, zu der bereits ein Login gehört, kann nicht in einen anderen Arbeitsbereich "
                 "eingeladen werden."),
                ("Im Tarif Free muss die E-Mail-Adresse unter Umständen vor der ersten Generierung mit einem "
                 "{code_digits}-stelligen Code bestätigt werden ({code_min} Minuten gültig). Links zum Zurücksetzen des "
                 "Passworts sind {reset_min} Minuten gültig."),
            ],
        },
        "roles": {
            "title": "Rollen und Berechtigungen",
            "p": [
                ("Ein Arbeitsbereich kennt {roles} Rollenwerte; editor ist ein Altwert, der wie Mitglied behandelt "
                 "wird. Inhaber haben alle Berechtigungen, alle anderen Nutzer nur die, die für sie angehakt sind. "
                 "Niemand kann eine Berechtigung vergeben, die er selbst nicht hat, oder die eigenen ändern; nur der "
                 "Inhaber vergibt [[perm.members.manage]], und jede Änderung wird im Audit-Protokoll des "
                 "Arbeitsbereichs festgehalten."),
            ],
        },
        "create": {
            "title": "Erstellen: Kampagnen, Editor, Video, Intelligence",
            "p": [
                ("Hinter jeder Generierung sitzt der Kreativrat von AdPilot: ein Markenstratege, ein Marketingstratege, ein SEO- und GEO-Spezialist, ein Spezialist für soziale Netzwerke und Viralität, ein Spezialist für Mediabudgets, ein Chef-Texter, ein Markt- und Wettbewerbsanalyst, ein muttersprachlicher Linguist für jede angebotene Sprache, ein Art Director und Fotograf, ein Regisseur, ein Comedy-Autor und Charakterdesigner, ein Presenter-Coach und ein kreatives Prüfgremium. Sie teilen eine Messlatte — nichts Gewöhnliches, eine Geschichte mit Erleichterung, konkret und wahr, muttersprachlich in der Zielsprache, passend zum Netzwerk — und das Prüfgremium schreibt alles um, was eine kompetente menschliche Agentur hätte schreiben können."),
                ("Der Ablauf mit zwei Klicks ([[nav.studio]] → [[qc.urlLabel]] → [[qc.go]]) liest die Website, "
                 "speichert die Marke oder verwendet sie wieder und generiert die Kampagne. Standardwerte: das aus der "
                 "Website abgeleitete Ziel, bis zu zwei verbundene Netzwerke (Meta, wenn keines verbunden ist), die "
                 "erste Sprache der Website und bis zu drei Varianten pro Netzwerk, nie mehr KI-Bilder, als die "
                 "verbleibenden Credits abdecken. In den erweiterten Optionen sind 1 bis {max_variants} Varianten "
                 "möglich."),
                ("Jede Variante erscheint, sobald sie fertig ist; eine fehlgeschlagene Variante lässt sich einzeln "
                 "neu anstoßen. Sind keine Credits mehr übrig, werden die Texte trotzdem geschrieben, und Grafiken im "
                 "Markenauftritt ersetzen die KI-Bilder. Texte werden nie berechnet."),
                ("Arbeitsbereiche in bezahlten Tarifen können unter [[nav.settings]] eigene Schlüssel für KI-Anbieter "
                 "hinterlegen (Berechtigung [[perm.keys.manage]]), und zwar nur für vier Anbieter: OpenAI oder Gemini "
                 "(Bilder), ElevenLabs (Sprecherstimme) und fal.ai (Video); jeder andere Anbieter wird abgelehnt. Generierungen "
                 "mit eigenem Schlüssel werden statt auf die Credits auf das Kontingent des Tarifs für eigene Schlüssel "
                 "angerechnet (siehe Tariftabelle). Presenter-Spots nutzen nie einen eigenen Schlüssel. Der "
                 "Nutzungsbereich unter [[nav.settings]] zeigt für den aktuellen Zeitraum [[usage.credits]], "
                 "[[usage.own]], dazu [[usage.saved]] (was diese Generierungen in Credits gekostet hätten) sowie "
                 "[[usage.publishes]]."),
            ],
            "editor_h": "Editor",
            "editor": [
                ("Jedes Creative hat vier Formate (Feed 4:5, Quadrat 1:1, Story 9:16, Querformat 1,91:1), jedes mit "
                 "eigenem Ebenendokument und Versionsverlauf. Ebenen: Text, Button, Logo, Form und Bild; "
                 "Sicherheitsbereiche je Netzwerk; ein Layout auf alle Formate übertragen; Zeichenzähler je Netzwerk; eine "
                 "Prüfung der Markenregeln beim Klick auf [[ed.saveCopy]]; Hintergrund hochladen, Originalbild, "
                 "Markenfarbe oder "
                 "[[ed.bgGenerate]] (ein KI-Hintergrund ohne Text, {img_std} Credit). Exportiert wird als PNG. Ältere "
                 "Creatives, deren Text fest im Bild steckt, lassen sich als Ebenen neu aufbauen "
                 "([[ed.rebuild]])."),
            ],
            "photo_h": "Produktfoto-Studio",
            "photo": [
                ("[[px.nav]] macht aus einem Produktfoto 1 bis {px_scenes} Szenen pro Durchlauf: Vorlagen (Packshot, "
                 "Lifestyle, Outdoor, Flat Lay, Luxus, Saison) oder eine in Worten beschriebene Szene. "
                 "[[px.modeComposite]] behält die echten Produktpixel auf einer generierten Szene; bei [[px.modeEdit]] "
                 "erzeugt ein Bildbearbeitungsmodell die Szene um das Produkt, und das Ergebnis wird auf Abweichungen "
                 "geprüft (eine abgelehnte Bearbeitung wird durch eine generierte Szene ersetzt). Jeder Durchlauf läuft "
                 "als Job und wird als KI-Bilder in der gewählten Qualität abgerechnet: Die Einheiten, die ein Durchlauf benötigen "
                 "kann, werden zuerst reserviert (zwei pro Bearbeitungsszene), und jedes tatsächlich generierte "
                 "KI-Bild wird berechnet; eine abgelehnte Bearbeitung zählt also als ein Bild plus die generierte "
                 "Szene, die sie ersetzt. Der Rest der Reservierung wird wieder freigegeben. Mit einem eigenen OpenAI- oder Gemini-Schlüssel "
                 "in einem Tarif, der das erlaubt, nutzt der Durchlauf nur diesen Schlüssel und das Kontingent für "
                 "eigene Schlüssel."),
            ],
            "video_h": "Video",
            "video": [
                ("Spots von {min_s} bis {max_s} Sekunden mit Sprecherstimme, Musik, Untertiteln und Endkarte, "
                 "bearbeitet auf einer Zeitleiste. Credits je angefangene {block_s} Sekunden: Motion Graphic "
                 "{w_motion} (Standbilder und Text, ohne KI-Filmmaterial), Entwurf {w_draft}, Standard {w_standard}, "
                 "Premium {w_premium}, 4K {w_4k}. Ein erneutes Rendering berechnet nur die geänderten Shots; ein "
                 "Shot, den keine Engine erstellen konnte, wird durch eine Markenfarbe ersetzt und nicht berechnet, "
                 "und ein fehlgeschlagenes Rendering wird erstattet. Video ist im Tarif Free nicht verfügbar."),
                ("Untertitel zeichnet der eigene Composer von AdPilot in fünf Stilen ([[vx.capStyle]]: [[vx.cs.box]], "
                 "[[vx.cs.highlight]], [[vx.cs.oneword]], [[vx.cs.slam]], [[vx.cs.topline]]), Wort für Wort auf den "
                 "AdPilot-Sprecher getaktet, wenn es einen gibt, sonst aus dem Text geschätzt. Vor dem letzten "
                 "Durchgang wird jeder Untertitel gegen die sichere Zone der Plattform, eine Mindestgröße, einen "
                 "Mindestkontrast sowie Logo, Überschrift, Wasserzeichen und Abschlusskarte geprüft; ein Untertitel, "
                 "der durchfallen würde, wird an die nächste freie Stelle verschoben oder vergrößert, nie entfernt, "
                 "und das Render-Ergebnis meldet, wie viele verschoben wurden. "
                 "Der Bildschirmtitel wird je Szene aus einem Beispielbild des Materials platziert: über einem erkannten Gesicht, wenn Platz ist, sonst darunter; Titelband und Gesicht werden dem Untertitel-Planer als zu meidende Bereiche übergeben. Die Schlusszeile der Abschlusskarte wird um Button-Beschriftung und Link bereinigt, die die Karte selbst zeichnet, sodass nichts doppelt erscheint."),
                ("[[vx.animate]] an einer Anzeige macht aus ihrem gespeicherten Bild einen Image-to-Video-Clip von "
                 "{animate_card_s} Sekunden ohne Endkarte und ohne Ton (POST /videos/animate akzeptiert {animate_min} "
                 "bis {animate_max} Sekunden und eine Qualität; über die Anzeige wird Standard angefordert, sofern "
                 "verfügbar). "
                 "Berechnet wird ein Block von {block_s} Sekunden in dieser Qualität, über den eigenen fal.ai-Schlüssel "
                 "des Kontos, wenn der Tarif das erlaubt; bearbeitet wird der Clip wie jeder andere Spot."),
                ("[[vx.pr]] (Presenter-Spot): Das Foto einer Person spricht über ein Talking-Avatar-Modell mit einer "
                 "AdPilot-Stimme ein Skript von bis zu {pr_chars} Zeichen, {pr_min_s} bis {pr_max_s} Sekunden Sprache. "
                 "Es läuft nur über die Engines von AdPilot, nie über einen eigenen Schlüssel, und wird als "
                 "Standard-Video ({w_standard} Credits) je angefangene {block_s} Sekunden erzeugter Sprache berechnet. "
                 "Das Ergebnis zeigt eine realistische Person, die Worte sagt, die sie nie gesagt hat; deshalb zeigt "
                 "das Studio daneben den Hinweis zur Offenlegungspflicht nach Artikel 50 Absatz 4 (siehe Rechtliches). "
                 "Zwei Stufen: Standard und, ab dem Tarif Business, Premium ({w_premium} Credits je Block) über eine "
                 "Engine mit höherer Wiedergabetreue; die Standard-Kette hat zwei Engines in Ausfallreihenfolge "
                 "(Failover). Gecastete Presenter (POST /presenters/cast, GET /presenters) sind synthetische Personen, "
                 "die eine Marke behält: vier als KI gekennzeichnete Porträts gegen eine einmalige Gebühr von "
                 "{cast_credits} Credits, in einer vom Tarif festgelegten Anzahl pro Marke, danach mit presenter_id "
                 "statt eines Fotos gedreht."),
                ("[[rx.nav]] (Anzeigen-Remix, nur über die Engines von AdPilot): POST /remix/static bearbeitet eines "
                 "der eigenen Bilder des Kontos nach einer Beschreibung (+ bis zu {remix_refs} eigene Referenzbilder), "
                 "{remix_credits} Bild-Credits; POST /remix/clone erstellt eine neue Anzeige im Format eines "
                 "hochgeladenen Referenzvideos (POST /media/upload-video, MP4 bis {video_upload_mb} MB; 8 bis "
                 "{clone_max_s} Sekunden; Beschreibung und/oder Skript; bis zu {clone_refs} Produktbilder), "
                 "{clone_credits} Video-Credits je angefangenen {block_s}-Sekunden-Block ({clone_hd_credits} in "
                 "1080p); POST /remix/restyle gibt einem eigenen Clip des Kontos (bis {restyle_max_s} Sekunden) einen "
                 "neuen Look, {restyle_credits} Credits ({restyle_hd_credits} in 1080p), wobei der Originalton "
                 "erhalten bleibt, außer keep_audio ist false. Klonen und Umgestalten verlangen rights_confirmed: true "
                 "(sonst 422 rights_required); jede Beschreibung und jedes Skript durchläuft zuerst den "
                 "Compliance-Schutz mit den Regeln der Marke (422 compliance_blocked mit den gefundenen Problemen; "
                 "nichts wird reserviert). GET /remix/runs listet die Läufe mit dem Katalog (was der Tarif enthält, "
                 "Verfügbarkeit, Credits); ein Klon wird als trainedAlgorithmicMedia markiert, ein Bild-Remix oder "
                 "eine Umgestaltung als compositeSynthetic."),
                ("[[ct.nav]] (Cartoon-Stilpaket, nur über die Engines von AdPilot): POST /cartoon/stills zeichnet "
                 "eines der eigenen Bilder des Kontos in einem von {cartoon_styles} Looks neu (Stil, ein optionaler "
                 "Hinweis, Format, optional eines der Maskottchen der Marke), {cartoon_credits} Bild-Credits, mit zwei "
                 "Bearbeitungs-Engines in Ausfallreihenfolge; der Tarif Free bietet {cartoon_trial} Cartoon-Bilder mit "
                 "Wasserzeichen zum Ausprobieren (danach 402 cartoon_trial). POST /mascots/cast erstellt ein "
                 "Maskottchen der Marke aus einem Namen und einer Beschreibung (oder aus einer eigenen Zeichnung der "
                 "Marke als image_id): ein Basisbild plus {mascot_poses} Posen derselben Figur auf dem hauseigenen "
                 "Figurenmodell, einmalig {mascot_credits} Credits, in einer vom Tarif festgelegten Anzahl pro Marke "
                 "(402 cast_limit); GET /mascots, PATCH /mascots/<id> (name, chosen_image_id), DELETE /mascots/<id>. "
                 "Hinweise und Beschreibungen durchlaufen den Compliance-Schutz (422 compliance_blocked). GET "
                 "/cartoon/runs listet die Bilder mit dem Katalog (Tarif, Verfügbarkeit, Credits, Stile, "
                 "Testkontingent) und die fertigen Maskottchen der Marke; ein Cartoon-Bild wird als compositeSynthetic "
                 "markiert, ein Maskottchen-Bogen als trainedAlgorithmicMedia."),
            ],
            "intel_h": "Intelligence",
            "intel": [
                ("[[ip.scoreTitle]]: eine Bewertung von 0 bis 100 mit Aufschlüsselung und Korrekturen mit einem Klick; "
                 "Freigaben und Ablehnungen fließen in das Markengedächtnis ein."),
                ("[[ip.nav.memory]]: versionierte Stimme, Tonalität, freigegebene Aussagen, Pflichthinweise, verbotene "
                 "Wörter, Wettbewerber, Produkte und Märkte; jede Generierung für die Marke greift darauf zurück."),
                ("[[ip.nav.radar]]: liest die Meta Ad Library (sofern die Plattform sie angebunden hat) und die "
                 "Websites der Wettbewerber, gruppiert deren Botschaften und schlägt noch unbesetzte Ansätze vor; "
                 "[[ip.r.beat]] speichert ein Gegen-Briefing."),
                ("[[ip.nav.markets]]: lokalisierte Kampagnen für {markets} europäische Märkte in {languages} Sprachen, "
                 "mit lokalen Feiertagen; Preise bleiben in ihrer eigenen Währung und werden nie umgerechnet."),
                ("[[ip.nav.compliance]]: Prüfung der Werbeaussagen je Markt und die KI-Kennzeichnungen jedes Netzwerks. "
                 "[[intel.view]] liest echte Produkte, Preise, Angebote und Bewertungen von der Website der Marke."),
            ],
        },
        "agent": {
            "title": "Der Agent (Seitenpanel)",
            "p": [
                ("Der Agent ist das globale Seitenpanel des Studios (adpilot/agent/, adpilot/api/routes_agent.py). POST "
                 "/agent/messages nimmt die Marke, die Nachricht (bis 4.000 Zeichen), die Stufe (standard oder maxim), "
                 "optional eine Fähigkeit und eine Gesprächs-ID sowie den Kontext des Panels entgegen: die Ansicht, Art "
                 "und ID des ausgewählten Objekts und bis zu fünf Erwähnungen, nur als IDs. Das Backend liest die Daten "
                 "selbst (das Dokument des ausgewählten Motivs, das Markengedächtnis, den letzten Radar-Scan, das "
                 "zwischengespeicherte Scorecard), entfernt jedes Markup und passt sie in eine Token-Obergrenze ein; der "
                 "Browser sendet nie Seitentext. GET /agent/chats?brand=, GET und DELETE /agent/chats/ID, GET "
                 "/agent/suggestions?brand=&view= und GET /agent/usage vervollständigen die API; jeder Aufruf prüft die "
                 "Marke wie die anderen Markenrouten (eine unbekannte oder fremde Marke ergibt 404)."),
                ("Ein Austausch ist ein einziger Modellaufruf mit einem geschlossenen Katalog von Fähigkeiten "
                 "(Marktforschung, Wettbewerbsanalyse, Zielgruppe, Anzeigentext, Instagram- und TikTok-Analyse, "
                 "Viralitätsanalyse; Bildvariator, Anzeigen-Nachbau und Kreativ-Briefing folgen), jede ein Rat der "
                 "Fachleute aus der Kreativ-Pipeline. Ohne Fähigkeit wählt ein kleiner Routing-Aufruf eine aus der "
                 "Nachricht. Die Antwort muss aus typisierten Karten bestehen (Text, Liste, Entwurf mit Kopierschlüssel, "
                 "Fehler); Prosa oder eine ungültige Karte wird abgelehnt, erstattet und mit der Fehlerkarte "
                 "agent_no_answer beantwortet. Gespräche werden je Marke und Konto gespeichert (agent_chats), behalten "
                 "die letzten 40 Austausche und werden nach zehn zusammengefasst; Zusammenfassungen, nicht Transkripte, "
                 "speisen den nächsten Prompt."),
                ("Zählung (entitlements.take_exchange): Standard kostet einen Credit je {agent_per_credit} Austausche, "
                 "Maxim einen Credit je Austausch; der erste Austausch eines Blocks nimmt den Credit, der Rest des Blocks "
                 "ist frei. Jeder Plan bringt je Periode Agent-Credits vom Haus mit ({agent_ladder}), die vor den eigenen "
                 "Credits des Plans verbraucht und nie übertragen werden; Maxim braucht einen Plan, der es enthält "
                 "({agent_maxim_plans}). Arbeitsbereiche in einem Plan mit eigenen Schlüsseln, die einen "
                 "Textmodell-Schlüssel hinterlegt haben, werden gezählt, aber nicht berechnet. Prompt-Obergrenzen: "
                 "Standard 1.500 Tokens stabiler Präfix, 2.000 Kontext und Verlauf und 400 Antwort; Maxim 2.000, 3.000 "
                 "und 900. Die Stufe Standard läuft auf dem alltäglichen Textmodell des Hauses, nie auf einem teureren; "
                 "das Maxim-Modell legt der Betreiber fest."),
                ("Aktionen (Phase 3): eine Phase-3-Fähigkeit (Variator, Nachbau, Briefing) darf mit Aktionskarten "
                 "mit den Feldern type, title, action, args und estimate_credits antworten. Der Server berechnet die Schätzung aus "
                 "denselben Credit-Gewichten wie die Ansichten neu, ergänzt das Quellbild aus dem ausgewählten Motiv und "
                 "verwirft Vorschläge, die die Fähigkeit nicht machen darf. POST /agent/actions mit brand, action, args und optionaler chat_id "
                 "führt einen aus: remix_static über die Remix-Route (Planfunktion, Medieneigentum, Compliance-Schild, "
                 "Credit-Reservierung wie in der Remix-Ansicht; 202 mit dem Job), score_variant über den Bewerter, team_intent "
                 "über den Team-Lauf, plan_preview über den geregelten Planer mit issue=false (höchstens drei Schritte; "
                 "executed_actions ist immer 0, das Veröffentlichen bleibt beim Kalender und dem Prüfer). Nur Editoren; eine "
                 "Marke, die das Konto nicht sieht, ergibt 404; der Free-Plan erhält den 402-Code der Ansicht."),
                ("Kontext (jede Nachricht): der Prompt trägt, was AdPilot über die Marke schon hält, jeder Teil als Daten "
                 "eingezäunt: eine KNOWN/UNKNOWN-Zeile (Website-Lesung mit Produktzahl und Währung, Sprachen, Markenkarte, "
                 "Radar, Gedächtnis, verbundene Konten; ein fehlendes Stück wird mit der Ansicht genannt, die es sammelt), "
                 "die SITE FACTS (Produkte mit echten Preisen, Angebote, Positionierung, Zielgruppen, Belege, Einwände), das "
                 "PROFILE aus dem Marken-Kit (Slogan, Beschreibung, Zielgruppe, Nutzenversprechen, Ton, Währung, Märkte), "
                 "das Markengedächtnis, die Auswahl, der letzte Radar-Scan und die Scorecard, im Token-Budget in dieser "
                 "Reihenfolge. Die Regeln verbieten, die Person nach vorhandenen Daten oder nach einem Scan einer bereits "
                 "gelesenen Website zu fragen; eine vom Modell geschriebene Fehlerkarte wird verworfen, nur die Engine "
                 "erzeugt Fehler. Eine fehlgeschlagene Antwort trägt diag, den Grund, nur für den Plattform-Administrator "
                 "(für jeden anderen Nutzer entfernt)."),
                ("Tageskarte (Phase 4): GET /agent/daily mit der Marke liefert die heutige Karte, beim ersten Lesen gebaut "
                 "und je Marke und Tag gespeichert; jedes Lesen liest die kostenlosen Signale neu, sodass ein Schritt, "
                 "dessen Ursache weg ist, sofort verschwindet (die Notiz wird dann neu geschrieben, wo der Plan sie hat): bis zu drei Schritte nur aus bereits gespeicherten Daten "
                 "(Einstiegsleitfaden, Alter des Radars, nächste sieben Kalendertage, Scorecard, Credit-Stand; nie ein "
                 "Netzwerkaufruf), jeder mit der Ansicht und der Panel-Fähigkeit, zu der er führt. In Plänen mit agent_daily "
                 "(ab Business) schreibt der Rat einmal eine Notiz, auf dem schnellen Modell in festen Grenzen, als Kosten des "
                 "Hauses; eine fehlgeschlagene Notiz behält die Schritte. POST /agent/daily mit brand und op (refresh, done, "
                 "undo, dismiss, dazu step für die Haken) ist für Editoren; refresh ist auf drei am Tag je Marke begrenzt und "
                 "antwortet darüber hinaus mit 429 agent_daily_limit."),
                ("Der Betreiber kann den Agenten für alle Arbeitsbereiche pausieren, indem er agent aus der Liste der "
                 "Intelligence-Werkzeuge entfernt; die Routen antworten dann 404 mit dem Code agent_disabled, und das "
                 "Panel sagt, dass der Agent pausiert ist. Anfragen sind je Konto ratenbegrenzt."),
            ],
        },
        "publishing": {
            "title": "Veröffentlichen",
            "p": [
                ("Arbeitsbereiche verbinden ihre Konten per OAuth auf der Website des jeweiligen Netzwerks; niemand "
                 "muss dafür eine Entwickler-App anlegen. Der Plattformbetreiber registriert eine App pro Netzwerk und "
                 "hinterlegt deren Zugangsdaten im Backend. Zugriffstoken werden verschlüsselt gespeichert (AES-256-GCM). Nur der "
                 "Inhaber des Arbeitsbereichs kann Netzwerke verbinden."),
                ("POST /publish/all nimmt timing \"spaced\" (Standard: die nächsten freien, gestaffelten Termine im allgemeinen Fenster "
                 "09:00-21:00) oder \"best\": Jeder Beitrag landet im besten Engagement-Fenster seines Netzwerks nach der Uhr des "
                 "Publikums (publish/best_times.py: Tage und Ortszeiten je Netzwerk aus einer Engagement-Studie von 2026, z. B. "
                 "Facebook-Seiten Di-Do 9-11, Instagram Di-Do 11-18, LinkedIn Di-Do 9-11), weiterhin zwei Stunden auseinander je Ziel; "
                 "die Zusammenfassung gibt timing zurück. GET /publish/best-times?brand=SLUG&timezone=ZONE listet je nutzbarem Ziel das "
                 "Fenster (Tage mit Montag = 0, from, to, why, source), die nächste Öffnung und den ersten Termin darin. "
                 "GET /publish/specs trägt fold (wo der Feed den Text hinter \"mehr\" verbirgt), hashtags_best (die empfohlene Zahl; "
                 "Instagram erzwingt seit Dezember 2025 fünf je Beitrag, mehr ergibt die Warnung hashtags_many) und weighted (X: Links "
                 "23, Emoji 2, wie der Prüfer zählt). Texte verlieren unsichtbare Zeichen, bevor sie geprüft oder gesendet werden."),
                ("Ein Foto- oder Videobeitrag zeigt keine Link-Karte, daher reist der Website-Link zweimal: im Text hinter einem kurzen Aufruf in der Sprache der Marke (publish/link_line.py) und als ERSTER KOMMENTAR des Beitrags hinter der Beschriftung des Anzeigen-Buttons oder einer Formel zum Ziel (publish/first_comment.py: Abonnements → anmelden, Verkäufe → jetzt kaufen, Leads → Kontakt aufnehmen, sonst mehr erfahren), gesendet per POST ../comments auf den Beitrag, sobald er live ist. POST /publish und /publish/all nehmen dafür cta und objective der Anzeige entgegen; die Vorschau liefert das geplante first_comment je Ziel. Der Kommentar braucht pages_manage_engagement / instagram_manage_comments (beim Verbinden nur angefragt, wenn die Meta-App der Plattform sie erhalten hat, zum Veröffentlichen nie erforderlich): ohne sie geht der Beitrag hinaus, und sein Ergebnis hält first_comment.ok=false fest. Ein an den nativen Planer von Facebook übergebener Beitrag erhält keinen Kommentar."),
                ("Der LINK-BEITRAG (publish/link_card.py, format \"link\", nur Facebook): ein Bild plus ein Link geht per POST /PAGE-ID/feed als Link-Seitenbeitrag hinaus, das Bild als Kartenbild mit name (Überschrift), description und einem call_to_action-Button (Typ aus der Beschriftung der Anzeige in EN/RO/EL/FR/DE oder dem Ziel: SIGN_UP, SHOP_NOW, SUBSCRIBE, DOWNLOAD, BOOK_TRAVEL, GET_QUOTE, WATCH_MORE, sonst LEARN_MORE); der Text erhält dann keine Link-Zeile. Facebook übernimmt eigenes Bild/Überschrift/Beschreibung nur, wenn die Seite den Link besitzt (Domain im Business Manager für das Unternehmen der Seite verifiziert); der Connector liest vor jedem Link-Beitrag GET /?id=LINK&fields=ownership_permissions, field can_customize_link_posts, (das von der Referenz verlangte Pre-Scrape), und der Plan (Vorschau, eine Stunde je Seite und Domain gecacht) liefert link_card (domain, name, description, cta_type, verified, format). Der Plan macht aus einem Bild plus Link immer einen Link-Beitrag, mit link_card.fallback 'photo' (ein 'post' wurde gewünscht) oder 'card' (format 'link' gewünscht) und photo_caption (der Text des Fotobeitrags mit der Link-Zeile); eine negative Vorprüfung fügt nur die Warnung domain_unverified mit Facebooks Begründung hinzu. Der Connector fragt beim Veröffentlichen erneut (ein 'nein' lässt ihn die URL einmal neu scannen, POST /?id=LINK&scrape=true, und noch einmal fragen), sendet IMMER zuerst die eigene Karte und lässt Facebook entscheiden: abgelehnt mit fallback 'photo' veröffentlicht er POST /PAGE-ID/photos mit photo_caption; abgelehnt mit fallback 'card' sendet er den Link-Beitrag ohne die eigenen Felder erneut (die Karte zeigt die Vorschau der Website). Ein abgelehnter Button wird ohne ihn erneut gesendet. raw.link_card im Ergebnis sagt, was hinausging: format ('link' oder 'post'), custom_picture, verified, button, reason, refused (Facebooks Meldung) und note. Instagram hat keine Link-Beiträge. GET /publish/connections/CID/link-ownership?brand=SLUG (owner; oder link=URL) ist die Selbstdiagnose: mit dem Seiten-Token liest sie GET /me (die Seite, als die das Token veröffentlicht), GET /PAGE-ID?fields=business, GET /BUSINESS-ID/owned_domains und die ownership_permissions des URL-Knotens (mit einem erneuten Scan bei einem Nein) und liefert page, business, domains, owned, reason, errors, einen diagnosis-Code (ok, unknown, page_mismatch, no_business, domain_not_in_business, page_not_connected, not_owned) und eine englische summary, die den fehlenden Schritt nennt."),
                            ("ENGAGEMENT (score/scorecard.py, publish/insights.py, publish/comment_dm.py). GET /publish/scorecard?brand"
                 "=SLUG liest pro nutzbarem Ziel und mit dem eigenen Token der Verbindung Follower, Beiträge der letzten 28"
                 " Tage und Interaktionen pro Beitrag (Facebook-Seite: followers_count und reactions, comments, shares der "
                 "Beiträge; Instagram: followers_count, like_count und comments_count; YouTube Data API statistics; LinkedI"
                 "n networkSizes und organizationalEntityShareStatistics; Pinterest user_account analytics; Threads insight"
                 "s; X public_metrics), behält die Lesung eine Stunde (refresh=true liest neu) und bewertet jedes Netzwerk "
                 "gegen seinen veröffentlichten Richtwert 2026 (Engagement-Rate nach Followern, Aufrufen oder Impressionen;"
                 " Beiträge pro Woche gegenüber dem empfohlenen Bereich); die Karte gewichtet Engagement 55, Frequenz 30, V"
                 "erteilung 15 und nennt den nächsten Hebel. Ein nicht lesbares Netzwerk antwortet mit reason permission, p"
                 "lan, no_insights, no_token oder error und der fehlenden Berechtigung; PUT /publish/scorecard/manual speic"
                 "hert eingetragene Zahlen pro Marke und Verbindung, zusammengeführt unter den aus dem Netzwerk gelesenen. "
                 "Kommentar-zu-Nachricht-Abläufe (/publish/dm-flows, Sammlung dm_flows; preview, /publish/dm-flows/ID/run, PUT, DELETE) be"
                 "obachten die Kommentare über AdPilot veröffentlichter Beiträge auf einer Facebook-Seite oder einem Instag"
                 "ram-Konto auf bis zu fünf normalisierte Stichwörter, veröffentlichen eine öffentliche Antwort (im Wechsel"
                 ") und eine private Antwort pro Kommentar (POST /TARGET-ID/messages mit recipient comment_id; eine Button-V"
                 "orlage auf Facebook, der Link im Text auf Instagram), von /publish/run-due alle 15 Minuten für 14 Tage pr"
                 "o Beitrag abgefragt, jeder Kommentar einmal beantwortet. Die Fähigkeiten pro Verbindung ergeben sich aus "
                 "den beim Verbinden aufgezeichneten Scopes (pages_read_user_content, pages_manage_engagement, pages_messag"
                 "ing, instagram_manage_comments, instagram_manage_messages); ein Ablauf, der auf einen Berechtigungsfehler"
                 " stößt, pausiert sich selbst als needs_permission. Der Betreiberschalter META_DM_SCOPES=1 fügt die Nachri"
                 "chten-Scopes der Facebook-Anmeldung hinzu, sobald Meta sie der App gewährt hat."),
],
            "gate_pending": "noch nicht freigegeben",
            "gate_ok": "freigegeben",
            "ai_yes": "ja",
            "gate": [
                ("Ein Netzwerk mit einem Schalter für die Partnerfreigabe lehnt Verbindungen und Beiträge ab (bevor "
                 "eine Veröffentlichung reserviert wird), bis das Netzwerk die App freigegeben und der Betreiber diesen "
                 "Schalter gesetzt hat."),
            ],
            "all_h": "Alle veröffentlichen, Zeitfenster und Rückgängig",
            "all": [
                ("[[res.publishAll]] plant jede Variante nur in den verbundenen Konten ihres eigenen Netzwerks ein. Der "
                 "erste Beitrag liegt mindestens {lead} Minuten in der Zukunft; danach höchstens ein Beitrag alle "
                 "{spacing} Stunden pro Konto, nur zwischen {win_start} und {win_end} Uhr in der Zeitzone der Marke "
                 "(oder des Browsers), mit {stagger} Minuten Versatz zwischen den Netzwerken. [[pub.undo]] storniert, "
                 "was noch nicht online ist, und gibt die reservierten Veröffentlichungen wieder frei; bereits veröffentlichte oder "
                 "gerade gesendete Beiträge bleiben bestehen, und die Meldung weist darauf hin."),
            ],
            "sheet_h": "Veröffentlichungsfenster",
            "sheet": [
                ("[[card.publish]] / [[res.publishMore]] öffnet das Fenster: Ziele, Beitragstext je Netzwerk mit "
                 "Prüfung von Länge und Hashtags, Format (Beitrag, Karussell, Reel, Story, soweit unterstützt), sofort "
                 "oder geplant mit Zeitzone, alle Varianten und eine Vorabprüfung ([[pub.check]]) mit Vorschau je "
                 "Netzwerk."),
            ],
            "sched_h": "Planer und Veröffentlichungen",
            "sched": [
                ("Jedes Ziel ist ein Beitrag und eine Veröffentlichung. Eine Veröffentlichung wird reserviert, wenn der "
                 "Beitrag geplant wird, und zwar im Abrechnungszeitraum, in dem der Beitrag online geht; Stornieren, "
                 "Löschen oder Rückgängigmachen, bevor er online geht, sowie ein fehlgeschlagener Versuch geben sie "
                 "wieder frei. Auch Beiträge, die auf die Freigabe des Kunden warten, behalten ihre reservierte "
                 "Veröffentlichung. Wird ein "
                 "Beitrag im Kalender in einen anderen Zeitraum verschoben, wandert seine Reservierung mit; ist dieser "
                 "Zeitraum voll, wird die Verschiebung abgelehnt."),
                ("Vorübergehende Fehler und Fehler wegen Ratenbegrenzung werden mit einer sich verdoppelnden Wartezeit "
                 "ab 60 Sekunden (höchstens eine Stunde) bis zu {retries} Versuche lang wiederholt; "
                 "Authentifizierungsfehler beenden die Versuche mit dem Status needs_reconnect. Ein während des Sendens unterbrochener Beitrag "
                 "wird nie automatisch erneut gesendet, damit ein Netzwerk, das ihn bereits hat, ihn nicht doppelt "
                 "erhält. Facebook-Beiträge, die {fb_min} Minuten bis {fb_max_days} Tage im Voraus geplant sind, "
                 "werden an den eigenen Planer von Facebook übergeben (ADPILOT_FB_NATIVE_SCHEDULE, standardmäßig "
                 "aktiv) und fallen auf den Planer von AdPilot zurück, wenn Facebook sie ablehnt."),
            ],
            "calendar": [
                ("Der Content-Kalender ([[pub.calendar]]) zeigt alle Beiträge nach Monat oder Woche, filtert nach "
                 "Status und Marke, unterstützt das Verschieben per Drag-and-drop und bietet je Beitrag Wiederholen, "
                 "Neu planen und Löschen."),
            ],
        },
        "clients": {
            "title": "Kunden, Freigaben und White-Label",
            "p": [
                ("In {agency_plans}: Kundenbereiche (im Rahmen des Markenlimits), Freigabepflicht je Kunde, signierte "
                 "Prüf-Links, White-Label-Branding und eigene Prüf-Domains ({domains}). Für die Verwaltung ist die "
                 "Berechtigung [[perm.clients.manage]] erforderlich."),
                ("Verlangt ein Kunde eine Freigabe ([[ag.needsApproval]]), werden Beiträge für die Marken dieses Kunden "
                 "als awaiting_approval angelegt und nie vor der Freigabe gesendet. Ein Prüf-Link ist per HMAC "
                 "signiert, {link_min} Stunde bis {link_max} Tage gültig (standardmäßig {link_default_days} Tage), "
                 "widerrufbar und benötigt kein Konto; die prüfende Person kann Kommentare an eine Stelle im Bild oder "
                 "einen Zeitpunkt im Video heften und freigeben oder Änderungen anfordern. Nach der Freigabe werden "
                 "die zurückgehaltenen Beiträge nach ihrem Zeitplan veröffentlicht. Die Prüfseite ist in fünf Sprachen verfügbar."),
                "[[ag.usageCsv]] exportiert Credits, Veröffentlichungen und Werbeausgaben je Kunde und Monat.",
            ],
        },
        "ads": {
            "title": "Bezahlte Anzeigen",
            "p": [
                ("Bezahlte Kampagnen lassen sich bei {paid_networks} starten. Der Arbeitsbereich verbindet sein eigenes "
                 "Meta-Werbekonto; Meta belastet die Werbeausgaben diesem Konto. Ein Start erfordert die Berechtigung "
                 "[[perm.ads.spend]], Ausgabenlimits in der Währung des Werbekontos (pro Start und Tag, für alle "
                 "Kampagnen pro Tag, für alle Kampagnen pro Monat), die eingetippte Bestätigungsphrase und das "
                 "Passwort des Nutzers. Jede Kampagne wird pausiert angelegt; die Aktivierung fragt erneut nach dem "
                 "Passwort und prüft die Limits noch einmal. Ist das Monatslimit erreicht, werden aktive Kampagnen "
                 "pausiert."),
                ("Für den Umgang mit Anzeigenermüdung ([[ag.mode]]) stehen „Aus“, „Fragen“ (neue Varianten zur "
                 "Freigabe vorlegen) und – in {auto_plans} – „Autopilot“ zur Wahl (automatischer Austausch; der "
                 "Inhaber bestätigt mit seinem Passwort)."),
            ],
        },
        "plans": {
            "title": "Tarife, Credits und Abrechnung",
            "p": [
                ("Die Kontingente eines Tarifs erneuern sich in jedem Abrechnungszeitraum, nicht genutzte verfallen; "
                 "Jahrestarife werden einmal im Jahr bezahlt, mit monatlichem Kontingent (bis zu {save_pct} % "
                 "günstiger als zwölf Monatszahlungen). Gekaufte Credits und Veröffentlichungspakete werden in den "
                 "nächsten Zeitraum übernommen. Im Tarif Free werden die {free_credits} Credits einmalig gewährt, die {free_publishes} "
                 "Veröffentlichungen erneuern sich monatlich; im Tarif Free erstellte Bilder tragen ein fest "
                 "eingebranntes Wasserzeichen. Preise: [Preisseite](/#pricing)."),
            ],
            "trial": ("{trial_plans} beginnen mit einer {trial_days}-tägigen Testphase, einmal pro Arbeitsbereich und nur, "
                      "wenn dieser noch nie ein Abonnement hatte. Eine Karte ist erforderlich; ist am Ende keine "
                      "hinterlegt, wird die Testphase beendet."),
            "ov_h": "Mehrverbrauch",
            "ov_on": ("Mehrverbrauch wird angeboten. Er ist für jeden Arbeitsbereich deaktiviert, bis dessen Inhaber "
                      "(oder ein Mitglied mit der Berechtigung [[perm.billing.plan]]) ihn in [[bill.nav]] mit einem "
                      "monatlichen Limit zwischen {cap_min} und {cap_max} einschaltet; über das Kontingent hinaus "
                      "werden zusätzliche Einheiten einzeln zum Nettopreis (ohne Umsatzsteuer) berechnet, und ab dem "
                      "Limit werden keine weiteren Anfragen ausgeführt. Im Tarif Free ist er nie verfügbar."),
            "ov_off": ("Mehrverbrauch wird derzeit nicht angeboten: Ist ein Kontingent aufgebraucht, werden KI-Bilder, "
                       "Video und Veröffentlichungen bis zum nächsten Zeitraum oder bis zum Kauf eines Pakets "
                       "angehalten, sodass "
                       "einem Arbeitsbereich nie mehr als sein Tarif und die gekauften Pakete berechnet werden. Sollte "
                       "Mehrverbrauch später angeboten werden, bleibt er für jeden Arbeitsbereich deaktiviert, bis "
                       "dessen Inhaber ihn einschaltet, immer mit einem monatlichen Limit zwischen {cap_min} und "
                       "{cap_max} und nie im Tarif Free."),
            "vat_h": "Preise und Umsatzsteuer",
            "vat": [
                ("Die Preise sind in Stripe ohne Umsatzsteuer hinterlegt. Die öffentliche Preisseite zeigt Verbrauchern "
                 "den Gesamtbetrag inklusive der Umsatzsteuer ihres Landes (Zypern, {cy_rate} %, wenn das Land nicht "
                 "bekannt ist); Unternehmen können auf Nettopreise umschalten („{biz_toggle}“). Beim Bezahlen "
                 "berechnet Stripe den Endbetrag anhand der Rechnungsadresse und der USt-IdNr.: Mit einer gültigen "
                 "USt-IdNr. aus einem anderen EU-Land gilt das Reverse-Charge-Verfahren, Unternehmen in Zypern zahlen "
                 "{cy_rate} % Umsatzsteuer. Die Tarifliste in der Ansicht [[bill.nav]] des Studios funktioniert "
                 "genauso: standardmäßig Preise inklusive der Umsatzsteuer des erkannten Landes, Nettopreise mit "
                 "demselben Kästchen „{biz_toggle}“."),
                ("Zahlungen, Rechnungen und das Kundenportal ([[bill.manage]]) laufen über Stripe; eine Änderung von "
                 "Tarif oder Credits wird wirksam, sobald der signierte Webhook von Stripe die Zahlung bestätigt."),
            ],
        },
        "api": {
            "title": "API und MCP",
            "p": [
                ("In {api_plans}: eine REST-API unter /api/v1 und ein MCP-Server unter /mcp (Streamable HTTP) für "
                 "KI-Assistenten. Schlüssel werden unter [[ag.apiKeys]] von Nutzern mit der Berechtigung "
                 "[[perm.keys.manage]] erstellt (Studio-Sitzung), mit einem oder mehreren Bereichen ({scopes}); ein Arbeitsbereich kann bis zu "
                 "{max_keys} Schlüssel haben. Ein Schlüssel handelt im Namen des Nutzers, der ihn erstellt hat, nie über "
                 "dessen aktuelle Berechtigungen und Kundenzugriffe hinaus, und funktioniert nicht mehr, sobald dieser "
                 "Nutzer den Arbeitsbereich verlässt."),
                ("Senden Sie den Schlüssel nur im Header Authorization: Bearer, nie in einer URL. Jeder Schlüssel darf "
                 "{api_rate} Anfragen pro Minute stellen; wiederholte Fehlversuche werden je Client-IP begrenzt."),
            ],
        },
        "security": {
            "title": "Sicherheit",
            "li": [
                ("Passwörter: PBKDF2-SHA256 mit {pbkdf2} Iterationen und einem eigenen Salt pro Passwort; mindestens 8 "
                 "Zeichen."),
                ("Sitzungen: ein HS256-signiertes Token in einem HttpOnly-Cookie mit SameSite=Lax (über HTTPS mit "
                 "Secure) für {session_days} Tage; [[ops.signOutAll]], eine Passwortänderung oder ein Zurücksetzen des "
                 "Passworts sowie ein Rollenwechsel machen alle älteren Sitzungen ungültig."),
                ("Zwei-Faktor-Anmeldung: TOTP mit {mfa_digits}-stelligen Codes und {recovery} einmal verwendbaren "
                 "Wiederherstellungscodes ([[ops.mfaSetup]]); in der Produktion Pflicht für die Konsole des "
                 "Plattform-Administrators."),
                ("Gespeicherte geheime Zugangsdaten (Zugriffstoken der Netzwerke, eigene Anbieterschlüssel) werden mit "
                 "AES-256-GCM verschlüsselt; API-Schlüssel werden nur als Hash gespeichert und einmal angezeigt."),
                ("Serverseitige Abrufe von URLs, die Nutzer angeben, laufen durch einen SSRF-Schutz: nur öffentliche "
                 "Adressen, die Verbindung geht direkt an die geprüfte IP-Adresse (kein DNS-Rebinding), jede Weiterleitung wird "
                 "erneut geprüft, mit Größen- und Zeitlimits."),
                ("Seiten senden eine Content-Security-Policy mit einer Skript-Nonce pro Antwort; Werte, die das Studio "
                 "als HTML ausgibt, werden maskiert."),
            ],
        },
        "privacy": {
            "title": "Datenschutz, Daten und Cookies",
            "p": [
                ("Die Daten der Arbeitsbereiche speichert {host_provider} in der EU ({host_location}, {host_region}). "
                 "Anweisungen und Markenmaterial werden an KI-Anbieter gesendet, um Texte, Bilder und Videos zu "
                 "erstellen; einige davon sitzen außerhalb der EU. Einzelheiten, Auftragsverarbeiter und Rechte: "
                 "[Datenschutzerklärung](/privacy)."),
                ("Der Inhaber kann den Arbeitsbereich exportieren ([[ops.export]], eine ZIP-Datei mit Marken, "
                 "Kampagnen, Beiträgen und Medien) oder löschen ([[ops.delete]]: Passwort, das Wort DELETE und, falls "
                 "aktiv, der Zwei-Faktor-Code; Mitglieder, Marken, Medien und Verbindungen werden gelöscht und das "
                 "Abonnement wird gekündigt)."),
                ("AdPilot setzt keine Tracking-, Analyse- oder Werbe-Cookies, daher wird keine Einwilligung abgefragt; "
                 "ein kurzer Hinweis teilt dies mit. Was im Browser gespeichert wird:"),
            ],
        },
        "legal": {
            "title": "Widerruf, Meldungen und KI-Transparenz",
            "li": [
                ("Widerruf (Verbraucher in der EU, 14 Tage): Die Schaltfläche „{withdraw_label}“ in der Fußzeile "
                 "jeder Seite und [[bill.withdraw]] in der Ansicht [[bill.nav]] öffnen die [Widerrufsseite](/withdraw). "
                 "Hat der Verbraucher verlangt, dass die Leistung sofort beginnt, werden der genutzte Anteil des Zeitraums und die verbrauchten "
                 "Credits einbehalten und der Rest erstattet; der Arbeitsbereich wechselt dann in den Tarif Free."),
                ("Rechtswidrige Inhalte (Gesetz über digitale Dienste der EU): Jede Person kann sie ohne Konto auf der "
                 "[Meldeseite](/report) melden."),
                ("KI-Transparenz (Artikel 50 Absatz 2 der KI-Verordnung der EU): Creatives mit einem KI-generierten "
                 "Bild, generierte Hintergründe und jedes gerenderte Video mit KI-Filmmaterial, einem generierten Bild "
                 "oder einer synthetischen Sprecherstimme tragen den IPTC Digital Source Type in den XMP-Metadaten: "
                 "trainedAlgorithmicMedia für unveränderte Modellausgaben (Hintergründe, generierte Videoclips, den "
                 "Animate-Clip, Presenter-Spots) und compositeSynthetic für zusammengesetzte Inhalte mit einem generierten "
                 "Anteil "
                 "(Creatives, Bilder aus dem Produktfoto-Studio mit generierter Szene, zusammengesetzte Spots). Ein "
                 "Bild oder Spot, in dem nichts generiert ist, wird nicht gekennzeichnet. Generierte Texte tragen einen "
                 "Herkunftsnachweis (ai_generated, digitalSourceType, generator, created) in REST- und MCP-Antworten, "
                 "im ZIP-Download des Studios (copy.csv und provenance.json) und im Datenexport; Bilder aus dem "
                 "Produktfoto-Studio und gerenderte Videos tragen denselben Nachweis in ihren Job-Ergebnissen, und der "
                 "Nachweis eines Presenter-Spots enthält zusätzlich deep_fake: true. Beim Veröffentlichen wird die "
                 "netzwerkeigene KI-Kennzeichnung gesetzt, wo dessen API eine anbietet ({ai_label_networks})."),
                ("Sichtbarer Hinweis (Artikel 50 Absatz 4): Realistische synthetische Inhalte offenzulegen, ist Pflicht "
                 "desjenigen, der sie veröffentlicht. [[kit.aiLabel]] unter [[nav.brandkit]] (standardmäßig aus) fügt "
                 "jedem Beitragstext, den AdPilot für diese Marke einplant, einen Hinweis hinzu, in der ersten Sprache "
                 "der Marke oder mit dem eigenen Text der Marke; solange er aus ist, bleiben Beitragstexte "
                 "unverändert. Das Presenter-Formular zeigt, ob der Hinweis für die gewählte Marke eingeschaltet "
                 "ist."),
                "Anbieter: {company}, {email}. Alle Angaben: [Impressum](/legal), [AGB](/terms).",
            ],
        },
    },
}
