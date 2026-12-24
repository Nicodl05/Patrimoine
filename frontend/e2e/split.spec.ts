import { expect, test, type Page } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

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

const BOX = 'Partage';
const box = (page: Page) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name: BOX, exact: true }) });

async function typeShares(page: Page, first: string, second: string) {
  await box(page).getByLabel(fr.line.fixedShare('Nico')).fill(first);
  await box(page).getByLabel(fr.line.fixedShare('Maëlys')).fill(second);
}

test('amounts per member give the total, created, edited and simulated', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('foyer.theme', 'auto');
  });
  await page.goto('/budget');
  await page.getByRole('button', { name: fr.budget.newBox }).click();
  await expect(page.getByRole('dialog').getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type(BOX);
  await page.keyboard.press('Enter');
  const card = box(page);
  const total = card.getByTestId('box-total');

  // Creation: the amount field is read-only, the two parts are typed.
  await card.getByLabel(fr.budget.lineName).fill('Prêt appartement');
  await card.getByRole('button', { name: 'montants', exact: true }).click();
  await expect(card.getByLabel(fr.budget.amount, { exact: true })).not.toBeEditable();
  await typeShares(page, '700', '500');
  await card.getByRole('button', { name: fr.budget.add, exact: true }).click();
  await expect(total).toHaveText(/1\s?200\s€/);
  await page.keyboard.press('Escape');

  // Editing from the row, without the details panel.
  await card.getByRole('button', { name: fr.line.typeShares('Prêt appartement') }).click();
  await typeShares(page, '800', '500');
  await page.keyboard.press('Enter');
  await expect(total).toHaveText(/1\s?300\s€/);

  const group = card.getByRole('group', { name: fr.line.splitFor('Prêt appartement') });
  await group.getByRole('button', { name: '%' }).click();
  await card.getByLabel(fr.line.percentShare('Nico')).fill('60');
  await page.keyboard.press('Enter');
  await expect(card.getByTestId('split-hint')).toContainText('60 / 40');
  await group.getByRole('button', { name: '50/50' }).click();
  await expect(group.getByRole('button', { name: '50/50' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(total).toHaveText(/1\s?300\s€/);

  // Simulation computes the total too, and leaves nothing behind.
  await page.getByRole('button', { name: fr.sim.toggle, exact: true }).click();
  await group.getByRole('button', { name: 'montants' }).click();
  await typeShares(page, '900', '600');
  await page.keyboard.press('Enter');
  await expect(total).toHaveText(/1\s?500\s€/);
  page.once('dialog', (dialog) => void dialog.accept());
  await page
    .getByRole('region', { name: fr.sim.banner })
    .getByRole('button', { name: fr.sim.cancel })
    .click();
  await expect(total).toHaveText(/1\s?300\s€/);

  await group.getByRole('button', { name: 'montants' }).click();
  await typeShares(page, '800', '500');
  await page.keyboard.press('Enter');
  for (const [width, height] of [
    [375, 812],
    [768, 1024],
    [1440, 900],
  ] as const) {
    for (const theme of ['light', 'dark'] as const) {
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.setViewportSize({ width, height });
      await group.getByRole('button', { name: 'montants' }).click();
      await card.screenshot({ path: `e2e/screenshots/split-${theme}-${width}.png` });
      await page.keyboard.press('Escape');
    }
  }

  await page.getByRole('button', { name: fr.budget.menu(BOX) }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: fr.box.remove }).click();
  await dialog.getByRole('radio', { name: fr.box.deleteLines }).check();
  await dialog.getByRole('button', { name: fr.box.confirmDelete }).click();
  await expect(card).toHaveCount(0);
});
