// End-to-end journeys in a real browser against the real app, with invented data and a stand-in model.
//   npm run e2e        needs Chrome, a local MongoDB and the backend's Python (PYTHON=…, default python3)
// It rebuilds dist/ for its own API address; run `npm run build` again before deploying by hand.
import { spawn, execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch, sleep } from './chrome.mjs';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), backend = path.join(root, '..', 'fastapi_backend');
const API_PORT = process.env.E2E_API_PORT || '8765', WEB_PORT = process.env.E2E_WEB_PORT || '5175';
const API = `http://localhost:${API_PORT}`, WEB = `http://localhost:${WEB_PORT}`, MONGO = process.env.MONGODB_TEST_URI || 'mongodb://127.0.0.1:27027';
const EMAIL = 'e2e@example.com', PASS = 'correct horse', NEW_PASS = 'battery staple 9';

const servers = [];
function start(cmd, args, cwd) { const p = spawn(cmd, args, { cwd, stdio: ['ignore', 'inherit', 'inherit'] }); servers.push(p); return p; }
async function up(url) { for (let i = 0; i < 150; i++) { try { if ((await fetch(url)).ok) return; } catch {} await sleep(200); } throw new Error(`${url} did not start`); }
const ok = (cond, what) => { if (!cond) throw new Error(what); };

const journeys = [];
const journey = (name, fn) => journeys.push([name, fn]);
const signIn = async (p, password) => { await p.goto('/login/'); await p.fill('[data-form=login] [name=email]', EMAIL); await p.fill('[data-form=login] [name=password]', password); await p.click('[data-form=login] [type=submit]'); await p.until('the app after sign in', () => location.pathname.startsWith('/app')); };
const signOut = async (p) => { await p.click('[data-live-signout]'); await p.until('signed out', () => !document.querySelector('[data-live-signout]')?.getClientRects().length); };
/** Call the app's own API client from inside the page, with the page's session. */
const api = (p, body, ...args) => p.run(new Function('...a', `return import('/assets/js/api.js').then((api) => (${body})(api, ...a))`), ...args);

let problem; // the id of the question the workspace journey uses

journey('sign up', async (p) => {
  await p.goto('/signup/');
  for (const [name, value] of [['email', EMAIL], ['password', PASS], ['confirm', PASS], ['question', '1'], ['answer', 'Testville']]) await p.fill(`[data-form=signup] [name=${name}]`, value);
  await p.click('[data-form=signup] [type=submit]');
  await p.until('the dashboard', () => location.pathname.startsWith('/app'));
});

journey('company page shows the data date and what is new', async (p) => {
  await p.route('#/companies/acme-labs');
  await p.see('dated 20 Dec 2026');
  await p.see('6 questions across all periods');
  await p.click('[data-fresh]');
  await p.see('1 question');
  await p.see('Coin Change Table');
  await p.click('[data-fresh]');
  problem = (await p.until('a question link', () => document.querySelector('a[href^="#/focus/"]')?.getAttribute('href'))).split('/').pop().split('?')[0];
});

journey('workspace: draft, help levels in order, tutor', async (p) => {
  await p.route(`#/focus/${problem}`);
  await p.click('[data-write]');
  await p.fill('[data-notes]', 'Keep a map from value to position.');
  await p.see('Saved to your account');
  const skipped = await api(p, `(api, id) => api.questions.unlock(id, 4).then(() => 'allowed', (e) => e.status)`, problem);
  ok(skipped !== 'allowed', 'the server allowed level 4 before level 1');
  const press = (sel) => p.until(sel, (s) => { const b = document.querySelector(s); if (!b || b.disabled || b.getAttribute('aria-disabled') === 'true') return false; b.click(); return true; }, sel);
  for (let level = 1; level <= 5; level++) { await press('[data-hint-next]'); await p.exists(`li.hint[data-level="${level}"]`); }
  await press('[data-hint-next]');
  ok(await p.run(() => !document.querySelector('li.hint[data-level="6"]')), 'level 6 opened without a second yes');
  await press('[data-hint-yes]');
  await p.exists('li.hint[data-level="6"]');
  await p.run(() => document.getElementById(document.querySelector('[data-tutor-input]').closest('[role=tabpanel]').getAttribute('aria-labelledby')).click()); // open the tutor tab
  await p.fill('[data-tutor-input]', 'What should I look at first?');
  await press('[data-tutor-send]');
  await p.until('the tutor reply', () => document.querySelector('[data-tutor-input]').closest('[role=tabpanel]').textContent.includes('[Stand-in, not a model]'));
});

