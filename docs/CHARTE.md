> **Obsolète selon `docs/SPEC.md` :** les écrans « Dépenses » et « Qui doit quoi », le bouton « + Dépense » et les blocs de dépenses réelles de la charte et des maquettes.

# Foyer — Charte graphique

À lire avec `docs/SPEC.md`, qui décrit ce que fait l'app. Ce document décrit **à quoi elle ressemble**. En cas de conflit sur le visuel, il l'emporte.

Images de référence : `docs/maquette/`. Les données y sont fictives.

---

## 1. Ce que Finary fait bien

Analyse tirée de ses pages publiques et d'un article tiers, et non d'un relevé à l'intérieur de l'app connectée. Finary évolue : certains points peuvent avoir changé.

| Domaine             | Ce qu'on observe                                                                           | Source |
| ------------------- | ------------------------------------------------------------------------------------------ | ------ |
| Navigation          | Menu vertical sur le côté, repliable, avec accès direct aux sous-pages                     | [1]    |
| Accueil             | Une grande courbe d'évolution, puis la répartition, puis les meilleurs et pires placements | [1]    |
| Répartition         | Au choix : carte en rectangles proportionnels ou camembert                                 | [1]    |
| Confidentialité     | Un « mode secret » en haut à droite masque les montants                                    | [1]    |
| Détail progressif   | On ouvre une catégorie pour voir ses comptes, puis on clique pour aller plus loin          | [1]    |
| Filtres             | Mémorisés d'une visite à l'autre                                                           | [1]    |
| Budget              | Schéma de flux : revenus à gauche, sorties à droite, largeur proportionnelle au montant    | [2]    |
| Dépenses et revenus | Deux vues séparées, avec les grandes catégories                                            | [2]    |
| Catégories          | Personnalisables, avec des règles de classement automatique                                | [2]    |
| Suivi               | Camembert par catégorie, jauge par budget, alerte à 80 %                                   | [3]    |
| Ambiance            | Décrite comme moderne et sombre                                                            | [3]    |

**Non vérifié**, donc non affirmé ici : ses couleurs, polices, espacements et animations exacts.

### Ce qu'on en retient

1. Un chiffre principal par écran, visible en premier.
2. Des graphiques au centre de l'expérience, pas en décoration.
3. Du plus général au plus détaillé, un clic à la fois.
4. Les montants masquables à tout moment.
5. Une interface calme, où la couleur porte une information.

### Ce qu'on ne reprend pas

Nom, logo, couleurs de marque, icônes, illustrations, textes et écrans copiés à l'identique. **Foyer a sa propre identité**, définie ci-dessous. Ne pas chercher à la rapprocher de celle de Finary.

---

## 2. Identité de Foyer

**Idée directrice** : le calme d'un carnet bien tenu. Un fond bleu nuit ou gris très clair, un seul accent bleu pervenche, et les couleurs réservées aux box et aux classes de patrimoine.

Thème **sombre par défaut** ; « Clair » et « Automatique » restent proposés.

### Couleurs

À déclarer en variables CSS. Ne jamais écrire une couleur en dur dans un composant.

| Variable      | Rôle                         | Sombre    | Clair     |
| ------------- | ---------------------------- | --------- | --------- |
| `--bg`        | fond de page                 | `#0E131A` | `#EEF1F4` |
| `--card`      | cartes                       | `#151C26` | `#FFFFFF` |
| `--soft`      | survol, fonds de jauges      | `#1D2532` | `#E4E9EF` |
| `--line`      | bordures                     | `#273142` | `#D6DDE6` |
| `--text`      | texte principal              | `#E9EEF5` | `#14213D` |
| `--muted`     | texte secondaire             | `#98A6BA` | `#526079` |
| `--accent`    | action principale, sélection | `#9DADFF` | `#3F51C9` |
| `--on-accent` | texte sur l'accent           | `#12162B` | `#FFFFFF` |
| `--ok`        | reste positif                | `#6FD6A0` | `#17734A` |
| `--warn`      | à surveiller                 | `#F2BE5C` | `#8A5A00` |
| `--bad`       | dépassement, négatif         | `#FF8C86` | `#B3322C` |

