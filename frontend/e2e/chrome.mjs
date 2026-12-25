// Drive an installed Chrome over its debugging protocol. No packages: Node 22 has WebSocket.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const FOUND = [process.env.CHROME_PATH, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'];
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function launch() {
  const bin = FOUND.find((p) => p && fs.existsSync(p));
  if (!bin) throw new Error('Chrome not found. Set CHROME_PATH.');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gm-e2e-'));
  const proc = spawn(bin, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check', '--window-size=1280,900', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const url = await new Promise((resolve, reject) => {
    let text = ''; const t = setTimeout(() => reject(new Error('Chrome did not start')), 20000);
    proc.stderr.on('data', (d) => { text += d; const m = /DevTools listening on (ws:\S+)/.exec(text); if (m) { clearTimeout(t); resolve(m[1]); } });
    proc.on('exit', () => reject(new Error('Chrome exited early')));
  });
  const ws = new WebSocket(url);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let next = 0; const waiting = new Map(), listeners = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id) { const w = waiting.get(m.id); waiting.delete(m.id); return m.error ? w.reject(new Error(m.error.message)) : w.resolve(m.result); }
    listeners.forEach((f) => f(m));
  };
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => { waiting.set(++next, { resolve, reject }); ws.send(JSON.stringify({ id: next, method, params, sessionId })); });
  const close = async () => { proc.removeAllListeners('exit'); ws.close(); proc.kill(); await sleep(300); fs.rmSync(dir, { recursive: true, force: true }); };

  /** A tab in its own cookie jar. `problems` collects uncaught errors and blocked-by-policy messages. */
  async function open(base) {
    const { browserContextId } = await send('Target.createBrowserContext');
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const cdp = (method, params) => send(method, params, sessionId);
    const problems = [];
    listeners.push((m) => {
      if (m.sessionId !== sessionId) return;
      if (m.method === 'Runtime.exceptionThrown') problems.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
      // Failed requests are expected (a signed-out check answers 401); errors the page or the policy raise are not.
      if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error' && m.params.entry.source !== 'network') problems.push(m.params.entry.text);
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') problems.push(m.params.args.map((a) => a.description || a.value).join(' '));
      if (m.method === 'Page.javascriptDialogOpening') cdp('Page.handleJavaScriptDialog', { accept: true });
    });
    await cdp('Runtime.enable'); await cdp('Log.enable'); await cdp('Page.enable'); await cdp('Accessibility.enable');

    /** Run a function in the page. It gets the arguments as JSON and may be async. */
    async function run(fn, ...args) {
      const r = await cdp('Runtime.evaluate', { expression: `(${fn})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
      return r.result.value;
    }
    async function until(what, fn, ...args) {
      const end = Date.now() + 10000; let last;
      while (Date.now() < end) {
        try { const v = await run(fn, ...args); if (v) return v; } catch (e) { last = e; }
        await sleep(100);
      }
      const seen = await run(() => `${location.pathname}${location.hash} | ${(document.querySelector('main')?.innerText || '').slice(0, 300)}`).catch(() => '');
      throw new Error(`Timed out waiting for ${what}. ${last?.message || ''}\n    page: ${seen.replace(/\n+/g, ' / ')}`);
    }
    const visible = (sel, text) => [...document.querySelectorAll(sel)].find((x) => x.getClientRects().length && (!text || x.textContent.trim().startsWith(text)));
    const find = `const visible = ${visible};`;
    const page = {
      problems, run, until, cdp,
      async goto(p) { await cdp('Page.navigate', { url: base + p }); await until(`${p} to load`, () => document.readyState === 'complete' && !document.querySelector('[aria-busy="true"]')); },
      /** Change the route inside the app without reloading it. */
      async route(hash) { await run((h) => { location.hash = h; }, hash); await sleep(150); await until(hash, () => !document.querySelector('[aria-busy="true"]')); },
      see: (text) => until(`"${text}"`, (t) => document.body.innerText.includes(t), text),
      exists: (sel) => until(sel, (s) => Boolean(document.querySelector(s)), sel),
      async click(sel, text) { await until(`${sel} ${text || ''}`, new Function('s', 't', `${find} const el = visible(s, t); if (!el || el.disabled) return false; el.click(); return true;`), sel, text || ''); },
      async fill(sel, value) { await until(sel, (s, v) => { const el = document.querySelector(s); if (!el) return false; el.focus(); el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return true; }, sel, value); },
      async key(key, code = key) { for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: { Tab: 9, Enter: 13, Escape: 27 }[key], ...(key === 'Enter' && type === 'keyDown' ? { text: '\r' } : {}) }); },
      /** Controls a screen reader would reach that have no name. */
      async unnamed() {
        const { nodes } = await cdp('Accessibility.getFullAXTree');
        const roles = ['button', 'link', 'textbox', 'combobox', 'checkbox', 'radio', 'searchbox', 'spinbutton', 'tab'];
        return nodes.filter((n) => !n.ignored && roles.includes(n.role?.value) && !n.name?.value?.trim()).map((n) => n.role.value);
      }
    };
    return page;
  }
  return { open, close };
}
