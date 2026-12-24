// Kept apart from the router module, which needs a browser to be imported.
export const PAGE_PATHS = [
  ['home', '/'],
  ['budget', '/budget'],
  ['detail', '/detail'],
  ['invest', '/invest'],
  ['settings', '/parametres'],
] as const;

/** Signed-in session shared by the tests (demo account, ignored by git). */
export const STATE = 'test-results/demo-session.json';

// Public credentials of the demo database.
export const DEMO_USER = { name: 'Nico', password: 'demo-foyer-lapin-bleu' };
