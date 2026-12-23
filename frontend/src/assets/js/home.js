import { practice, reduced, saved } from './site.js';
import { $, $$, esc, announce } from '../../lib/ui.js';
import { ago } from '../../lib/session.js';
import { HINT_LEVELS, SIMULATED_LABEL, question } from '../../lib/data.js';
import { mountProfile } from './profile.mjs';
import { renderHint } from './hints.js';
import { momentText } from './route.js';
import { paint } from './mountain.js';
import { clouds } from './clouds.js';
const APP = '/app/', S = () => practice.get('two-sum');
clouds();

// Opening: one question, one button for the next level. The panel and the mountain show the same record.
const hero = $('[data-hero]'), next = $('[data-next]'), panel = $('[data-panel]'), idle = panel.innerHTML;
const drawHero = () => {
  const n = S().hints; paint(hero, n);
  next.disabled = n >= 6; next.textContent = !n ? 'I’m stuck, show level 1' : n < 6 ? `Show level ${n + 1}` : 'All levels shown';
  if (!n) { panel.innerHTML = idle; return; }
  const h = practice.revealed('two-sum')[n - 1];
  panel.innerHTML = `<h2><span class="sw" data-band="${h.level}" aria-hidden="true"></span>Level ${h.level}: ${h.name}</h2><p${h.level === 4 ? ' class="pseudo"' : ''}>${esc(h.text)}</p>${h.code ? `<pre>${esc(h.code)}</pre>` : ''}<p class="sim">${SIMULATED_LABEL}</p>`; panel.scrollTop = 0;
};
const drawResume = () => {
  const s = saved(); $('[data-start]').hidden = Boolean(s); const r = $('[data-resume]'), w = $('[data-resume-when]'); r.hidden = w.hidden = !s; if (!s) return;
  r.textContent = `Continue ${s.title.length > 22 ? 'your question' : s.title}`; r.href = `${APP}#/focus/${s.ref}`; w.textContent = `${s.title}: your draft was saved ${ago(s.updatedAt)}.`;
};
const reveal = () => {
  practice.begin('two-sum'); const h = practice.revealNext('two-sum'); if (!h) return; draw(); announce(`Level ${h.level}, ${h.name}. ${h.text}`);
  if (!reduced) { const r = $(`.rope[data-rope="${h.level}"]`, hero), L = r.getTotalLength(); r.animate([{ strokeDasharray: `${L} ${L}`, strokeDashoffset: L }, { strokeDasharray: `${L} ${L}`, strokeDashoffset: 0 }], { duration: 850, easing: 'cubic-bezier(.2,.7,.1,1)' }); }
};
next.addEventListener('click', () => {
  if (S().hints !== 5) return reveal();
  panel.innerHTML = '<p>Level 6 is the complete solution. Open it?</p><div class="hp-ask"><button class="btn btn-1" type="button" data-y>Show the solution</button><button class="btn" type="button" data-n>Not yet</button></div>';
  $('[data-n]', panel).focus(); $('[data-y]', panel).onclick = () => { reveal(); panel.focus(); }; $('[data-n]', panel).onclick = () => { drawHero(); next.focus(); };
});

$$('[data-moment]').forEach((x) => { x.textContent = question(x.dataset.moment) ? momentText(practice.read(x.dataset.moment)) : ''; });
// Begin: the same notes field the question uses
const plan = $('[data-plan]'); plan.value = practice.read('two-sum')?.notes || '';
let t; plan.addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { practice.begin('two-sum'); practice.saveNotes('two-sum', plan.value); }, 250); });
// Ask: the same help record as the opening and the question
const ask = $('[data-ask]'), list = $('[data-hints]', ask), more = $('[data-hint-next]', ask);
const drawAsk = () => { const n = S().hints; list.innerHTML = practice.revealed('two-sum').map(renderHint()).join(''); $('[data-hint-empty]', ask).hidden = n > 0; $('[data-hint-next-label]').textContent = n >= 5 ? 'Continue in the workspace' : `Show level ${n + 1}: ${HINT_LEVELS[n].name}`; $$('.strata [data-hint-step]').forEach((x) => { x.dataset.k = Number(x.dataset.hintStep) <= n ? 'open' : 'closed'; }); };
more.addEventListener('click', () => { if (S().hints >= 5) { location.href = `${APP}#/focus/two-sum?at=ask`; return; } reveal(); });
function draw() { drawHero(); drawAsk(); drawResume(); }
draw(); addEventListener('pageshow', (e) => { if (e.persisted) draw(); });
// position beside the page
const nav = $('[data-walk]'), mini = mountProfile($('[data-profile]', nav), { reduced }), secs = $$('.mo'), links = $$('a', nav); let cur = -1;
const spot = (i) => { if (i === cur) return; cur = i; links.forEach((a, k) => { if (k === i) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); }); mini.set({ at: i, to: i, hints: S().hints }, { ms: 450 }); };
let q = false; const look = () => { q = false; let i = 0; secs.forEach((x, k) => { if (x.getBoundingClientRect().top < innerHeight * 0.45) i = k; }); spot(i); };
addEventListener('scroll', () => { if (!q) { q = true; requestAnimationFrame(look); } }, { passive: true }); look();
