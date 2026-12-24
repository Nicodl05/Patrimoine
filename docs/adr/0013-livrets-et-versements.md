# ADR 0013 : livrets et versements

## Décision

- Trois types ajoutés : `livret_a`, `ldds`, `livret_jeune`. Le type existant `livret` désigne tout autre livret : aucune donnée à migrer (colonne texte sans contrainte).
- Par défaut à la création, un livret est classé en cash, zone France. Les placements existants ne changent pas.
- Le Livret Jeune ne peut pas être commun, y compris dans une sauvegarde restaurée.
- `POST /api/investments/{id}/deposits` `{amount_cents}` ajoute (ou retire, si négatif) un montant à la valeur, côté serveur. Refusé sous 0 et sur un placement composé de lignes.

## Conséquences

- Le versement n'est pas journalisé à part : seul l'instantané du jour est mis à jour.
- Le versement mensuel reste informatif, il n'augmente pas la valeur.
- Une sauvegarde contenant les nouveaux types est refusée par une version antérieure de l'application.
