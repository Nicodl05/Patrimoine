import { expect, test } from '@playwright/test';
import type { Budget } from '../src/lib/types';

const COLORS = ['indigo', 'green', 'orange', 'violet', 'pink', 'blue', 'amber', 'lime'];
// 18 boxes, the last ones tiny.
const AMOUNTS = [90000, 60000, 45000, 30000, 20000, 15000, 12000, 9000, 8000];
AMOUNTS.push(7000, 6000, 5000, 4000, 3000, 2000, 500, 200, 100);

const slices = AMOUNTS.map((amount_cents, index) => ({
  box_id: 1000 + index,
  box_ids: [1000 + index],
  name: index === 17 ? 'Abonnements et services numériques' : `Box fictive ${index + 1}`,
  icon: null,
  color: COLORS[index % 8] ?? null,
  amount_cents,
  share_bp: Math.round((amount_cents * 10000) / 316800),
}));

// The server is faked so that the household keeps its own data.
test.beforeEach(async ({ page }) => {
  await page.route(/\/api\/budget(\?.*)?$/, async (route) => {
    const response = await route.fetch();
    const budget = (await response.json()) as Budget;
    for (const pie of budget.pies) Object.assign(pie, { total_cents: 316800, slices });
    await route.fulfill({ response, json: budget });
  });
});

for (const theme of ['light', 'dark'] as const) {
  for (const width of [375, 768, 1100, 1440]) {
    test(`18 boxes are all listed, ${theme} ${width}`, async ({ page }) => {
      await page.addInitScript(() => {
        localStorage.setItem('foyer.theme', 'auto');
      });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
      await page.setViewportSize({ width, height: 800 });
      await page.goto('/budget');
      if (width === 375) await page.locator('.summary-bar summary').first().click();
      const card = page
        .locator('section.card')
        .filter({ has: page.locator('path[data-slice]') })
        .last();
      const rows = card.getByRole('listitem').getByRole('button');
      await expect(rows).toHaveCount(18);
      await expect(card.locator('path[data-slice]')).toHaveCount(18);
      for (const [index, slice] of slices.entries()) {
        const row = rows.nth(index);
        await expect(row).toContainText(slice.name);
        await expect(row.getByText('%')).toBeVisible();
        expect(await row.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
      }
      // No inner scroll may hide part of the legend.
      const clipped = await rows.last().evaluate((node) => {
        for (let box = node.parentElement; box && box !== document.body; box = box.parentElement)
          if (
            box.scrollHeight > box.clientHeight + 1 &&
            getComputedStyle(box).overflowY !== 'visible'
          )
            return true;
        return false;
      });
      expect(clipped).toBe(false);
      const tiny = await card.locator('path[data-slice]').last().boundingBox();
      expect(Math.max(tiny?.width ?? 0, tiny?.height ?? 0)).toBeGreaterThan(4);
      await card.screenshot({ path: `e2e/screenshots/donut18-${theme}-${width}.png` });
    });
  }
}
