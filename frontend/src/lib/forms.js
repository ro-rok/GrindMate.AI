// Local-only forms: validate, confirm, transmit nothing. Works on site pages and app routes.
import { $, $$ } from './ui.js';
const emailOk = (v) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v);
const rules = {
  email: (v) => (!v ? 'Enter your email address.' : !emailOk(v) ? 'That email looks incomplete. Check for an @ and a domain.' : ''),
  password: (v, f) => (!v ? 'Enter a password.' : f.dataset.form !== 'login' && v.length < 8 ? 'Use at least 8 characters.' : ''),
  confirm: (v, f) => (!v ? 'Type the password again.' : v !== f.elements.password.value ? 'The passwords don’t match.' : ''),
  answer: (v, f) => (f.elements.question?.value && !v.trim() ? 'Add an answer, or clear the security question.' : f.dataset.form === 'forgot2' && !v.trim() ? 'Enter your security answer.' : ''),
  name: (v) => (!v.trim() ? 'Enter your name.' : ''),
  message: (v) => (v.trim().length < 10 ? 'Write at least 10 characters so we know what you mean.' : ''),
  byok: (v) => (!v.trim() ? 'Paste a key first.' : !/^gsk_[\w-]{6,}$/.test(v.trim()) ? 'Groq keys start with gsk_. Check what you pasted.' : '')
};
export function setErr(input, msg) {
  const id = (input.getAttribute('aria-describedby') || '').split(' ').find((x) => x.endsWith('-err')); const el = id && document.getElementById(id);
  if (msg) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
  if (el) { el.textContent = msg || ''; el.hidden = !msg; } return !msg;
}
/* <form data-form="signup|login|forgot1|forgot2|support|byok">; errors in #<id>-err via aria-describedby;
   [data-form-ok] sibling success block; onSuccess(kind, form) may return true to skip the default swap. */
export function bindForms(root, practice, { onSuccess } = {}) {
  $$('[data-form]', root).forEach((form) => {
    const q = form.elements.question, af = $('[data-answer-field]', form);
    if (q && af) { const s = () => { af.hidden = !q.value; if (!q.value) setErr(form.elements.answer, ''); }; q.addEventListener('change', s); s(); }
    $$('[data-pass-toggle]', form).forEach((b) => b.addEventListener('click', () => { const i = document.getElementById(b.getAttribute('aria-controls')); const show = i.type === 'password'; i.type = show ? 'text' : 'password'; b.setAttribute('aria-pressed', String(show)); b.textContent = show ? 'Hide' : 'Show'; }));
    form.addEventListener('input', (e) => { if (e.target.getAttribute('aria-invalid') === 'true') setErr(e.target, rules[e.target.name]?.(e.target.value, form) || ''); });
    form.addEventListener('submit', (e) => {
      e.preventDefault(); let first = null;
      for (const [n, rule] of Object.entries(rules)) { const i = form.elements[n]; if (!i || i.closest('[hidden]')) continue; if (!setErr(i, rule(i.value, form)) && !first) first = i; }
      if (first) { first.focus(); return; }
      const kind = form.dataset.form;
      if (kind === 'signup' || kind === 'login') { practice.store.set('signedIn', true); practice.store.set('userEmail', form.elements.email.value.trim()); }
      if (onSuccess?.(kind, form) === true) return;
      if (kind === 'forgot1') { form.hidden = true; const f2 = $('[data-form="forgot2"]', root); f2.hidden = false; step(root, 2); ($('[tabindex="-1"]', f2) || f2.elements[0]).focus(); return; }
      if (kind === 'forgot2') step(root, 3);
      form.hidden = true; const ok = $(`[data-form-ok="${kind}"]`, root) || $('[data-form-ok]', root); if (ok) { ok.hidden = false; ok.tabIndex = -1; ok.focus(); }
    });
  });
  $$('[data-form-again]', root).forEach((b) => b.addEventListener('click', () => { const ok = b.closest('[data-form-ok]'); ok.hidden = true; const f = $(`[data-form="${ok.dataset.formOk || 'support'}"]`, root); f.reset(); f.hidden = false; f.elements[0].focus(); }));
}
const step = (root, n) => $$('[data-step]', root).forEach((s) => { const i = Number(s.dataset.step); s.classList.toggle('is-done', i < n); if (i === n) s.setAttribute('aria-current', 'step'); else s.removeAttribute('aria-current'); });
