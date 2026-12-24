import { expect, test, type Page } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';
import { PAGE_PATHS } from './paths';

// Any console error, CSP violations included, fails the test.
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

const background = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor);

async function expectComfortableTargets(page: Page) {
  // The visually hidden skip link only takes its size once focused.
  const small = await page
    .locator('a:visible, button:visible, label:visible')
    .evaluateAll((elements) =>
      elements
        .filter((element) => element.getAttribute('href') !== '#contenu')
        .map((element) => ({ text: element.textContent, box: element.getBoundingClientRect() }))
        .filter(({ box }) => box.width < 44 || box.height < 44)
        .map(({ text, box }) => `${text} ${box.width}x${box.height}`),
    );
  expect(small).toEqual([]);
}

test('every page fits 360px with 44px targets and reachable controls', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  for (const [name, path] of PAGE_PATHS) {
    await page.goto(path);
    await expect(page.getByRole('heading', { level: 1 })).toContainText(fr.nav[name]);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
    await expectComfortableTargets(page);
    for (const label of Object.values(fr.nav))
      await expect(
        page.getByRole('navigation', { name: fr.mainNav }).getByRole('link', { name: label }),
      ).toBeInViewport();
  }
});

test('the menu navigates, moves focus and supports the back button', async ({ page }) => {
  await page.goto('/');
  const nav = page.getByRole('navigation', { name: fr.mainNav });
  await nav.getByRole('link', { name: fr.nav.budget }).click();
  await expect(page).toHaveURL(/\/budget$/);
  await expect(page.getByRole('heading', { level: 1 })).toBeFocused();
  await expect(nav.getByRole('link', { name: fr.nav.budget })).toHaveAttribute(
    'aria-current',
    'page',
  );
  await page.goBack();
  await expect(page.getByRole('heading', { level: 1 })).toContainText(fr.nav.home);
});

test('theme is dark by default and remembers a choice', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/parametres');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  const dark = await background(page);

  await page.getByRole('radio', { name: fr.settings.themes.light }).check();
  const light = await background(page);
  expect(light).not.toBe(dark);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  expect(await background(page)).toBe(light);

  await page.getByRole('radio', { name: fr.settings.themes.auto }).check();
  await page.reload();
  expect(await background(page)).toBe(light);
  await page.emulateMedia({ colorScheme: 'dark' });
  expect(await background(page)).toBe(dark);
});

test('the eye masks amounts and is remembered', async ({ page }) => {
  await page.goto('/');
  const eye = page.getByRole('button', { name: fr.amounts.hide });
  await eye.click();
  const masked = page.getByTestId('tile-rest').getByText('••••').first();
  await expect(masked).toBeVisible();
  await page.reload();
  await expect(eye).toHaveAttribute('aria-pressed', 'true');
  await expect(masked).toBeVisible();
  await expect(page.locator('main')).not.toContainText(/\d\s€/);
});

test('demo mode explains why there is no backup', async ({ page }) => {
  await page.goto('/parametres');
  const backup = page.getByRole('region', { name: fr.backup.title });
  await expect(backup).toContainText(fr.backup.demo);
  await expect(backup.getByRole('button')).toHaveCount(0);
});
