import { expect, test } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

// Demo household: whatever is changed here is put back.
test.describe.configure({ mode: 'serial' });

test('a percentage split completes itself and shows on the line', async ({ page }) => {
  await page.goto('/budget');
  const row = page.locator('[data-line]').filter({ hasText: 'Courses' });
  const open = () => row.getByRole('button', { name: fr.budget.details('Courses') }).click();
  const dialog = page.getByRole('dialog');
  await open();
  await dialog.getByRole('radio', { name: fr.line.splits.percent }).check();
  await dialog.getByLabel(fr.line.percentShare('Nico')).fill('70');
  await expect(dialog.getByLabel(fr.line.percentShare('Maëlys'))).toHaveValue('30');
  await dialog.getByRole('button', { name: fr.line.save }).click();
  await expect(dialog).toBeHidden();
  await expect(row.getByTestId('split-hint')).toContainText('70 / 30');

  await open();
  await dialog.getByRole('radio', { name: fr.line.splits.equal }).check();
  await dialog.getByRole('button', { name: fr.line.save }).click();
  await expect(row.getByTestId('split-hint')).toHaveCount(0);
});

test('a line can be set to zero and back', async ({ page }) => {
  await page.goto('/budget');
  const amount = fr.budget.editAmount('Parking');
  const button = page.getByRole('button', { name: amount });
  const type = async (value: string) => {
    await button.click();
    await page.getByRole('textbox', { name: amount }).fill(value);
    await page.getByRole('textbox', { name: amount }).blur();
  };
  await type('0');
  await expect(button).toHaveText(/^\s*0\s€\s*$/);
  await type('95');
  await expect(button).toHaveText(/^\s*95\s€\s*$/);
});

test('one member view is read from the server and remembered', async ({ page }) => {
  await page.goto('/budget');
  const scope = page.getByTestId('scope');
  await scope.getByRole('radio', { name: 'Maëlys' }).check();
  await expect(page.getByTestId('remainder-Maëlys')).toBeVisible();
  await expect(page.getByTestId('remainder-Nico')).toHaveCount(0);
  await expect(page.getByText('Salaire Nico')).toHaveCount(0);
  await expect(page.getByTestId('viewer-share').first()).toContainText('Maëlys');

  await page.reload();
  await expect(scope.getByRole('radio', { name: 'Maëlys' })).toBeChecked();
  await page.goto('/invest');
  await expect(scope.getByRole('radio', { name: 'Maëlys' })).toBeChecked();
  await expect(page.getByTestId('invest-member')).toHaveCount(1);
  // A common holding shows half: it cannot be edited from here.
  await page.getByTestId('class-real_estate').click();
  const detail = page.getByTestId('class-detail');
  await expect(detail).toContainText(fr.wealth.halfShown);
  await expect(
    detail.getByRole('button', { name: fr.invest.editValue('Appartement') }),
  ).toHaveCount(0);
  await page.screenshot({ path: 'e2e/screenshots/scope-invest.png', fullPage: true });
  await page.goto('/budget');
  await page.screenshot({ path: 'e2e/screenshots/scope-budget.png' });
  await scope.getByRole('radio', { name: fr.scope.household }).check();
  await expect(page.getByTestId('remainder-Nico')).toBeVisible();
});

for (const width of [1440, 375]) {
  test(`every tile of the map is legible at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/invest');
    const tiles = page.locator('[data-testid^="tile-"][role="button"]');
    await expect(tiles).toHaveCount(6);
    for (const tile of await tiles.all()) {
      // On a phone the share gives way, so that a label never takes a third line.
      if (width < 600) expect(await tile.locator('text').count()).toBeLessThanOrEqual(2);
      else await expect(tile).toContainText('%');
      await expect(tile).toContainText('€');
      // No text runs past its tile.
      const outside = await tile.evaluate((node) => {
        const frame = node.getBoundingClientRect();
        return [...node.querySelectorAll('text')].filter((text) => {
          const box = text.getBoundingClientRect();
          return box.right > frame.right + 0.5 || box.top < frame.top - 0.5;
        }).length;
      });
      expect(outside).toBe(0);
    }
  });
}
