import { expect, test } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

// Demo household: the apartment ends as it started, at 37 / 63.
test('the quota of the apartment is set and seen by each member', async ({ page }) => {
  await page.goto('/invest');
  const estate = page.getByTestId('real-estate');
  const dialog = page.getByRole('dialog');
  const open = () =>
    estate.getByRole('button', { name: fr.wealth.editProperty('Appartement') }).click();
  const close = async () => {
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  };
  const mine = dialog.getByLabel(fr.line.percentShare('Nico'));
  const theirs = dialog.getByLabel(fr.line.percentShare('Maëlys'));
  const saved = () =>
    page.waitForResponse((response) => response.request().method() === 'PATCH' && response.ok());

  await open();
  let done = saved();
  await dialog.getByRole('button', { name: fr.invest.quotaReset }).click();
  await done;
  await expect(mine).toHaveValue('');

  done = saved();
  await mine.fill('37');
  await expect(theirs).toHaveValue('63');
  await mine.blur();
  await done;
  await expect(dialog.getByLabel(fr.invest.name)).toHaveValue('Appartement');
  await close();

  await page.getByTestId('class-real_estate').click();
  await expect(page.getByTestId('class-detail').getByTestId('quota-hint')).toHaveText(
    fr.invest.quotaHint('37 / 63'),
  );

  const scope = page.getByTestId('scope');
  await scope.getByRole('radio', { name: 'Nico' }).check();
  await expect(estate).toContainText(fr.wealth.ownedBy('Nico'));
  await expect(estate.getByTestId('estate-percent')).toHaveText(/^\(37\s%\)$/);
  await expect(page.getByTestId('estate-value')).toHaveText(/^\s*98\s050\s€\s*$/);
  await scope.getByRole('radio', { name: 'Maëlys' }).check();
  await expect(estate).toContainText(fr.wealth.ownedBy('Maëlys'));
  await expect(estate.getByTestId('estate-percent')).toHaveText(/^\(63\s%\)$/);
  await expect(page.getByTestId('estate-value')).toHaveText(/^\s*166\s950\s€\s*$/);
  await scope.getByRole('radio', { name: fr.scope.household }).check();
  await expect(estate).toContainText(fr.wealth.equity);
});

test('the loan of the property block can be edited', async ({ page }) => {
  await page.goto('/invest');
  await page
    .getByTestId('real-estate')
    .getByRole('button', { name: fr.wealth.editEstateLoan('Crédit appartement') })
    .click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel(fr.wealth.loanName)).toHaveValue('Crédit appartement');
  await expect(dialog.getByLabel(fr.wealth.payment)).toBeVisible();
  await expect(dialog.getByLabel(fr.line.percentShare('Nico'))).toHaveValue('37');
});
