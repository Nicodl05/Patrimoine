import { expect, test, type Locator, type Page } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { add as words } from '../src/lib/i18n/add';
import { fiche } from '../src/lib/i18n/fiche';
import { fr } from '../src/lib/i18n/fr';

// A real (non-demo) household on a throwaway database, from first launch on.
test.describe.configure({ mode: 'serial' });

const ALEX = { name: 'Alex', password: 'trois lanternes au jardin' };
const SAM = { name: 'Sam', password: 'sept galets sous la pluie' };
const NEW_PASSWORD = 'neuf nuages sur la colline';
const CSV = fileURLToPath(
  new URL('../../backend/tests/fixtures/budget_valid.csv', import.meta.url),
);

// Any console error fails the test, CSP violations included.
let errors: string[] = [];
test.beforeEach(({ page }) => {
  errors = [];
  page.on('console', (message) => {
    // Chromium logs refused requests; these tests provoke some on purpose.
    if (
      message.type() === 'error' &&
      !/status of (401|403|422)|net::ERR_FAILED/.test(message.text())
    )
      errors.push(message.text());
  });
  page.on('pageerror', (error) => errors.push(error.message));
});
test.afterEach(() => {
  expect(errors).toEqual([]);
});

async function signIn(page: Page, user: { name: string; password: string }, path = '/') {
  await page.goto(path);
  await page.getByLabel(fr.login.name).fill(user.name);
  await page.getByLabel(fr.login.password).fill(user.password);
  await page.getByRole('button', { name: fr.login.submit }).click();
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
}

/** Light and dark captures at the three reference widths, with layout checks. */
async function capture(page: Page, name: string) {
  // Captures follow the emulated device theme.
  await page.evaluate(() => {
    localStorage.setItem('foyer.theme', 'auto');
    delete document.documentElement.dataset.theme;
  });
  for (const theme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' });
    for (const width of [375, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await page.evaluate(() => document.fonts.ready);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      );
      expect(overflow, `${name} ${width}`).toBeLessThanOrEqual(0);
      await page.screenshot({
        path: `e2e/screenshots/real-${name}-${theme}-${width}.png`,
        fullPage: true,
      });
    }
  }
  await page.setViewportSize({ width: 1280, height: 720 });
}

const box = (page: Page, name: string) =>
  page.locator('section').filter({ has: page.getByRole('heading', { name, exact: true }) });

test('first launch creates both members and signs in', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: fr.setup.title })).toBeVisible();
  await capture(page, 'setup');
  const people = page.getByRole('group', { name: /personne/ });
  for (const [index, user] of [ALEX, SAM].entries()) {
    await people.nth(index).getByLabel(fr.setup.name, { exact: true }).fill(user.name);
    await people.nth(index).getByLabel(fr.setup.password).fill(user.password);
  }
  // Refused by the server: the message sits with the right person.
  await people.nth(1).getByLabel(fr.setup.password).fill('aaaaaaaaaaaa');
  await page.getByRole('button', { name: fr.setup.submit }).click();
  await expect(people.nth(1).getByRole('alert')).toBeVisible();
  await people.nth(1).getByLabel(fr.setup.password).fill(SAM.password);
  await page.getByRole('button', { name: fr.setup.submit }).click();

  await expect(page.getByRole('heading', { name: fr.home.blankTitle })).toBeVisible();
  await expect(page.getByTestId('flow-empty')).toBeVisible();
  await expect(page.getByText(fr.demo)).toHaveCount(0);
  await capture(page, 'home-blank');
});

test('the all-zero budget is consistent everywhere', async ({ page }) => {
  await signIn(page, ALEX, '/budget');
  await expect(page.getByText(fr.budget.blankTitle)).toBeVisible();
  await expect(page.getByTestId('donut-empty')).toBeVisible();
  await expect(page.getByText(fr.charts.largest)).toHaveCount(0);
  for (const name of [ALEX.name, SAM.name, fr.summary.household]) {
    const remainder = page.getByTestId(`remainder-${name}`);
    await expect(remainder).toHaveAttribute('data-level', 'blank');
    await expect(remainder).toContainText(/^\s*0\s€/);
  }
  for (const total of await page.getByTestId('box-total').all())
    await expect(total).toHaveText(/^\s*0\s€\s*$/);
  await capture(page, 'budget-blank');
});

