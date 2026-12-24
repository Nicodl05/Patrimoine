# 0014 - Crédit et ligne de remboursement

## Contexte

Un crédit est un placement négatif, sans lien avec un bien. Il est remboursé par une ligne du budget, dont la répartition dit qui porte la dette.

## Décision

- `loans.repayment_line_id` : choix facultatif d'une ligne de dépense.
- Sans choix (ou ligne supprimée), la liaison est calculée à la lecture, jamais enregistrée : une seule ligne de la box Logement au libellé « prêt », « crédit » ou « emprunt », hors assurance. Les lignes n'ont pas de type : l'import CSV range le type LOAN dans Logement.
- Part de chacun : propriétaire du crédit, puis parts saisies, puis ligne liée, puis ancienne règle par défaut. Une ligne commune à 0 sans pourcentages ne dit rien.
- Pas de clé étrangère : l'ajouter recréerait la table `loans` et effacerait l'historique en cascade. La purge du démarrage vide les références aux lignes supprimées (SQLite peut réattribuer leur identifiant).

## Conséquences

Les parts d'un crédit commun sans parts saisies peuvent changer après mise à jour, dès qu'une ligne est liée. En vue d'un membre, la mensualité de la ligne est sa part selon le budget.
