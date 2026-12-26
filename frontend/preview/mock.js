// Preview only. Answers the app's requests from data.json in this browser, so the whole site can be looked at with no
// backend. It is added by preview.mjs to dist-preview/ and is never part of the real build. Changes last until reload.
(() => {
  'use strict';
  const API = window.GM_API, real = window.fetch.bind(window), DAY = 86400000;
  const copy = (x) => (x === undefined ? x : JSON.parse(JSON.stringify(x)));

  // The recording gets older; its dates move with today so "due today" stays due today.
  const shift = (x, days) => {
    if (typeof x === 'string') {
      if (!/^\d{4}-\d{2}-\d{2}($|T)/.test(x)) return x;
      const d = new Date(`${x.slice(0, 10)}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + days);
      return d.toISOString().slice(0, 10) + x.slice(10);
    }
    if (Array.isArray(x)) return x.map((v) => shift(v, days));
    if (x && typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, shift(v, days)]));
    return x;
  };
  const loaded = real('/preview/data.json').then((r) => r.json()).then((d) => {
    const today = new Date(), days = Math.round((Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) - Date.parse(`${d.recorded}T00:00:00Z`)) / DAY);
    return shift(d.answers, days);
  });

  // Signed in as the sample learner until you sign out. The app reads this as it starts, before the data has arrived.
  const ME = 'gm-user', UID = 'preview';
  const signIn = () => { localStorage.setItem(ME, JSON.stringify({ id: UID, email: 'sample@example.com', admin: true, timezone: 'UTC', reducedMotion: false, questionId: 1 })); localStorage.setItem('gm-csrf', 'preview'); localStorage.removeItem('gm-out'); };
  if (localStorage.getItem('gm-out') !== '1') signIn();

  /** Drafts live in the browser, so the route page has something to continue. */
  const drafts = (a) => {
    const key = `gm-live-${UID}-sessions`; if (localStorage.getItem(key)) return;
    const all = {}, list = Object.entries(a).find(([k]) => /^GET \/companies\/[^/]+\/questions\.json\?timeframe=all_time$/.test(k))?.[1] || [];
    const add = (title, ago, more) => {
      const q = list.find((x) => x.title === title); if (!q) return;
      const at = Date.now() - ago * DAY, code = 'class Solution:\n    def solve(self, items):\n        items.sort()\n        seen = []\n';
      all[q.titleSlug || q.id] = { slug: q.titleSlug || q.id, meta: { id: q.id, title: q.title, difficulty: String(q.difficulty).toLowerCase(), company: 'Acme Labs' }, lang: 'python3', langs: [['python3', 'Python3']], starter: { python3: '' }, drafts: { python3: code }, caret: null, notes: 'Sort by start time. Then what frees a room?', reflection: '', hints: 0, hintText: {}, mode: 'socratic', turns: [], tutorInput: '', turnIdx: 0, feedback: null, snapshots: [], events: [], state: 'attempting', outcome: null, elapsed: 720, touched: true, startedAt: at, updatedAt: at + 6e5, ...more };
    };
    add('Meeting Rooms Needed', 0.1, {});
    add('Pair With Target Sum', 9, { outcome: 'solved', state: 'solved' });
    add('Balanced Brackets', 8, { outcome: 'solved', state: 'solved', hints: 1 });
    add('Longest Calm Window', 5, { outcome: 'stuck', state: 'stuck', hints: 4 });
    localStorage.setItem(key, JSON.stringify(all));
  };
  /** Enough companies to see a long list. The extra names are made up and open one of the recorded companies. */
  const extra = new Map();
  const crowd = (a) => {
    const base = a['GET /companies'];
    ['Amber', 'Birch', 'Cobalt', 'Dune', 'Ember', 'Fjord', 'Glacier', 'Harbor', 'Iris', 'Juniper', 'Lumen', 'Meridian', 'Nimbus', 'Orchard', 'Pine', 'Quartz', 'Ridge', 'Saffron', 'Tundra', 'Willow']
      .flatMap((x) => ['Analytics', 'Cloud', 'Robotics', 'Studio', 'Works'].map((y) => `${x} ${y}`))
      .forEach((name, i) => extra.set(name.toLowerCase().replace(' ', '-'), { name, like: base[i % base.length] }));
    a['GET /companies'] = [...base, ...[...extra].map(([slug, x]) => ({ ...x.like, id: slug, slug, name: x.name }))];
  };
  const ready = loaded.then((a) => {
    crowd(a);
    a['GET /users/current.json'] = { ...a['GET /users/current.json'], id: UID, role: 'admin' };
    drafts(a); return a;
  });

  let n = 0;
  const id = () => `preview-${Date.now().toString(36)}-${n++}`;
  const today = () => new Date().toISOString().slice(0, 10);
  const later = (days) => new Date(Date.now() + days * DAY).toISOString().slice(0, 10);
  const NOPE = { status: 409, body: { detail: 'This is a preview with sample data, so that needs the real server.' } };
  const ok = (body = {}) => ({ status: 200, body });

  /** Writes the screens can show. Each changes the copy held here. */
  function write(a, method, path, body) {
    const cards = a['GET /memory/flashcards'], book = a['GET /memory/mistakes'], seen = a['GET /memory/observations'], rev = a['GET /review'];
    const title = (q) => Object.entries(a).find(([k]) => k === `GET /questions/${q}`)?.[1]?.title || null;
    const card = (x) => { const c = { id: id(), stage: 0, reviews: 0, due_on: today(), evidence: null, question_id: null, ...x }; cards.due.push(c); return c; };
    let m;
    if (method === 'POST' && (path === '/users/sign_in.json' || path === '/users.json')) { signIn(); return ok({ ...copy(a['GET /users/current.json']), csrf_token: 'preview' }); }
    if (path === '/auth/refresh') return localStorage.getItem('gm-out') === '1' ? { status: 401, body: {} } : ok({ ...copy(a['GET /users/current.json']), csrf_token: 'preview' });
    if (path === '/users/sign_out.json') return ok();
    if (path === '/auth/forget-password/initiate.json') return ok(a['POST /auth/forget-password/initiate.json']);
    if (path === '/auth/forget-password/verify.json' || path === '/users/me') return ok();

    if ((m = /^\/memory\/flashcards$/.exec(path)) && method === 'POST') return ok(card(body));
    if ((m = /^\/memory\/flashcards\/([^/]+)(\/review)?$/.exec(path))) {
      const all = [...cards.due, ...cards.later], c = all.find((x) => x.id === m[1]); if (!c) return { status: 404, body: {} };
      if (method === 'DELETE') { cards.due = cards.due.filter((x) => x !== c); cards.later = cards.later.filter((x) => x !== c); return ok(); }
      if (m[2]) { c.due_on = later(body.result === 'good' ? [1, 3, 7, 21][Math.min(c.stage++, 3)] : 1); cards.due = cards.due.filter((x) => x !== c); if (!cards.later.includes(c)) cards.later.push(c); return ok(c); }
      Object.assign(c, body); return ok(c);
    }
    if (path === '/memory/mistakes' && method === 'POST') { const x = { id: id(), status: 'confirmed', source: 'manual', review_status: 'open', description: '', correction: '', ...body, title_of_problem: body.question_id ? title(body.question_id) : null, created_at: new Date().toISOString() }; book.mistakes.unshift(x); return ok(x); }
    if ((m = /^\/memory\/mistakes\/([^/]+)(\/flashcard)?$/.exec(path))) {
      const x = book.mistakes.find((y) => y.id === m[1]); if (!x) return { status: 404, body: {} };
      if (m[2]) return ok(card({ front: `${x.title_of_problem ? `${x.title_of_problem}: ` : ''}${x.title}. What went wrong, and what do you do instead?`, back: [x.description, x.correction].filter(Boolean).join(' ') || x.title }));
      if (method === 'DELETE') { book.mistakes = book.mistakes.filter((y) => y !== x); return ok(); }
      Object.assign(x, body); return ok(x);
    }
    if ((m = /^\/memory\/observations\/([^/]+)$/.exec(path))) { const x = seen.observations.find((y) => y.id === m[1]); if (x) Object.assign(x, body); if (body.status === 'dismissed') seen.observations = seen.observations.filter((y) => y !== x); return ok(x); }
    if ((m = /^\/review\/([^/]+)\/postpone$/.exec(path))) { const x = rev.due.find((y) => y.question_id === m[1]); if (x) { rev.due = rev.due.filter((y) => y !== x); rev.upcoming.unshift({ ...x, due: false, due_on: later(body.days || 1) }); } return ok(x); }

    if ((m = /^\/questions\/([^/]+)\/workspace$/.exec(path))) {
      if (method === 'DELETE') return ok();
      const key = `GET /questions/${m[1]}/workspace`, { base_version: v = 0, ...fields } = body || {};
      a[key] = { ...a[key], ...fields, version: v + 1, updated_at: new Date().toISOString() }; return ok(a[key]);
    }
    if ((m = /^\/questions\/[^/]+\/hints\/(\d)\/unlock$/.exec(path))) return a[`POST /hints/${m[1]}`] ? ok(a[`POST /hints/${m[1]}`]) : NOPE;
    if (/\/hints\/\d\/feedback$/.test(path)) return ok();
    if (/\/solve\.json$/.test(path) || /^\/timer\//.test(path)) return ok();
    if (path === '/tutor/chat') return ok(a['POST /tutor/chat']);
    if (/^\/tutor\/(session\/|reset)/.test(path)) return ok({ session_id: 'preview' });
    if (path === '/prep/queue') return ok(a['POST /prep/queue'] || a['GET /prep/queue']);
    if ((m = /^\/prep\/queue\/([^/]+)$/.exec(path))) { const q = a['GET /prep/queue']; const x = q.items.find((y) => y.question_id === m[1]); if (x) x.status = { done: 'done', skip: 'skipped' }[body.action] || x.status; return ok(q); }

    if (path === '/practice/pattern-challenges') return ok(a['POST /practice/pattern-challenges']);
    if (/^\/practice\/pattern-challenges\/[^/]+\/answer$/.test(path)) return ok(a['POST /practice/pattern-challenges/answer']);
    if (/\/challenges\/constraint$/.test(path)) return ok(a['POST /challenges/constraint']);
    if (/^\/practice\/constraints\/[^/]+\/answer$/.test(path)) return ok(a['POST /practice/constraints/answer']);
    if (/\/explanations$/.test(path)) return ok(a['POST /explanations']);
    if (path === '/interviews') return ok(a['POST /interviews']);
    if (/^\/interviews\/[^/]+\/messages$/.test(path)) return ok(a['POST /interviews/messages']);
    if (/^\/interviews\/[^/]+\/retrospective$/.test(path)) return ok(a['POST /interviews/retrospective']);
    if ((m = /^\/interviews\/([^/]+)\/(pause|resume)$/.exec(path))) { const x = a[`GET /interviews/${m[1]}`]; if (x) x.paused = m[2] === 'pause'; return ok(x); }
    return NOPE;
  }

  function answer(a, method, url, body) {
    const u = new URL(url.slice(API.length), 'http://x'); u.searchParams.delete('user_id'); u.searchParams.delete('_t'); u.searchParams.sort();
    const path = u.pathname, q = u.search;
    const [, slug] = /^\/companies\/([^/]+)/.exec(path) || [], x = extra.get(slug);
    if (x && method === 'GET') { // answer with the company it stands for, under its own name
      const r = answer(a, method, url.replace(`/companies/${slug}`, `/companies/${x.like.slug}`), body);
      return r.body === undefined ? r : { ...r, body: JSON.parse(JSON.stringify(r.body).replaceAll(x.like.name, x.name).replaceAll(`"${x.like.slug}"`, `"${slug}"`).replaceAll(`"${x.like.id}"`, `"${slug}"`)) };
    }
    if (method !== 'GET') return write(a, method, path, body || {});
    if (path === '/ping' || path === '/health') return ok({ status: 'ok' });
    if (path === '/users/current.json' && localStorage.getItem('gm-out') === '1') return { status: 401, body: {} };
    const hit = a[`GET ${path}${q}`] ?? a[`GET ${path}`] ?? Object.entries(a).find(([k]) => k.startsWith(`GET ${path}?`))?.[1];
    if (hit !== undefined) return ok(hit);
    console.warn(`preview: no sample for GET ${path}${q}`);
    return { status: 404, body: {} };
  }

  window.fetch = async (input, init = {}) => {
    const url = typeof input === 'string' ? input : input.url;
    if (!url.startsWith(API)) return real(input, init);
    const a = await ready;
    const r = answer(a, (init.method || 'GET').toUpperCase(), url, init.body ? JSON.parse(init.body) : null);
    return new Response(JSON.stringify(copy(r.body) ?? {}), { status: r.status, headers: { 'Content-Type': 'application/json' } });
  };

  addEventListener('DOMContentLoaded', () => {
    const bar = document.createElement('p'); bar.className = 'pv-tag';
    bar.innerHTML = 'Preview, sample data <a href="/preview/">All pages</a>';
    document.body.append(bar);
  });
})();
