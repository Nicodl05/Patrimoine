import { expect, test } from '@playwright/test';
import { fiche } from '../src/lib/i18n/fiche';
import { fr } from '../src/lib/i18n/fr';

test('the loan is computed automatically and kept', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/invest');
  const open = () =>
    page
      .getByTestId('placements')
      .getByRole('button', { name: fr.wealth.editLoan('Crédit appartement') })
      .click();
  const dialog = page.getByRole('dialog');
  const save = dialog.getByRole('button', { name: fiche.save });
  await open();
  // Demo loan, restored at the end so the other tests keep their figures.
  const labels = [fiche.principal, fiche.rate, fiche.startDate, fiche.duration];
  const initial: string[] = [];
  for (const label of labels) initial.push(await dialog.getByLabel(label).inputValue());

  await dialog.getByRole('radio', { name: fiche.modes.manual }).check();
  await dialog.getByLabel(fiche.remaining).fill('150 000');
  await save.click();
  await expect(dialog.getByText(fiche.saved)).toBeVisible();

  await dialog.getByRole('radio', { name: fiche.modes.auto }).check();
  await dialog.getByLabel(fiche.principal).fill('200 000');
  await dialog.getByLabel(fiche.rate).fill('abc');
  await dialog.getByLabel(fiche.startDate).fill('2022-01-05');
  await dialog.getByLabel(fiche.duration).fill('240');
  await save.click();
  await expect(dialog.getByLabel(fiche.rate)).toHaveAttribute('aria-invalid', 'true');
  await expect(dialog.getByText(fiche.invalid.rate)).toBeVisible();

  await dialog.getByLabel(fiche.rate).fill('1,5');
  await save.click();
  await expect(dialog.getByText(fiche.saved)).toBeVisible();
  const capital = dialog.getByTestId('computed-remaining_cents');
  await expect(capital).toContainText('€');
  const shown = await capital.innerText();

  await page.reload();
  await open();
  await expect(dialog.getByRole('radio', { name: fiche.modes.auto })).toBeChecked();
  await expect(dialog.getByLabel(fiche.rate)).toHaveValue('1,5');
  await expect(capital).toHaveText(shown);
  expect(await dialog.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(
    0,
  );

  for (const [index, label] of labels.entries())
    await dialog.getByLabel(label).fill(initial[index] ?? '');
  await save.click();
  await expect(dialog.getByText(fiche.saved)).toBeVisible();
});
