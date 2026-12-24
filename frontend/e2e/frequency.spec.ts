import { expect, test, type Locator } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

const digits = async (locator: Locator) => (await locator.innerText()).replace(/\s/g, '');

test('an annual amount shows its monthly equivalent and the totals follow', async ({ page }) => {
  await page.goto('/budget');
  const total = page.getByTestId('donut-total');
  await expect(total).toBeVisible();
  const before = await digits(total);

  await page.getByRole('button', { name: fr.budget.newBox }).click();
  await expect(page.getByRole('dialog').getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type('Cotisations');
  await page.keyboard.press('Enter');
  const card = page
    .locator('section')
    .filter({ has: page.getByRole('heading', { name: 'Cotisations', exact: true }) });
  await card.getByLabel(fr.budget.lineName).fill('Club');
  await card.getByLabel(fr.budget.amount).fill('600');
  await expect(card.getByLabel(fr.line.frequency)).toHaveValue('monthly');
  await card.getByLabel(fr.line.frequency).selectOption('annual');
  await card.getByLabel(fr.budget.amount).press('Enter');
  await expect(card.getByLabel(fr.line.frequency)).toHaveValue('monthly');
  await page.keyboard.press('Escape');

  await expect(card.getByTestId('monthly-equivalent')).toHaveText(/600\s€\/an,\s+soit 50\s€\/mois/);
  await expect(card.getByTestId('box-total')).toHaveText(/^\s*50\s€/);
  await expect.poll(() => digits(total)).not.toBe(before);
  const annual = await digits(total);

  await card.getByLabel(fr.budget.frequencyOf('Club')).selectOption('quarterly');
  await expect(card.getByTestId('monthly-equivalent')).toHaveText(
    /600\s€\/trimestre,\s+soit 200\s€\/mois/,
  );
  await expect(card.getByTestId('box-total')).toHaveText(/^\s*200\s€/);
  await expect.poll(() => digits(total)).not.toBe(annual);

  // Leave the shared database as found.
  await page.getByRole('button', { name: fr.budget.menu('Cotisations') }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: fr.box.remove }).click();
  await dialog.getByRole('radio', { name: fr.box.deleteLines }).check();
  await dialog.getByRole('button', { name: fr.box.confirmDelete }).click();
  await expect.poll(() => digits(total)).toBe(before);
});
