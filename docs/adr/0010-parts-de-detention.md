# ADR 0010 — Parts de détention des placements et crédits communs

Statut : accepté. Remplace le partage fixe à 50/50 de l'ADR 0008 pour les placements, biens et
crédits communs.

## Contexte

Les deux membres ne détiennent pas forcément un bien à parts égales (37 % et 63 %, par exemple).

## Décisions

- `ownership` sur les placements et les crédits communs : la part de chacun en points de base, somme
  10 000. Absente, elle vaut le défaut. Seule la part du premier membre est stockée.
- Défaut : 50/50 pour un placement. Un crédit suit le bien immobilier s'il n'en existe qu'un et qu'il
  est commun, sinon 50/50 ; `effective_ownership` donne les parts appliquées.
- Désigner un propriétaire efface les parts.
- La part du second membre est le complément exact : les deux montants s'additionnent au centime.
  Les restes d'arrondi sont reportés d'une position à la suivante, et la position garde le même sens
  d'arrondi sur tout son historique.
