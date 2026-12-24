import { expect, test, type Locator, type Page } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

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

const digits = async (locator: Locator) => (await locator.innerText()).replace(/\s/g, '');

async function open(page: Page) {
  await page.goto('/budget');
  await expect(page.getByTestId('donut-total')).toBeVisible();
}

const box = (page: Page, name: string) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name, exact: true }) });

async function createBox(page: Page, name: string) {
  await page.getByRole('button', { name: fr.budget.newBox }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type(name);
  await page.keyboard.press('Enter');
  await expect(box(page, name).getByLabel(fr.budget.lineName)).toBeFocused();
}

async function addLine(page: Page, name: string, amount: string) {
  await page.keyboard.type(name);
  await page.keyboard.press('Enter');
  await page.keyboard.type(amount);
  await page.keyboard.press('Enter');
}

async function deleteBox(page: Page, name: string) {
  await page.getByRole('button', { name: fr.budget.menu(name) }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: fr.box.remove }).click();
  await dialog.getByRole('radio', { name: fr.box.deleteLines }).check();
  await dialog.getByRole('button', { name: fr.box.confirmDelete }).click();
  await expect(box(page, name)).toHaveCount(0);
}

test('a box with three lines takes under 30 seconds and everything follows', async ({ page }) => {
  await open(page);
  const total = page.getByTestId('donut-total');
  const remainder = page.getByTestId(`remainder-${fr.summary.household}`);
  const before = [await digits(total), await digits(remainder)];

  const started = Date.now();
  await createBox(page, 'Animaux');
  await addLine(page, 'Croquettes', '900');
  await addLine(page, 'Vétérinaire', '600,50');
  await addLine(page, 'Jouets', '1 099,50');
  await expect(box(page, 'Animaux').getByTestId('box-total')).toHaveText(/2\s?600\s€/);
  const seconds = (Date.now() - started) / 1000;
  console.log(`box and three lines: ${seconds.toFixed(1)} s (scripted)`);
  expect(seconds).toBeLessThan(30);
  await page.keyboard.press('Escape');

  await expect(page.getByText(fr.save.saved, { exact: true })).toBeVisible();
  expect(await digits(total)).not.toBe(before[0]);
  expect(await digits(remainder)).not.toBe(before[1]);
  await expect(page.locator('[data-slice="Animaux"]')).toHaveCount(1);

  // Inline edit: Enter saves and moves to the next line, Escape cancels.
  const card = box(page, 'Animaux');
  await card.getByRole('button', { name: fr.budget.editAmount('Croquettes') }).click();
  await page.keyboard.type('1000');
  await page.keyboard.press('Enter');
  await expect(card.getByLabel(fr.budget.editAmount('Vétérinaire'))).toBeFocused();
  await page.keyboard.type('1');
  await page.keyboard.press('Escape');
  await expect(card.getByTestId('box-total')).toHaveText(/2\s?700\s€/);
  await expect(card.getByText('600,50')).toBeVisible();

  // Owner tag: one click.
  await card
    .getByRole('button', { name: fr.budget.ownerAction('Jouets', fr.budget.common) })
    .click();
  await expect(
    card.getByRole('button', { name: fr.budget.ownerAction('Jouets', 'Nico') }),
  ).toBeVisible();

  // Highlight works both ways.
  await page.getByRole('button', { name: fr.budget.highlight('Animaux') }).click();
  const legend = page.getByRole('complementary').getByRole('button', { name: /^Animaux/ });
  await expect(legend).toHaveAttribute('aria-pressed', 'true');
  await legend.click();
  await expect(page.getByRole('button', { name: fr.budget.highlight('Animaux') })).toHaveAttribute(
    'aria-pressed',
    'false',
  );

  // Details: quarterly shows both values, a wrong fixed split is refused.
  await card.getByRole('button', { name: fr.budget.details('Croquettes') }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel(fr.line.frequencies.quarterly).check();
  await dialog.getByLabel(fr.line.splits.fixed).check();
  await dialog.getByLabel(fr.line.fixedShare('Nico')).fill('1');
  await dialog.getByLabel(fr.line.fixedShare('Maëlys')).fill('1');
  errors = [];
  await dialog.getByRole('button', { name: fr.line.save }).click();
  await expect(dialog.getByRole('alert')).toContainText('333,33');
  expect(errors.every((text) => text.includes('422'))).toBe(true);
  errors = [];
  await dialog.getByLabel(fr.line.fixedShare('Nico')).fill('200');
  await dialog.getByLabel(fr.line.fixedShare('Maëlys')).fill('133,33');
  await dialog.getByRole('button', { name: fr.line.save }).click();
  await expect(dialog).toBeHidden();
  await expect(card.getByText(/1\s?000\s€\/trimestre/)).toBeVisible();
  await expect(card.getByText(/333,33\s€\/mois/)).toBeVisible();

  // Delete and undo.
  await card.getByRole('button', { name: fr.budget.details('Vétérinaire') }).click();
  await page.getByRole('dialog').getByRole('button', { name: fr.line.remove }).click();
  await expect(card.getByText('Vétérinaire')).toHaveCount(0);
  await page.getByRole('button', { name: fr.save.undo }).click();
  await expect(card.getByText('Vétérinaire')).toBeVisible();

  await deleteBox(page, 'Animaux');
  await expect.poll(() => digits(total)).toBe(before[0]);
});

test('a failed save keeps the input and can be retried', async ({ page }) => {
  await open(page);
  await createBox(page, 'Essai');
  await page.route('**/api/lines', (route) => route.abort());
  await addLine(page, 'Hors ligne', '12');
  await expect(page.getByText(fr.save.failed)).toBeVisible();
  await expect(box(page, 'Essai').getByText('Hors ligne')).toBeVisible();
  await page.unroute('**/api/lines');
  await page.getByRole('button', { name: fr.save.retry }).click();
  await expect(box(page, 'Essai').getByTestId('box-total')).toHaveText(/12\s€/);
  errors = errors.filter((text) => !text.includes('net::ERR_FAILED'));
  await deleteBox(page, 'Essai');
});

test('boxes move from the menu and by drag and drop, lines change box', async ({ page }) => {
  await open(page);
  const titles = () => page.locator('section h3').allInnerTexts();
  const initial = await titles();

  await page.getByRole('button', { name: fr.budget.menu('Alimentation') }).click();
  await page.getByRole('dialog').getByRole('button', { name: fr.box.moveAfter }).click();
  await expect
    .poll(async () => (await titles()).indexOf('Transport'))
    .toBe(initial.indexOf('Alimentation'));
  await page.keyboard.press('Escape');
  // Tall window: the sticky remainder bar must not cover the drop target.
  await page.setViewportSize({ width: 1440, height: 1600 });
  await box(page, 'Alimentation')
    .locator('header')
    .dragTo(box(page, 'Transport'), { targetPosition: { x: 100, y: 20 } });
  await expect.poll(titles).toEqual(initial);

  const line = box(page, 'Transport').locator('li').filter({ hasText: 'Parking' });
  await line.dragTo(box(page, 'Santé'), { targetPosition: { x: 100, y: 20 } });
  await expect(box(page, 'Santé').getByText('Parking')).toBeVisible();
  await box(page, 'Santé')
    .getByRole('button', { name: fr.budget.details('Parking') })
    .click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('radio', { name: 'Transport', exact: true }).check();
  await dialog.getByRole('button', { name: fr.line.save }).click();
  await expect(box(page, 'Transport').getByText('Parking')).toBeVisible();
});

test('budget fits 360px with 44px targets, and masks amounts', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await open(page);
  const overflow = () =>
    page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(await overflow()).toBeLessThanOrEqual(0);
  const small = () =>
    page
      .locator('a:visible, button:visible, summary:visible, label.choice:visible')
      .evaluateAll((elements) =>
        elements
          .filter((element) => element.getAttribute('href') !== '#contenu')
          .map((element) => ({
            text: element.getAttribute('aria-label') ?? element.textContent.trim(),
            box: element.getBoundingClientRect(),
          }))
          .filter(({ box }) => box.width < 43.9 || box.height < 43.9)
          .map(({ text, box }) => `${text} ${box.width}x${box.height}`),
      );
  expect(await small()).toEqual([]);

  await page.locator('.summary-bar summary').click();
  expect(await overflow()).toBeLessThanOrEqual(0);
  await page.getByRole('button', { name: fr.budget.details('Taxe foncière') }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  expect(await small()).toEqual([]);
  expect(await overflow()).toBeLessThanOrEqual(0);
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: fr.amounts.hide }).click();
  await expect(page.getByTestId('donut-total')).toContainText('••••');
  await expect(page.locator('main')).not.toContainText(/\d\s€/);
  await page.getByRole('button', { name: fr.amounts.hide }).click();
});

