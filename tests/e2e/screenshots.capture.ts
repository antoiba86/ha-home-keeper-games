/**
 * The screenshots of the Games tab and the card, for docs/images/ and the PR.
 *
 *   KEEP_UP=1 NO_TESTS=1 bash ci/e2e-up.sh
 *   cd tests/e2e && SHOT_DIR=../../docs/images npx playwright test --config=screenshots.config.ts
 *
 * Desktop shots are 1280 px wide and phone shots 390 px wide (`viewports.ts`). The
 * phone shots come last, in 1 `setViewportSize(PHONE)` block, and have `-mobile` in
 * the name. The capture puts the seed back: it deletes the games that the scan adds.
 * A spec under tests/ asserts on each surface here.
 */
import { expect, test, type Locator, type Page } from '@playwright/test';
import { resolve } from 'node:path';
import { library } from './ha-ws';
import { adminState, gameByTitle, gamesWithCode, fakeCamera, fakeIgdbCovers, libraryTab, noServiceWorker, openCard, openTab, pickPlatform, previewUpdate } from './tests/helpers';
import { PHONE } from './viewports';

const SHOT_DIR = resolve(__dirname, process.env.SHOT_DIR || '../../docs/images');
const DESKTOP_SHOT = { width: 1280, height: 900 };
/** The 1st barcode is a seeded game. No game has the 2nd, so the scan asks for its title. */
const SCAN_CODES = ['9780441478125', '9781250313188'];
const NEW_CODES = [SCAN_CODES[1]];
const MISS_TITLE = 'Moss';

async function shot(page: Page, name: string): Promise<void> {
  // Let the covers and the fonts settle, and move the pointer out of the way.
  await page.mouse.move(0, 0);
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(SHOT_DIR, `${name}.png`) });
}

/** A screenshot of 1 part of the page, scrolled into view. */
async function shotOf(page: Page, el: Locator, name: string): Promise<void> {
  await el.scrollIntoViewIfNeeded();
  await page.mouse.move(0, 0);
  await page.waitForTimeout(600);
  await el.screenshot({ path: resolve(SHOT_DIR, `${name}.png`) });
}

/** A screenshot from the top of the page to a little below *el*. */
async function shotTo(page: Page, el: Locator, name: string): Promise<void> {
  await page.mouse.move(0, 0);
  await page.waitForTimeout(600);
  const box = await el.boundingBox();
  const view = page.viewportSize();
  if (!box || !view) throw new Error(`no box for ${name}`);
  const height = Math.min(view.height, Math.ceil(box.y + box.height + 16));
  await page.screenshot({ path: resolve(SHOT_DIR, `${name}.png`), clip: { x: 0, y: 0, width: view.width, height } });
}

async function coversLoaded(page: Page): Promise<void> {
  const tab = libraryTab(page);
  await expect
    .poll(() =>
      tab.evaluate((el) =>
        [...(el.shadowRoot?.querySelectorAll<HTMLImageElement>('.hkl-cover img') ?? [])]
          // A lazy image below the fold does not load; only the ones on screen count.
          .filter((img) => {
            const box = img.getBoundingClientRect();
            return box.bottom > 0 && box.top < window.innerHeight;
          })
          .every((img) => img.complete && img.naturalWidth > 0),
      ),
    )
    .toBe(true);
}

/** Open the Edit copy dialog of the first copy on the game detail that shows. */
async function openCopyDialog(page: Page): Promise<void> {
  const tab = libraryTab(page);
  await tab.locator('[data-k^="ec-"]').first().click();
  // A retro console, to show that the menu has more than the consoles of today.
  await pickPlatform(tab, 'd-platform', 'game_boy_advance');
}

/** Open the platform menu of the copy dialog, from its first item. */
async function openPlatformMenu(page: Page): Promise<void> {
  const tab = libraryTab(page);
  await tab.locator('[data-k="d-platform-btn"]').click();
  await page.keyboard.press('Home');
  await expect(tab.locator('.hkl-pick-head').first()).toBeInViewport();
}

async function deleteScanned(): Promise<void> {
  const state = await adminState();
  for (const game of gamesWithCode(state, NEW_CODES)) {
    await library('delete_game', { game_id: game.id });
  }
}

/**
 * Scan the 2 barcodes into Shelf 3. No game has the 2nd one, so the title sheet opens: shoot it as *missShot*, and with its details open as
 * *detailsShot*. Then give the title, so the scan goes on.
 */
