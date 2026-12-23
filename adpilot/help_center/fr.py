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
        "video": "Vidéo",
        "intelligence": "Intelligence",
        "publish": "Publication",
        "team": "Agence et équipe",
        "billing": "Compte et facturation",
        "account": "Confiance et sécurité",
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
                 "[[card.regen]] remplace une annonce par une nouvelle et coûte une image IA."),
            ],
            "notes": [
                ("Lorsque vous n'avez plus de crédits, AdPilot rédige toujours les textes et crée, à la place des "
                 "images IA, des visuels gratuits à vos couleurs. Les textes ne coûtent jamais de crédits."),
                ("Si l'adresse appartient déjà à l'une de vos marques, cette marque est réutilisée. Vous pouvez "
                 "toujours définir vous-même l'objectif, les réseaux, de 1 à {max_variants} variantes et la langue "
                 "avant de générer."),
            'Chaque champ de formulaire a un petit bouton ? à côté de son libellé. Il indique quoi mettre dans le champ, donne un exemple et dit ce que le champ change ; « En savoir plus dans l’Aide » ouvre l’article sur ce domaine. Sur téléphone, touchez-le ; un toucher à l’extérieur ou Échap le ferme. Les champs de texte libre (briefs, scripts, descriptions) affichent aussi des exemples sous le champ : un toucher insère un modèle que vous adaptez ensuite.',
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
                ("Le logo du kit figure sur chaque image et sur le carton final de la vidéo. Un logo trouvé sur votre site est ajouté au kit quand vous ajoutez la marque ; pour une marque ajoutée plus tôt, appuyez sur [[kit.useSiteLogo]] sous le logo ou importez un PNG à fond transparent. Le logo du site est pris dans le format où il se trouve (SVG, PNG, JPEG, WebP, ICO ou GIF) ; un badge SVG est rendu net à toute taille. Une marque sans logo utilisable dans le kit est relue sur son site à la prochaine image ou vidéo générée, et le logo trouvé est posé sur la création et gardé dans le kit."),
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
                            ("[[ed.deleteAd]] dans l’en-tête de l’éditeur, ou [[card.delete]] sur l’annonce, retire cette seule annonce de la campagne et du tableau de bord ; la dernière annonce d’une génération emporte toute la campagne. Les publications déjà planifiées gardent leur image."),
                ("Les annonces affiche et typographiques reposent sur un calque de couleur plein cadre ([[ed.role.bg_gradient]] dans [[ed.layers]]). Quand vous choisissez une image dans [[ed.background]], l’éditeur rend ce calque translucide pour laisser voir l’image ; pour une annonce plus ancienne, le panneau propose [[ed.bgReveal]]. Supprimez le calque pour l’image seule, ou augmentez son opacité pour une teinte plus marquée."),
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
                ("[[vx.animate]] sur une publicité donne vie à son image : la photo IA propre (jamais la création "
                 "finale, pour que rien ne soit rogné) bouge pendant {animate_card_s} secondes avec le titre en "
                 "texte à l'écran dans la police de la marque, puis un carton final de marque avec le bouton et le "
                 "lien, sur un fond musical. Une image d'un autre format est placée entière dans le reel sur un "
                 "flou doux, jamais coupée. Facturé comme une tranche vidéo de {block_s} secondes, en qualité "
                 "standard ({w_standard} crédits) lorsqu'elle est disponible. Le clip s'ouvre dans [[vx.nav]], où "
                 "chaque texte, le carton final et la musique se modifient avant le prochain rendu."),
                ("[[vx.pr]] : une personne de votre photo dit votre texte (jusqu'à {pr_chars} caractères) "
                 "avec une voix AdPilot. Les spots avec présentateur utilisent toujours des crédits "
                 "AdPilot, jamais vos propres clés : qualité standard, {w_standard} crédits par tranche de "
                 "{block_s} secondes de parole commencée."),
                ("[[vx.cast.tab]] : au lieu d'une photo, décrivez un présentateur et AdPilot caste une personne "
                 "synthétique pour la marque (quatre portraits, {cast_credits} crédits une seule fois) ; la "
                 "marque conserve autant de présentateurs que son offre le permet et les filme encore et "
                 "encore. Le niveau premium ({w_premium} crédits par tranche de {block_s} secondes de parole "
                 "commencée) est inclus à partir de l'offre Business."),
                ("Présentateurs inclus : six personnes synthétiques (marquées « [[vx.cast.houseTag]] ») sont prêtes pour "
                 "chaque compte, sans frais de casting — choisissez-en une, écrivez le script et filmez. Elles sont "
                 "partagées par tous les comptes et ne peuvent être ni renommées ni oubliées ; castez la vôtre pour un "
                 "visage réservé à votre marque."),
            ],
            "notes": [
                ("Avant la passe finale, chaque sous-titre est vérifié : il reste dans la zone sûre de la plateforme (où "
                 "se trouvent les boutons et la description de l'application sur un reel), garde une taille et un "
                 "contraste lisibles, ne couvre jamais le logo, le titre ou le filigrane et ne déborde jamais sur la carte "
                 "de fin. Un sous-titre qui échouerait est déplacé vers l'endroit libre suivant ou agrandi, jamais "
                 "supprimé ; l'aperçu indique combien ont été déplacés."),
                ("Le titre à l'écran ne couvre pas les visages : AdPilot examine les images de chaque scène et place le titre au-dessus de la personne quand il y a de la place, sinon en dessous, et les sous-titres évitent le visage et le titre. Le carton final montre la phrase de conclusion, le bouton et le domaine une seule fois chacun ; une phrase de conclusion qui répète le libellé du bouton ou le lien est raccourcie."),
                ("Les sous-titres, le texte à l'écran et le carton final sont composés dans la police propre de la marque "
                 "définie dans [[nav.brandkit]], la même que celle des images, pour qu'un clip ressemble aux visuels fixes "
                 "de la marque. Là où cette police n'a pas de lettres pour la langue (arabe, hébreu, hindi, thaï, chinois, "
                 "japonais, coréen), une police intégrée adaptée prend le relais et les lignes de droite à gauche sont "
                 "correctement façonnées ; un sous-titre ne reste jamais en carrés vides."),
                ("Un plan qu'aucun moteur vidéo n'a pu produire est remplacé par une couleur de la marque et n'est pas "
                 "facturé ; si le rendu complet échoue, les crédits vous sont rendus."),
                ("Chaque vidéo générée porte dans le fichier MP4 le marqueur IA lisible par machine. Un "
                 "spot avec présentateur montre une personne réaliste prononçant des paroles qu'elle n'a "
                 "jamais dites ; c'est donc un hypertrucage : lorsque vous le publiez, vous devez signaler "
                 "qu'il est généré par IA (article 50, paragraphe 4, du règlement européen sur l'IA), par "
                 "exemple avec [[kit.aiLabel]] dans [[nav.brandkit]]. Le formulaire du présentateur "
                 "indique si la mention est activée pour la marque."),
            ("Supprimez une vidéo avec le × de sa tuile ou [[vx.delete]] dans l'éditeur : le fichier, son affiche "
             'et chaque version enregistrée disparaissent après confirmation. Une vidéo encore en cours de rendu '
             "ne peut pas être supprimée avant la fin (ou l'échec) du rendu."),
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
        "campaignos": {
            "title": "Votre équipe marketing : un mois planifié sans brief",
            "intro": ("[[tm.nav]] est une équipe de neuf spécialistes qui planifie seule un mois pour une marque : recherche, "
                      "positionnement en une page, dix idées notées (deux retenues, une pilotée en petit), piliers de contenu "
                      "avec le partage marque–activation, calendrier daté de 30 jours à la cadence publiée de chaque réseau, "
                      "specs créatives, règles de publication, seuils de mesure et boucle de renouvellement. Chaque "
                      "recommandation cite l\'étude ou la ligne directrice sur laquelle elle repose, pour que vous puissiez la discuter."),
            "steps": [
                ("Ouvrez [[tm.nav]] et répondez à la seule question : pour qui est-ce — une entreprise ou une marque, "
                 "vous-même comme créateur, une agence pour ses clients, ou autre chose. Ajoutez l\'objectif des 30 prochains "
                 "jours si vous en avez un ; les créateurs indiquent aussi leur réseau principal et son nombre d\'abonnés. "
                 "Appuyez sur [[tm.saveWho]]."),
                ("Choisissez la marque, l\'objectif, les réseaux et le premier jour de publication, puis appuyez sur [[tm.go]]. "
                 "L\'équipe travaille en arrière-plan ; l\'étape de chaque spécialiste apparaît dans le fil dès qu\'elle se termine."),
                ("Lisez le positionnement et les idées retenues. Modifiez n\'importe quel texte en place, retirez une idée à "
                 "laquelle vous ne croyez pas ou supprimez un pilier ; les parts se rééquilibrent."),
                ("Relisez le calendrier semaine par semaine : chaque publication a un jour dans la meilleure fenêtre du "
                 "réseau, un format du mix du réseau, un pilier, un archétype d\'accroche et un thème. Changez un thème ou "
                 "une accroche, ignorez un créneau ou retirez-le."),
                ("Appuyez sur [[tm.adopt]] : les créneaux deviennent un plan de campagne, visible dans [[pub.calendar]] et "
                 "dans [[cp.nav]], où chacun est généré comme brief le jour venu."),
                ("Laissez l'[[tm.prod.title]] les construire : choisissez la qualité des plans (le brouillon est le moins "
                 "cher), distribuez votre jumeau comme présentateur si vous en avez un, lisez l'estimation en crédits, puis "
                 "appuyez sur [[tm.prod.build]]. Les visuels fixes passent par le parcours Créer avec un tour de critique (un faible "
                 "est refait une fois), les vidéos deviennent des spots réalisés, et chaque pièce terminée arrive dans la bobine "
                 "de revue, semaine par semaine : approuvez-la, approuvez la semaine ou demandez une reprise. Les pièces "
                 "approuvées sont déjà dans leur créneau du Calendrier."),
                ("Gardez à portée de main les règles de publication et les seuils de mesure : répondez dans l\'heure pendant "
                 "les six premières heures, boostez seulement les publications qui dépassent votre médiane, remplacez une "
                 "création quand son coût par résultat grimpe, et accordez trois semaines à un pilier et huit au feuilleton "
                 "avant de les juger."),
            ],
            "notes": [
                ("L'équipe de production facture chaque pièce comme le studio : une image standard par visuel, des plans "
                 "brouillon ou standard par 15 secondes de vidéo, les blocs d'avatar et de voix du jumeau quand il présente. "
                 "L'estimation est le plafond ; un créneau que le solde ne couvre plus est marqué et attend une recharge. Les "
                 "créneaux vidéo demandent une offre avec vidéo."),
                ("Un lancement utilise une génération de texte et aucun crédit ; rien n\'est publié et aucune image n\'est "
                 "créée tant que vous ne générez pas un créneau. Sans rédacteur IA, l\'équipe planifie tout de même à partir "
                 "du profil de la marque et des références. Les créateurs reçoivent un plan par stade selon le nombre "
                 "d\'abonnés : vidéo courte quotidienne sur un seul réseau pour commencer, puis production en série, puis un "
                 "deuxième réseau et des collaborations."),
            ],
        },
        "twin": {
            "title": "Studio jumeau : votre visage et votre voix, avec consentement",
            "intro": ("[[tw.nav]] vous filme sans journée de tournage : un portrait et un court clip de consentement "
                      "créent un jumeau qui dit n'importe quel texte, dans n'importe quel look, dans les cinq langues "
                      "du studio, avec votre propre voix. Le consentement est filmé et vérifié avant que le jumeau "
                      "puisse servir ; les clips sont marqués comme générés par IA et les indicateurs IA des réseaux "
                      "sont activés à la publication."),
            "steps": [
                ("Ouvrez [[tw.nav]], donnez un nom au jumeau, choisissez la langue du clip de consentement et une "
                 "photo nette, de face, puis appuyez sur [[tw.create]]. Le jumeau affiche sa phrase de consentement "
                 "avec un code à quatre chiffres."),
                ("Enregistrez un clip de 10 à 120 secondes : lisez la phrase à voix haute, le code chiffre par chiffre, "
                 "puis continuez à parler naturellement pendant environ 30 secondes. Choisissez le fichier et appuyez "
                 "sur [[tw.consent.send]]. Le clip est vérifié : le code doit être audible et la durée conforme. "
                 "L'enregistrement devient aussi la référence de la voix."),
                ("Ajoutez des looks avec [[tw.looks.add]] : une tenue, un décor ou un autre éclairage, décrits en "
                 "quelques mots ; la personne reste la même. Chaque look coûte une petite redevance image ; un jumeau "
                 "en conserve jusqu'à douze."),
                ("Choisissez une voix avec [[tw.voice.use]] : la voix instantanée est clonée à partir de "
                 "l'enregistrement à chaque rendu ; le clone HD est créé une fois puis parle en qualité studio "
                 "(offres avec présentateur premium)."),
                ("Appuyez sur [[tw.scripts.new]], écrivez jusqu'à huit scènes, choisissez un look par scène et, si vous "
                 "le souhaitez, un plan de coupe B-roll. Choisissez le niveau des images, les formats (9:16, 1:1, 16:9, "
                 "4:5) et le style des sous-titres. L'estimation affiche les secondes et les crédits avant d'appuyer "
                 "sur [[tw.render]]."),
                ("Modifiez une scène et relancez le rendu : seules les scènes modifiées sont refilmées, les autres "
                 "gardent leurs images. Appuyez sur [[tw.translate.go]] pour doubler le script dans une autre langue "
                 "avec la même voix ; les clips arrivent dans la galerie, prêts à publier ou à glisser dans un spot."),
            ],
            "notes": [
                ("Les images sont facturées par tranche de 15 secondes entamée au niveau choisi, la parole par tranche "
                 "de 1 000 caractères entamée au niveau de la voix, et un plan de coupe une fois par scène ; les looks "
                 "et la mise en place de la voix sont des frais uniques. La vérification du consentement est gratuite."),
                ("Le code prononcé et la durée du clip sont vérifiés ; la correspondance du visage ne l'est pas encore. "
                 "Supprimer un jumeau retire ses looks, sa voix et l'enregistrement de référence ; les clips terminés "
                 "restent dans la galerie. La voix n'est jamais utilisée pour le contenu d'un autre compte."),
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
        "fbproblems": {
            "title": "Problèmes de publication sur Facebook et comment les résoudre",
            "intro": ("Les raisons les plus fréquentes pour lesquelles une publication Facebook ne part pas, ou part sans "
                      "votre création sur la carte du lien, et l'étape qui corrige chaque cas. [[pub.own.btn]] sur la Page, "
                      "dans [[pub.connections]], interroge Facebook et nomme l'étape manquante."),
            "steps": [
                ("La carte sous l'image montre l'aperçu du site lui-même, pas votre création. Facebook n'accepte votre "
                 "image, votre titre et votre description sur la carte du lien que lorsque la Page possède le domaine du "
                 "lien : le domaine est vérifié dans une entreprise Meta, la Page est une ressource de cette même "
                 "entreprise et la Page est cochée sous Connecter des ressources du domaine. Ouvrez [[nav.settings]], "
                 "[[pub.connections]], appuyez sur [[pub.own.btn]] sur la Page et lisez la ligne par laquelle il "
                 "se termine."),
                ("La vérification dit que la Page n'appartient à aucune entreprise : dans Meta Business Manager "
                 "(business.facebook.com), Paramètres de l'entreprise, Comptes, Pages, Ajouter, ajoutez la Page qui "
                 "publie à l'entreprise où le domaine est vérifié. Une Page qui vient d'être ajoutée peut afficher "
                 "quelques jours la mention « examen nécessaire » ; cela ne bloque pas la publication."),
                ("La vérification dit que le domaine est vérifié dans une autre entreprise, ou dans aucune : vérifiez-le "
                 "dans l'entreprise qui possède la Page qui publie (Paramètres de l'entreprise, Sécurité de la marque et "
                 "adéquation, Domaines, Ajouter ; prouvez-le avec l'enregistrement DNS, le fichier HTML ou la balise "
                 "meta que Meta propose, puis appuyez sur Vérifier)."),
                ("La vérification dit que Facebook refuse toujours la propriété alors que les deux sont en place : "
                 "ouvrez le domaine, appuyez sur Connecter des ressources et cochez exactement la Page indiquée par la "
                 "vérification, avec le même identifiant. Facebook garde un moment une ancienne lecture du lien : "
                 "attendez quelques minutes et relancez la vérification. Chaque publication avec lien demande de toute "
                 "façon à Facebook de relire le lien avant de partir."),
                ("La vérification dit que les domaines vérifiés n'ont pas pu être lus : la connexion n'a pas "
                 "l'autorisation d'entreprise. Appuyez sur [[pub.disconnect]] sur la Page, puis de nouveau sur "
                 "[[pub.connect]], accordez toutes les autorisations proposées par Facebook et choisissez la Page qui "
                 "publie."),
                ("La connexion affiche une erreur, « invalid scopes » ou un jeton expiré, ou [[pub.checkConn]] échoue : "
                 "Facebook met fin à une connexion quand le mot de passe change, quand les autorisations de "
                 "l'application changent ou quand la personne perd son rôle sur la Page. [[pub.disconnect]], de nouveau "
                 "[[pub.connect]], puis [[pub.checkConn]]."),
                ("L'image de la carte est coupée : le titre ou le bouton manque. Facebook affiche l'image d'une carte de lien en 1.91:1 (1200x628) et coupe tout ce qui est plus haut. Chaque création générée pour Facebook est donc mise en page une seconde fois au format carte, avec le titre, le badge, le bouton et le logo à l'intérieur, et la publication envoie cette version comme image de la carte ; les versions 4:5 et 1:1 restent pour les publications photo et Instagram. L'aperçu de la feuille de publication montre l'image au format carte et l'indique sous la carte. Une création faite avant cette version reçoit son image au format carte lors de sa première publication. Une image importée n'a pas de mise en page à refaire : Facebook en coupe le milieu, importez donc une version 1200x628 ou publiez-la en publication photo."),
                ("Une publication est partie en publication photo au lieu d'une publication avec lien : ouvrez-la dans "
                 "[[pub.calendar]] ; ses détails disent ce qui est vraiment parti et la raison de Facebook mot pour mot. "
                 "Corrigez l'étape nommée ci-dessus et publiez la suivante ; une publication déjà partie n'est pas "
                 "modifiée."),
                ("Instagram n'a pas de carte de lien : le lien reste dans la légende et dans le premier commentaire. "
                 "Publier là-bas exige un compte Instagram professionnel (entreprise ou créateur) lié à la Page ; liez-le "
                 "dans les paramètres de la Page sur Facebook, puis reconnectez-vous ici."),
            ],
            "notes": [
                ("Ajouter une Page à une entreprise ne change aucun rôle : les mêmes personnes continuent de la gérer. "
                 "Seul un administrateur de la Page peut la connecter ici, et seul un administrateur de l'entreprise "
                 "peut ajouter la Page ou vérifier le domaine."),
                ("Facebook peut refuser une publication pour ses propres raisons (une Page restreinte, un lien qu'il a "
                 "signalé, une légende rejetée par ses règles) ; les détails de la publication montrent le message de "
                 "Facebook. Un domaine non vérifié pour l'entreprise de la Page montre sur la carte l'image d'aperçu du "
                 "site, jamais une carte vide."),
            ],
        },
        "sheet": {
            "title": "Fenêtre de publication : destinations, légendes et horaires",
            "intro": "Pour maîtriser entièrement une annonce ou un ensemble : où elle va, avec quelle légende et quand.",
            "steps": [
                "Appuyez sur [[card.publish]] sur une annonce, ou sur [[res.publishMore]] au-dessus des résultats.",
                ("[[pub.destinations]] : cochez les comptes connectés. Un compte à reconnecter ou en attente "
                 "d'approbation du partenaire affiche la raison au lieu d'une case à cocher."),
                ("Ajustez le [[pub.caption]] pour chaque réseau. Le compteur en dessous vérifie la longueur telle que le réseau la "
                 "compte (X facture un lien 23 caractères et un emoji 2), les hashtags par rapport au nombre recommandé (Instagram "
                 "en autorise cinq par publication ou Reel depuis décembre 2025 ; ceux en trop peuvent être supprimés) et signale "
                 "quand le texte dépasse le point où le fil cache la suite derrière « … plus » (Instagram 125, TikTok 100, LinkedIn "
                 "210, Facebook 477 caractères), pour que l'accroche vienne en premier ; l'aperçu à droite montre la coupure. "
                 "Choisissez ensuite le "
                 "[[pub.format]] : [[pub.fmt.post]], [[pub.fmt.carousel]], [[pub.fmt.reel]] ou [[pub.fmt.story]], selon le réseau. [[pub.fmt.link]] (Facebook, une image) est l'unité qu'une agence publie : l'image avec la carte du lien dessous (votre domaine, [[pub.headline]], [[pub.description]]) et un bouton qui suit l'appel à l'action de l'annonce ; elle est choisie d'elle-même dès que le domaine est vérifié."),
                ("Choisissez [[pub.now]], [[pub.schedule]] avec une date, une heure et un [[pub.timezone]], ou [[pub.best]] : il place "
                 "le premier créneau dans la meilleure fenêtre d'engagement du réseau, à l'heure de l'audience (du mardi au jeudi "
                 "9–11 pour les Pages Facebook, 11–18 pour Instagram, 9–11 pour LinkedIn, 16–20 pour TikTok, mercredi et jeudi 15–18 "
                 "pour YouTube, le soir pour Pinterest) et affiche sous l'heure la fenêtre de chaque destination et sa prochaine "
                 "ouverture. Les fenêtres viennent d'une étude d'engagement 2026 portant sur près d'un million de publications et "
                 "sont un point de départ : dès qu'un compte a quatre semaines de données, publiez quand il montre le plus "
                 "d'engagement. "
                 "[[pub.allVariants]] envoie toutes les variantes de l'ensemble."),
                ("[[pub.check]] affiche un aperçu par réseau, les problèmes de médias et les horaires prévus. Appuyez "
                 "ensuite sur [[pub.publish]]."),
            ],
            "notes": [
                ("Chaque destination correspond à une publication et en consomme une. Les publications Facebook "
                 "prévues de {fb_min} minutes à {fb_max_days} jours à l'avance sont normalement confiées au "
                 "planificateur de Facebook ([[pub.status.scheduled_remote]]) ; le planificateur d'AdPilot envoie "
                 "les autres."),
                ("Une publication avec image ou vidéo reçoit aussi le lien du site en premier commentaire, derrière le libellé du bouton de l'annonce (ou, sans bouton, une formule selon l'objectif : « Inscrivez-vous ici », « Achetez maintenant », « Contactez-nous », « En savoir plus ») dans la langue de la marque, de sorte que le lien se trouve juste sous la publication, là où le lecteur regarde ensuite ; l'aperçu le montre comme [[pub.firstComment]]. Le commentaire nécessite l'autorisation de commenter sur l'application Facebook de la plateforme ; là où elle n'est pas disponible, la publication part sans commentaire, et le détail de la publication le dit. Les publications confiées au planificateur de Facebook n'en reçoivent pas, car rien ne peut être commenté avant d'être en ligne."),
                ("La carte du lien avec le bouton, sous l'image (Facebook seulement). Une publication photo ne montre jamais de carte ni de bouton, quoi que dise sa légende ; seule une PUBLICATION AVEC LIEN le fait. Avec une seule image et un lien, les destinations Facebook reçoivent [[pub.fmt.link]] : l'image est l'image de la carte, avec votre domaine, le [[pub.headline]] (le titre de la publicité, sinon la première ligne de la légende), la [[pub.description]] et un bouton choisi d'après l'appel à l'action (s'inscrire, acheter, s'abonner, télécharger, réserver, demander un devis, regarder, sinon en savoir plus) ; le lien n'est pas répété dans la légende. Facebook accepte VOTRE image, titre et description sur la carte seulement quand le domaine du lien est vérifié pour l'entreprise de la Page et que la Page est connectée au domaine. La publication tente toujours d'abord votre création sur la carte et laisse Facebook décider : s'il la refuse, un [[pub.fmt.post]] part en publication photo (image, lien dans la légende et dans le premier commentaire) et un [[pub.fmt.link]] choisi par vous part en publication avec lien dont la carte montre l'image d'aperçu du site, avec le bouton dans les deux cas. L'aperçu prévient à l'avance avec la raison donnée par Facebook, et le détail du post dans le [[pub.calendar]] dit ce qui est vraiment parti et pourquoi. Pour vérifier le domaine une fois : ouvrez Meta Business Manager (business.facebook.com), Paramètres, Sécurité et adéquation de la marque, Domaines, Ajouter ; saisissez le domaine (mouflon.top, sans www) et prouvez-le par l'une des trois méthodes de Meta : un enregistrement DNS TXT (facebook-domain-verification=…) chez votre registrar, un fichier HTML déposé à la racine du site, ou la balise meta dans le head de la page d'accueil ; puis appuyez sur Vérifier. Appuyez ensuite sur Connecter les ressources sur le domaine et cochez la Page qui publie : Facebook ne reconnaît la propriété du lien qu'à une Page affectée au domaine. La Page doit être une ressource de la même entreprise (Business Manager, Comptes, Pages), et le compte connecté ici doit être cette Page (reconnectez si vous en aviez connecté une autre). Facebook peut mettre un moment à voir une connexion fraîche : la publication re-scanne le lien et redemande. Dès la publication suivante, la carte montre votre création avec le bouton. Quand Facebook continue de refuser, appuyez sur [[pub.own.btn]] sur la Page dans [[pub.connections]] : AdPilot demande à Facebook en tant que quelle Page la connexion publie réellement (avec son ID), à quelle entreprise cette Page appartient, quels domaines sont vérifiés dans cette entreprise et si Facebook laisse la Page personnaliser le lien de votre site, puis nomme l'étape manquante (la Page n'appartient à aucune entreprise, le domaine est vérifié dans une autre entreprise, ou Connecter des ressources ne coche pas exactement cette Page). Instagram n'a aucune carte de lien : là, le lien reste dans la légende et dans le premier commentaire."),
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
        "engage": {
            "title": "Engagement : la scorecard réseaux sociaux et les automatisations commentaire vers message",
            "intro": ("[[eg.nav]] a deux outils pour les comptes que vous avez connectés. La [[eg.tab.score]] lit les abonnés, "
                      "les publications des 28 derniers jours et les interactions par publication de chaque compte connecté, "
                      "avec l’autorisation que le compte a déjà, et les note face au repère publié pour 2026 de chaque réseau. "
                      "[[eg.tab.dm]] surveille les commentaires des publications que vous publiez : un commentaire avec votre "
                      "mot-clé reçoit une réponse publique et un message privé avec le lien, le code ou la page de réservation."),
            "steps": [
                ("Ouvrez [[eg.nav]], choisissez la marque et lisez la carte : la note (A à F), le score sur 100 et les trois "
                 "parties derrière. L’engagement pèse 55, la cadence 30 et la répartition 15 ; seul ce qui a pu être mesuré "
                 "compte. L’encadré « Prochain pas » nomme le seul changement qui rapporte le plus de points."),
                ("Chaque compte a sa carte : abonnés et catégorie de taille, publications par semaine face à la plage "
                 "recommandée, taux d’engagement face à la moyenne du réseau et aux seuils solide et excellent, et la ligne de "
                 "source (lu sur le compte ou saisi à la main). Appuyez sur [[eg.sc.refresh]] pour relire les réseaux ; sinon "
                 "les chiffres sont gardés une heure."),
                ("Quand un réseau ne peut pas être lu (autorisation manquante, offre qui ne renvoie pas les publications, ou "
                 "réseau sans chiffres de compte), la carte le dit et propose [[eg.sc.manual]] : saisissez les abonnés, les "
                 "publications des 28 derniers jours, les interactions moyennes par publication et, pour TikTok, Threads, "
                 "LinkedIn et Pinterest, les vues ou impressions moyennes. Les chiffres lus sur le compte l’emportent toujours "
                 "sur ceux saisis."),
                ("Ouvrez [[eg.tab.dm]] et appuyez sur [[eg.dm.new]]. Choisissez la Page Facebook ou le compte Instagram, une "
                 "publication ou chaque publication des deux dernières semaines, jusqu’à cinq mots-clés, ce que la personne "
                 "reçoit et son nom, le lien ou le code. [[eg.dm.draft]] écrit les réponses publiques, le message privé et le "
                 "bouton dans la langue de la marque ; modifiez-les librement. Collez quelques commentaires réels et appuyez sur "
                 "[[eg.dm.test.go]] pour voir auxquels les mots-clés répondent."),
                ("Appuyez sur [[eg.dm.save]]. Toutes les 15 minutes, l’automatisation lit les nouveaux commentaires des publications "
                 "surveillées ; un commentaire avec un mot-clé (majuscules ou minuscules, accents ignorés) reçoit la réponse "
                 "publique suivante à tour de rôle et le message privé, vos propres commentaires sont ignorés et chaque "
                 "commentaire est traité une fois. [[eg.dm.run]] vérifie tout de suite ; [[eg.dm.pause]] arrête l’automatisation sans la "
                 "supprimer."),
            ],
            "notes": [
                ("Les automatisations ont besoin des autorisations de messagerie Meta sur la connexion (lire les commentaires, répondre, "
                 "envoyer des réponses privées). La ligne du compte dans [[eg.tab.dm]] dit s’il est prêt, s’il faut le "
                 "reconnecter pour les accorder, ou s’il attend que la plateforme les reçoive de Meta. Une automatisation qui rencontre "
                 "une autorisation manquante se met en pause et nomme l’autorisation."),
                ("Meta autorise une réponse privée par commentaire, sous sept jours, seulement depuis la Page ou le compte qui "
                 "possède la publication. Sur Facebook le lien s’ouvre par un bouton ; les réponses privées Instagram n’ont pas "
                 "de boutons, le lien est donc ajouté au texte et se touche dans l’application. Les conversations en plusieurs "
                 "étapes n’en font pas partie."),
                ("Les repères viennent des études sectorielles publiées pour 2026 nommées sur chaque carte (Socialinsider, "
                 "Rival IQ, Buffer, Hootsuite) et sont rafraîchis à chaque version ; ils décrivent des moyennes, pas le "
                 "plafond de votre audience."),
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
            "title": "Clients : du premier contact aux publications approuvées et programmées",
            "intro": ("Sur {agency_plans} : une fiche client par annonceur (dans la limite de vos marques) avec les marques "
                      "que vous gérez pour lui et, si vous le souhaitez, sa validation avant toute publication. Le "
                      "parcours est : Brouillon, Envoyé, Consulté, Approuvé ou Modifications demandées, Programmé, "
                      "Publié — avec un rappel envoyé à votre place."),
            "steps": [
                ("Ajoutez le client : ouvrez [[ag.clients]], saisissez le nom dans [[ag.newClient]], cochez "
                 "[[ag.needsApproval]] si le client doit approuver avant publication et appuyez sur [[ag.add]]. "
                 "Rattachez ses marques avec [[ag.addBrand]] ; un membre limité à ce client ne voit que ces marques."),
                ("Contact : donnez à la fiche client un nom de contact, une adresse e-mail et une langue (l'une des cinq "
                 "langues du studio) pour que la demande de validation puisse être envoyée par e-mail dans sa langue. "
                 "Renseignez-les sur la ligne [[ag.newClient]] ([[ag.contactName]], [[ag.contactEmail]], [[ag.lang]]) "
                 "ou plus tard avec [[ag.editContact]] sur le client ; l'API clients ([documentation](/docs#api)) "
                 "renseigne les mêmes champs."),
                ("Préparez les brouillons : générez la campagne pour la marque du client dans [[nav.studio]], modifiez, "
                 "notez et gardez les meilleures variantes, puis programmez avec [[res.publishAll]] ou la feuille de "
                 "publication. Pour un client avec [[ag.needsApproval]], chaque publication est créée en attente "
                 "([[pub.status.awaiting_approval]]) et une demande d'approbation de {review_items} éléments au plus "
                 "s'ouvre sous [[ag.approvals]]."),
                ("Envoyez pour validation : sous [[ag.approvals]], appuyez sur [[ag.sendReview]] — la demande part par "
                 "e-mail au nom de votre agence, dans la langue du client, avec le lien signé (valable de {link_min} "
                 "heure à {link_max} jours, révocable) dans le corps du message uniquement ; {send_per_hour} envois par "
                 "heure au plus. [[ag.copyLink]] copie le même lien pour votre propre e-mail ou messagerie."),
                ("Le client valide : la page s'ouvre sans compte, en cinq langues et avec votre identité en marque "
                 "blanche. Le client voit chaque élément exactement tel qu'il a été soumis, épingle des commentaires sur "
                 "un point de l'image ou un moment de la vidéo, et choisit [[ag.approve]] ou [[ag.requestChanges]]. "
                 "La première visite marque la demande comme consultée."),
                ("Approuvé : les publications retenues passent à leur programmation ([[pub.status.scheduled]]) et "
                 "apparaissent dans [[pub.calendar]] ; elles partent à l'heure prévue, laissez donc un ou deux jours "
                 "de marge pour la validation. Modifications demandées : lisez les commentaires, corrigez les "
                 "brouillons et soumettez à nouveau — la demande reçoit une nouvelle version et le client ne valide "
                 "que celle-ci."),
                ("Rappels : une demande encore en attente {remind_h} heures après l'envoi reçoit automatiquement un "
                 "seul e-mail de rappel. Les éléments en attente apparaissent aussi dans la cloche du studio "
                 "([[acct.bell]]) et sur le tableau de bord ; [[ag.pending]], [[ag.approved]] et [[ag.changes]] "
                 "filtrent la liste."),
            ],
            "notes": [
                ("La page de validation affiche votre identité en marque blanche ([[ag.whitelabel]]). [[ag.usageCsv]] "
                 "exporte les crédits, les publications et les dépenses publicitaires par client et par mois pour vos "
                 "factures. La gestion des clients nécessite l'autorisation [[perm.clients.manage]] ; l'ouverture des "
                 "demandes et des liens nécessite [[perm.campaigns.manage]]."),
                ("Chaque demande, consultation, commentaire, décision et lien est conservé dans un journal d'audit avec "
                 "son auteur, de sorte qu'un désaccord se règle sur le registre, pas de mémoire."),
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
        "dashboard": {
            "title": "Le studio onglet par onglet, et une routine qui fonctionne",
            "intro": ("Le menu de gauche (la barre d'onglets sur téléphone) liste les vues dans l'ordre où vous les "
                      "utilisez : configurer la marque, créer, publier, puis vérifier. Voici à quoi sert chacune, puis "
                      "la routine qui fonctionne pour un créateur et pour une agence."),
            "steps": [
                ("[[nav.dashboard]] : votre page d'accueil. [[dash.curBrand]] avec [[dash.switchBrand]], [[dash.qa]] "
                 "([[dash.qaCreate]], [[dash.qaPublish]] et plus), [[dash.nextPosts]], [[dash.campaigns]] et "
                 "[[dash.planUsage]]. La cloche ([[acct.bell]]) rassemble les approbations et les avis."),
                ("[[nav.studio]] : collez l'adresse d'un site et appuyez sur [[qc.go]] pour une campagne complète, ou "
                 "réglez d'abord à la main [[ctrl.objective]], [[ctrl.platforms]], [[ctrl.variants]] et "
                 "[[ctrl.language]]."),
                ("[[nav.brandkit]] : nom, voix, produits, mots interdits, couleurs, polices et logo — ce que lit "
                 "chaque génération. [[ip.nav.memory]] en est la couche profonde : allégations, mentions obligatoires, "
                 "concurrents et ce que la marque a appris."),
                ("[[pub.calendar]] et [[cp.nav]] : tout ce qui est programmé, par mois ou par semaine, et le "
                 "planificateur qui transforme un objectif, un budget et une période en créneaux datés."),
                ("[[px.nav]], [[rx.nav]], [[ct.nav]] et [[vx.nav]] : photos de produit transformées en packshots et en "
                 "scènes, remix d'annonces existantes, images en style cartoon et mascottes, et spots vidéo avec "
                 "voix off et sous-titres."),
                ("[[intel.view]], [[ip.nav.radar]], [[ip.nav.markets]] et [[ip.nav.compliance]] : ce que votre site "
                 "vend réellement, ce que diffusent les concurrents, des variantes natives par pays et des allégations "
                 "vérifiées par marché."),
                ("[[ag.clients]] et [[ag.ads]] (offres Agency) : fiches client avec approbations, et campagnes payantes "
                 "avec plafonds de dépenses. [[bill.nav]] : offre, consommation et factures. [[nav.settings]] : "
                 "connexions, moteurs, équipe et sécurité. [[help.nav]] : ce guide."),
                ("La routine d'un créateur — chaque jour, dix minutes : ouvrez [[nav.dashboard]], lisez "
                 "[[dash.nextPosts]] et la cloche, et traitez ce qui a échoué avec [[pub.retry]]. Chaque semaine, une "
                 "heure : une campagne par offre dans [[nav.studio]], notez les variantes ([[ip.scoreTitle]]), gardez "
                 "les meilleures et appuyez sur [[res.publishAll]] pour que la semaine soit programmée à des heures "
                 "bien espacées ; puis un spot dans [[vx.nav]] ou une série dans [[px.nav]] pour le produit phare."),
                ("La routine d'une agence — chaque jour : la cloche et [[ag.approvals]] d'abord (ce que les clients ont "
                 "approuvé ou renvoyé), puis [[pub.calendar]] avec [[pub.allBrandsFilter]] pour les échecs. Chaque "
                 "semaine, par client : planifiez le mois dans [[cp.nav]], générez les créneaux de la semaine, envoyez "
                 "le lot pour validation et ne publiez que ce qui est approuvé. Chaque mois : [[ip.r.scan]] dans "
                 "[[ip.nav.radar]] et [[ag.usageCsv]] pour la facture."),
            ],
            "notes": [
                ("Les vues que vous ne voyez pas ne font pas partie de votre offre ou de vos autorisations : le tableau "
                 "des offres sous [[bill.nav]] montre ce que chaque offre comprend, et le propriétaire accorde les "
                 "autorisations dans [[set.team]]."),
                ("Sur téléphone, les quatre premières vues sont dans la barre du bas et les autres sous le bouton "
                 "Plus ; chaque vue fonctionne à la largeur d'un téléphone."),
            ("Supprimez ce dont vous n'avez plus besoin : sur une tuile de campagne du [[nav.dashboard]], le menu "
             "d'options propose [[dash.delete]] — la campagne quitte votre historique avec son enregistrement ; "
             'les images déjà utilisées par une publication programmée lui restent disponibles. Dans [[vx.nav]], '
             "chaque tuile vidéo a un bouton de suppression (et l'éditeur un bouton [[vx.delete]]) : le fichier, "
             'son affiche et toutes les versions enregistrées disparaissent. Les deux demandent confirmation et '
             'sont irréversibles ; une vidéo encore en rendu attend la fin du rendu.'),
            ],
        },
        "memory": {
            "title": "Mémoire de marque : quoi saisir dans chaque champ",
            "intro": ("[[ip.nav.memory]] est le brief que lit chaque génération pour la marque avant d'écrire un mot : "
                      "voix, allégations approuvées, mentions obligatoires, mots interdits, concurrents, produits et "
                      "marchés, plus ce que la marque a appris de vos approbations et de vos résultats. Remplissez-la "
                      "une fois, avec soin ; chaque campagne, vidéo, remix et variante de marché en hérite."),
            "steps": [
                ("Ouvrez [[ip.nav.memory]] et choisissez la marque. [[ip.m.voice]] : deux ou trois phrases sur la façon "
                 "dont la marque parle, comme un brief à un rédacteur — par exemple « Direct et chaleureux, phrases "
                 "courtes, nous vouvoyons, pas de points d'exclamation, jamais “pas cher”, toujours “prix juste” ». "
                 "[[ip.m.tone]] : placez les curseurs ([[ip.t.casual]] vers [[ip.t.formal]], [[ip.t.playful]] vers "
                 "[[ip.t.serious]], etc.) là où se situe la marque."),
                ("[[ip.m.claims]] : une affirmation vérifiée par ligne, formulée telle qu'elle peut paraître dans une "
                 "annonce — « Livraison gratuite dans l'UE dès 49 € », « Fabriqué au Portugal depuis 1982 », « Retours "
                 "sous 30 jours ». Le rédacteur n'utilise que ces faits ; tout ce qui n'est pas listé est une "
                 "supposition qu'il a pour consigne d'éviter."),
                ("[[ip.m.disclaimers]] : une par ligne, avec un préfixe de marché quand elle ne s'applique qu'à certains "
                 "pays — « DE,AT: Preise inkl. MwSt. », « *Les résultats varient d'une personne à l'autre ». Elles sont "
                 "ajoutées à chaque annonce pour ces marchés, et [[ip.nav.compliance]] signale les textes qui en "
                 "manquent."),
                ("[[ip.m.banned]] : mots et expressions séparés par des virgules que la marque n'emploie jamais — « pas "
                 "cher, garanti, le meilleur au monde, n°1 ». Avec [[kit.banned]] dans [[nav.brandkit]], le rédacteur "
                 "les évite et l'éditeur vous avertit quand un texte en contient un."),
                ("[[ip.m.competitors]] : un par ligne sous la forme « Nom | domaine | identifiant de Page Facebook », "
                 "par exemple « Acme Shoes | acmeshoes.com | 123456789012345 ». Le domaine permet à [[ip.nav.radar]] "
                 "de lire leur site ; l'identifiant de Page (le numéro dans l'adresse Ad Library de leur Page, ou dans "
                 "la rubrique À propos de la Page) permet de récupérer leurs annonces en cours. Le nom seul suffit pour "
                 "commencer ; ajoutez le reste quand vous l'avez."),
                ("[[ip.m.products]] : un par ligne sous la forme « nom | notes » — « Trail runner X2 | produit phare, "
                 "129 €, imperméable, lancé en mars ». [[ip.m.style]] : une règle visuelle par ligne — « lumière du "
                 "jour naturelle, pas de blanc studio », « produit toujours dans le tiers droit ». [[ip.m.markets]] : "
                 "les pays où vous faites de la publicité, en codes (« RO, DE, FR »). [[ip.m.regulated]] : cochez les "
                 "catégories concernées pour que les bons jeux de règles s'appliquent."),
                ("Laissez [[ip.m.learning]] activé : [[ip.approve]] et [[ip.reject]] sur les annonces notées, plus les "
                 "résultats de publication, remplissent avec le temps [[ip.m.wins]] et [[ip.m.avoid]]. Enregistrez ; "
                 "[[ip.m.versions]] conserve chaque version et [[ip.m.restore]] en rétablit une. [[ip.m.preview]] "
                 "montre le bloc exact que lit le rédacteur."),
            ],
            "notes": [
                ("Règle simple : la mémoire contient les faits et les règles (ce qui est vrai, ce qui est permis) ; le "
                 "kit de marque contient l'identité (nom, couleurs, polices, logo, propositions de valeur). Quand ils "
                 "se contredisent, corrigez d'abord la mémoire — elle entre dans chaque prompt."),
                "Deux personnes modifient en même temps : le second enregistrement est refusé et rechargé, aucune version n'est perdue.",
            ],
        },
        "radar": {
            "title": "Radar concurrents : ce qu'il analyse, ce qu'il lui faut, ce que signifient des résultats vides",
            "intro": ("[[ip.nav.radar]] rassemble ce que vos concurrents diffusent en ce moment, regroupe leurs messages "
                      "en angles et montre quels angles ils occupent et lesquels sont ouverts pour vous."),
            "steps": [
                ("Ce qu'il analyse : la Meta Ad Library (chaque annonce active d'une Page Facebook, quand la plateforme a "
                 "connecté la bibliothèque) et jusqu'à {radar_sites} sites de concurrents (leurs titres, offres et "
                 "allégations du moment). Une passe IA regroupe ensuite chaque annonce par angle — prix, qualité, "
                 "rapidité, confiance, nouveauté, etc. — et compare ces angles avec vos propres variantes publiées."),
                ("Ce qu'il lui faut : des concurrents dans [[ip.nav.memory]] ([[ip.m.competitors]], « Nom | domaine | "
                 "identifiant de Page Facebook »). Les identifiants de Page (jusqu'à {radar_pages} par analyse) donnent "
                 "l'image la plus complète ; un domaine donne la lecture du site ; le nom seul sert de terme de "
                 "recherche dans la bibliothèque."),
                ("Ouvrez [[ip.nav.radar]], choisissez la marque, réglez [[ip.r.countries]] (les marchés dont vous voulez "
                 "les annonces, en codes UE/UK), éventuellement [[ip.r.terms]] (une catégorie de produit ou une "
                 "allégation à chercher) et laissez [[ip.r.sites]] activé. Appuyez sur [[ip.r.scan]] ; une analyse "
                 "prend environ une minute et ne consomme aucun crédit."),
                ("Lisez le résultat de haut en bas : [[ip.r.gaps]] liste les angles marqués [[ip.s.open]] (personne ne "
                 "les diffuse — votre opportunité) et la matrice montre par angle ce que diffusent les [[ip.r.them]] "
                 "face à ce que diffusez [[ip.r.you]] ([[ip.s.contested]] quand les deux le font). [[ip.r.clusters]] "
                 "montre chaque groupe de messages avec un enseignement et le nombre d'annonces derrière. "
                 "[[ip.r.ads]] montre les annonces elles-mêmes ; [[ip.r.view]] ouvre l'original dans la bibliothèque."),
                ("Agissez : [[ip.r.beat]] sur n'importe quelle annonce concurrente écrit un contre-brief pour votre "
                 "marque (même angle, vos faits, votre voix) ; [[ip.r.generate]] le transforme en variantes dans "
                 "[[nav.studio]]. Prenez d'abord l'angle ouvert, puis battez le plus fort des angles disputés."),
            ],
            "notes": [
                ("Résultats vides ou maigres : [[ip.r.empty]] signifie qu'aucune analyse n'a encore été lancée pour "
                 "cette marque. [[ip.r.addComp]] signifie que la mémoire ne liste aucun concurrent — ajoutez-les "
                 "d'abord. [[ip.r.noLib]] est un état de la plateforme, pas un défaut de votre analyse : seuls les "
                 "sites sont lus tant que l'opérateur n'a pas connecté la bibliothèque. Un concurrent affiché avec une "
                 "ligne d'erreur n'est pas un site public ou a bloqué notre lecteur ; vérifiez le domaine. Aucune "
                 "annonce pour un identifiant de Page signifie généralement que la Page ne diffuse rien en ce moment "
                 "dans les pays choisis — élargissez [[ip.r.countries]] ou ajoutez [[ip.r.terms]]."),
                "Analysez une fois par mois et avant chaque grande campagne. La dernière analyse est conservée par marque ; une nouvelle la remplace.",
            ],
        },
        "markets": {
            "title": "Marchés : des variantes natives pour chaque pays",
            "intro": ("[[ip.nav.markets]] prend une annonce et en fait une version native pour chaque pays où vous "
                      "vendez — transcréée, pas traduite : les tournures, le registre et les références qu'un "
                      "rédacteur local emploierait, le prix au format local, les mentions obligatoires du marché et "
                      "une direction visuelle adaptée aux décors locaux et à la saison."),
            "steps": [
                ("Quand l'utiliser : une campagne diffusée dans plusieurs pays, un lancement calé sur les occasions "
                 "locales, ou une marque qui ne doit sonner traduite nulle part. AdPilot couvre {markets} marchés "
                 "européens en {languages} langues."),
                ("Ouvrez [[ip.nav.markets]], choisissez la marque et appuyez sur [[ip.x.fromLast]] pour partir de la "
                 "dernière annonce générée, ou saisissez vous-même l'annonce de base : [[ip.x.headline]], "
                 "[[ip.x.primary]], [[ip.x.cta]] et [[ip.x.visual]] (l'image que vous avez en tête, en une phrase)."),
                ("[[ip.x.price]] et [[ip.x.currency]] : saisissez le prix une fois ; chaque variante l'affiche au format "
                 "local, dans cette même devise. Rien n'est converti, indiquez donc le prix que vous pratiquez "
                 "réellement là-bas."),
                ("Choisissez [[ip.x.markets]] (10 au plus) et appuyez sur [[ip.x.go]]. Chaque marché revient avec son "
                 "texte, [[ip.x.holidays]] (les prochaines occasions locales qui méritent une publication) et "
                 "[[ip.x.notes]] (ce qu'il faut dire ou éviter là-bas). [[ip.x.gen]] produit les images et le jeu "
                 "complet de variantes pour ce marché dans le style de la marque."),
                ("Dans une campagne : planifiez la période dans [[cp.nav]] avec les mêmes marchés, localisez ici "
                 "l'annonce phare et générez les variantes de marché deux jours avant chaque occasion locale indiquée "
                 "par le planificateur. Publiez-les avec [[pub.schedule]] dans le fuseau horaire du marché."),
            ],
            "notes": [
                ("Les prix et les mentions suivent [[ip.nav.memory]] quand ils y sont définis (marchés, mentions "
                 "obligatoires avec préfixe de pays). Une variante marquée comme non traduite signifie qu'aucun moteur "
                 "de langue n'était disponible pour cette passe ; relancez plus tard ou modifiez le texte à la main."),
                "La localisation est une génération de texte par marché ; les images ne sont facturées que lorsque vous appuyez sur [[ip.x.gen]].",
            ],
        },
        "compliance": {
            "title": "Conformité : étiquettes IA et allégations vérifiées par marché",
            "intro": ("[[ip.nav.compliance]] montre comment votre contenu est marqué comme généré par IA et vérifie un "
                      "texte au regard des règles sur les allégations réglementées d'un marché et d'une catégorie "
                      "avant sa diffusion. Utilisez-la pour chaque annonce en santé, finance, immobilier, alcool, jeux "
                      "d'argent ou crypto, et pour toute annonce qui avance une allégation forte."),
            "steps": [
                ("[[ip.k.c2pa]] : si la plateforme signe vos fichiers avec des informations d'authenticité ou ne les "
                 "marque que dans les métadonnées. Chaque image et vidéo générée porte de toute façon le marqueur IA "
                 "lisible par machine."),
                ("[[ip.k.flags]] : par réseau, si AdPilot active l'étiquette IA propre au réseau via son [[ip.k.api]] "
                 "({ai_label_networks}) ou si le réseau la lit [[ip.k.meta]]. Une étiquette visible dans les légendes "
                 "est votre choix : [[kit.aiLabel]] dans [[nav.brandkit]]."),
                ("[[ip.k.check]] : collez le [[ip.k.text]], choisissez le [[ip.k.market]] et la [[ip.k.lang]], cochez "
                 "les catégories concernées et appuyez sur le bouton. Les problèmes reviennent avec une gravité et la "
                 "règle sur laquelle ils reposent ; [[ip.k.blocked]] signifie que la catégorie ne peut pas du tout "
                 "être promue sur ce marché."),
                ("[[ip.k.fixed]] est le même texte avec les mentions obligatoires ajoutées et les allégations risquées "
                 "atténuées — [[ip.k.copy]] dans l'annonce, ou gardez votre formulation et ajoutez ce que demandent "
                 "les problèmes signalés."),
                ("Dans une campagne : définissez une fois [[ip.m.regulated]] et les mentions dans [[ip.nav.memory]], "
                 "pour que chaque génération les porte déjà ; puis lancez la vérification sur le texte final de chaque "
                 "marché avant de publier, et conservez le résultat avec l'approbation du client."),
            ],
            "notes": [
                ("Les jeux de règles sont un filet de sécurité, pas un conseil juridique : ils encodent des règles "
                 "connues au niveau de l'UE et national et les politiques des réseaux, et les règles nationales "
                 "changent. La ligne [[ip.c.policy]] du score créatif donne un premier avertissement sur chaque "
                 "annonce, et le bouclier refuse un prompt de remix ou de mascotte qui enfreint les règles de la marque "
                 "avant qu'aucun crédit ne bouge."),
            ],
        },
        "agent": {
            "title": "L’Agent : interrogez le conseil de spécialistes depuis n’importe quelle vue",
            "intro": ("[[ag2.nav]] est le panneau latéral à droite de chaque vue (le bouton de la barre du haut, ou "
                      "Alt+A). Il répond aux questions sur la marque, la campagne ou la création sélectionnée avec le "
                      "même conseil de spécialistes qui écrit vos publicités, et répond par des cartes : un texte, une "
                      "liste, un brouillon à copier ou une note qui vous dit où regarder."),
            "steps": [
                ("Ouvrez [[ag2.nav]]. Les puces [[ag2.ctx]] montrent ce que voit l’Agent : la vue où vous êtes, la "
                 "marque et l’objet sélectionné (une création dans l’éditeur, un créneau du plan, une publication). "
                 "Retirez une puce pour laisser cette partie de côté ; l’Agent ne lit jamais ce que vous n’avez pas "
                 "ouvert. La puce de sélection indique « [[ag2.ctx.none]] » tant que vous n’avez rien choisi dans une vue ; "
                 "survolez-la pour l’explication. À chaque message, l’Agent reçoit aussi ce qu’AdPilot sait déjà de la "
                 "marque : la lecture du site avec ses produits et ses prix, le kit de marque, les marchés, le dernier "
                 "balayage du radar et la mémoire de marque, de sorte qu’il ne vous les redemande jamais. Quand un élément "
                 "manque, il nomme la vue qui le recueille et répond avec le reste. Le propriétaire de la plateforme voit "
                 "la raison sous une réponse qui a échoué ; les autres seulement le message indiquant que rien n’a été "
                 "facturé."),
                ("Écrivez dans [[ag2.ask]] dans la langue de votre choix et appuyez sur [[ag2.send]] (Entrée). Tapez / "
                 "pour choisir une compétence : [[ag2.skill.market]], [[ag2.skill.competitors]], [[ag2.skill.audience]] "
                 "et [[ag2.skill.copy]] dans tous les forfaits, [[ag2.skill.analysis]] et [[ag2.skill.virality]] à partir "
                 "de Creator ; sans compétence, l’Agent la choisit d’après votre message. Tapez @ pour désigner un produit "
                 "de la mémoire de marque ou la sélection."),
                ("Le premier message démarre une conversation. [[ag2.chats]] liste les conversations de la marque ; "
                 "[[ag2.chats.new]] en démarre une autre et [[ag2.chats.del]] en supprime une. Les échanges plus anciens "
                 "sont résumés pour qu’une longue conversation garde l’essentiel."),
                ("Certaines compétences proposent aussi des actions, pas seulement des mots : [[ag2.skill.variator]] et "
                 "[[ag2.skill.recreate]] offrent une nouvelle image à partir de la photo de la création sélectionnée, "
                 "[[ag2.skill.brief]] un plan sur 30 jours de l’équipe de planification ou un aperçu d’un plan gouverné. Une carte "
                 "d’action affiche d’abord l’estimation en crédits (le prix normal de la vue, rien de plus pour l’Agent) ; "
                 "[[ag2.act.run]] vous demande de confirmer un coût avant tout démarrage, et le résultat s’ouvre dans sa propre vue. "
                 "La publication ne part jamais d’une carte : le plan est seulement prévisualisé et le Calendrier avec votre "
                 "relecteur l’exécute. En Free, les propositions s’affichent avec le message du forfait."),
                ("Le tableau de bord porte la carte quotidienne de l’Agent, [[ag2.day]] : jusqu’à trois étapes pour la marque "
                 "sélectionnée, lues chaque matin dans le guide de démarrage, le radar des concurrents, le calendrier, le "
                 "scorecard et vos crédits, gratuites dans tous les forfaits. Chaque étape ouvre la vue qui la réalise, "
                 "[[ag2.day.ask]] ouvre le panneau avec la question rédigée, et [[ag2.day.done]] la coche pour tout le "
                 "compte. Dans les forfaits {agent_daily_plans}, le conseil ajoute une note sur le pourquoi de ces étapes "
                 "aujourd’hui, et [[ag2.day.refresh]] refait la carte jusqu’à trois fois par jour."),
                ("Décompte : une réponse Standard coûte un crédit pour {agent_per_credit} échanges, et le compteur sous "
                 "la zone de message indique où vous en êtes dans le bloc en cours. Chaque mois, votre forfait apporte "
                 "des crédits Agent offerts par la maison ({agent_ladder}) ; ils sont utilisés avant vos propres crédits "
                 "et ne se reportent pas."),
                ("[[ag2.tier.maxim]] (le sélecteur [[ag2.tier]], dans les forfaits {agent_maxim_plans}) utilise un "
                 "modèle plus puissant avec des réponses plus longues et coûte un crédit par échange. Réservez-le aux "
                 "décisions qui comptent."),
            ],
            "notes": [
                ("Une réponse qui échoue n’est jamais facturée : l’Agent le dit et le compteur ne bouge pas. Les réponses "
                 "sont des suggestions dans la langue de la marque ; rien n’est publié ni modifié sans vous."),
                ("Espaces de travail utilisant leurs propres clés IA dans un forfait payant : les échanges sont comptés "
                 "mais ne coûtent aucun crédit. [[bill.nav]] affiche les crédits offerts utilisés cette période à côté "
                 "des autres compteurs."),
            ],
        },
        "settings": {
            "title": "Les paramètres, panneau par panneau",
            "intro": ("[[nav.settings]] contient tout ce qui concerne l'espace de travail plutôt qu'une campagne. Les "
                      "panneaux que vous ne pouvez pas modifier sont grisés avec la note [[set.ownerOnly]] : demandez "
                      "au propriétaire, ou demandez l'autorisation."),
            "steps": [
                ("[[set.team]] : qui travaille ici et ce que chacun peut faire (voir le guide de l'équipe). "
                 "[[set.plan]] : l'offre, les crédits consommés sur la période et les publications restantes — les "
                 "mêmes chiffres que [[bill.nav]], en un coup d'œil."),
                ("[[set.engines]] : le moteur pour [[set.image]] et [[set.video]], et [[set.yourKeys]] sur les offres "
                 "qui acceptent vos propres clés — les images, la voix off et la vidéo peuvent tourner sur la clé de "
                 "votre propre compte au lieu des crédits, dans la limite mensuelle de l'offre pour les clés propres."),
                ("[[set.biz]] : raison sociale, adresse, contact, numéro de TVA et pages de politiques — ce que Meta, "
                 "TikTok et LinkedIn demandent quand vous enregistrez et vérifiez la marque. Récupérés sur le site de la "
                 "marque ; corrigez-les une fois."),
                ("[[pub.connections]] : Pages Facebook et comptes Instagram, les marques que chacun sert et celui par "
                 "défaut. [[net.title]] : LinkedIn, TikTok, X, Pinterest, YouTube, Threads, Google Business Profile, "
                 "Reddit et Snapchat. [[intel.engines]] : les modèles d'image utilisés et la consommation IA de la "
                 "période."),
                ("[[ag.adAccounts]], [[ag.whitelabel]] et [[ag.apiKeys]] (offres Agency) : le compte publicitaire Meta "
                 "et ses plafonds de dépenses, votre nom et vos couleurs sur la page de validation du client, et les "
                 "clés pour l'API et MCP."),
                ("[[ops.security]] : mot de passe, connexion à deux facteurs et déconnexion partout. [[ops.invites]] : "
                 "invitations par e-mail. [[ops.data]] (propriétaire) : exporter tout en ZIP, ou supprimer l'espace de "
                 "travail."),
                ("Dans le menu du compte (votre nom, en haut à droite) : [[theme.title]] — [[theme.dusk]] ou "
                 "[[theme.day]] — et [[lang.label]] pour la langue du studio, tous deux enregistrés dans ce navigateur "
                 "seulement."),
            ],
            "notes": [
                ("Connexions, moteurs et clés sont réservés au propriétaire ; un membre voit les panneaux mais ne peut "
                 "pas les modifier. Les clés sont stockées chiffrées et affichées seulement comme définies ou non."),
            ],
        },
        "quality": {
            "title": "Prompts et qualité : quoi écrire, et 720p ou 4K",
            "intro": ("Deux choses décident de la qualité d'une image ou d'une vidéo générée : ce que vous écrivez, et "
                      "le niveau de qualité que vous choisissez. Ce guide donne une recette de prompt pour chaque "
                      "endroit où vous pouvez en écrire un, et une comparaison simple des niveaux vidéo."),
            "steps": [
                ("La recette de tout prompt d'image : sujet + décor + lumière + ambiance + ce qui ne doit pas "
                 "apparaître. « Notre chaussure de trail X2 sur du granit mouillé à l'aube, lumière latérale douce, "
                 "brume dans la vallée, pas de personnes, pas de texte » bat « belle photo de chaussure ». Nommez des "
                 "matières et des couleurs réelles ; les couleurs et les notes de style de la marque sont ajoutées "
                 "pour vous."),
                ("Où écrire des prompts d'image : [[ed.bgPrompt]] dans l'éditeur ([[ed.bgGenerate]] produit un fond "
                 "sans texte pour que vos calques restent nets, {img_std} crédit) ; [[px.custom]] dans [[px.nav]] pour "
                 "une scène autour du produit réel (une phrase de décor et de lumière ; le produit lui-même est "
                 "conservé) ; la description dans [[rx.tab.static]] pour ce qui doit changer dans une annonce "
                 "existante."),
                ("Qualité des images : les annonces dans [[nav.studio]] et les fonds sont produits en qualité standard "
                 "({img_std} crédit chacun). [[px.nav]] propose [[px.qLow]] pour explorer à bas coût et [[px.qHigh]] "
                 "({img_prem} crédits) pour les prises que vous publierez vraiment. Choisissez premium pour les gros "
                 "plans, la peau, le tissu, le métal et tout ce qui comporte du petit texte ou des bords fins."),
                ("Brief vidéo ([[vx.brief]]) : l'offre, la phrase qui doit être dite, l'ambiance et qui apparaît — "
                 "« Soldes de printemps, 20 % sur toutes les chaussures de running jusqu'à dimanche ; doit dire “retours "
                 "gratuits” ; énergique, course matinale en ville, un seul coureur, aucun logo d'autres marques ». "
                 "Puis, dans le storyboard ([[vx.direct]]), affinez chaque scène : [[vx.vo]] est ce qui est dit, "
                 "[[vx.prompt]] ce qui est vu — un plan, une action, le mouvement de caméra nommé (« lent travelling "
                 "avant », « suivi caméra à l'épaule »)."),
                ("Présentateur et casting : [[vx.pr.direction]] est le jeu (« chaleureux, assuré, léger sourire »), "
                 "[[vx.cast.brief]] la personne (« une femme d'une trentaine d'années, cheveux courts et foncés, "
                 "chemise en lin »). Écrivez le script comme du langage parlé, une idée par phrase, 20 à 25 mots par "
                 "10 secondes."),
                ("Qualité vidéo ([[vx.quality]]), par tranche de {block_s} secondes entamée : motion design "
                 "{w_motion} crédits (images et texte de la marque, sans séquences IA), brouillon {w_draft}, standard "
                 "{w_standard} ({res_std}), premium {w_premium} ({res_prem}) et 4K {w_4k} ({res_4k}). Choisissez avec "
                 "le tableau ci-dessous ; le storyboard affiche le coût exact avant que [[vx.render]] ne facture quoi "
                 "que ce soit."),
                ("Quel que soit le niveau : générez trois variantes, notez-les ([[ip.scoreTitle]], [[ip.fixes]]), "
                 "publiez la meilleure et laissez la marque apprendre de vos approbations. Aucun réglage de qualité ne "
                 "sauve un prompt vague ; un prompt précis rend bien même en standard."),
            ],
            "table": {
                "caption": "Standard ({res_std}) comparé à 4K",
                "head": ["", "Standard · {res_std}", "4K"],
                "rows": [
                    ["Crédits par tranche de {block_s} secondes entamée", "{w_standard}", "{w_4k}"],
                    ["Rend bien sur", "Téléphones : fil, stories, reels, TikTok ; la plupart des publicités sociales payantes",
                     "Grands écrans : YouTube, TV connectées, écrans en magasin, sites web, présentations"],
                    ["À choisir pour", ("Publications organiques quotidiennes, tests d'accroches et d'offres, brouillons "
                                        "à montrer à un client, tout ce qui a une vie courte"),
                     ("Spots phares, lancements, campagnes payantes de longue durée, gros plans sur le détail du produit, "
                      "séquences que vous monterez dans d'autres vidéos")],
                    ["Temps de rendu", "Quelques minutes", "Nettement plus long ; lancez le rendu une fois le storyboard définitif"],
                    ["Les mêmes crédits achètent", "Environ {ratio4k} fois plus de séquences",
                     "Un spot que vous pouvez aussi livrer réduit pour chaque emplacement"],
                ],
            },
            "notes": [
                ("Premium ({res_prem}, {w_premium} crédits) se situe entre les deux : le choix pour le social payant "
                 "quand le téléphone est l'écran principal mais que le produit a besoin de détail. [[vx.saveRender]] ne "
                 "refait que les plans que vous avez modifiés, au même niveau."),
                ("Chaque niveau porte le marqueur IA lisible par machine, et le niveau ne change jamais l'obligation "
                 "de signaler le contenu IA là où la loi l'exige."),
            ],
        },
    },
}
