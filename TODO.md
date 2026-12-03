# Logger Client

Client bureautique Python + PySide6, sur le modèle de
[Statemachine Designer](/home/pierre/workspace/eclipse/statemachine_designer).
Le logger côté application est celui de
[Foundation `src/util/logger`](https://github.com/pierre-quelin/Foundation/tree/main/src/util/logger)
et s'appuie sur spdlog.

## Décisions

- Cible initiale : Sample, l'application template de Foundation ; étendre ensuite
  aux autres applications Foundation compatibles. Plateformes visées : Linux et
  Windows.
- La version Python doit être directement opérationnelle et constitue le
  livrable principal du MVP ; les versions natives générées par GitHub Actions
  sont complémentaires et ne bloquent pas le client Python.
- Référence de compatibilité Python : la version fournie par Debian stable ;
  valider les dépendances PySide6 sur cette version et viser la même version
  CPython sous Windows.
- Priorité : mise au point live d'abord, analyse postmortem ensuite.
- Vue live initiale : console centrale, barre de connexion/état, panneau des
  modules/niveaux et saisie de commandes. Le panneau droit regroupe les filtres
  locaux (sélection multiple de modules et de niveaux) et les niveaux distants,
  présentés dans des sections séparées.
- Afficher les lignes reçues dans leur format d'origine et ne colorer que le
  nom du niveau reconnu (`info`, `warning`, `error`, etc.). La console suit les
  nouvelles traces tant qu'elle est en bas ;
  remonter dans l'historique suspend le suivi et revenir en bas le reprend.
- Les filtres locaux par module permettent une sélection multiple ; le niveau
  reste un filtre à sélection unique.
- Limiter le nombre de lignes conservées en mémoire, avec une limite réglable
  dans les préférences.
- Protocole live : deux ports TCP consécutifs ; le port de traces est configurable
  et le port commandes est le port suivant. Prévoir une valeur par défaut.
- Pour le MVP, garder la syntaxe des commandes existantes mais remplacer
  l'habillage Telnet par un canal TCP texte délimité par lignes. La compatibilité
  Telnet n'est pas requise ; le diagnostic manuel reste possible avec `nc`.
- Échanges encodés en UTF-8, lignes terminées par LF (CRLF accepté en réception).
  Chaque réponse de commande se termine par une ligne seule `.` ; ce marqueur est
  réservé au protocole et les lignes vides du contenu sont préservées.
- Port actuel Foundation : 8023 pour le flux combiné ; proposition initiale
  8023 pour les traces et 8024 pour les commandes, à confirmer lors de la
  séparation.
- Mémoriser les dernières cibles, comme les derniers fichiers ouverts.
- À la connexion, récupérer les sous-modules et leurs niveaux via le canal
  commandes. Un logger est enregistré dès sa construction, sans émission de
  trace nécessaire.
- Première version sans authentification ni chiffrement ; le serveur doit être
  accessible en local et sur le réseau. La sécurisation reste à étudier.
- Foundation peut désactiver le service socket par configuration du logger,
  notamment en situation extrême ; le client doit alors signaler clairement
  l'indisponibilité du service.
- Premier format de fichier postmortem : format spdlog actuel,
  `[%Y-%m-%d %H:%M:%S.%e][%t][%n][%^%l%$] %v`.

## Plan priorisé

### P0 — Contrat et tests indépendants de Foundation

- [x] Définir le contrat réseau attendu : port de traces par défaut (8023
      proposé), port commandes adjacent, commandes existantes, encodage UTF-8,
      délimitation des lignes, fin des réponses multilignes, erreurs et
      désactivation du service.
- [x] Créer dans les tests du client un faux serveur TCP avec ports traces et
      commandes distincts, capable d'envoyer des traces et de répondre aux
      commandes selon ce contrat.
- [x] Ajouter des tests unitaires pour le découpage des données TCP en lignes
      (paquets fragmentés ou regroupés), les réponses de commandes, le format
      spdlog et les lignes mal formées.
- [x] Ajouter des tests d'intégration contre le faux serveur : connexion aux
      deux ports, commandes/niveaux, découverte avant première trace, réponses
      multilignes et diffusion de traces. Couvrir les erreurs et une réponse
      interrompue dans les tests unitaires.

### P1 — Client live prêt sur faux serveur

- [x] Créer l'application Python + PySide6 pour Linux et Windows, en reprenant
      l'organisation générale de Statemachine Designer.
- [x] Fournir un parcours d'installation et de lancement Python opérationnel
      sous Debian stable en reprenant celui de Statemachine Designer
      (environnement virtuel, installation des dépendances et lancement Python).
- [x] Permettre de saisir une cible (hôte et port de traces ; port commandes
      calculé comme port de traces + 1) et mémoriser les dernières cibles.
- [x] Se connecter aux deux ports et afficher les traces ; signaler clairement
      les erreurs et l'indisponibilité du service socket.
- [x] Ajouter une saisie pour les commandes logger existantes ; conserver les
      lignes de traces reçues et appliquer une couleur selon leur niveau.
- [x] Ajouter le défilement automatique, la pause/reprise du défilement, les
      filtres locaux par module/niveau et une limite réglable de lignes en
      mémoire.
- [x] À la connexion, charger les sous-modules et leurs niveaux ; permettre de
      modifier le niveau d'un sous-module et transmettre la commande au logger.
- [x] Gérer séparément l'état des connexions traces et commandes, ainsi que la
      déconnexion et la reconnexion, sans bloquer l'interface.
- [ ] Lire les sockets hors du thread graphique et regrouper les mises à jour
      affichées ; définir et signaler le comportement en cas de surcharge
      (par exemple conserver les traces les plus récentes).
- [x] Valider le MVP et toute la suite de tests contre le faux serveur, sans
      dépendre d'une modification préalable de Foundation.
- [ ] Exécuter les tests sur Debian stable et sous Windows avec la version
      CPython de référence.

### P2 — Modifier Foundation et intégrer avec Sample

- [ ] Confirmer le port de base par défaut (8023 proposé) et réserver le port
      suivant pour les commandes.
- [ ] Séparer les serveurs TCP de traces et de commandes ; démarrer/arrêter les
      deux comme un service cohérent. Si l'un des ports ne peut pas être ouvert,
      libérer l'autre et signaler l'erreur.
- [ ] Implémenter le contrat convenu : syntaxe de commandes inchangée, transport
      TCP texte délimité par lignes, réponses multilignes et erreurs cadrées.
- [ ] Vérifier que la commande d'inventaire renvoie immédiatement tous les
      loggers construits, même s'ils n'ont pas encore émis de trace.
- [ ] Relier l'activation/désactivation et le port de base à la configuration
      Foundation existante.
- [ ] Ajouter des tests Foundation ciblés : allocation des ports, flux de
      traces, commandes/niveaux, inventaire avant première trace, désactivation
      et échec d'ouverture d'un port.
- [ ] Exécuter les tests du client contre Foundation puis vérifier le parcours
      live de bout en bout avec Sample.

### P3 — Analyse postmortem

- [ ] Ouvrir un fichier de logs Foundation hors connexion et afficher ses traces
      dans la vue de l'application, sans charger tout le fichier en mémoire.
- [ ] Interpréter le format spdlog actuel ; garder le texte brut si une ligne ne
      correspond pas au format attendu.
- [ ] Ajouter la recherche dans les traces.

### P4 — Améliorations

- [ ] Ajouter le workflow GitHub de génération de versions natives lorsque le
      workflow en cours pour Statemachine Designer sera prêt ; conserver la
      version Python comme mode d'utilisation autonome.
- [ ] Permettre de mettre en sourdine un sous-module dans l'affichage client.
- [ ] Permettre d'assigner des couleurs par mots-clés.
- [ ] Rendre configurable le format des dates, en cohérence avec le `.ini`
      Foundation.
- [ ] Étudier la sécurisation du contrôle et du flux live : authentification et
      chiffrement côté serveur C++ ; validation TLS et gestion sûre des
      identifiants côté client Python. En attendant, avertir que les échanges
      réseau sont en clair et que les commandes ne sont pas authentifiées.
- [ ] Étudier l'interprétation de traces structurées, par exemple
      `[level:10]`, et un pseudo-oscilloscope des fvariables en fonction du temps.
