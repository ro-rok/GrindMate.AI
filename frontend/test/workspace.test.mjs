import { test } from 'node:test';
import assert from 'node:assert/strict';
import { server } from './browser.mjs';

const { syncFields, differs } = await import('../src/app/live/model.js');
const { syncWorkspace } = await import('../src/app/live/sync.js');
const { diffText } = await import('../src/app/live/kit.js');

const session = (over = {}) => ({ lang: 'python', drafts: { python: 'def f():\n    pass' }, touched: true, notes: '', approach: {}, ...over });
const store = (s) => ({ s, get: () => s, setSync: (_, v) => { s.sync = v; }, applyRemote: (_, r) => { s.drafts[s.lang] = r.code; s.sync = { version: r.version, sent: r }; }, keep() {}, keepText() {} });
const blank = { code: '', language: '', notes: '', approach_initial: '', approach_revised: '', approach_final: '', reflection: '' };

test('starter code that was never edited is not sent to the account', () => {
  assert.equal(syncFields(session({ touched: false })).code, '');
});

test('the first approach is kept and later notes count as the revised one', () => {
  const f = syncFields(session({ notes: 'use a map', approach: { initial: 'try every pair' } }));
  assert.equal(f.approach_initial, 'try every pair');
  assert.equal(f.approach_revised, 'use a map');
  assert.equal(syncFields(session({ notes: 'same', approach: { initial: 'same' } })).approach_revised, '');
});

test('differs treats a missing field and an empty one as equal', () => {
  assert.equal(differs({ code: '' }, {}), false);
  assert.equal(differs({ notes: 'a' }, { notes: 'b' }), true);
});

test('a first save names version 0 and records what was sent', async () => {
  const w = store(session()), states = [];
  server.calls.length = 0;
  server.handle = (c) => (c.method === 'GET' ? [200, { ...blank, version: 0 }] : [200, { ...c.body, version: 1 }]);
  const sync = syncWorkspace({ w, key: 'q', id: 'abc', onStatus: (_, k) => states.push(k) });
  await sync.load();
  const put = server.calls.find((c) => c.method === 'PUT');
  assert.equal(put.body.base_version, 0);
  assert.equal(w.s.sync.version, 1);
  assert.equal(states.at(-1), 'saved');
  server.calls.length = 0;
  await sync.flush();
  assert.equal(server.calls.length, 0, 'nothing changed, so nothing is sent');
  sync.destroy();
});

test('an untouched browser takes the account copy', async () => {
  const w = store(session({ touched: false }));
  server.handle = () => [200, { ...blank, version: 4, code: 'from the laptop' }];
  const sync = syncWorkspace({ w, key: 'q', id: 'abc' });
  await sync.load();
  assert.equal(w.s.drafts.python, 'from the laptop');
  assert.equal(w.s.sync.version, 4);
  sync.destroy();
});

test('a server failure keeps the work in the browser and says so', async () => {
  const w = store(session()), states = [];
  server.handle = (c) => (c.method === 'GET' ? [200, { ...blank, version: 0 }] : [500, { detail: 'down' }]);
  const sync = syncWorkspace({ w, key: 'q', id: 'abc', onStatus: (_, k) => states.push(k) });
  await sync.load();
  assert.equal(states.at(-1), 'offline');
  assert.equal(w.s.drafts.python, 'def f():\n    pass');
  server.handle = () => [200, { ...blank, version: 1 }];
  sync.destroy();
});

test('a diff shows user code as text, never as markup', () => {
  const html = diffText('@@ -1 +1 @@\n-<img src=x onerror=alert(1)>\n+ok', 'Changes');
  assert.ok(!html.includes('<img'));
  assert.ok(html.includes('&lt;img'));
});
