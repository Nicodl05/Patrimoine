# DESIGN — Vue « Carte » du patrimoine

Référence visuelle : `docs/maquette/carte-invest.png` (données fictives). Décisions retenues : `docs/adr/0005-vue-carte.md`.

Hypothèses (défauts recommandés, à confirmer, voir §9) : la vue remplace le haut de la page **Invest** ; l'Accueil garde son contenu ; les jetons de fond, de texte et la police s'appliquent à toute l'app.

## 0. Conflits avec les documents existants

| Sujet | Document actuel | Demande | Traitement proposé |
| --- | --- | --- | --- |
| Patrimoine, biens, dettes | SPEC §1 : « plus tard, à ne pas construire » | immobilier, crédit | amender SPEC §1 et §4.4, ADR 0005 |
| Cours de bourse, appel sortant | SPEC §1, §4.4, §6 : aucun | comparaison « live » | v1 sans réseau ; fournisseur plus tard avec un nouvel ADR |
| Fonds et lignes | CHARTE §2 (`#10131A`, `#191D27`…) | `#0E131A`, `#151C26`… | mettre la charte à jour |
| Police | CHARTE §2 : Bricolage Grotesque + Figtree | Schibsted Grotesk | idem |
| Thème par défaut | SPEC §3 : Automatique | sombre | sombre par défaut, les trois choix restent (amender SPEC §3) |
| Couleurs par type | CHARTE : couleurs de box réutilisées | couleurs de classe | jetons `--class-*` séparés ; les box ne changent pas |
| Étape en cours | CLAUDE.md : « M0 », cite SPEC §8.2 et §8.4 | SPEC parle d'« Étape 1 / 2 » et n'a pas ces sections | corriger CLAUDE.md (via `claude-builder`) |

## 1. Jetons

Déclarés dans `frontend/src/app.css` avec `light-dark(clair, sombre)`. Aucune couleur en dur dans un composant.

| Jeton | Rôle | Sombre | Clair |
| --- | --- | --- | --- |
| `--bg` | fond de page | `#0E131A` | `#EEF1F4` |
| `--card` | panneau | `#151C26` | `#FFFFFF` |
| `--line` | bordures (décoratives) | `#273142` | `#D6DDE6` |
| `--text` | texte | `#E9EEF5` | `#14213D` |
| `--muted` | texte secondaire | `#98A6BA` | `#526079` |
| `--soft` | survol, rail de jauge (nouveau) | `#1D2532` | `#E4E9EF` |
| `--ink-on-class` | texte sur tuile | `#0E131A` | `#0E131A` |

`--accent`, `--on-accent`, `--ok`, `--warn`, `--bad` : inchangés (CHARTE).

| Classe | Jeton | Tuile (deux thèmes) | Barre de liste en clair |
| --- | --- | --- | --- |
| Immobilier | `--class-real-estate` | `#8EA9CC` | `#4F719C` |
| PEA | `--class-pea` | `#E5B45A` | `#9A6B0E` |
| SCPI | `--class-scpi` | `#B5D2EA` | `#4A7FA8` |
| Cash | `--class-cash` | `#8FD3B6` | `#26805F` |
| CTO | `--class-cto` | `#E29A72` | `#B25A2B` |
| Crypto | `--class-crypto` | `#C6B0EA` | `#7A5CB8` |
| Crédit | `--class-loan` | `#B0616F` | `#9C4A59` |
| Assurance-vie (proposé) | `--class-life` | `#D9D98A` | `#77761F` |
| Autre (proposé) | `--class-other` | `#A9B4C6` | `#5F6B80` |

### Contrastes (calculés, formule WCAG)

