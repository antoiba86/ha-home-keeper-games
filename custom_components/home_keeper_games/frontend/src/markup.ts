// Markup helpers that the tab views share. Each helper returns an HTML string
// and escapes every user value.

import { consoleIcon } from './console-icons';
import { formatPercent, t } from './i18n';
import { picker, type PickGroup } from './picker';
import type { Copy, Game, Lib, Person, Platform, PlayStatus, Trophies } from './types';
import type { LibraryApi } from './api';
import {
  copyPlatforms,
  COVER_SIGN_SECONDS,
  coverColors,
  CoverUrls,
  escapeHTML,
  FORMATS,
  type Index,
  initials,
  isDigital,
  locationLabel,
  platformGroups,
  platformLabel,
  platformShort,
  type TabRoute,
} from './utils';

/** The panel URL of the tab. A tab path is added after it. */
export const TAB_BASE = '/home-keeper/games';

const svg = (d: string, size = 18) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;

export const ICONS = {
  trophy: svg('<path d="M8 4h8v6a4 4 0 0 1-8 0zM8 6H5v1a3 3 0 0 0 3 3M16 6h3v1a3 3 0 0 1-3 3M12 14v4M8 20h8"/>', 14),
  scan: svg('<path d="M3 7V4h3M18 4h3v3M21 17v3h-3M6 20H3v-3M7 8v8M10 8v8M13 8v8M17 8v8"/>'),
  search: svg('<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>'),
  grid: svg('<rect x="4" y="4" width="6" height="7"/><rect x="14" y="4" width="6" height="7"/><rect x="4" y="14" width="6" height="7"/><rect x="14" y="14" width="6" height="7"/>', 16),
  rows: svg('<path d="M4 6h16M4 12h16M4 18h16"/>', 16),
  home: svg('<path d="M3 11l9-7 9 7v9H3z"/>', 14),
  back: svg('<path d="M15 6l-6 6 6 6"/>'),
  close: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
  star: '<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>',
  torch: svg('<path d="M9 2h6l-1 6h-4zM10 8h4v12a2 2 0 01-4 0z"/>'),
  camera: svg('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>'),
  check: svg('<path d="M5 12l5 5 9-10"/>', 16),
};

/** The full panel href of a tab path, for a real link. */
export function href(path: string): string {
  return `${TAB_BASE}${path}`;
}

/** A link inside the tab. The click goes through `host.navigate`. */
export function link(path: string, label: string): string {
  return `<a href="${escapeHTML(href(path))}" data-act="nav" data-path="${escapeHTML(path)}">${label}</a>`;
}

/** The signed cover URLs of this bundle. The tab and each card share them. */
export const coverUrls = new CoverUrls();

/**
 * The cover of a game: the image, or a colored block with the title. A cover
 * with no signed URL yet shows the block, and `wireCovers` signs it.
 */
export function cover(game: Game, size: 'tile' | 'thumb' | 'large' = 'tile', badge = ''): string {
  const { bg, ink } = coverColors(game.id);
  const author = game.franchise ?? '';
  const src = game.cover_url ? coverUrls.get(game.cover_url, Date.now()) : undefined;
  const img = src
    ? `<img src="${escapeHTML(src)}" alt="" loading="lazy" />`
    : `<span class="hkl-cover-title">${escapeHTML(game.title)}</span>${size === 'thumb' ? '' : `<span class="hkl-cover-author">${escapeHTML(author)}</span>`}`;
  const path = game.cover_url ? ` data-cover="${escapeHTML(game.cover_url)}"` : '';
  return `<span class="hkl-cover hkl-cover-${size}${src ? ' has-img' : ''}" style="--c:${bg};--ink:${ink}"${path} aria-hidden="true">${img}${badge}</span>`;
}

/** Sign the covers that *root* shows, then call *onSigned* if a new URL came. */
export function wireCovers(root: ParentNode, api: LibraryApi | undefined, onSigned: () => void): void {
  if (!api) return;
  const paths = [...root.querySelectorAll<HTMLElement>('[data-cover]')].map((el) => el.dataset.cover ?? '').filter(Boolean);
  if (!paths.length) return;
  void coverUrls.ensure(paths, (path) => api.signPath(path, COVER_SIGN_SECONDS), Date.now()).then((signed) => {
    if (signed) onSigned();
  });
}

