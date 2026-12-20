// The icon of each platform: our own line drawings on a grid of 24 x 24, not the logos
// of the companies. A logo is a trademark, so do not add one here.

import type { Platform } from './types';

/** The shapes of each icon. */
const SHAPES: Record<Platform, string> = {
  ps5: '<path d="M8 3c1 5 1 13 0 18M16 3c-1 5-1 13 0 18M10 5h4v14h-4zM6 21h12"/>',
  ps4: '<path d="M4 9h18l-2 7H2zM3 12.5h18M6 18h10"/>',
  ps3: '<path d="M2 11c5-4 15-4 20 0v5H2zM2 13.5h20M15 15h4"/>',
  ps2: '<rect x="6" y="2" width="9" height="19"/><path d="M9 2v19M11 5h2M11 8h2M4 22h14"/>',
  ps1: '<rect x="2" y="5" width="20" height="14" rx="1.5"/><circle cx="12" cy="11" r="4.5"/><path d="M5 16.5h2M17 16.5h2M12 11v.01"/>',
  ps_vita: '<rect x="1.5" y="7" width="21" height="10" rx="5"/><rect x="7" y="9" width="10" height="6"/><path d="M4.5 11v.01M4.5 14v.01M19.5 11v.01M19.5 14v.01"/>',
  psp: '<rect x="1.5" y="7" width="21" height="10" rx="3.5"/><rect x="6.5" y="8.5" width="11" height="6"/><path d="M4 10v3M20 10v3M8 16.5h8"/>',
  switch2: '<rect x="1.5" y="5" width="21" height="13" rx="3"/><path d="M6.5 5v13M17.5 5v13M4 9v.01M20 14v.01M10 21h4M12 18v3"/>',
  switch: '<rect x="2" y="6" width="20" height="12" rx="4"/><path d="M7 6v12M17 6v12M4.5 10v.01M19.5 14v.01"/>',
  wii_u: '<rect x="1.5" y="6" width="21" height="12" rx="3"/><rect x="7" y="8" width="10" height="7"/><path d="M4.5 9v.01M19.5 9v.01M3.5 13h2M4.5 12v2M19.5 13v.01M12 16.7v.01"/>',
  wii: '<rect x="8" y="2" width="8" height="20" rx="2.5"/><path d="M12 5v4M10 7h4M12 13v.01M12 16v.01M12 19v.01"/>',
  gamecube: '<path d="M4 8l8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9"/><circle cx="12" cy="8" r="1.5"/>',
  n64: '<path d="M5 6h14a3 3 0 0 1 3 3l-1 8a1.5 1.5 0 0 1-3 0l-1-4h-3l-.5 7a1.5 1.5 0 0 1-3 0L10 13H7l-1 4a1.5 1.5 0 0 1-3 0L2 9a3 3 0 0 1 3-3zM12 10v.01M6 8v2M5 9h2M18 9v.01"/>',
  snes: '<path d="M7 7h10a5 5 0 1 1-3.5 8.5h-3A5 5 0 1 1 7 7zM7 10v4M5 12h4M17 10v.01M17 14v.01M15 12v.01M19 12v.01"/>',
  nes: '<rect x="1.5" y="7" width="21" height="10"/><path d="M6 10v4M4 12h4M11 14h3M17 13v.01M20 13v.01"/>',
  '3ds': '<rect x="4" y="2" width="16" height="9" rx="2"/><rect x="4" y="13" width="16" height="9" rx="2"/><path d="M8 4.5h8v4H8zM9.5 15.5h5v4h-5zM6.7 16v.01M6.7 19h.01M17.3 17v.01"/>',
  ds: '<rect x="4" y="2" width="16" height="9" rx="1"/><rect x="4" y="13" width="16" height="9" rx="1"/><path d="M8 4.5h8v4H8zM8 15.5h8v4H8zM6 17v1M18 17v1"/>',
  game_boy_advance: '<path d="M4 7h16c2 2 2 8 0 10H4c-2-2-2-8 0-10z"/><rect x="8" y="9" width="8" height="6"/><path d="M5 11v2M4 12h2M18.5 12v.01"/>',
  game_boy_color: '<rect x="5" y="2" width="14" height="20" rx="3"/><rect x="8" y="5" width="8" height="6" rx="1"/><path d="M9.5 14v4M7.5 16h4M16 15v.01M14.5 17.5v.01"/>',
  game_boy: '<path d="M5 2h14v16a4 4 0 0 1-4 4H5z"/><rect x="8" y="5" width="8" height="6"/><path d="M9.5 14v4M7.5 16h4M16 15v.01M14.5 17.5v.01"/>',
  xbox_series: '<rect x="7" y="2" width="10" height="20" rx="1"/><path d="M9 5v6M14.5 5v.01M10 2.5h4"/>',
  xbox_one: '<rect x="2" y="7" width="20" height="10" rx=".5"/><path d="M12 7v10M4.5 11h5M19 10v.01"/>',
  xbox_360: '<path d="M8 2h8c-2 6-2 14 0 20H8c2-6 2-14 0-20z"/><circle cx="12" cy="17" r="1.5"/><path d="M12 5v6"/>',
  xbox: '<rect x="2" y="6" width="20" height="12" rx="1"/><path d="M2 6l7 6-7 6M22 6l-7 6 7 6"/><circle cx="12" cy="12" r="3"/>',
  dreamcast: '<path d="M4 6h16l1 12H3z"/><circle cx="12" cy="11" r="3.5"/><path d="M7 16v.01M10 16v.01M14 16v.01M17 16v.01"/>',
  saturn: '<rect x="2" y="6" width="20" height="12" rx="3"/><circle cx="12" cy="11" r="4"/><path d="M5 15.5h2M17 15.5h2M8 18v-2h8v2"/>',
  mega_drive: '<path d="M6 6h12a5 5 0 0 1 3 9c-2 3-4 1-5-1H8c-1 2-3 4-5 1a5 5 0 0 1 3-9zM7 8.5v3M5.5 10h3M14.5 11v.01M16.5 10v.01M18.5 9v.01"/>',
  master_system: '<path d="M2 9l3-3h14l3 3v8H2zM2 12h20M6 14.5h5M16 14.5v.01M19 14.5v.01"/>',
  game_gear: '<rect x="1.5" y="6" width="21" height="12" rx="4"/><rect x="8" y="8" width="8" height="7"/><circle cx="4.8" cy="12" r="1.5"/><path d="M19 11v.01M19 14v.01"/>',
  pc: '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M9 20h6M12 16v4"/>',
  other: '<path d="M7 7h10a5 5 0 0 1 5 5v3a2.5 2.5 0 0 1-4.5 1.5L16 15H8l-1.5 1.5A2.5 2.5 0 0 1 2 15v-3a5 5 0 0 1 5-5zM7.5 10v3M6 11.5h3M16 11.5v.01"/>',
};

/** The icon of a platform. An unknown value has the icon of `other`. */
export function consoleIcon(platform: string, size = 24): string {
  const shapes = SHAPES[platform as Platform] ?? SHAPES.other;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shapes}</svg>`;
}