- Texte : sombre 16,0 (fond) et 14,7 (panneau) ; clair 14,1 et 16,0.
- Texte secondaire : sombre 7,5 et 6,9 ; clair 5,6 et 6,3 ; sur `--soft` 6,2 et 5,2.
- `--accent`, `--ok`, `--warn`, `--bad` sur les nouveaux `--soft` : 4,8 au minimum. Tous ≥ 4,5.
- Encre `#0E131A` sur les couleurs de classe : 7,7 à 12,6 ; crédit 4,25, donc **jamais de texte sur `#B0616F`**.
- Couleurs de classe sur fond sombre : ≥ 3,9 (formes, AA 3:1).
- Couleurs de classe sur fond clair : **1,4 à 2,4, sous 3:1** (sauf crédit, 3,9). D'où la variante foncée pour les barres de liste en clair (3,8 à 5,2) et un contour de 1 px de cette variante sur les tuiles en clair.
- `--line` : 1,2 à 1,4 ; décoratif, aucun état ne repose dessus.
- Couleurs de box sur les nouveaux panneaux : ≥ 3,4.

### Règles

- Police : Schibsted Grotesk, incluse dans l'app (CSP `font-src 'self'`), paquet `@fontsource-variable/schibsted-grotesk`, version exacte figée (vérifier avec `npm view` au moment de l'ajout). Retire Figtree et Bricolage. `--font-display` = `--font-sans`.
- `tabular-nums` partout (déjà en place sur `html`).
- Patrimoine net : 56 px / 700 (32 px sous 640 px). Valeur de tuile : 26 px / 700. Liste : 16 px / 600, secondaire 12 px.
- Rayons de la maquette : tuiles 6 px, panneaux 8 px. Recommandation : garder les cartes à 18 px de la charte ailleurs, 6 px pour les tuiles seulement.
- **La CSP interdit les attributs `style`** : treemap et barre du crédit en SVG (attributs `x`, `y`, `width`, `height`).
- Mouvement : 150 à 200 ms à la sélection, rien si `prefers-reduced-motion`.

## 2. Écran

