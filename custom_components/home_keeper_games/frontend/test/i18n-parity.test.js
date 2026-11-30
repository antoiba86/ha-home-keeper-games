import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { DEFAULT_LOCALE, LOCALES } from '../src/locales/index.ts';

// Translation gates: key parity, placeholder parity, untranslated leaks, plural
// completeness and key usage. Key usage reads `src/*.ts` off disk, so this file is
// a `*-parity` test that the mutation run skips (see vitest.stryker.config.js).

const EN = LOCALES[DEFAULT_LOCALE];
const OTHER = Object.keys(LOCALES).filter((l) => l !== DEFAULT_LOCALE);
const PLURAL = /^(.*)\.(zero|one|two|few|many|other)$/;

// Values that are the same as English by design: the product name, the steelbook case
// a bare "{name}: {list}" pair and the units of a play time. Keep this list short.
const IDENTICAL = new Set(['card.name', 'copy.steelbook', 'wishlist.list_for', 'time.min', 'time.h', 'time.h_min']);

// Words that are the same as English in one language, reviewed one by one. "Person",
// "Format", "Status", "Version", "Export" and "Optional" are the native words in the
// Germanic languages listed. French uses "Format" and "Sections".
// "Franchise", "Genre" and "Genres" are the gaming words in the Germanic languages, French and Italian.
// Italian uses "Area". "Digital", "Region", "Platform" and "Edition" are the native
// words in the languages listed.
// Danish uses "Note" and the verb "Scan". German and Dutch use "Barcode".
// "Manual" (es, ca, pt-BR) and "session" (ca, fr, da, sv) are the native words.
// The trophy grades "Bronze" (ca, da, de, fr, pt-BR), "Gold" (de) and "Silver" (sv) are too.
const COGNATES = {
  'pt-BR': ['format.kind_digital', 'playlog.source_manual', 'trophy.bronze'],
  es: ['format.kind_digital', 'playlog.source_manual'],
  ca: ['copy.format', 'format.kind_digital', 'playlog.source_manual', 'playlog.sessions.other', 'trophy.bronze'],
  cs: ['copy.region', 'settings.export'],
  da: ['action.scan', 'common.person', 'common.version', 'copy.format', 'copy.note', 'copy.platform', 'copy.region', 'filter.genre', 'filter.status_label', 'format.kind_digital', 'game.franchise', 'game.platform', 'scan.scan_shelf', 'sort.franchise', 'playlog.sessions.one', 'trophy.bronze'],
  de: ['common.optional', 'common.person', 'common.version', 'copy.edition', 'copy.format', 'copy.region', 'dialog.name', 'filter.genre', 'filter.status_label', 'format.kind_digital', 'game.barcode', 'game.barcode_label', 'game.franchise', 'game.genres', 'scan.barcode', 'settings.export', 'sort.franchise', 'trophy.gold', 'trophy.bronze'],
  fr: ['common.version', 'copy.format', 'editor.sections', 'filter.genre', 'game.franchise', 'game.genres', 'sort.franchise', 'playlog.sessions.one', 'playlog.sessions.other', 'trophy.bronze'],
  it: ['dialog.area', 'game.franchise', 'shelves.area', 'sort.franchise'],
  nb: ['common.person', 'copy.format', 'copy.region', 'filter.status_label', 'format.kind_digital', 'game.franchise', 'sort.franchise'],
  nl: ['copy.platform', 'filter.genre', 'filter.status_label', 'game.barcode', 'game.barcode_label', 'game.franchise', 'game.genres', 'game.platform', 'scan.barcode', 'sort.franchise'],
  pl: ['copy.format', 'copy.region'],
  sv: ['common.person', 'common.version', 'copy.format', 'copy.region', 'filter.genre', 'filter.status_label', 'format.kind_digital', 'game.franchise', 'settings.export', 'sort.franchise', 'playlog.sessions.one', 'trophy.silver'],
};

const tokens = (s) => [...new Set(String(s).match(/\{\w+\}/g) ?? [])].sort();

describe.each(OTHER)('locale %s', (lang) => {
  const table = LOCALES[lang];

  it('has every English key and no extra key except plural forms', () => {
    expect(Object.keys(EN).filter((k) => !(k in table))).toEqual([]);
    const extra = Object.keys(table).filter((k) => !(k in EN));
    const bad = extra.filter((k) => {
      const m = k.match(PLURAL);
      return !m || EN[`${m[1]}.other`] === undefined;
    });
    expect(bad).toEqual([]);
  });

  it('keeps the placeholder tokens', () => {
    for (const key of Object.keys(table)) {
      const m = key.match(PLURAL);
      const source = EN[key] ?? (m ? EN[`${m[1]}.other`] : undefined);
      expect(tokens(table[key]), `${lang} ${key}`).toEqual(tokens(source));
    }
  });

  it('has no value that is the same as English', () => {
    const allowed = new Set([...IDENTICAL, ...(COGNATES[lang] ?? [])]);
    const leaks = Object.keys(EN).filter((k) => table[k] === EN[k] && !allowed.has(k));
    expect(leaks).toEqual([]);
  });

  it('has every plural category that the language uses', () => {
    const cats = new Intl.PluralRules(lang).resolvedOptions().pluralCategories;
    const bases = new Set(Object.keys(EN).map((k) => k.match(PLURAL)?.[1]).filter(Boolean));
    const missing = [];
    for (const base of bases) for (const c of cats) if (table[`${base}.${c}`] === undefined) missing.push(`${base}.${c}`);
    expect(missing).toEqual([]);
  });
});

describe('key usage', () => {
  const rel = 'custom_components/home_keeper_games/frontend/src';
  const dir = existsSync(resolve(process.cwd(), rel)) ? resolve(process.cwd(), rel) : resolve(process.cwd(), 'src');
  const SRC = readdirSync(dir)
    .filter((f) => f.endsWith('.ts'))
    .map((f) => readFileSync(`${dir}/${f}`, 'utf8'))
    .join('\n');
  const literal = (fn) => [...SRC.matchAll(new RegExp(`\\b${fn}\\(\\s*'([^']+)'`, 'g'))].map((m) => m[1]);
  const T_KEYS = new Set(literal('t'));
  const TN_KEYS = new Set(literal('tn'));
  // A dynamic key: t(`prefix.${x}`). Each key with that prefix counts as used.
  const DYN = [...new Set([...SRC.matchAll(/\btn?\(\s*`([^`$]*)\$\{/g)].map((m) => m[1]))];

  it('every literal t() key is in English', () => {
    expect([...T_KEYS].filter((k) => EN[k] === undefined)).toEqual([]);
  });

  it('every literal tn() key has an English .one and .other', () => {
    expect([...TN_KEYS].filter((k) => EN[`${k}.other`] === undefined || EN[`${k}.one`] === undefined)).toEqual([]);
  });

  it('every English key is used', () => {
    const used = (key) => {
      const base = key.match(PLURAL)?.[1];
      if (T_KEYS.has(key) || (base && TN_KEYS.has(base))) return true;
      return DYN.some((p) => p.includes('.') && key.startsWith(p));
    };
    expect(Object.keys(EN).filter((k) => !used(k))).toEqual([]);
  });

  it('every dynamic prefix has keys', () => {
    for (const p of DYN.filter((x) => x.includes('.'))) {
      expect(Object.keys(EN).some((k) => k.startsWith(p)), p).toBe(true);
    }
  });
});