async function scanSession(page: Page, missShot: string, detailsShot?: string, setupShot?: string): Promise<void> {
  const state = await adminState();
  const office = state.rooms.find((r: { name: string }) => r.name === 'Office');
  const tall = state.units.find((c: { room_id: string }) => c.room_id === office.id);
  const shelf = state.shelves.find((s: { unit_id: string; name: string }) => s.unit_id === tall.id && s.name === 'Shelf 3');
  const tab = await openTab(page, `/scan;shelf=${shelf.id}`);
  await tab.locator('[data-k="m-manual"]').check();
  await expect(tab.locator('[data-k="m-manual"]')).toBeChecked();
  // Each copy that the scan adds gets the platform and the format of the setup.
  await pickPlatform(tab, 'sc-platform', 'switch');
  if (setupShot) await shot(page, setupShot);
  await tab.locator('[data-k="scan-start"]').click();
  for (const code of SCAN_CODES) {
    await tab.locator('[data-k="barcode-input"]').fill(code);
    await tab.locator('[data-k="barcode-add"]').click();
    await expect(tab.locator('.hkl-result').filter({ hasText: 'Checking the barcode' })).toHaveCount(0, { timeout: 30_000 });
  }
  const sheet = tab.locator('.hkl-dialog.sheet');
  await expect(sheet).toBeVisible();
  await expect(sheet.locator('[data-k="d-submit"]')).toBeDisabled();
  await shot(page, missShot);
  await sheet.locator('[name="title"]').fill(MISS_TITLE);
  if (detailsShot) {
    await sheet.locator('[data-k="d-more-toggle"]').click();
    await sheet.locator('[name="franchise"]').fill('Moss');
    await sheet.locator('[name="release_date"]').fill('2018');
    await shot(page, detailsShot);
  }
  await sheet.locator('[data-k="d-submit"]').click();
  await expect(sheet).toHaveCount(0);
  await expect(tab.locator('.hkl-result')).toHaveCount(2);
  await expect(tab.locator('.hkl-result').filter({ hasText: MISS_TITLE })).toBeVisible();
}

/**
 * Add the game "Hade" that needs details, open its Change IGDB game dialog and
 * wait for the covers of the fake IGDB. Return the id, to delete the game after.
 */
async function openIgdbDialog(page: Page): Promise<string> {
  const reply = await library<{ game: { id: string } }>('add_game', { title: 'Hade', needs_details: true });
  const tab = await openTab(page, `/games/${reply.game.id}`);
  await tab.locator('[data-k="needs-igdb"]').click();
  await expect(tab.locator('[data-k="d-igdb-row-1001"] img')).toHaveJSProperty('naturalWidth', 264);
  await expect(tab.locator('[data-k="d-igdb-row-1002"] img')).toHaveJSProperty('naturalWidth', 264);
  // The click scrolls the banner into view. Show the top of the game behind the dialog.
  await tab.evaluate((el) => el.scrollIntoView({ block: 'start' }));
  return reply.game.id;
}

/** Open the Lend dialog of a game with a copy to lend, type a note, and submit with no borrower. */
async function openLendError(page: Page): Promise<void> {
  const state = await adminState();
  const lent = new Set(state.loans.filter((l: any) => !l.returned).map((l: any) => l.copy_id));
  const copy = state.copies.find((c: any) => !lent.has(c.id) && c.format !== 'digital');
  if (!copy) throw new Error('no copy to lend in the seed');
  const tab = await openTab(page, `/games/${copy.game_id}`);
  await coversLoaded(page);
  await tab.locator('[data-k="lend"]').click();
  const dialog = tab.locator('.hkl-dialog');
  await dialog.locator('[name="note"]').fill('Back by the trip');
  await dialog.locator('[data-k="d-submit"]').click();
  await expect(dialog.locator('.hkl-error')).toBeVisible();
}

test.describe.configure({ mode: 'serial' });

/** The Add game dialog for a digital game, with no shelf field. */
async function openAddDigital(page: Page): Promise<void> {
  const tab = await openTab(page, '/games');
  await coversLoaded(page);
  await tab.locator('[data-k="add-game"]').click();
  const dialog = tab.locator('.hkl-dialog');
  await dialog.locator('[name="query"]').fill('Celeste');
  await dialog.locator('[name="format"]').selectOption('digital');
  await expect(dialog.locator('[name="shelf_id"]')).toBeHidden();
}

/** A search with matches that have no copy, and the link that shows them. */
async function openNotOwned(page: Page): Promise<void> {
  const tab = await openTab(page, '/games;q=professor%20layton');
  await expect(tab.locator('[data-k="show-not-owned"]')).toBeVisible();
  await coversLoaded(page);
}

