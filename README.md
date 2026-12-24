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

## Placements et patrimoine

La page Invest affiche la vue Carte : patrimoine net (immobilier et crédit compris), variation du mois, détail par classe et lignes de détention.

Les positions d'un PEA ou d'un CTO peuvent être importées depuis le fichier CSV du courtier, avec aperçu (désactivé en mode démo). Aucun cours n'est récupéré automatiquement : les prix se mettent à jour en réimportant le CSV ou à la main, ligne par ligne.

## Pas encore fait

- Export CSV des placements.
- Sauvegarde et restauration : aucune commande ni écran pour l'instant.
