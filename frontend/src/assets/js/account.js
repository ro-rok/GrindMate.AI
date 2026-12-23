// Site pages: sign up, log in, reset, the header, and the Questions page's list.
import { $, $$, esc, toast, announce } from '../../lib/ui.js';
import { bindForms, setErr } from '../../lib/forms.js';
import * as api from './api.js';
import { QUESTIONS_10 } from './security.js';
const B = '';
const nextHash = () => { const n = new URLSearchParams(location.search).get('next') || ''; return /^\/[a-z]/i.test(n) ? n : '/dashboard'; }; // only ever a place inside the app
export function bindAccount() {
  const draw = () => { const u = api.user(), signed = `<a class="btn lg" href="${B}/app/#/profile">Profile</a><a class="btn btn-1" href="${B}/app/#/dashboard">Your route</a>`; if (!u) return; $$('.top [data-acct]').forEach((x) => { x.innerHTML = signed; }); $$('.menu-a').forEach((x) => { x.innerHTML = `<button class="btn" type="button" data-out>Log out</button><a class="btn btn-1" href="${B}/app/#/dashboard">Your route</a>`; }); };
  draw(); api.onSession((u) => (u ? draw() : null)); if (api.user()) api.auth.validate().catch(() => {});
  document.addEventListener('click', async (e) => { if (e.target.closest?.('[data-out]')) { try { await api.auth.signOut(); } catch {} location.href = `${B}/login/`; } });
  const q = $('form[data-form=signup] [name=question]'); if (q) q.innerHTML = `<option value="">Choose a question</option>${QUESTIONS_10.map((t, i) => `<option value="${i + 1}">${esc(t)}</option>`).join('')}`;
  let email = '';
  const say = (form, msg) => { let p = $('.form-err', form); if (!p) { p = document.createElement('p'); p.className = 'err form-err'; p.setAttribute('role', 'alert'); $('[type=submit]', form).before(p); } p.textContent = msg; p.hidden = !msg; };
  const step = (n) => $$('[data-step]').forEach((s) => { const i = Number(s.dataset.step); s.classList.toggle('is-done', i < n); if (i === n) s.setAttribute('aria-current', 'step'); else s.removeAttribute('aria-current'); });
  const run = async (form, fn) => { const b = $('[type=submit]', form), t = b.textContent; if (b.classList.contains('is-busy')) return; say(form, ''); b.classList.add('is-busy'); b.setAttribute('aria-disabled', 'true'); b.textContent = 'One moment…'; announce('Sending.'); try { await fn(); } catch (e) { say(form, e.message); const bad = e.data?.errors?.[0]?.field?.split('.').pop(), i = bad && form.elements[{ new_password: 'password', security_answer: 'answer' }[bad] || bad]; (i || $('input', form)).focus(); } finally { b.classList.remove('is-busy'); b.removeAttribute('aria-disabled'); b.textContent = t; } };
  const enter = () => { location.href = `${B}/app/#${nextHash()}`; };
  const go = {
    login: (f) => run(f, async () => { try { await api.auth.signIn(f.elements.email.value.trim(), f.elements.password.value); } catch (e) { if (e.status === 401) throw Object.assign(e, { message: 'That email and password don’t match.' }); throw e; } enter(); }),
    signup: (f) => run(f, async () => { const x = f.elements; await api.auth.signUp({ email: x.email.value.trim(), password: x.password.value, questionId: x.question.value, answer: x.answer.value.trim() }); enter(); }),
    forgot1: (f) => run(f, async () => { email = f.elements.email.value.trim(); let d; try { d = await api.auth.forgotStart(email); } catch (e) { if (e.status === 404) throw Object.assign(e, { message: 'This email can’t be reset here. It may have no account, or no security question.' }); throw e; } const f2 = $('[data-form=forgot2]'); f.hidden = true; f2.hidden = false; const h = $('h2', f2); h.textContent = d.security_question; step(2); h.focus(); }),
    forgot2: (f) => run(f, async () => { try { await api.auth.forgotFinish(email, f.elements.answer.value.trim(), f.elements.password.value); } catch (e) { if (e.status === 401) { setErr(f.elements.answer, 'That answer doesn’t match.'); throw Object.assign(e, { message: 'Check the answer and try again.' }); } throw e; } step(3); f.hidden = true; const ok = $('[data-form-ok=forgot2]'); ok.hidden = false; ok.tabIndex = -1; ok.focus(); })
  };
  bindForms(document, { store: { set() {} } }, { onSuccess: (k, f) => { if (!go[k]) return false; go[k](f); return true; } });
  const list = $('.list-g .co'); if (list) companies(list);
}
// The Questions page: real companies and the first one's most asked questions, in the same layout.
async function companies(ul) {
  const right = $('.list-g [data-list]'), A = `${B}/app/#`; right.setAttribute('aria-busy', 'true');
  try {
    const all = await api.companies.list(), l = all.slice(0, 8); ul.innerHTML = l.map((c) => `<li><a href="${A}/companies/${encodeURIComponent(c.slug || c.id)}">${esc(c.name)}<span aria-hidden="true">→</span></a></li>`).join('') + (all.length > 8 ? `<li><a href="${A}/companies">All ${all.length} companies<span aria-hidden="true">→</span></a></li>` : '');
    const c = l[0]; if (!c) throw new api.ApiError(404, 'There are no companies on this server yet.'); const q = (await api.questions.page(c.slug || c.id, { timeframe: 'all_time', limit: 10 })).questions || [];
    right.innerHTML = `<h2 style="margin-bottom:18px">${esc(c.name)}</h2><ul class="qr">${q.map((x) => `<li><a href="${A}/focus/${encodeURIComponent(x.id)}"><b>${esc(x.title)}</b><span class="cap">${esc((x.difficulty || '').toLowerCase())}</span></a></li>`).join('') || '<li>No questions yet.</li>'}</ul><p style="margin-top:20px"><a class="btn" href="${A}/companies/${encodeURIComponent(c.slug || c.id)}">Open the full list</a></p>`;
  } catch (e) { right.innerHTML = `<div role="alert"><h2 style="margin-bottom:12px">The list didn’t load</h2><p>${esc(e.message)}</p></div>`; } finally { right.removeAttribute('aria-busy'); }
}
