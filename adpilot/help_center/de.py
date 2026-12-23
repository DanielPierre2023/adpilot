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
        "video": "Video",
        "intelligence": "Intelligenz",
        "publish": "Veröffentlichen",
        "team": "Agentur und Team",
        "billing": "Konto und Abrechnung",
        "account": "Vertrauen und Sicherheit",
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
                 "[[slot.retry]]. [[card.regen]] ersetzt eine Anzeige durch eine neue und kostet ein KI-Bild."),
            ],
            "notes": [
                ("Wenn Sie keine Credits mehr haben, schreibt AdPilot weiterhin die Texte und erstellt statt KI-Bildern "
                 "kostenlose Grafiken in Ihrem Markenauftritt. Texte kosten nie Credits."),
                ("Gehört die Adresse bereits zu einer Ihrer Marken, wird diese Marke wiederverwendet. Vor dem "
                 "Generieren können Sie Ziel, Netzwerke, 1 bis {max_variants} Varianten und die Sprache trotzdem "
                 "selbst festlegen."),
            'Jedes Formularfeld hat neben seiner Beschriftung einen kleinen ?-Button. Er sagt, was in das Feld gehört, gibt ein Beispiel und erklärt, was das Feld bewirkt; „Mehr dazu in der Hilfe“ öffnet den Artikel zu diesem Bereich. Auf dem Handy tippen Sie darauf; ein Tipp daneben oder Escape schließt ihn. Freitextfelder (Briefings, Skripte, Beschreibungen) zeigen zusätzlich Beispiele unter dem Feld: ein Tipp fügt eine Vorlage ein, die Sie dann anpassen.',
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
                ("Das Logo im Kit erscheint auf jedem Bild und auf der Abschlusskarte des Videos. Ein auf Ihrer Website gefundenes Logo wird beim Anlegen der Marke in das Kit übernommen; bei einer früher angelegten Marke drücken Sie [[kit.useSiteLogo]] unter dem Logo oder laden ein PNG mit transparentem Hintergrund hoch. Das Website-Logo wird in jedem Format übernommen, in dem es vorliegt (SVG, PNG, JPEG, WebP, ICO oder GIF); ein SVG-Zeichen wird in jeder Größe scharf gerendert. Eine Marke ohne brauchbares Logo im Kit wird beim nächsten erzeugten Bild oder Video erneut auf ihrer Website nachgesehen, und das dort gefundene Logo kommt auf das Motiv und bleibt im Kit."),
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
                            ("[[ed.deleteAd]] in der Kopfzeile des Editors oder [[card.delete]] auf der Anzeige entfernt nur diese eine Anzeige aus der Kampagne und dem Dashboard; die letzte Anzeige eines Laufs nimmt die ganze Kampagne mit. Bereits geplante Beiträge behalten ihr Bild."),
                ("Poster- und typografische Anzeigen liegen auf einer formatfüllenden Farbfläche ([[ed.role.bg_gradient]] unter [[ed.layers]]). Wählen Sie unter [[ed.background]] ein Bild, macht der Editor diese Fläche durchscheinend, damit das Bild sichtbar wird; bei einer älteren Anzeige bietet das Feld [[ed.bgReveal]] an. Löschen Sie die Fläche für das reine Bild oder erhöhen Sie ihre Deckkraft für eine kräftigere Tönung."),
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
                ("[[vx.animate]] an einer Anzeige erweckt ihr Bild zum Leben: das saubere KI-Foto (nie das fertige "
                 "Creative, damit nichts beschnitten wird) bewegt sich {animate_card_s} Sekunden lang mit der "
                 "Headline als Bildschirmtext in der Markenschrift, dann folgt eine Marken-Endkarte mit Button und "
                 "Link, über einem Musikbett. Ein Bild in anderem Format wird ganz, über einer weichen Unschärfe, "
                 "ins Reel gesetzt, nie abgeschnitten. Berechnet als ein Videoblock von {block_s} Sekunden in "
                 "Standardqualität ({w_standard} Credits), sofern verfügbar. Der Clip öffnet sich unter [[vx.nav]], "
                 "wo jeder Text, die Endkarte und die Musik vor dem nächsten Rendern geändert werden können."),
                ("[[vx.pr]]: Eine Person aus Ihrem Foto spricht Ihr Skript (bis zu {pr_chars} Zeichen) mit "
                 "einer AdPilot-Stimme. Presenter-Spots laufen immer über AdPilot-Credits, nie über Ihre "
                 "eigenen Schlüssel: Qualität Standard, {w_standard} Credits je angefangene {block_s} "
                 "Sekunden Sprache."),
                ("[[vx.cast.tab]]: Statt eines Fotos beschreiben Sie einen Presenter, und AdPilot castet eine "
                 "synthetische Person für die Marke (vier Porträts, einmalig {cast_credits} Credits); die Marke "
                 "hält so viele Presenter, wie ihr Plan erlaubt, und dreht sie immer wieder. Die Stufe Premium "
                 "({w_premium} Credits je angefangene {block_s} Sekunden) ist ab dem Plan Business enthalten."),
                ("Enthaltene Presenter: sechs synthetische Personen (markiert „[[vx.cast.houseTag]]“) stehen jedem Konto "
                 "bereit, ohne Casting-Gebühr — einen wählen, Skript schreiben, drehen. Sie werden von allen Konten geteilt "
                 "und können weder umbenannt noch vergessen werden; casten Sie Ihren eigenen für ein Gesicht, das nur Ihre "
                 "Marke nutzt."),
            ],
            "notes": [
                ("Vor dem letzten Durchgang wird jeder Untertitel geprüft: Er bleibt in der sicheren Zone der Plattform "
                 "(wo auf einem Reel die Schaltflächen und die Beschreibung der App liegen), behält lesbare Größe und "
                 "Kontrast, verdeckt nie Logo, Überschrift oder Wasserzeichen und läuft nie über die Abschlusskarte. Ein "
                 "Untertitel, der durchfallen würde, wird an die nächste freie Stelle verschoben oder vergrößert, nie "
                 "entfernt; die Vorschau zeigt, wie viele verschoben wurden."),
                ("Der Bildschirmtitel verdeckt keine Gesichter: AdPilot sieht sich das Material jeder Szene an und setzt den Titel über die Person, wenn Platz ist, sonst darunter, und die Untertitel halten Abstand zu Gesicht und Titel. Die Abschlusskarte zeigt Schlusszeile, Button und Domain je einmal; eine Schlusszeile, die die Button-Beschriftung oder den Link wiederholt, wird gekürzt."),
                ("Untertitel, Bildschirmtext und Abschlusskarte sind in der eigenen Schrift der Marke aus [[nav.brandkit]] "
                 "gesetzt, derselben wie bei den Bildern, damit ein Clip wie die Standbilder der Marke aussieht. Wo diese "
                 "Schrift keine Buchstaben für die Sprache hat (Arabisch, Hebräisch, Hindi, Thai, Chinesisch, Japanisch, "
                 "Koreanisch), springt eine passende mitgelieferte Schrift ein, und Zeilen von rechts nach links werden "
                 "korrekt geformt; ein Untertitel bleibt nie als leere Kästchen stehen."),
                ("Ein Shot, den keine Video-Engine erstellen konnte, wird durch eine Markenfarbe ersetzt und nicht "
                 "berechnet; schlägt das gesamte Rendering fehl, erhalten Sie die Credits zurück."),
                ("Jedes generierte Video trägt in der MP4-Datei die maschinenlesbare KI-Kennzeichnung. Ein "
                 "Presenter-Spot zeigt eine realistische Person, die Worte sagt, die sie nie gesagt hat, "
                 "und gilt daher als Deepfake: Wenn Sie ihn veröffentlichen, müssen Sie offenlegen, dass "
                 "er KI-generiert ist (Art. 50 Abs. 4 der KI-Verordnung der EU), zum Beispiel mit "
                 "[[kit.aiLabel]] unter [[nav.brandkit]]. Das Presenter-Formular zeigt, ob der Hinweis für "
                 "die Marke eingeschaltet ist."),
            ('Löschen Sie ein Video mit dem × auf seiner Kachel oder mit [[vx.delete]] im Editor: Datei, Poster '
             'und jede gespeicherte Version gehen nach der Bestätigung verloren. Ein Video, das noch gerendert '
             'wird, lässt sich erst löschen, wenn es fertig (oder fehlgeschlagen) ist.'),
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
        "campaignos": {
            "title": "Ihr Marketing-Team: ein Monat, geplant ohne Briefing",
            "intro": ("[[tm.nav]] ist ein Team aus neun Spezialisten, das einen Monat für eine Marke eigenständig plant: "
                      "Recherche, eine Positionierung auf einer Seite, zehn bewertete Ideen (zwei behalten, eine klein pilotiert), "
                      "Inhaltssäulen mit der Marken-Aktivierungs-Verteilung, ein datierter 30-Tage-Kalender in der "
                      "veröffentlichten Frequenz jedes Netzwerks, Creative-Vorgaben, Veröffentlichungsregeln, Messschwellen und "
                      "eine Erneuerungsschleife. Jede Empfehlung nennt die Studie oder Richtlinie, auf der sie beruht, damit Sie "
                      "ihr widersprechen können."),
            "steps": [
                ("Öffnen Sie [[tm.nav]] und beantworten Sie die eine Frage: Für wen ist das – ein Unternehmen oder eine "
                 "Marke, Sie selbst als Creator, eine Agentur für ihre Kunden oder etwas anderes. Ergänzen Sie das Ziel der "
                 "nächsten 30 Tage, wenn Sie eines haben; Creator nennen auch ihr Hauptnetzwerk und dessen Followerzahl. "
                 "Klicken Sie auf [[tm.saveWho]]."),
                ("Wählen Sie Marke, Ziel, Netzwerke und den ersten Veröffentlichungstag und klicken Sie auf [[tm.go]]. Das "
                 "Team arbeitet im Hintergrund; der Schritt jedes Spezialisten erscheint im Feed, sobald er fertig ist."),
                ("Lesen Sie die Positionierung und die behaltenen Ideen. Bearbeiten Sie jeden Text direkt, entfernen Sie "
                 "eine Idee, an die Sie nicht glauben, oder streichen Sie eine Säule; die Anteile gleichen sich aus."),
                ("Prüfen Sie den Kalender Woche für Woche: Jeder Beitrag hat einen Tag im besten Fenster des Netzwerks, ein "
                 "Format aus dem Mix des Netzwerks, eine Säule, einen Aufhänger-Typ und ein Thema. Ändern Sie Thema oder "
                 "Aufhänger, überspringen Sie einen Slot oder entfernen Sie ihn."),
                ("Klicken Sie auf [[tm.adopt]]: Die Slots werden zu einem Kampagnenplan, sichtbar im [[pub.calendar]] und "
                 "unter [[cp.nav]], wo jeder an seinem Tag als Briefing erzeugt wird."),
                ("Lassen Sie das [[tm.prod.title]] bauen: Wählen Sie die Footage-Stufe (Entwurf ist am günstigsten), besetzen "
                 "Sie Ihren Zwilling als Präsentator, wenn Sie einen haben, lesen Sie die Schätzung in Credits und klicken Sie "
                 "auf [[tm.prod.build]]. Stills laufen durch den Erstellen-Lauf mit einer Kritikrunde (ein schwaches wird einmal "
                 "neu gebaut), Videos werden zu inszenierten Spots, und jedes fertige Stück landet Woche für Woche in der "
                 "Review-Rolle: freigeben, die Woche freigeben oder neu bauen lassen. Freigegebene Stücke stehen bereits in "
                 "ihrem Kalender-Slot."),
                ("Behalten Sie die Veröffentlichungsregeln und Messschwellen im Blick: Antworten Sie in den ersten sechs "
                 "Stunden innerhalb einer Stunde, bewerben Sie nur Beiträge über Ihrem Median, wechseln Sie ein Creative, "
                 "wenn die Kosten je Ergebnis steigen, und geben Sie einer Säule drei Wochen und der Serie acht, bevor Sie urteilen."),
            ],
            "notes": [
                ("Das Produktionsteam berechnet jedes Stück wie das Studio: ein Standardbild je Still, Entwurfs- oder "
                 "Standard-Footage je 15 Sekunden Video, die Avatar- und Sprachblöcke des Zwillings, wenn er präsentiert. Die "
                 "Schätzung ist die Obergrenze; ein Slot, den das Guthaben nicht mehr deckt, wird markiert und wartet auf eine "
                 "Aufladung. Video-Slots brauchen einen Tarif mit Video."),
                ("Ein Lauf nutzt eine Textgenerierung und keine Credits; nichts wird veröffentlicht und kein Bild entsteht, "
                 "bevor Sie einen Slot erzeugen. Ohne KI-Texter plant das Team dennoch aus dem Markenprofil und den "
                 "Referenzen. Creator erhalten einen Stufenplan nach Followerzahl: zum Start täglich kurze Videos auf einem "
                 "Netzwerk, dann Serienproduktion, dann ein zweites Netzwerk und Kooperationen."),
            ],
        },
        "twin": {
            "title": "Zwillingsstudio: Ihr Gesicht und Ihre Stimme, mit Einwilligung",
            "intro": ("[[tw.nav]] filmt Sie ohne Drehtag: Ein Porträt und ein kurzer Einwilligungsclip ergeben einen "
                      "Zwilling, der jeden Text in jedem Look und in den fünf Studiosprachen mit Ihrer eigenen Stimme "
                      "spricht. Die Einwilligung wird vor der Kamera aufgezeichnet und geprüft, bevor der Zwilling "
                      "verwendet werden kann; die Clips werden als KI-generiert gekennzeichnet, und beim Veröffentlichen "
                      "werden die KI-Kennzeichen der Netzwerke gesetzt."),
            "steps": [
                ("Öffnen Sie [[tw.nav]], geben Sie dem Zwilling einen Namen, wählen Sie die Sprache des "
                 "Einwilligungsclips und ein scharfes, frontales Foto und drücken Sie [[tw.create]]. Der Zwilling zeigt "
                 "seinen Einwilligungssatz mit einem vierstelligen Code."),
                ("Nehmen Sie einen Clip von 10 bis 120 Sekunden auf: Lesen Sie den Satz laut vor, den Code Ziffer für "
                 "Ziffer, und sprechen Sie dann etwa 30 Sekunden natürlich weiter. Wählen Sie die Datei und drücken Sie "
                 "[[tw.consent.send]]. Der Clip wird geprüft: Der Code muss zu hören sein und die Länge passen. Die "
                 "Aufnahme wird zugleich die Referenz für die Stimme."),
                ("Fügen Sie mit [[tw.looks.add]] Looks hinzu: ein Outfit, eine Umgebung oder anderes Licht, in wenigen "
                 "Worten beschrieben; die Person bleibt dieselbe. Jeder Look kostet eine kleine Bildgebühr; ein Zwilling "
                 "behält bis zu zwölf."),
                ("Wählen Sie mit [[tw.voice.use]] eine Stimme: Die Sofortstimme wird bei jedem Rendern aus der Aufnahme "
                 "geklont; der HD-Klon wird einmal erstellt und spricht danach in Studioqualität (Tarife mit "
                 "Premium-Presenter)."),
                ("Drücken Sie [[tw.scripts.new]], schreiben Sie bis zu acht Szenen, wählen Sie je Szene einen Look und "
                 "nach Wunsch einen B-Roll-Zwischenschnitt. Wählen Sie die Aufnahmestufe, die Formate (9:16, 1:1, 16:9, "
                 "4:5) und den Untertitelstil. Die Schätzung zeigt Sekunden und Credits, bevor Sie [[tw.render]] "
                 "drücken."),
                ("Bearbeiten Sie eine Szene und rendern Sie erneut: Nur geänderte Szenen werden neu gefilmt, die übrigen "
                 "behalten ihre Aufnahmen. Drücken Sie [[tw.translate.go]], um das Skript mit derselben Stimme in eine "
                 "andere Sprache zu synchronisieren; die Clips landen in der Galerie, bereit zum Veröffentlichen oder "
                 "für einen Spot."),
            ],
            "notes": [
                ("Aufnahmen werden je angefangene 15 Sekunden auf der gewählten Stufe berechnet, Sprache je angefangene "
                 "1.000 Zeichen auf der Stimmstufe und ein Zwischenschnitt einmal je Szene; Looks und die Einrichtung "
                 "der Stimme sind einmalige Gebühren. Die Prüfung der Einwilligung kostet nichts."),
                ("Geprüft werden der gesprochene Code und die Cliplänge; der Gesichtsabgleich wird noch nicht geprüft. "
                 "Das Löschen eines Zwillings entfernt seine Looks, seine Stimme und die Referenzaufnahme; fertige Clips "
                 "bleiben in der Galerie. Die Stimme wird nie für Inhalte eines anderen Kontos verwendet."),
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
        "fbproblems": {
            "title": "Probleme beim Veröffentlichen auf Facebook und ihre Lösung",
            "intro": ("Die häufigsten Gründe, warum ein Facebook-Beitrag nicht rausgeht oder ohne Ihr Motiv auf der "
                      "Link-Karte rausgeht, und der eine Schritt, der jeden Fall behebt. [[pub.own.btn]] an der Seite in "
                      "[[pub.connections]] fragt Facebook und nennt Ihnen den fehlenden Schritt."),
            "steps": [
                ("Die Karte unter dem Bild zeigt die Vorschau der Website selbst, nicht Ihr Motiv. Facebook übernimmt "
                 "Ihr Bild, Ihre Überschrift und Ihre Beschreibung auf der Link-Karte nur, wenn die Seite die Domain des "
                 "Links besitzt: Die Domain ist in einem Meta-Unternehmen verifiziert, die Seite ist ein Asset desselben "
                 "Unternehmens, und die Seite ist unter Assets verbinden der Domain angehakt. Öffnen Sie "
                 "[[nav.settings]], [[pub.connections]], klicken Sie an der Seite auf [[pub.own.btn]] und lesen Sie die "
                 "Zeile, mit der die Prüfung endet."),
                ("Die Prüfung sagt, die Seite gehört zu keinem Unternehmen: Fügen Sie im Meta Business Manager "
                 "(business.facebook.com) unter Unternehmenseinstellungen, Konten, Seiten, Hinzufügen die Seite, die "
                 "veröffentlicht, dem Unternehmen hinzu, in dem die Domain verifiziert ist. Eine gerade hinzugefügte "
                 "Seite kann einige Tage den Hinweis „Überprüfung erforderlich“ zeigen; er blockiert das "
                 "Veröffentlichen nicht."),
                ("Die Prüfung sagt, die Domain ist in einem anderen oder in keinem Unternehmen verifiziert: "
                 "Verifizieren Sie sie in dem Unternehmen, dem die veröffentlichende Seite gehört "
                 "(Unternehmenseinstellungen, Markensicherheit und Eignung, Domains, Hinzufügen; weisen Sie sie mit "
                 "dem DNS-Eintrag, der HTML-Datei oder dem Meta-Tag nach, das Meta anbietet, und klicken Sie auf "
                 "Verifizieren)."),
                ("Die Prüfung sagt, Facebook verweigert den Besitz weiterhin, obwohl beides vorhanden ist: Öffnen Sie "
                 "die Domain, klicken Sie auf Assets verbinden und haken Sie genau die Seite an, die die Prüfung zeigt, "
                 "mit derselben ID. Facebook behält eine alte Lesung des Links eine Weile: Warten Sie einige Minuten "
                 "und starten Sie die Prüfung erneut. Jeder Link-Beitrag lässt Facebook den Link ohnehin neu lesen, "
                 "bevor er rausgeht."),
                ("Die Prüfung sagt, die verifizierten Domains konnten nicht gelesen werden: Der Anmeldung fehlt die "
                 "Unternehmensberechtigung. Klicken Sie an der Seite auf [[pub.disconnect]], dann erneut auf "
                 "[[pub.connect]], erteilen Sie jede Berechtigung, die Facebook vorschlägt, und wählen Sie die Seite, "
                 "die veröffentlicht."),
                ("Die Verbindung zeigt einen Fehler, „invalid scopes“ oder ein abgelaufenes Token, oder "
                 "[[pub.checkConn]] schlägt fehl: Facebook beendet eine Anmeldung, wenn sich das Passwort ändert, wenn "
                 "sich die Berechtigungen der App ändern oder wenn die Person ihre Rolle auf der Seite verliert. "
                 "[[pub.disconnect]], erneut [[pub.connect]], dann [[pub.checkConn]]."),
                ("Das Bild auf der Karte ist abgeschnitten: Überschrift oder Button fehlen. Facebook zeigt das Bild einer Link-Karte in 1.91:1 (1200x628) und schneidet alles ab, was höher ist. Jedes für Facebook erzeugte Motiv wird deshalb ein zweites Mal in Kartengröße gesetzt, mit Überschrift, Badge, Button und Logo im Bild, und die Veröffentlichung sendet diese Version als Kartenbild; die Versionen 4:5 und 1:1 bleiben für Fotobeiträge und Instagram. Die Vorschau im Veröffentlichungsblatt zeigt das Kartenbild und sagt es unter der Karte. Ein Motiv aus der Zeit vor dieser Version erhält sein Kartenbild bei der ersten Veröffentlichung. Ein hochgeladenes Bild hat keinen Satz, der neu gesetzt werden könnte: Facebook schneidet seine Mitte heraus, laden Sie also eine Version mit 1200x628 hoch oder veröffentlichen Sie es als Fotobeitrag."),
                ("Ein Beitrag ging als Foto-Beitrag statt als Link-Beitrag raus: Öffnen Sie ihn im [[pub.calendar]]; "
                 "seine Details sagen, was wirklich rausging, und nennen Facebooks Grund wörtlich. Beheben Sie den oben "
                 "genannten Schritt und veröffentlichen Sie den nächsten Beitrag; ein bereits veröffentlichter Beitrag "
                 "wird nicht geändert."),
                ("Instagram hat keine Link-Karten: Der Link bleibt in der Bildunterschrift und im ersten Kommentar. "
                 "Veröffentlichen dort braucht ein professionelles Instagram-Konto (Unternehmen oder Creator), das mit "
                 "der Seite verknüpft ist; verknüpfen Sie es in den Einstellungen der Seite auf Facebook und verbinden "
                 "Sie hier neu."),
            ],
            "notes": [
                ("Eine Seite einem Unternehmen hinzuzufügen ändert keine Rollen: Dieselben Personen verwalten sie "
                 "weiter. Nur ein Administrator der Seite kann sie hier verbinden, und nur ein Administrator des "
                 "Unternehmens kann die Seite hinzufügen oder die Domain verifizieren."),
                ("Facebook kann einen Beitrag aus eigenen Gründen ablehnen (eine eingeschränkte Seite, ein von ihm "
                 "markierter Link, eine Bildunterschrift gegen seine Regeln); die Details des Beitrags zeigen Facebooks "
                 "Meldung. Eine für das Unternehmen der Seite nicht verifizierte Domain zeigt auf der Karte das "
                 "Vorschaubild der Website, nie eine leere Karte."),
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
                ("Passen Sie den [[pub.caption]] je Netzwerk an. Der Zähler darunter prüft die Länge so, wie das Netzwerk zählt "
                 "(X berechnet einen Link mit 23 Zeichen und ein Emoji mit 2), die Hashtags gegen die empfohlene Zahl (Instagram "
                 "erlaubt seit Dezember 2025 fünf je Beitrag oder Reel; die übrigen können entfallen) und sagt, wenn der Text über "
                 "die Stelle hinausgeht, an der der Feed den Rest hinter „… mehr“ verbirgt (Instagram 125, TikTok 100, LinkedIn 210, "
                 "Facebook 477 Zeichen), damit der Aufhänger zuerst kommt; die Vorschau rechts zeigt den Schnitt. Wählen Sie dann das "
                 "[[pub.format]]: [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] oder [[pub.fmt.story]], wie das Netzwerk es erlaubt. [[pub.fmt.link]] (Facebook, ein Bild) ist die Einheit, die eine Agentur veröffentlicht: das Bild mit der Link-Karte darunter (Ihre Domain, [[pub.headline]], [[pub.description]]) und ein Button, der dem Handlungsaufruf der Anzeige folgt; sie wird von selbst gewählt, sobald die Domain verifiziert ist."),
                ("Wählen Sie [[pub.now]], [[pub.schedule]] mit Datum, Uhrzeit und [[pub.timezone]] oder [[pub.best]]: Es legt den ersten "
                 "Termin in das beste Engagement-Fenster des Netzwerks nach der Uhr des Publikums (Dienstag bis Donnerstag 9–11 für "
                 "Facebook-Seiten, 11–18 für Instagram, 9–11 für LinkedIn, 16–20 für TikTok, Mittwoch und Donnerstag 15–18 für "
                 "YouTube, abends für Pinterest) und zeigt unter der Uhrzeit das Fenster jedes Ziels und die nächste Öffnung. Die "
                 "Fenster stammen aus einer Engagement-Studie von 2026 über rund eine Million Beiträge und sind ein Ausgangspunkt: "
                 "Sobald ein Konto vier Wochen eigene Daten hat, veröffentlichen Sie dann, wenn es das meiste Engagement zeigt. "
                 "[[pub.allVariants]] sendet alle Varianten des Sets."),
                ("[[pub.check]] zeigt eine Vorschau je Netzwerk, Probleme mit den Medien und die geplanten Zeiten. "
                 "Klicken Sie anschließend auf [[pub.publish]]."),
            ],
            "notes": [
                ("Jedes Ziel ist ein Beitrag und verbraucht eine Veröffentlichung. Facebook-Beiträge, die {fb_min} "
                 "Minuten bis {fb_max_days} Tage im Voraus geplant sind, werden in der Regel an den eigenen Planer von "
                 "Facebook übergeben ([[pub.status.scheduled_remote]]); alle anderen sendet der Planer von AdPilot."),
                ("Ein Beitrag mit Bild oder Video erhält den Website-Link zusätzlich als ersten Kommentar, hinter der Beschriftung des Anzeigen-Buttons (oder, ohne Button, einer Formel zum Ziel: „Hier anmelden“, „Jetzt kaufen“, „Kontakt aufnehmen“, „Mehr erfahren“) in der Sprache der Marke, sodass der Link direkt unter dem Beitrag steht, wo Leser als Nächstes hinsehen; die Vorschau zeigt ihn als [[pub.firstComment]]. Der Kommentar braucht die Kommentarberechtigung in der Facebook-App der Plattform; wo sie nicht verfügbar ist, geht der Beitrag ohne Kommentar hinaus, und die Beitragsdetails sagen das. An den eigenen Planer von Facebook übergebene Beiträge erhalten keinen Kommentar, weil nichts kommentiert werden kann, bevor es live ist."),
                ("Die Link-Karte mit Button unter dem Bild (nur Facebook). Ein Foto-Beitrag zeigt nie eine Karte oder einen Button, was auch immer sein Text sagt; nur ein LINK-BEITRAG tut das. Mit einem Bild und einem Link bekommen Facebook-Ziele [[pub.fmt.link]]: das Bild ist das Kartenbild, mit Ihrer Domain, der [[pub.headline]] (die Überschrift der Anzeige, sonst die erste Zeile des Textes), der [[pub.description]] und einem Button nach der Handlungsaufforderung der Anzeige (anmelden, jetzt kaufen, abonnieren, herunterladen, buchen, Angebot anfordern, mehr ansehen, sonst mehr erfahren); der Link wird im Text nicht wiederholt. Facebook akzeptiert IHR Bild, Ihre Überschrift und Beschreibung auf der Karte nur, wenn die Domain des Links für das Unternehmen der Seite verifiziert und die Seite mit der Domain verbunden ist. Die Veröffentlichung versucht immer zuerst Ihr Motiv auf der Karte und lässt Facebook entscheiden: lehnt Facebook es ab, geht ein [[pub.fmt.post]] als Fotobeitrag hinaus (Bild, Link im Text und im ersten Kommentar) und ein von Ihnen gewählter [[pub.fmt.link]] als Link-Beitrag, dessen Karte das Vorschaubild der Website zeigt, in beiden Fällen mit Button. Die Vorschau warnt vorher mit Facebooks Begründung, und die Beitragsdetails im [[pub.calendar]] sagen, was wirklich hinausging und warum. Die Domain einmal verifizieren: Meta Business Manager öffnen (business.facebook.com), Einstellungen, Markensicherheit und Eignung, Domains, Hinzufügen; die Domain eingeben (mouflon.top, ohne www) und mit einer der drei Methoden von Meta nachweisen: ein DNS-TXT-Eintrag (facebook-domain-verification=…) beim Registrar, eine HTML-Datei im Stammverzeichnis der Website oder das Meta-Tag im Head der Startseite; dann Verifizieren drücken. Danach auf der Domain Assets verbinden drücken und die Seite anhaken, die postet: Facebook meldet den Linkbesitz nur einer Seite, die der Domain zugewiesen ist. Die Seite muss ein Asset desselben Unternehmens sein (Business Manager, Konten, Seiten), und das hier verbundene Konto muss diese Seite sein (neu verbinden, wenn Sie eine andere verbunden haben). Facebook braucht manchmal etwas, bis es eine frische Verbindung sieht: die Veröffentlichung scannt den Link neu und fragt noch einmal. Ab dem nächsten Beitrag zeigt die Karte Ihr Motiv mit dem Button. Lehnt Facebook weiter ab, drücken Sie [[pub.own.btn]] bei der Seite in [[pub.connections]]: AdPilot fragt Facebook, als welche Seite die Anmeldung wirklich veröffentlicht (mit ihrer ID), welchem Unternehmen die Seite gehört, welche Domains in diesem Unternehmen verifiziert sind und ob Facebook der Seite erlaubt, den Link Ihrer Website anzupassen, und nennt den fehlenden Schritt (die Seite gehört zu keinem Unternehmen, die Domain ist in einem anderen Unternehmen verifiziert, oder unter Assets verbinden ist nicht genau diese Seite angehakt). Instagram hat gar keine Link-Karten: dort bleibt der Link im Text und im ersten Kommentar."),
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
        "engage": {
            "title": "Engagement: die Social-Media-Scorecard und Kommentar-zu-Nachricht-Abläufe",
            "intro": ("[[eg.nav]] hat zwei Werkzeuge für die Konten, die Sie verbunden haben. Die [[eg.tab.score]] liest "
                      "Follower, die Beiträge der letzten 28 Tage und die Interaktionen pro Beitrag jedes verbundenen Kontos, "
                      "mit der Berechtigung, die das Konto bereits hat, und bewertet sie gegen den veröffentlichten Richtwert "
                      "2026 jedes Netzwerks. [[eg.tab.dm]] beobachtet die Kommentare unter den Beiträgen, die Sie "
                      "veröffentlichen: ein Kommentar mit Ihrem Stichwort erhält eine öffentliche Antwort und eine private "
                      "Nachricht mit dem Link, dem Code oder der Buchungsseite."),
            "steps": [
                ("Öffnen Sie [[eg.nav]], wählen Sie die Marke und lesen Sie die Karte: die Note (A bis F), die Punktzahl von "
                 "100 und die drei Teile dahinter. Engagement wiegt 55, Frequenz 30 und Verteilung 15; nur was gemessen werden "
                 "konnte, zählt. Der Kasten „Nächster Schritt“ nennt die eine Änderung, die die meisten Punkte bringt."),
                ("Jedes Konto hat seine eigene Karte: Follower und Größenklasse, Beiträge pro Woche gegenüber dem empfohlenen "
                 "Bereich, die Engagement-Rate gegenüber dem Netzwerkdurchschnitt und den Marken stark und exzellent, und die "
                 "Quellenzeile (aus dem Konto gelesen oder von Hand eingetragen). Drücken Sie [[eg.sc.refresh]], um die Netzwerke "
                 "neu zu lesen; sonst werden die Zahlen eine Stunde behalten."),
                ("Wo ein Netzwerk nicht gelesen werden kann (eine fehlende Berechtigung, ein Tarif ohne Beiträge oder ein "
                 "Netzwerk ohne Kontozahlen), sagt die Karte das und bietet [[eg.sc.manual]] an: tragen Sie Follower, die "
                 "Beiträge der letzten 28 Tage, die durchschnittlichen Interaktionen pro Beitrag und, für TikTok, Threads, "
                 "LinkedIn und Pinterest, die durchschnittlichen Aufrufe oder Impressionen ein. Aus dem Konto gelesene Zahlen "
                 "gehen immer vor eingetragenen."),
                ("Öffnen Sie [[eg.tab.dm]] und drücken Sie [[eg.dm.new]]. Wählen Sie die Facebook-Seite oder das "
                 "Instagram-Konto, einen veröffentlichten Beitrag oder jeden Beitrag der letzten zwei Wochen, bis zu fünf "
                 "Stichwörter, was die Person erhält und dessen Namen, den Link oder den Code. [[eg.dm.draft]] schreibt die "
                 "öffentlichen Antworten, die private Nachricht und den Button in der Sprache der Marke; passen Sie sie frei an. "
                 "Fügen Sie ein paar echte Kommentare ein und drücken Sie [[eg.dm.test.go]], um zu sehen, welche die "
                 "Stichwörter beantworten."),
                ("Drücken Sie [[eg.dm.save]]. Alle 15 Minuten liest der Ablauf die neuen Kommentare unter den beobachteten "
                 "Beiträgen; ein Kommentar mit einem Stichwort (groß oder klein, Akzente ignoriert) erhält die nächste "
                 "öffentliche Antwort der Reihe nach und die private Nachricht, Ihre eigenen Kommentare werden übersprungen und "
                 "jeder Kommentar wird einmal beantwortet. [[eg.dm.run]] prüft sofort; [[eg.dm.pause]] hält den Ablauf an, ohne "
                 "ihn zu löschen."),
            ],
            "notes": [
                ("Abläufe brauchen die Nachrichten-Berechtigungen von Meta auf der Verbindung (Kommentare lesen, antworten, "
                 "private Antworten senden). Die Zeile des Kontos in [[eg.tab.dm]] sagt, ob es bereit ist, zum Erteilen neu "
                 "verbunden werden muss oder darauf wartet, dass die Plattform sie von Meta erhält. Ein Ablauf, der auf eine "
                 "fehlende Berechtigung stößt, pausiert sich selbst und nennt die Berechtigung."),
                ("Meta erlaubt eine private Antwort pro Kommentar, innerhalb von sieben Tagen, nur von der Seite oder dem "
                 "Konto, dem der Beitrag gehört. Auf Facebook öffnet sich der Link über einen Button; private "
                 "Instagram-Antworten haben keine Buttons, der Link wird daher in den Text gesetzt und ist in der App "
                 "antippbar. Mehrstufige Gespräche gehören nicht dazu."),
                ("Richtwerte stammen aus den auf jeder Karte genannten veröffentlichten Branchenstudien 2026 (Socialinsider, "
                 "Rival IQ, Buffer, Hootsuite) und werden mit jeder Version aufgefrischt; sie beschreiben Durchschnitte, nicht "
                 "die Obergrenze Ihres Publikums."),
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
            "title": "Kunden: vom ersten Kontakt bis zu freigegebenen, geplanten Beiträgen",
            "intro": ("In {agency_plans}: eine Kundenakte je Auftraggeber (im Rahmen Ihres Markenlimits) mit den Marken, "
                      "die Sie für ihn betreuen, und auf Wunsch seiner Freigabe, bevor etwas veröffentlicht wird. Der "
                      "Ablauf: Entwurf, Gesendet, Angesehen, Freigegeben oder Änderungen angefragt, Geplant, "
                      "Veröffentlicht — mit einer Erinnerung, die für Sie versendet wird."),
            "steps": [
                ("Kunden anlegen: Öffnen Sie [[ag.clients]], tragen Sie den Namen in [[ag.newClient]] ein, aktivieren Sie "
                 "[[ag.needsApproval]], wenn der Kunde vor der Veröffentlichung freigeben muss, und klicken Sie auf "
                 "[[ag.add]]. Ordnen Sie seine Marken mit [[ag.addBrand]] zu; ein auf diesen Kunden beschränktes "
                 "Mitglied sieht nur diese Marken."),
                ("Kontakt: Hinterlegen Sie in der Kundenakte Kontaktname, E-Mail-Adresse und Sprache (eine der fünf "
                 "Studio-Sprachen), damit die Prüfanfrage per E-Mail in seiner Sprache versendet werden kann. Tragen "
                 "Sie sie in der Zeile [[ag.newClient]] ein ([[ag.contactName]], [[ag.contactEmail]], [[ag.lang]]) oder "
                 "später mit [[ag.editContact]] am Kunden; die Kunden-API ([Dokumentation](/docs#api)) setzt dieselben Felder."),
                ("Entwürfe vorbereiten: Erstellen Sie die Kampagne für die Marke des Kunden in [[nav.studio]], bearbeiten, "
                 "bewerten und behalten Sie die besten Varianten und planen Sie dann mit [[res.publishAll]] oder über das "
                 "Veröffentlichungsblatt. Bei einem Kunden mit [[ag.needsApproval]] wird jeder Beitrag zurückgehalten "
                 "([[pub.status.awaiting_approval]]), und unter [[ag.approvals]] öffnet sich eine Freigabeanfrage mit bis "
                 "zu {review_items} Elementen."),
                ("Zur Prüfung senden: Klicken Sie unter [[ag.approvals]] auf [[ag.sendReview]] — die Anfrage wird im Namen "
                 "Ihrer Agentur in der Sprache des Kunden per E-Mail versendet, mit dem signierten Link ({link_min} "
                 "Stunde bis {link_max} Tage gültig, widerrufbar) nur im Nachrichtentext; höchstens {send_per_hour} "
                 "Sendungen pro Stunde. [[ag.copyLink]] kopiert denselben Link für Ihre eigene E-Mail oder Ihren Chat."),
                ("Der Kunde prüft: Die Seite öffnet sich ohne Konto, in fünf Sprachen und mit Ihrem "
                 "White-Label-Branding. Der Kunde sieht jedes Element genau so, wie es eingereicht wurde, heftet "
                 "Kommentare an eine Stelle im Bild oder einen Moment im Video und wählt [[ag.approve]] oder "
                 "[[ag.requestChanges]]. Der erste Besuch markiert die Anfrage als angesehen."),
                ("Freigegeben: Die zurückgehaltenen Beiträge gehen in ihren Zeitplan ([[pub.status.scheduled]]) und "
                 "erscheinen im [[pub.calendar]]; sie werden zur geplanten Zeit veröffentlicht, lassen Sie also ein bis "
                 "zwei Tage Puffer für die Prüfung. Änderungen angefragt: Lesen Sie die Kommentare, korrigieren Sie die "
                 "Entwürfe und reichen Sie erneut ein — die Anfrage erhält eine neue Version, und der Kunde prüft nur "
                 "diese."),
                ("Erinnerungen: Eine Anfrage, die {remind_h} Stunden nach dem Senden noch offen ist, erhält automatisch "
                 "genau eine Erinnerungs-E-Mail. Offene Elemente erscheinen auch in der Glocke des Studios "
                 "([[acct.bell]]) und auf der Übersicht; [[ag.pending]], [[ag.approved]] und [[ag.changes]] filtern "
                 "die Liste."),
            ],
            "notes": [
                ("Die Prüfseite zeigt Ihr White-Label-Branding ([[ag.whitelabel]]). [[ag.usageCsv]] exportiert Credits, "
                 "Veröffentlichungen und Werbeausgaben je Kunde und Monat für Ihre Rechnungen. Die Verwaltung von Kunden "
                 "erfordert die Berechtigung [[perm.clients.manage]]; das Öffnen von Anfragen und Links erfordert "
                 "[[perm.campaigns.manage]]."),
                ("Jede Anfrage, Ansicht, jeder Kommentar, jede Entscheidung und jeder Link wird mit dem Handelnden in "
                 "einem Prüfprotokoll festgehalten, sodass ein Streit anhand der Aufzeichnung geklärt wird, nicht aus "
                 "dem Gedächtnis."),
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
        "dashboard": {
            "title": "Das Studio Reiter für Reiter, und eine Routine, die funktioniert",
            "intro": ("Das Menü links (die Reiterleiste auf dem Telefon) listet die Ansichten in der Reihenfolge, in der "
                      "Sie sie nutzen: Marke einrichten, erstellen, veröffentlichen, dann prüfen. Hier steht, wofür jede "
                      "da ist, gefolgt von der Routine, die für einen Creator und für eine Agentur funktioniert."),
            "steps": [
                ("[[nav.dashboard]]: Ihre Startseite. [[dash.curBrand]] mit [[dash.switchBrand]], [[dash.qa]] "
                 "([[dash.qaCreate]], [[dash.qaPublish]] und mehr), [[dash.nextPosts]], [[dash.campaigns]] und "
                 "[[dash.planUsage]]. Die Glocke ([[acct.bell]]) sammelt Freigaben und Hinweise."),
                ("[[nav.studio]]: Fügen Sie eine Website-Adresse ein und klicken Sie auf [[qc.go]] für eine komplette "
                 "Kampagne, oder legen Sie zuerst [[ctrl.objective]], [[ctrl.platforms]], [[ctrl.variants]] und "
                 "[[ctrl.language]] von Hand fest."),
                ("[[nav.brandkit]]: Name, Stimme, Produkte, verbotene Wörter, Farben, Schriften und Logo — was jede "
                 "Generierung liest. [[ip.nav.memory]] ist die tiefere Schicht: Aussagen, Pflichthinweise, Wettbewerber "
                 "und das, was die Marke gelernt hat."),
                ("[[pub.calendar]] und [[cp.nav]]: alles Geplante nach Monat oder Woche, und der Planer, der ein Ziel, ein "
                 "Budget und einen Zeitraum in datierte Slots verwandelt."),
                ("[[px.nav]], [[rx.nav]], [[ct.nav]] und [[vx.nav]]: Produktfotos als Packshots und Szenen, Remixe "
                 "bestehender Anzeigen, Cartoon-Bilder und Maskottchen sowie Videospots mit Sprecherstimme und "
                 "Untertiteln."),
                ("[[intel.view]], [[ip.nav.radar]], [[ip.nav.markets]] und [[ip.nav.compliance]]: was Ihre Website "
                 "wirklich verkauft, was Wettbewerber schalten, native Varianten je Land und je Markt geprüfte "
                 "Aussagen."),
                ("[[ag.clients]] und [[ag.ads]] (Agency-Tarife): Kundenakten mit Freigaben und bezahlte Kampagnen mit "
                 "Ausgabenlimits. [[bill.nav]]: Tarif, Verbrauch und Rechnungen. [[nav.settings]]: Verbindungen, "
                 "Engines, Team und Sicherheit. [[help.nav]]: dieser Leitfaden."),
                ("Die Routine eines Creators — täglich, zehn Minuten: Öffnen Sie [[nav.dashboard]], lesen Sie "
                 "[[dash.nextPosts]] und die Glocke und beheben Sie Fehlgeschlagenes mit [[pub.retry]]. Wöchentlich, "
                 "eine Stunde: eine Kampagne je Angebot in [[nav.studio]], bewerten Sie die Varianten "
                 "([[ip.scoreTitle]]), behalten Sie die besten und klicken Sie auf [[res.publishAll]], damit die Woche "
                 "zu gut verteilten Zeiten geplant ist; dann ein Spot in [[vx.nav]] oder ein Durchlauf in [[px.nav]] "
                 "für das Hauptprodukt."),
                ("Die Routine einer Agentur — täglich: zuerst die Glocke und [[ag.approvals]] (was Kunden freigegeben "
                 "oder zurückgeschickt haben), dann [[pub.calendar]] mit [[pub.allBrandsFilter]] für Fehlschläge. "
                 "Wöchentlich, je Kunde: Planen Sie den Monat in [[cp.nav]], generieren Sie die Slots der Woche, senden "
                 "Sie das Set zur Prüfung und veröffentlichen Sie nur Freigegebenes. Monatlich: [[ip.r.scan]] im "
                 "[[ip.nav.radar]] und [[ag.usageCsv]] für die Rechnung."),
            ],
            "notes": [
                ("Ansichten, die Sie nicht sehen, gehören nicht zu Ihrem Tarif oder Ihren Berechtigungen: Die "
                 "Tariftabelle unter [[bill.nav]] zeigt, was jeder Tarif enthält, und der Inhaber vergibt Berechtigungen "
                 "unter [[set.team]]."),
                ("Auf dem Telefon liegen die ersten vier Ansichten in der unteren Leiste und der Rest unter der "
                 "Schaltfläche Mehr; jede Ansicht funktioniert in Telefonbreite."),
            ('Löschen Sie, was Sie nicht mehr brauchen: Auf einer Kampagnenkachel im [[nav.dashboard]] bietet das '
             'Optionsmenü [[dash.delete]] — die Kampagne verschwindet samt Datensatz aus Ihrem Verlauf; Bilder, '
             'die ein geplanter Beitrag bereits nutzt, bleiben ihm erhalten. In [[vx.nav]] hat jede Videokachel '
             'eine Löschen-Schaltfläche (und der Editor eine Schaltfläche [[vx.delete]]): Datei, Poster und alle '
             'gespeicherten Versionen gehen verloren. Beides fragt nach und lässt sich nicht rückgängig machen; '
             'ein Video, das noch gerendert wird, wartet bis zum Ende.'),
            ],
        },
        "memory": {
            "title": "Markengedächtnis: was in jedes Feld gehört",
            "intro": ("[[ip.nav.memory]] ist das Briefing, das jede Generierung für die Marke liest, bevor sie ein Wort "
                      "schreibt: Stimme, freigegebene Aussagen, Pflichthinweise, verbotene Wörter, Wettbewerber, "
                      "Produkte und Märkte, dazu das, was die Marke aus Ihren Freigaben und Ergebnissen gelernt hat. "
                      "Füllen Sie es einmal sorgfältig aus; jede Kampagne, jedes Video, jeder Remix und jede "
                      "Marktvariante erbt es."),
            "steps": [
                ("Öffnen Sie [[ip.nav.memory]] und wählen Sie die Marke. [[ip.m.voice]]: zwei oder drei Sätze dazu, wie "
                 "die Marke spricht, wie ein Briefing an einen Texter — zum Beispiel „Direkt und warm, kurze Sätze, wir "
                 "siezen, keine Ausrufezeichen, nie ‚billig‘, immer ‚fairer Preis‘.“ [[ip.m.tone]]: Schieben Sie die "
                 "Regler ([[ip.t.casual]] bis [[ip.t.formal]], [[ip.t.playful]] bis [[ip.t.serious]] und so weiter) "
                 "dorthin, wo die Marke steht."),
                ("[[ip.m.claims]]: eine geprüfte Aussage je Zeile, so formuliert, wie sie in einer Anzeige stehen darf — "
                 "„Kostenlose Lieferung in der EU ab 49 €“, „Hergestellt in Portugal seit 1982“, „30 Tage Rückgabe“. Der "
                 "Texter verwendet nur diese Fakten; alles Ungelistete ist eine Vermutung, die er vermeiden soll."),
                ("[[ip.m.disclaimers]]: einer je Zeile, mit Marktpräfix, wenn er nur für bestimmte Länder gilt — „DE,AT: "
                 "Preise inkl. MwSt.“, „*Ergebnisse variieren von Person zu Person“. Sie werden jeder Anzeige für diese "
                 "Märkte hinzugefügt, und [[ip.nav.compliance]] markiert Texte, denen sie fehlen."),
                ("[[ip.m.banned]]: kommagetrennte Wörter und Wendungen, die die Marke nie verwendet — „billig, "
                 "garantiert, das Beste der Welt, Nr. 1“. Zusammen mit [[kit.banned]] im [[nav.brandkit]] meidet der "
                 "Texter sie, und der Editor warnt Sie, wenn ein Text eines enthält."),
                ("[[ip.m.competitors]]: einer je Zeile als „Name | Domain | Facebook-Seiten-ID“, zum Beispiel „Acme "
                 "Shoes | acmeshoes.com | 123456789012345“. Die Domain lässt [[ip.nav.radar]] die Website lesen; die "
                 "Seiten-ID (die Zahl in der Ad-Library-Adresse der Seite oder unter Info auf der Seite) lässt ihn die "
                 "aktuellen Anzeigen abrufen. Der Name allein reicht für den Anfang; ergänzen Sie den Rest, sobald Sie "
                 "ihn haben."),
                ("[[ip.m.products]]: eines je Zeile als „Name | Notizen“ — „Trail runner X2 | Hauptprodukt, 129 €, "
                 "wasserdicht, im März gestartet“. [[ip.m.style]]: eine visuelle Regel je Zeile — „natürliches "
                 "Tageslicht, kein Studioweiß“, „Produkt immer im rechten Drittel“. [[ip.m.markets]]: die Länder, in "
                 "denen Sie werben, als Codes („RO, DE, FR“). [[ip.m.regulated]]: Markieren Sie die zutreffenden "
                 "Kategorien, damit die richtigen Regelpakete laufen."),
                ("Lassen Sie [[ip.m.learning]] eingeschaltet: [[ip.approve]] und [[ip.reject]] bei bewerteten Anzeigen "
                 "sowie Veröffentlichungsergebnisse füllen mit der Zeit [[ip.m.wins]] und [[ip.m.avoid]]. Speichern "
                 "Sie; [[ip.m.versions]] bewahrt jede Version, und [[ip.m.restore]] holt eine zurück. [[ip.m.preview]] "
                 "zeigt genau den Block, den der Texter liest."),
            ],
            "notes": [
                ("Faustregel: Das Gedächtnis enthält Fakten und Regeln (was wahr ist, was erlaubt ist); das Markenkit "
                 "enthält die Identität (Name, Farben, Schriften, Logo, Nutzenversprechen). Widersprechen sie sich, "
                 "korrigieren Sie zuerst das Gedächtnis — es geht in jeden Prompt ein."),
                "Zwei Personen bearbeiten gleichzeitig: Das zweite Speichern wird abgelehnt und neu geladen, sodass keine Version verloren geht.",
            ],
        },
        "radar": {
            "title": "Wettbewerber-Radar: was es scannt, was es braucht, was leere Ergebnisse bedeuten",
            "intro": ("[[ip.nav.radar]] sammelt, was Ihre Wettbewerber gerade bewerben, gruppiert ihre Botschaften zu "
                      "Blickwinkeln und zeigt, welche Blickwinkel sie besetzen und welche für Sie offen sind."),
            "steps": [
                ("Was es scannt: die Meta Ad Library (jede aktive Anzeige einer Facebook-Seite, sofern die Plattform die "
                 "Bibliothek verbunden hat) und bis zu {radar_sites} Websites von Wettbewerbern (ihre aktuellen "
                 "Überschriften, Angebote und Aussagen). Ein KI-Durchlauf gruppiert dann jede Anzeige nach Blickwinkel — "
                 "Preis, Qualität, Tempo, Vertrauen, Neuheit und so weiter — und vergleicht diese Blickwinkel mit Ihren "
                 "eigenen veröffentlichten Varianten."),
                ("Was es braucht: Wettbewerber im [[ip.nav.memory]] ([[ip.m.competitors]], „Name | Domain | "
                 "Facebook-Seiten-ID“). Seiten-IDs (bis zu {radar_pages} je Scan) ergeben das vollständigste Bild; eine "
                 "Domain ergibt das Lesen der Website; ein Name allein dient als Suchbegriff in der Bibliothek."),
                ("Öffnen Sie [[ip.nav.radar]], wählen Sie die Marke, setzen Sie [[ip.r.countries]] (die Märkte, deren "
                 "Anzeigen Sie wollen, als EU/UK-Codes), optional [[ip.r.terms]] (eine Produktkategorie oder Aussage, "
                 "nach der gesucht wird) und lassen Sie [[ip.r.sites]] eingeschaltet. Klicken Sie auf [[ip.r.scan]]; "
                 "ein Scan dauert etwa eine Minute und verbraucht keine Credits."),
                ("Lesen Sie das Ergebnis von oben: [[ip.r.gaps]] listet die als [[ip.s.open]] markierten Blickwinkel "
                 "(niemand schaltet sie — Ihre Chance), und die Matrix zeigt je Blickwinkel, was [[ip.r.them]] "
                 "schalten und was [[ip.r.you]] schalten ([[ip.s.contested]], wenn beide es tun). [[ip.r.clusters]] "
                 "zeigt jede Botschaftsgruppe mit einer Erkenntnis und der Zahl der Anzeigen dahinter. [[ip.r.ads]] "
                 "zeigt die Anzeigen selbst; [[ip.r.view]] öffnet das Original in der Bibliothek."),
                ("Handeln Sie: [[ip.r.beat]] auf einer beliebigen Wettbewerberanzeige schreibt ein Gegen-Briefing für "
                 "Ihre Marke (derselbe Blickwinkel, Ihre Fakten, Ihre Stimme); [[ip.r.generate]] macht daraus Varianten "
                 "in [[nav.studio]]. Nehmen Sie zuerst den offenen Blickwinkel, dann schlagen Sie den stärksten "
                 "umkämpften."),
            ],
            "notes": [
                ("Leere oder dünne Ergebnisse: [[ip.r.empty]] bedeutet, dass für diese Marke noch kein Scan gelaufen "
                 "ist. [[ip.r.addComp]] bedeutet, dass das Gedächtnis keine Wettbewerber enthält — tragen Sie sie zuerst "
                 "ein. [[ip.r.noLib]] ist ein Zustand der Plattform, kein Fehler Ihres Scans: Bis der Betreiber die "
                 "Bibliothek verbindet, werden nur die Websites gelesen. Ein Wettbewerber mit einer Fehlerzeile ist "
                 "keine öffentliche Website oder hat unseren Leser blockiert; prüfen Sie die Domain. Keine Anzeigen zu "
                 "einer Seiten-ID bedeutet meist, dass die Seite in den gewählten Ländern gerade keine Anzeigen "
                 "schaltet — erweitern Sie [[ip.r.countries]] oder ergänzen Sie [[ip.r.terms]]."),
                "Scannen Sie einmal im Monat und vor jeder großen Kampagne. Der letzte Scan wird je Marke aufbewahrt; ein neuer ersetzt ihn.",
            ],
        },
        "markets": {
            "title": "Märkte: native Varianten für jedes Land",
            "intro": ("[[ip.nav.markets]] nimmt eine Anzeige und macht daraus eine native Fassung für jedes Land, in dem "
                      "Sie verkaufen — transkreiert, nicht übersetzt: die Wendungen, das Register und die Bezüge, die "
                      "ein lokaler Texter verwenden würde, der Preis im lokalen Format, die Pflichthinweise des Marktes "
                      "und eine an lokale Schauplätze und die Saison angepasste Bildrichtung."),
            "steps": [
                ("Wann Sie es nutzen: eine Kampagne in mehr als einem Land, ein auf lokale Anlässe abgestimmter Start "
                 "oder eine Marke, die nirgends übersetzt klingen soll. AdPilot deckt {markets} europäische Märkte in "
                 "{languages} Sprachen ab."),
                ("Öffnen Sie [[ip.nav.markets]], wählen Sie die Marke und klicken Sie auf [[ip.x.fromLast]], um von der "
                 "zuletzt generierten Anzeige auszugehen, oder tippen Sie die Basisanzeige selbst: [[ip.x.headline]], "
                 "[[ip.x.primary]], [[ip.x.cta]] und [[ip.x.visual]] (das Bild, das Sie im Kopf haben, in einem "
                 "Satz)."),
                ("[[ip.x.price]] und [[ip.x.currency]]: Geben Sie den Preis einmal ein; jede Variante zeigt ihn im "
                 "lokalen Format, in derselben Währung. Nichts wird umgerechnet, nennen Sie also den Preis, den Sie "
                 "dort tatsächlich verlangen."),
                ("Wählen Sie [[ip.x.markets]] (bis zu 10) und klicken Sie auf [[ip.x.go]]. Jeder Markt kommt mit seinem "
                 "Text zurück, mit [[ip.x.holidays]] (die nächsten lokalen Anlässe, die einen Beitrag wert sind) und "
                 "[[ip.x.notes]] (was Sie dort sagen oder vermeiden sollten). [[ip.x.gen]] erzeugt die Bilder und das "
                 "vollständige Variantenset für diesen Markt im Stil der Marke."),
                ("In einer Kampagne: Planen Sie den Zeitraum in [[cp.nav]] mit denselben Märkten, lokalisieren Sie hier "
                 "die Hauptanzeige und generieren Sie die Marktvarianten zwei Tage vor jedem lokalen Anlass, den der "
                 "Planer zeigt. Veröffentlichen Sie sie mit [[pub.schedule]] in der Zeitzone des Marktes."),
            ],
            "notes": [
                ("Preise und Hinweise folgen dem [[ip.nav.memory]], wenn sie dort gesetzt sind (Märkte, Pflichthinweise "
                 "mit Länderpräfix). Eine als nicht übersetzt markierte Variante bedeutet, dass für diesen Durchlauf "
                 "keine Sprach-Engine verfügbar war; starten Sie ihn später erneut oder bearbeiten Sie den Text von "
                 "Hand."),
                "Die Lokalisierung ist eine Textgenerierung je Markt; die Bilder werden erst berechnet, wenn Sie auf [[ip.x.gen]] klicken.",
            ],
        },
        "compliance": {
            "title": "Compliance: KI-Kennzeichnungen und je Markt geprüfte Aussagen",
            "intro": ("[[ip.nav.compliance]] zeigt, wie Ihre Inhalte als KI-generiert gekennzeichnet werden, und prüft "
                      "einen Text vor der Veröffentlichung gegen die Regeln für regulierte Aussagen eines Marktes und "
                      "einer Kategorie. Nutzen Sie es für jede Anzeige zu Gesundheit, Finanzen, Immobilien, Alkohol, "
                      "Glücksspiel oder Krypto und für jede Anzeige mit einer starken Aussage."),
            "steps": [
                ("[[ip.k.c2pa]]: ob die Plattform Ihre Dateien mit Content Credentials signiert oder sie nur in den "
                 "Metadaten kennzeichnet. Jedes generierte Bild und Video trägt in jedem Fall die maschinenlesbare "
                 "KI-Kennzeichnung."),
                ("[[ip.k.flags]]: je Netzwerk, ob AdPilot das netzwerkeigene KI-Label über dessen [[ip.k.api]] setzt "
                 "({ai_label_networks}) oder das Netzwerk es [[ip.k.meta]] liest. Ein sichtbares Label in den "
                 "Bildtexten ist Ihre Entscheidung: [[kit.aiLabel]] im [[nav.brandkit]]."),
                ("[[ip.k.check]]: Fügen Sie den [[ip.k.text]] ein, wählen Sie [[ip.k.market]] und [[ip.k.lang]], "
                 "markieren Sie die zutreffenden Kategorien und klicken Sie auf die Schaltfläche. Befunde kommen mit "
                 "einem Schweregrad und der Regel zurück, auf der sie beruhen; [[ip.k.blocked]] bedeutet, dass die "
                 "Kategorie in diesem Markt gar nicht beworben werden darf."),
                ("[[ip.k.fixed]] ist derselbe Text mit den ergänzten Pflichthinweisen und abgeschwächten riskanten "
                 "Aussagen — [[ip.k.copy]] in die Anzeige, oder behalten Sie Ihre Formulierung und ergänzen Sie, was die "
                 "Befunde verlangen."),
                ("In einer Kampagne: Setzen Sie [[ip.m.regulated]] und die Hinweise einmal im [[ip.nav.memory]], damit "
                 "jede Generierung sie bereits trägt; führen Sie dann die Prüfung auf dem endgültigen Text jedes "
                 "Marktes vor der Veröffentlichung durch und bewahren Sie das Ergebnis zusammen mit der Freigabe des "
                 "Kunden auf."),
            ],
            "notes": [
                ("Die Regelpakete sind ein Sicherheitsnetz, keine Rechtsberatung: Sie bilden bekannte EU-weite und "
                 "nationale Regeln sowie die Richtlinien der Netzwerke ab, und nationale Regeln ändern sich. Die Zeile "
                 "[[ip.c.policy]] der Creative-Bewertung gibt bei jeder Anzeige eine erste Warnung, und der Schutzschild "
                 "weist einen Remix- oder Maskottchen-Prompt, der die Regeln der Marke verletzt, ab, bevor ein Credit "
                 "bewegt wird."),
            ],
        },
        "agent": {
            "title": "Der Agent: den Expertenrat aus jeder Ansicht fragen",
            "intro": ("[[ag2.nav]] ist das Seitenpanel rechts in jeder Ansicht (die Schaltfläche in der oberen Leiste "
                      "oder Alt+A). Er beantwortet Fragen zur Marke, zur Kampagne oder zum ausgewählten Motiv mit "
                      "demselben Expertenrat, der Ihre Anzeigen schreibt, und antwortet mit Karten: ein Text, eine "
                      "Liste, ein Entwurf zum Kopieren oder ein Hinweis, wo Sie nachsehen sollten."),
            "steps": [
                ("Öffnen Sie [[ag2.nav]]. Die Chips [[ag2.ctx]] zeigen, was der Agent sieht: die Ansicht, in der Sie "
                 "sind, die Marke und das ausgewählte Objekt (ein Motiv im Editor, ein Planplatz, ein Beitrag). "
                 "Entfernen Sie einen Chip, um diesen Teil wegzulassen; der Agent liest nie etwas, das Sie nicht "
                 "geöffnet haben. Der Auswahl-Chip zeigt „[[ag2.ctx.none]]“, bis Sie in einer Ansicht etwas wählen; "
                 "die Erklärung erscheint beim Überfahren. Mit jeder Nachricht erhält der Agent auch, was AdPilot über "
                 "die Marke schon weiß: die Website-Lesung mit Produkten und Preisen, das Marken-Kit, die Märkte, den "
                 "letzten Radar-Scan und das Markengedächtnis, sodass er Sie nie wieder danach fragt. Fehlt etwas, nennt "
                 "er die Ansicht, die es sammelt, und antwortet mit dem Rest. Der Betreiber der Plattform sieht den Grund "
                 "unter einer fehlgeschlagenen Antwort; alle anderen nur die Meldung, dass nichts berechnet wurde."),
                ("Schreiben Sie in [[ag2.ask]] in jeder Sprache und drücken Sie [[ag2.send]] (Enter). Tippen Sie /, um "
                 "eine Fähigkeit zu wählen: [[ag2.skill.market]], [[ag2.skill.competitors]], [[ag2.skill.audience]] und "
                 "[[ag2.skill.copy]] in jedem Plan, [[ag2.skill.analysis]] und [[ag2.skill.virality]] ab Creator; ohne "
                 "Fähigkeit wählt der Agent sie aus Ihrer Nachricht. Tippen Sie @, um auf ein Produkt aus dem "
                 "Markengedächtnis oder auf die Auswahl zu zeigen."),
                ("Die erste Nachricht beginnt ein Gespräch. [[ag2.chats]] listet die Gespräche der Marke; "
                 "[[ag2.chats.new]] beginnt ein weiteres und [[ag2.chats.del]] entfernt eines. Ältere Austausche werden "
                 "zusammengefasst, damit ein langes Gespräch das Wesentliche behält."),
                ("Manche Fähigkeiten schlagen auch Aktionen vor, nicht nur Worte: [[ag2.skill.variator]] und [[ag2.skill.recreate]] "
                 "bieten ein neues Bild aus dem Foto des ausgewählten Motivs, [[ag2.skill.brief]] einen 30-Tage-Plan vom Planungsteam "
                 "oder eine Vorschau eines geregelten Plans. Eine Aktionskarte zeigt zuerst die Schätzung in Credits (der normale "
                 "Preis der Ansicht, nichts extra für den Agenten); [[ag2.act.run]] lässt Sie Kosten bestätigen, bevor etwas startet, "
                 "und das Ergebnis öffnet sich in seiner Ansicht. Veröffentlicht wird nie aus einer Karte: der Plan wird nur in der "
                 "Vorschau gezeigt, und der Kalender mit Ihrem Prüfer führt ihn aus. In Free erscheinen die Vorschläge mit der "
                 "Planmeldung."),
                ("Das Dashboard trägt die Tageskarte des Agenten, [[ag2.day]]: bis zu drei Schritte für die gewählte Marke, "
                 "jeden Morgen gelesen aus dem Einstiegsleitfaden, dem Wettbewerber-Radar, dem Kalender, dem Scorecard und "
                 "Ihren Credits, in jedem Plan kostenlos. Jeder Schritt öffnet die Ansicht, die ihn erledigt, "
                 "[[ag2.day.ask]] öffnet das Panel mit der vorformulierten Frage, und [[ag2.day.done]] hakt ihn für alle im "
                 "Konto ab. In den Plänen {agent_daily_plans} fügt der Rat eine Notiz hinzu, warum diese Schritte heute, "
                 "und [[ag2.day.refresh]] baut die Karte bis zu dreimal am Tag neu."),
                ("Zählung: eine Standard-Antwort kostet einen Credit je {agent_per_credit} Austausche, und der Zähler "
                 "unter dem Nachrichtenfeld zeigt, wo Sie im aktuellen Block stehen. Jeden Monat bringt Ihr Plan "
                 "Agent-Credits vom Haus mit ({agent_ladder}); sie werden vor Ihren eigenen Credits verbraucht und nicht "
                 "übertragen."),
                ("[[ag2.tier.maxim]] (der Schalter [[ag2.tier]], in den Plänen {agent_maxim_plans}) nutzt ein stärkeres "
                 "Modell mit längeren Antworten und kostet einen Credit je Austausch. Heben Sie es für die Entscheidungen "
                 "auf, die zählen."),
            ],
            "notes": [
                ("Eine Antwort, die fehlschlägt, wird nie berechnet: der Agent sagt es, und der Zähler bewegt sich nicht. "
                 "Antworten sind Vorschläge in der Sprache der Marke; nichts wird ohne Sie veröffentlicht oder "
                 "geändert."),
                ("Arbeitsbereiche, die in einem bezahlten Plan eigene KI-Schlüssel nutzen: Austausche werden gezählt, "
                 "kosten aber keine Credits. [[bill.nav]] zeigt die in dieser Periode verbrauchten Haus-Credits neben "
                 "den anderen Zählern."),
            ],
        },
        "settings": {
            "title": "Die Einstellungen, Bereich für Bereich",
            "intro": ("[[nav.settings]] enthält alles, was den Workspace betrifft und nicht eine einzelne Kampagne. "
                      "Bereiche, die Sie nicht ändern können, sind ausgegraut und tragen den Hinweis [[set.ownerOnly]]: "
                      "Fragen Sie den Inhaber, oder bitten Sie um die Berechtigung."),
            "steps": [
                ("[[set.team]]: wer hier arbeitet und was jede Person darf (siehe den Team-Leitfaden). [[set.plan]]: "
                 "der Tarif, die in diesem Zeitraum verbrauchten Credits und die verbleibenden Veröffentlichungen — "
                 "dieselben Zahlen wie unter [[bill.nav]], auf einen Blick."),
                ("[[set.engines]]: die Engine für [[set.image]] und [[set.video]] sowie [[set.yourKeys]] in Tarifen mit "
                 "Unterstützung eigener Schlüssel — Bilder, Sprecherstimme und Video können über den Schlüssel Ihres "
                 "eigenen Kontos statt über Credits laufen, im Rahmen des monatlichen Eigenschlüssel-Kontingents des "
                 "Tarifs."),
                ("[[set.biz]]: Firmenname, Adresse, Kontakt, USt-IdNr. und Richtlinienseiten — was Meta, TikTok und "
                 "LinkedIn verlangen, wenn Sie die Marke registrieren und verifizieren. Von der Website der Marke "
                 "übernommen; korrigieren Sie es einmal."),
                ("[[pub.connections]]: Facebook-Seiten und Instagram-Konten, welche Marken jedes bedient und welches die "
                 "Vorgabe ist. [[net.title]]: LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business "
                 "Profile, Reddit und Snapchat. [[intel.engines]]: die verwendeten Bildmodelle und der KI-Verbrauch "
                 "dieses Zeitraums."),
                ("[[ag.adAccounts]], [[ag.whitelabel]] und [[ag.apiKeys]] (Agency-Tarife): das Meta-Werbekonto und seine "
                 "Ausgabenlimits, Ihr Name und Ihre Farben auf der Prüfseite für Kunden sowie Schlüssel für API und "
                 "MCP."),
                ("[[ops.security]]: Passwort, Zwei-Faktor-Anmeldung und Abmelden überall. [[ops.invites]]: Einladungen "
                 "per E-Mail. [[ops.data]] (Inhaber): alles als ZIP exportieren oder den Workspace löschen."),
                ("Im Kontomenü (Ihr Name, oben rechts): [[theme.title]] — [[theme.dusk]] oder [[theme.day]] — und "
                 "[[lang.label]] für die Studio-Sprache, beides nur in diesem Browser gespeichert."),
            ],
            "notes": [
                ("Verbindungen, Engines und Schlüssel sind dem Inhaber vorbehalten; ein Mitglied sieht die Bereiche, kann "
                 "sie aber nicht ändern. Schlüssel werden verschlüsselt gespeichert und nur als gesetzt oder nicht "
                 "gesetzt angezeigt."),
            ],
        },
        "quality": {
            "title": "Prompts und Qualität: was Sie schreiben, und 720p oder 4K",
            "intro": ("Zwei Dinge entscheiden, wie gut ein generiertes Bild oder Video aussieht: was Sie schreiben, und "
                      "die Qualitätsstufe, die Sie wählen. Dieser Leitfaden gibt ein Prompt-Rezept für jede Stelle, an "
                      "der Sie eines schreiben können, und einen einfachen Vergleich der Videostufen."),
            "steps": [
                ("Das Rezept für jeden Bild-Prompt: Motiv + Schauplatz + Licht + Stimmung + was nicht erscheinen darf. "
                 "„Unser Trailschuh X2 auf nassem Granit im Morgengrauen, weiches Seitenlicht, Nebel im Tal, keine "
                 "Menschen, kein Text“ schlägt „schönes Schuhfoto“. Nennen Sie echte Materialien und Farben; die Farben "
                 "und Stilnotizen der Marke werden für Sie ergänzt."),
                ("Wo Sie Bild-Prompts schreiben: [[ed.bgPrompt]] im Editor ([[ed.bgGenerate]] erzeugt einen textfreien "
                 "Hintergrund, damit Ihre Ebenen scharf bleiben, {img_std} Credit); [[px.custom]] in [[px.nav]] für "
                 "eine Szene um das echte Produkt (ein Satz zu Schauplatz und Licht; das Produkt selbst bleibt "
                 "erhalten); die Beschreibung in [[rx.tab.static]] dafür, was sich an einer bestehenden Anzeige ändern "
                 "soll."),
                ("Bildqualität: Anzeigen in [[nav.studio]] und Hintergründe entstehen in Standardqualität ({img_std} "
                 "Credit je Bild). [[px.nav]] bietet [[px.qLow]] zum günstigen Ausprobieren und [[px.qHigh]] "
                 "({img_prem} Credits) für die Aufnahmen, die Sie tatsächlich veröffentlichen. Wählen Sie Premium für "
                 "Nahaufnahmen, Haut, Stoff, Metall und alles mit kleinem Text oder feinen Kanten."),
                ("Video-Briefing ([[vx.brief]]): das Angebot, der eine Satz, der gesagt werden muss, die Stimmung und wer "
                 "erscheint — „Frühjahrsaktion, 20 % auf alle Laufschuhe bis Sonntag; muss ‚kostenlose Rücksendung‘ "
                 "sagen; energisch, morgendlicher Stadtlauf, eine Läuferin, keine Logos anderer Marken.“ Verfeinern Sie "
                 "dann im Storyboard ([[vx.direct]]) jede Szene: [[vx.vo]] ist, was gesagt wird, [[vx.prompt]], was zu "
                 "sehen ist — eine Einstellung, eine Handlung, die Kamerabewegung benannt („langsame Fahrt nach "
                 "vorn“, „Handkamera folgt“)."),
                ("Präsenter und Casting: [[vx.pr.direction]] ist die Darbietung („warm, selbstsicher, leichtes "
                 "Lächeln“), [[vx.cast.brief]] die Person („eine Frau in den Dreißigern, kurzes dunkles Haar, "
                 "Leinenhemd“). Schreiben Sie das Skript als gesprochene Sprache, ein Gedanke je Satz, 20 bis 25 Wörter "
                 "je 10 Sekunden."),
                ("Videoqualität ([[vx.quality]]), je angefangenem Block von {block_s} Sekunden: Motion Graphic "
                 "{w_motion} Credits (Markenbilder und Text, kein KI-Material), Entwurf {w_draft}, Standard "
                 "{w_standard} ({res_std}), Premium {w_premium} ({res_prem}) und 4K {w_4k} ({res_4k}). Wählen Sie "
                 "anhand der Tabelle unten; das Storyboard zeigt die genauen Kosten, bevor [[vx.render]] etwas "
                 "berechnet."),
                ("Unabhängig von der Stufe: Generieren Sie drei Varianten, bewerten Sie sie ([[ip.scoreTitle]], "
                 "[[ip.fixes]]), veröffentlichen Sie die beste und lassen Sie die Marke aus Ihren Freigaben lernen. "
                 "Keine Qualitätseinstellung rettet einen vagen Prompt; ein präziser Prompt sieht selbst in Standard "
                 "gut aus."),
            ],
            "table": {
                "caption": "Standard ({res_std}) im Vergleich mit 4K",
                "head": ["", "Standard · {res_std}", "4K"],
                "rows": [
                    ["Credits je angefangenem Block von {block_s} Sekunden", "{w_standard}", "{w_4k}"],
                    ["Sieht richtig aus auf", "Telefonen: Feed, Stories, Reels, TikTok; den meisten bezahlten Social-Anzeigen",
                     "Großen Bildschirmen: YouTube, Smart-TV, Displays im Laden, Websites, Präsentationen"],
                    ["Wählen Sie es für", ("Tägliche organische Beiträge, Tests von Hooks und Angeboten, Entwürfe für einen "
                                          "Kunden, alles mit kurzer Lebensdauer"),
                     ("Hauptspots, Launches, bezahlte Kampagnen mit langer Laufzeit, Nahaufnahmen von Produktdetails, "
                      "Material, das Sie in andere Videos schneiden")],
                    ["Renderzeit", "Minuten", "Spürbar länger; rendern Sie erst, wenn das Storyboard endgültig ist"],
                    ["Dieselben Credits kaufen", "Etwa {ratio4k}-mal so viel Material",
                     "Einen Spot, den Sie auch herunterskaliert für jede Platzierung liefern können"],
                ],
            },
            "notes": [
                ("Premium ({res_prem}, {w_premium} Credits) liegt zwischen beiden: die Wahl für bezahltes Social, wenn "
                 "Telefone der Hauptbildschirm sind, das Produkt aber Details braucht. [[vx.saveRender]] erstellt nur "
                 "die geänderten Einstellungen neu, in derselben Stufe."),
                ("Jede Stufe trägt die maschinenlesbare KI-Kennzeichnung, und die Stufe ändert nie die Pflicht, "
                 "KI-Inhalte offenzulegen, wo das Gesetz es verlangt."),
            ],
        },
    },
}
