import { resolve } from 'node:path';
import { test as base, expect, type BrowserContext, type Locator, type Page } from '@playwright/test';
import { library, withWs } from '../ha-ws';

/**
 * Keep Home Assistant from installing its service worker.
 *
 * In a new browser context the worker takes control about 14 s after the first
 * load, and Home Assistant then reloads the page. A reload in the middle of a test
 * resets the tab. Playwright's `serviceWorkers: 'block'` removes
 * `navigator.serviceWorker`, which breaks the start of the Home Assistant frontend,
 * so the init script only makes `register` wait forever.
 */
export async function noServiceWorker(context: BrowserContext): Promise<void> {
  await context.addInitScript(() => {
    const sw = navigator.serviceWorker;
    if (sw) Object.defineProperty(sw, 'register', { value: () => new Promise(() => undefined) });
  });
}

/**
 * Answer the cover requests of the fake IGDB (tests/e2e/fake-igdb).
 *
 * Home Assistant reaches the fake at `http://igdb:8080` in Docker, so the search
 * results have cover URLs on that host. The browser runs outside Docker, so a
 * route gives it the same image.
 */
export async function fakeIgdbCovers(context: BrowserContext): Promise<void> {
  const cover = resolve(__dirname, '../fake-igdb/cover.jpg');
  await context.route('http://igdb:8080/images/**', (route) => route.fulfill({ path: cover, contentType: 'image/jpeg' }));
}

/** The Playwright `test` with no Home Assistant service worker in each context. */
export const test = base.extend({
  context: async ({ context }, use) => {
    await noServiceWorker(context);
    await fakeIgdbCovers(context);
    await use(context);
  },
});

export { expect };

/** The panel URL of the Games tab in Home Keeper. */
export const TAB_URL = '/home-keeper/games';

/** The seeded dashboard with the card (tests/integration/ha_config). */
export const DASHBOARD_URL = '/home-keeper-games-e2e/library';

/** The tab element inside the Home Keeper panel. */
export function libraryTab(page: Page): Locator {
  return page.locator('home-keeper-panel home-keeper-games-tab');
}

/** Open a tab path (after `/home-keeper/games`) and wait for the library data. */
export async function openTab(page: Page, path = ''): Promise<Locator> {
  await page.goto(`${TAB_URL}${path}`, { waitUntil: 'domcontentloaded' });
  const tab = libraryTab(page);
  // `data-view` is set once the library data is there (the scan view has no nav row).
  await expect(tab.locator('#main[data-view]')).toBeVisible({ timeout: 45_000 });
  return tab;
}

/** Open the seeded dashboard and wait for the card to show its data. */
export async function openCard(page: Page): Promise<Locator> {
  await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded' });
  const card = page.locator('home-keeper-games-card');
  await expect(card.locator('.head h2')).toBeVisible({ timeout: 45_000 });
  return card;
}

/** The game with *title* in the library of Alex. */
export async function gameByTitle(title: string): Promise<Record<string, any>> {
  const state = await library<{ games: Array<Record<string, any>> }>('get_state');
  const game = state.games.find((b) => b.title === title);
  if (!game) throw new Error(`no game "${title}" in the seed`);
  return game;
}

/** The whole `get_state` reply as Alex. */
/** The games of *state* that have a copy with 1 of *codes*. The barcode is on the copy. */
export function gamesWithCode(state: Record<string, any>, codes: string[]): any[] {
  const ids = new Set(state.copies.filter((c: { barcode: string | null }) => codes.includes(c.barcode ?? '')).map((c: { game_id: string }) => c.game_id));
  return state.games.filter((g: { id: string }) => ids.has(g.id));
}

export function adminState(): Promise<Record<string, any>> {
  return library('get_state');
}

/** The whole `get_state` reply as Sam, who is not an admin. */
export function userState(): Promise<Record<string, any>> {
  return withWs('user', (ws) => ws.call({ type: 'home_keeper_games/get_state' }));
}

/** The Home Keeper tasks, as the library reads them. */
export async function homeKeeperTasks(): Promise<Array<Record<string, any>>> {
  return withWs('admin', async (ws) => {
    const res = await ws.call<{ response: { tasks: Array<Record<string, any>> } }>({
      type: 'call_service',
      domain: 'home_keeper',
      service: 'list_tasks',
      service_data: {},
      return_response: true,
    });
    return res.response.tasks;
  });
}

