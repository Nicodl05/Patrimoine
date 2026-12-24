# ADR 0007 — Sauvegarde et restauration depuis l'application

Statut : proposé

## Contrat

- `POST /api/backup/export` : mot de passe du compte et phrase secrète, réponse binaire
  `foyer-AAAA-MM-JJ.foyerbak`.
- `POST /api/backup/restore` : mot de passe du compte, phrase secrète, fichier en base64. Toutes
  les sessions sont fermées.
- Désactivées en mode démo.

## Restauration sans arrêter l'application

Toutes les vérifications se font sur une copie, pendant que l'application sert. Seul l'échange
est exclusif : les nouvelles requêtes attendent, les requêtes en cours se terminent (15 s au
plus, sinon réponse 429), le verrou du dossier de données passe en exclusif, les connexions sont
fermées, puis le fichier est remplacé atomiquement. L'ancienne base est gardée en
`.pre-restore-<horodatage>` et remise en place si la nouvelle ne s'ouvre pas. Si cette remise
en place échoue, la réponse le dit (l'état n'est pas confirmé) et un log critique est écrit.
Si le verrou partagé ne peut pas être repris, le processus s'arrête.

Les valeurs de la base restaurée (types, catégories, bornes) sont contrôlées avant l'échange.
Les copies `.pre-restore` sont débarrassées des sessions et tentatives de connexion, sauf celle
d'une base endommagée, gardée telle quelle. Elles sont supprimées au démarrage après 7 jours.

Cela suppose un seul processus serveur (un seul worker uvicorn). Un second serveur sur le même
dossier garde un verrou partagé et fait refuser la restauration.

## Limites

- Fichier de 23 Mio au plus (corps de 32 Mio sur la seule route de restauration) ; l'export est
  refusé au-delà, pour ne jamais produire une sauvegarde impossible à restaurer ici.
- La session est contrôlée avant de lire le corps de la restauration ; un seul envoi à la fois,
  à terminer en 60 s.
- Le mot de passe du compte partage son compteur d'échecs avec le changement de mot de passe ; la
  phrase secrète a le sien. La phrase secrète d'export n'est soumise qu'aux règles de longueur et
  de banalité.
- Les exports sont limités : au-delà de 5 par heure, délais croissants (429).
- Le coût de dérivation lu est fixé à celui écrit (`log2 N = 17`), pour tenir dans 512 Mo.
