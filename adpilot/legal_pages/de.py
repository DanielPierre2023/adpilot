"""German wording of the legal pages (same structure as en.py)."""

C = {
    "ui": {
        "draft": "Entwurf — anwaltliche Prüfung ausstehend.",
        "toc": "Inhalt", "to_confirm": "vom Betreiber zu bestätigen", "and": " und ",
        "unlimited": "unbegrenzt", "on_request": "auf Anfrage", "once": "{n}, einmalig",
        "price_fmt": "{net} netto · {gross} inkl. {rate} % USt. ({country})",
        "plans_caption": ("Preise pro Monat. Umsatzsteuer für {country} angezeigt; an der Kasse gilt die "
                          "Umsatzsteuer des Landes Ihrer Rechnungsadresse."),
        "th_plan": "Tarif", "th_month": "Monatliche Abrechnung", "th_year": "Jährliche Abrechnung (pro Monat)",
        "th_credits": "Credits pro Zeitraum", "th_publishes": "Veröffentlichungen pro Zeitraum",
        "th_brands": "Marken", "th_seats": "Nutzer", "th_byo": "Generierungen mit eigenen Schlüsseln pro Zeitraum",
        "th_item": "Artikel", "th_price": "Preis", "th_billing": "Abrechnung",
        "billing_once": "einmalig", "billing_month": "monatlich, pro Einheit",
        "pack_credits": "{n} Credits", "pack_publishes": "{n} Veröffentlichungen",
        "extra_brand": "Zusätzliche Marke", "extra_seat": "Zusätzlicher Nutzer",
        "th_output": "Ergebnis", "th_cost": "Credits",
        "w_image": "Bild, {q}", "w_video": "Video, {q}, je angefangene {s} Sekunden",
        "w_motion": "Motion Graphics (Vorlagenanimation, kein KI-Filmmaterial), je angefangene {s} Sekunden",
        "w_copy": "Werbetext",
        "q_standard": "Standard", "q_premium": "Premium", "q_4k": "4K", "q_draft": "Entwurf",
        "q_economy": "Economy", "q_look": "Zwillings-Look (Outfit oder Umgebung)",
        "w_broll": "B-Roll-Zwischenschnitt in einem Zwillingsclip (5 Sekunden)", "w_avatar": "Zwillingsaufnahmen (Ihr Gesicht), {q}, je angefangene {s} Sekunden",
        "w_speech": "Zwillingsstimme, {q}, je 1.000 Zeichen", "w_clone": "Einrichtung der Zwillingsstimme, {q} (einmalig)",
        "q_cartoon": "Cartoon-Stil", "q_remix": "Remix einer statischen Anzeige", "q_clone": "Klon einer Videoanzeige, 720p",
        "q_clone_hd": "Klon einer Videoanzeige, 1080p", "q_restyle": "neuer Look für Ihre eigene Anzeige, 720p",
        "q_restyle_hd": "neuer Look für Ihre eigene Anzeige, 1080p",
        "w_cast_mascot": "Marken-Maskottchen-Bogen (Casting, einmalig)", "w_cast_presenter": "Generierter Presenter (Casting, einmalig)",
        "th_network": "Netzwerk", "th_scopes": "Berechtigungen (OAuth-Scopes)", "scopes_caption": "Angeforderte Berechtigungen je Netzwerk",
        "th_provider": "Anbieter", "th_purpose": "Zweck", "th_location": "Standort",
        "th_safeguard": "Garantie für Übermittlungen",
        "p_hosting": "Hosting, Auslieferung der Inhalte und Schutz vor Angriffen",
        "p_db": "Datenbank und Dateispeicher des Kontos", "p_pay": "Zahlungen, Rechnungen und Umsatzsteuerberechnung",
        "p_mail": "Service-E-Mails", "p_text": "Werbetexte und Website-Analyse",
        "p_openai": "Werbetexte, Bilder und Sprache", "p_google": "Werbetexte, Bilder und Video",
        "p_router": "Weiterleitung von Textanfragen an KI-Modelle", "p_fal": "Bilder und Video",
        "p_video": "Video", "p_voice": "Sprache", "p_image": "Bilder",
        "loc_us": "USA", "loc_global": "Weltweites Netzwerk (US-Unternehmen)", "loc_stripe": "EU (Irland) und USA",
        "loc_tbc": "Außerhalb der EU (zu bestätigen)",
        "sg_eu": "Nicht erforderlich (EU)",
        "sg_dpf": "EU-US-Datenschutzrahmen, sofern der Anbieter zertifiziert ist, sonst Standardvertragsklauseln",
        "th_name": "Name", "th_type": "Art", "th_duration": "Dauer", "th_category": "Kategorie",
        "t_cookie": "Cookie", "t_local": "Lokaler Speicher", "t_session": "Sitzungsspeicher",
        "cat_necessary": "Unbedingt erforderlich", "cat_functional": "Funktional (Ihre Einstellungen, kein Tracking)",
        "s_session": ("Hält Sie angemeldet (HttpOnly, SameSite=Lax, Secure über HTTPS). Wird bei der Anmeldung "
                      "gesetzt."),
        "s_consent": ("Speichert während der Registrierung, dass Sie den Bedingungen und der Datenschutzerklärung "
                      "zugestimmt haben, damit die Zustimmung im neuen Konto erfasst wird. Wird nur an die "
                      "Registrierungsseiten gesendet."),
        "s_ack": "Speichert, dass Sie den Cookie-Hinweis geschlossen haben.",
        "s_locale": "Die gewählte Sprache der Oberfläche.",
        "s_theme": "Die gewählte Darstellung des Studios (Dämmerung oder Tageslicht).",
        "s_rail": "Ob Sie das Seitenmenü des Studios mit Beschriftungen ausgeklappt oder auf Symbole eingeklappt lassen.",
        "s_panel": "Ob Sie das Seitenpanel des Agenten offen oder geschlossen gelassen haben.",
        "s_panel_w": "Die Breite, die Sie dem Seitenpanel des Agenten auf einem Desktop-Bildschirm gegeben haben.",
        "s_brand": "Die Marke, an der Sie im Studio zuletzt gearbeitet haben.",
        "s_ob": "Ob Sie die Einführung in das Studio durchlaufen oder übersprungen haben.",
        "s_dash_stars": "Kampagnen, die Sie im Dashboard mit einem Stern markiert haben. Eine Liste je angemeldetem Nutzer, benannt nach der internen Konto-ID (nie nach Ihrer E-Mail-Adresse).",
        "s_dash_pins": "Aktivitäten, die Sie im Dashboard angeheftet haben. Eine Liste je angemeldetem Nutzer, benannt nach der internen Konto-ID (nie nach Ihrer E-Mail-Adresse).",
        "s_rlang": "Die Sprache einer geteilten Freigabeseite.",
        "s_twin_selection": "Die Kennungen des gewählten Zwillings und Skripts, damit Sie nach dem Neuladen dieses Tabs fortfahren können.",
        "s_rname": "Der Name, den Sie auf einer geteilten Freigabeseite eingeben.",
        "s_rtoken": "Der Zugangsschlüssel eines Freigabelinks, solange die Seite geöffnet ist.",
        "d_days": "{n} Tage", "d_minutes": "{n} Minuten", "d_until_clear": "Bis Sie die Browserdaten löschen",
        "d_tab": "Bis Sie den Tab schließen",
        "media_keep": "aufbewahrt, bis Sie diese oder das Konto löschen",
        "media_days": "automatisch {n} Tage nach der Erstellung gelöscht oder früher, wenn Sie sie löschen",
        "overage_on": ("Nutzung über Ihr Kontingent hinaus wird nur berechnet, wenn der Kontoinhaber unter Abrechnung "
                       "Mehrverbrauch aktiviert, mit einem monatlichen Ausgabenlimit zwischen {min} € und {max} €; "
                       "die Stückpreise werden dort vor der Aktivierung angezeigt. Standardmäßig ist Mehrverbrauch "
                       "deaktiviert."),
        "overage_off": ("Nutzung über Ihr Kontingent hinaus wird nie automatisch berechnet: Ist das Kontingent "
                        "aufgebraucht, können Sie ein Paket kaufen oder den Tarif wechseln."),
        "dsa_langs": "Englisch und Griechisch",
    },
    "legal": {
        "intro": [("company",)],
        "sections": [
            ("contact", "Kontakt", [
                ("E-Mail: {email}. Nachrichten werden von Menschen gelesen und beantwortet, nicht nur von "
                 "automatisierten Systemen."),
                "Sitz: {office}.",
            ]),
            ("dsa", "Kontaktstellen nach dem Gesetz über digitale Dienste", [
                ("Für Behörden der Mitgliedstaaten, die Europäische Kommission und das Europäische Gremium für "
                 "digitale Dienste (Artikel 11 der Verordnung (EU) 2022/2065) sowie für Nutzer des Dienstes "
                 "(Artikel 12): {email}. Sprachen: {dsa_langs}."),
                "Um Inhalte zu melden, die Sie für rechtswidrig halten, nutzen Sie bitte das Formular unter {report}.",
            ]),
            ("disputes", "Verbraucherbeschwerden und Streitbeilegung", [
                ("Beschwerden können Sie an {email} senden. Wir sind nicht verpflichtet und nicht bereit, an "
                 "Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen; können wir eine "
                 "Beschwerde nicht lösen, teilen wir Ihnen in Textform die zuständige Stelle mit und ob wir an einem "
                 "Verfahren teilnehmen. Die EU-Plattform zur Online-Streitbeilegung wurde am 20. Juli 2025 "
                 "eingestellt."),
            ]),
            ("documents", "Rechtliche Dokumente", [
                ("ul", ["{terms}", "{privacy}", "{cookies}", "{accessibility}", "{withdraw}", "{report}"]),
            ]),
        ],
        "numbered": False,
    },
    "terms": {
        "meta": "Version {terms_version}",
        "sections": [
            ("parties", "Wer wir sind und für wen diese Bedingungen gelten", [
                ("Diese Allgemeinen Geschäftsbedingungen bilden den Vertrag zwischen {name}, {legal_form}, "
                 "Registernummer {reg}, USt-IdNr. {vat}, Sitz: {office} („wir“), und Ihnen, der Person oder dem "
                 "Unternehmen, die bzw. das ein AdPilot-Konto anlegt („Sie“). Kontakt: {email}."),
                ("Sie sind Verbraucher, wenn Sie als natürliche Person AdPilot zu Zwecken nutzen, die überwiegend "
                 "weder Ihrer gewerblichen noch Ihrer selbständigen beruflichen Tätigkeit zugerechnet werden können. "
                 "Einige Abschnitte gewähren Verbrauchern zusätzliche Rechte. Nichts in diesen Bedingungen schränkt "
                 "Rechte ein, die Ihnen zwingendes Verbraucherrecht gewährt."),
                ("Der Vertrag kann auf Englisch, Rumänisch, Griechisch, Französisch oder Deutsch geschlossen werden; "
                 "alle Fassungen haben denselben Inhalt. Die von Ihnen akzeptierte Version wird in Ihrem Konto "
                 "gespeichert; diese Seite zeigt stets die geltende Version, die Sie speichern oder ausdrucken "
                 "können."),
            ]),
            ("service", "Der Dienst", [
                ("AdPilot ist ein Online-Werbestudio. Sie fügen eine Marke über ihre Website hinzu; AdPilot analysiert "
                 "die Website und erstellt mithilfe von KI-Modellen Werbetexte, Bilder und Videos, ermöglicht Ihnen, "
                 "die Ergebnisse zu bearbeiten und herunterzuladen oder auf den von Ihnen verbundenen Social-Media-"
                 "Konten zu veröffentlichen und einzuplanen."),
                ("AdPilot ist ein digitaler Dienst, der während der Laufzeit Ihres Tarifs fortlaufend bereitgestellt "
                 "wird. Wir können Funktionen verbessern oder ändern. Die wesentlichen Merkmale eines bezahlten "
                 "Tarifs behalten wir für den bezahlten Zeitraum bei und kündigen Änderungen zu Ihrem Nachteil "
                 "rechtzeitig an (Abschnitt „Änderungen dieser Bedingungen“)."),
            ]),
            ("account", "Vertragsschluss und Ihr Konto", [
                ("ul", [
                    ("Zur Eröffnung eines Kontos geben Sie Ihre E-Mail-Adresse und ein Passwort ein und akzeptieren "
                     "diese Bedingungen sowie {privacy}. Vor dem Absenden können Sie Ihre Eingaben im Formular "
                     "korrigieren. Der kostenlose Vertrag kommt mit der Erstellung des Kontos zustande."),
                    ("Um einen Tarif oder ein Paket zu kaufen, wählen Sie diesen bzw. dieses unter Abrechnung im "
                     "{studio}. Sie werden zur Bezahlseite unseres Zahlungsdienstleisters Stripe weitergeleitet, wo "
                     "Sie den Gesamtpreis inklusive Umsatzsteuer sehen, Ihre Angaben korrigieren können und mit der "
                     "Zahlungsschaltfläche bestätigen. Der kostenpflichtige Vertrag kommt mit der Bestätigung der "
                     "Zahlung zustande. Anschließend senden wir Ihnen eine E-Mail mit den Vertragsdetails, diesen "
                     "Bedingungen und der Widerrufsbelehrung."),
                    ("Sie müssen mindestens 18 Jahre alt sein. Handeln Sie für ein Unternehmen, bestätigen Sie, dass "
                     "Sie es vertreten dürfen."),
                    ("Halten Sie Ihre Zugangsdaten geheim. Der Kontoinhaber verwaltet die Mitglieder und deren "
                     "Rechte, die verbundenen Social-Media-Konten, die Abrechnung und die Kontodaten."),
                ]),
            ]),
            ("plans", "Tarife, Credits und Veröffentlichungen", [
                "Die Tarife und ihre Leistungen:",
                ("plans",),
                ("ul", [
                    ("Credits bezahlen die Generierung bei unseren KI-Anbietern. Jeder Tarif enthält Credits und "
                     "Veröffentlichungen (Beiträge, die tatsächlich in einem Netzwerk erscheinen) für jeden "
                     "Abrechnungszeitraum. Der Tarif Free enthält einmalig {free_credits} Credits und "
                     "{free_publishes} Veröffentlichungen pro Zeitraum; seine Bilder tragen ein Wasserzeichen."),
                    ("Das enthaltene Kontingent wird zu Beginn jedes Abrechnungszeitraums erneuert. Nicht genutzte "
                     "enthaltene Credits und Veröffentlichungen werden nicht übertragen."),
                    ("Als Pakete gekaufte Credits und Veröffentlichungen werden Ihrem Konto gutgeschrieben, nach dem "
                     "enthaltenen Kontingent verbraucht, bei der Verlängerung nicht zurückgesetzt und bleiben "
                     "verfügbar, solange das Konto besteht."),
                    "{overage}",
                ]),
                "Verbrauchte Credits je Ergebnis:",
                ("weights",),
                "Pakete und Zusatzoptionen:",
                ("packs",),
            ]),
            ("prices", "Preise, Umsatzsteuer und Zahlung", [
                ("Unsere Preise werden netto festgelegt. Verbraucher in der EU zahlen die Umsatzsteuer ihres "
                 "Wohnsitzlandes; der Gesamtbetrag inklusive Umsatzsteuer wird vor der Zahlung auf der Bezahlseite "
                 "und auf der Rechnung angezeigt. Geschäftskunden mit gültiger USt-IdNr. aus einem anderen "
                 "EU-Mitgliedstaat werden im Reverse-Charge-Verfahren ohne Umsatzsteuer abgerechnet. Die "
                 "Umsatzsteuer wird von Stripe Tax anhand Ihrer Rechnungsadresse und USt-IdNr. berechnet."),
                ("Die Tabellen in diesem Abschnitt zeigen den Nettopreis und, für das anhand Ihrer Verbindung "
                 "erkannte Land, den Bruttopreis. Der auf der Bezahlseite angezeigte Betrag ist der Betrag, den Sie "
                 "zahlen."),
                ("Die Zahlung erfolgt über Stripe, per Karte oder mit einer anderen auf der Bezahlseite angebotenen "
                 "Methode. Ihre Kartendaten gehen direkt an Stripe und erreichen nie unsere Server. Rechnungen "
                 "finden Sie unter Abrechnung."),
            ]),
            ("renewal", "Laufzeit, Verlängerung, Testzeitraum und Kündigung", [
                ("ul", [
                    ("Tarife laufen nach Ihrer Wahl einen Monat oder ein Jahr und verlängern sich automatisch um "
                     "denselben Zeitraum zum dann geltenden Preis, bis Sie kündigen. Preisänderungen kündigen wir "
                     "mindestens 30 Tage vor der Verlängerung an, für die sie gelten."),
                    ("Sie können jederzeit unter Abrechnung mit der Schaltfläche „Abonnement kündigen“ "
                     "(Stripe-Kundenportal) kündigen. Der Tarif endet dann mit Ablauf des bezahlten Zeitraums: Bis "
                     "dahin behalten Sie den Zugang und es erfolgen keine weiteren Abbuchungen. Danach läuft das "
                     "Konto im Tarif Free weiter."),
                    ("Die Tarife {trial_plans} können Sie {trial_days} Tage lang kostenlos testen, einmal pro Konto. "
                     "Zu Beginn hinterlegen Sie eine Zahlungsmethode; die erste Zahlung wird am Ende des "
                     "Testzeitraums eingezogen, sofern Sie nicht vorher kündigen. Ist am Ende keine Zahlungsmethode "
                     "hinterlegt, endet der Testzeitraum kostenfrei."),
                    ("Den Tarif können Sie im Kundenportal wechseln. Vor Ihrer Bestätigung zeigt das Portal die "
                     "Preisdifferenz und den Zeitpunkt, zu dem der Wechsel wirksam wird."),
                ]),
            ]),
            ("withdrawal", "Widerrufsrecht für Verbraucher", [
                ("Wenn Sie Verbraucher sind, können Sie einen kostenpflichtigen Vertrag binnen 14 Tagen ohne Angabe "
                 "von Gründen widerrufen. Dies ist online mit der Funktion „{withdraw}“ möglich (in der Fußzeile "
                 "jeder Seite und unter Abrechnung im Studio, bestätigt mit der Schaltfläche „{confirm_label}“), mit "
                 "dem untenstehenden Muster-Widerrufsformular oder mit jeder anderen eindeutigen Erklärung an "
                 "{email}."),
                ("AdPilot ist ein digitaler Dienst. Beginnt der Dienst während der Widerrufsfrist, verlieren Sie Ihr "
                 "Widerrufsrecht dadurch nicht. Widerrufen Sie, nachdem Sie uns um den Beginn gebeten haben, zahlen "
                 "Sie nur den Teil des Dienstes, der bis zu Ihrer Mitteilung erbracht wurde, im Verhältnis zum "
                 "Gesamtpreis: bei einem Abonnement den abgelaufenen Teil des bezahlten Zeitraums oder, falls "
                 "höher, den Anteil der im Zeitraum enthaltenen Credits, den Sie bis zum Widerruf verbraucht "
                 "hatten; bei einem Paket "
                 "den bereits verbrauchten Teil der Credits oder Veröffentlichungen. Den Rest erstatten wir Ihnen "
                 "(Artikel 14 Absatz 3 und Artikel 16 Buchstabe a der Richtlinie 2011/83/EU in der Auslegung durch "
                 "den Gerichtshof der Europäischen Union in der Rechtssache C-234/25)."),
                ("withdrawal",),
                ("Der Widerruf beendet den betreffenden Vertrag: Ein Abonnement wird sofort beendet und das Konto "
                 "läuft im Tarif Free weiter; bei einem Paket werden die nicht genutzten Einheiten aus dem Konto "
                 "entfernt."),
            ]),
            ("own-keys", "Eigene Schlüssel von KI-Anbietern", [
                ("In Tarifen, die dies zulassen, kann der Kontoinhaber API-Schlüssel eigener Konten bei KI-Anbietern "
                 "hinterlegen. Generierungen mit Ihren Schlüsseln verbrauchen bis zum oben genannten Limit des "
                 "Tarifs pro Zeitraum keine Credits; Veröffentlichungen werden weiterhin auf Ihr "
                 "Veröffentlichungskontingent angerechnet."),
                ("Den Vertrag schließen Sie direkt mit diesem Anbieter, zahlen dessen Entgelte und sind für die "
                 "Einhaltung seiner Bedingungen verantwortlich. Wir speichern die Schlüssel verschlüsselt, verwenden "
                 "sie nur für Ihre Anfragen und zeigen sie nie wieder vollständig an."),
            ]),
            ("social", "Verbundene Social-Media-Konten", [
                ("Wenn Sie ein soziales Netzwerk verbinden (zum Beispiel Facebook, Instagram, Threads, LinkedIn, "
                 "TikTok, YouTube, Pinterest, X, Reddit, Snapchat oder Google Business Profile), ermächtigen Sie "
                 "AdPilot, im Namen der ausgewählten Konten nach den Bedingungen dieses Netzwerks zu "
                 "veröffentlichen. Sie können die Verbindung jederzeit trennen. Netzwerke können Beiträge "
                 "einschränken, prüfen oder ablehnen; wir können nicht garantieren, dass ein Netzwerk einen Beitrag "
                 "annimmt oder bestehen lässt."),
            ]),
            ("acceptable-use", "Zulässige Nutzung, Moderation und Beschwerden", [
                ("Sie dürfen AdPilot nicht für rechtswidrige oder fremde Rechte verletzende Inhalte oder Werbung "
                 "nutzen — etwa irreführende oder aggressive Werbung, unzulässige Gesundheits-, Finanz- oder "
                 "Glücksspielaussagen, rechtswidrige Hassrede, Inhalte, die Minderjährige sexualisieren, oder "
                 "Verletzungen von Urheber-, Marken-, Persönlichkeits- oder Datenschutzrechten — und auch nicht für "
                 "Spam, Schadsoftware oder Versuche, den Dienst zu kompromittieren, zu überlasten oder zu "
                 "dekompilieren oder auf Daten eines anderen Kontos zuzugreifen."),
                ("Wie wir Inhalte moderieren (Artikel 14 des Gesetzes über digitale Dienste): Wir prüfen Inhalte "
                 "nicht vor der Veröffentlichung. Bei der Generierung laufen automatisierte Prüfungen: "
                 "Compliance-Prüfungen markieren regulierte Aussagen (zum Beispiel zu Gesundheit, Finanzen, "
                 "Immobilien, Alkohol, Glücksspiel und Kryptowerten) und fügen die von Ihnen konfigurierten oder "
                 "gesetzlich vorgeschriebenen Hinweise hinzu, und eine Qualitätsbewertung beurteilt jedes Motiv. "
                 "Diese Prüfungen beraten Sie; sie entfernen keine Inhalte. KI-Anbieter können Anfragen nach ihren "
                 "eigenen Nutzungsrichtlinien ablehnen."),
                ("Jede Person kann Inhalte, die sie für rechtswidrig hält, über das Formular unter {report} melden. "
                 "Wir bearbeiten Meldungen unverzüglich, sorgfältig und objektiv und informieren die meldende Person "
                 "und den betroffenen Nutzer über unsere Entscheidung. Entfernen oder sperren wir Inhalte oder "
                 "sperren oder schließen wir ein Konto, erhält der betroffene Nutzer eine Begründung, sofern dies "
                 "nicht gesetzlich untersagt ist."),
                ("Wir können ein Konto sperren oder schließen, das schwerwiegend oder wiederholt gegen diese "
                 "Bedingungen oder das Gesetz verstößt oder nicht zahlt — nach einer Abmahnung, wo diese zumutbar "
                 "ist, und sofort in dringenden Fällen wie einem Sicherheitsrisiko oder offensichtlich "
                 "rechtswidrigen Inhalten."),
                ("Gegen eine Moderationsentscheidung oder in jeder anderen Angelegenheit können Sie sich innerhalb "
                 "von sechs Monaten mit einer Beschwerde an {email} wenden. Jede Beschwerde wird von einem Menschen "
                 "geprüft, und wir antworten Ihnen in Textform."),
            ]),
            ("ai-output", "KI-generierte Ergebnisse", [
                ("Ergebnisse werden von KI-Modellen erzeugt. Sie können ungenau sein, Inhalten ähneln, die für "
                 "andere erstellt wurden, oder für Ihren Zweck ungeeignet sein. Prüfen Sie jedes Motiv vor der "
                 "Verwendung. Sie sind für das verantwortlich, was Sie veröffentlichen, einschließlich der "
                 "Einhaltung des Werberechts und der Richtlinien des jeweiligen Netzwerks."),
                ("Bildmotive, die AdPilot aus KI-generierten Bildern zusammensetzt, tragen maschinenlesbare "
                 "Kennzeichnungen, die sie als KI-generiert ausweisen (IPTC-Metadaten zum digitalen Quelltyp und, "
                 "sofern aktiviert, C2PA Content Credentials), und wenn wir für Sie veröffentlichen, setzen wir die "
                 "KI-Kennzeichnungen der Netzwerke. Entfernen Sie diese Kennzeichnungen nicht."),
                ("Veröffentlichen Sie Bilder, Audio- oder Videoinhalte, die realen Personen, Gegenständen, Orten "
                 "oder Ereignissen ähneln und fälschlich als echt erscheinen könnten („Deepfakes“), müssen Sie "
                 "offenlegen, dass sie künstlich erzeugt oder manipuliert wurden (Artikel 50 Absatz 4 der Verordnung "
                 "(EU) 2024/1689 über künstliche Intelligenz). Dasselbe gilt für KI-generierte Texte, die "
                 "veröffentlicht werden, um die Öffentlichkeit über Angelegenheiten von öffentlichem Interesse zu "
                 "informieren, es sei denn, ein Mensch hat sie geprüft und trägt die redaktionelle Verantwortung."),
                "AdPilot trainiert keine KI-Modelle mit Ihren Inhalten.",
            ]),
            ("content", "Ihre Inhalte, geistiges Eigentum und Lizenz", [
                ("Sie behalten alle Rechte an den von Ihnen bereitgestellten Materialien (Logos, Bilder, Texte, "
                 "Website-Inhalte). Für die Dauer des Vertrags räumen Sie uns eine nicht ausschließliche Lizenz ein, "
                 "diese zu hosten, zu verarbeiten, zu übermitteln und daraus Ergebnisse zu erzeugen, ausschließlich "
                 "um Ihnen den Dienst zu erbringen."),
                ("Im Verhältnis zwischen Ihnen und uns gehören die für Sie erzeugten Ergebnisse Ihnen: Soweit wir "
                 "Rechte daran haben, räumen wir Ihnen eine weltweite, unbefristete und unbeschränkte Lizenz ein, "
                 "sie zu nutzen, zu bearbeiten und zu veröffentlichen, auch kommerziell. Ob KI-Ergebnisse "
                 "urheberrechtlich geschützt sind, hängt vom anwendbaren Recht ab; wir garantieren dies nicht und "
                 "auch nicht, dass sie frei von Rechten Dritter sind — prüfen Sie Ergebnisse, die bestehenden "
                 "Marken, Werken oder Personen ähneln."),
                ("Sie bestätigen, dass Sie die Rechte an allem besitzen, was Sie hochladen oder uns zur Verwendung "
                 "vorgeben. Unsere Software, das Studio und unsere Marke bleiben unser Eigentum."),
            ]),
            ("export", "Datenexport und Anbieterwechsel", [
                ("Kontoinhaber können die Kontodaten jederzeit kostenlos exportieren: ein ZIP-Archiv mit einer "
                 "strukturierten JSON-Datei (data.json) mit Arbeitsbereich, Marken, Kampagnen, Anzeigensets, Nutzern "
                 "und weiteren Datensätzen sowie den Mediendateien in ihren Formaten (PNG-Bilder, MP4-Videos). "
                 "Geheimnisse wie Social-Media-Tokens, API-Schlüssel und Secrets der Zwei-Faktor-Authentifizierung "
                 "werden nicht exportiert. Enthält ein Konto mehr als {max_media} Mediendateien oder "
                 "{max_media_gb} GB, weist das Archiv darauf hin, und den Rest stellen wir auf Anfrage an {email} "
                 "bereit."),
                ("Wir erheben keine Wechsel- oder Ausstiegsentgelte (Verordnung (EU) 2023/2854, Datengesetz). Das "
                 "Ende eines bezahlten Tarifs löscht nichts: Das Konto läuft im Tarif Free weiter und die Daten "
                 "bleiben bis zur Löschung des Kontos exportierbar. Löscht der Inhaber das Konto, werden dessen "
                 "Daten gelöscht (siehe {privacy}). Auf Anfrage unterstützen wir Sie bei der Übertragung der "
                 "exportierbaren Daten zu einem anderen Anbieter."),
            ]),
            ("liability", "Haftung", [
                ("Wir haften unbeschränkt für Vorsatz und grobe Fahrlässigkeit, für Schäden aus der Verletzung des "
                 "Lebens, des Körpers oder der Gesundheit sowie überall dort, wo zwingendes Recht, einschließlich des "
                 "Produkthaftungsrechts, dies vorsieht."),
                ("Bei leichter Fahrlässigkeit haften wir nur für die Verletzung wesentlicher Vertragspflichten — "
                 "solcher, deren Erfüllung die ordnungsgemäße Durchführung des Vertrags erst ermöglicht und auf "
                 "deren Einhaltung Sie vertrauen dürfen — und nur für den vertragstypischen, bei Vertragsschluss "
                 "vorhersehbaren Schaden. Gegenüber Geschäftskunden ist diese Haftung zusätzlich je Vertragsjahr auf "
                 "die in den zwölf Monaten vor dem Ereignis gezahlten Beträge begrenzt."),
                ("Wir streben eine hohe Verfügbarkeit an, können aber keinen unterbrechungsfreien Dienst garantieren; "
                 "Wartungsarbeiten und Störungen bei Hosting- und KI-Anbietern oder Netzwerken können zu "
                 "Unterbrechungen führen."),
                ("Verbraucher behalten alle gesetzlichen Rechte, wenn der digitale Dienst nicht vertragsgemäß ist, "
                 "einschließlich Herstellung des vertragsgemäßen Zustands, Preisminderung oder Vertragsbeendigung "
                 "(Richtlinie (EU) 2019/770)."),
            ]),
            ("law", "Anwendbares Recht und Gerichtsstand", [
                ("Für diese Bedingungen gilt das Recht der Republik Zypern unter Ausschluss seiner "
                 "Kollisionsnormen und des UN-Kaufrechts. Sind Sie Verbraucher mit gewöhnlichem Aufenthalt in einem "
                 "anderen Land, bleibt Ihnen der Schutz der zwingenden Bestimmungen des Rechts Ihres "
                 "Aufenthaltslandes erhalten (Artikel 6 der Verordnung (EG) Nr. 593/2008, Rom I)."),
                ("Verbraucher können vor den Gerichten ihres Wohnsitzlandes oder Zyperns klagen; wir können einen "
                 "Verbraucher nur vor den Gerichten seines Wohnsitzlandes verklagen (Artikel 17 und 18 der "
                 "Verordnung (EU) Nr. 1215/2012, Brüssel Ia). Für Geschäftskunden sind die Gerichte der Republik "
                 "Zypern ausschließlich zuständig."),
            ]),
            ("complaints", "Beschwerden und alternative Streitbeilegung", [
                "Bitte richten Sie Beschwerden an {email}. Wir bestätigen den Eingang und antworten in Textform.",
                ("Wir sind nicht verpflichtet und nicht bereit, an Streitbeilegungsverfahren vor einer "
                 "Verbraucherschlichtungsstelle teilzunehmen. Können wir eine Beschwerde nicht gemeinsam lösen, "
                 "teilen wir Ihnen auf einem dauerhaften Datenträger die zuständige Stelle mit und ob wir an einem "
                 "Verfahren teilnehmen. Die EU-Plattform zur Online-Streitbeilegung wurde am 20. Juli 2025 "
                 "eingestellt."),
            ]),
            ("changes", "Änderungen dieser Bedingungen", [
                ("Wir können diese Bedingungen aus triftigen Gründen ändern, etwa wegen neuer gesetzlicher "
                 "Anforderungen, neuer Funktionen oder aus Sicherheitsgründen. Wir informieren Kontoinhaber "
                 "mindestens 30 Tage vor Inkrafttreten einer Änderung per E-Mail und beschreiben sie. Sind Sie nicht "
                 "einverstanden, können Sie vor Wirksamwerden der Änderung kündigen; bereits begonnene bezahlte "
                 "Zeiträume laufen zu den bisherigen Bedingungen weiter."),
            ]),
            ("final", "Schlussbestimmungen", [
                ("Ist eine Bestimmung dieser Bedingungen unwirksam, bleiben die übrigen wirksam. Unsere Kontaktdaten "
                 "finden Sie auf der Seite {legal}."),
            ]),
        ],
    },
    "privacy": {
        "meta": "Version {privacy_version}",
        "sections": [
            ("controller", "Verantwortlicher und Kontakt", [
                ("{name}, {legal_form}, Registernummer {reg}, Sitz: {office}, ist Verantwortlicher für die in dieser "
                 "Erklärung beschriebenen personenbezogenen Daten. Für alle Fragen zum Datenschutz, einschließlich "
                 "der Ausübung Ihrer Rechte, schreiben Sie uns an {email}."),
            ]),
            ("data", "Welche Daten wir verarbeiten", [
                ("ul", [
                    ("Kontodaten: E-Mail-Adresse, Name, sofern Sie ihn angeben, ein gesalzener Hash des Passworts, "
                     "Konto, Rolle und Rechte, der Nachweis Ihrer Zustimmung zu den Bedingungen und dieser Erklärung "
                     "sowie die Einstellungen der Zwei-Faktor-Authentifizierung, sofern Sie diese aktivieren."),
                    ("Marken- und Inhaltsdaten: die von Ihnen hinzugefügten Websites, die daraus gewonnenen "
                     "Markendetails, hochgeladene Materialien sowie die Texte, Bilder und Videos, die Sie erzeugen, "
                     "bearbeiten, einplanen oder veröffentlichen."),
                    ("Verbundene Social-Media-Konten: die Zugriffstokens und Kennungen, die uns das Netzwerk bei der "
                     "Verbindung übermittelt (Einzelheiten zu Facebook und Instagram unten)."),
                    ("Abrechnungsdaten: Tarif, Abonnementstatus, Rechnungen, Zahlungen, Erstattungen und USt-IdNr., "
                     "sofern Sie sie angeben. Kartendaten verarbeitet Stripe; sie erreichen nie unsere Server."),
                    ("Kommunikation: E-Mails, die Sie uns senden, Widerrufserklärungen, Meldungen rechtswidriger "
                     "Inhalte und Beschwerden, jeweils mit Datum und Uhrzeit."),
                    ("Technische Daten: IP-Adresse, Browsertyp und Anfrageprotokolle (Methode, Pfad, Status und "
                     "Dauer — niemals URL-Parameter), verwendet für Sicherheit, Ratenbegrenzung und Fehlerbehebung."),
                    ("Freigabelinks: der Name, den eine prüfende Person auf einer geteilten Freigabeseite eingibt, "
                     "und ihre Kommentare."),
                ]),
            ]),
            ("purposes", "Zwecke und Rechtsgrundlagen", [
                ("ul", [
                    ("Bereitstellung des Dienstes und des Kontos sowie Vertragserfüllung, einschließlich "
                     "Service-E-Mails wie Bestätigungen, Verifizierungscodes und Hinweisen zum Testzeitraum oder zu "
                     "Zahlungen — Art. 6 Abs. 1 lit. b DSGVO (Vertrag)."),
                    ("Zahlungen, Rechnungen, Umsatzsteuer und Buchhaltung — Art. 6 Abs. 1 lit. b und c DSGVO "
                     "(Vertrag sowie steuer- und handelsrechtliche Pflichten)."),
                    ("Bearbeitung von Widerrufserklärungen, Beschwerden und Meldungen rechtswidriger Inhalte — "
                     "Art. 6 Abs. 1 lit. c DSGVO (Pflichten aus dem Verbraucherrecht und dem Gesetz über digitale "
                     "Dienste)."),
                    ("Sicherheit, Missbrauchs- und Betrugsprävention, Ratenbegrenzung und Protokolle — Art. 6 Abs. 1 "
                     "lit. f DSGVO (unser berechtigtes Interesse an einem sicheren und zuverlässigen Dienst)."),
                    ("Marketing-E-Mails senden wir nicht ohne Ihre Einwilligung (Art. 6 Abs. 1 lit. a DSGVO), die "
                     "Sie jederzeit widerrufen können."),
                ]),
                ("E-Mail-Adresse und Passwort sind für den Vertragsschluss erforderlich; ohne sie können wir den "
                 "Dienst nicht erbringen. Wir treffen keine ausschließlich auf automatisierter Verarbeitung "
                 "beruhenden Entscheidungen, die Ihnen gegenüber rechtliche Wirkung entfalten oder Sie in ähnlicher "
                 "Weise erheblich beeinträchtigen."),
            ]),
            ("meta", "Daten von Facebook und Instagram", [
                ("Wenn Sie Facebook oder Instagram verbinden, erhalten wir über Facebook Login für jede gewählte "
                 "Facebook-Seite und das verknüpfte Instagram-Professional-Konto ein Zugriffstoken, die IDs, Namen "
                 "und Nutzernamen der Seite und des Instagram-Kontos, die erteilten Berechtigungen und Ihre "
                 "app-spezifische Facebook-Nutzer-ID. Ihr Facebook-Passwort erhalten wir nicht."),
                ("Wir verwenden die Tokens nur für das, worum Sie uns in AdPilot bitten: die Seiten und "
                 "Instagram-Konten aufzulisten, in deren Namen Sie veröffentlichen können, die von Ihnen erstellten "
                 "Beiträge zu veröffentlichen oder einzuplanen, ID und Link des Beitrags auszulesen, die Verbindung "
                 "zu prüfen und einen Beitrag zu löschen, wenn Sie ihn zurücknehmen. Wir fordern pages_show_list, "
                 "pages_manage_posts, pages_read_engagement, business_management, instagram_basic und "
                 "instagram_content_publish nur zu diesen Zwecken an. Wir verkaufen diese Daten nicht und nutzen "
                 "sie nicht für Werbeprofile."),
                ("Die Tokens werden im Ruhezustand verschlüsselt (AES-256-GCM), nie im Browser angezeigt und nie in "
                 "Protokolle geschrieben."),
            ]),
            ("ads", "Daten zu bezahlter Werbung (Meta Ads)", [
                ("Verbindet der Kontoinhaber ein Meta-Werbekonto für bezahlte Kampagnen (eine vom Veröffentlichen "
                 "getrennte Verbindung), erhalten wir über Facebook Login ein Zugriffstoken mit den Berechtigungen "
                 "{ads_scopes} sowie die Listen der Werbekonten (ID, Name, Währung, Status, Zeitzone), der "
                 "Facebook-Seiten (mit dem verknüpften Instagram-Konto) und der Pixel, auf die das Token zugreifen "
                 "kann. Anschließend wählen Sie das Werbekonto, die Seite und das Pixel, die AdPilot verwendet."),
                ("Wir nutzen diese Verbindung nur für das, worum Sie uns bitten: die Kampagnen, die Sie aus AdPilot "
                 "starten, anzulegen, zu starten, zu pausieren und zu beenden, im Rahmen des Budgets und der "
                 "monatlichen Ausgabengrenze, die Sie festlegen. Für jede gestartete Kampagne lesen wir die Zahlen "
                 "von Meta je Anzeige und Tag — Impressionen, Reichweite, Frequenz, Klicks, Ausgaben, Conversions und "
                 "Umsatz —, um Ihnen Berichte anzuzeigen, Kampagnen bei Erreichen Ihrer monatlichen Ausgabengrenze "
                 "zu pausieren und Anzeigen zu erkennen, deren Ergebnisse nachlassen (Anzeigenermüdung). Diese Zahlen "
                 "sind Statistiken über Ihre Kampagnen; Daten über die einzelnen Personen, die Ihre Anzeigen gesehen "
                 "haben, erhalten wir nicht."),
                ("Rechtsgrundlage: Artikel 6 Absatz 1 Buchstabe b DSGVO (der Vertrag). Das Token wird im Ruhezustand "
                 "verschlüsselt (AES-256-GCM) und nie im Browser angezeigt. Wenn Sie das Werbekonto trennen, werden "
                 "die Verbindung und ihr Token gelöscht; die Kampagnenzahlen bleiben in Ihrem Konto und werden mit "
                 "ihm gelöscht."),
            ]),
            ("scopes", "Bei jedem Netzwerk angeforderte Berechtigungen", [
                ("Wenn Sie ein Netzwerk verbinden, fordert AdPilot nur die hier aufgeführten Berechtigungen an und "
                 "nutzt sie nur zu den oben beschriebenen Zwecken: die Konten aufzulisten, in deren Namen Sie "
                 "veröffentlichen können, Ihre Beiträge zu veröffentlichen oder einzuplanen, deren ID und Link "
                 "auszulesen, die Verbindung zu prüfen und einen Beitrag zu löschen, den Sie zurücknehmen."),
                ("scopes",),
            ]),
            ("recipients", "Empfänger und Auftragsverarbeiter", [
                ("Diese Dienstleister verarbeiten personenbezogene Daten in unserem Auftrag und nach unseren "
                 "Weisungen (Art. 28 DSGVO). KI-Anbieter erhalten den Inhalt von Generierungsanfragen (zum Beispiel "
                 "die betroffenen Markendetails, Texte und Bilder) nur, wenn Sie eine Generierung anfordern."),
                ("processors",),
                ("Die von Ihnen verbundenen sozialen Netzwerke erhalten die Inhalte, die Sie dort veröffentlichen, "
                 "und handeln als eigenständige Verantwortliche nach ihren eigenen Bedingungen. Wenn Sie die "
                 "Wettbewerbsanalyse nutzen, senden wir Suchbegriffe (etwa Markennamen) an die öffentliche "
                 "Werbebibliothek von Meta; die Ergebnisse sind öffentliche Werbedaten. Daten geben wir an Behörden "
                 "nur weiter, wenn das Gesetz es verlangt."),
            ]),
            ("transfers", "Übermittlungen außerhalb der EU", [
                ("Datenbank und Dateien Ihres Kontos werden von {hosting} gehostet. Mehrere Anbieter in der obigen "
                 "Liste haben ihren Sitz in den USA oder verarbeiten Daten außerhalb des Europäischen "
                 "Wirtschaftsraums. Diese Übermittlungen stützen sich auf den EU-US-Datenschutzrahmen, sofern der "
                 "Empfänger zertifiziert ist, andernfalls auf die Standardvertragsklauseln der Europäischen "
                 "Kommission (Art. 46 Abs. 2 lit. c DSGVO). Eine Kopie der Garantien können Sie unter {email} "
                 "anfordern."),
            ]),
            ("retention", "Wie lange wir Daten speichern", [
                ("ul", [
                    "Kontodaten: bis zur Löschung des Kontos.",
                    "Markeninhalte, Materialien und Mediendateien: {media_retention}.",
                    ("Tokens der Social-Media-Verbindungen: bis Sie die Verbindung trennen oder Ihr AdPilot-Konto "
                     "löschen."),
                    ("Anmeldesitzung: Das Sitzungscookie läuft nach der in der Cookie-Liste unten genannten Dauer "
                     "ab."),
                    "Zustimmung zu den Bedingungen und dieser Erklärung: als Nachweis im Konto gespeichert.",
                    ("Abrechnungsunterlagen: für die nach zyprischem Steuer- und Handelsrecht vorgeschriebenen "
                     "Fristen ({to_confirm})."),
                    ("Widerrufserklärungen, Beschwerden und Meldungen rechtswidriger Inhalte: so lange, wie es zum "
                     "Nachweis ihrer Bearbeitung erforderlich ist, höchstens bis zur Verjährung von Ansprüchen "
                     "({to_confirm})."),
                    "Serverprotokolle: vom Hosting-Anbieter für kurze Zeit gespeichert ({to_confirm}).",
                    ("Einmalcodes und -links (Registrierung, Zurücksetzen des Passworts, Bestätigung des Widerrufs) "
                     "laufen nach kurzer Zeit ab und werden dann entfernt."),
                    ("Nach der Löschung eines Kontos bewahren wir nur einen Prüfeintrag mit einem nicht umkehrbaren "
                     "Hash der Kontokennung und dem Datum auf — ohne personenbezogene Daten."),
                ]),
            ]),
            ("rights", "Ihre Rechte", [
                ("Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung und "
                 "Datenübertragbarkeit sowie das Recht, einer auf berechtigten Interessen beruhenden Verarbeitung zu "
                 "widersprechen (Art. 15–21 DSGVO). Beruht eine Verarbeitung auf Ihrer Einwilligung, können Sie "
                 "diese jederzeit mit Wirkung für die Zukunft widerrufen. Schreiben Sie uns an {email}; wir "
                 "antworten innerhalb eines Monats."),
                ("Sie können sich außerdem bei einer Aufsichtsbehörde beschweren, insbesondere in Ihrem "
                 "Wohnsitzland oder in Zypern: beim Beauftragten für den Schutz personenbezogener Daten, "
                 "{authority}."),
            ]),
            ("deletion", "Löschung von Daten", [
                ("ul", [
                    "In AdPilot entfernt das Trennen eines Social-Media-Kontos dieses sofort, samt seinem Token.",
                    ("Über Facebook: Entfernen Sie AdPilot unter Einstellungen → Apps und Websites. Facebook "
                     "informiert uns, und wir löschen automatisch die mit Ihrem Facebook-Konto verknüpften "
                     "Verbindungsdaten (Callback zur Datenlöschung /meta/data-deletion); Sie erhalten einen "
                     "Bestätigungscode und können den Status unter /meta/data-deletion/status abrufen."),
                    ("Der Inhaber kann das gesamte Konto in den Einstellungen des Studios nach Bestätigung mit dem "
                     "Passwort löschen. Ein aktives Abonnement wird zuerst beendet, danach werden die Daten, "
                     "Mediendateien, Verbindungen und Nutzer des Kontos gelöscht."),
                    "Per E-Mail: Schreiben Sie uns an {email}, und wir löschen Ihr Konto mit allen Inhalten.",
                ]),
            ]),
            ("roles", "Markeninhalte: Verantwortlicher und Auftragsverarbeiter", [
                ("Für personenbezogene Daten in den Materialien und Inhalten, die Sie für Ihre Marken hochladen oder "
                 "erstellen (zum Beispiel Fotos von Personen oder Kundennamen in Texten), sind Sie der "
                 "Verantwortliche, und wir verarbeiten sie in Ihrem Auftrag als Auftragsverarbeiter. Auf Anfrage an "
                 "{email} stellen wir Ihnen einen Auftragsverarbeitungsvertrag nach Art. 28 DSGVO zur Verfügung."),
            ]),
            ("cookies", "Cookies und lokaler Speicher", [
                ("Wir verwenden nur Cookies und Browserspeicher, die für den Dienst unbedingt erforderlich sind oder "
                 "Ihre eigenen Einstellungen speichern — keine Analyse, keine Werbung, kein Tracking. Einzelheiten "
                 "auf der Seite {cookies}:"),
                ("storage",),
            ]),
            ("security", "Sicherheit", [
                ("Verschlüsselung bei der Übertragung; Geheimnisse wie Tokens und API-Schlüssel im Ruhezustand "
                 "verschlüsselt; strikte Trennung der Daten jedes Kontos; rollenbasierter Zugriff; und signierte, "
                 "ablaufende Links für Mediendateien, die soziale Netzwerke abrufen."),
            ]),
            ("children", "Kinder", [
                ("AdPilot ist nicht für Personen unter 18 Jahren bestimmt; um ein Konto zu eröffnen, müssen Sie "
                 "mindestens 18 Jahre alt sein."),
            ]),
            ("changes", "Änderungen dieser Erklärung", [
                ("Änderungen veröffentlichen wir auf dieser Seite. Über wesentliche Änderungen informieren wir "
                 "Kontoinhaber vor deren Inkrafttreten per E-Mail."),
            ]),
        ],
    },
    "cookies": {
        "intro": [
            ("Wir verwenden in Ihrem Browser nur Speicher, der unbedingt erforderlich ist, um den von Ihnen "
             "angeforderten Dienst zu erbringen oder Ihre eigenen Einstellungen zu speichern. Es gibt keine "
             "Analyse-, Werbe- oder Tracking-Cookies und keine Skripte Dritter auf unseren Seiten; deshalb fragen "
             "wir keine Cookie-Einwilligung ab (Artikel 5 Absatz 3 der Richtlinie 2002/58/EG)."),
        ],
        "sections": [
            ("list", "Was wir speichern", [("storage",)]),
            ("stripe", "Zahlungen", [
                ("Wenn Sie bezahlen, nutzen Sie die Bezahlseite und das Kundenportal von Stripe auf der Website von "
                 "Stripe. Stripe setzt dort eigene Cookies für die Zahlungsabwicklung und Betrugsprävention, gemäß "
                 "seiner eigenen Cookie-Richtlinie."),
            ]),
            ("control", "So löschen Sie sie", [
                ("Beim Abmelden wird das Sitzungscookie gelöscht. Sie können in den Einstellungen Ihres Browsers "
                 "jederzeit alle Cookies und gespeicherten Daten dieser Website löschen; danach müssen Sie sich neu "
                 "anmelden, und die Einstellungen der Oberfläche werden zurückgesetzt."),
                "Mehr dazu, wie wir mit personenbezogenen Daten umgehen: {privacy}.",
            ]),
        ],
        "numbered": False,
    },
    "accessibility": {
        "meta": "Erstellt am {a11y_date}",
        "sections": [
            ("commitment", "Unser Ziel", [
                ("Wir möchten, dass alle AdPilot nutzen können — die öffentlichen Seiten, die Registrierung, das "
                 "Studio, die Abrechnung sowie die Formulare für Widerruf und Meldungen. Wir streben die Konformität "
                 "mit den Richtlinien für barrierefreie Webinhalte (WCAG) 2.1, Stufe AA, an, auf die die europäische "
                 "Norm EN 301 549 verweist."),
            ]),
            ("measures", "Was wir tun", [
                ("ul", [
                    "Semantisches HTML mit Überschriften, Landmarks, beschrifteten Formularfeldern und einem "
                    "Link „Zum Inhalt springen“.",
                    ("Interaktive Elemente sind so gestaltet, dass sie per Tastatur erreichbar sind und einen "
                     "sichtbaren Fokusindikator haben."),
                    ("Texte und Bedienelemente sind mit ausreichendem Kontrast gestaltet; Animationen berücksichtigen "
                     "die Einstellung „Bewegung reduzieren“."),
                    "Die Seiten passen sich kleinen Bildschirmen bis zur Breite eines Smartphones und der Textvergrößerung an.",
                    "Die Sprache jeder Seite ist ausgezeichnet, und die Seiten sind in fünf Sprachen verfügbar.",
                    "Formulare funktionieren nach Möglichkeit ohne JavaScript und melden Fehler als Text.",
                ]),
            ]),
            ("limits", "Bekannte Einschränkungen", [
                ("ul", [
                    ("Eine unabhängige Prüfung der Barrierefreiheit hat noch nicht stattgefunden; diese Erklärung "
                     "beruht auf einer Selbstbewertung."),
                    ("Teile des Studio-Editors (die visuelle Anordnung der Motive) sind möglicherweise nicht "
                     "vollständig per Tastatur oder mit einem Screenreader bedienbar."),
                    ("KI-generierte Bilder und Videos erhalten nicht automatisch Alternativtexte oder Untertitel; "
                     "bitte ergänzen Sie diese vor der Veröffentlichung."),
                    ("Bezahlseiten und Anmeldeseiten sozialer Netzwerke werden von Dritten bereitgestellt und liegen "
                     "außerhalb unseres Einflussbereichs."),
                ]),
            ]),
            ("feedback", "Rückmeldung und Kontakt", [
                ("Wenn etwas schwer zu bedienen ist oder Sie Inhalte in einem anderen Format benötigen, schreiben Sie "
                 "uns an {email}. Wir antworten Ihnen und suchen eine Lösung, auch indem wir die Informationen in "
                 "einem barrierefreien Format bereitstellen."),
            ]),
        ],
        "numbered": False,
    },
}
