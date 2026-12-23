// Headless UI helpers: escape, live region, tabs, dialogs, theme.
import { toggleTheme } from './env.js';
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

let live;
export function announce(msg) {
  if (!live) { live = document.createElement('div'); live.className = 'k-sr'; live.setAttribute('role', 'status'); live.setAttribute('aria-live', 'polite'); document.body.append(live); }
  live.textContent = ''; requestAnimationFrame(() => { live.textContent = msg; });
}
let toastTimer;
export function toast(msg) {
  let t = $('.k-toast');
  if (!t) { t = document.createElement('div'); t.className = 'k-toast'; t.setAttribute('aria-hidden', 'true'); document.body.append(t); }
  t.textContent = msg; t.classList.add('is-on'); announce(msg);
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('is-on'), 3600);
}
export const reduced = () => document.documentElement.dataset.motion === 'reduced' || matchMedia('(prefers-reduced-motion: reduce)').matches;

// role=tablist: arrows, Home/End, roving tabindex. onChange(key, tabEl)
export function bindTabs(list, onChange) {
  if (!list) return;
  const tabs = $$('[role="tab"]', list);
  const select = (tab, focus) => {
    tabs.forEach((t) => { const on = t === tab; t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1; const p = document.getElementById(t.getAttribute('aria-controls')); if (p) p.hidden = !on; });
    if (focus) tab.focus();
    onChange?.(tab.dataset.tab, tab);
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => select(t));
    t.addEventListener('keydown', (e) => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (d) { e.preventDefault(); select(tabs[(i + d + tabs.length) % tabs.length], true); }
      if (e.key === 'Home') { e.preventDefault(); select(tabs[0], true); }
      if (e.key === 'End') { e.preventDefault(); select(tabs[tabs.length - 1], true); }
    });
  });
  return { select: (key) => { const t = tabs.find((x) => x.dataset.tab === key); if (t) select(t); } };
}
// role=radiogroup built from buttons
export function bindRadios(group, onChange) {
  if (!group) return;
  const items = $$('[role="radio"]', group);
  const pick = (el, focus) => { items.forEach((x) => { const on = x === el; x.setAttribute('aria-checked', String(on)); x.tabIndex = on ? 0 : -1; }); if (focus) el.focus(); onChange(el.dataset.value, el); };
  items.forEach((el, i) => {
    el.addEventListener('click', () => pick(el));
    el.addEventListener('keydown', (e) => { const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (d) { e.preventDefault(); pick(items[(i + d + items.length) % items.length], true); } });
  });
}

// Native <dialog>; focus returns to the opener, or to opts.returnTo().
export function openDialog(dialog, { opener = document.activeElement, initial, onClose, returnTo } = {}) {
  if (!dialog || dialog.open) return;
  dialog.showModal();
  if (initial) $(initial, dialog)?.focus();
  const outside = (e) => { if (e.target === dialog) dialog.close('dismiss'); };
  dialog.addEventListener('click', outside);
  dialog.addEventListener('close', () => {
    dialog.removeEventListener('click', outside);
    const v = dialog.returnValue; dialog.returnValue = '';
    const target = returnTo?.(v) ?? opener;
    if (target?.isConnected) target.focus({ preventScroll: true });
    onClose?.(v);
  }, { once: true });
}
document.addEventListener('click', (e) => {
  const c = e.target.closest?.('[data-dialog-close]');
  if (c) c.closest('dialog')?.close(c.value || 'dismiss');
});

export function bindTheme(onChange) {
  const sync = () => { const light = document.documentElement.dataset.theme === 'light'; $$('[data-theme-toggle]').forEach((b) => b.setAttribute('aria-label', light ? 'Switch to dark theme' : 'Switch to light theme')); };
  document.addEventListener('click', (e) => { if (e.target.closest('[data-theme-toggle]')) { toggleTheme(); sync(); onChange?.(document.documentElement.dataset.theme); } });
  sync(); return sync;
}