journey('two copies of a draft are never overwritten silently', async (p) => {
  await p.see('Saved to your account');
  await api(p, `async (api, id) => { const w = await api.workspaces.load(id); await api.workspaces.save(id, w.version, { code: w.code || '', language: w.language || 'python', notes: 'Written on another device.', reflection: '', approach_final: '' }); }`, problem);
  await p.fill('[data-notes]', 'Changed here afterwards.');
  await p.see('Two copies of this draft');
  await p.click('dialog[open] button[value=mine]');
  await p.until('the local copy to be saved', (id) => import('/assets/js/api.js').then((a) => a.workspaces.load(id)).then((w) => w.notes === 'Changed here afterwards.'), problem);
});

journey('finish an attempt', async (p) => {
  await p.click('[data-done]');
  await p.click('[data-outcome="solved"]');
  await p.until('the review page', () => location.hash.startsWith('#/review/'));
});

journey('flashcard and mistake notebook', async (p) => {
  await p.route('#/revise?at=cards');
  await p.fill('[data-f=card] [name=front]', 'When is a map better than sorting?');
  await p.fill('[data-f=card] [name=back]', 'When positions must survive.');
  await p.click('[data-f=card] [type=submit]');
  await p.see('Card added');
  // switching tabs, then saving, stays on the tab in front of you
  await p.click('[data-tab=mistakes]');
  await p.fill('[data-f=mistake] [name=title]', 'Forgot the empty input');
  await p.click('[data-f=mistake] [type=submit]');
  await p.see('Forgot the empty input');
  ok(await p.run(() => document.querySelector('[data-tab=mistakes]').getAttribute('aria-selected') === 'true'), 'saving jumped to another tab');

  // search the notebook, then correct what was written
  await p.fill('[data-f=mistake] [name=title]', 'Off by one in the window');
  await p.click('[data-f=mistake] [type=submit]');
  await p.until('both mistakes', () => document.querySelectorAll('[data-mistake]').length === 2);
  const shown = () => p.run(() => [...document.querySelectorAll('[data-mistake]')].filter((li) => li.getClientRects().length).map((li) => li.querySelector('b').textContent));
  await p.fill('[data-find-input]', 'empty INPUT');
  ok(String(await shown()) === 'Forgot the empty input', `search showed ${await shown()}`);
  await p.fill('[data-find-input]', 'nothing like this');
  await p.see('No mistake matches that');
  await p.fill('[data-find-input]', 'window');
  await p.click('[data-mistake]:not([hidden]) .edit summary');
  await p.fill('[data-mistake]:not([hidden]) [data-f=editm] [name=title]', 'Window ran past the end');
  await p.fill('[data-mistake]:not([hidden]) [data-f=editm] [name=correction]', 'Check the right edge first.');
  await p.click('[data-mistake]:not([hidden]) [data-f=editm] [type=submit]');
  await p.see('Instead: Check the right edge first.');
  ok(await p.run(() => document.querySelector('[data-find-input]').value === 'window'), 'the search was lost on saving');
  const saved = await api(p, `(api) => api.memory.mistakes().then((d) => d.mistakes.map((m) => m.title).sort().join('|'))`);
  ok(saved === 'Forgot the empty input|Window ran past the end', `saved mistakes: ${saved}`);

  await p.route('#/revise?at=cards');
  await p.click('[data-card] .edit summary');
  await p.fill('[data-f=editc] [name=back]', 'When the original positions matter.');
  await p.click('[data-f=editc] [type=submit]');
  await p.see('Card saved');
  const back = await api(p, `(api) => api.memory.cards().then((d) => [...d.due, ...d.later].map((c) => c.back).join('|'))`);
  ok(back === 'When the original positions matter.', `saved card: ${back}`);

  await p.route('#/revise?at=due');
  await p.click('[data-flip]');
  await p.click('[data-grade=good]');
  await p.see('Next on');
});