Couleurs des box, avec leur attribution de départ :

| N°  | Box                   | Sombre    | Clair     |
| --- | --------------------- | --------- | --------- |
| 1   | Logement              | `#8093F5` | `#4A5FD6` |
| 2   | Alimentation          | `#5CC8A6` | `#1F8F6E` |
| 3   | Transport             | `#F2B45A` | `#C07A12` |
| 4   | Loisirs & sorties     | `#C58CF0` | `#8D4CC4` |
| 5   | Vacances              | `#F08AA8` | `#C9436B` |
| 6   | Abonnements & télécom | `#5DBBE8` | `#1C81B5` |
| 7   | Cadeaux               | `#E58B5E` | `#B8552A` |
| 8   | Santé                 | `#B5C95F` | `#6F831B` |

Au-delà de 8 box, les couleurs se répètent : l'icône et le nom restent donc toujours affichés à côté.

Contrastes calculés : texte secondaire à 5,2:1 ou plus sur les trois fonds ; accent et couleurs d'état à 4,5:1 ou plus ; couleurs de box à 3,4:1 ou plus sur les cartes. **Les couleurs de box servent aux formes, pas au texte.** `--line` est décorative : aucun état ne repose sur elle.

Couleurs des classes de patrimoine (jetons `--class-*`, distincts des box) :

| Classe        | Jeton                 | Tuile (deux thèmes) | Barre de liste en clair |
| ------------- | --------------------- | ------------------- | ----------------------- |
| Immobilier    | `--class-real-estate` | `#8EA9CC`           | `#4F719C`               |
| PEA           | `--class-pea`         | `#E5B45A`           | `#9A6B0E`               |
| SCPI          | `--class-scpi`        | `#B5D2EA`           | `#4A7FA8`               |
| Cash          | `--class-cash`        | `#8FD3B6`           | `#26805F`               |
| CTO           | `--class-cto`         | `#E29A72`           | `#B25A2B`               |
| Crypto        | `--class-crypto`      | `#C6B0EA`           | `#7A5CB8`               |
| Crédit        | `--class-loan`        | `#B0616F`           | `#9C4A59`               |
| Assurance-vie | `--class-life`        | `#D9D98A`           | `#77761F`               |
| Autre         | `--class-other`       | `#A9B4C6`           | `#5F6B80`               |

- Texte sur une tuile : `--ink-on-class` (`#0E131A` dans les deux thèmes).
- **Jamais de texte sur `--class-loan` sombre** (`#B0616F`, contraste 4,25).
- En clair, les tuiles ont un contour de 1 px de la couleur de barre (les teintes claires sont sous 3:1 sur fond clair).

### Typographie

- **Schibsted Grotesk** dans toute l'app : 700 pour le patrimoine net et les valeurs de tuile, 600 pour les titres et montants, 400 et 500 pour le reste.
- Police libre (licence OFL), à **inclure dans l'app** et non à charger depuis Google.
- Chiffres à largeur fixe partout (`font-variant-numeric: tabular-nums`), pour que les montants s'alignent.

| Usage             | Taille                      | Graisse    |
| ----------------- | --------------------------- | ---------- |
| Montant principal | 56 px (32 px sur téléphone) | 600 (patrimoine net : 700) |
| Valeur de tuile   | 26 px                       | 700        |
| Titre de page     | 30 px (26 px)               | 600        |
| Total d'une box   | 20 px                       | 600        |
| Titre de carte    | 16 à 17 px                  | 600        |
| Texte             | 15 à 16 px                  | 400 ou 500 |
| Texte secondaire  | 14 px                       | 400        |
| Minimum absolu    | 12 px                       | –          |

