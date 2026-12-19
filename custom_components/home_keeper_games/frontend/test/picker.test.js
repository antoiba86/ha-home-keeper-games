import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { consoleIcon } from '../src/console-icons.ts';
import { picker, wirePickers } from '../src/picker.ts';
import { PLATFORMS } from '../src/utils.ts';

const GROUPS = [
  { label: '', items: [{ value: '', label: 'Any' }] },
  { label: 'Mine', items: [{ value: 'wii', label: 'Wii' }] },
  {
    label: 'Sony <b>',
    items: [
      { value: 'ps5', label: 'PS5' },
      { value: 'ps4', label: 'PS4' },
      { value: 'psp', label: 'PSP' },
    ],
  },
];

let host;
let root;
let changed;
let later;

const $ = (sel) => root.querySelector(sel);
const $$ = (sel) => [...root.querySelectorAll(sel)];
const box = () => $('[data-k="p-btn"]');
const isOpen = () => Boolean($('[role="listbox"]'));
const active = () => $('.hkl-pick-item.active')?.textContent;

function key(k, opts = {}) {
  const ev = new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true, ...opts });
  box().dispatchEvent(ev);
  return ev;
}

beforeEach(() => {
  host = document.createElement('div');
  root = host.attachShadow({ mode: 'open' });
  document.body.appendChild(host);
  wirePickers(root);
  changed = vi.fn();
  later = vi.fn();
  root.addEventListener('change', (ev) => changed(ev.target.value));
  root.addEventListener('keydown', (ev) => later(ev.key));
  root.innerHTML = `<form>${picker('p', 'name="platform"', 'Platform', GROUPS, 'wii')}</form><button id="next">Next</button>`;
});

afterEach(() => {
  host.remove();
  vi.useRealTimers();
});

describe('picker', () => {
  it('keeps the value in a hidden select, and shows the icon and the label', () => {
    expect($('select').hidden).toBe(true);
    expect(new FormData($('form')).get('platform')).toBe('wii');
    expect(box().textContent).toBe('Wii');
    expect(box().querySelectorAll('svg')).toHaveLength(1);
    expect(box().getAttribute('aria-label')).toBe('Platform');
    expect(isOpen()).toBe(false);
  });

  it('takes the first item for an unknown value', () => {
    root.innerHTML = picker('p', '', 'Platform', GROUPS, 'nope');
    expect($('select').value).toBe('');
    expect(box().textContent).toBe('Any');
    expect(box().querySelector('svg')).toBeNull();
  });

  it('opens on a click with the groups, and closes on the next click', () => {
    box().click();
    expect(box().getAttribute('aria-expanded')).toBe('true');
    expect($$('.hkl-pick-head').map((h) => h.textContent)).toEqual(['Mine', 'Sony <b>']);
    expect($$('[role="option"]').map((o) => o.textContent)).toEqual(['Any', 'Wii', 'PS5', 'PS4', 'PSP']);
    expect($$('[aria-selected="true"]').map((o) => o.textContent)).toEqual(['Wii']);
    expect(box().getAttribute('aria-activedescendant')).toBe($('.hkl-pick-item.active').id);
    expect(active()).toBe('Wii');
    box().click();
    expect(isOpen()).toBe(false);
    expect(box().getAttribute('aria-expanded')).toBe('false');
    expect(box().hasAttribute('aria-activedescendant')).toBe(false);
  });

  it('selects an item with a click and fires change 1 time', () => {
    box().click();
    $('[data-value="ps4"]').click();
    expect(changed.mock.calls).toEqual([['ps4']]);
    expect(new FormData($('form')).get('platform')).toBe('ps4');
    expect(box().textContent).toBe('PS4');
    expect(isOpen()).toBe(false);
    expect(root.activeElement).toBe(box());
    box().click();
    $('[data-value="ps4"]').click();
    expect(changed).toHaveBeenCalledTimes(1);
  });

  it('moves the focus out of the list before it removes the list', () => {
    box().click();
    const list = $('[role="listbox"]');
    list.focus();
    const inList = vi.fn();
    const remove = list.remove.bind(list);
    list.remove = () => {
      inList(list.contains(root.activeElement));
      remove();
    };
    $('[data-value="ps4"]').click();
    expect(inList.mock.calls).toEqual([[false]]);
    expect($('select').value).toBe('ps4');
  });

  it('works with the keys alone', () => {
    for (const k of ['Enter', ' ', 'ArrowDown', 'ArrowUp']) {
      expect(key(k).defaultPrevented).toBe(true);
      expect(isOpen()).toBe(true);
      key('Escape');
      expect(isOpen()).toBe(false);
    }
    key('Enter');
    key('ArrowDown');
    expect(active()).toBe('PS5');
    key('ArrowUp');
    key('ArrowUp');
    expect(active()).toBe('Any');
    key('ArrowUp');
    expect(active()).toBe('Any');
    key('End');
    expect(active()).toBe('PSP');
    key('ArrowDown');
    expect(active()).toBe('PSP');
    $('[role="listbox"]').scrollTop = 50;
    key('Home');
    expect(active()).toBe('Any');
    expect($('[role="listbox"]').scrollTop).toBe(0);
    key('End');
    key('Enter');
    expect(changed.mock.calls).toEqual([['psp']]);
  });

  it('finds an item by its first letters', () => {
    vi.useFakeTimers({ now: 10_000 });
    key('Enter');
    for (const k of 'ps4') key(k);
    expect(active()).toBe('PS4');
    vi.advanceTimersByTime(1000);
    key('W');
    expect(active()).toBe('Wii');
    key('z');
    expect(active()).toBe('Wii');
    vi.advanceTimersByTime(1000);
    key(' ');
    expect(isOpen()).toBe(false);
  });

  it('keeps Escape for itself only while it is open', () => {
    key('Enter');
    key('Escape');
    expect(later).not.toHaveBeenCalled();
    key('Escape');
    expect(later.mock.calls).toEqual([['Escape']]);
    expect(changed).not.toHaveBeenCalled();
  });

  it('leaves other keys and shortcuts alone', () => {
    expect(key('a').defaultPrevented).toBe(false);
    key('Enter');
    expect(key('a', { ctrlKey: true }).defaultPrevented).toBe(false);
    expect(key('Tab').defaultPrevented).toBe(false);
    expect(isOpen()).toBe(true);
  });

  it('closes when the focus goes to another control', () => {
    box().click();
    $('[role="listbox"]').focus();
    expect(isOpen()).toBe(true);
    $('#next').focus();
    expect(isOpen()).toBe(false);
  });
});

describe('consoleIcon', () => {
  it('has a different icon for each platform, and the icon of other for an unknown one', () => {
    const icons = PLATFORMS.map((p) => consoleIcon(p));
    expect(new Set(icons).size).toBe(PLATFORMS.length);
    expect(icons.every((i) => i.startsWith('<svg') && i.includes('aria-hidden="true"'))).toBe(true);
    expect(consoleIcon('atari_2600')).toBe(consoleIcon('other'));
    expect(consoleIcon('ps5', 15)).toContain('width="15"');
  });
});
