// Deterministic practice state, persisted per concept in this browser.
import { createStore } from './store.js';
import { ANCHOR, TUTOR_SCRIPTS, SIMULATED_LABEL, starterFor, question, QUESTIONS } from './data.js';

const MIN = 60e3, DAY = 864e5;
export const DEFAULTS = {
  sessions: {}, signedIn: false, userEmail: '', requestsLeft: 30,
  filters: { timeframe: 'all', diffs: [], topics: [], q: '', sort: 'frequency' },
  companyGroup: 'top', companyQ: '', lastCompany: '',
  prefs: { lang: 'python', timer: true, split: 38, guidance: 'margin', timezone: 'Asia/Kolkata', reduceMotion: false, byok: '' }
};

export function blankSession(slug, lang = 'python') {
  return { slug, lang, drafts: { [lang]: starterFor(slug, lang) }, caret: null, notes: '', reflection: '', hints: 0, mode: 'socratic', turns: [], tutorInput: '', turnIdx: 0, feedback: null, snapshots: [], events: [], state: 'not_started', outcome: null, elapsed: 0, startedAt: null, updatedAt: null };
}
export const isEdited = (s) => Boolean(s) && Object.entries(s.drafts).some(([l, v]) => v.trim() !== starterFor(s.slug, l).trim());

export function createPractice(key) {
  const store = createStore(key, DEFAULTS);
  const read = (slug) => store.get('sessions')[slug] || null;
  const get = (slug) => read(slug) || blankSession(slug, store.get('prefs').lang);
  const write = (slug, fn, { touch = true } = {}) => {
    const all = store.get('sessions');
    const s = all[slug] || blankSession(slug, store.get('prefs').lang);
    fn(s);
    if (touch) s.updatedAt = Date.now();
    all[slug] = s; store.set('sessions', all);
    return s;
  };
  const event = (s, type, meta) => { s.events.push({ at: Date.now(), type, ...(meta || {}) }); if (s.events.length > 60) s.events.shift(); };
  const snapshot = (s, reason) => {
    const code = s.drafts[s.lang] || '';
    const last = s.snapshots[s.snapshots.length - 1];
    if (last && last.code === code && last.lang === s.lang) return;
    s.snapshots.push({ at: Date.now(), reason, lang: s.lang, code, hints: s.hints });
    if (s.snapshots.length > 12) s.snapshots.splice(1, 1); // keep the first attempt
  };

  const api = {
    key, store, get, read, write,
    begin(slug) { return write(slug, (s) => { if (!s.startedAt) { s.startedAt = Date.now(); event(s, 'open'); } }, { touch: !read(slug) }); },
    saveDraft(slug, code, caret) {
      return write(slug, (s) => {
        const before = s.drafts[s.lang];
        s.drafts[s.lang] = code; s.caret = caret;
        if (before !== code) {
          if (s.state === 'not_started') { s.state = 'attempting'; event(s, 'attempt'); }
          const last = s.events[s.events.length - 1];
          if (last && (last.type === 'hint' || last.type === 'feedback')) event(s, 'revise');
        }
      });
    },
    saveCaret(slug, caret) { if (read(slug)) write(slug, (s) => { s.caret = caret; }, { touch: false }); },
    setLang(slug, lang) { const p = store.get('prefs'); p.lang = lang; store.set('prefs', p); return write(slug, (s) => { s.lang = lang; s.caret = null; if (s.drafts[lang] == null) s.drafts[lang] = starterFor(slug, lang); }); },
    saveNotes(slug, v) { return write(slug, (s) => { s.notes = v; }); },
    saveReflection(slug, v) { return write(slug, (s) => { s.reflection = v; }); },
    revealNext(slug) {
      if (slug !== ANCHOR.slug) return null;
      let hint = null;
      write(slug, (s) => { if (s.hints < ANCHOR.hints.length) { snapshot(s, 'hint'); s.hints += 1; hint = ANCHOR.hints[s.hints - 1]; event(s, 'hint', { level: s.hints }); if (s.state === 'not_started') s.state = 'attempting'; } });
      return hint;
    },
    revealed(slug) { return slug === ANCHOR.slug ? ANCHOR.hints.slice(0, get(slug).hints).map((h) => ({ ...h })) : []; },
    setMode(slug, mode) { return write(slug, (s) => { s.mode = mode; }, { touch: false }); },
    saveTutorInput(slug, v) { return write(slug, (s) => { s.tutorInput = v; }, { touch: false }); },
    snapshotNow(slug, reason = 'manual') { return write(slug, (s) => { snapshot(s, reason); }); },
    setOutcome(slug, outcome) {
      return write(slug, (s) => { s.outcome = outcome; if (outcome === 'solved' || outcome === 'stuck') s.state = outcome; snapshot(s, outcome); event(s, 'outcome', { outcome }); });
    },
    reopen(slug) { return write(slug, (s) => { s.state = 'attempting'; s.outcome = null; event(s, 'reopen'); }); },
    startOver(slug) { return write(slug, (s) => { const b = blankSession(slug, s.lang); Object.assign(s, b); s.startedAt = Date.now(); }); },
    tick(slug) { return write(slug, (s) => { s.elapsed += 1; }, { touch: false }).elapsed; },

    // Collections
    started() { return Object.values(store.get('sessions')).filter((s) => s.startedAt && question(s.slug)).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0)); },
    resumable() { return api.started().filter((s) => s.state !== 'solved' && (isEdited(s) || s.hints || s.notes)); },
    stateOf(slug) { return read(slug)?.state || 'not_started'; },
    returning() { return api.started().length > 0; },
    filtered(companySlug, f = store.get('filters')) {
      const days = { '30_days': 30, '90_days': 90, '180_days': 180, all: Infinity }[f.timeframe];
      const order = { easy: 0, medium: 1, hard: 2 };
      const by = { frequency: (a, b) => b.frequency - a.frequency, recency: (a, b) => a.lastSeenDays - b.lastSeenDays, difficulty: (a, b) => order[a.difficulty] - order[b.difficulty], title: (a, b) => a.title.localeCompare(b.title) };
      return QUESTIONS.filter((q) => (!companySlug || q.company === companySlug) && q.lastSeenDays <= days && (!f.diffs.length || f.diffs.includes(q.difficulty)) && (!f.topics.length || f.topics.every((t) => q.topics.includes(t))) && (!f.q || q.title.toLowerCase().includes(f.q.trim().toLowerCase()))).sort(by[f.sort]);
    },
    reset() { store.reset(); }
  };
  return api;
}

// ---- small pure helpers ----
export const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
export function ago(ts, now = Date.now()) {
  if (!ts) return '';
  const m = Math.round((now - ts) / 60e3);
  if (m < 1) return 'just now';
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} hour${h === 1 ? '' : 's'} ago`;
  const d = Math.round(h / 24);
  return d === 1 ? 'yesterday' : `${d} days ago`;
}
export function lineDiff(a, b) {
  const A = a.replace(/\n$/, '').split('\n'), B = b.replace(/\n$/, '').split('\n');
  const L = Array.from({ length: A.length + 1 }, () => new Array(B.length + 1).fill(0));
  for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0;
  while (i < A.length || j < B.length) {
    if (i < A.length && j < B.length && A[i] === B[j]) { out.push({ t: 'same', s: A[i] }); i++; j++; }
    else if (i < A.length && (j >= B.length || L[i + 1][j] >= L[i][j + 1])) { out.push({ t: 'del', s: A[i++] }); }
    else out.push({ t: 'add', s: B[j++] });
  }
  return out;
}