/**
 * The link to the Home Keeper task of a loan. The href is the real panel URL. A
 * plain click goes through `host.openTask` when the host has it.
 */
export function taskLinkHtml(ctx: { taskLink: (id: string) => string }, taskId: string): string {
  return `<a class="hkl-task" href="${escapeHTML(ctx.taskLink(taskId))}" data-act="open-task" data-id="${escapeHTML(taskId)}" data-k="task-${escapeHTML(taskId)}">${ICONS.home}${escapeHTML(t('loan.task'))}</a>`;
}

/** A round person mark with the initial, and the name as its label. */
export function personDot(person: Person | undefined, status: PlayStatus | null = null): string {
  if (!person) return '';
  const ring = status === 'completed' ? ' ring-completed' : status === 'playing' ? ' ring-playing' : '';
  const label = status ? `${person.name}: ${statusLabel(status)}` : person.name;
  return `<span class="hkl-dot${ring}" style="--p:${escapeHTML(person.color)}" title="${escapeHTML(label)}" role="img" aria-label="${escapeHTML(label)}">${escapeHTML(initials(person.name))}</span>`;
}

/** The label of a play status. Null is "Not played". */
export function statusLabel(status: PlayStatus | null): string {
  return t(`status.${status ?? 'none'}`);
}

/** A status pill with a text label. */
export function statusPill(status: PlayStatus | null): string {
  return `<span class="hkl-pill st-${status ?? 'none'}">${escapeHTML(statusLabel(status))}</span>`;
}

/** `<option>` elements. */
export function options(items: Array<[string, string]>, selected: string | null | undefined): string {
  return items
    .map(
      ([value, label]) =>
        `<option value="${escapeHTML(value)}"${value === (selected ?? '') ? ' selected' : ''}>${escapeHTML(label)}</option>`,
    )
    .join('');
}

/** The place of a copy: its shelf, "Digital" for a digital copy, else "No shelf". */
export function copyPlace(idx: Index, copy: Copy): string {
  if (isDigital(copy)) return t('format.kind_digital');
  return locationLabel(idx, copy.shelf_id) || t('common.no_shelf');
}

/** The place of a game with *copies*: the first shelf, "Digital" if each copy is digital, else "No shelf". */
export function gamePlace(copies: Copy[], label: (shelfId: string) => string): string {
  const shelf = copies.find((c) => c.shelf_id)?.shelf_id;
  if (shelf) return label(shelf);
  return copies.length && copies.every(isDigital) ? t('format.kind_digital') : t('common.no_shelf');
}

/** The shelf options in display order, with "No shelf" first. */
export function shelfOptions(lib: Lib, selected: string | null, withNone = true): string {
  const items: Array<[string, string]> = withNone ? [['', t('common.no_shelf')]] : [];
  for (const room of lib.rooms) {
    for (const bc of lib.units.filter((c) => c.room_id === room.id)) {
      for (const sh of lib.shelves.filter((s) => s.unit_id === bc.id)) {
        items.push([sh.id, `${room.name} › ${bc.name} › ${sh.name}`]);
      }
    }
  }
  return options(items, selected);
}

/** The person options. */
export function personOptions(lib: Lib, selected: string | null): string {
  return options(
    lib.people.map((p) => [p.id, p.name]),
    selected,
  );
}

/** The format options of a copy or a loan. */
export function formatOptions(selected: string | null, withEmpty = false): string {
  const items: Array<[string, string]> = FORMATS.map((f) => [f, t(`format.kind_${f}`)]);
  return options(withEmpty ? [['', t('common.none')], ...items] : items, selected);
}

