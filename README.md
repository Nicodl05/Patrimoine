# Foyer

Application privée de finances du foyer, pour deux personnes. Spécification : [`docs/SPEC.md`](docs/SPEC.md).

## Prérequis

- Docker avec Docker Compose.
- Pour le développement : `make`, [uv](https://docs.astral.sh/uv/) et Node.js 22.22.2 ou plus, puis `npm ci` dans `frontend/`.

## Démarrer

```sh
docker compose up -d
```

Ouvrir <http://localhost:8000>.

**Au premier lancement, créez tout de suite les 2 comptes** : tant qu'ils n'existent pas, la première personne qui ouvre la page peut les créer.

Après une mise à jour du code : `docker compose up -d --build`.

## Commandes

| Commande     | Effet                                                  |
| ------------ | ------------------------------------------------------ |
| `make demo`  | mode démo (couple fictif, base séparée), en local      |
| `make dev`   | backend et frontend avec rechargement                  |
| `make test`  | tests backend et frontend                              |
| `make lint`  | vérifications de style et de types                     |
| `make build` | construit l'image de production                        |

`make dev` et `make demo` servent l'interface sur <http://localhost:5173> (port affiché par Vite). Comptes de démo, publics : `Nico` / `demo-foyer-lapin-bleu` et `Maëlys` / `demo-foyer-tortue-verte`.

## Mot de passe oublié

```sh
docker compose exec app foyer reset-password <prénom>
```

## Données

La base est dans le volume Docker `foyer-data` (nom complet : `foyer_foyer-data`), monté sur `/data`. `docker compose down` le conserve ; `docker compose down -v` **efface les données**.

## Sauvegarde automatique

Chaque jour, une copie chiffrée de la base est écrite dans `~/FoyerSauvegardes` (fichiers `foyer-auto-AAAAMMJJTHHMMSSZ.foyerbak`, heure UTC). L'app vérifie au démarrage puis toutes les heures, et sauvegarde si la dernière copie a plus de 24 h. Les copies de plus de 30 jours sont supprimées, mais les 7 plus récentes sont toujours gardées. Les copies datées dans le futur (horloge déréglée) sont ignorées, et conservées. Vos autres fichiers du dossier ne sont pas touchés. Rien n'est écrit en mode démo, ni tant que les 2 comptes n'existent pas.

La sauvegarde reste désactivée tant que la phrase secrète n'existe pas. Créez-la vous-même, dans votre terminal (elle ne s'affiche pas, 20 caractères au moins) :

```sh
mkdir -p ~/.config/foyer ~/FoyerSauvegardes
chmod 700 ~/.config/foyer ~/FoyerSauvegardes
(
  umask 077
  printf 'Phrase secrète : '; IFS= read -rs a; echo
  printf 'Encore une fois : '; IFS= read -rs b; echo
  if [ "$a" = "$b" ] && [ "${#a}" -ge 20 ]; then
    printf '%s' "$a" > ~/.config/foyer/backup-passphrase && echo "Phrase enregistrée."
  else
    echo "Saisies différentes ou trop courtes : rien n'est enregistré."
  fi
)
chmod 600 ~/.config/foyer/backup-passphrase
```

Puis lancez ou mettez à jour l'app avec `docker compose up -d --build`. Si elle tournait déjà dans cette version, `docker compose restart app` suffit pour sauvegarder tout de suite (sinon, dans l'heure).

**Notez la phrase dans un gestionnaire de mots de passe** : sans elle, les sauvegardes sont illisibles. Le dossier est sur le même disque que l'app : copiez-en régulièrement un fichier ailleurs.

Ces dossiers sont prévus pour Docker Desktop sur macOS. Sous Linux, le conteneur (utilisateur 10001) doit pouvoir lire le fichier de phrase et écrire dans le dossier de sauvegarde.

### Restaurer

1. Sur une installation neuve, créez d'abord les 2 comptes.
2. Dans Paramètres, section sauvegarde, choisissez « Restaurer ».
3. Sélectionnez un fichier de `~/FoyerSauvegardes` (la date est dans son nom), saisissez le mot de passe de votre compte et la phrase secrète de sauvegarde.

Toutes les données sont remplacées et les sessions sont fermées. Reconnectez-vous avec les prénoms et mots de passe en vigueur à la date de la sauvegarde. Si la phrase a changé depuis, il faut celle en vigueur à la date du fichier.

## Placements et patrimoine

La page Invest affiche la vue Carte : patrimoine net (immobilier et crédit compris), variation du mois, détail par classe et lignes de détention.

Les positions d'un PEA ou d'un CTO peuvent être importées depuis le fichier CSV du courtier, avec aperçu (désactivé en mode démo). Aucun cours n'est récupéré automatiquement : les prix se mettent à jour en réimportant le CSV ou à la main, ligne par ligne.

## Pas encore fait

- Export CSV des placements.