### Formes et espaces

- Espacements par multiples de 4 : 4, 8, 12, 16, 20, 24, 32.
- Arrondis : cartes 18 px, boutons et champs 10 à 14 px, tuiles de la carte du patrimoine 6 px, pastilles 3 à 4 px.
- Bordure de 1 px autour des cartes. **Pas d'ombre, pas de dégradé, pas d'effet de verre.**
- Icônes au trait de 1,8 px, sur une grille de 24 px, bouts arrondis. Une seule famille. Pas d'emoji dans l'interface.

---

## 3. Composants

### Box

La pièce maîtresse. De haut en bas :

1. pastille d'icône colorée, nom, total du mois à droite ;
2. fine barre de 4 px : part de la box dans les dépenses ;
3. lignes : nom, pour qui, montant, suppression ;
4. « + Ajouter une dépense », discret.

| État              | Apparence                                                                         |
| ----------------- | --------------------------------------------------------------------------------- |
| Repos             | les champs ressemblent à du texte simple, sans cadre                              |
| Survol d'un champ | fond `--soft`                                                                     |
| Édition           | contour de 2 px `--accent`                                                        |
| Montant invalide  | texte `--bad` et message sous la ligne ; le total garde la dernière valeur valide |
| Box sélectionnée  | bordure de la couleur de la box                                                   |
| Déplacement       | box légèrement transparente, emplacement en pointillés                            |

« Nouvelle box » est un emplacement en pointillés, à la suite des autres.

### Étiquette « pour qui »

Commun en `--muted`, un membre en `--accent`. Toujours écrite en toutes lettres.

### Boutons

- **Principal** : fond `--accent`. Un seul par écran.
- **Secondaire** : bordure `--line`, fond transparent.
- **Discret** : texte seul.
- **Suppression** : texte `--bad`, avec possibilité d'annuler.

Hauteur de 44 px sur écran tactile. Avec une souris, les lignes d'une box descendent à 34 px.

### Barre du reste

Toujours visible en bas de l'écran Budget : revenus, dépenses, épargne à gauche ; reste de chacun puis du foyer à droite, plus grand. Sur téléphone, elle devient la carte du haut : camembert, dépenses, « Il vous reste 630 € ».

### Choix en boutons

Pour la box, le payeur et le destinataire d'une dépense : tous les choix visibles, sans menu déroulant. Sélection : bordure `--accent` et fond légèrement teinté.

---

## 4. Graphiques

Composants SVG maison, avec `d3-shape` et `d3-scale`.

| Graphique               | Où                              | Règles                                                                                                                                                                             |
| ----------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Camembert**           | Budget, Dépenses                | Anneau, total au centre, 3 px entre les parts, départ à midi. Part choisie plus épaisse, son nom et son montant remplacent le total. 8 parts au plus, puis « Autres petites box ». |
| **Flux du mois**        | Accueil, ordinateur et tablette | Revenus de chacun, puis total, puis box, épargne et reste. Largeur proportionnelle au montant, bandes à 28 % d'opacité. Sur téléphone, remplacé par le camembert.                  |
| **Prévu et réel**       | Accueil, Dépenses               | Une barre par box : réel sur prévu, et le reste en toutes lettres.                                                                                                                 |
| **12 mois**             | Accueil, Dépenses               | Barres neutres, mois en cours en `--accent`, valeur maximale affichée.                                                                                                             |
| **Barres horizontales** | Budget                          | Plus grosses lignes, de la plus grande à la plus petite.                                                                                                                           |
| **Carte du patrimoine** | Invest | Rectangles proportionnels des actifs, 4 px d'intervalle, sans le crédit. Sélection : double anneau (2 px `--bg`, 2 px `--text`), partagée avec la liste et le détail. |
| **Barre du crédit**     | Invest | Capital restant sur total des actifs, rail `--soft`, montant négatif. |

**États de « Prévu et réel »**

