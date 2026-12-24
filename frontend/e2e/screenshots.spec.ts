import { expect, test } from '@playwright/test';
import { fiche } from '../src/lib/i18n/fiche';
import { fr } from '../src/lib/i18n/fr';
import { PAGE_PATHS } from './paths';

const SIZES = [
  [375, 812],
  [768, 1024],
  [1100, 800],
  [1440, 900],
] as const;

for (const theme of ['light', 'dark'] as const) {
  for (const [width, height] of SIZES) {
    test(`screenshots ${theme} ${width}`, async ({ page }) => {
      // Captures follow the emulated device theme.
      await page.addInitScript(() => {
        localStorage.setItem('foyer.theme', 'auto');
      });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.setViewportSize({ width, height });
      const shot = (name: string) =>
        page.screenshot({ path: `e2e/screenshots/${name}-${theme}-${width}.png` });
      for (const [name, path] of PAGE_PATHS) {
        await page.goto(path);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        if (name === 'budget') await expect(page.getByTestId('donut-total')).toBeVisible();
        await page.evaluate(() => document.fonts.ready);
        await shot(name);
        if (name === 'invest') await expect(page.getByTestId('invest-total')).toBeVisible();
        if (name === 'invest') await shot(name);
        if (name === 'home' || name === 'detail' || name === 'invest')
          await page.screenshot({
            path: `e2e/screenshots/${name}-full-${theme}-${width}.png`,
            fullPage: true,
          });
      }
      await page.goto('/invest');
      await page.getByRole('button', { name: fr.invest.add }).click();
      await expect(page.getByRole('dialog').getByRole('group').first()).toBeVisible();
      await shot('addpicker');
      await page.getByRole('dialog').getByRole('button', { name: 'Livret A' }).click();
      await shot('addform');
      await page.goto('/invest');
      await page.getByTestId('class-cash').click();
      const topUp = page.getByRole('button', { name: /^Compléter / }).first();
      await topUp.scrollIntoViewIfNeeded();
      await shot('passbooks');
      await topUp.click();
      await expect(page.getByRole('dialog').getByRole('textbox')).toBeVisible();
      await shot('deposit');
      await page.goto('/invest');
      await page.getByTestId('class-pea').click();
      await page.getByRole('button', { name: fr.invest.details('PEA Nico') }).click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await shot('investsheet');
      await page.goto('/invest');
      await page.getByRole('button', { name: fr.wealth.editProperty('Appartement') }).click();
      await expect(page.getByRole('dialog').getByLabel(fiche.name)).toBeVisible();
      await shot('property');
      await page.goto('/invest');
      await page.getByTestId('placements').scrollIntoViewIfNeeded();
      await page.getByTestId('placements').screenshot({
        path: `e2e/screenshots/placements-${theme}-${width}.png`,
      });
      await page
        .getByTestId('placements')
        .getByRole('button', { name: fr.wealth.editLoan('Crédit appartement') })
        .click();
      await expect(page.getByRole('dialog').getByLabel(fiche.loanName)).toBeVisible();
      await shot('loan');
      await page.getByRole('dialog').getByRole('radio', { name: fiche.modes.auto }).check();
      await page.getByRole('dialog').getByTestId('loan-repayment').scrollIntoViewIfNeeded();
      await shot('loan-repayment');
      await page.goto('/budget');
      await expect(page.getByTestId('donut-total')).toBeVisible();
      await page.screenshot({
        path: `e2e/screenshots/budget-full-${theme}-${width}.png`,
        fullPage: true,
      });
      await page.getByRole('button', { name: fr.budget.details('Taxe foncière') }).click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await shot('sheet');
      await page.keyboard.press('Escape');
      await page.getByRole('button', { name: fr.budget.menu('Vacances') }).click();
      await page.getByRole('button', { name: fr.box.edit }).click();
      await shot('boxsheet');
    });
  }
}
