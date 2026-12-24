/* Texts of the add and top-up panels, loaded with them. */
import type { InvestmentType } from '../types';
import { fr } from './fr';

const titles = fr.placements.groups;

export interface Choice {
  label: string;
  /** A loan is added like a placement, through its own sheet. */
  type: InvestmentType | 'loan';
  /** Prefilled name. */
  name: string;
}

const choice = (label: string, type: Choice['type'], name = label): Choice => ({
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
      title: titles.passbooks,
      choices: [
        choice('Livret A', 'livret_a'),
        choice('LDDS', 'ldds'),
        choice('Livret Jeune', 'livret_jeune'),
        choice('Autre livret', 'livret', 'Livret'),
      ],
    },
    { title: titles.market, choices: [choice('PEA', 'pea'), choice('CTO', 'cto')] },
    { title: titles.life, choices: [choice('Assurance-vie', 'assurance_vie')] },
    { title: titles.scpi, choices: [choice('SCPI', 'scpi')] },
    { title: titles.realEstate, choices: [choice('Appartement', 'real_estate')] },
    {
      title: titles.other,
      choices: [
        choice('Crypto', 'crypto'),
        choice('Liquidités ou compte', 'livret', 'Liquidités'),
        choice('Autre placement', 'other', 'Placement'),
      ],
    },
    { title: titles.loans, choices: [choice('Crédit', 'loan')] },
  ],
  direction: 'Opération',
  deposit: 'Ajouter',
  withdraw: 'Retirer',
  amount: 'Montant',
  current: 'Solde actuel :',
  submit: 'Valider',
};
