# Foyer — Cahier des charges

Application web privée pour gérer **l'argent du quotidien d'un couple** : ce qui rentre, ce qui sort, ce qui reste. Elle s'inspire de la clarté de Finary : très visuelle, simple, agréable à ouvrir tous les jours.

Le cœur de l'app est une page de **box modifiables**. Une box = un type de dépense. Dans chaque box, on ajoute ses dépenses et leur montant, et les graphiques suivent en direct.

**En bref**

- Interface **entièrement en français**.
- Thèmes **clair et sombre**.
- **Responsive** : ordinateur, tablette et téléphone.
- Tourne dans **un conteneur Docker**, sur notre machine. Aucune donnée ne part ailleurs.

---

## 1. Périmètre

### À construire maintenant

| Besoin                                               | Écran      |
| ---------------------------------------------------- | ---------- |
| Voir le mois d'un coup d'œil                         | Accueil    |
| Décrire notre budget mensuel habituel, box par box   | Budget     |
| Examiner chaque box dans le détail                   | Détail     |
| Suivre notre patrimoine et nos investissements       | Invest     |
| Régler les membres, le thème, les sauvegardes        | Paramètres |

### Plus tard, à ne pas construire

Tableau d'amortissement détaillé du prêt immobilier (échéance par échéance), cours de bourse automatiques, devises autres que l'euro, assistant IA, accès depuis l'extérieur de la maison.

### Jamais

Connexion à nos banques, paiements automatiques, inscription publique, publicité ou mesure d'audience.

---

## 2. Vocabulaire

- **Membre** : l'un de nous deux. Chacun a un prénom, une couleur et un mot de passe.
- **Box** : un type de dépense (Alimentation, Transport...), avec un nom, une icône et une couleur.
- **Ligne de budget** : un montant prévu dans une box (« Parking, 100 €/mois »).
- **Placement** : un investissement ou un bien (enveloppe, compte, immobilier), avec sa valeur actuelle.
- **Ligne de détention** : un titre ou des liquidités dans un placement, avec sa quantité et son prix d'achat unitaire.
- **Crédit** : un emprunt, suivi par son capital restant dû, et remboursé par une ligne de dépense du budget.
- **Patrimoine net** : les actifs moins le capital restant dû des crédits.
- **Commun / personnel** : pour nous deux, ou pour un seul membre.
- **Reste** : ce qu'il reste à chacun à la fin du mois.

---

## 3. Style visuel

### Principes

- Les **grands chiffres d'abord**, les libellés petits et discrets.
- Cartes arrondies, beaucoup d'espace, une seule couleur d'accent.
- Graphiques soignés : camemberts avec le total au centre, courbes douces, barres arrondies, infobulles, transitions courtes.
- Une box garde **la même icône et la même couleur** sur tous les écrans.
- Nom, logo, couleurs et icônes propres à l'app. On s'inspire de Finary, on ne copie ni sa marque ni ses visuels.

### Thèmes clair et sombre

