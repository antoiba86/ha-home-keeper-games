import { resolve } from 'node:path';
import { library } from '../ha-ws';
import { adminState, expect, openTab, test } from './helpers';

/**
 * The Import dialog with a small CSV file (tests/e2e/seed/games_sample.csv).
 * The test runs only the dry run, so the library does not change.
 */
const CSV = resolve(__dirname, '../seed/games_sample.csv');

test.describe('Import', { tag: '@responsive' }, () => {
  test('a dry run of a CSV file shows the preview and changes nothing', async ({ page }) => {
    const before = await adminState();
    const tab = await openTab(page, '/import');
    const dialog = tab.locator('.hkl-dialog');
    await expect(dialog.locator('#hkl-import-title')).toHaveText('Import games');
    await dialog.locator('[data-k="im-file"]').setInputFiles(CSV);
    await expect(dialog.locator('.hkl-file')).toContainText('games_sample.csv · 6 rows');
    await expect(dialog.locator('.hkl-eyebrow').filter({ hasText: 'Preview' })).toBeVisible({ timeout: 30_000 });
    await expect(dialog.locator('.hkl-chips')).toContainText('Already in the library: 2');
    await expect(dialog.locator('.hkl-chips')).toContainText('New games: 4');
    await expect(dialog.locator('[data-k="import-run"]')).toHaveText('Import 6 rows');
    await dialog.locator('.hkl-details summary').click();
    await expect(dialog.locator('.hkl-details tr').filter({ hasText: 'Hades' })).toContainText('In the library');
    const after = await adminState();
    expect(after.games.length).toBe(before.games.length);
    await dialog.locator('[data-k="import-cancel"]').click();
    await expect(page).toHaveURL(/\/home-keeper\/games\/games$/);
  });

  test('an update shows each change, Discard saves nothing, and Import saves it', async ({ page }) => {
    const { game } = await library<{ game: { id: string } }>('add_game', { title: 'Update me', summary: 'Old' });
    const summary = async () => (await adminState()).games.find((g: { id: string }) => g.id === game.id).summary;
    const file = { name: 'edit.csv', mimeType: 'text/csv', buffer: Buffer.from(`game_id;title;summary\n${game.id};Update me;New\n`) };
    const preview = async () => {
      const tab = await openTab(page, '/import');
      const dialog = tab.locator('.hkl-dialog');
      await dialog.locator('[data-k="im-file"]').setInputFiles(file);
      await dialog.locator('[data-k="im-update"]').check();
      await expect(dialog.locator('.hkl-change')).toHaveText('summary: Old → New');
      await expect(dialog.locator('[data-k="import-check"]')).toContainText('Nothing is saved yet.');
      // The table of the counts keeps its full height, also on a phone.
      const cut = await dialog.locator('.hkl-tablewrap').first().evaluate((el) => el.scrollHeight - el.clientHeight);
      expect(cut).toBeLessThanOrEqual(1);
      return dialog;
    };
    try {
      let dialog = await preview();
      await dialog.getByRole('button', { name: 'Discard' }).click();
      await expect(page).toHaveURL(/\/home-keeper\/games\/games$/);
      expect(await summary()).toBe('Old');
      dialog = await preview();
      await dialog.locator('[data-k="import-run"]').click();
      await expect(dialog.locator('[data-k="import-done"]')).toBeVisible();
      expect(await summary()).toBe('New');
    } finally {
      await library('delete_game', { game_id: game.id });
    }
  });
});