test('the detail page shows every line, edits it and jumps between boxes', async ({ page }) => {
  await page.goto('/detail');
  const nav = page.getByRole('navigation', { name: fr.detail.nav });
  await nav.getByRole('link', { name: /^Vacances/ }).click();
  await expect(page).toHaveURL(/#detail-box-\d+$/);
  const card = box(page, 'Vacances');
  await expect(card).toBeInViewport();
  await expect(card.getByTestId('line-detail')).toContainText(fr.line.splits.income);
  await expect(card.getByText(fr.budget.provision)).toBeVisible();

  const amount = fr.budget.editAmount('Vacances d’été'.replace('’', "'"));
  const total = card.getByTestId('box-total');
  const before = await digits(total);
  await card.getByRole('button', { name: amount }).click();
  await card.getByRole('textbox', { name: amount }).fill('2400');
  await page.keyboard.press('Enter');
  await expect(total).toHaveText(/200\s€/);
  await card.getByRole('button', { name: amount }).click();
  await card.getByRole('textbox', { name: amount }).fill('2160');
  await page.keyboard.press('Enter');
  await expect.poll(() => digits(total)).toBe(before);
});

test('only boxes of the same nature are offered as targets', async ({ page }) => {
  await open(page);
  await page.getByRole('button', { name: fr.budget.details('Salaire Nico') }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('radio', { name: 'Revenus', exact: true })).toBeChecked();
  await expect(dialog.getByRole('radio', { name: 'Transport', exact: true })).toHaveCount(0);
  await page.keyboard.press('Escape');

  await page.getByRole('button', { name: fr.budget.menu('Vacances') }).click();
  await dialog.getByRole('button', { name: fr.box.remove }).click();
  const targets = dialog.getByLabel(fr.box.target).locator('option');
  await expect(targets.filter({ hasText: 'Logement' })).toHaveCount(1);
  await expect(targets.filter({ hasText: /^(Revenus|Impôts|Épargne|Vacances)$/ })).toHaveCount(0);
});
