# ADR 0003 — Arrondis, répartition, migrations et premier lancement

Statut : proposé

## Arrondi par ligne

Chaque ligne est ramenée à un montant mensuel arrondi au centime, puis les totaux additionnent
ces montants. L'écran reste cohérent (la somme des lignes affichées égale le total), au prix d'un
écart possible de quelques centimes avec un arrondi de la seule somme.

## « Selon les revenus » avec un seul revenu

La répartition suit le prorata des revenus qui comptent. Si un seul membre a un revenu, il porte
toute la ligne commune (l'autre a une part de 0). Le repli en 50/50 ne s'applique que si aucun
des deux membres n'a de revenu, comme le prévoit la spécification (section 5).

## Pas de migration descendante

Les migrations Alembic n'ont pas de `downgrade`. Un retour en arrière passe par la restauration
d'une sauvegarde faite avant la mise à jour ; une sauvegarde plus récente que le code est refusée.

## Pas de jeton de premier lancement

La route de premier lancement est ouverte tant qu'aucun membre n'existe, sans jeton. Risque
accepté : l'application n'écoute que sur `127.0.0.1`, et le premier lancement est fait aussitôt
après le démarrage. À réexaminer avant toute ouverture au réseau.

## Protection des connexions et mode démo

- Le compteur global d'échecs ne bloque pas un membre qui donne le bon mot de passe tant que son
  propre compteur est sous le seuil ; tout essai raté reçoit la même réponse, nom connu ou non.
- Les mots de passe publics de la démo sont refusés hors démo, à la saisie et au démarrage.
- Une sauvegarde porte son mode (démo ou réel) et ne se restaure que dans le même mode.
