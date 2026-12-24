import { expect, test, type Locator, type Page } from '@playwright/test';
import { fr } from '../src/lib/i18n/fr';

// Demo household: whatever is reordered here is put back.
test.describe.configure({ mode: 'serial' });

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

const box = (page: Page, name: string) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name, exact: true }) });
const names = async (card: Locator) =>
  (await card.locator('[data-line] [data-edit="name"]').allInnerTexts()).map((text) => text.trim());
const handle = (card: Locator, name: string) =>
  card.getByRole('button', { name: fr.budget.reorder(name) });
const swapped = ([first = '', second = '', ...rest]: string[]) => [second, first, ...rest];
const saved = (page: Page) => expect(page.getByText(fr.save.saved, { exact: true })).toBeVisible();

async function open(page: Page, path = '/budget') {
  await page.goto(path);
  const card = box(page, 'Transport');
  await expect(card.locator('[data-line]').first()).toBeVisible();
  return card;
}

async function frame(locator: Locator) {
  const bounds = await locator.boundingBox();
  if (!bounds) throw new Error('not visible');
  return bounds;
}

/** Drags the handle of one line below the middle of another row. */
async function drag(page: Page, card: Locator, name: string, below: number) {
  const grip = handle(card, name);
  await grip.scrollIntoViewIfNeeded();
  const from = await frame(grip);
  const to = await frame(card.locator('[data-line]').nth(below));
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(from.x + from.width / 2, to.y + to.height - 3, { steps: 8 });
  await expect(page.getByTestId('drop-indicator')).toHaveCount(1);
  await page.mouse.up();
}

test('a line is dragged by its handle and the order is kept', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1600 });
  let card = await open(page);
  const initial = await names(card);
  const [top = '', second = ''] = initial;
  await drag(page, card, top, 1);
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  await saved(page);
  await page.reload();
  card = await open(page);
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  await drag(page, card, second, 1);
  await expect.poll(() => names(card)).toEqual(initial);
  await saved(page);
});

test('arrow keys move a line, keep focus and announce it', async ({ page }) => {
  let card = await open(page, '/detail');
  const initial = await names(card);
  const [top = ''] = initial;
  const grip = handle(card, top);
  await grip.focus();
  await page.keyboard.press('ArrowDown');
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  await expect(grip).toBeFocused();
  await expect(page.getByTestId('sort-announcement')).toHaveText(
    fr.budget.moved(top, 2, initial.length),
  );
  await saved(page);
  await page.reload();
  card = await open(page, '/detail');
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  await handle(card, top).focus();
  await page.keyboard.press('ArrowUp');
  await expect.poll(() => names(card)).toEqual(initial);
  await saved(page);
});

test('a simulated order is not saved', async ({ page }) => {
  let card = await open(page);
  const initial = await names(card);
  const [top = ''] = initial;
  await page.getByRole('button', { name: fr.sim.toggle, exact: true }).click();
  await handle(card, top).focus();
  await page.keyboard.press('ArrowDown');
  await expect(page.getByTestId('sim-count')).toHaveText(fr.sim.count(1));
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  page.once('dialog', (dialog) => void dialog.accept());
  await page.reload();
  card = await open(page);
  await expect.poll(() => names(card)).toEqual(initial);
});

test('a finger can drag a line on a phone', async ({ browser }) => {
  const context = await browser.newContext({
    viewport: { width: 375, height: 812 },
    hasTouch: true,
    isMobile: true,
    storageState: 'test-results/demo-session.json',
  });
  const page = await context.newPage();
  const card = await open(page);
  const initial = await names(card);
  const [top = '', second = ''] = initial;
  const touch = await context.newCDPSession(page);
  const swipe = async (name: string, below: number) => {
    const grip = handle(card, name);
    await grip.evaluate((node) => {
      node.scrollIntoView({ block: 'center' });
    });
    const from = await frame(grip);
    const to = await frame(card.locator('[data-line]').nth(below));
    const x = from.x + from.width / 2;
    const send = (type: 'touchStart' | 'touchMove' | 'touchEnd', y?: number) =>
      touch.send('Input.dispatchTouchEvent', {
        type,
        touchPoints: y === undefined ? [] : [{ x, y }],
      });
    await send('touchStart', from.y + from.height / 2);
    for (let step = 1; step <= 6; step++)
      await send(
        'touchMove',
        from.y + from.height / 2 + ((to.y + to.height - 3 - from.y - from.height / 2) * step) / 6,
      );
    await send('touchEnd');
  };
  await swipe(top, 1);
  await expect.poll(() => names(card)).toEqual(swapped(initial));
  await swipe(second, 1);
  await expect.poll(() => names(card)).toEqual(initial);
  await saved(page);
  await context.close();
});
