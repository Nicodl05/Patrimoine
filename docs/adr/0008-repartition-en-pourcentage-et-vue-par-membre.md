# ADR 0008 — Répartition en pourcentage et vue par membre

Statut : accepté

## Contexte

Les deux membres ne paient pas forcément à parts égales (le prêt, par exemple), et chacun veut voir
son propre budget et son propre patrimoine.

## Décisions

- Mode de répartition `percent`, en points de base (somme 10 000), sur toute ligne commune. Seule la
  part du premier membre est stockée. Le centime restant va au premier membre.
- `?member=<id>` sur `GET /api/budget` et `GET /api/investments` : tout est recalculé côté serveur.
  Les écritures répondent toujours avec la vue du foyer.
- Dans la vue d'un membre, une ligne de budget garde le montant saisi et les deux parts ; son montant
  mensuel et les totaux ne comptent que la part du membre.
- Les placements, biens et crédits communs restent partagés 50/50, quelle que soit la répartition du
  prêt dans le budget. Leurs valeurs affichées sont des moitiés : elles ne servent pas à la saisie.
- Les centimes impairs sont distribués en alternance, pour que les totaux d'un membre soient ceux de
  la vue du foyer.
- Prix d'achat immobilier total : absent si un bien ayant une valeur n'a pas de prix d'achat.
- Le CSV d'import du budget ne propose pas les pourcentages.
