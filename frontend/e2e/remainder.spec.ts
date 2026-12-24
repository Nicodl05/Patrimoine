import { expect, test } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';
import type { Budget, RemainderLevel } from '../src/lib/types';

// Only the answer read by the page is changed: the demo data stays as it is. The old status is
// set to green on purpose, so that it cannot be what gives the colour.
const CASES: [RemainderLevel, number, string][] = [
  ['negative', -4200, 'text-bad'],
  ['low', 9000, 'text-warn'],
  ['ok', 60000, 'text-ok'],
];

for (const [level, cents, color] of CASES) {
  test(`a ${level} remainder is coloured and named`, async ({ page }) => {
    await page.route(/\/api\/budget(\?.*)?$/, async (route) => {
      const response = await route.fetch();
      const budget = (await response.json()) as Budget;
      for (const totals of [budget.household, ...budget.member_totals])
        Object.assign(totals, { remainder_level: level, remainder_cents: cents, status: 'green' });
      await route.fulfill({ response, json: budget });
    });
    const label = fr.summary.level[level];

    await page.goto('/budget');
    const bar = page.getByRole('region', { name: fr.summary.label });
    for (const name of [fr.summary.household, 'Nico', 'Maëlys']) {
      const amount = page.getByTestId(`remainder-${name}`);
      await expect(amount).toHaveAttribute('data-level', level);
      await expect(amount).toContainClass(color);
    }
    await expect(bar.getByText(label, { exact: true })).toHaveCount(3);
    await expect(bar).toContainText(fr.summary.assumption);
    for (const scheme of ['light', 'dark'] as const) {
      // The app's own theme choice wins over the device one: set it directly.
      await page.evaluate((theme) => (document.documentElement.dataset.theme = theme), scheme);
      await page.screenshot({
        path: `e2e/screenshots/remainder-${level}-${scheme}.png`,
        animations: 'disabled',
      });
    }

    await page.goto('/');
    await expect(page.getByTestId('home-level')).toHaveText(label);
    await expect(page.getByTestId('home-level')).toContainClass(color);

    await page.setViewportSize({ width: 375, height: 800 });
    await page.goto('/budget');
    await expect(page.getByTestId('phone-rest')).toContainText(label);
    await expect(page.getByTestId('phone-rest')).toContainClass(color);
    await page.screenshot({ path: `e2e/screenshots/remainder-${level}-375.png` });
  });
}
