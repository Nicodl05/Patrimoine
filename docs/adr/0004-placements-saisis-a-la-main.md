# ADR 0004 — Placements saisis à la main

Statut : proposé

## Écart avec la spécification

La spécification classait le patrimoine dans « Plus tard ». Décision du couple : ajouter un écran
Invest, en saisie manuelle uniquement, sans cours ni appel extérieur. L'import et l'export CSV des
placements attendent un fichier exemple.

## Historique

- La valeur d'un placement est toujours celle de son relevé le plus récent. Corriger ou supprimer
  ce relevé change donc la valeur courante ; le dernier relevé restant ne se supprime pas.
- Un relevé par jour (heure de Paris), le dernier l'emporte. Une date passée (depuis 2000) peut
  être corrigée ou ajoutée.
- La courbe donne le total à la fin de chaque mois, la dernière valeur connue étant reportée.
- Un placement supprimé disparaît aussi de la courbe ; « Annuler » le ramène pendant 24 heures.

## Parts communes

Le total commun (valeur, puis versement mensuel) est partagé 50/50 une seule fois ; le centime
restant va au premier membre.

## Répartitions et comptes prévus

- Type supplémentaire : SCPI.
- Chaque placement porte deux répartitions facultatives, saisies à la main (zones géographiques,
  classes d'actifs), en points de base, de total au plus 100 % ; le reste est « non affecté ».
  Une SCPI est créée par défaut à 100 % en immobilier.
- Les ventilations tombent juste au centime (plus forts restes).
- Quatre placements communs à 0 (Assurance-vie, PEA, CTO, SCPI) sont créés au premier lancement,
  ou par la migration 0005 pour un foyer qui n'a aucun placement. Jamais recréés ensuite.