journey('edge case, changed constraint and explain-back forms', async (p) => {
  await p.route(`#/challenge/q/${problem}?at=edges`);
  await p.fill('[data-f=case] [name=input]', 'nums = []');
  await p.click('[data-f=case] [type=submit]');
  await p.see('Case added');
  await p.route(`#/challenge/q/${problem}?at=constraint`);
  await p.click('[data-constraint]');
  await p.fill('[data-f=answer] [name=answer]', 'I would sort first.');
  await p.click('[data-f=answer] [type=submit]');
  await p.see('What the model expected');
  await p.route(`#/challenge/q/${problem}?at=explain`);
  await p.exists('[data-f=explain]');
  await p.run(() => document.querySelectorAll('[data-f=explain] textarea').forEach((t) => { t.value = 'Each value is looked up once.'; t.dispatchEvent(new Event('input', { bubbles: true })); }));
  await p.click('[data-f=explain] [type=submit]');
  await p.see('Saved.');
});

journey('spot the pattern', async (p) => {
  await p.route('#/challenge/pattern');
  await p.click('[data-f=next] [type=submit]');
  await p.exists('[data-f=guess]');
  await p.click('[data-f=guess] [type=submit]');
  await p.exists('[data-answer] .verdict');
});

journey('timed interview from start to report', async (p) => {
  await p.route('#/challenge');
  await p.click('[data-f=interview] [type=submit]');
  await p.until('the interview room', () => location.hash.startsWith('#/interview/'));
  await p.exists('[data-f=say] textarea');
  await p.run(() => { const t = document.querySelector('[data-f=say] textarea'); t.value = 'I would use a map.'; t.dispatchEvent(new Event('input', { bubbles: true })); });
  await p.click('[data-f=say] [type=submit]');
  await p.see('[stand-in]').catch(() => p.see('[Stand-in'));
  await p.click('[data-next]');
  await p.click('[data-finish]');
  await p.click('[data-f=finish] [type=submit]');
  await p.until('the report', () => location.hash.startsWith('#/replay/'));
});

journey('settings: security question, own key, model, schedule', async (p) => {
  await p.route('#/profile');
  await p.fill('#sa', 'Testville');
  await p.fill('#sp', PASS);
  await p.click('[data-sq] [type=submit]');
  await p.see('Security question saved');
  await p.fill('[data-f=key][data-provider=openai] input', `sk-${'not-a-real-key-'.repeat(2)}0000`);
  await p.click('[data-f=key][data-provider=openai] [type=submit]');
  await p.see('key saved, ending 0000');
  await p.click('[data-f=model] [type=submit]');
  await p.see('Saved.');
  await p.click('[data-unkey=openai]');
  await p.see('Key removed');
  await p.fill('#ri', '2, 5, 14');
  await p.click('[data-f=gaps] [type=submit]');
  await p.see('Revision schedule saved');
});

journey('every screen: named controls, no sideways scroll at 375 px', async (p) => {
  const routes = ['#/dashboard', '#/companies', '#/companies/acme-labs', `#/focus/${problem}`, '#/plan', '#/compare', '#/challenge', '#/revise', '#/progress', '#/analytics', '#/history', '#/profile'];
  const bad = [];
  await p.cdp('Emulation.setDeviceMetricsOverride', { width: 375, height: 812, deviceScaleFactor: 1, mobile: true });
  try {
    for (const r of routes) {
      await p.route(r); await sleep(400);
      const nameless = await p.unnamed();
      const wide = await p.run(() => document.documentElement.scrollWidth - innerWidth);
      if (nameless.length) bad.push(`${r}: unnamed ${nameless.join(', ')}`);
      if (wide > 1) bad.push(`${r}: ${wide}px too wide`);
    }
  } finally { await p.cdp('Emulation.clearDeviceMetricsOverride'); }
  ok(!bad.length, bad.join('\n    '));
});

journey('keyboard: visible focus, dialog closes and returns focus', async (p) => {
  await p.route('#/companies/acme-labs');
  const seen = new Set(), faint = [];
  for (let i = 0; i < 25; i++) {
    await p.key('Tab'); await sleep(30);
    const at = await p.run(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e); const ring = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none'; return { id: `${e.tagName} ${(e.getAttribute('aria-label') || e.textContent || e.id).trim().slice(0, 30)}`, ring }; });
    if (at) { seen.add(at.id); if (!at.ring) faint.push(at.id); }
  }
  ok(seen.size >= 10, `Tab reached only ${seen.size} controls`);
  ok(!faint.length, `no visible focus on: ${[...new Set(faint)].join('; ')}`);
  await p.route('#/profile');
  await p.run(() => document.querySelector('[data-rp]').focus());
  await p.key('Enter');
  await p.exists('dialog#rp[open]');
  await p.key('Escape');
  await p.until('the dialog to close', () => !document.querySelector('dialog#rp[open]'));
  ok(await p.run(() => document.activeElement?.hasAttribute('data-rp')), 'focus did not return to the button that opened the dialog');
});

