# ADR 0005 — Vue Carte du patrimoine

Statut : accepté

## Contexte

La spécification classait le patrimoine complet (biens, dettes) dans « Plus tard ». L'ADR 0004
avait ajouté Invest en saisie manuelle. Le couple a validé les propositions de `DESIGN.md`.

## Décisions

- La page Invest reçoit la vue Carte : patrimoine net, variation du mois, rectangles proportionnels,
  liste, barre du crédit, détail par classe. L'Accueil ne change pas.
- Immobilier et crédit entrent dans le périmètre. Valeur du bien et capital restant dû saisis à la
  main ; pas de tableau d'amortissement.
- Classes : Cash, PEA, CTO, SCPI, Immobilier, Crypto, Crédit, plus Assurance-vie et Autre.
- Lignes de détention avec quantité et prix d'achat unitaire.
- Import CSV des positions, en euros, vers un PEA ou un CTO choisi à l'import. Lignes absentes d'un
  réimport : proposées à la suppression, annulable.
- Cours (option A) : aucun appel sortant. Les prix viennent du réimport du CSV du courtier. Les
  cours automatiques sont reportés et demanderont un nouvel ADR.
- Nouveaux jetons de couleur et Schibsted Grotesk dans toute l'app, sombre par défaut. Les couleurs
  des box ne changent pas.

## Conséquences

- Les cours datent du dernier import ; l'écran affiche leur date.
- Nouvelles tables (lignes, crédits, relevés de crédit) à couvrir par la sauvegarde et le journal.
- Les règles d'historique de l'ADR 0004 restent valables. Sa mention « sans import » est remplacée
  pour les positions PEA et CTO.
