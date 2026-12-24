# ADR 0001 — Authentification et périmètre après la nouvelle spécification

Statut : proposé

## Contexte

La nouvelle version de `docs/SPEC.md` remplace celle sur laquelle le serveur avait été écrit.
La double authentification, les codes de secours, les appareils de confiance, le fichier de clé,
le mode serveur et Tailscale disparaissent. Rien n'était déployé : la migration initiale est
réécrite au lieu d'en ajouter une.

## Décisions et écarts par rapport à la spécification

1. **Politique de mot de passe plus stricte.** En plus des 12 caractères minimum (§6), on refuse
   les mots de passe courants (liste embarquée), ceux qui contiennent le prénom et ceux formés
   d'un seul caractère répété.
2. **Sessions.** 30 jours au plus, 12 heures sans activité. Cookie `foyer_session`, `HttpOnly` et
   `SameSite=Strict`, sans `Secure` : l'application n'est servie qu'en HTTP sur la boucle locale.
   La liste et la révocation de ses propres sessions sont conservées, bien que §4.5 ne les demande
   pas.
3. **Sans fichier de clé.** Le jeton CSRF est dérivé du jeton de session (dont la base ne garde
   que l'empreinte). Les compteurs de ralentissement sont indexés par l'empreinte SHA-256 de
   l'identifiant saisi : sans secret, une saisie courte pourrait être retrouvée par force brute à
   partir de la base ; les compteurs anciens sont purgés au démarrage après 24 heures.
4. **Membres.** Chacun peut modifier le prénom et la couleur des deux membres. Un mot de passe
   n'est modifiable que par son propriétaire, avec le mot de passe actuel ; toutes ses autres
   sessions sont alors fermées.
5. **Premier lancement.** Les deux comptes sont créés en une seule requête et une seule
   transaction, sans ouvrir de session.
6. **Sauvegardes (étape 3).** Le paquet `backup/` entier (format chiffré, contrôles,
   restauration) et le verrou du répertoire de données sont conservés et testés, sans commande ni
   route. Les messages d'erreur de ce paquet sont encore en anglais : à traduire avant de
   l'exposer.
7. **Tests.** `httpx2` est conservé à la place de `httpx` : le `TestClient` de Starlette signale
   `httpx` comme obsolète, ce qui fait échouer les tests (avertissements traités en erreurs).
