import { resolve } from 'node:path';
import { library } from '../ha-ws';
import { adminState, gameByTitle, expect, libraryTab, openTab, restoreProgress, test, trackErrors } from './helpers';

/**
 * The Games tab in the real Home Keeper panel: the tab bar, the game grid, the
 * search, the covers and the game detail. The data is the committed seed
 * (tests/e2e/seed/build_seed.py). A test that changes a progress row puts the seed
 * row back after.
 */
const COVER = resolve(__dirname, '../seed/covers/13be6b0e5c354e1981a89fe2766196e0-552257a9.jpg');

/** A game with a paper copy that is not lent, so the Lend dialog has a copy. */
async function lendableGame(): Promise<Record<string, any>> {
  const state = await adminState();
  const lent = new Set(state.loans.filter((l: any) => !l.returned).map((l: any) => l.copy_id));
  const copy = state.copies.find((c: any) => !lent.has(c.id) && c.format !== 'digital');
  if (!copy) throw new Error('no copy to lend in the seed');
  return state.games.find((b: any) => b.id === copy.game_id);
}

test.describe('Games tab', { tag: '@responsive' }, () => {
  test('a copy shows its platform and the barcode of its case', async ({ page }) => {
    const game = await gameByTitle('The Legend of Zelda: Tears of the Kingdom');
    const state = await adminState();
    const copy = state.copies.find((c: { game_id: string; barcode: string | null }) => c.game_id === game.id && c.barcode);
    const tab = await openTab(page, `/games/${game.id}`);
    // Only the copy with the barcode shows it.
    const details = tab.locator('.hkl-copy').filter({ hasText: copy.barcode });
    await expect(details).toHaveCount(1);
    await expect(details).toContainText('Platform');
    await tab.locator(`[data-k="ec-${copy.id}"]`).click();
    const dialog = tab.locator('.hkl-dialog');
    await expect(dialog.locator('[name="platform"]')).toHaveValue(copy.platform);
    await expect(dialog.locator('[name="barcode"]')).toHaveValue(copy.barcode);
    await expect(dialog.locator('[name="steelbook"]')).toBeVisible();
    await dialog.locator('[data-k="d-cancel"]').click();
    await expect(dialog).toHaveCount(0);
  });

  test('Home Keeper shows the Games tab at /home-keeper/games', async ({ page }) => {
    const errors = trackErrors(page);
    const tab = await openTab(page);
    const panel = page.locator('home-keeper-panel');
    await expect(panel.locator('#tab-x-games[active]:visible, #mtab-x-games[aria-current="page"]:visible').first()).toBeVisible();
    await expect(tab.locator('[data-k="nav-games"]')).toHaveAttribute('aria-current', 'page');
    const state = await adminState();
    const owned = state.games.filter((b: { owned: boolean }) => b.owned).length;
    await expect(tab.locator('.hkl-tile')).toHaveCount(owned);
    await expect(tab.locator('[data-k="st-all"]')).toContainText(String(owned));
    expect(errors, errors.join('\n')).toEqual([]);
  });

  test('the search narrows the grid and goes into the URL', async ({ page }) => {
    const tab = await openTab(page);
    await tab.locator('[data-k="q"]').fill('role-playing');
    await expect(page).toHaveURL(/\/home-keeper\/games\/games;q=role-playing$/);
    const state = await adminState();
    const rpg = state.games.filter((b: { owned: boolean; genres: string[] }) => b.owned && b.genres.includes('Role-playing (RPG)'));
    await expect(tab.locator('.hkl-tile')).toHaveCount(rpg.length);
    await expect(tab.locator('.hkl-summary')).toContainText(`${rpg.length} games`);
    await tab.locator('[data-k="clear"]').click();
    await expect(page).toHaveURL(/\/home-keeper\/games\/games$/);
  });

  test('a digital game has no shelf, and the list and the search show it', async ({ page }) => {
    const title = 'E2E Digital Game';
    const tab = await openTab(page);
    try {
      await tab.locator('[data-k="add-game"]').click();
      const dialog = tab.locator('.hkl-dialog');
      await dialog.locator('[name="query"]').fill(title);
      await expect(dialog.locator('[name="own"]')).toBeChecked();
      await expect(dialog.locator('[name="shelf_id"]')).toBeVisible();
      await dialog.locator('[name="format"]').selectOption('digital');
      await expect(dialog.locator('[name="shelf_id"]')).toBeHidden();
      await dialog.locator('[data-k="d-submit"]').click();
      await expect(tab.locator('h1')).toHaveText(title);
      await expect(tab.locator('.hkl-box-main')).toHaveText('Digital');
      await openTab(page, '/games;q=e2e%20digital');
      await expect(tab.locator('.hkl-tile')).toHaveCount(1);
      await expect(tab.locator('.hkl-tile .hkl-loc')).toHaveText('Digital');
    } finally {
      const game = (await adminState()).games.find((g: { title: string }) => g.title === title);
      if (game) await library('delete_game', { game_id: game.id });
    }
  });

  test('the search says when it leaves out a game with no copy', async ({ page }) => {
    const game = (await adminState()).games.find((g: { owned: boolean }) => !g.owned);
    const tab = await openTab(page, `/games;q=${encodeURIComponent(game.title)}`);
    await expect(tab.locator(`[data-k="b-${game.id}"]`)).toHaveCount(0);
    await tab.locator('[data-k="show-not-owned"]').click();
    await expect(page).toHaveURL(/;owned=all$/);
    await expect(tab.locator(`[data-k="b-${game.id}"]`)).toBeVisible();
  });

  test('a dialog error keeps the text that the user typed', async ({ page }) => {
    const game = await lendableGame();
    const tab = await openTab(page, `/games/${game.id}`);
    await tab.locator('[data-k="lend"]').click();
    const dialog = tab.locator('.hkl-dialog');
    await dialog.locator('[name="note"]').fill('Back by the trip');
    await dialog.locator('[data-k="d-submit"]').click();
    await expect(dialog.locator('.hkl-error')).toHaveText('Enter the game and the name of the person.');
    await expect(dialog.locator('[name="note"]')).toHaveValue('Back by the trip');
    await expect(dialog.locator('[data-k="d-submit"]')).toBeEnabled();
    await dialog.locator('[data-k="d-cancel"]').click();
    await expect(dialog).toHaveCount(0);
  });

  test('a cover loads through a signed URL', async ({ page }) => {
    const game = await gameByTitle('Hades');
    expect(game.cover_url).toMatch(/^\/api\/home_keeper_games\/cover\//);
    const tab = await openTab(page);
    const img = tab.locator(`[data-k="b-${game.id}"] img`);
    await expect(img).toHaveAttribute('src', /authSig=/);
    await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth)).toBeGreaterThan(0);
  });

  test('the shared notes render as Markdown', async ({ page }) => {
    const game = await gameByTitle('The Legend of Zelda: Tears of the Kingdom');
    const tab = await openTab(page, `/games/${game.id}`);
    await expect(tab.locator('h1')).toHaveText(game.title);
    const md = tab.locator('ha-markdown.hkl-md');
    await expect(md.locator('strong')).toHaveText('Oct 2026');
    await expect(tab.locator('.hkl-md-plain')).toHaveCount(0);
  });
});

