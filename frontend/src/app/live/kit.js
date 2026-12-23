// Small pieces the newer screens share: form fields, section links, safe buttons.
import { $, $$, esc, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { loginLink } from './page.js';

export const E = encodeURIComponent;
export const need = () => { if (!api.user()) throw new api.ApiError(401, 'Log in to see this.'); };

/** Runs one action for a button: no double clicks, and a plain reason if it fails. */
export async function hard(button, fn) {
  if (button?.classList.contains('is-busy')) return;
  button?.classList.add('is-busy'); button?.setAttribute('aria-disabled', 'true');
  try { await fn(); } catch (e) {
    if (e.status === 401) { toast('Log in to do this.'); location.href = loginLink(location.hash.slice(1)); } else toast(e.message);
  } finally { button?.classList.remove('is-busy'); button?.removeAttribute('aria-disabled'); }
}

/** Submit handling for every form on the screen that has data-f="name". The handler gets its values. */
export function forms(root, handlers) {
  const host = root.firstElementChild || root; // replaced with each screen, so listeners never pile up
  const on = (e) => {
    const form = e.target.closest('form[data-f]'); if (!form) return;
    e.preventDefault(); const run = handlers[form.dataset.f]; if (!run) return;
    const missing = $$('[required]', form).find((x) => !x.value.trim());
    if (missing) { missing.setAttribute('aria-invalid', 'true'); missing.focus(); toast(`${missing.labels?.[0]?.textContent || 'That field'} is needed.`); return; }
    $$('[aria-invalid]', form).forEach((x) => x.removeAttribute('aria-invalid'));
    hard(e.submitter || $('[type=submit]', form), () => run(Object.fromEntries(new FormData(form)), form, e.submitter));
  };
  host.addEventListener('submit', on);
}

export const day = (iso) => {
  if (!iso) return '';
  const d = new Date(String(iso).length === 10 ? `${iso}T00:00:00` : iso);
  return Number.isNaN(+d) ? '' : d.toLocaleDateString('en', { day: 'numeric', month: 'short', ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: 'numeric' }) });
};
export const stamp = (iso) => { const d = new Date(iso); return Number.isNaN(+d) ? '' : d.toLocaleString('en', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }); };
export const span = (s) => (s < 60 ? `${Math.max(0, Math.round(s))} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`);

export const sub = (items, on) => `<nav class="sub" aria-label="In this section"><ul>${items.map(([path, label]) => `<li><a href="#/${path}"${path === on ? ' aria-current="page"' : ''}>${label}</a></li>`).join('')}</ul></nav>`;
export const head = (title, lead, acts = '') => `<div class="ph"><div><h1>${esc(title)}</h1>${lead ? `<p>${lead}</p>` : ''}</div>${acts}</div>`;

export const field = (id, label, control, hint = '') => `<div class="fld"><label for="${id}">${label}</label>${control}${hint ? `<p class="small muted" id="${id}-h">${hint}</p>` : ''}</div>`;
export const input = (id, name, label, { value = '', max = 200, type = 'text', required = false, hint = '', extra = '' } = {}) =>
  field(id, label, `<input class="inp" id="${id}" name="${name}" type="${type}" maxlength="${max}" value="${esc(value)}" autocomplete="off"${required ? ' required' : ''}${hint ? ` aria-describedby="${id}-h"` : ''} ${extra}>`, hint);
export const area = (id, name, label, { value = '', max = 2000, rows = 3, required = false, hint = '', mono = false } = {}) =>
  field(id, label, `<textarea class="inp${mono ? ' mono' : ''}" id="${id}" name="${name}" rows="${rows}" maxlength="${max}"${required ? ' required' : ''}${mono ? ' spellcheck="false" autocapitalize="off"' : ''}${hint ? ` aria-describedby="${id}-h"` : ''}>${esc(value)}</textarea>`, hint);
export const select = (id, name, label, options, value = '', hint = '') =>
  field(id, label, `<select class="inp" id="${id}" name="${name}">${options.map(([v, t]) => `<option value="${esc(v)}"${String(v) === String(value) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`, hint);

export const empty = (title, text, acts = '') => `<div class="stx"><h2>${title}</h2><p>${text}</p>${acts ? `<div class="acts">${acts}</div>` : ''}</div>`;
export const diffText = (text, label) => (text ? `<div class="diffv" tabindex="0" role="region" aria-label="${label}"><ol>${text.split('\n').filter((l) => !/^(---|\+\+\+)/.test(l)).map((l) => {
  const t = l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : 'same';
  return `<li class="${t}"><i aria-hidden="true">${{ add: '+', del: '−', same: '' }[t]}</i><span class="k-sr">${{ add: 'Added: ', del: 'Removed: ', same: '' }[t]}</span>${esc(l.startsWith('@@') ? '…' : l.slice(1)) || ' '}</li>`;
}).join('')}</ol></div>` : '<p class="muted">No difference.</p>');

export const OUTCOME = { solved_independent: 'Solved without solution help', solved_assisted: 'Solved with help', stuck: 'Stuck', abandoned: 'Left unfinished' };
export const cap = (s) => String(s || '').toLowerCase();
export const diffTag = (d) => (d ? `<span class="cap diff-${cap(d)}">${cap(d)}</span>` : '');
