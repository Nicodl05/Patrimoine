import { expect, test, type Locator, type Page } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

// Any console error, CSP violations included, fails the test.
let errors: string[] = [];
test.beforeEach(({ page }) => {
  errors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(error.message));
});
test.afterEach(() => {
  expect(errors).toEqual([]);
});

const digits = async (locator: Locator) => (await locator.innerText()).replace(/\s/g, '');
const box = (page: Page, name: string) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name, exact: true }) });
const simulate = (page: Page) => page.getByRole('button', { name: fr.sim.toggle, exact: true });
const banner = (page: Page) => page.getByRole('region', { name: fr.sim.banner });

/** A new box with one line of 900 €, typed in the simulation. */
async function sketch(page: Page, name: string) {
  await page.getByRole('button', { name: fr.budget.newBox }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type(name);
  await page.keyboard.press('Enter');
  await expect(box(page, name).getByLabel(fr.budget.lineName)).toBeFocused();
  await page.keyboard.type('Essai');
  await page.keyboard.press('Enter');
  await page.keyboard.type('900');
  await page.keyboard.press('Enter');
  await page.keyboard.press('Escape');
  await expect(box(page, name).getByTestId('box-total')).toHaveText(/900\s€/);
}

async function open(page: Page) {
  await page.goto('/budget');
  await expect(page.getByTestId('donut-total')).toBeVisible();
  await simulate(page).click();
  await expect(banner(page)).toBeVisible();
}

test('a simulation changes totals and charts but is never saved', async ({ page }) => {
  await open(page);
  const total = page.getByTestId('donut-total');
  const before = await digits(total);
  await sketch(page, 'Hypothèse');
  await expect.poll(() => digits(total)).not.toBe(before);
  await expect(page.locator('[data-slice="Hypothèse"]')).toHaveCount(1);
  await expect(page.getByTestId('sim-count')).toHaveText(fr.sim.count(2));

  // Survives navigation, the home page keeps the saved figures.
  await page.getByRole('link', { name: fr.nav.detail }).click();
  await expect(box(page, 'Hypothèse').getByTestId('box-total')).toHaveText(/900\s€/);
  await page.getByRole('link', { name: fr.nav.home }).click();
  await expect(banner(page)).toBeVisible();
  await expect(page.getByText('Hypothèse')).toHaveCount(0);

  // Reloading warns, then shows what is saved.
  const warned = page.waitForEvent('dialog');
  void page.evaluate(() => {
    location.assign('/budget');
  });
  const warning = await warned;
  expect(warning.type()).toBe('beforeunload');
  await warning.accept();
  await expect.poll(() => digits(total)).toBe(before);
  await expect(banner(page)).toHaveCount(0);
  await expect(box(page, 'Hypothèse')).toHaveCount(0);
});

test('cancel restores, save persists', async ({ page }) => {
  await open(page);
  const total = page.getByTestId('donut-total');
  const before = await digits(total);
  await sketch(page, 'Projet');
  page.once('dialog', (dialog) => void dialog.accept());
  await banner(page).getByRole('button', { name: fr.sim.cancel }).click();
  await expect(banner(page)).toHaveCount(0);
  await expect(box(page, 'Projet')).toHaveCount(0);
  expect(await digits(total)).toBe(before);

  await simulate(page).click();
  await sketch(page, 'Projet');

  // A refusal names the item and keeps the simulation.
  await page.route('**/api/budget/apply', (route) =>
    route.fulfill({ status: 409, json: { title: 'Conflit fictif', operation_index: 1 } }),
  );
  await banner(page).getByRole('button', { name: fr.sim.save }).click();
  await expect(banner(page).getByRole('alert')).toContainText(fr.sim.line('Essai'));
  await expect(page.getByTestId('sim-count')).toHaveText(fr.sim.count(2));
  await page.unroute('**/api/budget/apply');
  expect(errors.every((text) => text.includes('409'))).toBe(true);
  errors = [];

  await banner(page).getByRole('button', { name: fr.sim.save }).click();
  await expect(banner(page)).toHaveCount(0);
  await page.reload();
  await expect(box(page, 'Projet').getByTestId('box-total')).toHaveText(/900\s€/);

  // Leave the shared database as found.
  await page.getByRole('button', { name: fr.budget.menu('Projet') }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: fr.box.remove }).click();
  await dialog.getByRole('radio', { name: fr.box.deleteLines }).check();
  await dialog.getByRole('button', { name: fr.box.confirmDelete }).click();
  await expect.poll(() => digits(total)).toBe(before);
});

test('lines of a duplicated box can be edited, deleted and brought back', async ({ page }) => {
  await open(page);
  await sketch(page, 'Source');
  await page.getByRole('button', { name: fr.budget.menu('Source') }).click();
  await page.getByRole('dialog').getByRole('button', { name: fr.box.duplicate }).click();
  const copy = page
    .locator('section')
    .filter({ has: page.getByRole('heading', { name: /Source.+/ }) });
  await copy.getByRole('button', { name: fr.budget.editAmount('Essai') }).click();
  await page.keyboard.type('100');
  await page.keyboard.press('Enter');
  await expect(copy.getByTestId('box-total')).toHaveText(/100\s€/);
  await copy.getByRole('button', { name: fr.budget.remove('Essai') }).click();
  await expect(copy.getByText('Essai')).toHaveCount(0);
  await page.getByRole('group').getByRole('button', { name: fr.save.undo }).click();
  await expect(copy.getByTestId('box-total')).toHaveText(/100\s€/);
  await banner(page).getByRole('button', { name: fr.sim.save }).click();
  await expect(banner(page)).toHaveCount(0);
  await expect(copy.getByTestId('box-total')).toHaveText(/100\s€/);

  for (const name of await page.locator('section h3', { hasText: 'Source' }).allInnerTexts()) {
    await page.getByRole('button', { name: fr.budget.menu(name), exact: true }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByRole('button', { name: fr.box.remove }).click();
    await dialog.getByRole('radio', { name: fr.box.deleteLines }).check();
    await dialog.getByRole('button', { name: fr.box.confirmDelete }).click();
    await expect(dialog).toBeHidden();
  }
});