Ordre : en-tête, ligne treemap + liste, barre du crédit, détail de la classe choisie, puis le reste de la page Invest (évolution, par membre, zones, classes d'actifs).

### En-tête

- « Patrimoine net » (« · données fictives » en démo), montant = actifs − capital restant dû.
- Variation : « +2 310 € ce mois » (`--ok`), « −240 € » (`--bad`), « ±0 € » (`--muted`). Toujours un signe (`formatAmount` doit produire « + » et « − »).
- À droite : œil (masquer) et bascule « Thème clair / Thème sombre », visible à toutes les largeurs (aujourd'hui masquée sous `xl`).
- Sous-titre : « Actifs 370 000 € · la surface de chaque bloc est proportionnelle à son poids ».

### Treemap

- Actifs seuls, aire ∝ valeur, classes à 0 exclues. **Le crédit n'est jamais une tuile.**
- Disposition « squarified » écrite maison dans `lib/treemap.ts` (fonction pure, testée), sans `d3-hierarchy` : SPEC §6 limite à `d3-shape` et `d3-scale`.
- Calcul en pixels à partir de la largeur mesurée (`bind:clientWidth`), hauteur 440 px (ordinateur), 320 px (tablette), 260 px (téléphone). Intervalle 4 px.
- Chaque tuile est un `<svg>` imbriqué (le texte est rogné), rôle bouton, `aria-pressed`, nom accessible « PEA, 42 600 €, 12 % des actifs ».
- Contenu selon la taille : ≥ 110×64 px : « Classe · % » + montant ; ≥ 64×36 px : « % » seul ; en dessous : couleur seule. La liste porte toujours tout, et sert de cible équivalente (zone tactile).
- Sélection : double anneau (2 px `--bg` puis 2 px `--text`), lisible sur les deux thèmes. Focus clavier : contour `--accent`.

### Liste (~300 px)

- Ligne : barre de couleur 8×34 px, nom, « 12 % des actifs », valeur à droite, variation du mois. Hauteur ≥ 56 px, bouton avec `aria-pressed`.
- Ordre : valeur décroissante, crédit en dernier. (La maquette a un autre ordre, non significatif à confirmer.)
- Toutes les classes restent listées, même à 0 (atténuées, « 0 € »).
- Ligne crédit : « −212 000 € », « 57 % des actifs », « +840 € remboursés ».
- Sous 1024 px : liste sous la treemap, pleine largeur.

### Barre du crédit

- « Crédit immobilier restant », montant négatif, rail `--soft`, remplissage = capital ÷ actifs, « 57 % des actifs ».
- Cliquable : sélectionne « Crédit » (même état que la liste).
- Aucun crédit : barre absente, ligne de liste absente, lien « Ajouter un crédit » dans la section.

### Détail de la classe

- Une seule sélection partagée : tuile, ligne, barre. Initiale : dernière choisie (`localStorage`), sinon la plus grosse.
- Titre = classe. Une ligne par détention : nom, quantité × prix, valeur ; liquidités de l'enveloppe en dernier.
- Titres en direct : PRU, cours, plus-value latente en € et %, date du cours (« cours du 24/12/2026 »).
- C'est ici qu'on édite : réutiliser `InvestmentRow` / `InvestmentSheet` filtrés par classe, bouton « Ajouter » (classe pré-remplie). La liste plate actuelle des placements disparaît (une seule source d'édition).
- Le bloc « Total » et le camembert « par type » actuels sont remplacés ; les autres graphiques restent.

## 3. Cas limites

| Cas | Comportement |
| --- | --- |
| Classe vide | ligne atténuée, pas de tuile ; détail : phrase + bouton d'ajout |
| Aucun actif | pas de treemap, invitation à saisir ; part du crédit « – » |
| Une seule classe | une tuile pleine |
| Très petite tuile | voir seuils ; sous 2 px, dessinée à 2 px (exception à la proportionnalité) |
| Patrimoine net négatif | montant avec « − », en `--bad`, mention « crédit supérieur aux actifs » |
| Crédit > actifs | barre pleine, « 135 % des actifs » |
| Pas d'historique du mois précédent | « – ce mois », avec « historique à partir de janvier 2027 » au premier mois |
| Historique partiel | variation sur le périmètre comparable, mention « hors 2 nouvelles lignes » |
| Montants masqués | « •••• € » partout, y compris SVG et noms accessibles (`amountText`) ; les % et aires restent |
| Nom long, montant de 8 chiffres | troncature du nom avec titre accessible, montant jamais coupé |
| 360 px | pas de défilement horizontal |
| Chargement, erreur | états existants de la page Invest |

### Variation mensuelle

`valeur actuelle − dernière valeur connue au dernier jour du mois précédent` (jours Europe/Paris, depuis les relevés). C'est une **variation de patrimoine** (versements compris), pas une performance. Une ligne sans relevé antérieur, ou dont la base vaut 0 (placeholders), est « nouvelle » et exclue. Crédit : remboursé = ancien capital − capital actuel. Nette = variation des actifs + remboursé. Calculée dans `domain/`, en centimes.

## 4. Modèle de données

Existant : `investments` (une valeur par enveloppe, type, propriétaire, versement, répartitions) et `investment_snapshots`.

| Besoin | Manque | Proposition |
| --- | --- | --- |
| Lignes (ETF, actions, SCPI, crypto) | aucune notion de ligne | table `investment_lines` |
| Immobilier | pas de type | type `real_estate` : valeur estimée saisie, relevés existants ; prix d'achat facultatif |
| Crédit | aucune dette | tables `loans` et `loan_snapshots`, séparées pour ne pas fausser les sommes d'actifs |
| Cash | `livret` | classe Cash = livrets et comptes (libellé « Livret / compte ») |
| Liquidités d'enveloppe | absentes | ligne `kind = cash` |
| Crypto | valeur globale | lignes à quantité fractionnaire |
| Variation du mois | non calculée | dérivée des relevés, rien à stocker |
| Assurance-vie, Autre | hors des 7 classes demandées | les garder comme classes 8 et 9 |

`investment_lines` : `id`, `investment_id`, `kind` (`security` | `cash`), `name`, `isin` (facultatif, unique par enveloppe), `quantity_e8`, `unit_cost_e6`, `last_price_e6`, `cash_cents`, `price_date`, `price_source` (`manual` | `csv` | `provider`), `position`, `deleted_at`.

- Entiers uniquement : quantités en 1e-8, prix en micro-euros, `Decimal` à la lecture. Valeur en centimes = arrondi « moitié vers le haut » de `quantité × prix`. L'API transporte quantités et prix en **chaînes décimales** (pas de flottant côté JavaScript).
- Une enveloppe avec des lignes a une valeur **calculée** (somme) : la saisie manuelle de sa valeur est désactivée, chaque changement écrit le relevé du jour. Sans lignes : comportement actuel. Ajouter la première ligne remplace la valeur saisie : le confirmer à l'écran.
- `loans` : nom, propriétaire (ou commun), capital restant dû (positif), mensualité facultative, note. Saisie manuelle ; pas de tableau d'amortissement en v1.
- Quotes-parts : mêmes règles que les placements (commun partagé 50/50) pour le net par membre.
- Devise : EUR seul en v1.
- Démo (`services/demo.py`) : ajouter un bien, un crédit et des lignes fictives.
- Sauvegarde et audit : vérifier que les nouvelles tables sont couvertes.

## 5. Import CSV du courtier

Fichier : UTF-8 avec BOM, `;`, virgule décimale, milliers séparés par des espaces. Colonnes `name;isin;quantity;buyingPrice;lastPrice;intradayVariation;amount;amountVariation;variation`, une ligne par ISIN. Le vrai fichier n'est jamais lu en développement ni versionné.

- Même principe que l'import du budget : texte en JSON, aperçu puis confirmation, rien stocké entre les deux, limite de taille dédiée, désactivé en mode démo.
- L'utilisateur choisit l'enveloppe (PEA ou CTO d'un propriétaire) : le fichier ne le dit pas.
- Lecture : `utf-8-sig` ; suppression de tous les espaces (dont U+00A0 et U+202F) ; `Decimal`. Colonnes repérées par leur nom. Utilisées : `name`, `isin`, `quantity`, `buyingPrice`, `lastPrice`. Le reste est recalculé.
- Contrôles : ISIN (format et clé), doublons, quantité et prix positifs ; `amount` comparé à `quantity × lastPrice`, avertissement au-delà de l'arrondi (signale une devise ou un format inattendu).
- Rapprochement par (enveloppe, ISIN) : nouvelle, modifiée, inchangée, absente du fichier. Les absentes sont proposées à la suppression (annulable), décochables. Les liquidités et les lignes sans ISIN ne sont jamais touchées.
- Réimporter le même fichier ne change rien (SPEC §7, étape 2).
- Date du cours : date du jour, modifiable dans l'aperçu (le fichier n'en porte pas).
- Fixtures fictives dans `backend/tests/fixtures/`.

## 6. Source des cours

| Option | Réseau | Limites | Avis |
| --- | --- | --- | --- |
| Saisie manuelle + réimport CSV (`lastPrice`) | aucun | cours à la date de l'import | **recommandé en v1** |
| EODHD gratuit | oui | 20 appels/jour, clé, conditions interdisant l'affichage ou le partage aux non-professionnels | à clarifier par écrit avant tout code |
| yfinance | oui | non officiel, contraire aux conditions de Yahoo | écarté |
| BoursoBank | — | pas d'API, scraping interdit | impossible |

La v1 n'est donc pas « en direct » : elle affiche la date de chaque cours. Si un fournisseur est retenu plus tard : ADR, désactivé par défaut, déclenché à la demande, un seul hôte autorisé, ISIN seuls envoyés (jamais quantités ni montants), clé en variable d'environnement, appels faits par le serveur (la CSP reste `connect-src 'self'`), repli sur le dernier cours connu. Le test qui bloque le réseau reste vrai en test.

## 7. Plan par phases

Chaque phase : plan validé, branche, petits commits, `make test` et `make lint`, build, vérification navigateur (375, 768, 1440 px, deux thèmes), arrêt.

| Phase | Contenu | Fichiers touchés |
| --- | --- | --- |
| 0. Cadrage | réponses §9, amendements | `docs/SPEC.md`, `docs/CHARTE.md`, `docs/adr/0005-vue-carte.md`, `CLAUDE.md` |
| 1. Jetons et police | couleurs, police, thème par défaut | `app.css`, `main.ts`, `package.json` + lock, `public/theme.js`, `lib/preferences.svelte.ts`, `index.html`, `PageHeader.svelte`, `lib/contrast.test.ts` |
| 2. Données | immobilier, crédit, net, variation mensuelle | `alembic/versions/0006_*`, `db/models.py`, `domain/` (`investments.py`, `net_worth.py`), `services/`, `api/`, `openapi.json`, `services/demo.py`, `lib/types.ts`, tests |
| 3. Vue Carte | en-tête, treemap, liste, barre, détail | `pages/Invest.svelte`, nouveaux `components/wealth/*`, `lib/treemap.ts` (+ test), `lib/format.ts`, `lib/invest.ts`, `lib/i18n/fr.ts`, `lib/budget.svelte.ts`, `components/invest/*`, `e2e/real.spec.ts` (il attend 4 lignes `investment`), `e2e/screenshots.spec.ts` |
| 4. Lignes et CSV | `investment_lines`, PRU, plus-values, import | migration `0007_*`, `importers/broker_csv.py`, `services/broker_import.py`, `api/broker_import.py`, `api/middleware.py`, `main.py`, composant d'import, fixtures, tests |
| 5. Cours (optionnel) | fournisseur, après accord | nouvel ADR, `config.py`, service dédié |

La phase 3 peut être validée sur la démo avant la saisie réelle.

## 8. Critères d'acceptation

- Aire de chaque tuile proportionnelle à sa valeur (test de `treemap.ts`), aucune tuile crédit.
- Tuile, ligne, barre et détail toujours sur la même sélection, au clic et au clavier.
- Net = actifs − crédits, au centime (test serveur avec valeurs fictives).
- Cas du §3 couverts ; contrastes du §1 testés.
- Aucun appel sortant ; aucune couleur en dur ; aucun attribut `style`.

## 9. Questions ouvertes (par importance)

| # | Question | Défaut recommandé |
| --- | --- | --- |
| 1 | « Dashboard » = page Invest ou Accueil ? | Invest (haut de page) |
| 2 | Accepter d'élargir la SPEC (immobilier, crédit, patrimoine net) ? | oui, avec ADR |
| 3 | Source des cours : un appel extérieur est-il accepté ? | non en v1 : manuel + CSV |
| 4 | Saisie du bien et du crédit ? | manuelle : estimation et capital restant dû, mis à jour de temps en temps |
| 5 | Assurance-vie et « Autre », absents des 7 classes ? | les garder en classes 8 et 9 |
| 6 | Jetons et police dans toute l'app ? | oui ; les couleurs de box restent |
| 7 | Sombre par défaut ou Automatique ? | sombre, choix « Automatique » conservé |
| 8 | Que devient le reste de la page Invest ? | évolution, par membre, zones et classes d'actifs restent ; liste plate remplacée par le détail |
| 9 | Le CSV est-il en euros, et de quelles enveloppes ? | euros, PEA et CTO, enveloppe choisie à l'import |
| 10 | Lignes absentes d'un réimport ? | proposées à la suppression, annulable |