journey('admin: paste import and catalog', async (p) => {
  const made = await (await fetch(`${API}/demo/admin?email=${encodeURIComponent(EMAIL)}`)).json().catch(() => ({}));
  ok(made.matched === 1, `could not make the test account an admin: ${JSON.stringify(made)}`);
  await signOut(p); await signIn(p, PASS);
  await p.route('#/admin');
  await p.run(() => { window.__same = true; });
  await p.click('[role=tab]', 'Import');
  await p.fill('#il', 'Test list'); await p.fill('#ir', '{}');
  await p.click('[data-imp=q] [type=submit]');
  await p.see('Could not parse input');
  await p.click('[role=tab]', 'Company import');
  await p.fill('#cr', '{}');
  await p.click('[data-imp=c] [type=submit]');
  await p.until('a message for the company paste', () => Boolean(document.querySelector('[data-out=c]')?.textContent.trim()));
  ok(await p.run(() => window.__same === true), 'the page reloaded during an admin form');
  await p.click('[role=tab]', 'Catalog');
  await p.see('Invented demo data');
  await p.see('No permission recorded');
  await p.click('[data-diff]');
  await p.see('What changed');
});

journey('password reset by security question', async (p) => {
  await signOut(p);
  await p.goto('/forgot/');
  await p.fill('[data-form=forgot1] [name=email]', EMAIL);
  await p.click('[data-form=forgot1] [type=submit]');
  await p.until('the second step', () => document.querySelector('[data-form=forgot2]')?.hidden === false);
  for (const [name, value] of [['answer', 'Testville'], ['password', NEW_PASS]]) await p.fill(`[data-form=forgot2] [name=${name}]`, value);
  await p.click('[data-form=forgot2] [type=submit]');
  await p.until('confirmation', () => document.querySelector('[data-form-ok=forgot2]')?.hidden === false);
  await signIn(p, NEW_PASS);
});

journey('reset progress, then delete the account', async (p) => {
  await p.route('#/profile');
  await p.click('[data-rp]');
  await p.click('#rp [value=yes]');
  await p.see('Progress reset');
  await p.click('[data-da]');
  await p.fill('#dc', 'delete');
  await p.click('#da [value=yes]');
  await p.until('the front page', () => location.pathname === '/');
  await p.goto('/login/');
  await p.fill('[data-form=login] [name=email]', EMAIL); await p.fill('[data-form=login] [name=password]', NEW_PASS);
  await p.click('[data-form=login] [type=submit]');
  await p.see('don’t match');
});

let failed = 0, browser;
try {
  for (const url of [API, WEB]) if (await fetch(url).then(() => true, () => false)) throw new Error(`Something is already serving ${url}. Stop it, or set E2E_API_PORT and E2E_WEB_PORT.`);
  execFileSync(process.execPath, ['build.mjs'], { cwd: root, env: { ...process.env, VITE_API_URL: API }, stdio: 'ignore' });
  start(process.env.PYTHON || 'python3', ['-m', 'scripts.demo_server', '--port', API_PORT, '--web', WEB, '--uri', MONGO], backend);
  start(process.execPath, ['serve.mjs', WEB_PORT], root);
  await up(`${API}/health`); await up(WEB);
  browser = await launch();
  const page = await browser.open(WEB);
  const only = process.env.ONLY;
  for (const [name, fn] of journeys) {
    if (only && !name.includes(only) && name !== 'sign up' && !name.startsWith('company page')) continue;
    page.problems.length = 0;
    try {
      await fn(page);
      ok(!page.problems.length, `errors in the page:\n    ${[...new Set(page.problems)].slice(0, 4).join('\n    ')}`);
      console.log(`ok    ${name}`);
    } catch (e) { failed++; console.log(`FAIL  ${name}\n    ${e.message}`); }
  }
} finally {
  await browser?.close();
  servers.forEach((p) => p.kill());
}
console.log(failed ? `${failed} of the journeys failed` : 'all journeys passed');
process.exit(failed ? 1 : 0);
