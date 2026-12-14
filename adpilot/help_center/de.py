"""Hilfe-Center, Deutsch (Sie-Form). Auszeichnung: ``{fact}``, ``[[studio.schlüssel]]``,
``[Text](/pfad)`` (siehe :mod:`adpilot.kb`). Dieselben Schlüssel wie ``en.py``."""

C = {
    "ui": {
        "title": "Hilfe-Center",
        "description": ("AdPilot-Hilfe: Schritt-für-Schritt-Anleitungen zum Erstellen, Bearbeiten und Veröffentlichen "
                        "von Kampagnen, zu Teams und Kunden, Abrechnung und Umsatzsteuer sowie zu Ihrem Konto und "
                        "Ihren Daten."),
        "kick": "Hilfe-Center",
        "lead": ("Kurze Schritt-für-Schritt-Anleitungen zum Studio. Schaltflächen und Menüs sind genau so benannt, wie "
                 "sie im Studio in Ihrer Sprache erscheinen."),
        "toc": "Auf dieser Seite",
        "nav_label": "Bereiche der Hilfe",
        "nav_home": "Startseite", "nav_docs": "Dokumentation", "nav_pricing": "Preise", "nav_studio": "Studio öffnen",
        "lang_label": "Sprache",
        "steps": "Schritte",
        "skip": "Zum Inhalt springen",
        "networks_h": "Netzwerke, in denen Sie veröffentlichen können",
        "partner_note": "nach Freigabe von AdPilot durch das Netzwerk",
        "perms_h": "Berechtigungen, die Sie vergeben können",
        "statuses_h": "Status von Beiträgen",
        "storage_h": "Was AdPilot in Ihrem Browser speichert",
        "addons_h": "Credit-Pakete und Zusatzoptionen",
        "addons_note": ("Preise inklusive der Umsatzsteuer Ihres Landes finden Sie auf der [Preisseite](/#pricing). "
                        "Eine zusätzliche Marke oder ein zusätzlicher Platz setzt einen kostenpflichtigen Tarif voraus."),
        "more_docs": "Technische Details: [Dokumentation](/docs).",
        "top": "Nach oben",
    },
    "groups": {
        "start": "Erste Schritte",
        "create": "Anzeigen erstellen",
        "publish": "Veröffentlichen",
        "team": "Team und Kunden",
        "billing": "Tarife und Abrechnung",
        "account": "Konto, Datenschutz und Sicherheit",
    },
    "articles": {
        "account": {
            "title": "Konto erstellen und anmelden",
            "intro": ("Jedes neue Konto erhält einen eigenen, privaten Arbeitsbereich im Tarif Free, dessen Inhaber Sie "
                      "sind. Kolleginnen und Kollegen treten Ihrem Arbeitsbereich per Einladung bei."),
            "steps": [
                "Öffnen Sie das [Studio](/app) und wählen Sie [[auth.createOne]].",
                ("Geben Sie Ihren Namen, Ihre E-Mail-Adresse und ein Passwort mit mindestens 8 Zeichen ein, setzen Sie "
                 "das Häkchen zur Annahme der Bedingungen und der Datenschutzerklärung und klicken Sie auf "
                 "[[auth.signupBtn]]."),
                ("Im Tarif Free werden Sie unter Umständen gebeten, Ihre E-Mail-Adresse vor der ersten Kampagne mit "
                 "einem {code_digits}-stelligen Code zu bestätigen. Der Code ist {code_min} Minuten gültig."),
                ("Beim nächsten Mal melden Sie sich mit [[auth.loginBtn]] an. Falls Sie Ihr Passwort vergessen haben, "
                 "wählen Sie [[ops.forgot]]: Wir senden Ihnen per E-Mail einen Link, der {reset_min} Minuten gültig "
                 "ist."),
                ("Ist die Zwei-Faktor-Anmeldung aktiv, geben Sie den Code aus Ihrer Authenticator-App unter "
                 "[[ops.mfaCode]] ein."),
            ],
            "notes": [
                ("Von einer Kollegin oder einem Kollegen eingeladen? Öffnen Sie den Link in der Einladungs-E-Mail "
                 "({invite_days} Tage gültig), wählen Sie Namen und Passwort und klicken Sie auf [[ops.join]]. Eine "
                 "E-Mail-Adresse, die bereits ein AdPilot-Konto hat, kann nicht in einen anderen Arbeitsbereich "
                 "eingeladen werden."),
            ],
        },
        "first": {
            "title": "Ihre erste Kampagne mit zwei Klicks",
            "intro": ("Fügen Sie die Adresse Ihrer Website ein und klicken Sie auf eine Schaltfläche. AdPilot liest die "
                      "Website, speichert Ihre Marke und textet und gestaltet die Anzeigen."),
            "steps": [
                "Öffnen Sie [[nav.studio]] im Menü.",
                "Fügen Sie Ihre Adresse in [[qc.urlLabel]] ein und klicken Sie auf [[qc.go]].",
                ("Eine Fortschrittsanzeige zeigt jeden Schritt: [[run.stage.read]], [[run.stage.save]], "
                 "[[run.stage.plan]] und [[run.stage.write]]. [[run.stop]] bricht die noch nicht abgeschlossenen "
                 "Anfragen ab."),
                ("AdPilot wählt das Ziel anhand Ihrer Website, bis zu zwei Ihrer verbundenen Netzwerke (Meta, wenn "
                 "keines verbunden ist), die erste Sprache Ihrer Website und bis zu drei Varianten pro Netzwerk – nie "
                 "mehr KI-Bilder, als Ihre Credits abdecken."),
                ("Jede Anzeige erscheint, sobald sie fertig ist. Schlägt eine fehl, klicken Sie dort auf "
                 "[[slot.retry]]. [[card.regen]] ersetzt eine Anzeige durch eine neue und verbraucht höchstens einen "
                 "Credit."),
            ],
            "notes": [
                ("Wenn Sie keine Credits mehr haben, schreibt AdPilot weiterhin die Texte und erstellt statt KI-Bildern "
                 "kostenlose Grafiken in Ihrem Markenauftritt. Texte kosten nie Credits."),
                ("Gehört die Adresse bereits zu einer Ihrer Marken, wird diese Marke wiederverwendet. Vor dem "
                 "Generieren können Sie Ziel, Netzwerke, 1 bis {max_variants} Varianten und die Sprache trotzdem "
                 "selbst festlegen."),
            ],
        },
        "publishall": {
            "title": "Alle veröffentlichen und Rückgängig",
            "intro": ("Ein Klick plant jede Variante in den Konten ihres eigenen Netzwerks ein, zu gut verteilten "
                      "Zeiten."),
            "steps": [
                "Wenn die Anzeigen fertig sind, klicken Sie über den Ergebnissen auf [[res.publishAll]].",
                ("Jede Variante geht nur an die verbundenen Konten ihres eigenen Netzwerks: eine Meta-Variante an Ihre "
                 "Facebook-Seite und Ihr Instagram-Konto, eine LinkedIn-Variante nur an LinkedIn."),
                ("Der erste Beitrag erscheint frühestens in {lead} Minuten, danach höchstens ein Beitrag alle "
                 "{spacing} Stunden pro Konto, nur zwischen {win_start} und {win_end} Uhr in der Zeitzone Ihrer Marke "
                 "(oder Ihres Browsers), mit {stagger} Minuten Abstand zwischen den Netzwerken."),
                ("Eine Meldung zeigt, wie viele Beiträge geplant wurden und wann der erste erscheint, mit "
                 "[[pub.undo]] und [[pub.viewCalendar]]."),
                ("[[pub.undo]] storniert alles, was noch nicht online ist, und gibt Ihnen die Veröffentlichungen "
                 "zurück. Bereits veröffentlichte oder gerade gesendete Beiträge bleiben bestehen; die Meldung weist "
                 "darauf hin."),
            ],
            "notes": [
                ("Varianten werden übersprungen, wenn für ihr Netzwerk kein Konto verbunden ist, das Netzwerk AdPilot "
                 "noch freigeben muss oder das Veröffentlichungslimit Ihres Tarifs erreicht ist; die Meldung nennt den "
                 "Grund. Sie benötigen die Berechtigung [[perm.campaigns.manage]]."),
            ],
        },
        "brandkit": {
            "title": "Brand Kit",
            "intro": ("Alles, was AdPilot nutzt, um wie Ihre Marke zu klingen und auszusehen. Änderungen gelten ab der "
                      "nächsten Kampagne."),
            "steps": [
                "Öffnen Sie [[nav.brandkit]] im Menü.",
                "[[kit.identity]]: Name, Website, Slogan, Beschreibung und Zielgruppe.",
                ("[[kit.voice]]: Tonalität, [[kit.valueProps]], [[kit.products]], [[kit.banned]] und "
                 "[[kit.notes]]."),
                ("[[kit.look]]: Primär-, Akzent-, Hintergrund- und Textfarbe, die Schriften für Überschriften und "
                 "Fließtext sowie Ihr Logo ([[kit.uploadLogo]])."),
                "Klicken Sie auf [[kit.save]].",
            ],
            "notes": [
                ("Der Texter vermeidet die Wörter unter [[kit.banned]], und der Editor warnt Sie, wenn ein Text eines "
                 "davon enthält."),
            ],
        },
        "editor": {
            "title": "Anzeige bearbeiten: Ebenen, Formate, Text und Hintergrund",
            "intro": ("Jede Anzeige gibt es in vier Formaten: Feed 4:5, Quadrat 1:1, Story 9:16 und Querformat 1,91:1. "
                      "Jedes Format wird separat gespeichert, mit eigenem Versionsverlauf."),
            "steps": [
                "Klicken Sie bei einer Anzeige auf [[card.edit]].",
                ("[[ed.design]]: Verschieben und bearbeiten Sie Text-, Button-, Logo-, Form- und Bildebenen. "
                 "[[ed.safe]] zeigt, wo jedes Netzwerk das Bild verdecken kann, und [[ed.applyAll]] überträgt das "
                 "Layout auf alle anderen Formate."),
                ("[[ed.copy]]: Überschrift, Haupttext, Beschreibung, Button und Hashtags, mit den Zeichenzählern jedes "
                 "Netzwerks. [[ed.saveCopy]] prüft den Text erneut anhand Ihrer Markenregeln."),
                ("[[ed.background]]: [[ed.bgUpload]], [[ed.bgOriginal]], eine Markenfarbe oder [[ed.bgGenerate]] für "
                 "einen neuen KI-Hintergrund ohne Text ({img_std} Credit oder das Kontingent Ihres eigenen "
                 "Schlüssels)."),
                ("[[ed.history]] listet die gespeicherten Versionen auf, damit Sie zurückgehen können. Klicken Sie auf "
                 "[[ed.save]] und dann auf [[ed.export]], um das Bild herunterzuladen."),
            ],
            "notes": [
                ("Direkt an der Anzeige: [[xpl.action]] bearbeitet alle Formate auf einmal, [[ext.copyCaption]] "
                 "kopiert den Text, und [[ip.scoreTitle]] bewertet die Anzeige von 0 bis 100 mit [[ip.fixes]]. Eine "
                 "ältere Anzeige, deren Text Teil des Bildes ist, lässt sich mit [[ed.rebuild]] in Ebenen umwandeln."),
            ],
        },
        "product": {
            "title": "Produktfoto-Studio",
            "intro": ("Aus einem einzigen Produktfoto werden Packshots und Lifestyle-Szenen für Ihre "
                      "Anzeigen, wobei das echte Produkt erhalten bleibt."),
            "steps": [
                "Öffnen Sie [[px.nav]] und wählen Sie optional die Marke.",
                ("[[px.photo]]: Klicken Sie auf [[px.pick]] und laden Sie ein scharfes Foto des Produkts "
                 "hoch."),
                ("[[px.scenes]]: Wählen Sie bis zu {px_scenes} vorgefertigte Szenen oder beschreiben Sie "
                 "eine Szene unter [[px.custom]]."),
                ("[[px.mode]]: [[px.modeComposite]] behält die echten Produktpixel auf einer generierten "
                 "Szene; [[px.modeEdit]] lässt ein Bildmodell die Szene um das Produkt malen, und ein "
                 "Ergebnis, das das Produkt verändert, wird durch eine generierte Szene ersetzt."),
                ("Klicken Sie auf [[px.make]]. Die Bilder erscheinen unter [[px.results]] und in Ihren "
                 "Medien; [[px.download]] speichert ein Bild."),
            ],
            "notes": [
                ("Jedes KI-Bild, das ein Durchlauf erzeugt, wird wie ein KI-Bild in der gewählten Qualität "
                 "berechnet; eine fehlgeschlagene Szene kostet nichts. Bei [[px.modeEdit]] wird eine "
                 "Bearbeitung, die abgelehnt wird, weil sie das Produkt verändert hat, als ein Bild plus "
                 "die erzeugte Ersatzszene berechnet (zwei Bilder für diese Szene). Was ein Durchlauf "
                 "nicht verbraucht, erhalten Sie zurück. Mit Ihrem eigenen OpenAI- oder "
                 "Gemini-Schlüssel in einem bezahlten Tarif nutzt der Durchlauf nur Ihren Schlüssel und "
                 "Ihr Kontingent für eigene Schlüssel."),
                ("Bilder mit einer generierten Szene tragen in der Datei die maschinenlesbare "
                 "KI-Kennzeichnung (den IPTC-Digital-Source-Type compositeSynthetic)."),
            ],
        },
        "remix": {
            "title": "Anzeigen-Remix",
            "intro": ("Eine neue Anzeige aus einer vorhandenen: Geben Sie einem Ihrer Bilder einen neuen Stil, klonen "
                      "Sie das Format eines Referenzvideos mit Ihrem eigenen Produkt oder verleihen Sie Ihrem eigenen "
                      "Clip einen neuen Look. Remixe laufen immer über AdPilot-Credits, nie über Ihre eigenen Schlüssel."),
            "steps": [
                "Öffnen Sie [[rx.nav]] und wählen Sie [[rx.tab.static]], [[rx.tab.clone]] oder [[rx.tab.restyle]].",
                ("[[rx.tab.static]]: Laden Sie eines Ihrer Bilder hoch, beschreiben Sie, was sich ändern soll, und "
                 "fügen Sie optional bis zu {remix_refs} Produktbilder hinzu, die die Engine originalgetreu halten "
                 "muss. {remix_credits} Credits pro Bild."),
                ("[[rx.tab.clone]]: Laden Sie ein Referenzvideo hoch (MP4, bis {video_upload_mb} MB), beschreiben Sie "
                 "die neue Anzeige oder schreiben Sie ihr Skript, wählen Sie die Länge (bis {clone_max_s} Sekunden) und "
                 "setzen Sie das Häkchen bei der Rechtebestätigung. {clone_credits} Credits pro angefangenem "
                 "{block_s}-Sekunden-Block, {clone_hd_credits} in HD."),
                ("[[rx.tab.restyle]]: Laden Sie Ihren eigenen Clip hoch (bis {restyle_max_s} Sekunden werden "
                 "verwendet), beschreiben Sie den neuen Look und setzen Sie das Häkchen bei der Rechtebestätigung. "
                 "{restyle_credits} Credits, {restyle_hd_credits} in HD; der Originalton bleibt, sofern Sie "
                 "[[rx.keepAudio]] nicht ausschalten."),
                ("Drücken Sie die Schaltfläche. Beschreibung und Skript durchlaufen zuerst den Compliance-Schutz mit "
                 "den eigenen Regeln der Marke: Ein blockierter Text wird abgelehnt, bevor ein Credit bewegt wird, mit "
                 "den Gründen in einer Liste. Das Ergebnis erscheint unter [[rx.recent]] und in Ihrer Galerie oder bei "
                 "Ihren Videos; ein fehlgeschlagener Remix wird erstattet."),
            ],
            "notes": [
                ("Klonen Sie nur Anzeigen, die Ihnen gehören oder für die Sie eine Lizenz besitzen; die Bestätigung "
                 "wird mit dem Remix gespeichert. Ein Klon ist neues KI-Material und trägt die maschinenlesbare "
                 "KI-Markierung in der Datei (trainedAlgorithmicMedia); ein umgestalteter Clip oder ein remixtes Bild "
                 "wird als Bearbeitung Ihres eigenen Materials markiert (compositeSynthetic). Wenn Sie einen Klon "
                 "veröffentlichen, weisen Sie darauf hin, dass er KI-generiert ist."),
                "Der Bild-Remix ist ab dem Plan Creator enthalten, Klonen und Umgestalten ab dem Plan Business.",
            ],
        },
        "cartoon": {
            "title": "Cartoon-Stil und Maskottchen",
            "intro": ("Jedes Ihrer Bilder als Cartoon neu gezeichnet — {cartoon_styles} Looks, Ihr Produkt und Ihr "
                      "Text bleiben wie sie sind — und ein eigenes Maskottchen, das Ihre Marke behält und in jedes "
                      "Bild setzen kann. Beides läuft über AdPilot-Credits, nie über Ihre eigenen Schlüssel."),
            "steps": [
                "Öffnen Sie [[ct.nav]] und wählen Sie [[ct.tab.still]] oder [[ct.tab.mascots]].",
                ("[[ct.tab.still]]: Laden Sie eines Ihrer Bilder hoch, wählen Sie einen Look, ergänzen Sie optional "
                 "einen kurzen Hinweis und ein Format, und wählen Sie unter [[ct.mascot]] ein Maskottchen, wenn "
                 "die Marke eines hat. {cartoon_credits} Credits pro Bild; das Ergebnis erscheint unter "
                 "[[ct.recent]] und in Ihrer Galerie."),
                ("[[ct.tab.mascots]]: Geben Sie dem Maskottchen einen Namen, beschreiben Sie es (oder laden Sie "
                 "eine vorhandene Zeichnung hoch) und drücken Sie die Schaltfläche. Die Engine zeichnet ein "
                 "Basisbild und {mascot_poses} weitere Posen derselben Figur — einmalig {mascot_credits} Credits "
                 "pro Maskottchen. Klicken Sie auf ein Bild des Bogens, damit jedes Cartoon-Bild es kopiert "
                 "([[ct.m.useRef]])."),
                ("Ihr Hinweis und die Beschreibung des Maskottchens durchlaufen zuerst den Compliance-Schutz mit "
                 "den Regeln der Marke: Ein blockierter Text wird abgelehnt, bevor ein Credit bewegt wird, mit den "
                 "Gründen. Ein fehlgeschlagenes Bild oder Maskottchen wird erstattet."),
            ],
            "notes": [
                ("Der Free-Plan enthält {cartoon_trial} Cartoon-Bilder zum Ausprobieren; wie seine anderen Bilder "
                 "tragen sie ein Wasserzeichen. Maskottchen sind ab dem Creator-Plan enthalten, mit einer vom Plan "
                 "festgelegten Anzahl pro Marke."),
                ("Zwei hauseigene Engines zeichnen die Bilder in Ausfallreihenfolge; ein Maskottchen-Bogen ist "
                 "neues synthetisches Bildmaterial und trägt in jeder Datei die maschinenlesbare KI-Kennzeichnung "
                 "(trainedAlgorithmicMedia), ein Cartoon-Bild ist als Bearbeitung Ihres eigenen Bildes markiert "
                 "(compositeSynthetic)."),
            ],
        },
        "video": {
            "title": "Videospots",
            "intro": ("Videos von {min_s} bis {max_s} Sekunden mit Sprecherstimme, Musik, Untertiteln und Endkarte, "
                      "bearbeitet auf einer Zeitleiste. Video ist in den kostenpflichtigen Tarifen enthalten, nicht im "
                      "Tarif Free."),
            "steps": [
                "Öffnen Sie [[vx.nav]] und klicken Sie auf [[vx.new]].",
                ("Wählen Sie Marke, Plattform, Länge, Format und Qualität sowie optional Sprecherstimme, Musik und ein "
                 "kurzes Briefing und klicken Sie dann auf [[vx.direct]], um zuerst das Storyboard zu prüfen, oder "
                 "auf [[vx.create]], um sofort zu rendern."),
                ("Unter [[vx.sb.title]] ist noch nichts gerendert oder abgerechnet: Ändern Sie Bildschirmtext, "
                 "Sprechertext und Shot-Prompts jeder Szene, ordnen Sie Szenen neu oder entfernen Sie sie, und "
                 "klicken Sie dann auf [[vx.render]]. Die Fußzeile zeigt, was das erste Rendern kostet."),
                ("Credits je angefangene {block_s} Sekunden: Motion Graphic {w_motion} (Markenbilder und Text, ohne "
                 "KI-Filmmaterial), Entwurf {w_draft}, Standard {w_standard}, Premium {w_premium}, 4K {w_4k}."),
                ("Ziehen Sie in der [[vx.timeline]] des Editors die Szenen, um sie neu anzuordnen, und ändern Sie "
                 "Text, Sprechertext, Shot-Beschreibung und Länge jeder Szene; fügen Sie [[vx.captions]] hinzu und "
                 "legen Sie die [[vx.endCard]] fest."),
                ("[[vx.capStyle]] unter [[vx.captions]] bestimmt, wie sie gezeichnet werden: [[vx.cs.box]] (ganze Sätze "
                 "auf dunkler Box), [[vx.cs.highlight]] (das gerade gesprochene Wort leuchtet in der Akzentfarbe), "
                 "[[vx.cs.oneword]] (ein großes Wort nach dem anderen), [[vx.cs.slam]] (zwei riesige Wörter in "
                 "Großbuchstaben, zentriert) und [[vx.cs.topline]] (eine dezente Zeile nahe dem oberen Rand, das "
                 "Schlüsselwort in der Akzentfarbe). Mit einem AdPilot-Sprecher folgen die Wörter der Sprache; sonst "
                 "wird ihr Timing aus dem Text geschätzt."),
                ("[[vx.saveRender]] erstellt nur die geänderten Shots neu und berechnet nur diese. Änderungen an Text "
                 "oder Reihenfolge sind kostenlos."),
                ("[[vx.animate]] an einer Anzeige macht aus ihrem Bild einen Clip von {animate_card_s} "
                 "Sekunden ohne Endkarte und ohne Ton, berechnet als ein Videoblock von {block_s} "
                 "Sekunden, in Standardqualität ({w_standard} Credits), sofern verfügbar. Der Clip öffnet "
                 "sich unter [[vx.nav]]."),
                ("[[vx.pr]]: Eine Person aus Ihrem Foto spricht Ihr Skript (bis zu {pr_chars} Zeichen) mit "
                 "einer AdPilot-Stimme. Presenter-Spots laufen immer über AdPilot-Credits, nie über Ihre "
                 "eigenen Schlüssel: Qualität Standard, {w_standard} Credits je angefangene {block_s} "
                 "Sekunden Sprache."),
                ("[[vx.cast.tab]]: Statt eines Fotos beschreiben Sie einen Presenter, und AdPilot castet eine "
                 "synthetische Person für die Marke (vier Porträts, einmalig {cast_credits} Credits); die Marke "
                 "hält so viele Presenter, wie ihr Plan erlaubt, und dreht sie immer wieder. Die Stufe Premium "
                 "({w_premium} Credits je angefangene {block_s} Sekunden) ist ab dem Plan Business enthalten."),
            ],
            "notes": [
                ("Vor dem letzten Durchgang wird jeder Untertitel geprüft: Er bleibt in der sicheren Zone der Plattform "
                 "(wo auf einem Reel die Schaltflächen und die Beschreibung der App liegen), behält lesbare Größe und "
                 "Kontrast, verdeckt nie Logo, Überschrift oder Wasserzeichen und läuft nie über die Abschlusskarte. Ein "
                 "Untertitel, der durchfallen würde, wird an die nächste freie Stelle verschoben oder vergrößert, nie "
                 "entfernt; die Vorschau zeigt, wie viele verschoben wurden."),
                ("Ein Shot, den keine Video-Engine erstellen konnte, wird durch eine Markenfarbe ersetzt und nicht "
                 "berechnet; schlägt das gesamte Rendering fehl, erhalten Sie die Credits zurück."),
                ("Jedes generierte Video trägt in der MP4-Datei die maschinenlesbare KI-Kennzeichnung. Ein "
                 "Presenter-Spot zeigt eine realistische Person, die Worte sagt, die sie nie gesagt hat, "
                 "und gilt daher als Deepfake: Wenn Sie ihn veröffentlichen, müssen Sie offenlegen, dass "
                 "er KI-generiert ist (Art. 50 Abs. 4 der KI-Verordnung der EU), zum Beispiel mit "
                 "[[kit.aiLabel]] unter [[nav.brandkit]]. Das Presenter-Formular zeigt, ob der Hinweis für "
                 "die Marke eingeschaltet ist."),
            ],
        },
        "intel": {
            "title": "Score, Markengedächtnis, Radar, Märkte und Compliance",
            "intro": "Werkzeuge, die Ihre Anzeigen prüfen und lernen, was für jede Marke funktioniert.",
            "steps": [
                ("[[ip.scoreTitle]]: eine Bewertung von 0 bis 100 mit Aufschlüsselung und [[ip.fixes]]. Das Freigeben "
                 "oder Ablehnen einer Anzeige fließt in das Markengedächtnis ein."),
                ("[[ip.nav.memory]]: Stimme, Tonalität, freigegebene Aussagen, Pflichthinweise, verbotene Wörter, "
                 "Wettbewerber, Produkte und Märkte. Jede Generierung für die Marke liest es; mit [[ip.m.versions]] "
                 "stellen Sie eine frühere Version wieder her, und [[ip.m.preview]] zeigt, was der Texter liest."),
                ("[[ip.nav.radar]]: [[ip.r.scan]] liest die Meta Ad Library (sofern die Plattform sie angebunden hat) "
                 "und die Websites Ihrer Wettbewerber, gruppiert deren Botschaften und zeigt freie Positionierungen. "
                 "[[ip.r.beat]] speichert ein Gegen-Briefing, aus dem Sie generieren können."),
                ("[[ip.nav.markets]]: lokalisierte Kampagnen für {markets} europäische Märkte in {languages} Sprachen, "
                 "mit lokalen Feiertagen. Preise bleiben in ihrer Währung; nichts wird umgerechnet."),
                ("[[ip.nav.compliance]]: prüft Aussagen je Markt und zeigt die KI-Kennzeichnungen jedes Netzwerks. "
                 "[[intel.view]] liest echte Produkte, Preise, Angebote und Bewertungen von Ihrer Website "
                 "([[intel.read]])."),
            ],
            "notes": [],
        },
        "plan": {
            "title": "Eine Kampagne planen: Ziel, Budget, Zeitraum und Märkte",
            "intro": ("[[cp.nav]] macht aus einem Ziel einen datierten Plan von Creatives. Sie geben Ziel, Budget, Zeitraum, "
                      "Netzwerke und Märkte an; AdPilot verteilt die Slots auf drei Phasen (Start, Aufbau, Schub), setzt zwei "
                      "Tage vor jedem lokalen Feiertag ein Creative und teilt das Budget auf die Slots auf."),
            "steps": [
                ("Öffnen Sie [[cp.nav]], klicken Sie auf [[cp.new]], wählen Sie die Marke und füllen Sie [[cp.objective]], "
                 "[[cp.budget]], den Zeitraum, [[cp.cadence]], die Netzwerke und bis zu acht Märkte aus. Klicken Sie auf [[cp.make]]."),
                ("Prüfen Sie die Slots: Jeder hat einen Tag, ein Netzwerk, ein Format, ein Thema und einen Aufhänger. Ändern "
                 "Sie alles direkt in der Liste; ein verschobenes Datum hält den Plan sortiert. [[cp.skip]] nimmt einen Slot "
                 "heraus, ohne ihn zu löschen."),
                ("Rückt der Tag eines Slots näher, klicken Sie auf [[cp.generate]]: Der Slot wird zum Brief, und die Creatives "
                 "werden für dieses Netzwerk und diesen Markt in der Sprache der Marke erzeugt. [[cp.openCreate]] zeigt sie in "
                 "Erstellen zum Bearbeiten, Planen oder Veröffentlichen."),
                ("Jeder geplante Slot erscheint auch im [[pub.calendar]] als gestrichelter Chip. Ziehen Sie ihn auf einen "
                 "anderen Tag, um ihn zu verschieben; klicken Sie ihn an, um den Plan an dieser Stelle zu öffnen."),
            ],
            "notes": [
                ("Die Planung verwendet eine einzige Texterzeugung; die Creatives werden erst beim Erzeugen abgerechnet, Slot für "
                 "Slot, sodass ein Plan Ihr Kontingent nie im Voraus verbraucht. Budgets werden in der Währung der Marke angezeigt "
                 "und teilen Ihre Mediaausgaben auf; AdPilot gibt sie nicht aus."),
            ],
        },
        "connect": {
            "title": "Social-Media-Konten verbinden",
            "intro": ("Sie melden sich auf der Website des jeweiligen Netzwerks an; AdPilot sieht Ihr Passwort nie und "
                      "speichert die Zugriffstoken verschlüsselt. Sie müssen keine Entwickler-App anlegen: Die "
                      "Plattform stellt sie bereit."),
            "steps": [
                ("Facebook und Instagram: Öffnen Sie [[nav.settings]], dann [[pub.connections]], und klicken Sie auf "
                 "[[pub.connect]]. Ihre Seite und das damit verknüpfte Instagram-Professional-Konto werden gemeinsam "
                 "verbunden."),
                ("Ordnen Sie jedes Konto den Marken zu, die es nutzen (ein Konto ohne Marken dient allen Marken), "
                 "wählen Sie [[pub.makeDefault]] und testen Sie die Verbindung mit [[pub.checkConn]]."),
                ("Weitere Netzwerke: Öffnen Sie [[net.title]] in [[nav.settings]], klicken Sie neben dem Netzwerk auf "
                 "[[net.connect]], melden Sie sich dort an und wählen Sie dann die Seite, das Board, den Kanal oder "
                 "den Standort, auf dem veröffentlicht werden soll."),
                "[[pub.disconnect]] bzw. [[net.disconnect]] entfernt eine Verbindung.",
            ],
            "notes": [
                ("{gated_networks} müssen AdPilot zuerst freigeben. Bis dahin zeigt der Bereich statt [[net.connect]] "
                 "an, dass eine Freigabe nötig ist, und Beiträge an diese Netzwerke werden abgelehnt, bevor sie eine "
                 "Veröffentlichung verbrauchen. [[net.unavailable]] bedeutet, dass die Plattform das Netzwerk noch "
                 "nicht freigeschaltet hat. Nur der Inhaber des Kontos kann Netzwerke verbinden."),
            ],
        },
        "sheet": {
            "title": "Veröffentlichungsfenster: Ziele, Texte und Zeiten",
            "intro": ("Für die volle Kontrolle über eine Anzeige oder ein ganzes Set: wohin sie geht, mit welchem Text "
                      "und wann."),
            "steps": [
                "Klicken Sie bei einer Anzeige auf [[card.publish]] oder über den Ergebnissen auf [[res.publishMore]].",
                ("[[pub.destinations]]: Wählen Sie die verbundenen Konten aus. Ein Konto, das neu verbunden werden muss "
                 "oder auf die Freigabe des Partners wartet, zeigt statt eines Kontrollkästchens den Grund an."),
                ("Passen Sie den [[pub.caption]] je Netzwerk an (Länge und Hashtags werden geprüft) und wählen Sie das "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] oder [[pub.fmt.story]], "
                 "soweit das Netzwerk es erlaubt."),
                ("Wählen Sie [[pub.now]] oder [[pub.schedule]] mit Datum, Uhrzeit und [[pub.timezone]]. "
                 "[[pub.allVariants]] sendet alle Varianten des Sets."),
                ("[[pub.check]] zeigt eine Vorschau je Netzwerk, Probleme mit den Medien und die geplanten Zeiten. "
                 "Klicken Sie anschließend auf [[pub.publish]]."),
            ],
            "notes": [
                ("Jedes Ziel ist ein Beitrag und verbraucht eine Veröffentlichung. Facebook-Beiträge, die {fb_min} "
                 "Minuten bis {fb_max_days} Tage im Voraus geplant sind, werden in der Regel an den eigenen Planer von "
                 "Facebook übergeben ([[pub.status.scheduled_remote]]); alle anderen sendet der Planer von AdPilot."),
            ],
        },
        "calendar": {
            "title": "Content-Kalender",
            "intro": "Alles Geplante und Veröffentlichte, nach Monat oder Woche.",
            "steps": [
                ("Öffnen Sie [[pub.calendar]]. Wechseln Sie zwischen [[pub.month]] und [[pub.week]] und filtern Sie "
                 "nach Status oder nach [[pub.thisBrand]] / [[pub.allBrandsFilter]]."),
                ("Ziehen Sie einen Beitrag auf einen anderen Tag, um ihn neu zu planen. Liegt der neue Tag in einem "
                 "anderen Abrechnungszeitraum, wandert seine Veröffentlichung mit; ist dieser Zeitraum voll, wird die "
                 "Verschiebung abgelehnt."),
                ("Klicken Sie auf einen Beitrag, um Status und Versuche zu sehen, ihn mit [[pub.viewPost]] zu öffnen "
                 "oder [[pub.retry]], [[pub.reschedule]] und [[pub.delete]] zu verwenden."),
            ],
            "notes": [
                ("Ein Versand, der aus einem vorübergehenden Grund fehlschlägt, wird automatisch wiederholt, bis zu "
                 "{retries} Versuche mit wachsenden Pausen. Ein bei Facebook geplanter Beitrag wird erst entfernt, "
                 "wenn Facebook dies bestätigt."),
            ],
        },
        "holds": {
            "title": "Wie Veröffentlichungen gezählt werden",
            "intro": ("Eine Veröffentlichung ist ein Beitrag an ein Ziel. Ihr Tarif enthält eine bestimmte Anzahl von "
                      "Veröffentlichungen pro Zeitraum."),
            "steps": [
                ("Eine Veröffentlichung wird reserviert, wenn Sie einen Beitrag planen, und zwar im "
                 "Abrechnungszeitraum, in dem der Beitrag erscheint. Für den nächsten Monat geplante Beiträge "
                 "verbrauchen nicht die Veröffentlichungen dieses Monats."),
                ("Rückgängig machen, Stornieren oder Löschen eines Beitrags vor seinem Erscheinen gibt die "
                 "Veröffentlichung zurück, ebenso ein fehlgeschlagener Versuch."),
                ("Beiträge, die auf die Freigabe eines Kunden warten, halten ihre Veröffentlichung ebenfalls, bis sie "
                 "freigegeben oder storniert werden."),
                ("[[bill.nav]] zeigt, wie viele Veröffentlichungen verbraucht und wie viele in diesem und den "
                 "folgenden Zeiträumen bereits geplant sind."),
            ],
            "notes": [
                ("Der Tarif Free enthält {free_publishes} Veröffentlichungen pro Monat. Die Veröffentlichungen des "
                 "Tarifs erneuern sich in jedem Zeitraum; ein gekauftes Paket mit 100 Veröffentlichungen wird "
                 "übertragen."),
            ],
        },
        "ads": {
            "title": "Bezahlte Anzeigen bei Meta",
            "intro": ("Bezahlte Kampagnen lassen sich derzeit bei {paid_networks} starten. Jede Kampagne wird pausiert "
                      "angelegt, und es wird nichts ausgegeben, bis Sie sie aktivieren."),
            "steps": [
                ("Öffnen Sie [[nav.settings]], dann [[ag.adAccounts]]: Verbinden Sie Ihr Meta-Werbekonto und wählen "
                 "Sie Werbekonto, Seite und Pixel."),
                ("Legen Sie die Ausgabenlimits in der Währung Ihres Werbekontos fest: pro Start und Tag, für alle "
                 "Kampagnen pro Tag und pro Monat. Ein Start wird abgelehnt, solange die Limits nicht gesetzt sind."),
                ("Klicken Sie in [[ag.ads]] auf [[ag.launch]], geben Sie Marke, Ziel, Tagesbudget, Länder, "
                 "Landingpage und Text an und prüfen Sie die Vorschau."),
                ("Bestätigen Sie mit der angezeigten Phrase, die Sie eintippen, und Ihrem Passwort "
                 "([[ag.confirmLaunch]]). [[ag.activate]] fragt erneut nach Ihrem Passwort und prüft die Limits."),
            ],
            "notes": [
                ("[[ag.mode]]: [[ag.modeOff]], [[ag.modeAsk]] oder [[ag.modeAuto]] in {auto_plans} (der Inhaber "
                 "bestätigt mit Passwort). Ist das Monatslimit erreicht, werden aktive Kampagnen pausiert. Meta "
                 "belastet die Werbeausgaben Ihrem eigenen Werbekonto. Sie benötigen die Berechtigung "
                 "[[perm.ads.spend]]."),
            ],
        },
        "team": {
            "title": "Teammitglieder und Berechtigungen",
            "intro": ("Ein Arbeitsbereich hat einen Inhaber und, in Tarifen mit mehr als einem Platz, Mitglieder und "
                      "Betrachter. Die Plätze je Tarif stehen in der Tariftabelle unter [[bill.nav]]."),
            "steps": [
                ("Per E-Mail einladen: Öffnen Sie [[nav.settings]], dann [[ops.invites]], tragen Sie "
                 "[[ops.inviteEmail]] ein und klicken Sie auf [[ops.sendInvite]]. Der Link ist {invite_days} Tage "
                 "gültig; offene Einladungen zählen als Plätze und lassen sich mit [[ops.revoke]] zurückziehen."),
                ("Oder fügen Sie jemanden direkt unter [[set.team]] mit [[team.invite]] und einem ersten Passwort "
                 "hinzu, das die Person nach der Anmeldung ändert."),
                ("Setzen Sie für jedes Mitglied die gewünschten Berechtigungen. [[role.owner]]: alles. "
                 "[[role.member]]: arbeitet im Studio mit den gesetzten Berechtigungen. [[role.viewer]]: kann "
                 "ansehen, nicht ändern."),
            ],
            "notes": [
                ("Sie können nur Berechtigungen vergeben, die Sie selbst haben, niemand ändert die eigenen, und nur der "
                 "Inhaber vergibt [[perm.members.manage]]. Jede Änderung wird im Audit-Protokoll des Arbeitsbereichs "
                 "festgehalten."),
            ],
        },
        "clients": {
            "title": "Kunden, Freigaben und Prüf-Links",
            "intro": ("In {agency_plans}: ein Bereich pro Kunde (im Rahmen Ihres Markenlimits), mit Freigabe durch den "
                      "Kunden, bevor etwas veröffentlicht wird."),
            "steps": [
                ("Öffnen Sie [[ag.clients]], klicken Sie auf [[ag.newClient]], ordnen Sie die Marken des Kunden zu "
                 "und aktivieren Sie bei Bedarf [[ag.needsApproval]]."),
                ("Beiträge für die Marken dieses Kunden werden dann zurückgehalten "
                 "([[pub.status.awaiting_approval]]) und nie vor der Freigabe gesendet."),
                ("Klicken Sie unter [[ag.approvals]] auf [[ag.reviewLink]]: Der signierte Link ist {link_min} Stunde "
                 "bis {link_max} Tage gültig und kann widerrufen werden."),
                ("Der Kunde öffnet den Link ohne Konto, heftet Kommentare an eine Stelle im Bild oder einen Moment im "
                 "Video und wählt [[ag.approve]] oder [[ag.requestChanges]]. Die Freigabe gibt die Beiträge für ihren "
                 "Zeitplan frei."),
            ],
            "notes": [
                ("Die Prüfseite ist in fünf Sprachen verfügbar und zeigt Ihr White-Label-Branding. [[ag.usageCsv]] "
                 "exportiert Credits, Veröffentlichungen und Werbeausgaben je Kunde und Monat. Die Verwaltung von "
                 "Kunden erfordert die Berechtigung [[perm.clients.manage]]."),
            ],
        },
        "whitelabel": {
            "title": "White-Label und Prüf-Domains",
            "intro": "In {agency_plans}: Ihr eigener Name, Ihre Farben und Ihre Domain auf der Prüfseite für Kunden.",
            "steps": [
                ("Öffnen Sie [[nav.settings]], dann [[ag.whitelabel]]: Legen Sie [[ag.wlName]], Farben, Logo, "
                 "[[ag.support]] und bei Bedarf [[ag.hidePowered]] fest."),
                ("[[ag.domain]]: Geben Sie einen Hostnamen ein und legen Sie die im Bereich angezeigten DNS-Einträge "
                 "an. Anzahl der Domains: {domains}."),
                "Prüf-Links öffnen sich auf Ihrer Domain, sobald diese verifiziert ist.",
            ],
            "notes": [],
        },
        "api": {
            "title": "API-Schlüssel und MCP",
            "intro": ("In {api_plans}: eine REST-API und ein MCP-Server für KI-Assistenten, mit Schlüsseln, die auf das "
                      "beschränkt sind, was die jeweilige Integration tun darf."),
            "steps": [
                ("Öffnen Sie [[nav.settings]], dann [[ag.apiKeys]]. Geben Sie dem Schlüssel einen Namen, wählen Sie "
                 "seine Bereiche ({scopes}) und erstellen Sie ihn."),
                "Kopieren Sie den Schlüssel sofort: Er wird nur einmal angezeigt.",
                ("Senden Sie ihn nur im Header Authorization: Bearer, nie in einer URL. Jeder Schlüssel darf "
                 "{api_rate} Anfragen pro Minute stellen; ein Arbeitsbereich kann bis zu {max_keys} Schlüssel haben."),
            ],
            "notes": [
                ("Ein Schlüssel handelt als die Person, die ihn erstellt hat, nie über deren aktuelle Berechtigungen "
                 "und Kundenzugriffe hinaus, und funktioniert nicht mehr, sobald diese Person den Arbeitsbereich "
                 "verlässt. Das Erstellen von Schlüsseln erfordert die Berechtigung [[perm.keys.manage]]. Endpunkte "
                 "und Werkzeuge: [Dokumentation](/docs#api)."),
            ],
        },
        "billing": {
            "title": "Tarife, Credits und die Abrechnungsansicht",
            "intro": ("Credits bezahlen KI-Bilder und Video; Texte sind kostenlos. Eine Veröffentlichung ist ein Beitrag "
                      "an ein Ziel."),
            "steps": [
                ("Öffnen Sie [[bill.nav]]: [[bill.current]] mit Status und nächstem Datum sowie [[bill.usage]] für "
                 "Credits, Veröffentlichungen, Generierungen mit eigenem Schlüssel, Marken und Plätze."),
                ("[[bill.plans]] mit [[bill.monthly]] oder [[bill.annual]] Abrechnung (bis zu {save_pct} % weniger "
                 "pro Jahr) sowie [[bill.addons]] für Credit-Pakete, Veröffentlichungen, zusätzliche Marken und "
                 "Plätze."),
                ("Die Zahlung läuft über Stripe. Ihr Tarif oder Ihre Credits ändern sich, sobald Stripe die Zahlung "
                 "bestätigt hat, meist innerhalb von Sekunden."),
                ("[[bill.invoices]] listet Ihre Rechnungen auf. [[bill.manage]] öffnet das Stripe-Kundenportal für "
                 "Zahlungsmethode, Rechnungen, Steuernummer und Tarifwechsel."),
            ],
            "notes": [
                ("Credits und Veröffentlichungen des Tarifs erneuern sich in jedem Zeitraum, nicht genutzte verfallen. "
                 "Jahrestarife werden einmal im Jahr bezahlt, das Kontingent erneuert sich monatlich. Gekaufte Credits "
                 "werden übertragen. Im Tarif Free werden die {free_credits} Credits einmalig gewährt, die "
                 "{free_publishes} Veröffentlichungen erneuern sich monatlich."),
                ("Wenn die Credits aufgebraucht sind, funktionieren Texte und Markengrafiken weiter; KI-Bilder und "
                 "Video warten auf den nächsten Zeitraum oder ein Credit-Paket. Ein Tarifwechsel erfordert die "
                 "Berechtigung [[perm.billing.plan]], der Kauf von Credits [[perm.tokens.add]]."),
                ("[[nav.settings]] zeigt die Nutzung des aktuellen Zeitraums: [[usage.credits]], "
                 "[[usage.own]], [[usage.saved]] (was diese Generierungen in Credits gekostet hätten) und "
                 "[[usage.publishes]]. Eigene Schlüssel werden nur für OpenAI oder Gemini (Bilder), "
                 "ElevenLabs (Sprecherstimme) und fal.ai (Video) akzeptiert."),
            ],
            "trial": ("{trial_plans} beginnen mit einer {trial_days}-tägigen Testphase, einmal pro Arbeitsbereich und nur, "
                      "wenn dieser noch nie ein Abonnement hatte. Eine Karte ist erforderlich; ist am Ende der "
                      "Testphase keine hinterlegt, wird die Testphase beendet."),
        },
        "vat": {
            "title": "Preise und Umsatzsteuer",
            "intro": ("Tarifpreise werden ohne Umsatzsteuer festgelegt; die Umsatzsteuer Ihres Landes kommt hinzu. "
                      "Verbraucher sehen vor der Zahlung immer den Gesamtbetrag inklusive Umsatzsteuer."),
            "steps": [
                ("Die [Preisseite](/#pricing) zeigt die Preise inklusive der Umsatzsteuer des gewählten Landes (den "
                 "zyprischen Satz von {cy_rate} %, wenn Ihr Land nicht erkannt werden kann)."),
                ("Kaufen Sie für ein Unternehmen? Aktivieren Sie „{biz_toggle}“. Mit einer gültigen USt-IdNr. aus "
                 "einem anderen EU-Land gilt das Reverse-Charge-Verfahren; Unternehmen in Zypern zahlen {cy_rate} % "
                 "Umsatzsteuer."),
                ("Beim Bezahlen berechnet Stripe den Endbetrag anhand Ihrer Rechnungsadresse und USt-IdNr., und Ihre "
                 "Rechnung weist die Umsatzsteuer aus."),
            ],
            "notes": [
                ("Auch die Tarifliste in der Ansicht [[bill.nav]] des Studios zeigt Preise inklusive der "
                 "Umsatzsteuer des erkannten Landes; aktivieren Sie dort dasselbe Kästchen „{biz_toggle}“, um Preise "
                 "ohne Umsatzsteuer zu sehen."),
            ],
        },
        "overage": {
            "title": "Mehrverbrauch",
            "intro_off": ("Mehrverbrauch wird derzeit nicht angeboten. Ist Ihr Kontingent aufgebraucht, pausieren "
                          "KI-Bilder, Video und Veröffentlichungen bis zum nächsten Zeitraum oder bis zum Kauf eines "
                          "Pakets. Sie zahlen also nie mehr als Ihren Tarif und die gekauften Pakete."),
            "intro_on": ("Mit Mehrverbrauch können Sie über Ihr Kontingent hinaus generieren und veröffentlichen, "
                         "abgerechnet je zusätzlicher Einheit bis zu einem monatlichen Limit, das Sie festlegen. Er ist "
                         "deaktiviert, bis Sie ihn einschalten."),
            "steps_on": [
                ("In [[bill.nav]] schaltet der Inhaber oder ein Mitglied mit [[perm.billing.plan]] "
                 "[[bill.ov.toggle]] ein und legt [[bill.ov.cap]] zwischen {cap_min} und {cap_max} fest."),
                ("Über Ihr Kontingent hinaus werden zusätzliche Einheiten einzeln zu den in der Abrechnung angezeigten "
                 "Preisen ohne Umsatzsteuer berechnet."),
                "Am Limit werden Anfragen mit dem Hinweis beendet, dass das monatliche Limit erreicht ist.",
            ],
            "steps_off": [],
            "notes": [
                ("Sollte Mehrverbrauch später angeboten werden, bleibt er für jeden Arbeitsbereich deaktiviert, bis "
                 "dessen Inhaber ihn einschaltet, immer mit einem monatlichen Limit zwischen {cap_min} und {cap_max}. "
                 "Im Tarif Free ist er nie verfügbar."),
            ],
        },
        "cancel": {
            "title": "Kündigen oder widerrufen",
            "intro": ("Sie können ein Abonnement jederzeit beenden und als Verbraucher innerhalb von 14 Tagen "
                      "widerrufen."),
            "steps": [
                ("Kündigen: Wählen Sie in [[bill.nav]] die Option [[bill.cancelSub]]. Der Tarif bleibt bis zum Ende "
                 "des bezahlten Zeitraums aktiv und wird dann nicht verlängert. Sie können auch unter "
                 "[[bill.manage]] kündigen."),
                ("Widerrufen (Verbraucher, innerhalb von 14 Tagen nach dem Kauf): Nutzen Sie [[bill.withdraw]] in "
                 "[[bill.nav]] oder die Schaltfläche „{withdraw_label}“ am Ende jeder Seite "
                 "([Widerrufsseite](/withdraw))."),
                ("Haben Sie verlangt, dass wir sofort beginnen, zahlen Sie den genutzten Anteil des Zeitraums und die "
                 "verbrauchten Credits; der Rest wird auf Ihr Zahlungsmittel erstattet. Nach dem Widerruf eines "
                 "Abonnements wechselt der Arbeitsbereich in den Tarif Free."),
            ],
            "notes": [],
        },
        "security": {
            "title": "Passwort und Zwei-Faktor-Anmeldung",
            "intro": "Schützen Sie Ihr Konto mit einer Authenticator-App als zweitem Schritt.",
            "steps": [
                "Öffnen Sie [[nav.settings]], dann [[ops.security]].",
                ("[[ops.changePw]] erfordert Ihr aktuelles Passwort. [[ops.signOutAll]] beendet alle Sitzungen, "
                 "einschließlich der aktuellen."),
                ("[[ops.mfaSetup]]: Fügen Sie den Schlüssel Ihrer Authenticator-App hinzu, geben Sie den "
                 "{mfa_digits}-stelligen Code ein und bewahren Sie die {recovery} Wiederherstellungscodes sicher auf; "
                 "jeder funktioniert nur einmal."),
                "Danach fragt die Anmeldung nach dem Passwort nach dem Code.",
            ],
            "notes": [
                ("Eine Sitzung dauert {session_days} Tage. Passwörter werden nur als PBKDF2-SHA256-Hashes mit "
                 "{pbkdf2} Iterationen gespeichert. Für Plattform-Administratoren ist die Zwei-Faktor-Anmeldung "
                 "Pflicht."),
            ],
        },
        "data": {
            "title": "Daten exportieren oder löschen",
            "intro": "Sie können Ihre Daten mitnehmen oder den Arbeitsbereich selbst löschen.",
            "steps": [
                "Öffnen Sie [[nav.settings]], dann [[ops.data]] (nur Inhaber).",
                ("[[ops.export]] lädt eine ZIP-Datei mit Ihren Marken, Kampagnen, Beiträgen und Medien herunter."),
                ("[[ops.delete]] verlangt Ihr Passwort, das Wort DELETE und, falls aktiv, Ihren Zwei-Faktor-Code. "
                 "Dabei werden Mitglieder, Marken, Medien und Verbindungen gelöscht und das Abonnement gekündigt. Dies "
                 "lässt sich nicht rückgängig machen."),
            ],
            "notes": [
                ("Die Daten des Arbeitsbereichs werden von {host_provider} in der EU gespeichert ({host_location}, "
                 "{host_region}). Um Texte, Bilder und Videos zu erstellen, werden Anweisungen und Markenmaterial an "
                 "KI-Anbieter gesendet, von denen einige außerhalb der EU sitzen. Einzelheiten und Ihre Rechte: "
                 "[Datenschutzerklärung](/privacy)."),
            ],
        },
        "ai": {
            "title": "KI-generierte Inhalte: was Sie prüfen sollten",
            "intro": ("Texte, Bilder und Videos in AdPilot werden von KI-Modellen erstellt. Prüfen Sie sie vor der "
                      "Veröffentlichung: KI kann sich bei Fakten, Preisen oder Details irren."),
            "steps": [
                "Lesen Sie jede Aussage, jeden Preis und jedes Datum und gleichen Sie sie mit Ihrem Angebot ab.",
                ("Creatives mit einem KI-generierten Bild tragen in der Datei eine maschinenlesbare Kennzeichnung (den "
                 "IPTC Digital Source Type, in den XMP-Metadaten)."),
                ("Generierte Videos (mit KI-Aufnahmen, einem generierten Bild oder einer synthetischen Stimme) tragen "
                 "dieselbe Kennzeichnung in der MP4-Datei. Generierte Texte haben keine eigene Datei; deshalb "
                 "enthalten API- und MCP-Antworten sowie Exporte einen maschinenlesbaren Herkunftsnachweis "
                 "(ai_generated, digitalSourceType)."),
                ("Ein sichtbarer Hinweis ist optional: Schalten Sie [[kit.aiLabel]] unter [[nav.brandkit]] ein, dann "
                 "fügt AdPilot ihn jedem Beitragstext hinzu, den es für diese Marke veröffentlicht. Er ist "
                 "standardmäßig aus, und solange er aus ist, werden Beitragstexte nicht verändert."),
                ("Beim Veröffentlichen setzt AdPilot die netzwerkeigene KI-Kennzeichnung, wo dessen API eine anbietet: "
                 "{ai_label_networks}."),
                ("Nach Artikel 50 Absatz 4 der EU-KI-Verordnung müssen Inhalte, die realistische Personen, Orte oder "
                 "Ereignisse zeigen und für echt gehalten werden könnten, als KI-generiert oder manipuliert offengelegt "
                 "werden. Diese Pflicht liegt bei Ihnen als Veröffentlichendem."),
                ("Bilder aus dem Produktstudio mit generierter Szene, animierte Clips und Presenter-Spots "
                 "tragen dieselbe Kennzeichnung. Ihre Datensätze in der API nennen außerdem, was generiert "
                 "wurde, und der Datensatz eines Presenter-Spots kennzeichnet ihn als Deepfake."),
            ],
            "notes": [
                "Im Tarif Free erstellte Bilder tragen ein Wasserzeichen.",
            ],
        },
        "cookies": {
            "title": "Cookies und lokaler Speicher",
            "intro": ("AdPilot verwendet nur, was für den Betrieb nötig ist: keine Tracking-, Analyse- oder "
                      "Werbe-Cookies, daher gibt es nichts, dem Sie zustimmen müssten."),
            "steps": [
                "Das Anmelde-Cookie hält Sie bis zu {session_days} Tage angemeldet.",
                ("Ein kurzlebiges Cookie ({consent_min} Minuten) trägt Ihre Annahme der Bedingungen durch die "
                 "Registrierung."),
                ("Der lokale Speicher merkt sich Ihre Sprache, Ihre zuletzt genutzte Marke, ob Sie die Einführung "
                 "abgeschlossen und ob Sie den Cookie-Hinweis geschlossen haben. Auf der Prüfseite für Kunden behält "
                 "der Browser-Tab außerdem den Namen der prüfenden Person und den Link, bis er geschlossen wird."),
            ],
            "notes": [
                "Die vollständige Liste mit Speicherdauern finden Sie auf der [Cookie-Seite](/cookies).",
            ],
        },
        "problems": {
            "title": "Ein Problem oder rechtswidrige Inhalte melden",
            "intro": "Zwei getrennte Wege: einer für Fehler im Studio, einer für rechtswidrige Inhalte.",
            "steps": [
                ("Funktioniert etwas nicht? Klicken Sie im Menü auf [[bug.link]], beschreiben Sie, was passiert ist, "
                 "wählen Sie einen Schweregrad und klicken Sie auf [[bug.send]]. Die Meldung geht direkt an das "
                 "AdPilot-Team."),
                ("Rechtswidrige Inhalte, die mit AdPilot erstellt oder darüber veröffentlicht wurden, kann jede Person "
                 "ohne Konto auf der [Meldeseite](/report) melden (EU-Gesetz über digitale Dienste)."),
                "Andere Fragen: Schreiben Sie an {email}.",
            ],
            "notes": [],
        },
    },
}