- Trois choix : **Clair**, **Sombre** (par défaut), **Automatique** (suit l'appareil). Le choix est mémorisé.
- Les deux thèmes sont soignés au même niveau : aucun n'est une simple inversion de l'autre.
- Toutes les couleurs passent par des variables. Chaque couleur de box a une nuance pour chaque thème.
- Les classes de patrimoine ont leurs propres couleurs, distinctes de celles des box (`docs/CHARTE.md`).
- Textes et graphiques restent bien lisibles dans les deux thèmes (contraste WCAG AA).
- Pas de flash blanc au chargement en thème sombre.

### Responsive

Prévu dès la première étape, pas ajouté à la fin.

| Écran                        | Menu                   | Box            | Graphiques                  |
| ---------------------------- | ---------------------- | -------------- | --------------------------- |
| Téléphone (moins de 640 px)  | barre en bas           | 1 colonne      | au-dessus des box, compacts |
| Tablette (640 à 1024 px)     | barre latérale réduite | 2 colonnes     | au-dessus des box           |
| Ordinateur (plus de 1024 px) | barre latérale         | 2 à 3 colonnes | à droite, toujours visibles |

- Boutons et zones tactiles d'au moins 44 px ; aucun défilement horizontal dès 360 px de large.
- Sur téléphone, les détails s'ouvrent dans un panneau qui monte du bas, et le clavier numérique s'affiche pour les montants.
- Tout ce qui se fait au glisser-déposer se fait aussi par un menu.

### Langue et formats

- Tous les textes, messages d'erreur, dates et exports sont en français.
- `1 234,56 €`, `23/12/2026`, `décembre 2026`. La saisie accepte `1234,56`, `1 234,56` et `1234.56`.
- Ton simple et direct : « Il vous reste 72 € », pas de jargon.

### Détails qui comptent

- Une icône en forme d'œil masque tous les montants.
- Aucun écran vide et triste : chacun explique quoi faire.
- Un **mode démo**, avec un couple fictif, montre l'app remplie sans toucher aux vraies données.

---

## 4. Écrans

Menu : **Accueil · Budget · Détail · Invest · Paramètres**.

### 4.1 Accueil

```text
┌──────────────┬──────────────┬──────────────┬──────────────┐
│ Revenus      │ Dépenses     │ Épargne      │ Reste        │
│ 4 850 €      │ 3 420 €      │ 800 €        │ 630 €        │
├──────────────┴────────────┬─┴──────────────┴──────────────┤
│ Où va l'argent            │ Montant par box               │
│ (camembert)               │ (barres)                      │
├───────────────────────────┼───────────────────────────────┤
│ Investissements           │ Reste par personne            │
├───────────────────────────┴───────────────────────────────┤
│ Alertes                                                   │
└───────────────────────────────────────────────────────────┘
```

Alertes, courtes et utiles : reste négatif, reste sous 5 % des revenus.

### 4.2 Budget — l'écran principal

```text
┌ 🛒 Alimentation ─ 700 €/mois ┐ ┌ 🚗 Transport ── 250 €/mois ┐ ┌ ─ ─ ─ ─ ─ ─ ─ ┐
│ Courses      Commun   600 €  │ │ Parking     Commun   100 € │ │               │
│ Fromage      Commun   100 €  │ │ Navigo      Alex      50 € │ │ + Nouvelle box│
│ + Ajouter une dépense        │ │ + Ajouter une dépense      │ │               │
└──────────────────────────────┘ └────────────────────────────┘ └ ─ ─ ─ ─ ─ ─ ─ ┘
```

**Une box**

- Affiche son nom, son icône, son total par mois en grand et sa part dans les dépenses.
- On peut la créer, la renommer, changer son icône ou sa couleur, la dupliquer, la déplacer, la supprimer.
- Si elle contient des lignes, la suppression propose de les déplacer dans une autre box ou de les supprimer aussi.

**Une ligne dans une box**

- On clique sur le nom ou le montant pour le modifier sur place. `Entrée` valide et passe à la ligne suivante, `Échap` annule.
- « + Ajouter une dépense » crée une ligne sans quitter la box : nom, montant, c'est fini.
- Une étiquette indique pour qui : Commun, ou l'un de nous. Un clic pour changer.
- On peut la déplacer vers une autre box.
- Le menu « ... » ouvre les détails :
  - fréquence : mensuelle, trimestrielle, annuelle ;
  - répartition : 50/50, selon les revenus, montants fixes, pourcentages ;
  - provision (dépense irrégulière), note.
- Par défaut, une ligne est mensuelle, commune et partagée 50/50.
- Une ligne non mensuelle montre les deux valeurs : « 930 €/trimestre · 310 €/mois ».

**Box particulières**, avec le même fonctionnement : **Revenus** en haut, **Impôts**, **Logement** (prêt, charges, taxe foncière), **Épargne**. Elles se renomment mais ne se suppriment pas.

**Box proposées au départ** : Alimentation, Transport, Abonnements & télécom, Assurances, Santé, Loisirs & sorties, Vacances, Cadeaux, Soins personnels, Frais bancaires, Autres.

**Enregistrement automatique** à chaque modification, avec un état visible (« Enregistré »). Après une suppression, un bouton « Annuler » reste affiché quelques secondes. Si l'enregistrement échoue, la valeur saisie reste à l'écran et on peut réessayer. Un mode « Simulation » permet d'essayer des modifications du budget sans les enregistrer, puis de les appliquer toutes ensemble ou de les abandonner.

**Graphiques en direct**

- Camembert de l'argent qui sort (dépenses, impôts, épargne ; pas les revenus), une part par box non vide, total au centre. Choix : Foyer, Commun, ou chaque membre.
- Les plus grosses lignes, en barres horizontales.
- Cliquer sur une part met sa box en avant, et inversement.
- Aucun regroupement : chaque box garde sa part, et les pourcentages totalisent 100 %.

**Barre toujours visible en bas** : revenus, dépenses, épargne et **Reste** de chacun et du foyer. Rouge si le reste est négatif, orange sous 150 €, vert à partir de 150 €.

### 4.3 Détail

La page Budget donne la vue globale, regroupée par box ; Détail présente **chaque box en entier**.

- Lignes avec montant, fréquence, répartition, part de chaque membre, provision et note.
- Total mensuel de la box et total par membre.
- Un graphique par box, qui suit chaque modification.

### 4.4 Invest

**Vue Carte**, en haut de la page (voir `DESIGN.md` et `docs/adr/0005-vue-carte.md`) :

- **Patrimoine net** en grand, avec sa **variation du mois** toujours signée.
- Une carte en rectangles proportionnels des actifs, et la liste des classes avec valeur, part des actifs et variation du mois.
- Une barre pour le crédit immobilier restant. Le crédit n'est jamais un rectangle de la carte.
- Le détail de la classe choisie ; c'est là qu'on ajoute et modifie. Il remplace la liste plate des placements, le total et le camembert par type.

**Classes** : Cash (livrets et comptes), PEA, CTO, SCPI, Immobilier, Crypto, Crédit, Assurance-vie, Autre.

**Placements**

- Saisie manuelle, de plusieurs sources : nom, type (assurance-vie, PEA, CTO, SCPI, immobilier, Livret A, LDDS, Livret Jeune, autre livret, crypto, autre), propriétaire (un membre ou commun ; le Livret Jeune est toujours personnel), valeur actuelle, versement mensuel, note.
- Livrets : classés en cash, zone France, par défaut. Un versement ou un retrait (montant ajouté, jamais sous 0 €) met à jour la valeur du jour.
- Au départ, quatre lignes à 0 € : assurance-vie, PEA, CTO, SCPI.
- Immobilier : valeur estimée saisie à la main, prix d'achat facultatif. Détails facultatifs : date d'achat, frais de notaire, surface, assurance habitation (assureur, montant mensuel, trimestriel ou annuel, ramené au mois).
- Crédit : nom, propriétaire (un membre ou commun), capital restant dû, mensualité facultative, note. Détails facultatifs : prêteur, montant emprunté, taux annuel, date de première échéance, durée (480 mois au plus), assurance emprunteur (assureur, montant mensuel). Le capital restant dû est saisi à la main, ou calculé à la demande à partir du montant, du taux, de la date et de la durée (taux fixe, mensualités constantes hors assurance). Aucune ligne de budget n'est créée. Un crédit peut désigner la ligne de dépense qui le rembourse ; sans choix, il est lié automatiquement s'il existe une seule ligne de la box Logement dont le libellé contient « prêt », « crédit » ou « emprunt » (hors assurance).

**Lignes de détention**

- Un placement peut contenir des lignes : titre (nom, ISIN facultatif, quantité, **prix d'achat unitaire**, dernier cours, date du cours) ou liquidités (montant).
- La valeur d'un placement avec des lignes est leur somme ; elle ne se saisit plus à la main. Ajouter la première ligne demande confirmation.
- Chaque titre affiche sa valeur et sa plus-value latente, en euros et en %, avec la date du cours.
- Les liquidités d'une enveloppe comptent dans la classe de cette enveloppe.

**Cours** : aucun appel vers l'extérieur. Les cours viennent du réimport du CSV du courtier (§6). Les cours automatiques viendront plus tard.

**Répartitions et graphiques**

- Chaque placement a deux répartitions saisies à la main, en % (100 % au plus chacune) :
  - par zone : France, Europe hors France, États-Unis, Asie-Pacifique, pays émergents, autres ;
  - par classe d'actifs : actions, immobilier, obligations, fonds euros, liquidités, autre.
- La part non remplie s'affiche « Non renseigné ».
- Répartition par personne.
- Un diagramme par zone et un par classe d'actifs, pondérés par la valeur actuelle.
- Évolution, construite à partir des mises à jour de valeur.
- Import CSV des lignes d'un PEA ou d'un CTO (§6). Export CSV des placements : plus tard.

### 4.5 Paramètres

Membres (prénom, couleur, mot de passe), thème, import du budget, export complet, sauvegarde et restauration.

---

## 5. Règles de calcul

1. **Montant mensuel** : mensuel = montant ; trimestriel = montant ÷ 3 ; annuel = montant ÷ 12.
2. **Répartition d'une ligne commune**
   - 50/50 : moitié chacun.
   - Selon les revenus : au prorata des revenus avant impôt. Chaque revenu a une case « compte dans la répartition », cochée par défaut. Sans revenu, on revient à 50/50.
   - Montants fixes : la somme doit égaler le montant mensuel, sinon erreur claire.
   - Pourcentages : la somme doit égaler 100 %, sinon erreur claire. Possible sur toute ligne commune, prêt compris.
   - Les deux parts font **toujours exactement** le total arrondi au centime. Le centime restant va toujours au même membre.
3. **Reste d'un membre** = ses revenus − ses impôts − ses dépenses personnelles − sa part des dépenses communes et du logement − son épargne. Le reste du foyer est la somme des deux.
4. Les montants sont stockés **en centimes entiers**, jamais en nombres à virgule flottante. Tous les calculs sont faits côté serveur ; l'interface ne fait qu'afficher.

**Exemple de contrôle** (fictif) : Alex gagne 3 000 €, Sam 2 000 €. Une ligne commune de 100,01 € selon les revenus donne 60,01 € et 40,00 €. La même en 50/50 donne 50,01 € et 50,00 €.

### Patrimoine

- Quantités et prix sont stockés en texte décimal exact (8 décimales au plus pour les quantités, 6 pour les prix) et transportés en chaînes décimales. Valeur d'une ligne = quantité × prix, arrondie au centime (demi-centime vers le haut).
- **Patrimoine net** = actifs − capital restant dû. Part d'une classe = sa valeur ÷ total des actifs ; la part du crédit = capital restant ÷ total des actifs. Un placement ou un bien commun est partagé selon les parts de détention saisies pour les deux membres (total 100 %), 50/50 par défaut. Un crédit commun a ses propres parts ; sans parts saisies, il suit la répartition de la ligne de budget qui le rembourse (une ligne personnelle donne 100 % à son membre) ; à défaut de ligne (ou si la ligne commune est à 0 sans pourcentages), celles du bien immobilier s'il n'en existe qu'un et qu'il est commun, sinon 50/50.
- **Vue d'un membre** (Budget et Invest) : ses lignes et placements personnels, plus sa part des lignes communes selon leur répartition, et sa part des placements, biens et crédits communs. Un crédit n'est rattaché à aucun bien ; la valeur nette immobilière reste calculée comme biens − capital restant dû de tous les crédits.
- **Variation du mois** = valeur actuelle − dernière valeur connue au dernier jour du mois précédent (jours de Paris). Elle inclut les versements : ce n'est pas une performance. Une ligne sans relevé antérieur, ou de base 0, est exclue et signalée comme nouvelle. Pour le crédit, le capital remboursé augmente le patrimoine net.

---

## 6. Technique

| Brique          | Choix                                                                                |
| --------------- | ------------------------------------------------------------------------------------ |
| Déploiement     | un conteneur Docker, un volume, `docker compose up -d`, puis `http://localhost:8000` |
| Serveur         | Python 3.12, uv, FastAPI, SQLAlchemy, Alembic                                        |
| Base de données | SQLite                                                                               |
| Interface       | Svelte 5, TypeScript, Vite, Tailwind CSS 4                                           |
| Graphiques      | petits composants SVG maison, avec `d3-shape` et `d3-scale` seulement ; carte en rectangles calculée maison |
| Tests           | pytest pour les calculs, Playwright pour les écrans                                  |
| Qualité         | ruff, mypy, svelte-check, ESLint, GitHub Actions                                     |

- L'interface est compilée en fichiers statiques servis par FastAPI : pas de Node.js en fonctionnement.
- Premier chargement sous 100 ko de JavaScript compressé. Versions des dépendances figées.
- Tous les textes de l'interface sont regroupés dans un seul fichier.
- Police Schibsted Grotesk dans toute l'app, incluse dans l'application.
- **Données** : membres, box, lignes de budget, placements, lignes de détention, crédits, historique des valeurs des placements et des crédits.

### Sécurité

- Un compte par membre, mot de passe d'au moins 12 caractères (Argon2id), session par cookie protégé, ralentissement après plusieurs échecs.
- Les deux comptes sont créés au premier lancement ; ensuite, aucune inscription possible. Mot de passe oublié : commande à lancer sur la machine.
- Toutes les routes exigent une connexion, sauf la page de connexion, le premier lancement et le test de santé.
- Port publié sur `127.0.0.1` uniquement : l'app ne s'ouvre pour l'instant que sur la machine qui l'héberge.
- Aucun appel vers l'extérieur : polices, icônes et scripts sont inclus dans l'app.
- Sauvegarde téléchargeable, chiffrée par mot de passe. Restauration après confirmation.
- Sauvegarde automatique quotidienne, chiffrée, dans un dossier de la machine hôte, conservée 30 jours. Désactivée sans fichier de phrase secrète et en mode démo.
- Les vraies données, exports, sauvegardes et `.env` ne vont jamais dans Git.

### Import du budget

CSV en UTF-8, séparateur `;`, virgule décimale :

`section;libelle;categorie;type;portee;personne;montant;frequence;repartition;part_<membre>;part_<membre>;provision;notes`

| Colonne       | Valeurs                                                                                               |
| ------------- | ----------------------------------------------------------------------------------------------------- |
| `type`        | INCOME (revenu), TAX (impôt), EXPENSE (dépense), LOAN (prêt), SAVING (épargne)                        |
| `portee`      | COMMON (commun), INDIVIDUAL (personnel, `personne` obligatoire)                                       |
| `frequence`   | MONTHLY, QUARTERLY, ANNUAL                                                                            |
| `repartition` | EQUAL (50/50), INCOME (selon les revenus), FIXED (montants fixes par mois, dans les colonnes `part_`) |
| `provision`   | oui, non                                                                                              |

La `categorie` devient la box. INCOME, TAX et SAVING vont dans leur box particulière, LOAN dans Logement ; `section` est ignorée. Les noms sont reconnus sans tenir compte des majuscules ni des accents. Un aperçu s'affiche avant l'import et propose de créer les box manquantes.

### Import des positions (courtier)

CSV en UTF-8 (BOM accepté), séparateur `;`, virgule décimale, espaces pour les milliers, montants en **euros**, une ligne par ISIN :

`name;isin;quantity;buyingPrice;lastPrice;intradayVariation;amount;amountVariation;variation`

- L'enveloppe de destination, **PEA ou CTO** d'un propriétaire, est choisie à l'import.
- Colonnes utilisées : `name`, `isin`, `quantity`, `buyingPrice`, `lastPrice` ; le reste est recalculé.
- Contrôles : ISIN valide, pas de doublon, quantité et prix positifs, avertissement si `amount` diffère de `quantity × lastPrice`.
- Un aperçu précède l'import : lignes nouvelles, modifiées, inchangées, absentes du fichier. La date du cours est celle du jour, modifiable.
- Les lignes absentes d'un réimport sont **proposées à la suppression** (décochables), avec annulation possible. Les liquidités et les lignes sans ISIN ne sont jamais touchées.
- Réimporter le même fichier ne change rien. Import désactivé en mode démo.

---

## 7. Étapes de construction

**Étape 1 — Budget, Détail et Invest, visuels dès le premier jour**
Docker, connexion, thèmes, structure responsive, mode démo, écrans Budget, Détail et Invest (saisie manuelle), import CSV du budget, Accueil, Paramètres.

_Terminé quand_ :

- créer une box et trois lignes prend moins de 30 secondes ;
- les graphiques et le reste suivent chaque modification ;
- notre budget importé donne le même reste que nos propres calculs, au centime près ;
- ajouter un placement ou mettre à jour sa valeur met aussitôt à jour les totaux et les graphiques ;
- chaque écran est propre en clair et en sombre, à 375, 768 et 1440 px de large ;
- les données sont toujours là après un redémarrage du conteneur.

**Étape 2 — Import / export et sauvegarde**
Export CSV des placements, sauvegarde (manuelle et automatique) et restauration (nouvelles tables comprises).

_Terminé quand_ : importer deux fois le même fichier ne crée aucun doublon, et une sauvegarde restaurée redonne exactement les mêmes données.

**Étape 3 — Vue Carte du patrimoine**
Nouvelles couleurs et police, immobilier, crédit, patrimoine net, variation du mois, vue Carte, lignes de détention, import CSV des positions.

_Terminé quand_ :

- le patrimoine net égale actifs − capital restant dû, au centime près ;
- la surface de chaque rectangle est proportionnelle à sa valeur, et le crédit n'en a pas ;
- importer deux fois le même CSV ne change rien, et une suppression proposée s'annule ;
- l'écran est propre en clair et en sombre, à 375, 768 et 1440 px de large ;
- aucun appel ne sort vers l'extérieur.

---

## 8. Consignes pour Claude Code

- **Une étape à la fois.** Proposer un plan, attendre la validation, coder, puis s'arrêter et montrer la preuve de chaque critère « Terminé quand ».
- Commencer l'étape 1 par l'écran Budget en mode démo, pour faire valider le visuel avant la suite.
- Ne rien construire de la liste « Plus tard ».
- Pour chaque écran, regarder des captures en clair et en sombre, aux trois largeurs, et corriger ce qui paraît inachevé.
- Demander en cas de doute, et avant d'ajouter une dépendance non prévue ici.
- Interface, messages et documentation en **français** ; code, noms de variables, commentaires et commits en **anglais**.
- Les données de test et de démo sont fictives. Demander les chiffres de référence, ne pas les inventer.
- Ne jamais lire, afficher ni versionner `private/`, `.env`, les bases, les exports et les sauvegardes.
- À l'étape 1, créer un `CLAUDE.md` court qui reprend ces consignes, l'étape en cours et les commandes `make dev`, `make test`, `make lint`.
