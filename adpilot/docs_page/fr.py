"""Documentation technique (``GET /docs``), français (vouvoiement). Balisage : ``{fact}``,
``[[clé.studio]]``, ``[texte](/chemin)`` (voir :mod:`adpilot.kb`). Mêmes clés et mêmes
longueurs de listes que ``en.py``. Typographie française : espace insécable (U+00A0)
avant « : ; ? ! % » et à l'intérieur des guillemets « ». Les noms de code (routes,
variables d'environnement, valeurs comme ``awaiting_approval`` ou ``member``) restent tels
quels.
"""

C = {
    "ui": {
        "title": "Documentation",
        "description": ("Documentation technique d'AdPilot : comptes et rôles, parcours de création, réseaux de publication et "
                        "programmation, approbations, publicités payantes, offres et facturation, API REST et serveur "
                        "MCP, sécurité et confidentialité."),
        "kick": "Documentation",
        "lead": ("Le fonctionnement d'AdPilot, pour les administrateurs et les développeurs. Les chiffres, listes et "
                 "limites de cette page sont lus dans le code qui les applique."),
        "toc": "Sommaire",
        "nav_label": "Rubriques de la documentation",
        "nav_home": "Accueil", "nav_help": "Centre d'aide", "nav_pricing": "Tarifs", "nav_studio": "Ouvrir le studio",
        "lang_label": "Langue",
        "skip": "Aller au contenu",
        "top": "Retour en haut",
    },
    "tables": {
        "roles": {"caption": "Rôles", "cols": ["Rôle", "Libellé dans le studio", "Droits"]},
        "perms": {"caption": "Autorisations", "cols": ["Autorisation", "Libellé dans le studio", "Donne accès à"]},
        "networks": {"caption": "Réseaux de publication",
                     "cols": ["Réseau", "Publie sur", "Formats", "Portées OAuth", "Approbation du partenaire",
                              "Étiquette IA activée"]},
        "statuses": {"caption": "Statuts des publications", "cols": ["Statut", "Libellé dans le studio", "Signification"]},
        "rest": {"caption": "Points d'accès REST", "cols": ["Point d'accès", "Portée", "Objet"]},
        "mcp": {"caption": "Outils MCP", "cols": ["Outil", "Portée", "Objet"]},
        "keys": {"caption": "Gestion des clés (session du studio)", "cols": ["Point d'accès", "Autorisation", "Objet"]},
    },
    "roles": {
        "owner": "Toutes les autorisations de l'espace de travail.",
        "member": "Peut modifier les données, dans la limite des autorisations qui lui sont accordées explicitement.",
        "viewer": "Lecture seule : les points d'accès en écriture exigent au moins le rang de membre.",
    },
    "perms": {
        "campaigns.manage": ("Générer et modifier les campagnes, les marques et les créations ; programmer et publier "
                             "des posts."),
        "campaigns.view": "Consulter les campagnes et les créations.",
        "tokens.add": "Acheter des packs de crédits et des options.",
        "billing.plan": ("Changer d'offre, la résilier ou se rétracter ; activer ou désactiver le dépassement lorsqu'il "
                         "est proposé."),
        "members.manage": ("Inviter, ajouter et retirer des membres et modifier leurs autorisations (seul le "
                           "propriétaire peut l'accorder)."),
        "keys.manage": "Créer et révoquer des clés API ; définir ses propres clés de fournisseurs d'IA (moteurs).",
        "ads.spend": ("Connecter des comptes publicitaires, définir des plafonds de dépenses, lancer et activer des "
                      "campagnes payantes."),
        "clients.manage": "Espaces clients, approbations, liens de relecture et paramètres de marque blanche.",
    },
    "statuses": {
        "pending": "Créée, en attente de son heure de publication.",
        "scheduled": "Prévue dans le planificateur d'AdPilot.",
        "retrying": "Erreur temporaire ; la prochaine tentative est planifiée.",
        "processing": "Le réseau traite encore le média (conteneurs Instagram).",
        "publishing": "En cours d'envoi.",
        "posted": "En ligne sur le réseau.",
        "scheduled_remote": "Confiée au planificateur de Facebook.",
        "failed": "Erreur définitive, tentatives épuisées ou envoi interrompu en cours de route (vérifiez et relancez).",
        "needs_reconnect": "Le réseau a refusé le jeton d'accès ; reconnectez le compte.",
        "awaiting_approval": "Retenue jusqu'à l'approbation du client.",
        "canceled": "Annulée avant sa mise en ligne.",
    },
    "api": {
        "list_brands": "Les marques que la clé peut utiliser.",
        "create_campaign_kit": ("Lance la génération d'un kit de campagne (textes et images) pour une marque ; renvoie "
                                "une tâche (202)."),
        "get_job": "Statut et résultat d'une tâche de kit de campagne.",
        "list_localizations": "Lister jusqu’à 30 traductions vidéo approuvées pour une marque. Indiquez son identifiant court dans le paramètre brand. Seules les métadonnées sont renvoyées.",
        "list_creatives": "Créations récentes (textes et URL des images), éventuellement pour une seule marque.",
        "request_approval": ("Demande au client d'approuver des éléments ; renvoie l'approbation et un lien de "
                             "relecture signé."),
        "schedule_post": ("Programme un post organique (retenu pour approbation lorsque le client exige une "
                          "validation)."),
    },
    "keys": {
        "GET": "Liste les clés et leurs portées.",
        "POST": "Crée une clé (le secret n'est affiché qu'une seule fois).",
        "DELETE": "Révoque une clé.",
    },
    "targets": {
        "meta": "Page Facebook, compte Instagram professionnel",
        "linkedin": "Page entreprise",
        "tiktok": "Compte créateur",
        "x": "Profil",
        "pinterest": "Tableau",
        "youtube": "Chaîne",
        "threads": "Profil",
        "google_business": "Établissement",
        "reddit": "Profil",
        "snapchat": "Profil public",
    },
    "formats": {"image": "image", "video": "vidéo", "carousel": "carrousel", "story": "story", "reel": "reel"},
    "sections": {
        "overview": {
            "title": "Vue d'ensemble",
            "p": [
                ("AdPilot est un studio publicitaire IA multi-locataire : un espace de travail ajoute une marque à "
                 "partir de l'adresse de son site web, AdPilot lit le site, enregistre un kit de marque et génère des "
                 "textes publicitaires, des images et des vidéos que l'on peut modifier, télécharger, programmer et "
                 "publier sur les réseaux sociaux connectés."),
                ("Le service est une application FastAPI qui s'exécute dans Cloudflare Containers, derrière "
                 "Cloudflare Workers ; les données des espaces de travail sont hébergées par {host_provider} dans "
                 "l'UE ({host_location}, {host_region}). La génération de textes, d'images et de vidéos s'appuie sur "
                 "plusieurs fournisseurs d'IA avec bascule automatique ; certains traitent des données hors de l'UE "
                 "(voir la [politique de confidentialité](/privacy))."),
                ("Cette page décrit ce que fait le code. Des guides pas à pas en cinq langues se trouvent dans le "
                 "[centre d'aide](/help)."),
            ],
        },
        "accounts": {
            "title": "Comptes et espaces de travail",
            "p": [
                ("Le tout premier compte créé sur une nouvelle installation devient l'administrateur de la plateforme "
                 "(l'opérateur). Lorsque ADPILOT_SETUP_TOKEN est défini, cette première inscription doit présenter le "
                 "jeton. L'administrateur de la plateforme n'a pas d'abonnement et il est le seul utilisateur à "
                 "pouvoir ouvrir /admin ; en production, la console d'administration exige en outre une session "
                 "ouverte avec la connexion en deux étapes (ADPILOT_REQUIRE_ADMIN_MFA permet de modifier ce "
                 "comportement)."),
                ("Chaque inscription suivante crée un nouvel espace de travail distinct, sur l'offre Gratuit, dont le "
                 "nouvel utilisateur est le propriétaire. L'inscription publique peut être fermée avec "
                 "ADPILOT_OPEN_SIGNUP=false. Les mots de passe doivent comporter au moins 8 caractères, et "
                 "l'acceptation des conditions et de la politique de confidentialité est enregistrée avec le compte."),
                ("Les collègues ne rejoignent un espace de travail existant que sur invitation (rôle membre ou "
                 "lecteur ; le lien est valable {invite_days} jours et les invitations en attente comptent dans la "
                 "limite de sièges) ou lorsqu'une personne disposant de [[perm.members.manage]] les ajoute. Une "
                 "adresse e-mail déjà associée à un compte ne peut pas être invitée dans un autre espace de "
                 "travail."),
                ("Sur l'offre Gratuit, il peut être nécessaire de confirmer l'adresse e-mail avec un code à "
                 "{code_digits} chiffres (valable {code_min} minutes) avant la première génération. Les liens de "
                 "réinitialisation du mot de passe sont valables {reset_min} minutes."),
            ],
        },
        "roles": {
            "title": "Rôles et autorisations",
            "p": [
                ("Un espace de travail compte {roles} valeurs de rôle ; editor est une ancienne valeur traitée comme "
                 "member. Les propriétaires détiennent toutes les autorisations ; tout autre utilisateur ne détient "
                 "que les autorisations cochées pour lui. Personne ne peut accorder une autorisation qu'il ne détient "
                 "pas, ni modifier les siennes ; seul le propriétaire accorde [[perm.members.manage]], et chaque "
                 "modification est consignée dans le journal d'audit de l'espace de travail."),
            ],
        },
        "create": {
            "title": "Créer : campagnes, éditeur, vidéo, intelligence",
            "p": [
                ("Derrière chaque génération siège le conseil créatif d'AdPilot : un stratège de marque, un stratège marketing, un spécialiste SEO et GEO, un spécialiste des réseaux sociaux et de la viralité, un spécialiste des budgets média, un chef de rédaction, un analyste des marchés et des concurrents, un linguiste natif pour chaque langue proposée, un directeur artistique et photographe, un réalisateur, un auteur comique et designer de personnages, un coach de présentateurs et un comité de revue créative. Ils partagent une seule exigence — rien de banal, une histoire avec un soulagement, concret et vrai, natif dans la langue cible, adapté au réseau — et le comité réécrit tout ce qu'une agence humaine compétente aurait pu écrire."),
                ("Le parcours en deux clics ([[nav.studio]] → [[qc.urlLabel]] → [[qc.go]]) lit le site, enregistre "
                 "ou réutilise la marque et génère la campagne. Par défaut : l'objectif déduit du site, jusqu'à deux "
                 "réseaux connectés (Meta si aucun n'est connecté), la première langue du site et jusqu'à trois "
                 "variantes par réseau, sans jamais produire plus d'images IA que les crédits restants n'en couvrent. "
                 "Les options avancées autorisent de 1 à {max_variants} variantes."),
                ("Chaque variante apparaît dès qu'elle est prête ; un emplacement en échec peut être relancé seul. "
                 "Lorsqu'il ne reste plus de crédits, les textes sont tout de même rédigés et des visuels aux couleurs "
                 "de la marque remplacent les images IA. Les textes ne sont jamais facturés."),
                ("Les espaces de travail sur une offre payante peuvent ajouter leurs propres clés de fournisseurs "
                 "d'IA ([[perm.keys.manage]]) dans [[nav.settings]], pour quatre fournisseurs seulement : OpenAI ou "
                 "Gemini (images), ElevenLabs (voix off) et fal.ai (vidéo) ; tout autre fournisseur est refusé. Les "
                 "générations effectuées avec une clé personnelle sont décomptées de l'allocation de clés "
                 "personnelles de l'offre et non des crédits (voir le tableau des offres). Les spots avec "
                 "présentateur n'utilisent jamais de clé personnelle. Le panneau d'utilisation, dans [[nav.settings]], "
                 "affiche [[usage.credits]], [[usage.own]] avec [[usage.saved]] (ce que ces générations auraient "
                 "coûté en crédits) et [[usage.publishes]] pour la période en cours."),
            ],
            "editor_h": "Éditeur",
            "editor": [
                ("Chaque création existe en quatre formats (Fil 4:5, Carré 1:1, Story 9:16, Paysage 1,91:1), chacun "
                 "avec son propre document de calques et son historique de versions. Calques : texte, bouton, logo, "
                 "forme et image ; zones de sécurité par réseau ; application d'une mise en page à tous les formats ; "
                 "compteurs de caractères par réseau ; contrôle des règles de la marque au clic sur [[ed.saveCopy]] ; fond "
                 "importé, image d'origine, couleur de la marque ou [[ed.bgGenerate]] (un fond IA sans texte, "
                 "{img_std} crédit). Les exports sont au format PNG. Les anciennes créations dont le texte fait partie "
                 "de l'image peuvent être reconstruites en calques ([[ed.rebuild]])."),
            ],
            "photo_h": "Studio photo produit",
            "photo": [
                ("[[px.nav]] transforme une photo produit en 1 à {px_scenes} scènes par exécution : scènes "
                 "prédéfinies (packshot, lifestyle, extérieur, flat lay, luxe, saisonnier) ou scène décrite avec vos "
                 "mots. [[px.modeComposite]] conserve les vrais pixels du produit sur une scène générée ; "
                 "[[px.modeEdit]] laisse un modèle de retouche d'image générer la scène autour du produit, puis "
                 "vérifie que le produit n'a pas été altéré (une retouche rejetée est remplacée par une scène "
                 "générée). Chaque exécution est traitée comme une tâche et décomptée en images IA à la qualité choisie : "
                 "les unités dont elle peut avoir besoin sont d'abord réservées (deux par scène retouchée) et chaque "
                 "image IA réellement générée est facturée ; une retouche rejetée compte donc pour une image, plus la "
                 "scène générée qui la remplace. Le reste est libéré. Avec une clé OpenAI ou Gemini personnelle, sur "
                 "une offre qui le permet, l'exécution utilise uniquement cette clé et l'allocation de clés "
                 "personnelles."),
            ],
            "video_h": "Vidéo",
            "video": [
                ("Des spots de {min_s} à {max_s} secondes avec voix off, musique, sous-titres et carton final, montés "
                 "sur une timeline. Crédits par tranche de {block_s} secondes commencée : motion design {w_motion} "
                 "(images fixes et texte, sans séquences IA), brouillon {w_draft}, standard {w_standard}, premium "
                 "{w_premium}, 4K {w_4k}. Un nouveau rendu ne facture que les plans modifiés ; un plan qu'aucun moteur "
                 "n'a pu produire est remplacé par une couleur de la marque et n'est pas facturé, et un rendu en échec "
                 "est remboursé. La vidéo n'est pas disponible sur l'offre Gratuit."),
                ("Les sous-titres sont dessinés par le compositeur d'AdPilot en cinq styles ([[vx.capStyle]] : "
                 "[[vx.cs.box]], [[vx.cs.highlight]], [[vx.cs.oneword]], [[vx.cs.slam]], [[vx.cs.topline]]), calés "
                 "mot à mot sur la voix off AdPilot quand il y en a une, estimés d'après le texte sinon. Avant la "
                 "passe finale, chaque sous-titre est vérifié par rapport à la zone sûre de la plateforme, une taille "
                 "minimale, un contraste minimal et le logo, le titre, le filigrane et la carte de fin ; un "
                 "sous-titre qui échouerait est déplacé vers l'endroit libre suivant ou agrandi, jamais supprimé, "
                 "et le résultat du rendu indique combien ont été déplacés. "
                 "Le titre à l'écran est placé scène par scène à partir d'une image échantillon : au-dessus d'un visage détecté quand il y a de la marge, sinon en dessous ; la bande du titre et le visage sont transmis au planificateur de sous-titres comme zones à éviter. La phrase de conclusion du carton final est nettoyée du libellé du bouton et du lien, que le carton dessine lui-même, afin qu'aucun n'apparaisse deux fois."),
                ("[[vx.animate]], sur la carte d'une création, transforme son image enregistrée en un clip "
                 "vidéo de {animate_card_s} secondes généré à partir de cette image, sans carton final ni son (POST /videos/animate "
                 "accepte de {animate_min} à {animate_max} secondes et une qualité ; la carte demande la qualité "
                 "standard lorsqu'elle est disponible). Le clip est facturé comme une tranche de {block_s} secondes à "
                 "cette qualité, sur la clé fal.ai personnelle du compte lorsque l'offre le permet, et se modifie "
                 "comme n'importe quel spot."),
                ("[[vx.pr]] (spot avec présentateur) : la photo d'une personne prononce un texte de {pr_chars} "
                 "caractères au maximum grâce à un modèle d'avatar parlant et une voix fournie par AdPilot, pour "
                 "{pr_min_s} à {pr_max_s} secondes de parole. Il fonctionne uniquement avec les moteurs d'AdPilot, "
                 "jamais avec une clé personnelle, et il est facturé comme une vidéo standard ({w_standard} crédits) "
                 "par tranche commencée de {block_s} secondes de parole produite. Le résultat montre une personne "
                 "réaliste disant des paroles qu'elle n'a jamais prononcées ; le studio affiche donc à côté la mention "
                 "prévue par l'article 50, paragraphe 4 (voir « Rétractation, signalements et transparence de l'IA »). "
                 "Deux niveaux : standard et, à partir de l'offre Business, premium ({w_premium} crédits par tranche) "
                 "sur un moteur plus fidèle ; la chaîne standard compte deux moteurs en ordre de basculement "
                 "(failover). Les présentateurs castés (POST /presenters/cast, GET /presenters) sont des personnes "
                 "synthétiques qu'une marque conserve : quatre portraits marqués comme IA pour un forfait unique de "
                 "{cast_credits} crédits, en nombre par marque fixé par l'offre, puis filmés avec presenter_id au lieu "
                 "d'une photo."),
                ("[[rx.nav]] (remix de publicités, moteurs d'AdPilot uniquement) : POST /remix/static modifie l'une "
                 "des images du compte à partir d'une description (+ jusqu'à {remix_refs} images de référence du "
                 "compte), {remix_credits} crédits image ; POST /remix/clone crée une nouvelle publicité au format "
                 "d'une vidéo de référence importée (POST /media/upload-video, MP4 de {video_upload_mb} Mo au maximum "
                 "; 8 à {clone_max_s} secondes ; description et/ou script ; jusqu'à {clone_refs} images du produit), "
                 "{clone_credits} crédits vidéo par tranche de {block_s} secondes commencée ({clone_hd_credits} en "
                 "1080p) ; POST /remix/restyle donne un nouveau rendu à un clip du compte (jusqu'à {restyle_max_s} "
                 "secondes), {restyle_credits} crédits ({restyle_hd_credits} en 1080p), le son d'origine étant "
                 "conservé sauf si keep_audio vaut false. Le clonage et le restylage exigent rights_confirmed: true "
                 "(sinon 422 rights_required) ; chaque description et chaque script passent d'abord par le bouclier de "
                 "conformité avec les règles de la marque (422 compliance_blocked avec les problèmes relevés ; rien "
                 "n'est réservé). GET /remix/runs liste les exécutions avec le catalogue (ce que comprend l'offre, "
                 "disponibilité, crédits) ; un clone est marqué trainedAlgorithmicMedia, un remix d'image ou un "
                 "restylage compositeSynthetic."),
                ("[[ct.nav]] (pack de styles dessin animé, moteurs d'AdPilot uniquement) : POST /cartoon/stills "
                 "redessine l'une des images du compte dans l'un des {cartoon_styles} styles (style, une note "
                 "facultative, format, éventuellement l'une des mascottes de la marque), {cartoon_credits} crédits "
                 "image, avec deux moteurs d'édition en ordre de basculement ; l'offre Gratuit propose {cartoon_trial} "
                 "visuels avec filigrane à essayer (ensuite 402 cartoon_trial). POST /mascots/cast crée une mascotte "
                 "de marque à partir d'un nom et d'un brief (ou du propre dessin de la marque, en image_id) : une "
                 "image de base et {mascot_poses} poses du même personnage sur le modèle de personnages d'AdPilot, "
                 "{mascot_credits} crédits une seule fois, en nombre par marque fixé par l'offre (402 cast_limit) ; "
                 "GET /mascots, PATCH /mascots/<id> (name, chosen_image_id), DELETE /mascots/<id>. Les notes et les "
                 "briefs passent par le bouclier de conformité (422 compliance_blocked). GET /cartoon/runs liste les "
                 "visuels avec le catalogue (offre, disponibilité, crédits, styles, essai) et les mascottes prêtes de "
                 "la marque ; un visuel est marqué compositeSynthetic, une planche de mascotte "
                 "trainedAlgorithmicMedia."),
            ],
            "intel_h": "Intelligence",
            "intel": [
                ("[[ip.scoreTitle]] : une note de 0 à 100, avec son détail et des corrections en un clic ; les "
                 "approbations et les rejets alimentent la mémoire de la marque."),
                ("[[ip.nav.memory]] : voix, ton, allégations approuvées, mentions obligatoires, mots interdits, "
                 "concurrents, produits et marchés, avec historique des versions ; chaque génération pour la marque "
                 "s'en sert."),
                ("[[ip.nav.radar]] : lit la Meta Ad Library (lorsque la plateforme l'a connectée) et les sites des "
                 "concurrents, regroupe leurs messages et suggère des angles encore inexploités ; [[ip.r.beat]] enregistre "
                 "un contre-brief."),
                ("[[ip.nav.markets]] : des campagnes localisées pour {markets} marchés européens en {languages} "
                 "langues, avec les jours fériés locaux ; les prix gardent leur devise et ne sont jamais convertis."),
                ("[[ip.nav.compliance]] : vérification des allégations par marché et étiquettes de contenu IA de "
                 "chaque réseau. [[intel.view]] lit sur le site de la marque les vrais produits, prix, offres et "
                 "avis."),
            ],
        },
        "agent": {
            "title": "L’Agent (panneau latéral)",
            "p": [
                ("L’Agent est le panneau latéral global du studio (adpilot/agent/, adpilot/api/routes_agent.py). POST "
                 "/agent/messages reçoit la marque, le message (jusqu’à 4 000 caractères), le niveau (standard ou "
                 "maxim), éventuellement une compétence et un id de conversation, et le contexte du panneau : la vue, le "
                 "type et l’id de l’objet sélectionné et jusqu’à cinq mentions, sous forme d’ids seulement. Le backend "
                 "lit lui-même les données (le document de la création sélectionnée, la mémoire de marque, le dernier "
                 "balayage radar, le scorecard en cache), retire tout balisage et les fait tenir dans un plafond de "
                 "jetons ; le navigateur n’envoie jamais de texte de page. GET /agent/chats?brand=, GET et DELETE "
                 "/agent/chats/ID, GET /agent/suggestions?brand=&view= et GET /agent/usage complètent l’API ; chaque "
                 "appel vérifie la marque comme les autres routes de marque (une marque inconnue ou étrangère donne "
                 "404)."),
                ("Un échange est un seul appel au modèle avec un catalogue fermé de compétences (étude de marché, "
                 "analyse des concurrents, audience, texte publicitaire, analyse Instagram et TikTok, analyse de "
                 "viralité ; le variateur d’images, la recréation d’annonce et le brief créatif suivent), chacune un "
                 "conseil des spécialistes de la chaîne créative. Sans compétence, un petit appel de routage en choisit "
                 "une d’après le message. La réponse doit être des cartes typées (texte, liste, brouillon avec clé de "
                 "copie, erreur) ; de la prose ou une carte invalide est refusée, remboursée et reçoit la carte d’erreur "
                 "agent_no_answer. Les conversations sont stockées par marque et par compte (agent_chats), gardent les "
                 "40 derniers échanges et sont résumées après dix ; ce sont les résumés, pas les transcriptions, qui "
                 "alimentent l’invite suivante."),
                ("Décompte (entitlements.take_exchange) : Standard coûte un crédit pour {agent_per_credit} échanges et "
                 "Maxim un crédit par échange ; le premier échange d’un bloc prend le crédit, le reste du bloc est "
                 "gratuit. Chaque forfait apporte des crédits Agent offerts par période ({agent_ladder}), utilisés "
                 "avant les crédits du forfait et jamais reportés ; Maxim demande un forfait qui l’inclut "
                 "({agent_maxim_plans}). Les espaces de travail d’un forfait avec clés propres qui détiennent une clé "
                 "de modèle de texte sont comptés mais pas facturés. Plafonds d’invite : Standard 1 500 jetons de "
                 "préfixe stable, 2 000 de contexte et d’historique et 400 de réponse ; Maxim 2 000, 3 000 et 900. Le "
                 "niveau Standard tourne sur le modèle de texte courant de la maison, jamais sur un plus cher ; le modèle "
                 "Maxim est fixé par l’opérateur."),
                ("Actions (phase 3) : une compétence de phase 3 (variateur, recréation, brief) peut répondre par des cartes "
                 "d’action avec les champs type, title, action, args et estimate_credits. Le serveur recalcule l’estimation avec les "
                 "mêmes poids de crédits que les vues, remplit l’image source depuis la création sélectionnée et écarte les "
                 "propositions que la compétence ne peut pas faire. POST /agent/actions avec brand, action, args et un chat_id facultatif en "
                 "exécute une : remix_static par la route remix (fonction du forfait, propriété des médias, bouclier de "
                 "Conformité, réservation de crédits comme dans la vue Remix ; 202 avec la tâche), score_variant par le "
                 "noteur, team_intent par le lancement d’équipe, plan_preview par le planificateur gouverné avec issue=false "
                 "(trois étapes au plus ; executed_actions vaut toujours 0, la publication reste au Calendrier et au "
                 "relecteur). Éditeurs seulement ; une marque invisible pour le compte donne 404 ; le forfait Free reçoit le "
                 "code 402 de la vue."),
                ("Contexte (chaque message) : le prompt transporte ce qu’AdPilot sait déjà de la marque, chaque partie "
                 "clôturée comme données : une ligne KNOWN/UNKNOWN (lecture du site avec le nombre de produits et la "
                 "devise, langues, carte de la marque, radar, mémoire, comptes connectés ; une pièce manquante est nommée "
                 "avec la vue qui la recueille), les SITE FACTS (produits aux prix réels, offres, positionnement, "
                 "audiences, preuves, objections), le PROFILE du kit de marque (slogan, description, audience, "
                 "propositions de valeur, ton, devise, marchés), la mémoire de marque, la sélection, le dernier balayage "
                 "du radar et le scorecard, dans le budget de jetons, dans cet ordre. Les règles interdisent de demander à "
                 "la personne des données déjà détenues ou un balayage d’un site déjà lu ; une carte d’erreur écrite par "
                 "le modèle est écartée, seul le moteur lève des erreurs. Une réponse échouée porte diag, la raison, pour "
                 "le seul administrateur de la plateforme (retiré pour tout autre utilisateur)."),
                ("Carte quotidienne (phase 4) : GET /agent/daily avec la marque renvoie la carte du jour, construite à la "
                 "première lecture et gardée par marque et par jour ; chaque lecture relit les signaux gratuits, donc une "
                 "étape dont la cause a disparu part aussitôt (la note est alors réécrite là où le forfait l’a) : jusqu’à trois étapes issues des seules données déjà "
                 "stockées (guide de démarrage, âge du radar, sept prochains jours du calendrier, scorecard, solde de "
                 "crédits ; jamais d’appel réseau), chacune avec la vue et la compétence du panneau vers lesquelles elle "
                 "mène. Dans les forfaits avec agent_daily (Business et au-dessus), le conseil écrit une note une fois, sur "
                 "le modèle rapide dans des limites fixes, à la charge de la maison ; une note en échec garde les étapes. "
                 "POST /agent/daily avec brand et op (refresh, done, undo, dismiss, plus step pour les coches) est réservé "
                 "aux éditeurs ; refresh est limité à trois par jour et par marque et répond 429 agent_daily_limit au-delà."),
                ("L’opérateur peut mettre l’Agent en pause pour tous les espaces de travail en retirant agent de la "
                 "liste des outils d’intelligence ; les routes répondent alors 404 avec le code agent_disabled et le "
                 "panneau indique que l’Agent est en pause. Les requêtes sont limitées en débit par compte."),
            ],
        },
        "publishing": {
            "title": "Publication",
            "p": [
                ("Les espaces de travail connectent leurs comptes par OAuth, sur le site de chaque réseau ; ils ne "
                 "créent jamais d'application de développeur. L'opérateur de la plateforme enregistre une application "
                 "par réseau et en définit les identifiants sur le backend. Les jetons d'accès sont stockés chiffrés "
                 "(AES-256-GCM). Seul le propriétaire de l'espace de travail peut connecter des réseaux."),
                ("POST /publish/all accepte timing \"spaced\" (par défaut : les prochains créneaux libres et espacés dans la fenêtre "
                 "générale 09:00-21:00) ou \"best\" : chaque publication tombe dans la meilleure fenêtre d'engagement de son réseau, à "
                 "l'heure de l'audience (publish/best_times.py : jours et heures locales par réseau issus d'une étude d'engagement "
                 "2026, p. ex. Pages Facebook mar-jeu 9-11, Instagram mar-jeu 11-18, LinkedIn mar-jeu 9-11), toujours à deux heures "
                 "d'écart par destination ; le résumé renvoie timing. GET /publish/best-times?brand=SLUG&timezone=ZONE liste, par "
                 "destination utilisable, la fenêtre (jours avec lundi = 0, from, to, why, source), la prochaine ouverture et le premier "
                 "créneau à l'intérieur. GET /publish/specs porte fold (où le fil cache le texte derrière « plus »), hashtags_best (le "
                 "nombre recommandé ; Instagram impose cinq par publication depuis décembre 2025, au-delà c'est l'avertissement "
                 "hashtags_many) et weighted (X : liens 23, emoji 2, tels que le validateur les compte). Les textes perdent les "
                 "caractères invisibles avant vérification ou envoi."),
                ("Une publication avec photo ou vidéo n'affiche pas de carte de lien ; le lien du site voyage donc deux fois : dans le texte, derrière un court appel à l'action dans la langue de la marque (publish/link_line.py), et en PREMIER COMMENTAIRE de la publication, derrière le libellé du bouton de l'annonce ou une formule selon l'objectif (publish/first_comment.py : abonnements → inscription, ventes → acheter maintenant, prospects → nous contacter, sinon en savoir plus), publié par POST ../comments sur la publication dès qu'elle est en ligne. POST /publish et /publish/all prennent les cta et objective de l'annonce pour cela ; l'aperçu renvoie le first_comment prévu par destination. Le commentaire nécessite pages_manage_engagement / instagram_manage_comments (demandés à la connexion seulement lorsque l'application Meta de la plateforme les a obtenus, jamais requis pour publier) : sans eux la publication part et son résultat enregistre first_comment.ok=false. Une publication confiée au planificateur natif de Facebook ne reçoit pas de commentaire."),
                ("La PUBLICATION AVEC LIEN (publish/link_card.py, format \"link\", Facebook seulement) : une image plus un lien part par POST /PAGE-ID/feed en publication de Page avec lien, l'image comme image de la carte, avec name (titre), description et un bouton call_to_action (type d'après le libellé de l'annonce en EN/RO/EL/FR/DE ou l'objectif : SIGN_UP, SHOP_NOW, SUBSCRIBE, DOWNLOAD, BOOK_TRAVEL, GET_QUOTE, WATCH_MORE, sinon LEARN_MORE) ; le texte ne reçoit alors pas de ligne de lien. Facebook n'honore image/titre/description personnalisés que si la Page possède le lien (domaine vérifié pour l'entreprise de la Page dans Business Manager) ; le connecteur lit GET /?id=LINK&fields=ownership_permissions, field can_customize_link_posts, avant chaque publication avec lien (le pré-scrape exigé par la référence) et le plan (aperçu, en cache une heure par Page et domaine) renvoie link_card (domain, name, description, cta_type, verified, format). Le plan fait toujours d'une image plus un lien une publication avec lien, avec link_card.fallback 'photo' (un 'post' demandé) ou 'card' (format 'link' demandé) et photo_caption (la légende de la publication photo, avec la ligne du lien) ; une pré-vérification négative n'ajoute que l'avertissement domain_unverified avec la raison donnée par Facebook. Le connecteur redemande à la publication (un 'non' lui fait re-scanner l'URL une fois, POST /?id=LINK&scrape=true, puis redemander), envoie TOUJOURS la carte personnalisée d'abord et laisse Facebook décider : refusée avec fallback 'photo', il publie POST /PAGE-ID/photos avec photo_caption ; refusée avec fallback 'card', il renvoie la publication avec lien sans les champs personnalisés (la carte montre l'aperçu du site). Un bouton refusé est retenté sans lui. raw.link_card du résultat dit ce qui est parti : format ('link' ou 'post'), custom_picture, verified, button, reason, refused (le message de Facebook) et note. Instagram n'a pas de publications avec lien. GET /publish/connections/CID/link-ownership?brand=SLUG (owner ; ou link=URL) est l'autodiagnostic : avec le jeton de la Page, il lit GET /me (la Page en tant que laquelle le jeton publie), GET /PAGE-ID?fields=business, GET /BUSINESS-ID/owned_domains et les ownership_permissions du nœud URL (avec une réanalyse sur un non) et renvoie page, business, domains, owned, reason, errors, un code diagnosis (ok, unknown, page_mismatch, no_business, domain_not_in_business, page_not_connected, not_owned) et un summary en anglais nommant l'étape manquante."),
                            ("ENGAGEMENT (score/scorecard.py, publish/insights.py, publish/comment_dm.py). GET /publish/scorecard?brand"
                 "=SLUG lit, par destination utilisable et avec le jeton propre de la connexion, les abonnés, les publicati"
                 "ons des 28 derniers jours et les interactions par publication (Page Facebook : followers_count et les rea"
                 "ctions, comments et shares des publications ; Instagram : followers_count, like_count et comments_count ;"
                 " statistiques YouTube Data API ; LinkedIn networkSizes et organizationalEntityShareStatistics ; Pinterest"
                 " user_account analytics ; Threads insights ; X public_metrics), garde la lecture une heure (refresh=true "
                 "relit) et note chaque réseau face à son repère publié pour 2026 (taux d’engagement par abonnés, vues ou i"
                 "mpressions ; publications par semaine face à la plage recommandée) ; la carte pondère l’engagement 55, la"
                 " cadence 30, la répartition 15 et nomme le prochain levier. Un réseau illisible répond avec reason permis"
                 "sion, plan, no_insights, no_token ou error et l’autorisation manquante ; PUT /publish/scorecard/manual en"
                 "registre des chiffres saisis par marque et connexion, fusionnés sous les chiffres lus sur le réseau. Les "
                 "automatisations commentaire vers message (/publish/dm-flows, collection dm_flows ; preview, /publish/dm-flows/ID/run, PUT, DELETE) "
                 "surveillent les commentaires des publications publiées via AdPilot sur une Page Facebook ou un compte Ins"
                 "tagram pour jusqu’à cinq mots-clés normalisés, publient une réponse publique (en rotation) et une réponse"
                 " privée par commentaire (POST /TARGET-ID/messages avec recipient comment_id ; un modèle à bouton sur Faceb"
                 "ook, le lien dans le texte sur Instagram), interrogés par /publish/run-due toutes les 15 minutes pendant "
                 "14 jours par publication, chaque commentaire traité une fois. Les capacités par connexion viennent des sc"
                 "opes enregistrés à la connexion (pages_read_user_content, pages_manage_engagement, pages_messaging, insta"
                 "gram_manage_comments, instagram_manage_messages) ; une automatisation qui rencontre une erreur d’autorisation se met"
                 " en pause comme needs_permission. Le commutateur opérateur META_DM_SCOPES=1 ajoute les scopes de messager"
                 "ie à la connexion Facebook une fois que Meta les a accordés à l’application."),
],
            "gate_pending": "pas encore approuvé",
            "gate_ok": "approuvé",
            "ai_yes": "oui",
            "gate": [
                ("Un réseau soumis à une approbation du partenaire refuse les connexions et les posts (avant toute "
                 "réservation de publication) tant qu'il n'a pas approuvé l'application et que l'opérateur n'a pas "
                 "activé le réglage correspondant."),
            ],
            "all_h": "Tout publier, créneaux et Annuler",
            "all": [
                ("[[res.publishAll]] programme chaque variante uniquement sur les comptes connectés de son propre "
                 "réseau. Le premier post est programmé au moins {lead} minutes plus tard ; ensuite, au plus un post toutes "
                 "les {spacing} heures par compte, uniquement entre {win_start} et {win_end} dans le fuseau horaire "
                 "de la marque (ou celui du navigateur), avec {stagger} minutes de décalage entre les réseaux. "
                 "Le bouton [[pub.undo]] annule ce qui n'est pas encore en ligne et libère les publications ; les posts déjà en "
                 "ligne ou en cours d'envoi sont conservés et signalés."),
            ],
            "sheet_h": "Fenêtre de publication",
            "sheet": [
                ("[[card.publish]] / [[res.publishMore]] ouvre la fenêtre : destinations, légende par réseau avec "
                 "contrôle de la longueur et des hashtags, format (post, carrousel, reel, story lorsque le réseau le "
                 "permet), publication immédiate ou programmée avec un fuseau horaire, toutes les variantes, et un "
                 "contrôle préalable ([[pub.check]]) avec un aperçu par réseau."),
            ],
            "sched_h": "Planificateur et publications",
            "sched": [
                ("Chaque destination correspond à un post et à une publication. Une publication est réservée lorsque "
                 "le post est programmé, dans la période de facturation au cours de laquelle il est mis en ligne ; "
                 "elle est libérée si le post est annulé, supprimé ou retiré avec « Annuler » avant sa mise en ligne, "
                 "ainsi qu'en cas d'échec d'une tentative. Les posts en attente de l'approbation du client conservent aussi leur "
                 "publication. Déplacer un post vers une autre période dans le calendrier déplace sa réservation, ou "
                 "est refusé lorsque cette période est complète."),
                ("En cas d'erreur temporaire ou de limite de débit atteinte, l'envoi est retenté avec un délai qui "
                 "double à partir de 60 secondes (plafonné à une heure), jusqu'à {retries} tentatives ; en cas "
                 "d'erreur d'authentification, le post passe au statut needs_reconnect. Un post interrompu en cours d'envoi n'est "
                 "jamais renvoyé automatiquement, pour qu'un réseau qui l'a déjà reçu ne le reçoive pas deux fois. "
                 "Les posts Facebook prévus de {fb_min} minutes à {fb_max_days} jours à l'avance sont confiés au "
                 "planificateur de Facebook (ADPILOT_FB_NATIVE_SCHEDULE, activé par défaut) ; si Facebook les "
                 "refuse, le planificateur d'AdPilot prend le relais."),
            ],
            "calendar": [
                ("Le calendrier de contenu ([[pub.calendar]]) affiche chaque post par mois ou par semaine, filtre par "
                 "statut et par marque, permet de reprogrammer par glisser-déposer et propose, pour chaque post, de "
                 "le relancer, de le reprogrammer ou de le supprimer."),
            ],
        },
        "clients": {
            "title": "Clients, approbations et marque blanche",
            "p": [
                ("Sur {agency_plans} : espaces clients (dans la limite de marques), exigence d'approbation par "
                 "client, liens de relecture signés, personnalisation en marque blanche et domaines de relecture "
                 "personnalisés ({domains}). Leur gestion nécessite [[perm.clients.manage]]."),
                ("Lorsqu'un client exige une approbation ([[ag.needsApproval]]), les posts des marques de ce client "
                 "sont créés avec le statut awaiting_approval et ne sont jamais envoyés avant approbation. Un lien de "
                 "relecture est signé par HMAC, valable de {link_min} heure à {link_max} jours (par défaut "
                 "{link_default_days} jours), révocable, et s'ouvre sans compte ; le relecteur peut épingler "
                 "des commentaires sur un point d'une image ou un moment d'une vidéo, puis approuver ou demander des "
                 "modifications. Une fois approuvés, les posts retenus partent selon leur programmation. La page de "
                 "relecture est disponible en cinq langues."),
                "[[ag.usageCsv]] exporte les crédits, les publications et les dépenses publicitaires par client et par mois.",
            ],
        },
        "ads": {
            "title": "Publicités payantes",
            "p": [
                ("Des campagnes payantes peuvent être lancées sur {paid_networks}. L'espace de travail connecte son "
                 "propre compte publicitaire Meta ; Meta facture les dépenses publicitaires sur ce compte. Un "
                 "lancement nécessite [[perm.ads.spend]], des plafonds de dépenses définis dans la devise du compte "
                 "publicitaire (par lancement et par jour, pour toutes les campagnes par jour, pour toutes les "
                 "campagnes par mois), la phrase de confirmation saisie et le mot de passe de l'utilisateur. Chaque "
                 "campagne est créée en pause ; l'activation redemande le mot de passe et vérifie à nouveau les "
                 "plafonds. Lorsque le plafond mensuel est atteint, les campagnes actives sont mises en pause."),
                ("La gestion de l'usure des créations ([[ag.mode]]) peut être désactivée, fonctionner sur demande "
                 "(les nouvelles variantes attendent une approbation) ou, sur {auto_plans}, en pilote automatique "
                 "(remplacement automatique ; le propriétaire confirme avec son mot de passe)."),
            ],
        },
        "plans": {
            "title": "Offres, crédits et facturation",
            "p": [
                ("Les quotas de l'offre se renouvellent à chaque période de facturation, et ceux qui ne sont pas "
                 "utilisés expirent ; les offres annuelles sont payées une fois par an avec un quota mensuel (jusqu'à "
                 "{save_pct} % de moins que douze paiements mensuels). Les crédits et les packs de publications "
                 "achetés sont reportés. Sur l'offre Gratuit, les {free_credits} crédits sont accordés une seule fois et "
                 "les {free_publishes} publications se renouvellent chaque mois ; les images créées avec cette offre "
                 "portent un filigrane incrusté. Prix : [tarifs](/#pricing)."),
            ],
            "trial": ("{trial_plans} comprennent un essai de {trial_days} jours, une seule fois par espace de travail "
                      "et uniquement s'il n'a jamais eu d'abonnement. Une carte est requise ; si aucune n'est "
                      "enregistrée à la fin de l'essai, celui-ci est annulé."),
            "ov_h": "Dépassement",
            "ov_on": ("Le dépassement est proposé. Il reste désactivé pour chaque espace de travail tant que son "
                      "propriétaire (ou un membre disposant de [[perm.billing.plan]]) ne l'active pas dans [[bill.nav]] "
                      "avec un plafond mensuel compris entre {cap_min} et {cap_max} ; au-delà du quota, les unités "
                      "supplémentaires sont facturées à l'unité, hors TVA, et les requêtes sont refusées une fois le plafond atteint. Il "
                      "n'est jamais disponible sur l'offre Gratuit."),
            "ov_off": ("Le dépassement n'est pas proposé actuellement : lorsqu'un quota est épuisé, les images IA, la "
                       "vidéo et la publication s'arrêtent jusqu'à la période suivante ou jusqu'à l'achat d'un pack ; "
                       "un espace de travail ne paie donc jamais plus que son offre et les packs qu'il achète. Si le "
                       "dépassement est proposé ultérieurement, il restera désactivé pour chaque espace de travail tant "
                       "que le propriétaire ne l'aura pas activé, toujours avec un plafond mensuel compris entre "
                       "{cap_min} et {cap_max}, et jamais sur l'offre Gratuit."),
            "vat_h": "Prix et TVA",
            "vat": [
                ("Les prix sont fixés hors TVA dans Stripe. La page publique des tarifs montre aux consommateurs le "
                 "total TTC, avec la TVA de leur pays (celle de Chypre, {cy_rate} %, lorsque le pays est inconnu) ; "
                 "les entreprises peuvent passer aux prix hors TVA (« {biz_toggle} »). Au paiement, Stripe calcule le "
                 "montant final à partir de l'adresse de facturation et du numéro de TVA : un numéro de TVA valide "
                 "d'un autre pays de l'UE donne lieu à l'autoliquidation, et les entreprises établies à Chypre paient "
                 "{cy_rate} % de TVA. La liste des offres de la vue [[bill.nav]] du studio fonctionne de la même "
                 "façon : par défaut, les prix TTC avec la TVA du pays détecté, et les prix hors TVA avec la même "
                 "case « {biz_toggle} »."),
                ("Les paiements, les factures et le portail client ([[bill.manage]]) sont gérés par Stripe ; un "
                 "changement d'offre ou de crédits prend effet lorsque le webhook signé de Stripe confirme le "
                 "paiement."),
            ],
        },
        "api": {
            "title": "API et MCP",
            "p": [
                ("Sur {api_plans} : une API REST sous /api/v1 et un serveur MCP à l'adresse /mcp (Streamable HTTP) "
                 "pour les assistants IA. Les clés sont créées dans [[ag.apiKeys]] par les utilisateurs disposant de "
                 "[[perm.keys.manage]] (session du studio), avec une ou plusieurs portées ({scopes}) ; un espace de "
                 "travail peut avoir jusqu'à {max_keys} clés. Une clé agit au nom de l'utilisateur qui l'a créée, "
                 "jamais au-delà de ses autorisations et de ses accès clients actuels, et cesse de fonctionner "
                 "lorsque cet utilisateur quitte l'espace de travail."),
                ("Envoyez la clé uniquement dans l'en-tête Authorization: Bearer, jamais dans une URL. Chaque clé "
                 "peut effectuer {api_rate} requêtes par minute ; les tentatives échouées répétées sont limitées par "
                 "adresse IP du client."),
            ],
        },
        "security": {
            "title": "Sécurité",
            "li": [
                ("Mots de passe : PBKDF2-SHA256 avec {pbkdf2} itérations et un sel propre à chaque mot de passe ; au "
                 "moins 8 caractères."),
                ("Sessions : un jeton signé en HS256 dans un cookie HttpOnly, SameSite=Lax (Secure en HTTPS), "
                 "valable {session_days} jours ; [[ops.signOutAll]], un changement ou une réinitialisation du mot de "
                 "passe et un changement de rôle invalident toutes les sessions antérieures."),
                ("Connexion en deux étapes : TOTP avec des codes à {mfa_digits} chiffres et {recovery} codes de "
                 "récupération à usage unique ([[ops.mfaSetup]]) ; obligatoire en production pour la console de "
                 "l'administrateur de la plateforme."),
                ("Les secrets stockés (jetons d'accès aux réseaux, clés personnelles de fournisseurs) sont chiffrés "
                 "en AES-256-GCM ; les clés API ne sont stockées que sous forme d'empreintes et ne sont affichées "
                 "qu'une seule fois."),
                ("Les requêtes que le serveur envoie vers des URL fournies par les utilisateurs passent par une "
                 "protection contre les attaques SSRF : adresses publiques uniquement, connexion directe à l'adresse "
                 "IP vérifiée (pas de DNS rebinding), nouvelle vérification à chaque redirection, avec des limites de "
                 "taille et de durée."),
                ("Les pages envoient une Content-Security-Policy avec un nonce de script propre à chaque réponse ; "
                 "les valeurs du studio rendues en HTML sont échappées."),
            ],
        },
        "privacy": {
            "title": "Confidentialité, données et cookies",
            "p": [
                ("Les données des espaces de travail sont hébergées par {host_provider} dans l'UE ({host_location}, "
                 "{host_region}). Les consignes et les éléments de marque sont envoyés à des fournisseurs d'IA pour "
                 "générer les textes, les images et les vidéos ; certains d'entre eux se trouvent hors de l'UE. "
                 "Détails, sous-traitants et droits : [politique de confidentialité](/privacy)."),
                ("Le propriétaire peut exporter l'espace de travail ([[ops.export]], un fichier ZIP contenant les "
                 "marques, les campagnes, les posts et les médias) ou l'effacer ([[ops.delete]] : mot de passe, le "
                 "mot DELETE et, si elle est activée, le code de connexion en deux étapes ; les membres, les marques, "
                 "les médias et les connexions sont supprimés et l'abonnement est résilié)."),
                ("AdPilot ne dépose aucun cookie de suivi, de mesure d'audience ou publicitaire ; aucun consentement "
                 "n'est donc demandé, et un court avis le précise. Ce qu'AdPilot enregistre dans le navigateur :"),
            ],
        },
        "legal": {
            "title": "Rétractation, signalements et transparence de l'IA",
            "li": [
                ("Rétractation (consommateurs de l'UE, 14 jours) : le bouton « {withdraw_label} » en bas de chaque "
                 "page et [[bill.withdraw]] dans [[bill.nav]] ouvrent la [page de rétractation](/withdraw). Lorsque "
                 "le consommateur a demandé un démarrage immédiat, la part de la période déjà utilisée et les crédits "
                 "consommés restent dus, et le reste est remboursé ; l'espace de travail passe ensuite à l'offre "
                 "Gratuit."),
                ("Contenus illicites (règlement européen sur les services numériques) : n'importe qui peut les "
                 "signaler, sans compte, sur la [page de signalement](/report)."),
                ("Transparence de l'IA (article 50, paragraphe 2, du règlement européen sur l'IA) : les créations "
                 "comportant une image générée par IA, les fonds générés et chaque vidéo rendue qui contient des "
                 "séquences IA, une image générée ou une voix off de synthèse portent le type de source numérique "
                 "IPTC dans les métadonnées XMP : trainedAlgorithmicMedia pour la sortie brute d'un modèle (fonds, "
                 "clips vidéo générés, le clip « Animer », spots avec présentateur) et compositeSynthetic pour les "
                 "compositions qui comportent une partie générée (créations, images du studio photo produit avec une "
                 "scène générée, spots assemblés). Une image ou un spot sans élément généré n'est pas marqué. Les "
                 "textes générés sont accompagnés d'un enregistrement de provenance (ai_generated, "
                 "digitalSourceType, generator, created) dans les réponses REST et MCP, dans le téléchargement ZIP "
                 "du studio (copy.csv et provenance.json) et dans l'export de données ; les images du studio photo "
                 "produit et les vidéos rendues portent le même enregistrement dans les résultats de leurs tâches, "
                 "et celui d'un spot avec présentateur indique aussi deep_fake: true. À la publication, AdPilot "
                 "active l'étiquette de contenu IA propre au réseau lorsque son API en propose une "
                 "({ai_label_networks})."),
                ("Mention visible (article 50, paragraphe 4) : signaler un contenu synthétique réaliste incombe à "
                 "l'éditeur. [[kit.aiLabel]] dans [[nav.brandkit]] (désactivée par défaut) ajoute une mention à "
                 "chaque légende qu'AdPilot met en file d'attente pour cette marque, dans la première langue de la "
                 "marque ou avec le texte propre à la marque ; les légendes restent inchangées tant que l'option est "
                 "désactivée. Le formulaire du spot avec présentateur indique si la mention est activée pour la "
                 "marque choisie."),
                ("Fournisseur : {company}, {email}. Tous les détails : [mentions légales](/legal), [conditions "
                 "générales](/terms)."),
            ],
        },
    },
}
