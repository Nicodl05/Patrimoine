# ADR 0002 — Calculs du budget, lignes par défaut et import CSV

Statut : proposé

## Calculs

1. **Arrondi ligne par ligne.** Chaque ligne est ramenée à un montant mensuel arrondi au centime
   (demi-centime vers le haut), puis les totaux additionnent ces montants. Un total de box ou le
   reste peut donc différer de quelques centimes d'un calcul qui n'arrondirait que la somme.
2. **Box particulières.** Revenus, Impôts, Logement et Épargne se renomment et se déplacent, mais
   ne se suppriment pas et ne se dupliquent pas. Revenus, Impôts et Épargne n'entrent ni dans les
   camemberts ni dans les parts en pourcentage ; Logement compte comme une dépense.

## Lignes par défaut

1. À la demande du foyer, le premier lancement crée des lignes à 0 dans chaque box (liste dans
   `services/defaults.py`), que les membres complètent. La spécification ne prévoit que les box.
2. Elles sont créées dans la même transaction que les deux comptes, donc une seule fois : une
   ligne supprimée ne revient pas. Un foyer créé avant cette évolution n'en reçoit pas.
3. Le mode démo n'en crée pas et garde ses montants fictifs.

## Import du budget

1. Le fichier est envoyé comme texte dans du JSON (`content`), pour éviter une dépendance
   d'envoi de fichiers. Le serveur ne voit pas les octets : un contenu contenant le caractère de
   remplacement U+FFFD est refusé comme n'étant pas en UTF-8. L'interface doit décoder en UTF-8.
2. Limites : 100 000 caractères, 500 lignes, requête de 512 Kio (16 Kio ailleurs).
3. Aperçu puis confirmation, sans état côté serveur : la confirmation renvoie le fichier, qui est
   réanalysé. Tout est écrit en une transaction ; une seule ligne invalide bloque l'import.
4. Une ligne importée remplit une ligne à 0 de même box, même libellé (casse et accents
   ignorés) et même personne (ou commune). Les lignes déjà chiffrées ne sont jamais touchées :
   importer deux fois le même fichier ajoute les lignes une seconde fois, l'aperçu le signale.
   `portee` est obligatoire pour INCOME et TAX. L'import est désactivé en mode démo.
5. Colonnes obligatoires : `libelle`, `categorie`, `type`, `montant`. Valeurs vides par défaut :
   mensuelle, commune, 50/50, sans provision. `repartition` et `part_` sont ignorées pour une
   ligne personnelle, `part_` aussi hors répartition `FIXED`.
6. Le montant accepte la virgule ou le point et des espaces entre les milliers.
7. Une dépense (`EXPENSE`) classée dans Revenus, Impôts ou Épargne est refusée. Les box créées
   par l'import reçoivent l'icône et la couleur neutres.