test('a filled line is kept and reaches the home page', async ({ page }) => {
  await signIn(page, ALEX, '/budget');
  const amount = fr.budget.editAmount('Salaire Alex');
  await page.getByRole('button', { name: amount }).click();
  await page.getByRole('textbox', { name: amount }).fill('2500');
  await page.keyboard.press('Enter');
  await expect(page.getByText(fr.save.saved, { exact: true })).toBeVisible();
  await page.reload();
  await expect(box(page, 'Revenus').getByTestId('box-total')).toHaveText(/2\s?500\s€/);
  await page.goto('/');
  await expect(page.getByText(fr.home.planned)).toBeVisible();
  await expect(page.getByTestId('flow')).toContainText(/2\s?500/);
});

test('a box with three lines takes under 30 seconds', async ({ page }) => {
  await signIn(page, ALEX, '/budget');
  const started = Date.now();
  await page.getByRole('button', { name: fr.budget.newBox }).click();
  await expect(page.getByRole('dialog').getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type('Jardin');
  await page.keyboard.press('Enter');
  await expect(box(page, 'Jardin').getByLabel(fr.budget.lineName)).toBeFocused();
  for (const [name, value] of [
    ['Plantes', '10'],
    ['Outils', '20,50'],
    ['Terreau', '9,50'],
  ] as const) {
    await page.keyboard.type(name);
    await page.keyboard.press('Enter');
    await page.keyboard.type(value);
    await page.keyboard.press('Enter');
  }
  await expect(box(page, 'Jardin').getByTestId('box-total')).toHaveText(/40\s€/);
  expect((Date.now() - started) / 1000).toBeLessThan(30);
  await expect(page.getByTestId('donut-total')).toHaveText(/40\s€/);
});

test('a CSV budget is previewed, then imported', async ({ page }) => {
  await signIn(page, ALEX, '/parametres');
  await page.getByLabel(fr.import.file).setInputFiles(CSV);
  const confirm = page.getByRole('button', { name: fr.import.confirm });
  await expect(page.getByText('Box absentes')).toBeVisible();
  await expect(confirm).toBeDisabled();
  await page.getByRole('checkbox', { name: fr.import.createMissing }).check();
  await capture(page, 'import-preview');
  await confirm.click();
  await expect(page.getByText('Import terminé')).toBeVisible();
  await page.getByRole('link', { name: fr.import.seeBudget }).click();
  await expect(box(page, 'Animaux')).toBeVisible();
  await page.goto('/parametres');
  // The same file again: filled lines are flagged as duplicates.
  await page.getByLabel(fr.import.file).setInputFiles(CSV);
  await expect(page.getByText(fr.import.duplicate).first()).toBeVisible();
  await page.goto('/budget');
  await expect(box(page, 'Animaux')).toBeVisible();
  await page.goto('/');
  await capture(page, 'home-filled');

  // A file with errors lists them and cannot be confirmed.
  await page.goto('/parametres');
  await page.getByLabel(fr.import.file).setInputFiles(CSV.replace('budget_valid', 'budget_errors'));
  await expect(confirm).toBeDisabled();
  await capture(page, 'import-errors');

  // No import while simulating.
  await page.getByRole('link', { name: fr.nav.budget }).click();
  await page.getByRole('button', { name: fr.sim.toggle, exact: true }).click();
  await page.getByRole('link', { name: fr.nav.settings }).click();
  await expect(page.getByLabel(fr.import.file)).toBeDisabled();
});

test('members can be renamed and change their own password', async ({ page }) => {
  await signIn(page, ALEX, '/parametres');
  await page.getByLabel(fr.settings.memberName(SAM.name)).fill('Camille');
  await page.getByRole('button', { name: fr.settings.saveMember(SAM.name) }).click();
  await expect(page.getByText(fr.settings.saved, { exact: true })).toBeVisible();

  await page.getByLabel(fr.settings.currentPassword).fill('pas le bon mot de passe');
  await page.getByLabel(fr.settings.newPassword).fill(NEW_PASSWORD);
  await page.getByRole('button', { name: fr.settings.changePassword }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await page.getByLabel(fr.settings.currentPassword).fill(ALEX.password);
  await page.getByRole('button', { name: fr.settings.changePassword }).click();
  await expect(page.getByText(fr.settings.passwordChanged)).toBeVisible();
  // The new CSRF token is in use.
  await page.getByLabel(fr.settings.memberName(ALEX.name)).fill('Alexis');
  await page.getByRole('button', { name: fr.settings.saveMember(ALEX.name) }).click();
  await expect(page.getByText(fr.settings.signedInAs)).toContainText('Alexis');
  await capture(page, 'settings');
  await page.getByRole('button', { name: fr.settings.logout }).click();
  await signIn(page, { name: 'Alexis', password: NEW_PASSWORD });
});

const ALEXIS = { name: 'Alexis', password: NEW_PASSWORD };

/** "1 234,56 €" to cents, to compare figures shown before and after a change. */
async function cents(locator: Locator): Promise<number> {
  const text = (await locator.innerText()).replace(/[^\d,-]/g, '');
  const [euros = '0', decimals = ''] = text.split(',');
  return Number(euros + decimals.padEnd(2, '0'));
}

const menu = (page: Page, name: string) =>
  page.getByRole('navigation', { name: fr.mainNav }).getByRole('link', { name });

test('a new box and its lines move every chart and total at once', async ({ page }) => {
  await signIn(page, ALEXIS, '/budget');
  const donut = page.getByTestId('donut-total');
  const bar = page.getByRole('region', { name: fr.summary.label });
  const spending = bar
    .locator('dt', { hasText: fr.summary.spending })
    .locator('xpath=following-sibling::dd');
  const remainder = page.getByTestId(`remainder-${fr.summary.household}`);
  await expect(donut).toBeVisible();
  const before = {
    donut: await cents(donut),
    spending: await cents(spending),
    remainder: await cents(remainder),
  };
  const expectAdded = async (added: number) => {
    await expect.poll(() => cents(donut)).toBe(before.donut + added);
    await expect.poll(() => cents(spending)).toBe(before.spending + added);
    await expect.poll(() => cents(remainder)).toBe(before.remainder - added);
  };

  await page.getByRole('button', { name: fr.budget.newBox }).click();
  await expect(page.getByRole('dialog').getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type('Atelier');
  await page.keyboard.press('Enter');
  await expect(box(page, 'Atelier').getByLabel(fr.budget.lineName)).toBeFocused();
  for (const [name, value] of [
    ['Machine', '3000'],
    ['Bois', '2000'],
  ] as const) {
    await page.keyboard.type(name);
    await page.keyboard.press('Enter');
    await page.keyboard.type(value);
    await page.keyboard.press('Enter');
  }
  await page.keyboard.press('Escape');
  await expect(box(page, 'Atelier').getByTestId('box-total')).toHaveText(/5\s?000\s€/);
  await expectAdded(500_000);
  const slice = page.getByRole('button', { name: /^Atelier .*5\s?000\s€/ });
  await expect(slice).toBeVisible();

  // Accueil and Détail, without reloading.
  await menu(page, fr.nav.home).click();
  await expect(page.getByTestId('flow')).toContainText(/Atelier : 5\s?000\s€/);
  await menu(page, fr.nav.detail).click();
  const parts = box(page, 'Atelier').getByTestId('member-total');
  await expect(parts).toHaveText([/Part de Alexis\s*2\s?500\s€/, /Part de Camille\s*2\s?500\s€/]);
  // Every box lists both members.
  for (const section of await page.locator('section[id^="detail-box-"]').all())
    await expect(section.getByTestId('member-total')).toHaveCount(2);

  await page.reload();
  await expect(parts.first()).toContainText(/2\s?500\s€/);
  await menu(page, fr.nav.budget).click();
  await expectAdded(500_000);

  // Edit a line.
  const amount = fr.budget.editAmount('Machine');
  await page.getByRole('button', { name: amount }).click();
  await page.getByRole('textbox', { name: amount }).fill('1000');
  await page.keyboard.press('Enter');
  await expect(box(page, 'Atelier').getByTestId('box-total')).toHaveText(/3\s?000\s€/);
  await expectAdded(300_000);

  // Delete a line.
  await box(page, 'Atelier')
    .getByRole('button', { name: fr.budget.remove('Bois') })
    .click();
  await expect(box(page, 'Atelier').getByTestId('box-total')).toHaveText(/1\s?000\s€/);
  await expectAdded(100_000);
  await menu(page, fr.nav.home).click();
  await expect(page.getByTestId('flow')).toContainText(/Atelier : 1\s?000\s€/);

  // Delete the box with what is left in it.
  await menu(page, fr.nav.budget).click();
  await page.getByRole('button', { name: fr.budget.menu('Atelier') }).click();
  await page.getByRole('button', { name: fr.box.remove }).click();
  await page.getByRole('radio', { name: fr.box.deleteLines }).check();
  await page.getByRole('button', { name: fr.box.confirmDelete, exact: true }).click();
  await expect(box(page, 'Atelier')).toHaveCount(0);
  await expectAdded(0);
  await expect(page.getByRole('button', { name: /^Atelier / })).toHaveCount(0);
  await menu(page, fr.nav.home).click();
  await expect(page.getByTestId('flow')).not.toContainText('Atelier');
  await page.reload();
  await expect(page.getByTestId('flow')).toContainText('Animaux');
  await expect(page.getByTestId('flow')).not.toContainText('Atelier');
});

test('investments are added, edited and deleted, the map and charts follow', async ({ page }) => {
  await signIn(page, ALEXIS, '/invest');
  // A new household starts with four lines at zero: nothing to draw yet.
  const rows = page.getByTestId('investment');
  await expect(page.getByText(fr.wealth.empty)).toBeVisible();
  await page.getByTestId('class-pea').click();
  await expect(rows).toHaveCount(1);
  await capture(page, 'invest-defaults');
  const nav = page.getByRole('navigation', { name: fr.mainNav });
  const block = page.getByTestId('home-invest');
  await nav.getByRole('link', { name: fr.nav.home }).click();
  await expect(block).toContainText(fr.home.investmentsEmpty);
  await block.getByRole('link', { name: fr.home.investmentsStart }).click();
  await expect(page).toHaveURL(/\/invest$/);
  const sheet = page.getByRole('dialog');
  const add = async (name: string, value: string, monthly: string, type: string, owner: string) => {
    await page.getByRole('button', { name: fr.invest.add }).click();
    await sheet.getByRole('button', { name: type, exact: true }).click();
    await expect(sheet.getByLabel(fr.invest.name)).toBeFocused();
    await sheet.getByLabel(fr.invest.name).fill(name);
    await sheet.getByLabel(type === 'PEA' ? fr.invest.value : words.balance).fill(value);
    await sheet.getByLabel(fr.invest.monthly).fill(monthly);
    await sheet.getByRole('radio', { name: owner }).check();
    await sheet.getByRole('button', { name: fr.invest.add }).click();
    await expect(sheet).toBeHidden();
  };
  await add('PEA test', '1000', '100', fr.invest.types.pea, ALEXIS.name);
  await add('Livret test', '500', '', 'Autre livret', fr.budget.common);

  const total = page.getByTestId('invest-total');
  const now = page.getByTestId('evolution-bar').last();
  const expectTotal = async (value: number) => {
    await expect.poll(() => cents(total)).toBe(value);
    await expect.poll(() => cents(page.getByTestId('donut-owner-total'))).toBe(value);
    await expect(now).toHaveAttribute('data-cents', String(value));
  };
  await expectTotal(150_000);
  await expect(page.getByTestId('invest-monthly')).toContainText(/100\s€/);
  // The common one counts half for each.
  await expect(page.getByTestId('invest-member')).toContainText([/1\s?250\s€/, /250\s€/]);

  // The class of the last addition is shown.
  await page.getByTestId('class-pea').click();

  // Escape cancels, Enter saves.
  const value = fr.invest.editValue('PEA test');
  await page.getByRole('button', { name: value }).click();
  await page.getByRole('textbox', { name: value }).fill('9999');
  await page.keyboard.press('Escape');
  await expectTotal(150_000);
  await page.getByRole('button', { name: value }).click();
  await page.getByRole('textbox', { name: value }).fill('2000');
  await page.keyboard.press('Enter');
  await expectTotal(250_000);

  // A save that cannot reach the server keeps the value and is retried.
  await page.route('**/api/investments/*', (route) => route.abort());
  await page.getByRole('button', { name: value }).click();
  await page.getByRole('textbox', { name: value }).fill('2100');
  await page.keyboard.press('Enter');
  await expect(page.getByText(fr.save.failed)).toBeVisible();
  await expect(page.getByRole('button', { name: value })).toHaveText(/2\s?100\s€/);
  await page.unroute('**/api/investments/*');
  await page.getByRole('button', { name: fr.save.retry }).click();
  await expectTotal(260_000);

  // Tiles, list and detail share one selection, by keyboard too.
  const tile = page.getByTestId('tile-cash');
  await tile.focus();
  await page.keyboard.press('Enter');
  await expect(tile).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('class-cash')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('class-detail').getByRole('heading')).toHaveText(
    fr.wealth.classes.cash,
  );
  await page.getByTestId('class-pea').click();
  await expect(page.getByTestId('tile-pea')).toHaveAttribute('aria-pressed', 'true');
  await expect(tile).toHaveAttribute('aria-pressed', 'false');

  // An older value draws the past months.
  await page.getByRole('button', { name: fr.invest.details('PEA test') }).click();
  const past = new Date();
  past.setMonth(past.getMonth() - 2, 1);
  await sheet.getByLabel(fr.invest.date).fill(past.toISOString().slice(0, 10));
  await sheet.getByLabel(fr.invest.amount, { exact: true }).fill('700');
  await sheet.getByRole('button', { name: fr.invest.addValue }).click();
  await expect(sheet.getByTestId('snapshot')).toHaveCount(2);
  await sheet.getByRole('button', { name: fr.close }).click();
  await expect(page.getByTestId('evolution-bar')).toHaveCount(3);
  await expect(page.getByTestId('evolution-bar').first()).toHaveAttribute('data-cents', '70000');
  await expectTotal(260_000);
  // 2 100 now against 700 before this month; the livret is new.
  await expect(page.getByTestId('wealth-change')).toContainText(/\+1\s?400\s€/);

  await page.reload();
  await expectTotal(260_000);
  await expect(page.getByTestId('class-pea')).toHaveAttribute('aria-pressed', 'true');
  await capture(page, 'invest-filled');

  await nav.getByRole('link', { name: fr.nav.home }).click();
  await expect.poll(() => cents(page.getByTestId('home-invest-total'))).toBe(260_000);
  await expect(page.getByTestId('home-invest-monthly')).toContainText(/100\s€/);
  await expect(block.getByTestId('evolution-bar')).toHaveCount(3);
  await page.getByRole('button', { name: fr.amounts.hide }).click();
  await expect(block).not.toContainText(/\d\s€/);
  await page.getByRole('button', { name: fr.amounts.hide }).click();
  await block.getByRole('link', { name: fr.home.investmentsLink }).click();

  // Masked: no figure anywhere, map and history included.
  const eye = page.getByRole('button', { name: fr.amounts.hide });
  await eye.click();
  await expect(page.locator('main')).not.toContainText(/\d\s€/);
  await expect(page.getByTestId('tile-pea')).toHaveAttribute('aria-label', /••••/);
  await page.getByRole('button', { name: fr.invest.details('PEA test') }).click();
  await expect(sheet).not.toContainText(/\d\s€/);
  await sheet.getByRole('button', { name: fr.close }).click();
  await eye.click();

  // Allocations draw the zone and asset class donuts; over 100 % is refused.
  await page.getByRole('button', { name: fr.invest.details('PEA test') }).click();
  const share = async (bucket: string, percent: string) => {
    const label = fr.invest.shareOf(bucket);
    await sheet.getByRole('button', { name: label }).first().click();
    await sheet.getByRole('textbox', { name: label }).fill(percent);
    await page.keyboard.press('Enter');
  };
  await share(fr.invest.zones.usa, '60');
  await share(fr.invest.classes.equity, '80');
  await share(fr.invest.zones.france, '50');
  await expect(sheet.getByRole('alert')).toContainText('100');
  await page.keyboard.press('Escape');
  await sheet.getByRole('button', { name: fr.close }).click();
  const zones = page.getByTestId('invest-by-zone');
  await expect(zones.getByRole('button', { name: /États-Unis/ })).toContainText(/1\s?260\s€/);
  await expect(zones.getByRole('button', { name: /Non renseigné/ })).toBeVisible();
  await expect(
    page.getByTestId('invest-by-class').getByRole('button', { name: /Actions/ }),
  ).toContainText(/1\s?680\s€/);
  await capture(page, 'invest-allocated');

  // A passbook is topped up and drawn on; the server computes the balance.
  await page.getByTestId('class-cash').click();
  const topUp = async (amount: string, direction: string) => {
    await page.getByRole('button', { name: fr.wealth.topUpOf('Livret test') }).click();
    await sheet.getByRole('radio', { name: direction }).check();
    await sheet.getByLabel(words.amount).fill(amount);
    await sheet.getByRole('button', { name: words.submit }).click();
  };
  await topUp('200', words.deposit);
  await expect(sheet).toBeHidden();
  await expectTotal(280_000);
  await topUp('9999', words.withdraw);
  await expect(sheet.getByRole('alert')).toBeVisible();
  await sheet.getByRole('button', { name: fr.close }).click();
  await topUp('200', words.withdraw);
  await expect(sheet).toBeHidden();
  await expectTotal(260_000);

  // A youth passbook is never common.
  await page.getByRole('button', { name: fr.invest.add }).click();
  await sheet.getByRole('button', { name: fr.invest.types.livret_jeune }).click();
  await expect(sheet.getByRole('radio', { name: fr.budget.common })).toHaveCount(0);
  await expect(sheet.getByRole('radio', { name: ALEXIS.name })).toBeChecked();
  await sheet.getByRole('button', { name: fr.close }).click();
  await page.getByTestId('class-pea').click();

  // Delete, undo, delete again.
  const remove = page.getByRole('button', { name: fr.invest.remove('PEA test') });
  await remove.click();
  await expectTotal(50_000);
  await page.getByRole('button', { name: fr.save.undo }).click();
  await expectTotal(260_000);
  await remove.click();
  await expectTotal(50_000);
  await page.reload();
  await expectTotal(50_000);
  await expect(rows).toHaveCount(1);
});

// Fictitious positions, in the broker's columns.
const HEADER =
  'name;isin;quantity;buyingPrice;lastPrice;intradayVariation;amount;amountVariation;variation';
const positions = (rows: string[]) => ({
  name: 'positions.csv',
  mimeType: 'text/csv',
  buffer: Buffer.from(`\uFEFF${[HEADER, ...rows].join('\n')}\n`, 'utf8'),
});
const WORLD = 'ETF Monde fictif;FR0000000010;100;220,00;274,00;0;27 400,00;0;0';
const EUROPE = 'ETF Europe fictif;FR0000000028;100;120,00;113,00;0;11 300,00;0;0';

test('property, loan, holding lines and the broker import', async ({ page }) => {
  await signIn(page, ALEXIS, '/invest');
  const sheet = page.getByRole('dialog');
  const total = page.getByTestId('invest-total');
  const detail = page.getByTestId('class-detail');
  const save = async (button: string) => {
    await sheet.getByRole('button', { name: button, exact: true }).click();
    await expect(sheet).toBeHidden();
  };

  // Nothing owned yet: the class is left out of the list, the block offers to add one.
  await expect(page.getByTestId('class-real_estate')).toHaveCount(0);
  const estate = page.getByTestId('real-estate');
  await expect(estate).toContainText(fr.wealth.noProperty);
  const pick = async (choice: string) => {
    await page.getByRole('button', { name: fr.invest.add }).click();
    await sheet.getByRole('button', { name: choice, exact: true }).click();
  };
  await pick('Appartement');
  await sheet.getByLabel(fr.invest.name).fill('Appartement fictif');
  await sheet.getByLabel(fr.invest.value).fill('265000');
  await sheet.getByLabel(fr.wealth.purchasePrice).fill('240000');
  await sheet.getByRole('button', { name: fr.invest.add, exact: true }).click();
  // The property sheet follows.
  await expect(sheet.getByLabel(fiche.name)).toHaveValue('Appartement fictif');
  await sheet.getByRole('button', { name: fr.close }).click();
  await page.getByTestId('class-real_estate').click();
  await expect(detail).toContainText(/240\s?000\s€/);
  await expect(page.getByTestId('estate-equity')).toContainText(/265\s?000\s€/);

  await page.getByRole('button', { name: fr.wealth.addLoan }).click();
  await sheet.getByLabel(fr.wealth.loanName).fill('Prêt fictif');
  await sheet.getByLabel(fr.wealth.remaining).fill('300000');
  await save(fr.wealth.addLoan);
  // 265 000 + 500 - 300 000: negative, and said so.
  await expect(total).toContainText(/−34\s?500\s€/);
  await expect(page.getByText(fr.wealth.debtAboveAssets)).toBeVisible();
  await expect(page.getByTestId('tile-loan')).toHaveCount(0);
  await page.getByTestId('loan-bar').click();
  await expect(page.getByTestId('class-loan')).toHaveAttribute('aria-pressed', 'true');
  await detail.getByRole('button', { name: fr.wealth.editLoan('Prêt fictif') }).click();
  await sheet.getByLabel(fr.wealth.remaining).fill('212000');
  await save(fr.wealth.saveChanges);
  await expect(total).toContainText(/53\s?500\s€/);
  await expect(page.getByTestId('estate-debt')).toContainText(/212\s?000\s€/);
  await expect(page.getByTestId('estate-equity')).toContainText(/53\s?000\s€/);

  // A line typed by hand replaces the value of the envelope, after a confirmation.
  await pick('PEA');
  await sheet.getByLabel(fr.invest.name).fill('PEA fictif');
  await sheet.getByLabel(fr.invest.value).fill('10');
  await save(fr.invest.add);
  await detail.getByRole('button', { name: fr.wealth.addLineTo('PEA fictif') }).click();
  await sheet.getByRole('radio', { name: fr.wealth.kinds.cash }).check();
  await sheet.getByLabel(fr.wealth.lineName).fill('Liquidités PEA');
  await sheet.getByLabel(fr.wealth.cashAmount).fill('3900');
  await sheet.getByRole('button', { name: fr.wealth.addLine }).click();
  await expect(sheet.getByRole('alert')).toContainText(fr.wealth.firstLine);
  await save(fr.wealth.confirmFirstLine);
  await expect(total).toContainText(/57\s?400\s€/);

  // Import: preview, then confirmation.
  const importCsv = async (rows: string[]) => {
    await detail.getByRole('button', { name: fr.wealth.importCsvTo('PEA fictif') }).click();
    await sheet.getByLabel(fr.import.file).setInputFiles(positions(rows));
    await expect(sheet.getByTestId('broker-counts')).toBeVisible();
  };
  const confirm = sheet.getByRole('button', { name: fr.import.confirm });
  await importCsv([WORLD, EUROPE]);
  await expect(sheet.getByTestId('broker-counts')).toHaveText(fr.broker.counts(2, 0, 0));
  await page.setViewportSize({ width: 375, height: 812 });
  await page.screenshot({ path: 'e2e/screenshots/real-broker-sheet-375.png' });
  await page.setViewportSize({ width: 1280, height: 720 });
  await confirm.click();
  await expect(sheet.getByText(fr.broker.done(2, 0, 0))).toBeVisible();
  await sheet.getByRole('button', { name: fr.close }).click();
  await expect(total).toContainText(/96\s?100\s€/);
  const lines = detail.getByTestId('holding-line');
  await expect(lines).toHaveText([/ETF Monde/, /ETF Europe/, /Liquidités PEA/]);
  // Units, buy price and gain only show on demand.
  await expect(lines.first()).not.toContainText('PRU');
  for (const name of [/ETF Monde/, /ETF Europe/]) await lines.getByRole('button', { name }).click();
  await expect(lines.first()).toContainText(/100\s×\s+PRU\s+220,00\s€\s·\s+Cours\s+274,00\s€/);
  await expect(lines.first()).toContainText(/\+5\s?400\s€\s*\(\+24,6\s%\)/);
  await expect(lines.nth(1)).toContainText(/−700\s€/);

  // Absent lines are never checked by default; a deletion can be undone.
  await importCsv([WORLD]);
  const absent = sheet.getByRole('checkbox', { name: fr.broker.absentLine('ETF Europe fictif') });
  await expect(absent).not.toBeChecked();
  await absent.check();
  await confirm.click();
  await expect(sheet.getByText(fr.broker.done(0, 0, 1))).toBeVisible();
  await expect(lines).toHaveCount(2);
  await sheet.getByRole('button', { name: fr.broker.undo }).click();
  await expect(sheet.getByText(fr.broker.undone)).toBeVisible();
  await sheet.getByRole('button', { name: fr.close }).click();
  await expect(lines).toHaveCount(3);

  // Edit a line, delete it, undo.
  const europe = lines.getByRole('button', { name: /^ETF Europe/ });
  if ((await europe.getAttribute('aria-expanded')) === 'false') await europe.click();
  await detail.getByRole('button', { name: fr.wealth.editLine('ETF Europe fictif') }).click();
  await sheet.getByLabel(fr.wealth.lastPrice).fill('120,5');
  await save(fr.wealth.saveChanges);
  await expect(lines.nth(1)).toContainText(/12\s?050\s€/);
  await detail.getByRole('button', { name: fr.wealth.editLine('ETF Europe fictif') }).click();
  await sheet.getByRole('button', { name: fr.wealth.removeLine }).click();
  await expect(lines).toHaveCount(2);
  await page.getByRole('button', { name: fr.save.undo }).click();
  await expect(lines).toHaveCount(3);
  await capture(page, 'wealth');
});

const PASSPHRASE = 'un phare fictif sur la dune grise';

test('a restored backup brings back exactly the exported data', async ({ page }, testInfo) => {
  await signIn(page, ALEXIS, '/parametres');
  // Read from the page: its session cookie is Secure, which page.request drops over http.
  const data = () =>
    page.evaluate(() =>
      Promise.all(
        ['/api/budget', '/api/investments', '/api/members'].map(async (path) => {
          const response = await fetch(path);
          if (!response.ok) throw new Error(`${path} ${response.status}`);
          return (await response.json()) as unknown;
        }),
      ),
    );
  const backup = page.getByRole('region', { name: fr.backup.title });
  // The login screen has a level 1 heading too: wait for the page itself.
  await expect(backup).toBeVisible();
  const exported = await data();
  const passphrase = backup.getByLabel(fr.backup.passphrase);
  const repeat = backup.getByLabel(fr.backup.repeat);
  const exportButton = backup.getByRole('button', { name: fr.backup.export });
  await passphrase.fill('trop courte');
  await repeat.fill('trop courte');
  await exportButton.click();
  await expect(backup.getByRole('alert')).toHaveText(fr.backup.tooShort);
  await passphrase.fill(PASSPHRASE);
  await repeat.fill(`${PASSPHRASE}!`);
  await exportButton.click();
  await expect(backup.getByRole('alert')).toHaveText(fr.backup.mismatch);
  await repeat.fill(PASSPHRASE);
  await exportButton.click();
  await expect(backup.getByRole('alert')).toHaveText(fr.backup.noPassword);
  // A wrong account password: refused by the server, the session stays open.
  const own = backup.getByLabel(fr.backup.exportPassword);
  await own.fill('pas le bon mot de passe');
  await exportButton.click();
  await expect(backup.getByRole('alert')).toHaveText('Mot de passe incorrect');
  await expect(own).toHaveValue('');
  await passphrase.fill(PASSPHRASE);
  await repeat.fill(PASSPHRASE);
  await own.fill(ALEXIS.password);
  const downloading = page.waitForEvent('download');
  await exportButton.click();
  const download = await downloading;
  expect(download.suggestedFilename()).toMatch(/\.foyerbak$/);
  const file = testInfo.outputPath(download.suggestedFilename());
  await download.saveAs(file);
  await expect(backup.getByText(fr.backup.exported)).toBeVisible();
  await expect(passphrase).toHaveValue('');
  await expect(repeat).toHaveValue('');

  // Change the data: a member's name and a new box.
  await page.getByLabel(fr.settings.memberName('Camille')).fill('Dominique');
  await page.getByRole('button', { name: fr.settings.saveMember('Camille') }).click();
  await expect(page.getByText(fr.settings.saved, { exact: true })).toBeVisible();
  await menu(page, fr.nav.budget).click();
  await page.getByRole('button', { name: fr.budget.newBox }).click();
  await expect(page.getByRole('dialog').getByLabel(fr.box.name)).toBeFocused();
  await page.keyboard.type('Après sauvegarde');
  await page.keyboard.press('Enter');
  await expect(box(page, 'Après sauvegarde')).toBeVisible();
  expect(await data()).not.toEqual(exported);
  await menu(page, fr.nav.settings).click();

  const secret = backup.getByLabel(fr.backup.restorePassphrase);
  const password = backup.getByLabel(fr.backup.password);
  const ask = backup.getByRole('button', { name: fr.backup.restore });
  const confirm = backup.getByRole('button', { name: fr.backup.confirm });
  await backup.getByLabel(fr.backup.file).setInputFiles({
    name: 'trop-gros.foyerbak',
    mimeType: 'application/octet-stream',
    buffer: Buffer.alloc(23 * 1024 * 1024 + 1),
  });
  await secret.fill(PASSPHRASE);
  await password.fill(ALEXIS.password);
  await ask.click();
  await expect(backup.getByRole('alert')).toHaveText(fr.backup.tooBig);
  await expect(confirm).toHaveCount(0);
  await backup.getByLabel(fr.backup.file).setInputFiles(file);
  await secret.fill('une phrase qui ne correspond pas');
  await password.fill(ALEXIS.password);
  await ask.click();
  await confirm.click();
  await expect(backup.getByRole('alert')).toBeVisible();
  await expect(secret).toHaveValue('');
  await expect(password).toHaveValue('');
  await expect(ask).toBeFocused();

  await secret.fill(PASSPHRASE);
  await password.fill(ALEXIS.password);
  await ask.click();
  await expect(backup).toContainText(fr.backup.confirmBody(download.suggestedFilename()));
  await capture(page, 'restore-confirm');
  await confirm.click();
  await expect(page.getByText(fr.login.restored)).toBeVisible();

  await page.getByLabel(fr.login.name).fill(ALEXIS.name);
  await page.getByLabel(fr.login.password).fill(ALEXIS.password);
  await page.getByRole('button', { name: fr.login.submit }).click();
  await expect(page.getByLabel(fr.settings.memberName('Camille'))).toBeVisible();
  expect(await data()).toEqual(exported);
  await menu(page, fr.nav.budget).click();
  await expect(box(page, 'Animaux')).toBeVisible();
  await expect(box(page, 'Après sauvegarde')).toHaveCount(0);
});

test('settings show the automatic backup state and warn when it lags', async ({ page }) => {
  await signIn(page, ALEXIS, '/parametres');
  const backup = page.getByRole('region', { name: fr.backup.title });
  // The throwaway server has no passphrase.
  await expect(backup.getByText(fr.autoBackup.reasons.no_passphrase)).toBeVisible();
  await expect(backup.getByText(fr.autoBackup.warning)).toBeHidden();

  await page.route('**/api/backup/status', (route) =>
    route.fulfill({
      json: {
        enabled: true,
        reason: null,
        last_success_at: '2020-01-01T08:00:00Z',
        last_error: 'erreur fictive',
        retention_days: 30,
      },
    }),
  );
  await page.reload();
  await expect(backup.getByText(fr.autoBackup.warning)).toBeVisible();
  await expect(backup.getByText(fr.autoBackup.stale)).toBeVisible();
  await expect(backup.getByText(fr.autoBackup.lastError('erreur fictive'))).toBeVisible();
  await expect(backup.getByText(fr.autoBackup.folder(30))).toBeVisible();
  await capture(page, 'backup-auto');
});
