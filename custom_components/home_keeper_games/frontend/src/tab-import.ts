// The Import dialog: person, shelf, file, dry run preview, import.

import { formatNumber, t, tn } from './i18n';
import { button, ICONS, personOptions, shelfOptions } from './markup';
import type { ViewCtx } from './tab-types';
import type { ImportRow } from './types';
import { escapeHTML } from './utils';

/** The preview rows: the count keys of `import_csv` and their labels. */
export const PREVIEW_KEYS = ['backlog', 'playing', 'completed', 'abandoned', 'wishlist', 'copies', 'games_updated', 'copies_updated', 'tags', 'errors'] as const;

/** The match counts that show as pills. */
export const MATCH_KEYS = ['existing', 'new', 'title_match'] as const;

/** The result of 1 row: the error, the changes of an update, or the match. */
function rowResult(row: ImportRow): string {
  if (row.message || !row.changes?.length) return escapeHTML(row.message || t(`import.action_${row.action}`));
  return row.changes
    .map((c) => `<div class="hkl-change"><b>${escapeHTML(c.field)}</b>: ${escapeHTML(c.old || '–')} → ${escapeHTML(c.new || '–')}</div>`)
    .join('');
}

/** The Import dialog markup. */
export function renderImport(ctx: ViewCtx): string {
  const s = ctx.ui.import;
  const person = s.personId ?? ctx.me;
  const personName = ctx.idx.person.get(person ?? '')?.name ?? '';
  const counts = s.summary?.counts ?? {};
  const preview = s.summary
    ? `<span class="hkl-eyebrow">${escapeHTML(s.done ? t('import.result') : t('import.preview'))}</span>
      ${s.done ? '' : `<p class="hkl-note info" data-k="import-check">${escapeHTML(t('import.check'))}</p>`}
      <div class="hkl-tablewrap"><table class="hkl-table">
        <thead><tr><th>${escapeHTML(t('import.col_result', { name: personName }))}</th><th class="num">${escapeHTML(t('import.col_rows'))}</th></tr></thead>
        <tbody>${PREVIEW_KEYS.filter((k) => counts[k]).map((k) => `<tr><td>${escapeHTML(t(`import.row_${k}`))}</td><td class="num">${formatNumber(counts[k])}</td></tr>`).join('') || `<tr><td colspan="2" class="hkl-muted">${escapeHTML(t('import.no_changes'))}</td></tr>`}</tbody>
      </table></div>
      <div class="hkl-chips">${MATCH_KEYS.map((k) => `<span class="hkl-chip">${escapeHTML(t(`import.match_${k}`, { n: formatNumber(counts[k] ?? 0) }))}</span>`).join('')}</div>
      ${s.summary.rows.length ? `<details class="hkl-details" data-k="import-rows"${s.updateExisting ? ' open' : ''}><summary data-k="import-rows-toggle">${escapeHTML(tn('import.rows_shown', s.summary.rows.length))}</summary><div class="hkl-tablewrap"><table class="hkl-table small"><tbody>${s.summary.rows.map((r) => `<tr class="${r.action === 'error' ? 'err' : ''}"><td>${escapeHTML(r.line)}</td><td>${escapeHTML(r.title || r.barcode || '')}</td><td>${rowResult(r)}</td></tr>`).join('')}</tbody></table></div></details>` : ''}
      ${s.summary.truncated ? `<p class="hkl-muted small" data-k="import-truncated">${escapeHTML(t('import.truncated'))}</p>` : ''}`
    : '';
  const file = s.fileName
    ? `<div class="hkl-file"><span>${escapeHTML(s.fileName)} · ${escapeHTML(tn('import.rows', s.rowCount))}</span>${button(escapeHTML(t('import.change_file')), 'import-pick', 'text', 'data-k="import-change"')}</div>`
    : `<div class="hkl-file empty"><span class="hkl-muted">${escapeHTML(t('import.file_hint'))}</span>${button(escapeHTML(t('import.choose_file')), 'import-pick', 'tonal', 'data-k="import-pick"')}</div>`;
  const total = counts.rows ?? s.rowCount;
  const go = s.done
    ? button(escapeHTML(t('action.close')), 'import-close', 'primary', 'data-k="import-done"')
    : `<button class="hkl-btn primary" data-act="import-run" data-k="import-run"${!s.summary || s.busy ? ' disabled' : ''}>${escapeHTML(tn('import.import_rows', total))}</button>`;
  return `<div class="hkl-scrim" data-act="import-close-scrim">
    <section class="hkl-dialog wide" role="dialog" aria-modal="true" aria-labelledby="hkl-import-title">
      <div class="hkl-dlg-head"><h2 id="hkl-import-title">${escapeHTML(t('import.title'))}</h2><button class="hkl-iconbtn" data-act="import-close" data-k="import-x" aria-label="${escapeHTML(t('action.close'))}">${ICONS.close}</button></div>
      <div class="hkl-fields">
        <label class="hkl-field">${escapeHTML(t('common.person'))}<select data-chg="import" data-key="personId" data-k="im-person">${personOptions(ctx.lib, person)}</select></label>
        <label class="hkl-field">${escapeHTML(t('import.shelf'))}<select data-chg="import" data-key="shelfId" data-k="im-shelf">${shelfOptions(ctx.lib, s.shelfId)}</select></label>
      </div>
      ${file}
      <input type="file" accept=".csv,text/csv" data-chg="import-file" data-k="im-file" hidden />
      ${s.busy ? `<div class="hkl-muted">${escapeHTML(t('import.working'))}</div>` : ''}
      ${s.error ? `<div class="hkl-error" role="alert">${escapeHTML(s.error)}</div>` : ''}
      ${preview}
      <label class="hkl-check"><input type="checkbox" data-chg="import" data-key="importReview" data-k="im-notes"${s.importReview ? ' checked' : ''} />${escapeHTML(t('import.review'))}</label>
      <label class="hkl-check"><input type="checkbox" data-chg="import" data-key="replaceProgress" data-k="im-replace"${s.replaceProgress ? ' checked' : ''} />${escapeHTML(t('import.replace', { name: personName }))}</label>
      <label class="hkl-check"><input type="checkbox" data-chg="import" data-key="updateExisting" data-k="im-update"${s.updateExisting ? ' checked' : ''} />${escapeHTML(t('import.update'))}</label>
      <div class="hkl-dlg-actions">${s.done ? '' : button(escapeHTML(s.summary ? t('import.discard') : t('action.cancel')), 'import-close', s.summary ? 'outline' : 'text', 'data-k="import-cancel"')}${go}</div>
    </section>
  </div>`;
}
