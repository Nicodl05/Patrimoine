# ADR 0012 — Sauvegarde automatique quotidienne

Statut : proposé

## Décision

- Même format chiffré que la sauvegarde de l'ADR 0007 : la restauration passe par le même écran.
- Phrase secrète lue dans `~/.config/foyer/backup-passphrase` (montage en lecture seule), 20
  caractères au moins, jamais journalisée. Fichiers écrits dans `~/FoyerSauvegardes`.
- Vérification au démarrage puis toutes les heures ; nouvelle copie si la dernière a plus de 24 h.
- Écriture atomique, droits 0600, nom `foyer-auto-<horodatage UTC>.foyerbak`.
- Conservation 30 jours, mais les 7 copies les plus récentes sont toujours gardées, quelle que
  soit leur date. Seuls les fichiers de ce nom sont supprimés.
- Une copie datée de plus d'une heure dans le futur (horloge déréglée) est ignorée : ni dernière
  réussite, ni comptée parmi les 7, ni supprimée.
- Aucune copie tant que les comptes n'existent pas : après une perte du volume, une base vide ne
  doit pas devenir la sauvegarde la plus récente.
- La dernière réussite est déduite des fichiers, sans rien stocker en base : aucune migration.
- La copie prend une place partagée au portail de restauration (ADR 0007) : elle ne chevauche
  jamais un échange de base.
- État : `GET /api/backup/status`. Rien n'est écrit en mode démo.

## Limites

- La phrase secrète est en clair sur la machine hôte : la sauvegarde protège les copies sorties
  de la machine, pas un accès au compte de la personne.
- Le dossier est sur le même disque que la base : en copier un fichier ailleurs reste nécessaire.
- La restauration par l'écran est limitée à 23 Mio (ADR 0007).
- Pensé pour Docker Desktop sur macOS ; sous Linux, les droits de l'utilisateur 10001 sont à
  régler à la main.