- moins de 80 % : « Reste 65 € », neutre ;
- de 80 % à moins de 100 % : « Reste 35 € », `--warn` ;
- exactement 100 % : « Payé », neutre (une mensualité payée n'est pas une alerte) ;
- plus de 100 % : « +32 € », barre et texte `--bad` ;
- dépense irrégulière : « Provision », neutre.

**Règles communes**

- Une box garde sa couleur dans tous les graphiques.
- L'information ne passe jamais par la couleur seule : toujours un nom, un montant ou un signe.
- Survol, clic et clavier donnent la même information. Chaque graphique a un équivalent en texte pour les lecteurs d'écran.
- Si le reste est négatif, le flux ne dessine pas de bande négative : il affiche « Il manque 120 € » en `--bad`.
- Aucune donnée : une phrase et un bouton, jamais un graphique vide.

---

## 5. Écrans de référence

| Image                                  | Ce qu'il faut en retenir                                                |
| -------------------------------------- | ----------------------------------------------------------------------- |
| `budget-ordinateur-sombre.png`         | box sur 2 colonnes, camembert à droite, barre du reste en bas           |
| `accueil-ordinateur-clair.png`         | le reste en très grand, le flux du mois, puis trois cartes de détail    |
| `budget-telephone-sombre.png`          | résumé en haut, box en pleine largeur, bouton d'ajout au centre du menu |
| `nouvelle-depense-telephone-clair.png` | montant d'abord, choix en boutons, action en bas sous le pouce          |

Les autres écrans (Dépenses, Qui doit quoi, Paramètres, connexion) suivent les mêmes composants. En proposer une capture avant de les finaliser.

### Adaptation à la largeur

- **Moins de 640 px** : menu en bas, une colonne, marges de 16 px, saisie en plein écran.
- **De 640 à 1024 px** : menu réduit aux icônes, box sur 2 colonnes, graphiques au-dessus.
- **Plus de 1024 px** : menu de 212 px, box sur 2 colonnes, 3 au-delà de 1600 px, graphiques à droite.

---

## 6. Mouvement

- 150 à 200 ms pour un survol, une sélection ou un changement de thème.
- 300 ms au plus quand un graphique change de valeur : il glisse de l'ancienne à la nouvelle.
- Rien ne bouge sans action de l'utilisateur, à part l'arrivée des données.
- Aucune animation si l'appareil demande de réduire les mouvements.

---

## 7. Textes

- Phrases courtes, sans jargon : « Il vous reste 630 € », « Alex doit 42 € à Sam ».
- Majuscule au premier mot seulement.
- Les boutons disent ce qu'ils font : « Ajouter 64,00 € », « Rembourser ».
- Une erreur dit quoi faire : « Entrez un montant, par exemple 42,50 ».
- Centimes affichés seulement s'ils sont utiles : `630 €`, mais `437,50 €`. Dans une liste de dépenses réelles, toujours deux décimales.

---

## 8. À vérifier avant de valider un écran

- [ ] Captures en clair et en sombre, à 375, 768 et 1440 px, comparées aux images de référence
- [ ] Un seul chiffre principal et un seul bouton principal
- [ ] Aucun texte coupé, y compris avec un nom de 30 caractères et un montant de 12 345,67 €
- [ ] Aucune couleur écrite en dur
- [ ] Tout est utilisable au clavier, avec un contour visible
- [ ] Les états vide, en chargement et en erreur existent
- [ ] Le mode masqué cache tous les montants, y compris dans les graphiques

---

## Sources

1. Finary, « Le web se refait une beauté » (refonte de 2023) : https://finary.com/fr/actualites-produit/le-web-se-refait-une-beaute
2. Finary, page Budget : https://finary.com/fr/budget
3. Parrain du Web, article affilié sur le budget Finary (janvier 2026), à prendre comme un avis : https://parrainduweb.fr/blog/cashflow-finary
