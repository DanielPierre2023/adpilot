"""French wording of the legal pages (same structure as en.py)."""

C = {
    "ui": {
        "draft": "Projet — en attente de relecture juridique par un avocat.",
        "toc": "Sommaire", "to_confirm": "à confirmer par l'exploitant", "and": " et ",
        "unlimited": "illimité", "on_request": "sur devis", "once": "{n}, une seule fois",
        "price_fmt": "{net} HT · {gross} TTC, TVA {rate} % ({country})",
        "plans_caption": ("Prix mensuels. TVA affichée pour {country} ; au paiement, la TVA du pays de votre adresse "
                          "de facturation s'applique."),
        "th_plan": "Formule", "th_month": "Facturation mensuelle", "th_year": "Facturation annuelle (par mois)",
        "th_credits": "Crédits par période", "th_publishes": "Publications par période", "th_brands": "Marques",
        "th_seats": "Utilisateurs", "th_byo": "Générations avec vos propres clés par période",
        "th_item": "Article", "th_price": "Prix", "th_billing": "Facturation",
        "billing_once": "paiement unique", "billing_month": "mensuelle, par unité",
        "pack_credits": "{n} crédits", "pack_publishes": "{n} publications",
        "extra_brand": "Marque supplémentaire", "extra_seat": "Utilisateur supplémentaire",
        "th_output": "Résultat", "th_cost": "Crédits",
        "w_image": "Image, {q}", "w_video": "Vidéo, {q}, par tranche de {s} secondes",
        "w_motion": "Motion design (animation de modèle, sans séquence IA), par tranche de {s} secondes",
        "w_copy": "Texte publicitaire",
        "q_standard": "standard", "q_premium": "premium", "q_4k": "4K", "q_draft": "brouillon",
        "q_economy": "économique", "q_look": "look du jumeau (tenue ou décor)",
        "w_broll": "Plan de coupe B-roll dans un clip du jumeau (5 secondes)", "w_avatar": "Images du jumeau (votre visage), {q}, par tranche de {s} secondes",
        "w_speech": "Voix du jumeau, {q}, par 1 000 caractères", "w_clone": "Mise en place de la voix du jumeau, {q} (une seule fois)",
        "q_cartoon": "style dessin animé", "q_remix": "remix d'annonce statique", "q_clone": "clone d'annonce vidéo, 720p",
        "q_clone_hd": "clone d'annonce vidéo, 1080p", "q_restyle": "relooking de votre propre annonce, 720p",
        "q_restyle_hd": "relooking de votre propre annonce, 1080p",
        "w_cast_mascot": "Planche de mascotte de marque (casting, une seule fois)",
        "w_cast_presenter": "Présentateur généré (casting, une seule fois)",
        "th_network": "Réseau", "th_scopes": "Autorisations (scopes OAuth)", "scopes_caption": "Autorisations demandées par réseau",
        "th_provider": "Prestataire", "th_purpose": "Finalité", "th_location": "Lieu",
        "th_safeguard": "Garantie pour les transferts",
        "p_hosting": "Hébergement, diffusion des contenus et protection contre les attaques",
        "p_db": "Base de données et stockage des fichiers du compte", "p_pay": "Paiements, factures et calcul de la TVA",
        "p_mail": "E-mails de service", "p_text": "Textes publicitaires et analyse de sites",
        "p_openai": "Textes publicitaires, images et voix", "p_google": "Textes publicitaires, images et vidéo",
        "p_router": "Acheminement des requêtes de texte vers les modèles d'IA", "p_fal": "Images et vidéo",
        "p_video": "Vidéo", "p_voice": "Voix", "p_image": "Images",
        "loc_us": "États-Unis", "loc_global": "Réseau mondial (société américaine)",
        "loc_stripe": "UE (Irlande) et États-Unis",
        "loc_tbc": "Hors UE (à confirmer)",
        "sg_eu": "Non requise (UE)",
        "sg_dpf": ("Cadre de protection des données UE–États-Unis si le prestataire est certifié, sinon clauses "
                   "contractuelles types"),
        "th_name": "Nom", "th_type": "Type", "th_duration": "Durée", "th_category": "Catégorie",
        "t_cookie": "Cookie", "t_local": "Stockage local", "t_session": "Stockage de session",
        "cat_necessary": "Strictement nécessaire", "cat_functional": "Fonctionnel (vos réglages, sans suivi)",
        "s_session": "Vous maintient connecté (HttpOnly, SameSite=Lax, Secure en HTTPS). Déposé à la connexion.",
        "s_consent": ("Mémorise, pendant l'inscription, que vous avez accepté les conditions et la politique de "
                      "confidentialité, afin que cette acceptation soit enregistrée dans le nouveau compte. Envoyé "
                      "uniquement aux pages d'inscription."),
        "s_ack": "Mémorise que vous avez fermé l'avis relatif aux cookies.",
        "s_locale": "La langue choisie pour l'interface.",
        "s_theme": "L'apparence choisie pour le studio (Crépuscule ou Plein jour).",
        "s_rail": "Si vous gardez le menu latéral du studio déplié avec ses libellés ou replié en icônes.",
        "s_panel": "Si vous avez laissé le panneau latéral de l’Agent ouvert ou fermé.",
        "s_panel_w": "La largeur que vous avez donnée au panneau latéral de l’Agent sur un écran d’ordinateur.",
        "s_brand": "La marque sur laquelle vous avez travaillé en dernier dans le studio.",
        "s_ob": "Le fait que vous ayez suivi ou passé la présentation du studio.",
        "s_dash_stars": "Les campagnes que vous avez marquées d'une étoile sur le tableau de bord. Une liste par utilisateur connecté, nommée d'après l'identifiant interne du compte (jamais votre e-mail).",
        "s_dash_pins": "Les activités que vous avez épinglées sur le tableau de bord. Une liste par utilisateur connecté, nommée d'après l'identifiant interne du compte (jamais votre e-mail).",
        "s_rlang": "La langue d'une page de relecture partagée.",
        "s_twin_selection": "Identifiants du jumeau et du script sélectionnés pour reprendre après actualisation de cet onglet.",
        "s_rname": "Le nom que vous saisissez sur une page de relecture partagée.",
        "s_rtoken": "La clé d'accès d'un lien de relecture, tant que la page est ouverte.",
        "d_days": "{n} jours", "d_minutes": "{n} minutes",
        "d_until_clear": "Jusqu'à ce que vous effaciez les données du navigateur",
        "d_tab": "Jusqu'à la fermeture de l'onglet",
        "media_keep": "conservés jusqu'à ce que vous les supprimiez ou supprimiez le compte",
        "media_days": "supprimés automatiquement {n} jours après leur création, ou plus tôt si vous les supprimez",
        "overage_on": ("L'utilisation au-delà de votre quota n'est facturée que si le titulaire du compte active les "
                       "dépassements dans Facturation, avec un plafond de dépenses mensuel compris entre {min} € et "
                       "{max} € ; les prix unitaires y sont affichés avant l'activation. Par défaut, les dépassements "
                       "sont désactivés."),
        "overage_off": ("L'utilisation au-delà de votre quota n'est jamais facturée automatiquement : une fois le "
                        "quota épuisé, vous pouvez acheter un pack ou changer de formule."),
        "dsa_langs": "anglais et grec",
    },
    "legal": {
        "intro": [("company",)],
        "sections": [
            ("contact", "Contact", [
                ("E-mail : {email}. Les messages sont lus et traités par des personnes, et pas uniquement par des "
                 "systèmes automatisés."),
                "Siège social : {office}.",
            ]),
            ("dsa", "Points de contact au titre du règlement sur les services numériques", [
                ("Pour les autorités des États membres, la Commission européenne et le Comité européen des services "
                 "numériques (article 11 du règlement (UE) 2022/2065), ainsi que pour les utilisateurs du service "
                 "(article 12) : {email}. Langues : {dsa_langs}."),
                "Pour signaler un contenu que vous estimez illicite, utilisez le formulaire disponible sur {report}.",
            ]),
            ("disputes", "Réclamations des consommateurs et règlement des litiges", [
                ("Les réclamations peuvent être adressées à {email}. Nous ne sommes pas tenus de participer à une "
                 "procédure devant une entité de règlement extrajudiciaire des litiges et ne nous y sommes pas "
                 "engagés ; si nous ne parvenons pas à résoudre une réclamation, nous vous indiquons par écrit "
                 "l'entité compétente et si nous y participerons. La plateforme européenne de règlement en ligne des "
                 "litiges a été fermée le 20 juillet 2025."),
            ]),
            ("documents", "Documents juridiques", [
                ("ul", ["{terms}", "{privacy}", "{cookies}", "{accessibility}", "{withdraw}", "{report}"]),
            ]),
        ],
        "numbered": False,
    },
    "terms": {
        "meta": "Version {terms_version}",
        "sections": [
            ("parties", "Qui nous sommes et à qui s'appliquent ces conditions", [
                ("Les présentes conditions générales constituent le contrat entre {name}, {legal_form}, numéro "
                 "d'immatriculation {reg}, numéro de TVA {vat}, siège social : {office} (« nous »), et vous, la "
                 "personne ou l'entreprise qui crée un compte AdPilot (« vous »). Contact : {email}."),
                ("Vous êtes consommateur si vous êtes une personne physique utilisant AdPilot à des fins qui "
                 "n'entrent pas dans le cadre de votre activité commerciale, industrielle, artisanale ou libérale. "
                 "Certaines sections accordent aux consommateurs des droits supplémentaires. Rien dans ces conditions "
                 "ne limite les droits que vous confère le droit impératif de la consommation."),
                ("Le contrat peut être conclu en anglais, roumain, grec, français ou allemand ; toutes les versions "
                 "ont le même contenu. La version que vous avez acceptée est enregistrée dans votre compte ; cette "
                 "page présente toujours la version en vigueur, que vous pouvez enregistrer ou imprimer."),
            ]),
            ("service", "Le service", [
                ("AdPilot est un studio publicitaire en ligne. Vous ajoutez une marque à partir de son site ; "
                 "AdPilot analyse le site et génère des textes publicitaires, des images et des vidéos à l'aide de "
                 "modèles d'IA, vous permet de modifier les résultats et de les télécharger ou de les publier et "
                 "programmer sur les comptes de réseaux sociaux que vous connectez."),
                ("AdPilot est un service numérique fourni de manière continue pendant la durée de votre formule. "
                 "Nous pouvons améliorer ou modifier des fonctionnalités. Nous conservons les caractéristiques "
                 "principales d'une formule payante pendant la période payée et annonçons à l'avance les "
                 "modifications qui vous sont défavorables (section « Modification des présentes conditions »)."),
            ]),
            ("account", "Conclusion du contrat et votre compte", [
                ("ul", [
                    ("Pour ouvrir un compte, vous saisissez votre adresse e-mail et un mot de passe et acceptez les "
                     "présentes conditions ainsi que {privacy}. Avant l'envoi, vous pouvez corriger vos données dans "
                     "le formulaire. Le contrat gratuit est conclu à la création du compte."),
                    ("Pour acheter une formule ou un pack, vous le choisissez dans Facturation, dans le {studio}. Vous "
                     "êtes redirigé vers la page de paiement de notre prestataire Stripe, où vous voyez le prix total "
                     "TTC, pouvez corriger vos données et confirmez avec le bouton de paiement. Le contrat payant est "
                     "conclu lorsque le paiement est confirmé. Nous vous envoyons ensuite un e-mail contenant les "
                     "détails du contrat, les présentes conditions et les informations sur la rétractation."),
                    ("Vous devez avoir au moins 18 ans. Si vous agissez pour une entreprise, vous confirmez être "
                     "habilité à l'engager."),
                    ("Gardez vos identifiants secrets. Le titulaire du compte gère les membres et leurs droits, les "
                     "comptes sociaux connectés, la facturation et les données du compte."),
                ]),
            ]),
            ("plans", "Formules, crédits et publications", [
                "Les formules et leur contenu :",
                ("plans",),
                ("ul", [
                    ("Les crédits paient la génération auprès de nos prestataires d'IA. Chaque formule comprend des "
                     "crédits et des publications (publications effectivement mises en ligne sur un réseau) pour "
                     "chaque période de facturation. La formule Free comprend {free_credits} crédits une seule fois "
                     "et {free_publishes} publications par période ; ses images portent un filigrane."),
                    ("Le quota inclus est renouvelé au début de chaque période de facturation. Les crédits et "
                     "publications inclus non utilisés ne sont pas reportés."),
                    ("Les crédits et publications achetés en packs s'ajoutent à votre compte, sont utilisés après le "
                     "quota inclus, ne sont pas remis à zéro au renouvellement et restent disponibles tant que le "
                     "compte existe."),
                    "{overage}",
                ]),
                "Crédits consommés par résultat :",
                ("weights",),
                "Packs et options :",
                ("packs",),
            ]),
            ("prices", "Prix, TVA et paiement", [
                ("Nos prix sont fixés hors TVA. Les consommateurs de l'UE paient la TVA de leur pays de résidence ; "
                 "le total TTC est affiché sur la page de paiement avant le paiement ainsi que sur la facture. Les "
                 "clients professionnels disposant d'un numéro de TVA valide d'un autre État membre de l'UE sont "
                 "facturés sans TVA, selon le mécanisme d'autoliquidation. La TVA est calculée par Stripe Tax à "
                 "partir de votre adresse de facturation et de votre numéro de TVA."),
                ("Les tableaux de cette section indiquent le prix HT et, pour le pays détecté à partir de votre "
                 "connexion, le prix TTC. Le montant affiché sur la page de paiement est celui que vous payez."),
                ("Le paiement s'effectue via Stripe, par carte ou par un autre moyen proposé sur la page de "
                 "paiement. Vos données de carte sont transmises directement à Stripe et n'atteignent jamais nos "
                 "serveurs. Les factures sont disponibles dans Facturation."),
            ]),
            ("renewal", "Durée, renouvellement, période d'essai et résiliation", [
                ("ul", [
                    ("Les formules durent un mois ou un an, selon votre choix, et sont renouvelées automatiquement "
                     "pour la même durée, au prix alors en vigueur, jusqu'à leur résiliation. Nous annonçons toute "
                     "modification de prix au moins 30 jours avant le renouvellement auquel elle s'applique."),
                    ("Vous pouvez résilier à tout moment dans Facturation, avec le bouton « Résilier "
                     "l'abonnement » (portail client Stripe). La formule prend alors fin à l'issue de la période "
                     "payée : vous conservez l'accès jusque-là et n'êtes plus débité. Le compte continue ensuite "
                     "avec la formule Free."),
                    ("Les formules {trial_plans} peuvent être essayées gratuitement pendant {trial_days} jours, une "
                     "seule fois par compte. Vous enregistrez un moyen de paiement au départ ; le premier paiement "
                     "est prélevé à la fin de l'essai, sauf résiliation préalable. Si aucun moyen de paiement n'est "
                     "enregistré à la fin, l'essai se termine sans frais."),
                    ("Vous pouvez changer de formule dans le portail client. Avant votre confirmation, le portail "
                     "indique la différence de prix et la date d'effet du changement."),
                ]),
            ]),
            ("withdrawal", "Droit de rétractation des consommateurs", [
                ("Si vous êtes consommateur, vous pouvez vous rétracter d'un contrat payant dans un délai de "
                 "14 jours, sans avoir à motiver votre décision. Vous pouvez le faire en ligne avec la fonction "
                 "« {withdraw} » (en bas de chaque page et dans Facturation dans le studio, confirmée par le bouton "
                 "« {confirm_label} »), avec le modèle de formulaire ci-dessous ou par toute autre déclaration "
                 "dénuée d'ambiguïté envoyée à {email}."),
                ("AdPilot est un service numérique. Le fait que le service commence pendant le délai de rétractation "
                 "ne vous fait pas perdre votre droit de rétractation. Si vous vous rétractez après nous avoir "
                 "demandé de commencer, vous ne payez que la part du service fournie jusqu'à ce que vous nous ayez "
                 "informés, proportionnellement au prix total : pour un abonnement, la part écoulée de la période "
                 "payée ou, si elle est plus élevée, la part des crédits inclus de la période que vous aviez "
                 "utilisée au moment de la rétractation ; pour un pack, la part des crédits ou publications déjà utilisée. Nous vous remboursons le "
                 "reste (articles 14, paragraphe 3, et 16, point a), de la directive 2011/83/UE, tels que précisés "
                 "par la Cour de justice de l'Union européenne dans l'affaire C-234/25)."),
                ("withdrawal",),
                ("La rétractation met fin au contrat concerné : un abonnement est résilié immédiatement et le compte "
                 "continue avec la formule Free ; pour un pack, les unités non utilisées sont retirées du compte."),
            ]),
            ("own-keys", "Vos propres clés de prestataires d'IA", [
                ("Dans les formules qui le permettent, le titulaire du compte peut ajouter des clés API de ses propres "
                 "comptes auprès de prestataires d'IA. Les générations effectuées avec vos clés ne consomment pas de "
                 "crédits, dans la limite par période de la formule indiquée ci-dessus ; les publications restent "
                 "décomptées de votre quota de publications."),
                ("Vous contractez directement avec ce prestataire, lui payez ses tarifs et êtes responsable du respect "
                 "de ses conditions. Nous stockons les clés de manière chiffrée, ne les utilisons que pour vos "
                 "requêtes et ne les affichons plus jamais en entier."),
            ]),
            ("social", "Comptes sociaux connectés", [
                ("Lorsque vous connectez un réseau social (par exemple Facebook, Instagram, Threads, LinkedIn, "
                 "TikTok, YouTube, Pinterest, X, Reddit, Snapchat ou Google Business Profile), vous autorisez "
                 "AdPilot à publier au nom des comptes sélectionnés, conformément aux conditions de ce réseau. Vous "
                 "pouvez vous déconnecter à tout moment. Les réseaux peuvent limiter, examiner ou refuser des "
                 "publications ; nous ne pouvons pas garantir qu'un réseau accepte ou conserve une publication."),
            ]),
            ("acceptable-use", "Utilisation acceptable, modération et réclamations", [
                ("Vous ne pouvez pas utiliser AdPilot pour des contenus ou publicités illicites ou portant atteinte "
                 "aux droits d'autrui — par exemple publicité trompeuse ou agressive, allégations illicites en "
                 "matière de santé, de finance ou de jeux d'argent, discours de haine illicite, contenus sexualisant "
                 "des mineurs, atteintes au droit d'auteur, aux marques, aux droits de la personnalité ou à la "
                 "protection des données — ni pour du spam, des logiciels malveillants ou des tentatives de "
                 "compromettre, surcharger ou décompiler le service ou d'accéder aux données d'un autre compte."),
                ("Comment nous modérons les contenus (article 14 du règlement sur les services numériques) : nous ne "
                 "vérifions pas les contenus avant leur publication. Des contrôles automatisés s'exécutent lors de "
                 "la génération : les contrôles de conformité signalent les allégations réglementées (par exemple "
                 "santé, finance, immobilier, alcool, jeux d'argent et crypto-actifs) et ajoutent les mentions que "
                 "vous configurez ou que la loi impose, et un score de qualité évalue chaque création. Ces contrôles "
                 "vous conseillent ; ils ne suppriment pas de contenu. Les prestataires d'IA peuvent refuser des "
                 "requêtes selon leurs propres politiques d'utilisation."),
                ("Toute personne peut signaler un contenu qu'elle estime illicite au moyen du formulaire disponible "
                 "sur {report}. Nous traitons les notifications sans retard injustifié, avec diligence et de manière "
                 "objective, et informons l'auteur de la notification et l'utilisateur concerné de notre décision. "
                 "Si nous supprimons ou bloquons un contenu, ou suspendons ou fermons un compte, l'utilisateur "
                 "concerné reçoit un exposé des motifs, sauf si la loi l'interdit."),
                ("Nous pouvons suspendre ou fermer un compte qui enfreint gravement ou de manière répétée les "
                 "présentes conditions ou la loi, ou qui ne paie pas — après un avertissement lorsque cela est "
                 "raisonnable, et immédiatement en cas d'urgence, par exemple un risque pour la sécurité ou un "
                 "contenu manifestement illicite."),
                ("Vous pouvez contester une décision de modération ou formuler toute autre réclamation en nous "
                 "écrivant à {email} dans un délai de six mois. Chaque réclamation est examinée par une personne et "
                 "nous vous répondons par écrit."),
            ]),
            ("ai-output", "Résultats générés par l'IA", [
                ("Les résultats sont produits par des modèles d'IA. Ils peuvent être inexacts, ressembler à des "
                 "contenus créés pour d'autres ou ne pas convenir à votre objectif. Vérifiez chaque création avant "
                 "de l'utiliser. Vous êtes responsable de ce que vous publiez, y compris du respect du droit de la "
                 "publicité et des règles de chaque réseau."),
                ("Les créations visuelles qu'AdPilot compose à partir d'images générées par l'IA portent des "
                 "marquages lisibles par machine qui les identifient comme générées par l'IA (métadonnées IPTC sur "
                 "le type de source numérique et, lorsqu'elles sont activées, Content Credentials C2PA), et lorsque "
                 "nous publions pour vous, nous activons les mentions de contenu IA des réseaux. Ne supprimez pas "
                 "ces marquages."),
                ("Si vous publiez des images, des contenus audio ou vidéo qui ressemblent à des personnes, objets, "
                 "lieux ou événements réels et pourraient sembler faussement authentiques (« deepfakes »), vous "
                 "devez indiquer qu'ils ont été générés ou manipulés artificiellement (article 50, paragraphe 4, du "
                 "règlement (UE) 2024/1689 sur l'intelligence artificielle). Il en va de même pour les textes générés "
                 "par l'IA publiés dans le but d'informer le public sur des questions d'intérêt public, sauf si une "
                 "personne les a relus et en assume la responsabilité éditoriale."),
                "AdPilot n'entraîne pas de modèles d'IA sur vos contenus.",
            ]),
            ("content", "Vos contenus, propriété intellectuelle et licence", [
                ("Vous conservez tous les droits sur les éléments que vous fournissez (logos, images, textes, contenu "
                 "du site). Pendant la durée du contrat, vous nous accordez une licence non exclusive pour les "
                 "héberger, les traiter, les transmettre et générer des résultats à partir de ceux-ci, uniquement "
                 "afin de vous fournir le service."),
                ("Entre vous et nous, les résultats générés pour vous vous appartiennent : dans la mesure où nous "
                 "détenons des droits sur ceux-ci, nous vous accordons une licence mondiale, perpétuelle et illimitée "
                 "pour les utiliser, les modifier et les publier, y compris à des fins commerciales. La protection "
                 "des résultats d'IA par le droit d'auteur dépend du droit applicable ; nous ne la garantissons pas, "
                 "pas plus que l'absence de droits de tiers — vérifiez les résultats qui ressemblent à des marques, "
                 "œuvres ou personnes existantes."),
                ("Vous confirmez détenir les droits sur tout ce que vous importez ou nous demandez d'utiliser. Notre "
                 "logiciel, le studio et notre marque restent les nôtres."),
            ]),
            ("export", "Exportation des données et changement de fournisseur", [
                ("Les titulaires de compte peuvent exporter à tout moment et gratuitement les données de leur "
                 "compte : une archive ZIP contenant un fichier JSON structuré (data.json) avec l'espace de travail, "
                 "les marques, les campagnes, les ensembles d'annonces, les utilisateurs et les autres "
                 "enregistrements, ainsi que les fichiers médias dans leurs formats (images PNG, vidéos MP4). Les "
                 "secrets tels que les jetons sociaux, les clés API et les secrets d'authentification à deux facteurs "
                 "ne sont pas exportés. Si un compte contient plus de {max_media} fichiers médias ou "
                 "{max_media_gb} Go, l'archive le précise et nous fournissons le reste sur demande à {email}."),
                ("Nous ne facturons aucuns frais de changement de fournisseur ni de sortie (règlement (UE) 2023/2854 "
                 "sur les données). La fin d'une formule payante ne supprime rien : le compte continue avec la "
                 "formule Free et les données restent disponibles à l'exportation jusqu'à la suppression du compte. "
                 "Lorsque le titulaire supprime le compte, ses données sont effacées (voir {privacy}). Sur demande, "
                 "nous vous aidons à transférer les données exportables vers un autre fournisseur."),
            ]),
            ("liability", "Responsabilité", [
                ("Nous sommes responsables sans limitation en cas de faute intentionnelle ou lourde, d'atteinte à la "
                 "vie, à l'intégrité physique ou à la santé, et partout où le droit impératif, y compris le droit de "
                 "la responsabilité du fait des produits, le prévoit."),
                ("En cas de faute légère, nous ne sommes responsables que de la violation d'obligations contractuelles "
                 "essentielles — celles qui rendent possible la bonne exécution du contrat et sur lesquelles vous "
                 "pouvez compter — et uniquement pour le dommage typique, prévisible lors de la conclusion du contrat. "
                 "À l'égard des clients professionnels, cette responsabilité est en outre limitée, par année "
                 "contractuelle, aux montants payés au cours des douze mois précédant l'événement."),
                ("Nous visons une disponibilité élevée mais ne pouvons garantir un service ininterrompu ; la "
                 "maintenance et les incidents chez les prestataires d'hébergement, d'IA ou les réseaux peuvent "
                 "provoquer des interruptions."),
                ("Les consommateurs conservent tous leurs droits légaux lorsque le service numérique n'est pas "
                 "conforme au contrat, notamment la mise en conformité, la réduction du prix ou la résolution du "
                 "contrat (directive (UE) 2019/770)."),
            ]),
            ("law", "Droit applicable et juridiction compétente", [
                ("Les présentes conditions sont régies par le droit de la République de Chypre, à l'exclusion de ses "
                 "règles de conflit de lois et de la Convention des Nations unies sur les contrats de vente "
                 "internationale de marchandises. Si vous êtes un consommateur résidant dans un autre pays, vous "
                 "conservez la protection des dispositions impératives du droit de votre pays de résidence (article 6 "
                 "du règlement (CE) n° 593/2008, Rome I)."),
                ("Les consommateurs peuvent agir devant les juridictions de leur pays de résidence ou de Chypre ; "
                 "nous ne pouvons agir contre un consommateur que devant les juridictions de son pays de résidence "
                 "(articles 17 et 18 du règlement (UE) n° 1215/2012, Bruxelles I bis). Pour les clients "
                 "professionnels, les juridictions de la République de Chypre sont exclusivement compétentes."),
            ]),
            ("complaints", "Réclamations et règlement extrajudiciaire des litiges", [
                "Veuillez adresser vos réclamations à {email}. Nous en accusons réception et répondons par écrit.",
                ("Nous ne sommes pas tenus de participer à une procédure devant une entité de règlement "
                 "extrajudiciaire des litiges et ne nous y sommes pas engagés. Si nous ne parvenons pas à résoudre "
                 "une réclamation ensemble, nous vous indiquons sur un support durable l'entité compétente et si "
                 "nous y participerons. La plateforme européenne de règlement en ligne des litiges a été fermée le "
                 "20 juillet 2025."),
            ]),
            ("changes", "Modification des présentes conditions", [
                ("Nous pouvons modifier les présentes conditions pour des raisons valables, telles que de nouvelles "
                 "exigences légales, de nouvelles fonctionnalités ou des besoins de sécurité. Nous informons les "
                 "titulaires de compte par e-mail au moins 30 jours avant l'entrée en vigueur d'une modification et "
                 "la décrivons. Si vous n'êtes pas d'accord, vous pouvez résilier avant qu'elle ne s'applique ; les "
                 "périodes payées déjà commencées se poursuivent selon les conditions antérieures."),
            ]),
            ("final", "Dispositions finales", [
                ("Si une disposition des présentes conditions est invalide, les autres restent en vigueur. Nos "
                 "coordonnées figurent sur la page {legal}."),
            ]),
        ],
    },
    "privacy": {
        "meta": "Version {privacy_version}",
        "sections": [
            ("controller", "Responsable du traitement et coordonnées", [
                ("{name}, {legal_form}, numéro d'immatriculation {reg}, siège social : {office}, est responsable du "
                 "traitement des données à caractère personnel décrites dans la présente politique. Pour toute "
                 "question relative à la protection des données, y compris l'exercice de vos droits, écrivez-nous "
                 "à {email}."),
            ]),
            ("data", "Données que nous traitons", [
                ("ul", [
                    ("Données de compte : adresse e-mail, nom si vous l'indiquez, empreinte salée du mot de passe, "
                     "compte, rôle et droits, preuve de votre acceptation des conditions et de la présente "
                     "politique, ainsi que les paramètres d'authentification à deux facteurs si vous l'activez."),
                    ("Données de marque et contenus : les sites que vous ajoutez, les informations de marque qui en "
                     "sont extraites, les éléments importés et les textes, images et vidéos que vous générez, "
                     "modifiez, programmez ou publiez."),
                    ("Comptes sociaux connectés : les jetons d'accès et identifiants que le réseau nous transmet lors "
                     "de la connexion (détails pour Facebook et Instagram ci-dessous)."),
                    ("Données de facturation : formule, statut de l'abonnement, factures, paiements, remboursements "
                     "et numéro de TVA si vous l'indiquez. Les données de carte sont traitées par Stripe et "
                     "n'atteignent jamais nos serveurs."),
                    ("Communications : les e-mails que vous nous envoyez, les déclarations de rétractation, les "
                     "notifications de contenus illicites et les réclamations, avec leur date et heure."),
                    ("Données techniques : adresse IP, type de navigateur et journaux des requêtes (méthode, chemin, "
                     "statut et durée — jamais les paramètres d'URL), utilisés pour la sécurité, la limitation du "
                     "débit et le dépannage."),
                    ("Liens de relecture : le nom qu'un relecteur saisit sur une page de relecture partagée et ses "
                     "commentaires."),
                ]),
            ]),
            ("purposes", "Finalités et bases juridiques", [
                ("ul", [
                    ("Fourniture du service et du compte et exécution du contrat, y compris les e-mails de service "
                     "tels que confirmations, codes de vérification et avis relatifs à l'essai ou aux paiements — "
                     "article 6, paragraphe 1, point b), du RGPD (contrat)."),
                    ("Paiements, factures, TVA et comptabilité — article 6, paragraphe 1, points b) et c), du RGPD "
                     "(contrat et obligations légales fiscales et comptables)."),
                    ("Traitement des déclarations de rétractation, des réclamations et des notifications de contenus "
                     "illicites — article 6, paragraphe 1, point c), du RGPD (obligations issues du droit de la "
                     "consommation et du règlement sur les services numériques)."),
                    ("Sécurité, prévention des abus et de la fraude, limitation du débit et journaux — article 6, "
                     "paragraphe 1, point f), du RGPD (notre intérêt légitime à un service sûr et fiable)."),
                    ("Nous n'envoyons pas d'e-mails marketing sans votre consentement (article 6, paragraphe 1, "
                     "point a), du RGPD), que vous pouvez retirer à tout moment."),
                ]),
                ("Une adresse e-mail et un mot de passe sont nécessaires à la conclusion du contrat ; sans eux, nous "
                 "ne pouvons pas fournir le service. Nous ne prenons aucune décision produisant des effets juridiques "
                 "ou vous affectant de manière significative de façon similaire fondée exclusivement sur un "
                 "traitement automatisé."),
            ]),
            ("meta", "Données de Facebook et d'Instagram", [
                ("Lorsque vous connectez Facebook ou Instagram, nous recevons via Facebook Login un jeton d'accès "
                 "pour chaque page Facebook choisie et pour le compte professionnel Instagram associé, les "
                 "identifiants, noms et noms d'utilisateur de la page et du compte Instagram, les autorisations "
                 "accordées et votre identifiant utilisateur Facebook propre à l'application. Nous ne recevons pas "
                 "votre mot de passe Facebook."),
                ("Nous utilisons les jetons uniquement pour ce que vous nous demandez dans AdPilot : lister les pages "
                 "et comptes Instagram au nom desquels vous pouvez publier, publier ou programmer les publications "
                 "que vous créez, lire l'identifiant et le lien de la publication, vérifier la connexion et "
                 "supprimer une publication lorsque vous l'annulez. Nous demandons pages_show_list, "
                 "pages_manage_posts, pages_read_engagement, business_management, instagram_basic et "
                 "instagram_content_publish uniquement à ces fins. Nous ne vendons pas ces données et ne les "
                 "utilisons pas pour des profils publicitaires."),
                ("Les jetons sont chiffrés au repos (AES-256-GCM), ne sont jamais affichés dans le navigateur et ne "
                 "sont jamais écrits dans les journaux."),
            ]),
            ("ads", "Données de publicité payante (Meta Ads)", [
                ("Si le propriétaire du compte connecte un compte publicitaire Meta pour des campagnes payantes (une "
                 "connexion distincte de celle de la publication), nous recevons via Facebook Login un jeton d'accès "
                 "avec les autorisations {ads_scopes}, ainsi que les listes des comptes publicitaires (identifiant, "
                 "nom, devise, statut, fuseau horaire), des pages Facebook (avec leur compte Instagram associé) et des "
                 "pixels auxquels le jeton a accès. Vous choisissez ensuite le compte publicitaire, la page et le "
                 "pixel utilisés par AdPilot."),
                ("Nous utilisons cette connexion uniquement pour ce que vous nous demandez : créer, démarrer, mettre "
                 "en pause et terminer les campagnes que vous lancez depuis AdPilot, dans la limite du budget et du "
                 "plafond de dépenses mensuel que vous fixez. Pour chaque campagne lancée, nous lisons les chiffres "
                 "de Meta par publicité et par jour — impressions, couverture, répétition, clics, dépenses, "
                 "conversions et revenus — pour vous présenter des rapports, mettre les campagnes en pause lorsque "
                 "votre plafond mensuel est atteint et repérer les publicités dont les résultats baissent (lassitude "
                 "publicitaire). Ces chiffres sont des statistiques sur vos campagnes ; nous ne recevons pas de "
                 "données sur les personnes qui ont vu vos publicités."),
                ("Base juridique : article 6, paragraphe 1, point b), du RGPD (le contrat). Le jeton est chiffré au "
                 "repos (AES-256-GCM) et n'est jamais affiché dans le navigateur. La déconnexion du compte "
                 "publicitaire supprime la connexion et son jeton ; les chiffres des campagnes restent dans votre "
                 "compte et sont effacés avec lui."),
            ]),
            ("scopes", "Autorisations demandées à chaque réseau", [
                ("Lorsque vous connectez un réseau, AdPilot ne demande que les autorisations indiquées ici et ne les "
                 "utilise qu'aux fins décrites ci-dessus : lister les comptes au nom desquels vous pouvez publier, "
                 "publier ou programmer vos publications, lire leur identifiant et leur lien, vérifier la connexion "
                 "et supprimer une publication que vous annulez."),
                ("scopes",),
            ]),
            ("recipients", "Destinataires et sous-traitants", [
                ("Ces prestataires traitent des données à caractère personnel pour notre compte, selon nos "
                 "instructions (article 28 du RGPD). Les prestataires d'IA reçoivent le contenu des requêtes de "
                 "génération (par exemple les informations de marque, textes et images concernés) uniquement lorsque "
                 "vous demandez une génération."),
                ("processors",),
                ("Les réseaux sociaux que vous connectez reçoivent les contenus que vous y publiez et agissent en "
                 "tant que responsables distincts, selon leurs propres conditions. Lorsque vous utilisez l'analyse de "
                 "la concurrence, nous envoyons des termes de recherche (tels que des noms de marque) à la "
                 "bibliothèque publicitaire publique de Meta ; les résultats sont des données publicitaires "
                 "publiques. Nous ne communiquons des données aux autorités que lorsque la loi l'exige."),
            ]),
            ("transfers", "Transferts hors de l'UE", [
                ("La base de données et les fichiers de votre compte sont hébergés par {hosting}. Plusieurs "
                 "prestataires de la liste ci-dessus sont établis aux États-Unis ou traitent des données hors de "
                 "l'Espace économique européen. Ces transferts reposent sur le cadre de protection des données UE–"
                 "États-Unis lorsque le destinataire est certifié, et à défaut sur les clauses contractuelles types "
                 "de la Commission européenne (article 46, paragraphe 2, point c), du RGPD). Vous pouvez demander "
                 "une copie des garanties à {email}."),
            ]),
            ("retention", "Durée de conservation", [
                ("ul", [
                    "Données de compte : jusqu'à la suppression du compte.",
                    "Contenus de marque, éléments et fichiers médias : {media_retention}.",
                    ("Jetons des connexions sociales : jusqu'à ce que vous déconnectiez le compte ou supprimiez votre "
                     "compte AdPilot."),
                    ("Session de connexion : le cookie de session expire après la durée indiquée dans la liste des "
                     "cookies ci-dessous."),
                    "Acceptation des conditions et de la présente politique : conservée dans le compte à titre de preuve.",
                    ("Pièces de facturation : pendant les durées imposées par le droit fiscal et comptable chypriote "
                     "({to_confirm})."),
                    ("Déclarations de rétractation, réclamations et notifications de contenus illicites : aussi "
                     "longtemps que nécessaire pour prouver leur traitement, au plus jusqu'à la prescription des "
                     "actions ({to_confirm})."),
                    "Journaux du serveur : conservés brièvement par l'hébergeur ({to_confirm}).",
                    ("Les codes et liens à usage unique (inscription, réinitialisation du mot de passe, confirmation "
                     "de rétractation) expirent rapidement, puis sont supprimés."),
                    ("Après la suppression d'un compte, nous ne conservons qu'une trace d'audit comprenant une "
                     "empreinte irréversible de l'identifiant du compte et la date — sans données à caractère "
                     "personnel."),
                ]),
            ]),
            ("rights", "Vos droits", [
                ("Vous disposez d'un droit d'accès, de rectification, d'effacement, de limitation du traitement et "
                 "de portabilité des données, ainsi que du droit de vous opposer aux traitements fondés sur des "
                 "intérêts légitimes (articles 15 à 21 du RGPD). Lorsqu'un traitement repose sur votre consentement, "
                 "vous pouvez le retirer à tout moment pour l'avenir. Écrivez-nous à {email} ; nous répondons dans "
                 "un délai d'un mois."),
                ("Vous pouvez également introduire une réclamation auprès d'une autorité de contrôle, notamment dans "
                 "votre pays de résidence ou à Chypre : le Commissaire à la protection des données à caractère "
                 "personnel, {authority}."),
            ]),
            ("deletion", "Suppression des données", [
                ("ul", [
                    "Dans AdPilot, déconnecter un compte social le supprime immédiatement, avec son jeton.",
                    ("Depuis Facebook : retirez AdPilot dans Paramètres → Applications et sites web. Facebook nous en "
                     "informe et nous supprimons automatiquement les données de connexion liées à votre compte "
                     "Facebook (rappel de suppression des données /meta/data-deletion) ; vous recevez un code de "
                     "confirmation et pouvez consulter l'état sur /meta/data-deletion/status."),
                    ("Le titulaire peut supprimer l'ensemble du compte dans les paramètres du studio, après "
                     "confirmation par mot de passe. Un abonnement actif est d'abord résilié, puis les données, "
                     "fichiers médias, connexions et utilisateurs du compte sont supprimés."),
                    "Par e-mail : écrivez-nous à {email} et nous supprimons votre compte avec tout son contenu.",
                ]),
            ]),
            ("roles", "Contenus de marque : responsable et sous-traitant", [
                ("Pour les données à caractère personnel contenues dans les éléments et contenus que vous importez "
                 "ou créez pour vos marques (par exemple des photos de personnes ou des noms de clients dans des "
                 "textes), vous êtes le responsable du traitement et nous les traitons pour votre compte en tant que "
                 "sous-traitant. Sur demande à {email}, nous vous proposons un accord de traitement des données "
                 "conforme à l'article 28 du RGPD."),
            ]),
            ("cookies", "Cookies et stockage local", [
                ("Nous n'utilisons que des cookies et un stockage navigateur strictement nécessaires au service ou "
                 "mémorisant vos propres réglages — aucune mesure d'audience, publicité ou suivi. Détails sur la "
                 "page {cookies} :"),
                ("storage",),
            ]),
            ("security", "Sécurité", [
                ("Chiffrement en transit ; secrets tels que jetons et clés API chiffrés au repos ; séparation stricte "
                 "des données de chaque compte ; accès fondé sur les rôles ; et liens signés à durée limitée pour "
                 "les fichiers médias récupérés par les réseaux sociaux."),
            ]),
            ("children", "Enfants", [
                ("AdPilot n'est pas destiné aux personnes de moins de 18 ans ; vous devez avoir au moins 18 ans pour "
                 "ouvrir un compte."),
            ]),
            ("changes", "Modification de la présente politique", [
                ("Nous publions les modifications sur cette page. Nous informons les titulaires de compte par e-mail "
                 "des modifications importantes avant leur entrée en vigueur."),
            ]),
        ],
    },
    "cookies": {
        "intro": [
            ("Nous n'utilisons dans votre navigateur que le stockage strictement nécessaire pour fournir le service "
             "que vous demandez ou pour mémoriser vos propres réglages. Il n'y a ni cookies de mesure d'audience, "
             "de publicité ou de suivi, ni scripts tiers sur nos pages ; c'est pourquoi nous ne demandons pas de "
             "consentement aux cookies (article 5, paragraphe 3, de la directive 2002/58/CE)."),
        ],
        "sections": [
            ("list", "Ce que nous stockons", [("storage",)]),
            ("stripe", "Paiements", [
                ("Lorsque vous payez, vous utilisez la page de paiement et le portail client de Stripe, sur le site "
                 "de Stripe. Stripe y dépose ses propres cookies pour le traitement des paiements et la prévention "
                 "de la fraude, conformément à sa propre politique en matière de cookies."),
            ]),
            ("control", "Comment les supprimer", [
                ("La déconnexion supprime le cookie de session. Vous pouvez à tout moment effacer tous les cookies et "
                 "données stockées pour ce site dans les paramètres de votre navigateur ; vous devrez alors vous "
                 "reconnecter et les réglages de l'interface reviendront à leurs valeurs par défaut."),
                "En savoir plus sur notre traitement des données à caractère personnel : {privacy}.",
            ]),
        ],
        "numbered": False,
    },
    "accessibility": {
        "meta": "Établie le {a11y_date}",
        "sections": [
            ("commitment", "Notre objectif", [
                ("Nous voulons que chacun puisse utiliser AdPilot — les pages publiques, l'inscription, le studio, la "
                 "facturation et les formulaires de rétractation et de signalement. Nous visons la conformité aux "
                 "Règles pour l'accessibilité des contenus web (WCAG) 2.1, niveau AA, auxquelles renvoie la norme "
                 "européenne EN 301 549."),
            ]),
            ("measures", "Ce que nous faisons", [
                ("ul", [
                    ("HTML sémantique avec titres, repères, champs de formulaire étiquetés et un lien « Aller au "
                     "contenu »."),
                    ("Les éléments interactifs sont conçus pour être accessibles au clavier et disposent d'un "
                     "indicateur de focus visible."),
                    ("Les textes et commandes sont conçus avec un contraste suffisant ; les animations respectent le "
                     "réglage « réduire les animations »."),
                    "Les pages s'adaptent aux petits écrans, jusqu'à la largeur d'un téléphone, et au zoom du texte.",
                    "La langue de chaque page est déclarée et les pages sont disponibles en cinq langues.",
                    "Les formulaires fonctionnent si possible sans JavaScript et signalent les erreurs sous forme de texte.",
                ]),
            ]),
            ("limits", "Limites connues", [
                ("ul", [
                    ("Aucun audit d'accessibilité indépendant n'a encore été réalisé ; la présente déclaration est "
                     "une auto-évaluation."),
                    ("Certaines parties de l'éditeur du studio (mise en page visuelle des créations) peuvent ne pas "
                     "être entièrement utilisables au clavier ou avec un lecteur d'écran."),
                    ("Les images et vidéos générées par l'IA ne reçoivent pas automatiquement de texte alternatif ni "
                     "de sous-titres ; veuillez les ajouter avant publication."),
                    ("Les pages de paiement et les pages de connexion des réseaux sociaux sont fournies par des tiers "
                     "et échappent à notre contrôle."),
                ]),
            ]),
            ("feedback", "Retours et contact", [
                ("Si quelque chose est difficile à utiliser ou si vous avez besoin d'un contenu dans un autre format, "
                 "écrivez-nous à {email}. Nous vous répondons et cherchons une solution, y compris en fournissant "
                 "les informations dans un format accessible."),
            ]),
        ],
        "numbered": False,
    },
}