test('capture the Library screenshots', async ({ page, browser }) => {
  test.setTimeout(300_000);
  await noServiceWorker(page.context());
  await fakeIgdbCovers(page.context());
  await deleteScanned();
  await page.setViewportSize(DESKTOP_SHOT);

  // Games grid.
  await openTab(page, '/games');
  await coversLoaded(page);
  await shot(page, 'games-desktop');
  await openAddDigital(page);
  await shot(page, 'add-game-desktop');
  await openNotOwned(page);
  await shot(page, 'search-not-owned-desktop');

  // The Change IGDB game dialog of a game that needs details, before a shot scrolls the page.
  let igdbGame = await openIgdbDialog(page);
  await shot(page, 'igdb-dialog-desktop');
  await library('delete_game', { game_id: igdbGame });

  // Game detail: a custom cover, a loan with its task, shared notes in Markdown. The
  // window is tall enough to show the notes.
  await page.setViewportSize({ width: 1280, height: 1400 });
  const left = await gameByTitle('The Legend of Zelda: Tears of the Kingdom');
  let tab = await openTab(page, `/games/${left.id}`);
  await expect(tab.locator('ha-markdown strong')).toHaveText('Oct 2026');
  await coversLoaded(page);
  await shot(page, 'game-detail-desktop');

  // The progress of Alex: a chip for each platform over the status form.
  await expect(tab.locator('.hkl-plats .hkl-plat')).toHaveCount(2);
  await shotOf(page, tab.locator('section.hkl-card:has(.hkl-plats)'), 'progress-desktop');

  // The copy dialog: the platform, the format, the store, the region, the edition and the barcode.
  await openCopyDialog(page);
  await shot(page, 'copy-dialog-desktop');
  await openPlatformMenu(page);
  await shot(page, 'platform-menu-desktop');

  // The Lend dialog after an error: the error line shows and the typed text stays.
  await page.setViewportSize(DESKTOP_SHOT);
  await openLendError(page);
  await shot(page, 'dialog-error-desktop');

  // The PSN trophies of Alex on Elden Ring: the trophy line and the "From PSN" marks.
  const elden = await gameByTitle('Elden Ring');
  tab = await openTab(page, `/games/${elden.id}`);
  await expect(tab.locator('.hkl-trophies')).toBeVisible();
  await shotOf(page, tab.locator('section.hkl-card:has(.hkl-plats)'), 'trophies-desktop');

  // Rooms and shelves.
  await openTab(page, '/shelves');
  await shot(page, 'shelves-desktop');

  // Loans.
  tab = await openTab(page, '/loans');
  await expect(tab.locator('a.hkl-task').first()).toBeVisible({ timeout: 30_000 });
  await coversLoaded(page);
  await shot(page, 'loans-desktop');

  // Wishlist.
  tab = await openTab(page, '/wishlist');
  await expect(tab.locator('.hkl-todo').first()).toContainText('Alex games');
  await coversLoaded(page);
  await shot(page, 'wishlist-desktop');

  // Play log of Alex, with the sessions of 1 game open.
  const outer = await gameByTitle('Outer Wilds');
  tab = await openTab(page, '/playlog');
  await tab.locator(`[data-k="pl-${outer.id}|pc"]`).click();
  await expect(tab.locator('.hkl-session')).toHaveCount(3);
  await coversLoaded(page);
  await shot(page, 'playlog-desktop');

  // Import, after the dry run of the sample CSV file.
  tab = await openTab(page, '/import');
  await tab.locator('[data-k="im-file"]').setInputFiles(resolve(__dirname, 'seed/games_sample.csv'));
  await expect(tab.locator('.hkl-dialog .hkl-chips')).toContainText('New games', { timeout: 30_000 });
  await tab.locator('.hkl-details summary').click();
  await shot(page, 'import-desktop');

  // An update from an edited file: each change and an error, before anything is saved.
  await page.setViewportSize({ width: 1280, height: 1050 });
  await previewUpdate(page);
  await shot(page, 'import-update-desktop');
  await page.setViewportSize(DESKTOP_SHOT);

  // Settings.
  tab = await openTab(page, '/settings');
  await expect(tab.locator('[data-k="currency"]')).toHaveValue('EUR');
  await shot(page, 'settings-desktop');

  // A scan of a new barcode: the title sheet as a dialog.
  await scanSession(page, 'scan-miss-desktop', undefined, 'scan-setup-desktop');
  await deleteScanned();

  // The card on a dashboard, as Alex. The window is tall enough for the whole card.
  await page.setViewportSize({ width: 1280, height: 1500 });
  const card = await openCard(page);
  await expect(card.locator('.ring')).toBeVisible();
  await shotTo(page, card, 'card-desktop');

  // ── Phone ────────────────────────────────────────────────────────────────
  await page.setViewportSize(PHONE);
  await openTab(page, '/games');
  await coversLoaded(page);
  await shot(page, 'games-mobile');
  await openAddDigital(page);
  await shot(page, 'add-game-mobile');
  await openNotOwned(page);
  await shot(page, 'search-not-owned-mobile');

  await openTab(page, `/games/${left.id}`);
  await coversLoaded(page);
  await shot(page, 'game-detail-mobile');
  await shotOf(page, libraryTab(page).locator('section.hkl-card:has(.hkl-plats)'), 'progress-mobile');

  await openCopyDialog(page);
  await shot(page, 'copy-dialog-mobile');
  await openPlatformMenu(page);
  await shot(page, 'platform-menu-mobile');

  await openLendError(page);
  await shot(page, 'dialog-error-mobile');

  igdbGame = await openIgdbDialog(page);
  await shot(page, 'igdb-dialog-mobile');
  await library('delete_game', { game_id: igdbGame });

  await openTab(page, `/games/${elden.id}`);
  await expect(libraryTab(page).locator('.hkl-trophies')).toBeVisible();
  await shotOf(page, libraryTab(page).locator('section.hkl-card:has(.hkl-plats)'), 'trophies-mobile');

  // The Playing rows of the card of Alex, with the trophy percent of Hi-Fi Rush.
  const alexCard = await openCard(page);
  await expect(alexCard.locator('.hkl-trophy')).toHaveText('38%');
  await shotOf(page, alexCard.locator('.sec').filter({ hasText: 'Playing' }).first(), 'card-trophies-mobile');

  await openTab(page, '/shelves');
  await shot(page, 'shelves-mobile');

  tab = await openTab(page, '/loans');
  await expect(tab.locator('a.hkl-task').first()).toBeVisible({ timeout: 30_000 });
  await shot(page, 'loans-mobile');

  tab = await openTab(page, '/playlog');
  await tab.locator(`[data-k="pl-${outer.id}|pc"]`).click();
  await expect(tab.locator('.hkl-session')).toHaveCount(3);
  await shot(page, 'playlog-mobile');

  const update = await previewUpdate(page);
  await update.locator('[data-k="import-check"]').evaluate((el) => el.scrollIntoView({ block: 'start' }));
  await expect(update.locator('[data-k="import-run"]')).toBeVisible();
  await shot(page, 'import-update-mobile');

  await scanSession(page, 'scan-miss-mobile', 'scan-miss-details-mobile', 'scan-setup-mobile');
  await shot(page, 'scan-mobile');
  // Skip the duplicate, so the seed keeps its copies.
  await libraryTab(page).locator('.hkl-result.dup').getByRole('button', { name: 'Skip' }).click();
  await expect(libraryTab(page).locator('.hkl-result.dup')).toHaveCount(0);
  await libraryTab(page).locator('[data-k="scan-done"]').click();
  await expect(libraryTab(page).locator('.hkl-scan-head')).toContainText('Scan summary');
  await shot(page, 'scan-summary-mobile');
  await deleteScanned();

  // The setup step on a page that is not HTTPS: the camera is blocked.
  const http = await browser.newContext({ storageState: './.auth/state.json', viewport: PHONE });
  await noServiceWorker(http);
  await http.addInitScript(() => Object.defineProperty(window, 'isSecureContext', { value: false }));
  const httpPage = await http.newPage();
  const httpTab = await openTab(httpPage, '/scan');
  await expect(httpTab.locator('[data-k="m-https"]')).toBeVisible();
  await shot(httpPage, 'scan-https-mobile');
  await http.close();

  // The camera (a fake camera) with a stopped picture, and the camera debug view.
  const cam = await browser.newContext({ storageState: './.auth/state.json', viewport: PHONE });
  await noServiceWorker(cam);
  const camPage = await cam.newPage();
  await fakeCamera(camPage);
  let camTab = await openTab(camPage, '/scan');
  await camTab.locator('[data-k="scan-start"]').click();
  await expect(camTab.locator('[data-slot="video"] video')).toBeVisible();
  await camPage.evaluate(() => ((window as unknown as Record<string, unknown>).__hklRefusePlay = true));
  await camTab.locator('[data-slot="video"] video').evaluate((v: HTMLVideoElement) => v.pause());
  await expect(camTab.locator('[data-k="cam-restart"]')).toBeVisible();
  await shot(camPage, 'scan-camera-stopped-mobile');
  await camPage.evaluate(() => ((window as unknown as Record<string, unknown>).__hklRefusePlay = false));
  camTab = await openTab(camPage, '/scan;debug=1');
  await camTab.locator('[data-k="scan-start"]').click();
  await expect(camTab.locator('[data-k="cam-debug"]')).toContainText('video: paused=false');
  await shot(camPage, 'scan-camera-debug-mobile');
  await cam.close();

  // The card on a phone, as Sam (a user who is not an admin).
  const sam = await browser.newContext({ storageState: './.auth/sam.json', viewport: { width: PHONE.width, height: 1250 } });
  await noServiceWorker(sam);
  const samPage = await sam.newPage();
  const samCard = await openCard(samPage);
  await expect(samCard.locator('.head h2')).toHaveText('Library: Sam');
  await shotTo(samPage, samCard, 'card-mobile');
  await sam.close();
});
