import { expect, test } from '@playwright/test';
import { fiche } from '../src/lib/i18n/fiche';
import { fr } from '../src/lib/i18n/fr';

// Demo household: the apartment ends as it started, at 37 / 63.
test('the quota of the apartment is set and seen by each member', async ({ page }) => {
  await page.goto('/invest');
  const estate = page.getByTestId('placements');
  const dialog = page.getByRole('dialog');
  const open = () =>
    estate.getByRole('button', { name: fr.wealth.editProperty('Appartement') }).click();
  const close = async () => {
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  };
  const mine = dialog.getByLabel(fr.line.percentShare('Nico')).first();
  const theirs = dialog.getByLabel(fr.line.percentShare('Maëlys')).first();
  const saved = () =>
    page.waitForResponse((response) => response.request().method() === 'PATCH' && response.ok());

  await open();
  const save = async () => {
    const done = saved();
    await dialog.getByRole('button', { name: fiche.save }).click();
    await done;
    await expect(dialog.getByText(fiche.saved)).toBeVisible();
  };
  await dialog.getByRole('button', { name: fr.invest.quotaReset }).first().click();
  await save();
  await expect(mine).toHaveValue('');

  await mine.fill('37');
  await expect(theirs).toHaveValue('63');
  await mine.blur();
  await save();
  await expect(dialog.getByLabel(fiche.name)).toHaveValue('Appartement');
  await close();

  await page.getByTestId('class-real_estate').click();
  await expect(page.getByTestId('class-detail').getByTestId('quota-hint')).toHaveText(
    fr.invest.quotaHint('37 / 63'),
  );

  const scope = page.getByTestId('scope');
  const listed = page
    .getByTestId('placements')
    .getByRole('button', { name: fr.wealth.editProperty('Appartement') });
  await scope.getByRole('radio', { name: 'Nico' }).check();
  await expect(listed).toContainText(/98\s050\s€/);
  await expect(listed).toBeDisabled();
  await scope.getByRole('radio', { name: 'Maëlys' }).check();
  await expect(listed).toContainText(/166\s950\s€/);
  await scope.getByRole('radio', { name: fr.scope.household }).check();
  await expect(listed).toBeEnabled();
});

test('the loan has its own sheet, outside the property one', async ({ page }) => {
  await page.goto('/invest');
  const placements = page.getByTestId('placements');
  const dialog = page.getByRole('dialog');
  await placements.getByRole('button', { name: fr.wealth.editProperty('Appartement') }).click();
  await expect(dialog.getByLabel(fiche.name)).toHaveValue('Appartement');
  await expect(dialog.getByLabel(fiche.loanName)).toHaveCount(0);
  await expect(dialog.getByLabel(fiche.borrowerAmount)).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await placements.getByRole('button', { name: fr.wealth.editLoan('Crédit appartement') }).click();
  await expect(dialog.getByLabel(fiche.loanName)).toHaveValue('Crédit appartement');
  await expect(dialog.getByLabel(fr.line.percentShare('Nico'))).toHaveValue('60');
  await expect(dialog.getByLabel(fiche.repaymentLine)).toBeVisible();
  await expect(dialog.getByTestId('loan-repayment')).toContainText(/Nico\s60\s%/);
});