/** Set the progress row of a person on a platform back to what the seed had. */
export async function restoreProgress(
  gameId: string,
  personId: string,
  platform: string,
  row: Record<string, any> | undefined,
): Promise<void> {
  const fields = row
    ? {
        play_status: row.play_status,
        rating: row.rating,
        playtime_minutes: row.playtime_minutes,
        started_at: row.started_at,
        completed_at: row.completed_at,
        last_played_at: row.last_played_at,
        completion_count: row.completion_count,
      }
    : { play_status: 'none' };
  await library('set_progress', { game_id: gameId, person_id: personId, platform, ...fields });
}

/** Collect the uncaught page errors and the console errors of the library code. */
export function trackErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error' && /home[-_]keeper[-_]library|hkl-/i.test(msg.text())) errors.push(msg.text());
  });
  return errors;
}

/**
 * A fake camera (a canvas stream) and a fake `BarcodeDetector`. The detector
 * reads `window.__hklCode` 1 time and then reads nothing. `window.__hklStream`
 * is the last stream that the page got. If `window.__hklRefusePlay` is true, a
 * video `play()` is refused, as a browser does when no tap started it.
 */
export async function fakeCamera(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const w = window as unknown as Record<string, unknown>;
    w.__hklGum = 0;
    w.__hklCode = '';
    const canvas = document.createElement('canvas');
    canvas.width = 320;
    canvas.height = 240;
    const g = canvas.getContext('2d')!;
    let n = 0;
    setInterval(() => {
      g.fillStyle = `hsl(${(n += 7) % 360} 60% 50%)`;
      g.fillRect(0, 0, 320, 240);
    }, 50);
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: async () => {
          w.__hklGum = (w.__hklGum as number) + 1;
          w.__hklStream = canvas.captureStream(20);
          return w.__hklStream;
        },
      },
    });
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) {
      if (w.__hklRefusePlay) return Promise.reject(new DOMException('play() needs a tap', 'NotAllowedError'));
      return play.call(this);
    };
    w.BarcodeDetector = class {
      static async getSupportedFormats(): Promise<string[]> {
        return ['ean_13'];
      }
      async detect(): Promise<Array<{ rawValue: string }>> {
        const code = w.__hklCode as string;
        w.__hklCode = '';
        return code ? [{ rawValue: code }] : [];
      }
    };
  });
}

/** Select *value* in the platform menu *key*, as a user does. */
export async function pickPlatform(scope: Locator, key: string, value: string): Promise<void> {
  await scope.locator(`[data-k="${key}-btn"]`).click();
  const item = scope.locator(`#${key}-list [data-value="${value}"]`);
  const label = ((await item.textContent()) ?? '').trim();
  await item.click();
  await expect(item).toHaveCount(0);
  // The menu that adds a progress row goes back to its first item.
  if (key !== 'pp-add') await expect(scope.locator(`[data-k="${key}-btn"]`)).toHaveText(label);
}

/**
 * Preview an edited CSV export: 2 games with changes and 1 row with an error. The
 * caller discards the preview, so the library does not change.
 */
export async function previewUpdate(page: Page): Promise<Locator> {
  const { content } = await library<{ content: string }>('export_csv', {});
  const [head, ...lines] = content.split('\r\n');
  const columns = head.split(',');
  const state = await adminState();
  const cells = (title: string, edit: Record<string, string>) => {
    const game = state.games.find((g: { title: string }) => g.title === title);
    const copy = state.copies.find((c: { game_id: string }) => c.game_id === game.id);
    return columns.map((c) => ({ game_id: game.id, copy_id: copy.id, title, ...edit })[c] ?? '').join(',');
  };
  const rows = [
    cells('Hades', { price: '15', condition: 'good', tags: 'roguelike; favorite' }),
    cells('Celeste', { platform: 'switch', edition: 'Collector' }),
    cells('Elden Ring', { acquired: '04/06/2026' }),
  ];
  expect(lines.length).toBeGreaterThan(rows.length);
  const tab = await openTab(page, '/import');
  const dialog = tab.locator('.hkl-dialog');
  await dialog.locator('[data-k="im-file"]').setInputFiles({ name: 'games-edited.csv', mimeType: 'text/csv', buffer: Buffer.from([head, ...rows].join('\r\n')) });
  await dialog.locator('[data-k="im-update"]').check();
  await expect(dialog.locator('.hkl-change').first()).toBeVisible();
  return dialog;
}
