# ADR 0006 — Lignes de détention, réimport et variation du mois

Statut : accepté

## Stockage des quantités et des prix

Texte décimal exact (`Decimal`), et non des entiers (1e-8, micro-euros) comme l'annonçait la
spécification §5 : mêmes valeurs exactes, sans conversion d'échelle. La spécification est alignée.

- Des contraintes `CHECK` (migration 0007) refusent un texte qui n'est pas un décimal simple ;
  `PRAGMA integrity_check` les vérifie aussi à la restauration d'une sauvegarde.
- À la lecture, une valeur illisible ne fait pas échouer le portefeuille : la ligne vaut 0, les
  champs concernés sont vides et la dernière valeur connue du placement est conservée. La ligne se
  répare par saisie, réimport ou suppression.

## Réimport

- Un cours daté après la date du fichier est conservé, avec un avertissement, sauf demande
  explicite (`overwrite_newer_price`). Quantité, prix d'achat et nom sont mis à jour.
- Le relevé est daté de la date des cours si elle suit le dernier relevé, sinon du jour.

## Variation du mois et suppressions

Un placement ou un crédit supprimé (suppression douce) sort à la fois de la valeur actuelle et de la
base : le patrimoine net baisse sans que la variation du mois le montre. L'annulation rétablit les
deux. Une ligne supprimée d'un placement conservé compte, elle, comme une baisse de valeur.
