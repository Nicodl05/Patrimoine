# ADR 0009 — Mode simulation du budget

Statut : accepté

## Contexte

On veut essayer une hypothèse sans l'enregistrer. L'enregistrement automatique reste le défaut.

## Décisions

- Le navigateur garde la liste des modifications essayées et la renvoie entière à chaque calcul :
  pas de brouillon stocké côté serveur, les calculs restent dans le domaine.
- `POST /api/budget/simulate` applique les opérations dans une transaction toujours annulée.
  `POST /api/budget/apply` les applique toutes ou aucune.
- Les éléments créés portent un identifiant temporaire négatif (-1 à -9 999 999), rendu tel quel par
  la simulation. Les lignes copiées par une duplication reçoivent un identifiant négatif dérivé de
  celui de la box et de la ligne source.
- Un élément supprimé entre-temps fait échouer l'application (409, `operation_index`). Une
  modification concurrente d'un élément toujours présent n'est pas détectée : les champs envoyés
  l'emportent.
- 500 opérations et 512 Ko au maximum par requête.
