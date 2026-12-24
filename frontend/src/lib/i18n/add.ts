/* Texts of the add and top-up panels, loaded with them. */
import type { InvestmentType } from '../types';

export interface Choice {
  label: string;
  type: InvestmentType;
  /** Prefilled name. */
  name: string;
}

const choice = (label: string, type: InvestmentType, name = label): Choice => ({
  label,
  type,
  name,
});

export const add = {
  pick: 'Que voulez-vous ajouter ?',
  back: 'Changer de type',
  balance: 'Solde actuel',
  groups: [
    {
      title: 'Livrets',
      choices: [
        choice('Livret A', 'livret_a'),
        choice('LDDS', 'ldds'),
        choice('Livret Jeune', 'livret_jeune'),
        choice('Autre livret', 'livret', 'Livret'),
      ],
    },
    { title: 'Bourse', choices: [choice('PEA', 'pea'), choice('CTO', 'cto')] },
    { title: 'Assurance-vie', choices: [choice('Assurance-vie', 'assurance_vie')] },
    { title: 'SCPI', choices: [choice('SCPI', 'scpi')] },
    { title: 'Immobilier', choices: [choice('Appartement', 'real_estate')] },
    {
      title: 'Autres',
      choices: [
        choice('Crypto', 'crypto'),
        choice('Liquidités ou compte', 'livret', 'Liquidités'),
        choice('Autre placement', 'other', 'Placement'),
      ],
    },
  ],
  direction: 'Opération',
  deposit: 'Ajouter',
  withdraw: 'Retirer',
  amount: 'Montant',
  current: 'Solde actuel :',
  submit: 'Valider',
};
