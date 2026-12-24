import { expect, test } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';
import { DEMO_USER, STATE } from './paths';

test('signs in to the demo', async ({ page }) => {
  await page.goto('/budget');
  await expect(page.getByText(fr.demo)).toBeVisible();
  await page.getByLabel(fr.login.name).fill(DEMO_USER.name);
  await page.getByLabel(fr.login.password).fill(DEMO_USER.password);
  await page.getByRole('button', { name: fr.login.submit }).click();
  await expect(page.getByRole('heading', { level: 1, name: fr.nav.budget })).toBeVisible();
  await page.context().storageState({ path: STATE });
});