/** The groups of a platform menu: the consoles of the library first, then each brand. */
function platformMenu(lib: Lib, only?: readonly Platform[]): PickGroup[] {
  return platformGroups(copyPlatforms(lib.copies.filter((c) => c.platform !== 'other')), only).map(([brand, list]) => ({
    label: brand ?? t('platform.mine'),
    items: list.map((p) => ({ value: p, label: platformLabel(p) })),
  }));
}

/**
 * A labelled platform menu. *attrs* go on its `<select>`. *empty* is the label of an
 * empty value. *only* limits the menu to its platforms.
 */
export function platformField(lib: Lib, label: string, key: string, attrs: string, selected: string, empty = '', only?: readonly Platform[]): string {
  const groups = platformMenu(lib, only);
  if (empty) groups.unshift({ label: '', items: [{ value: '', label: empty }] });
  return `<div class="hkl-field"><span>${escapeHTML(label)}</span>${picker(key, attrs, label, groups, selected)}</div>`;
}

/** The menu that adds 1 of the platforms in *rest* to the progress of a game. */
export function platformAdder(lib: Lib, rest: readonly Platform[]): string {
  const groups = [{ label: '', items: [{ value: '', label: `+ ${t('game.platform')}` }] }, ...platformMenu(lib, rest)];
  return picker('pp-add', 'data-chg="progress-platform"', t('game.add_platform'), groups, '', 'add');
}

/** The icon and the short name of the first 2 *platforms*, and the number of the rest. */
export function platformMarks(platforms: readonly Platform[]): string {
  if (!platforms.length) return '';
  const mark = (p: Platform) =>
    `<span class="hkl-mark" title="${escapeHTML(platformLabel(p))}">${consoleIcon(p, 15)}${escapeHTML(platformShort(p))}</span>`;
  const more = platforms.length > 2 ? `<span class="hkl-mark">+${platforms.length - 2}</span>` : '';
  return `<span class="hkl-marks">${platforms.slice(0, 2).map(mark).join('')}${more}</span>`;
}

/** The top navigation of the tab, with the view actions on the right. */
export function navBar(route: TabRoute, counts: { loans: number; wishlist: number }, actions = ''): string {
  const items: Array<[string, string, string, number | null]> = [
    ['games', '/games', t('nav.games'), null],
    ['shelves', '/shelves', t('nav.shelves'), null],
    ['loans', '/loans', t('nav.loans'), counts.loans],
    ['wishlist', '/wishlist', t('nav.wishlist'), counts.wishlist],
    ['playlog', '/playlog', t('nav.playlog'), null],
    ['settings', '/settings', t('nav.settings'), null],
  ];
  const current = route.view === 'game' || route.view === 'import' ? 'games' : route.view;
  const chips = items
    .map(([view, path, label, count]) => {
      const on = view === current;
      const badge = count ? ` <span class="hkl-badge${view === 'loans' ? ' warn' : ''}">${count}</span>` : '';
      return `<button class="hkl-navchip${on ? ' on' : ''}" data-act="nav" data-path="${path}" data-k="nav-${view}"${on ? ' aria-current="page"' : ''}>${escapeHTML(label)}${badge}</button>`;
    })
    .join('');
  return `<div class="hkl-navrow"><nav class="hkl-nav" aria-label="${escapeHTML(t('nav.label'))}">${chips}</nav><div class="hkl-spacer"></div><div class="hkl-actions">${actions}</div></div>`;
}

/** A button. `weight` is primary, tonal or text. */
export function button(label: string, act: string, weight: 'primary' | 'tonal' | 'text' | 'outline' | 'danger' = 'tonal', attrs = ''): string {
  return `<button class="hkl-btn ${weight}" data-act="${act}" ${attrs}>${label}</button>`;
}

/** The cup and the trophy percent, for the meta line of a row. Empty with no trophies. */
export function trophyBadge(trophies: Trophies | null | undefined): string {
  if (!trophies) return '';
  const label = t('game.trophies_pct', { pct: formatPercent(trophies.progress) });
  return `<span class="hkl-trophy" role="img" title="${escapeHTML(label)}" aria-label="${escapeHTML(label)}">${ICONS.trophy}${escapeHTML(formatPercent(trophies.progress))}</span>`;
}
