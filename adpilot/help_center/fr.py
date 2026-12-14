"""Centre d'aide, français (vouvoiement). Balisage : ``{fact}``, ``[[clé.studio]]``,
``[texte](/chemin)`` (voir :mod:`adpilot.kb`). Mêmes clés que ``en.py``."""

C = {
    "ui": {
        "title": "Centre d'aide",
        "description": ("Aide AdPilot : guides pas à pas pour créer, modifier et publier des campagnes, gérer équipes et "
                        "clients, la facturation et la TVA, votre compte et vos données."),
        "kick": "Centre d'aide",
        "lead": ("Des guides courts, pas à pas, pour le studio. Les noms des boutons et des menus sont écrits exactement "
                 "comme ils apparaissent dans le studio dans votre langue."),
        "toc": "Sur cette page",
        "nav_label": "Rubriques de l'aide",
        "nav_home": "Accueil", "nav_docs": "Documentation", "nav_pricing": "Tarifs", "nav_studio": "Ouvrir le studio",
        "lang_label": "Langue",
        "steps": "Étapes",
        "skip": "Aller au contenu",
        "networks_h": "Réseaux sur lesquels vous pouvez publier",
        "partner_note": "après l'approbation d'AdPilot par le réseau",
        "perms_h": "Autorisations que vous pouvez accorder",
        "statuses_h": "Statuts des publications",
        "storage_h": "Ce qu'AdPilot enregistre dans votre navigateur",
        "addons_h": "Packs de crédits et options",
        "addons_note": ("Les prix TTC pour votre pays figurent sur la [page des tarifs](/#pricing). Une marque ou un "
                        "siège supplémentaire nécessite une offre payante."),
        "more_docs": "Détails techniques : [documentation](/docs).",
        "top": "Retour en haut",
    },
    "groups": {
        "start": "Premiers pas",
        "create": "Créer des annonces",
        "publish": "Publication",
        "team": "Équipe et clients",
        "billing": "Offres et facturation",
        "account": "Compte, confidentialité et sécurité",
    },
    "articles": {
        "account": {
            "title": "Créer un compte et se connecter",
            "intro": ("Chaque nouveau compte reçoit son propre espace de travail privé sur l'offre Free, dont vous êtes "
                      "le propriétaire. Vos collègues rejoignent votre espace sur invitation."),
            "steps": [
                "Ouvrez le [studio](/app) et choisissez [[auth.createOne]].",
                ("Saisissez votre nom, votre adresse e-mail et un mot de passe d'au moins 8 caractères, cochez la case "
                 "d'acceptation des conditions et de la politique de confidentialité, puis appuyez sur "
                 "[[auth.signupBtn]]."),
                ("Sur l'offre Free, il peut vous être demandé de confirmer votre adresse e-mail avec un code à "
                 "{code_digits} chiffres avant votre première campagne. Le code est valable {code_min} minutes."),
                ("Les fois suivantes, connectez-vous avec [[auth.loginBtn]]. Si vous avez oublié votre mot de passe, "
                 "choisissez [[ops.forgot]] : nous vous envoyons par e-mail un lien valable {reset_min} minutes."),
                ("Si la connexion en deux étapes est activée, saisissez le code de votre application "
                 "d'authentification dans [[ops.mfaCode]]."),
            ],
            "notes": [
                ("Invité par un collègue ? Ouvrez le lien de l'e-mail d'invitation (valable {invite_days} jours), "
                 "choisissez votre nom et votre mot de passe, puis appuyez sur [[ops.join]]. Une adresse e-mail qui a "
                 "déjà un compte AdPilot ne peut pas être invitée dans un autre espace de travail."),
            ],
        },
        "first": {
            "title": "Votre première campagne en deux clics",
            "intro": ("Collez l'adresse de votre site et appuyez sur un seul bouton. AdPilot lit le site, enregistre "
                      "votre marque, puis rédige et conçoit les annonces."),
            "steps": [
                "Ouvrez [[nav.studio]] dans le menu.",
                "Collez votre adresse dans [[qc.urlLabel]] et appuyez sur [[qc.go]].",
                ("Un panneau de progression affiche chaque étape : [[run.stage.read]], [[run.stage.save]], "
                 "[[run.stage.plan]] et [[run.stage.write]]. [[run.stop]] annule les requêtes qui ne sont pas "
                 "terminées."),
                ("AdPilot choisit l'objectif d'après votre site, jusqu'à deux de vos réseaux connectés (Meta si aucun "
                 "n'est connecté), la première langue de votre site et jusqu'à trois variantes par réseau, sans jamais "
                 "produire plus d'images IA que vos crédits n'en couvrent."),
                ("Chaque annonce apparaît dès qu'elle est prête. Si l'une d'elles échoue, appuyez sur [[slot.retry]]. "
                 "[[card.regen]] remplace une annonce par une nouvelle et utilise au plus un crédit."),
            ],
            "notes": [
                ("Lorsque vous n'avez plus de crédits, AdPilot rédige toujours les textes et crée, à la place des "
                 "images IA, des visuels gratuits à vos couleurs. Les textes ne coûtent jamais de crédits."),
                ("Si l'adresse appartient déjà à l'une de vos marques, cette marque est réutilisée. Vous pouvez "
                 "toujours définir vous-même l'objectif, les réseaux, de 1 à {max_variants} variantes et la langue "
                 "avant de générer."),
            ],
        },
        "publishall": {
            "title": "Tout publier et annuler",
            "intro": ("Un seul clic programme chaque variante sur les comptes de son propre réseau, à des heures bien "
                      "espacées."),
            "steps": [
                "Lorsque les annonces sont prêtes, appuyez sur [[res.publishAll]] au-dessus des résultats.",
                ("Chaque variante va uniquement vers les comptes connectés de son propre réseau : une variante Meta "
                 "vers votre Page Facebook et votre compte Instagram, une variante LinkedIn uniquement vers LinkedIn."),
                ("La première publication a lieu au moins {lead} minutes plus tard, puis au plus une publication toutes "
                 "les {spacing} heures par compte, uniquement entre {win_start} et {win_end} dans le fuseau horaire de "
                 "votre marque (ou de votre navigateur), avec {stagger} minutes d'écart entre les réseaux."),
                ("Un message vous indique combien de publications ont été programmées et quand part la première, avec "
                 "[[pub.undo]] et [[pub.viewCalendar]]."),
                ("[[pub.undo]] annule tout ce qui n'est pas encore en ligne et vous rend les publications. Celles qui "
                 "sont déjà en ligne ou en cours d'envoi sont conservées, et le message le précise."),
            ],
            "notes": [
                ("Des variantes sont ignorées lorsqu'aucun compte n'est connecté pour leur réseau, lorsque le réseau "
                 "doit encore approuver AdPilot ou lorsque la limite de publications de votre offre est atteinte ; le "
                 "message en indique la raison. Vous avez besoin de l'autorisation [[perm.campaigns.manage]]."),
            ],
        },
        "brandkit": {
            "title": "Kit de marque",
            "intro": ("Tout ce qu'AdPilot utilise pour parler et ressembler à votre marque. Les modifications "
                      "s'appliquent à la campagne suivante."),
            "steps": [
                "Ouvrez [[nav.brandkit]] dans le menu.",
                "[[kit.identity]] : nom, site web, slogan, description et public.",
                ("[[kit.voice]] : ton, [[kit.valueProps]], [[kit.products]], [[kit.banned]] et [[kit.notes]]."),
                ("[[kit.look]] : les couleurs principale, d'accent, de fond et du texte, les polices des titres et du "
                 "texte, et votre logo ([[kit.uploadLogo]])."),
                "Appuyez sur [[kit.save]].",
            ],
            "notes": [
                ("Le rédacteur évite les mots de la rubrique [[kit.banned]], et l'éditeur vous avertit lorsqu'un texte "
                 "en utilise un."),
            ],
        },
        "editor": {
            "title": "Modifier une annonce : calques, formats, texte et fond",
            "intro": ("Chaque annonce existe en quatre formats : Fil 4:5, Carré 1:1, Story 9:16 et Paysage 1,91:1. "
                      "Chaque format est enregistré séparément, avec son propre historique de versions."),
            "steps": [
                "Appuyez sur [[card.edit]] sur une annonce.",
                ("[[ed.design]] : déplacez et modifiez les calques de texte, de bouton, de logo, de forme et d'image. "
                 "[[ed.safe]] montre où chaque réseau peut masquer l'image, et [[ed.applyAll]] copie la mise en page "
                 "sur tous les autres formats."),
                ("[[ed.copy]] : titre, texte principal, description, bouton et hashtags, avec les compteurs de "
                 "caractères de chaque réseau. [[ed.saveCopy]] vérifie à nouveau le texte au regard des règles de "
                 "votre marque."),
                ("[[ed.background]] : [[ed.bgUpload]], [[ed.bgOriginal]], une couleur de la marque ou "
                 "[[ed.bgGenerate]] pour un nouveau fond IA sans texte ({img_std} crédit, ou le quota de votre propre "
                 "clé)."),
                ("[[ed.history]] liste les versions enregistrées pour que vous puissiez revenir en arrière. Appuyez "
                 "sur [[ed.save]], puis sur [[ed.export]] pour télécharger l'image."),
            ],
            "notes": [
                ("Sur l'annonce elle-même : [[xpl.action]] modifie tous les formats à la fois, [[ext.copyCaption]] "
                 "copie le texte et [[ip.scoreTitle]] note l'annonce de 0 à 100 avec des [[ip.fixes]]. Une annonce "
                 "plus ancienne dont le texte fait partie de l'image peut être convertie en calques avec "
                 "[[ed.rebuild]]."),
            ],
        },
        "product": {
            "title": "Studio photo produit",
            "intro": ("Une seule photo produit devient des packshots et des scènes lifestyle pour vos "
                      "publicités, avec le vrai produit conservé."),
            "steps": [
                "Ouvrez [[px.nav]] et, si vous le souhaitez, choisissez la marque.",
                "[[px.photo]] : appuyez sur [[px.pick]] et importez une photo nette du produit.",
                ("[[px.scenes]] : choisissez jusqu'à {px_scenes} scènes prédéfinies, ou décrivez une scène "
                 "dans [[px.custom]]."),
                ("[[px.mode]] : [[px.modeComposite]] garde les vrais pixels du produit sur une scène "
                 "générée ; [[px.modeEdit]] laisse un modèle d'image peindre la scène autour du produit, "
                 "et un résultat qui modifie le produit est remplacé par une scène générée."),
                ("Appuyez sur [[px.make]]. Les images apparaissent sous [[px.results]] et dans vos médias "
                 "; [[px.download]] en enregistre une."),
            ],
            "notes": [
                ("Chaque image IA produite par une exécution est facturée comme une image IA à la qualité "
                 "choisie ; une scène qui échoue ne coûte rien. En [[px.modeEdit]], une retouche rejetée "
                 "parce qu'elle a modifié le produit est facturée comme une image plus la scène générée "
                 "qui la remplace (deux images pour cette scène). Ce qu'une exécution n'utilise pas vous "
                 "est rendu. Avec votre propre clé "
                 "OpenAI ou Gemini sur une offre payante, l'exécution utilise uniquement votre clé et "
                 "votre allocation de clés personnelles."),
                ("Les images avec une scène générée portent dans le fichier le marqueur IA lisible par "
                 "machine (le type de source numérique IPTC compositeSynthetic)."),
            ],
        },
        "remix": {
            "title": "Remix de publicités",
            "intro": ("Une nouvelle publicité à partir d’une existante : restylez l’une de vos images, clonez le format "
                      "d’une vidéo de référence avec votre propre produit, ou donnez un nouveau look à votre propre "
                      "clip. Les remix fonctionnent toujours avec les crédits AdPilot, jamais avec vos propres clés."),
            "steps": [
                "Ouvrez [[rx.nav]] et choisissez [[rx.tab.static]], [[rx.tab.clone]] ou [[rx.tab.restyle]].",
                ("[[rx.tab.static]] : importez l’une de vos images, décrivez ce qui doit changer et ajoutez, si vous le "
                 "souhaitez, jusqu’à {remix_refs} images du produit que le moteur doit respecter fidèlement. "
                 "{remix_credits} crédits par image."),
                ("[[rx.tab.clone]] : importez une vidéo de référence (MP4, {video_upload_mb} Mo max), décrivez la "
                 "nouvelle publicité ou écrivez son script, choisissez la durée (jusqu’à {clone_max_s} secondes) et "
                 "cochez la confirmation des droits. {clone_credits} crédits par bloc de {block_s} secondes commencé, "
                 "{clone_hd_credits} en HD."),
                ("[[rx.tab.restyle]] : importez votre propre clip (jusqu’à {restyle_max_s} secondes sont utilisées), "
                 "décrivez le nouveau rendu et cochez la confirmation des droits. {restyle_credits} crédits, "
                 "{restyle_hd_credits} en HD ; le son d’origine est conservé sauf si vous désactivez [[rx.keepAudio]]."),
                ("Appuyez sur le bouton. La description et le script passent d’abord par le bouclier de conformité "
                 "avec les règles de la marque : un texte bloqué est refusé avant qu’un seul crédit ne bouge, avec la "
                 "liste des raisons. Le résultat apparaît sous [[rx.recent]] et dans votre galerie ou vos vidéos ; un "
                 "remix échoué est remboursé."),
            ],
            "notes": [
                ("Ne clonez que des publicités dont vous êtes propriétaire ou pour lesquelles vous détenez une licence ; "
                 "la confirmation est enregistrée avec le remix. Un clone est une nouvelle séquence IA et porte le "
                 "marqueur IA lisible par machine dans le fichier (trainedAlgorithmicMedia) ; un clip restylé ou une "
                 "image remixée est marqué comme une modification de votre propre média (compositeSynthetic). Lorsque "
                 "vous publiez un clone, indiquez qu’il est généré par IA."),
                "Le remix d’image est inclus à partir de l’offre Creator, le clonage et le restylage à partir de l’offre Business.",
            ],
        },
        "cartoon": {
            "title": "Style dessin animé et mascottes",
            "intro": ("N’importe laquelle de vos images redessinée en dessin animé — {cartoon_styles} styles, votre "
                      "produit et votre texte conservés — et une mascotte originale que votre marque garde et peut "
                      "placer dans chaque image. Les deux fonctionnent avec des crédits AdPilot, jamais avec vos "
                      "propres clés."),
            "steps": [
                "Ouvrez [[ct.nav]] et choisissez [[ct.tab.still]] ou [[ct.tab.mascots]].",
                ("[[ct.tab.still]] : envoyez une de vos images, choisissez un style, ajoutez éventuellement une "
                 "courte note et un format, et choisissez une mascotte sous [[ct.mascot]] si la marque en a une. "
                 "{cartoon_credits} crédits par image ; le résultat apparaît sous [[ct.recent]] et dans votre "
                 "galerie."),
                ("[[ct.tab.mascots]] : donnez un nom à la mascotte, décrivez-la (ou envoyez un dessin que vous avez "
                 "déjà) et appuyez sur le bouton. Le moteur dessine une image de base et {mascot_poses} poses "
                 "supplémentaires du même personnage — {mascot_credits} crédits une seule fois par mascotte. "
                 "Cliquez sur une image de la planche pour en faire celle que chaque visuel copie "
                 "([[ct.m.useRef]])."),
                ("Votre note et la description de la mascotte passent d’abord par le bouclier de conformité avec "
                 "les règles de la marque : un texte bloqué est refusé avant tout mouvement de crédit, avec les "
                 "raisons. Un visuel ou une mascotte en échec est remboursé."),
            ],
            "notes": [
                ("L’offre Free comprend {cartoon_trial} visuels dessin animé à essayer ; comme ses autres images, "
                 "ils portent un filigrane. Les mascottes sont incluses à partir de l’offre Creator, avec un nombre "
                 "par marque fixé par l’offre."),
                ("Deux moteurs maison dessinent les visuels, l’un prenant le relais de l’autre ; une planche de "
                 "mascotte est une création synthétique nouvelle et porte le marqueur IA lisible par machine dans "
                 "chaque fichier (trainedAlgorithmicMedia), un visuel dessin animé est marqué comme une "
                 "modification de votre propre image (compositeSynthetic)."),
            ],
        },
        "video": {
            "title": "Spots vidéo",
            "intro": ("Des vidéos de {min_s} à {max_s} secondes avec voix off, musique, sous-titres et carton final, "
                      "montées sur une timeline. La vidéo est incluse dans les offres payantes, pas dans Free."),
            "steps": [
                "Ouvrez [[vx.nav]] et appuyez sur [[vx.new]].",
                ("Choisissez la marque, la plateforme, la durée, le format et la qualité et, si vous le souhaitez, la "
                 "voix off, la musique et un court brief, puis appuyez sur [[vx.direct]] pour relire d'abord le "
                 "storyboard, ou sur [[vx.create]] pour rendre tout de suite."),
                ("Dans [[vx.sb.title]], rien n'est encore rendu ni facturé : modifiez le texte à l'écran, la voix "
                 "off et les consignes de plan de chaque scène, réordonnez ou supprimez des scènes, puis appuyez "
                 "sur [[vx.render]]. Le pied de page indique le coût du premier rendu."),
                ("Crédits par tranche de {block_s} secondes commencée : motion design {w_motion} (images et textes de "
                 "la marque, sans séquences IA), brouillon {w_draft}, standard {w_standard}, premium {w_premium}, "
                 "4K {w_4k}."),
                ("Dans la [[vx.timeline]] de l'éditeur, faites glisser les scènes pour les réordonner et modifiez le "
                 "texte, la phrase de voix off, la consigne de plan et la durée de chaque scène ; ajoutez des "
                 "[[vx.captions]] et réglez le [[vx.endCard]]."),
                ("[[vx.capStyle]] sous [[vx.captions]] choisit leur dessin : [[vx.cs.box]] (des phrases entières sur un "
                 "cartouche sombre), [[vx.cs.highlight]] (le mot prononcé s'allume dans la couleur d'accent), "
                 "[[vx.cs.oneword]] (un grand mot à la fois), [[vx.cs.slam]] (deux mots immenses en capitales, centrés) "
                 "et [[vx.cs.topline]] (une ligne discrète près du haut, avec le mot clé dans la couleur d'accent). Avec "
                 "une voix off AdPilot, les mots suivent la parole ; sinon leur calage est estimé d'après le texte."),
                ("[[vx.saveRender]] refait uniquement les plans modifiés et ne facture que ceux-là. Les modifications "
                 "de texte ou d'ordre sont gratuites."),
                ("[[vx.animate]] sur une publicité transforme son image en un clip de {animate_card_s} "
                 "secondes, sans carton final ni son, facturé comme une tranche vidéo de {block_s} "
                 "secondes, en qualité standard ({w_standard} crédits) lorsqu'elle est disponible. Le clip "
                 "s'ouvre dans [[vx.nav]]."),
                ("[[vx.pr]] : une personne de votre photo dit votre texte (jusqu'à {pr_chars} caractères) "
                 "avec une voix AdPilot. Les spots avec présentateur utilisent toujours des crédits "
                 "AdPilot, jamais vos propres clés : qualité standard, {w_standard} crédits par tranche de "
                 "{block_s} secondes de parole commencée."),
                ("[[vx.cast.tab]] : au lieu d'une photo, décrivez un présentateur et AdPilot caste une personne "
                 "synthétique pour la marque (quatre portraits, {cast_credits} crédits une seule fois) ; la "
                 "marque conserve autant de présentateurs que son offre le permet et les filme encore et "
                 "encore. Le niveau premium ({w_premium} crédits par tranche de {block_s} secondes de parole "
                 "commencée) est inclus à partir de l'offre Business."),
            ],
            "notes": [
                ("Avant la passe finale, chaque sous-titre est vérifié : il reste dans la zone sûre de la plateforme (où "
                 "se trouvent les boutons et la description de l'application sur un reel), garde une taille et un "
                 "contraste lisibles, ne couvre jamais le logo, le titre ou le filigrane et ne déborde jamais sur la carte "
                 "de fin. Un sous-titre qui échouerait est déplacé vers l'endroit libre suivant ou agrandi, jamais "
                 "supprimé ; l'aperçu indique combien ont été déplacés."),
                ("Un plan qu'aucun moteur vidéo n'a pu produire est remplacé par une couleur de la marque et n'est pas "
                 "facturé ; si le rendu complet échoue, les crédits vous sont rendus."),
                ("Chaque vidéo générée porte dans le fichier MP4 le marqueur IA lisible par machine. Un "
                 "spot avec présentateur montre une personne réaliste prononçant des paroles qu'elle n'a "
                 "jamais dites ; c'est donc un hypertrucage : lorsque vous le publiez, vous devez signaler "
                 "qu'il est généré par IA (article 50, paragraphe 4, du règlement européen sur l'IA), par "
                 "exemple avec [[kit.aiLabel]] dans [[nav.brandkit]]. Le formulaire du présentateur "
                 "indique si la mention est activée pour la marque."),
            ],
        },
        "intel": {
            "title": "Score, mémoire de marque, radar, marchés et conformité",
            "intro": "Des outils qui vérifient vos annonces et apprennent ce qui fonctionne pour chaque marque.",
            "steps": [
                ("[[ip.scoreTitle]] : une note de 0 à 100 avec le détail et des [[ip.fixes]]. Approuver ou rejeter une "
                 "annonce alimente la mémoire de la marque."),
                ("[[ip.nav.memory]] : voix, ton, allégations approuvées, mentions obligatoires, mots interdits, "
                 "concurrents, produits et marchés. Chaque génération pour la marque la lit ; [[ip.m.versions]] permet "
                 "de restaurer une version antérieure et [[ip.m.preview]] montre ce que lit le rédacteur."),
                ("[[ip.nav.radar]] : [[ip.r.scan]] lit la Meta Ad Library (lorsque la plateforme l'a connectée) et les "
                 "sites de vos concurrents, regroupe leurs messages et montre les angles libres. [[ip.r.beat]] "
                 "enregistre un contre-brief à partir duquel vous pouvez générer."),
                ("[[ip.nav.markets]] : des campagnes localisées pour {markets} marchés européens en {languages} "
                 "langues, avec les jours fériés locaux. Les prix restent dans leur devise ; rien n'est converti."),
                ("[[ip.nav.compliance]] : vérifie les allégations par marché et affiche les étiquettes de contenu IA de "
                 "chaque réseau. [[intel.view]] lit sur votre site les vrais produits, prix, offres et avis "
                 "([[intel.read]])."),
            ],
            "notes": [],
        },
        "plan": {
            "title": "Planifier une campagne : objectif, budget, période et marchés",
            "intro": ("[[cp.nav]] transforme un objectif en plan daté de créations. Vous donnez un objectif, un budget, une "
                      "période, les réseaux et les marchés ; AdPilot répartit les créneaux en trois phases (lancement, "
                      "construction, poussée), place une création deux jours avant chaque fête locale et partage le budget "
                      "entre les créneaux."),
            "steps": [
                ("Ouvrez [[cp.nav]], appuyez sur [[cp.new]], choisissez la marque et renseignez [[cp.objective]], "
                 "[[cp.budget]], la période, [[cp.cadence]], les réseaux et jusqu'à huit marchés. Appuyez sur [[cp.make]]."),
                ("Relisez les créneaux : chacun a un jour, un réseau, un format, un thème et une accroche. Modifiez-les "
                 "directement dans la liste ; déplacer une date garde le plan trié. [[cp.skip]] écarte un créneau sans le supprimer."),
                ("Quand le jour d'un créneau approche, appuyez sur [[cp.generate]] : le créneau devient un brief et les "
                 "créations sont générées pour ce réseau et ce marché, dans la langue de la marque. [[cp.openCreate]] les "
                 "affiche dans Créer pour les modifier, les programmer ou les publier."),
                ("Chaque créneau planifié apparaît aussi dans [[pub.calendar]] sous forme de puce en pointillés. Glissez-la "
                 "vers un autre jour pour la déplacer ; cliquez dessus pour ouvrir le plan à ce créneau."),
            ],
            "notes": [
                ("La planification utilise une seule génération de texte ; les créations sont facturées quand vous les générez, "
                 "créneau par créneau, si bien qu'un plan ne consomme jamais votre quota à l'avance. Les budgets sont affichés "
                 "dans la devise de la marque et répartissent vos dépenses média ; AdPilot ne les dépense pas."),
            ],
        },
        "connect": {
            "title": "Connecter vos comptes sociaux",
            "intro": ("Vous vous connectez sur le site de chaque réseau ; AdPilot ne voit jamais votre mot de passe et "
                      "conserve les jetons d'accès chiffrés. Vous n'avez à créer aucune application de développeur : "
                      "la plateforme la fournit."),
            "steps": [
                ("Facebook et Instagram : ouvrez [[nav.settings]], puis [[pub.connections]], et appuyez sur "
                 "[[pub.connect]]. Votre Page et le compte Instagram professionnel qui lui est lié se connectent "
                 "ensemble."),
                ("Attribuez chaque compte aux marques qui l'utilisent (un compte sans marque sert toutes les marques), "
                 "choisissez [[pub.makeDefault]] et utilisez [[pub.checkConn]] pour tester la connexion."),
                ("Autres réseaux : ouvrez [[net.title]] dans [[nav.settings]], appuyez sur [[net.connect]] à côté du "
                 "réseau, connectez-vous sur celui-ci, puis choisissez la page, le tableau, la chaîne ou "
                 "l'établissement où publier."),
                "[[pub.disconnect]] ou [[net.disconnect]] supprime une connexion.",
            ],
            "notes": [
                ("{gated_networks} doivent d'abord approuver AdPilot. D'ici là, le panneau indique qu'une approbation "
                 "est nécessaire à la place du bouton [[net.connect]], et les publications vers ces réseaux sont "
                 "refusées avant de consommer une publication. [[net.unavailable]] signifie que la plateforme n'a pas "
                 "encore activé le réseau. Seul le propriétaire du compte peut connecter des réseaux."),
            ],
        },
        "sheet": {
            "title": "Fenêtre de publication : destinations, légendes et horaires",
            "intro": "Pour maîtriser entièrement une annonce ou un ensemble : où elle va, avec quelle légende et quand.",
            "steps": [
                "Appuyez sur [[card.publish]] sur une annonce, ou sur [[res.publishMore]] au-dessus des résultats.",
                ("[[pub.destinations]] : cochez les comptes connectés. Un compte à reconnecter ou en attente "
                 "d'approbation du partenaire affiche la raison au lieu d'une case à cocher."),
                ("Ajustez le [[pub.caption]] pour chaque réseau (longueur et hashtags sont vérifiés) et choisissez le "
                 "[[pub.format]] : [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] ou [[pub.fmt.story]], "
                 "selon ce que permet le réseau."),
                ("Choisissez [[pub.now]] ou [[pub.schedule]] avec une date, une heure et un [[pub.timezone]]. "
                 "[[pub.allVariants]] envoie toutes les variantes de l'ensemble."),
                ("[[pub.check]] affiche un aperçu par réseau, les problèmes de médias et les horaires prévus. Appuyez "
                 "ensuite sur [[pub.publish]]."),
            ],
            "notes": [
                ("Chaque destination correspond à une publication et en consomme une. Les publications Facebook "
                 "prévues de {fb_min} minutes à {fb_max_days} jours à l'avance sont normalement confiées au "
                 "planificateur de Facebook ([[pub.status.scheduled_remote]]) ; le planificateur d'AdPilot envoie "
                 "les autres."),
            ],
        },
        "calendar": {
            "title": "Calendrier de contenu",
            "intro": "Tout ce qui est prévu et publié, par mois ou par semaine.",
            "steps": [
                ("Ouvrez [[pub.calendar]]. Basculez entre [[pub.month]] et [[pub.week]], et filtrez par statut ou par "
                 "[[pub.thisBrand]] / [[pub.allBrandsFilter]]."),
                ("Faites glisser une publication vers un autre jour pour la reprogrammer. Si le nouveau jour se situe "
                 "dans une autre période de facturation, sa publication est déplacée avec elle, ou le déplacement est "
                 "refusé lorsque cette période est complète."),
                ("Cliquez sur une publication pour voir son statut et ses tentatives, l'ouvrir avec [[pub.viewPost]] "
                 "ou utiliser [[pub.retry]], [[pub.reschedule]] et [[pub.delete]]."),
            ],
            "notes": [
                ("Un envoi qui échoue pour une raison temporaire est relancé automatiquement, jusqu'à {retries} "
                 "tentatives avec des pauses croissantes. Une publication programmée sur Facebook n'est supprimée "
                 "qu'une fois que Facebook l'a confirmé."),
            ],
        },
        "holds": {
            "title": "Comment les publications sont comptées",
            "intro": ("Une publication correspond à un post vers une destination. Votre offre comprend un nombre de "
                      "publications par période."),
            "steps": [
                ("Une publication est réservée lorsque vous programmez un post, dans la période de facturation au "
                 "cours de laquelle il est mis en ligne. Les posts prévus pour le mois prochain n'utilisent pas les "
                 "publications de ce mois-ci."),
                ("Annuler, révoquer ou supprimer un post avant sa mise en ligne rend sa publication, tout comme une "
                 "tentative échouée."),
                ("Les posts en attente de l'approbation d'un client conservent aussi leur publication jusqu'à leur "
                 "approbation ou leur annulation."),
                ("[[bill.nav]] indique combien de publications sont utilisées et combien sont déjà programmées pour "
                 "cette période et les suivantes."),
            ],
            "notes": [
                ("L'offre Free comprend {free_publishes} publications par mois. Les publications de l'offre se "
                 "renouvellent à chaque période ; un pack acheté de 100 publications est reporté."),
            ],
        },
        "ads": {
            "title": "Publicités payantes sur Meta",
            "intro": ("Des campagnes payantes peuvent être lancées aujourd'hui sur {paid_networks}. Chaque campagne est "
                      "créée en pause, et rien n'est dépensé tant que vous ne l'activez pas."),
            "steps": [
                ("Ouvrez [[nav.settings]], puis [[ag.adAccounts]] : connectez votre compte publicitaire Meta et "
                 "choisissez le compte publicitaire, la Page et le pixel."),
                ("Définissez les plafonds de dépenses dans la devise de votre compte publicitaire : par lancement et "
                 "par jour, pour toutes les campagnes par jour et par mois. Un lancement est refusé tant que les "
                 "plafonds ne sont pas définis."),
                ("Dans [[ag.ads]], appuyez sur [[ag.launch]], renseignez la marque, l'objectif, le budget quotidien, "
                 "les pays, la page de destination et le texte, puis vérifiez l'aperçu."),
                ("Confirmez en saisissant la phrase affichée et votre mot de passe ([[ag.confirmLaunch]]). "
                 "[[ag.activate]] vous redemande votre mot de passe et vérifie les plafonds."),
            ],
            "notes": [
                ("[[ag.mode]] : [[ag.modeOff]], [[ag.modeAsk]] ou [[ag.modeAuto]] sur {auto_plans} (le propriétaire "
                 "confirme avec son mot de passe). Lorsque le plafond mensuel est atteint, les campagnes actives sont "
                 "mises en pause. Meta facture les dépenses publicitaires sur votre propre compte publicitaire. Vous "
                 "avez besoin de l'autorisation [[perm.ads.spend]]."),
            ],
        },
        "team": {
            "title": "Membres de l'équipe et autorisations",
            "intro": ("Un espace de travail a un propriétaire et, sur les offres à plusieurs sièges, des membres et des "
                      "lecteurs. Le nombre de sièges par offre figure dans le tableau des offres de [[bill.nav]]."),
            "steps": [
                ("Inviter par e-mail : ouvrez [[nav.settings]], puis [[ops.invites]], saisissez [[ops.inviteEmail]] "
                 "et appuyez sur [[ops.sendInvite]]. Le lien est valable {invite_days} jours ; les invitations en "
                 "attente comptent comme des sièges et peuvent être retirées avec [[ops.revoke]]."),
                ("Ou ajoutez directement quelqu'un dans [[set.team]] avec [[team.invite]] et un premier mot de passe, "
                 "que la personne change après sa connexion."),
                ("Cochez les autorisations de chaque membre. [[role.owner]] : tout. [[role.member]] : travaille dans "
                 "le studio avec les autorisations cochées. [[role.viewer]] : peut consulter, pas modifier."),
            ],
            "notes": [
                ("Vous ne pouvez accorder que des autorisations que vous détenez vous-même, personne ne modifie les "
                 "siennes, et seul le propriétaire accorde [[perm.members.manage]]. Chaque modification est "
                 "consignée dans le journal d'audit de l'espace de travail."),
            ],
        },
        "clients": {
            "title": "Clients, approbations et liens de validation",
            "intro": ("Sur {agency_plans} : un espace par client (dans la limite de vos marques), avec validation par "
                      "le client avant toute publication."),
            "steps": [
                ("Ouvrez [[ag.clients]], appuyez sur [[ag.newClient]], rattachez les marques du client et, si vous le "
                 "souhaitez, cochez [[ag.needsApproval]]."),
                ("Les publications pour les marques de ce client sont alors créées en attente "
                 "([[pub.status.awaiting_approval]]) et ne sont jamais envoyées avant approbation."),
                ("Dans [[ag.approvals]], appuyez sur [[ag.reviewLink]] : le lien signé est valable de {link_min} heure "
                 "à {link_max} jours et peut être révoqué."),
                ("Le client ouvre le lien sans compte, épingle des commentaires sur un point de l'image ou un moment de "
                 "la vidéo, et choisit [[ag.approve]] ou [[ag.requestChanges]]. L'approbation libère les publications "
                 "selon leur programmation."),
            ],
            "notes": [
                ("La page de validation est disponible en cinq langues et affiche votre identité en marque blanche. "
                 "[[ag.usageCsv]] exporte les crédits, les publications et les dépenses publicitaires par client et "
                 "par mois. La gestion des clients nécessite l'autorisation [[perm.clients.manage]]."),
            ],
        },
        "whitelabel": {
            "title": "Marque blanche et domaines de validation",
            "intro": "Sur {agency_plans} : votre nom, vos couleurs et votre domaine sur la page de validation du client.",
            "steps": [
                ("Ouvrez [[nav.settings]], puis [[ag.whitelabel]] : définissez [[ag.wlName]], les couleurs, le logo, "
                 "[[ag.support]] et, si vous le souhaitez, [[ag.hidePowered]]."),
                ("[[ag.domain]] : saisissez un nom d'hôte et ajoutez les enregistrements DNS affichés dans le panneau. "
                 "Nombre de domaines : {domains}."),
                "Les liens de validation s'ouvrent sur votre domaine une fois celui-ci vérifié.",
            ],
            "notes": [],
        },
        "api": {
            "title": "Clés API et MCP",
            "intro": ("Sur {api_plans} : une API REST et un serveur MCP pour les assistants IA, avec des clés limitées "
                      "à ce que chaque intégration a le droit de faire."),
            "steps": [
                ("Ouvrez [[nav.settings]], puis [[ag.apiKeys]]. Donnez un nom à la clé, choisissez ses portées "
                 "({scopes}) et créez-la."),
                "Copiez la clé immédiatement : elle n'est affichée qu'une seule fois.",
                ("Envoyez-la uniquement dans l'en-tête Authorization: Bearer, jamais dans une URL. Chaque clé peut "
                 "effectuer {api_rate} requêtes par minute ; un espace de travail peut avoir jusqu'à {max_keys} clés."),
            ],
            "notes": [
                ("Une clé agit au nom de la personne qui l'a créée, jamais au-delà de ses autorisations et de ses accès "
                 "clients actuels, et cesse de fonctionner lorsque cette personne quitte l'espace de travail. La "
                 "création de clés nécessite l'autorisation [[perm.keys.manage]]. Points d'accès et outils : "
                 "[documentation](/docs#api)."),
            ],
        },
        "billing": {
            "title": "Offres, crédits et vue Facturation",
            "intro": ("Les crédits paient les images IA et la vidéo ; les textes sont gratuits. Une publication "
                      "correspond à un post vers une destination."),
            "steps": [
                ("Ouvrez [[bill.nav]] : [[bill.current]] avec son statut et sa prochaine échéance, et [[bill.usage]] "
                 "pour les crédits, les publications, les générations avec votre propre clé, les marques et les "
                 "sièges."),
                ("[[bill.plans]] avec une facturation [[bill.monthly]] ou [[bill.annual]] (jusqu'à {save_pct} % de "
                 "moins par an), et [[bill.addons]] pour les packs de crédits, les publications, les marques et les "
                 "sièges supplémentaires."),
                ("Le paiement passe par Stripe. Votre offre ou vos crédits changent une fois que Stripe a confirmé le "
                 "paiement, généralement en quelques secondes."),
                ("[[bill.invoices]] liste vos factures. [[bill.manage]] ouvre le portail client Stripe pour le moyen "
                 "de paiement, les factures, le numéro fiscal et les changements d'offre."),
            ],
            "notes": [
                ("Les crédits et publications de l'offre se renouvellent à chaque période, et ceux qui ne sont pas "
                 "utilisés expirent. Les offres annuelles sont payées une fois par an et le quota se renouvelle chaque "
                 "mois. Les crédits achetés sont reportés. Sur l'offre Free, les {free_credits} crédits sont accordés "
                 "une seule fois, et les {free_publishes} publications se renouvellent chaque mois."),
                ("Lorsque les crédits sont épuisés, les textes et les visuels de marque continuent de fonctionner ; "
                 "les images IA et la vidéo attendent la période suivante ou un pack de crédits. Changer d'offre "
                 "nécessite l'autorisation [[perm.billing.plan]], acheter des crédits [[perm.tokens.add]]."),
                ("[[nav.settings]] affiche l'utilisation de la période en cours : [[usage.credits]], "
                 "[[usage.own]], [[usage.saved]] (ce que ces générations auraient coûté en crédits) et "
                 "[[usage.publishes]]. Les clés personnelles sont acceptées uniquement pour OpenAI ou "
                 "Gemini (images), ElevenLabs (voix off) et fal.ai (vidéo)."),
            ],
            "trial": ("{trial_plans} commencent par un essai de {trial_days} jours, une seule fois par espace de "
                      "travail et uniquement s'il n'a jamais eu d'abonnement. Une carte est requise ; si aucune n'est "
                      "enregistrée à la fin de l'essai, celui-ci est annulé."),
        },
        "vat": {
            "title": "Prix et TVA",
            "intro": ("Les prix des offres sont fixés hors TVA ; la TVA de votre pays s'y ajoute. Les consommateurs "
                      "voient toujours le total TTC avant de payer."),
            "steps": [
                ("La [page des tarifs](/#pricing) affiche les prix TTC selon le pays que vous choisissez (le taux "
                 "chypriote, {cy_rate} %, lorsque votre pays ne peut pas être détecté)."),
                ("Vous achetez pour une entreprise ? Cochez « {biz_toggle} ». Avec un numéro de TVA valide d'un autre "
                 "pays de l'UE, l'autoliquidation s'applique ; les entreprises établies à Chypre paient {cy_rate} % "
                 "de TVA."),
                ("Au paiement, Stripe calcule le montant final à partir de votre adresse de facturation et de votre "
                 "numéro de TVA, et votre facture indique la TVA."),
            ],
            "notes": [
                ("La liste des offres de la vue [[bill.nav]] du studio affiche elle aussi les prix TTC selon le pays "
                 "détecté ; cochez la même case « {biz_toggle} » pour voir les prix hors TVA."),
            ],
        },
        "overage": {
            "title": "Dépassement",
            "intro_off": ("Le dépassement n'est pas proposé actuellement. Lorsque votre quota est épuisé, les images IA, "
                          "la vidéo et la publication s'arrêtent jusqu'à la période suivante ou jusqu'à l'achat d'un "
                          "pack : vous ne payez donc jamais plus que votre offre et les packs que vous achetez."),
            "intro_on": ("Le dépassement vous permet de continuer à générer et à publier au-delà de votre quota, facturé "
                         "à l'unité supplémentaire jusqu'à un plafond mensuel que vous fixez. Il reste désactivé tant "
                         "que vous ne l'activez pas."),
            "steps_on": [
                ("Dans [[bill.nav]], le propriétaire ou un membre disposant de [[perm.billing.plan]] active "
                 "[[bill.ov.toggle]] et règle [[bill.ov.cap]] entre {cap_min} et {cap_max}."),
                ("Au-delà de votre quota, les unités supplémentaires sont facturées à l'unité aux prix affichés dans "
                 "Facturation, hors TVA."),
                "Au plafond, les requêtes s'arrêtent avec un message indiquant que le plafond mensuel est atteint.",
            ],
            "steps_off": [],
            "notes": [
                ("Si le dépassement est proposé ultérieurement, il restera désactivé pour chaque espace de travail tant "
                 "que son propriétaire ne l'aura pas activé, toujours avec un plafond mensuel compris entre {cap_min} "
                 "et {cap_max}. Il n'est jamais disponible sur l'offre Free."),
            ],
        },
        "cancel": {
            "title": "Résilier ou se rétracter",
            "intro": ("Vous pouvez mettre fin à un abonnement à tout moment et, en tant que consommateur, vous "
                      "rétracter dans un délai de 14 jours."),
            "steps": [
                ("Résilier : dans [[bill.nav]], choisissez [[bill.cancelSub]]. L'offre reste active jusqu'à la fin de "
                 "la période payée, puis n'est pas renouvelée. Vous pouvez aussi résilier dans [[bill.manage]]."),
                ("Se rétracter (consommateurs, dans les 14 jours suivant l'achat) : utilisez [[bill.withdraw]] dans "
                 "[[bill.nav]] ou le bouton « {withdraw_label} » en bas de chaque page "
                 "([page de rétractation](/withdraw))."),
                ("Si vous nous avez demandé de commencer immédiatement, vous payez la part de la période utilisée et "
                 "des crédits consommés ; le reste est remboursé sur votre moyen de paiement. Après la rétractation "
                 "d'un abonnement, l'espace de travail passe à l'offre Free."),
            ],
            "notes": [],
        },
        "security": {
            "title": "Mot de passe et connexion en deux étapes",
            "intro": "Protégez votre compte avec une application d'authentification comme seconde étape.",
            "steps": [
                "Ouvrez [[nav.settings]], puis [[ops.security]].",
                ("[[ops.changePw]] nécessite votre mot de passe actuel. [[ops.signOutAll]] met fin à toutes les "
                 "sessions, y compris celle-ci."),
                ("[[ops.mfaSetup]] : ajoutez la clé à votre application d'authentification, saisissez le code à "
                 "{mfa_digits} chiffres et conservez les {recovery} codes de récupération en lieu sûr ; chacun ne "
                 "fonctionne qu'une fois."),
                "Ensuite, la connexion demande le code après votre mot de passe.",
            ],
            "notes": [
                ("Une session dure {session_days} jours. Les mots de passe sont conservés uniquement sous forme "
                 "d'empreintes PBKDF2-SHA256 avec {pbkdf2} itérations. La connexion en deux étapes est obligatoire "
                 "pour les administrateurs de la plateforme."),
            ],
        },
        "data": {
            "title": "Exporter ou supprimer vos données",
            "intro": "Vous pouvez emporter vos données ou effacer vous-même l'espace de travail.",
            "steps": [
                "Ouvrez [[nav.settings]], puis [[ops.data]] (propriétaire uniquement).",
                ("[[ops.export]] télécharge un fichier ZIP contenant vos marques, campagnes, publications et "
                 "médias."),
                ("[[ops.delete]] demande votre mot de passe, le mot DELETE et, si elle est activée, votre code de "
                 "connexion en deux étapes. Cette action supprime les membres, les marques, les médias et les "
                 "connexions et résilie l'abonnement. Elle est irréversible."),
            ],
            "notes": [
                ("Les données de l'espace de travail sont hébergées par {host_provider} dans l'UE ({host_location}, "
                 "{host_region}). Pour créer les textes, images et vidéos, les consignes et les éléments de marque sont "
                 "envoyés à des fournisseurs d'IA, dont certains se trouvent hors de l'UE. Détails et droits : "
                 "[politique de confidentialité](/privacy)."),
            ],
        },
        "ai": {
            "title": "Contenu généré par IA : ce qu'il faut vérifier",
            "intro": ("Les textes, images et vidéos d'AdPilot sont produits par des modèles d'IA. Vérifiez-les avant de "
                      "publier : l'IA peut se tromper sur des faits, des prix ou des détails."),
            "steps": [
                "Relisez chaque allégation, prix et date, et comparez-les à votre offre.",
                ("Les créations comportant une image générée par IA portent dans le fichier un marqueur lisible par "
                 "machine (le type de source numérique IPTC, dans les métadonnées XMP)."),
                ("Les vidéos générées (séquences IA, image générée ou voix de synthèse) portent le même marqueur dans "
                 "le fichier MP4. Les textes générés n'ont pas de fichier propre : les réponses de l'API et du MCP "
                 "ainsi que les exports contiennent donc un enregistrement de provenance lisible par machine "
                 "(ai_generated, digitalSourceType)."),
                ("Une mention visible est facultative : activez [[kit.aiLabel]] dans [[nav.brandkit]] et AdPilot "
                 "l'ajoute à chaque texte qu'il publie pour cette marque. Elle est désactivée par défaut, et les "
                 "textes ne sont pas modifiés tant qu'elle est désactivée."),
                ("Lors de la publication, AdPilot active l'étiquette de contenu IA propre au réseau lorsque son API en "
                 "propose une : {ai_label_networks}."),
                ("En vertu de l'article 50, paragraphe 4, du règlement européen sur l'intelligence artificielle, un "
                 "contenu montrant des personnes, des lieux ou des événements réalistes susceptibles d'être pris pour "
                 "réels doit être signalé comme généré ou manipulé par IA. Cette obligation vous incombe en tant "
                 "qu'éditeur."),
                ("Les images du studio produit avec une scène générée, les clips animés et les spots avec "
                 "présentateur portent le même marqueur. Leurs enregistrements dans l'API indiquent aussi "
                 "ce qui a été généré, et celui d'un spot avec présentateur le signale comme hypertrucage."),
            ],
            "notes": [
                "Les images créées sur l'offre Free portent un filigrane.",
            ],
        },
        "cookies": {
            "title": "Cookies et stockage local",
            "intro": ("AdPilot n'utilise que ce qui est nécessaire à son fonctionnement : aucun cookie de suivi, de "
                      "mesure d'audience ou publicitaire, il n'y a donc rien à accepter."),
            "steps": [
                "Le cookie de connexion vous garde connecté pendant {session_days} jours au maximum.",
                ("Un cookie de courte durée ({consent_min} minutes) conserve votre acceptation des conditions pendant "
                 "l'inscription."),
                ("Le stockage local mémorise votre langue, votre dernière marque, si vous avez terminé la présentation "
                 "et si vous avez fermé l'avis sur les cookies. Sur la page de validation client, l'onglet du "
                 "navigateur conserve aussi le nom du relecteur et le lien jusqu'à sa fermeture."),
            ],
            "notes": [
                "La liste complète, avec les durées de conservation, figure sur la [page des cookies](/cookies).",
            ],
        },
        "problems": {
            "title": "Signaler un problème ou un contenu illicite",
            "intro": "Deux canaux distincts : l'un pour les défauts du studio, l'autre pour les contenus illicites.",
            "steps": [
                ("Quelque chose ne fonctionne pas ? Appuyez sur [[bug.link]] dans le menu, décrivez ce qui s'est passé, "
                 "choisissez une gravité et appuyez sur [[bug.send]]. Le signalement parvient directement à l'équipe "
                 "AdPilot."),
                ("Tout contenu illicite créé avec AdPilot ou publié par son intermédiaire peut être signalé par "
                 "n'importe qui, sans compte, sur la [page de signalement](/report) (règlement européen sur les "
                 "services numériques)."),
                "Autres questions : écrivez à {email}.",
            ],
            "notes": [],
        },
    },
}