test.describe('Game detail', { tag: '@responsive' }, () => {
  const TITLE = 'Pikmin 4';
  let seedRow: Record<string, unknown> | undefined;
  let gameId = '';

  test.beforeEach(async () => {
    const game = await gameByTitle(TITLE);
    gameId = game.id;
    seedRow = game.progress.alex?.ps4;
  });

  test.afterEach(async () => {
    await restoreProgress(gameId, 'alex', 'ps4', seedRow);
  });

  test('sets the play status and the rating', async ({ page }) => {
    const tab = await openTab(page, `/games/${gameId}`);
    await expect(tab.locator('[data-k="pp-ps4"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(tab.locator('[data-k="rs-backlog"]')).toHaveAttribute('aria-pressed', 'true');
    await tab.locator('[data-k="rs-playing"]').click();
    await expect(tab.locator('[data-k="rs-playing"]')).toHaveAttribute('aria-pressed', 'true');
    await tab.locator('[data-k="star-4"]').click();
    await expect(tab.locator('.hkl-star.on')).toHaveCount(4);
    await expect
      .poll(async () => {
        const row = (await gameByTitle(TITLE)).progress.alex.ps4;
        return [row.play_status, row.rating, Boolean(row.started_at)];
      })
      .toEqual(['playing', 4, true]);
    // The card status on the grid follows.
    await libraryTab(page).locator('[data-k="back"]').click();
    await expect(page).toHaveURL(/\/home-keeper\/games\/games$/);
  });

  test('a chip for each platform picks the row that the form edits', async ({ page }) => {
    const game = await gameByTitle('The Legend of Zelda: Tears of the Kingdom');
    const tab = await openTab(page, `/games/${game.id}`);
    const chips = tab.locator('.hkl-plats .hkl-plat');
    await expect(chips).toHaveCount(2);
    await expect(tab.locator('[data-k="pp-switch2"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(tab.locator('[data-k="rs-completed"]')).toHaveAttribute('aria-pressed', 'true');
    await tab.locator('[data-k="pp-switch"]').click();
    await expect(tab.locator('[data-k="pp-switch"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(tab.locator('[data-k="rs-playing"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(tab.locator('[data-k="pp-add-btn"]')).toBeVisible();
  });

  test('a cover shows its consoles, and the platform menu works with the keys', async ({ page }) => {
    const game = await gameByTitle('The Legend of Zelda: Tears of the Kingdom');
    const tab = await openTab(page, '/games');
    const marks = tab.locator(`[data-k="b-${game.id}"] .hkl-mark`);
    await expect(marks.first()).toBeVisible();
    await expect(marks.first().locator('svg')).toBeVisible();

    await openTab(page, `/games/${game.id}`);
    await tab.locator('[data-k^="ec-"]').first().click();
    const dialog = tab.locator('.hkl-dialog');
    const box = dialog.getByRole('combobox', { name: 'Platform' });
    await box.focus();
    await page.keyboard.press('Enter');
    const menu = dialog.getByRole('listbox', { name: 'Platform' });
    await expect(menu).toBeVisible();
    await expect(menu.locator('.hkl-pick-head').first()).toHaveText('In your library');
    await expect(menu.locator('[role="option"] svg')).toHaveCount(31);
    // Escape closes the menu and not the dialog.
    await page.keyboard.press('Escape');
    await expect(menu).toHaveCount(0);
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Enter');
    await page.keyboard.type('dream');
    await page.keyboard.press('Enter');
    await expect(box).toHaveText('Dreamcast');
    await expect(dialog.locator('[name="platform"]')).toHaveValue('dreamcast');
    await dialog.locator('[data-k="d-cancel"]').click();
    await expect(dialog).toHaveCount(0);
  });
});

test.describe('Change IGDB game', { tag: '@responsive' }, () => {
  // The test adds its own game, so the seed does not change. The fake IGDB
  // (tests/e2e/fake-igdb) finds 3 games for "Hade".
  let gameId = '';

  test.beforeEach(async () => {
    const reply = await library<{ game: { id: string } }>('add_game', { title: 'Hade', needs_details: true });
    gameId = reply.game.id;
  });

  test.afterEach(async () => {
    if (gameId) await library('delete_game', { game_id: gameId });
  });

  test('the IGDB search gives a game its details and its cover', async ({ page }) => {
    const errors = trackErrors(page);
    const tab = await openTab(page, `/games/${gameId}`);
    await tab.locator('[data-k="needs-igdb"]').click();
    const row = tab.locator('[data-k="d-igdb-row-1001"]');
    await expect(row.locator('input')).toBeChecked();
    await expect(row).toContainText('2020');
    await expect(row.locator('img')).toHaveJSProperty('naturalWidth', 264);
    await expect(tab.locator('[data-k="d-igdb-row-1003"]')).toBeVisible();
    await tab.locator('[data-k="d-submit"]').click();
    await expect(tab.locator('.hkl-detail-info h1')).toHaveText('Hades');
    await expect(tab.locator('[data-k="needs-igdb"]')).toHaveCount(0);
    await expect(tab.locator('[data-k="igdb-game"]')).toBeVisible();
    await expect
      .poll(async () => {
        const game = (await adminState()).games.find((g: any) => g.id === gameId);
        return [game.igdb_id, game.needs_details, game.genres, Boolean(game.cover_url)];
      })
      .toEqual([1001, false, ['Role-playing (RPG)', 'Indie'], true]);
    expect(errors).toEqual([]);
  });

  test('Remove cover puts the IGDB cover back over an upload', async ({ page }) => {
    const errors = trackErrors(page);
    await library('set_igdb_game', { game_id: gameId, igdb_id: 1001 });
    const kind = async () => (await adminState()).games.find((g: any) => g.id === gameId).cover.kind;
    const tab = await openTab(page, `/games/${gameId}`);
    // An IGDB cover has no remove button.
    await expect(tab.locator('[data-k="change-cover"]')).toBeVisible();
    await expect(tab.locator('[data-k="remove-cover"]')).toHaveCount(0);
    await tab.locator('[data-k="cover-file"]').setInputFiles(COVER);
    await expect.poll(kind).toBe('custom');
    await expect(tab.locator('.hkl-detail-cover')).not.toContainText('Custom cover');
    await tab.locator('[data-k="remove-cover"]').click();
    await expect.poll(kind).toBe('igdb');
    await expect(tab.locator('[data-k="remove-cover"]')).toHaveCount(0);
    expect(errors).toEqual([]);
  });
});
