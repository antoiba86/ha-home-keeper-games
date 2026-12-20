// A menu with an icon for each item, on top of a hidden `<select>`. A browser shows
// no icon in the list of a `<select>`. The `<select>` keeps the value, so a form and
// a `change` listener read it as before. The box is a select-only combobox: the focus
// stays on it, and `aria-activedescendant` names the active item of the list.

import { consoleIcon } from './console-icons';
import { escapeHTML } from './utils';

/** An item of the menu: the value, the label and, with no icon, `icon: false`. */
export interface PickItem {
  value: string;
  label: string;
  icon?: boolean;
}

/** A group with its heading. An empty heading shows no heading. */
export interface PickGroup {
  label: string;
  items: PickItem[];
}

const TYPE_MS = 600;

function face(value: string, label: string): string {
  return `${value ? consoleIcon(value) : ''}<span>${escapeHTML(label)}</span>`;
}

/**
 * The markup of a menu. *key* is the `data-k` of the `<select>`, and the box has
 * `<key>-btn`. *attrs* are the attributes of the `<select>`, such as its name.
 */
export function picker(key: string, attrs: string, label: string, groups: PickGroup[], selected: string, cls = ''): string {
  const items = groups.flatMap((g) => g.items);
  const now = items.find((i) => i.value === selected) ?? items[0];
  const option = (i: PickItem) => `<option value="${escapeHTML(i.value)}"${i === now ? ' selected' : ''}>${escapeHTML(i.label)}</option>`;
  const body = groups
    .map((g) => (g.label ? `<optgroup label="${escapeHTML(g.label)}">${g.items.map(option).join('')}</optgroup>` : g.items.map(option).join('')))
    .join('');
  return `<div class="hkl-pick${cls ? ` ${cls}` : ''}"><select ${attrs} data-k="${key}" hidden>${body}</select><div class="hkl-pick-box" role="combobox" tabindex="0" aria-haspopup="listbox" aria-expanded="false" aria-controls="${key}-list" aria-label="${escapeHTML(label)}" data-k="${key}-btn">${face(now.value, now.label)}</div></div>`;
}

const boxOf = (pick: Element) => pick.querySelector<HTMLElement>('.hkl-pick-box')!;
const selectOf = (pick: Element) => pick.querySelector('select')!;
const listOf = (pick: Element) => pick.querySelector<HTMLElement>('.hkl-pick-list');
const itemsOf = (pick: Element) => [...pick.querySelectorAll<HTMLElement>('[role="option"]')];

function activate(pick: Element, item: HTMLElement | undefined): void {
  if (!item) return;
  for (const i of itemsOf(pick)) i.classList.toggle('active', i === item);
  boxOf(pick).setAttribute('aria-activedescendant', item.id);
  item.scrollIntoView?.({ block: 'nearest' });
  // Show the heading over the first item too.
  if (item === itemsOf(pick)[0]) listOf(pick)!.scrollTop = 0;
}

function open(pick: Element): void {
  const select = selectOf(pick);
  const box = boxOf(pick);
  const id = box.getAttribute('aria-controls')!;
  let n = 0;
  const item = (o: HTMLOptionElement) =>
    `<div role="option" id="${id}-${n++}" class="hkl-pick-item" data-value="${escapeHTML(o.value)}" aria-selected="${o.selected}">${face(o.value, o.label)}</div>`;
  const html = [...select.children]
    .map((c) =>
      c instanceof HTMLOptGroupElement
        ? `<div role="group" aria-label="${escapeHTML(c.label)}"><div class="hkl-pick-head" aria-hidden="true">${escapeHTML(c.label)}</div>${[...c.children].map((o) => item(o as HTMLOptionElement)).join('')}</div>`
        : item(c as HTMLOptionElement),
    )
    .join('');
  box.insertAdjacentHTML('afterend', `<div class="hkl-pick-list" role="listbox" tabindex="-1" id="${id}" aria-label="${escapeHTML(box.getAttribute('aria-label') ?? '')}">${html}</div>`);
  box.setAttribute('aria-expanded', 'true');
  box.focus();
  const items = itemsOf(pick);
  activate(pick, items.find((i) => i.getAttribute('aria-selected') === 'true') ?? items[0]);
}

function close(pick: Element): void {
  listOf(pick)?.remove();
  const box = boxOf(pick);
  box.setAttribute('aria-expanded', 'false');
  box.removeAttribute('aria-activedescendant');
}

/**
 * Close the list and keep the focus on the box. A click puts the focus in the list, and
 * Chrome sends `focusout` while it removes a list with the focus. The listener would then
 * remove the list a 2nd time, which throws. So move the focus before the list goes.
 */
function leave(pick: Element): void {
  boxOf(pick).focus();
  close(pick);
}

function choose(pick: Element, item: HTMLElement | undefined): void {
  const select = selectOf(pick);
  const value = item?.dataset.value ?? select.value;
  const box = boxOf(pick);
  leave(pick);
  if (value === select.value) return;
  select.value = value;
  box.innerHTML = face(value, select.selectedOptions[0].label);
  // The listener can render the view again, so this is the last step.
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

/** Listen on *root* for each menu in it. Call it before the other key listeners. */
export function wirePickers(root: ShadowRoot): void {
  let typed = '';
  let typedAt = 0;
  const pickOf = (ev: Event) => (ev.target as Element | null)?.closest?.('.hkl-pick') ?? null;

  root.addEventListener('click', (ev) => {
    const pick = pickOf(ev);
    if (!pick) return;
    const target = ev.target as Element;
    const item = target.closest<HTMLElement>('[role="option"]');
    if (item) choose(pick, item);
    else if (target.closest('.hkl-pick-box')) (listOf(pick) ? leave : open)(pick);
  });

  root.addEventListener('focusout', (ev) => {
    const pick = pickOf(ev);
    if (pick && listOf(pick) && !pick.contains((ev as FocusEvent).relatedTarget as Node | null)) close(pick);
  });

  root.addEventListener('keydown', (e) => {
    const ev = e as KeyboardEvent;
    const pick = pickOf(ev);
    if (!pick || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const handled = () => {
      ev.preventDefault();
      // Escape closes the menu, and not the dialog round it.
      ev.stopImmediatePropagation();
    };
    if (!listOf(pick)) {
      if (['Enter', ' ', 'ArrowDown', 'ArrowUp'].includes(ev.key)) {
        handled();
        open(pick);
      }
      return;
    }
    const items = itemsOf(pick);
    const at = items.findIndex((i) => i.classList.contains('active'));
    const searching = Date.now() - typedAt < TYPE_MS;
    if (ev.key === 'Escape') {
      handled();
      leave(pick);
    } else if (ev.key === 'Enter' || (ev.key === ' ' && !searching)) {
      handled();
      choose(pick, items[at]);
    } else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      handled();
      activate(pick, items[ev.key === 'ArrowDown' ? at + 1 : at - 1]);
    } else if (ev.key === 'Home' || ev.key === 'End') {
      handled();
      activate(pick, items[ev.key === 'Home' ? 0 : items.length - 1]);
    } else if (ev.key.length === 1) {
      handled();
      typed = (searching ? typed : '') + ev.key.toLowerCase();
      typedAt = Date.now();
      activate(pick, items.find((i) => i.textContent!.trim().toLowerCase().startsWith(typed)));
    }
  });
}
