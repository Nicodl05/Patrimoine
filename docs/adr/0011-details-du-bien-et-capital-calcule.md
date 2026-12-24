# ADR 0011 — Détails du bien et capital restant dû calculé

Statut : accepté. Complète l'ADR 0006.

## Contexte

Il faut pouvoir saisir et corriger les informations de l'appartement, du crédit et des assurances,
et éviter de ressaisir le capital restant dû chaque mois.

## Décisions

- Tous les champs ajoutés sont facultatifs. `property` (placement immobilier) est remplacé en entier
  quand il est envoyé ; il est ignoré pour les autres types. Sans périodicité, l'assurance habitation
  est mensuelle.
- `balance_mode` d'un crédit : `manual` (défaut, données existantes) ou `auto`. En `auto`, le capital
  restant dû et la mensualité saisis sont ignorés.
- Calcul : taux mensuel = taux annuel / 12, mensualité constante et intérêts arrondis au centime
  (demi supérieur), la dernière échéance absorbe l'écart. Échéance le même jour chaque mois, ou le
  dernier jour d'un mois plus court ; elle est comptée payée le jour même. Assurance non comprise.
- Un crédit automatique n'enregistre pas de relevé : son historique est calculé à la lecture depuis le
  passage en automatique (`auto_since`). Les relevés antérieurs ne sont pas réécrits. Corriger les
  conditions du prêt recalcule cette partie.
- Au retour en manuel, l'historique calculé est enregistré comme des relevés ordinaires.
- Aucune ligne de budget n'est créée à partir du crédit ou des assurances.
