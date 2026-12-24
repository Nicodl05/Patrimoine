# Foyer

Application web privée pour l'argent du quotidien d'un couple. Spécification : `docs/SPEC.md`.

**Étape en cours : 1** (mettre à jour quand une étape est acceptée ; détail en §7 du spec)

## Méthode
- Une étape à la fois : proposer un plan, attendre la validation, coder, puis s'arrêter.
- Prouver chaque critère « Terminé quand » de l'étape (réussi ou échoué, avec la commande ou la capture).
- Étape 1 : écran Budget en mode démo d'abord, validation visuelle avant la suite.
- Ne rien construire de la liste « Plus tard ».
- Pour chaque écran, regarder les captures en clair et en sombre à 375, 768 et 1440 px, et corriger ce qui paraît inachevé.
- En cas de doute, demander. Demander aussi avant d'ajouter une dépendance non prévue dans le spec.

## Langue
- Interface, messages et documentation en français.
- Code, noms de variables, commentaires et commits en anglais.

## Données
- Données de test et de démo fictives. Demander les chiffres de référence, ne pas les inventer.
- Ne jamais lire, afficher ni versionner `private/`, `.env`, les bases, les exports et les sauvegardes.

## Calculs
- Montants stockés en centimes entiers, jamais en nombres à virgule flottante.
- Tous les calculs côté serveur, dans `backend/src/foyer/domain/` ; l'interface ne fait qu'afficher.

## Sécurité
- Un compte par membre, mot de passe d'au moins 12 caractères (Argon2id), cookie de session protégé, ralentissement après plusieurs échecs.
- Aucune inscription après la création des deux comptes au premier lancement.
- Toutes les routes exigent une connexion, sauf la page de connexion, le premier lancement et le test de santé.
- Port publié sur `127.0.0.1` uniquement.
- Aucun appel sortant : polices, icônes et scripts sont inclus dans l'app.

## Commandes
- `make dev` : serveur et interface avec rechargement
- `make test`, `make lint` : doivent passer avant de déclarer une tâche terminée
- `make build` : image de production
