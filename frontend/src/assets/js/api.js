// Everything the GrindMate web app asks of its FastAPI backend, in one place.
// It only ever calls the one address in config.js.
const nativeFetch = window.fetch.bind(window);
export const base = window.GM_API || '';
export const live = Boolean(base);
const UK = 'gm-user', CK = 'gm-csrf', OK = 'gm-out';
const mem = {}; const ls = { get(k) { try { return localStorage.getItem(k); } catch { return mem[k] ?? null; } }, set(k, v) { mem[k] = v; try { localStorage.setItem(k, v); } catch {} }, del(k) { delete mem[k]; try { localStorage.removeItem(k); } catch {} } };

// ---- who is signed in. Only the fields the screens use are kept. ----
const pick = (u) => ({ id: u.id || u._id, email: u.email || '', admin: Boolean(u.is_admin || u.role === 'admin'), timezone: u.timezone || '', reducedMotion: Boolean(u.preferences?.reduced_motion), questionId: u.security_question_id ?? null });
export const user = () => { try { return JSON.parse(ls.get(UK)); } catch { return null; } };
const subs = new Set(); export const onSession = (fn) => { subs.add(fn); return () => subs.delete(fn); };
function setUser(u) { const was = user(); if (u) ls.set(UK, JSON.stringify(u)); else { ls.del(UK); ls.del(CK); } if ((was?.id || '') !== (u?.id || '')) subs.forEach((f) => f(u)); }
const take = (d) => { if (d?.csrf_token) ls.set(CK, d.csrf_token); const u = d?.user || d; if (u?.email && (u.id || u._id)) setUser(pick(u)); return d; };

export class ApiError extends Error { constructor(status, message, data, retryAt) { super(message); this.status = status; this.data = data; this.retryAt = retryAt; } }
const SAY = { 0: 'The GrindMate server isn’t answering. Check your connection and try again.', 401: 'Log in to do this.', 403: 'Your account can’t do this.', 404: 'That isn’t on the server any more.', 408: 'The server took too long to answer. Try again.', 429: 'Too many requests. Wait a minute and try again.' };
function message(status, d) {
  const x = d?.detail; const t = typeof x === 'string' ? x : x?.error_message || x?.error || x?.message || d?.error_message || (Array.isArray(d?.errors) && d.errors.map((e) => e.message).filter(Boolean).join(' ')) || d?.message || (typeof d?.error === 'string' ? d.error : '');
  // A coded error is one the server wrote for people to read (a withheld reply, a provider that is down).
  return status >= 500 && !d?.code ? 'The GrindMate server had a problem. Nothing you wrote was lost.' : t || SAY[status] || `The server answered with an error (${status}).`;
}
const qs = (o) => { const p = new URLSearchParams(); for (const [k, v] of Object.entries(o || {})) if (v !== undefined && v !== null && v !== '' && !(Array.isArray(v) && !v.length)) p.set(k, Array.isArray(v) ? v.join(',') : v); const s = p.toString(); return s ? `?${s}` : ''; };

async function send(method, path, { query, body, timeout = 30e3, keepalive } = {}) {
  const h = { Accept: 'application/json' }; if (body !== undefined) h['Content-Type'] = 'application/json';
  if (method !== 'GET') { const t = ls.get(CK); if (t) h['X-CSRF-Token'] = t; }
  const c = new AbortController(), id = setTimeout(() => c.abort(), timeout); let r, d = null;
  try { r = await nativeFetch(base + path + qs(query), { method, headers: h, credentials: 'include', signal: c.signal, keepalive, body: body === undefined ? undefined : JSON.stringify(body) }); const t = await r.text(); if (t) { try { d = JSON.parse(t); } catch { d = t; } } }
  catch (e) { throw new ApiError(e.name === 'AbortError' ? 408 : 0, SAY[e.name === 'AbortError' ? 408 : 0]); }
  finally { clearTimeout(id); }
  if (r.ok) return d;
  const reset = (typeof d?.detail === 'object' && d.detail?.reset_time_unix) || d?.reset_time_unix, after = Number(r.headers.get('retry-after'));
  throw new ApiError(r.status, message(r.status, d), d, reset ? reset * 1000 : after ? Date.now() + after * 1000 : null);
}
let refreshing = null;
export const refresh = () => (refreshing ||= send('POST', '/auth/refresh', { body: {} }).then(take).finally(() => { refreshing = null; }));
/** One call: adds cookies and the CSRF token, renews an expired session once, then gives up and signs out. */
async function call(method, path, o = {}) {
  if (method !== 'GET' && !o.open && !ls.get(CK)) await refresh().catch(() => {});
  try { return await send(method, path, o); }
  catch (e) {
    const stale = e.status === 403 && /^CSRF/.test(e.data?.detail); // the token here is older than the cookie
    if ((e.status !== 401 && !stale) || o.open) throw e;
    try { await refresh(); } catch (e2) { if (e2.status === 401 || e2.status === 403) setUser(null); throw e2.status === 0 || e2.status === 408 ? e2 : new ApiError(401, SAY[401]); }
    try { return await send(method, path, o); } catch (e3) { if (e3.status === 401) setUser(null); throw e3; }
  }
}
const get = (p, query, o) => call('GET', p, { query, ...o }), post = (p, body = {}, o) => call('POST', p, { body, ...o }), put = (p, body, o) => call('PUT', p, { body, ...o }), patch = (p, body) => call('PATCH', p, { body }), del = (p, query) => call('DELETE', p, { query });
const E = encodeURIComponent, me = () => user()?.id;

// Signing in answers with the person and the CSRF token. An older server leaves the token out, so ask for it.
const enter = async (d) => { ls.del(CK); ls.del(OK); take(d); if (!d?.csrf_token) await refresh().catch(() => {}); return d; };
export const auth = {
  signIn: (email, password) => post('/users/sign_in.json', { email, password }, { open: true }).then(enter),
  signUp: ({ email, password, questionId, answer }) => post('/users.json', { email, password, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC', ...(questionId ? { security_question_id: Number(questionId), security_answer: answer } : {}) }, { open: true }).then(enter),
  signOut: async () => { try { await del('/users/sign_out.json'); } finally { ls.set(OK, '1'); setUser(null); } },
  current: () => send('GET', '/users/current.json').then(take),
  /** Is the cookie still good? Same order as the current app: refresh first, then ask who this is. */
  // Logging out clears the cookies. If the server could not be reached at that moment they are still there, so remember the choice.
  async validate() { if (ls.get(OK)) return null; try { await refresh(); } catch (e) { if (e.status === 0 || e.status === 408 || e.status >= 500) throw e; try { await auth.current(); } catch (e2) { if (e2.status === 401 || e2.status === 403) setUser(null); else throw e2; } } return user(); },
  questions: () => get('/auth/security-questions', null, { open: true }),
  forgotStart: (email) => post('/auth/forget-password/initiate.json', { email }, { open: true }),
  forgotFinish: (email, answer, password) => post('/auth/forget-password/verify.json', { email, security_answer: answer, new_password: password }, { open: true })
};
export const server = { ping: () => send('GET', '/ping', { timeout: 15e3 }), health: () => send('GET', '/health') };
export const companies = {
  list: () => get('/companies'), one: (id) => get(`/companies/${E(id)}`), topics: (id) => get(`/companies/${E(id)}/topics`),
  status: () => get('/catalog/status'),
  hasQuestions: (id) => get(`/companies/${E(id)}/questions.json`, { limit: 1, sort: 'recency' }).then((r) => (Array.isArray(r) ? r.length : r?.questions?.length || 0) > 0)
};
export const questions = {
  /** Every row for one company. The screens use this one: the paged route below can skip rows (see README). */
  all: (company, f = {}) => get(`/companies/${E(company)}/questions.json`, { timeframe: f.timeframe, difficulty: f.difficulty, topics: f.topics, user_id: me() }),
  page: (company, f = {}) => get(`/companies/${E(company)}/questions`, { timeframe: f.timeframe, difficulty: f.difficulty, topics: f.topics, patterns: f.patterns, q: f.q, sort: f.sort || 'priority', cursor: f.cursor, limit: f.limit || 50 }),
  random: (company, f = {}) => get(`/companies/${E(company)}/questions/random.json`, { timeframe: f.timeframe, difficulty: f.difficulty, topics: f.topics, patterns: f.patterns, update: f.update, user_id: me() }),
  smart: (includeSolved = false) => get('/questions/random/smart', { include_solved: includeSolved }),
  one: (ref) => get(`/questions/${E(ref)}`, { user_id: me(), _t: Date.now() }), content: (id) => get(`/questions/${E(id)}/leetcode-content`),
  solve: (id, seconds) => call('POST', `/questions/${E(id)}/solve.json`, { query: { user_id: me() }, body: { time_spent_seconds: Math.max(0, Math.round(seconds || 0)) } }), unsolve: (id) => del(`/questions/${E(id)}/solve.json`, { user_id: me() }),
  hints: (id) => get(`/questions/${E(id)}/hints`), unlock: (id, level) => post(`/questions/${E(id)}/hints/${level}/unlock`, { override: false }, { timeout: 60e3 }),
  /** The short chat from the question list. Older servers answer {reply, usage}, newer ones {response}. */
  quick: (id, text) => post(`/questions/${E(id)}/chat.json`, { message: text }, { timeout: 60e3 }).then((r) => ({ text: r.reply ?? r.response ?? '', left: r.usage?.requests_left ?? null, of: r.usage?.request_limit ?? null }))
};
export const timer = {
  state: (id) => get(`/timer/${E(id)}/state`), start: (id) => post('/timer/start', { question_id: id }), stop: (id, o) => post('/timer/stop', { question_id: id }, o),
  /** The app calls this too, but the server has no such route yet. A 404 is expected and harmless. */
  reset: (id) => post('/timer/reset', { question_id: id })
};
export const tutor = {
  open: (id) => post('/tutor/session/initialize', { question_id: id }),
  update: (s, { elapsed, state, hints }, o) => post('/tutor/session/update', { session_id: s, elapsed_time: Math.round(elapsed), state, hints_used: hints }, o),
  end: (s, final, total) => post('/tutor/session/end', { session_id: s, final_state: final, total_time: Math.round(total) }),
  chat: ({ id, text, code, language, mode }) => post('/tutor/chat', { question_id: id, message: text, user_code: code || null, language: language || null, tutor_mode: mode }, { timeout: 90e3 }),
  reset: (id) => post('/tutor/reset', { question_id: id }), sessions: (limit = 20) => get('/tutor/sessions', { limit })
};
export const account = {
  analytics: () => get('/users/me/analytics'), streak: () => get('/users/me/streak'), recentCompanies: (limit = 5) => get('/analytics/user/recent-solved-companies', { limit }),
  // The server's reply to this one carries more than it should (a hash of the security answer), so it is dropped here.
  save: async (b) => { const u = user(); await patch('/users/me', b); if (u) setUser({ ...u, ...(b.timezone ? { timezone: b.timezone } : {}), ...(b.preferences ? { reducedMotion: Boolean(b.preferences.reduced_motion) } : {}), ...(b.security_question_id ? { questionId: b.security_question_id } : {}) }); },
  resetProgress: (company) => post('/users/reset_progress', { user_id: me(), ...(company ? { company_id: company } : {}) }), remove: async () => { await del('/users/me'); setUser(null); }
};
const A = '/api/admin';
export const admin = {
  dashboard: () => get('/analytics/admin/dashboard'), addSlugs: () => post(`${A}/migrate/slugs`), refreshCompany: (id) => post(`${A}/companies/${E(id)}/refresh`, {}, { timeout: 120e3 }), populateAll: () => post(`${A}/companies/populate-all`, {}, { timeout: 600e3 }),
  catalog: () => get(`${A}/catalog/status`), sources: () => get(`${A}/catalog/sources`, null, { timeout: 60e3 }), checkSource: (id) => post(`${A}/catalog/sources/${E(id)}/check`, {}, { timeout: 60e3 }), compareImports: (a, b) => get(`${A}/catalog/imports/${E(a)}/compare/${E(b)}`, null, { timeout: 120e3 }), imports: () => get(`${A}/catalog/imports`), importDetail: (id) => get(`${A}/catalog/imports/${E(id)}`, null, { timeout: 120e3 }),
  upload: (b) => post(`${A}/catalog/imports`, b, { timeout: 300e3 }), fetchSource: (company, source) => post(`${A}/catalog/fetch-source`, { company: company || null, source_id: source || null }, { timeout: 600e3 }), decide: (id, action, confirm) => post(`${A}/catalog/imports/${E(id)}/${action}`, { confirm: Boolean(confirm) }, { timeout: 600e3 }),
  feedback: (status) => get(`${A}/feedback`, { status }), setFeedback: (id, status) => patch(`${A}/feedback/${E(id)}`, { status }), benchmark: () => get(`${A}/evals/benchmark`), compare: (b) => post(`${A}/evals/compare`, b, { timeout: 300e3 }),
  importQuestions: (step, raw, list) => post(`${A}/import/graphql-dump/${step}`, { raw, list_name: list, source: 'leetcode_favorites' }, { timeout: 120e3 }),
  importCompany: (step, raw, company, timeframe, skipSolved) => post(`${A}/import/graphql-dump/company-${step}`, { raw, company_id: company, timeframe, exclude_solved: skipSolved }, { timeout: 120e3 }),
  questions: (f) => get(`${A}/questions`, f), edit: (id, b) => patch(`${A}/questions/${E(id)}`, b), remove: (id) => post(`${A}/questions/${E(id)}/mark-removed`), restore: (id) => post(`${A}/questions/${E(id)}/unremove`), logs: (f) => get(`${A}/audit-logs`, f)
};

// ---- tutor models and the learner's own keys ----
export const llm = {
  get: () => get('/users/me/llm'), saveKey: (p, k) => put(`/users/me/llm/keys/${E(p)}`, { api_key: k }), removeKey: (p) => del(`/users/me/llm/keys/${E(p)}`),
  choose: (b) => put('/users/me/llm/preferences', b)
};
// ---- what the learner is writing, kept on the account too ----
export const workspaces = {
  load: (id) => get(`/questions/${E(id)}/workspace`), save: (id, version, fields, o) => put(`/questions/${E(id)}/workspace`, { base_version: version, ...fields }, o), clear: (id) => del(`/questions/${E(id)}/workspace`),
  snapshots: (id) => get(`/questions/${E(id)}/snapshots`), keep: (id, b) => post(`/questions/${E(id)}/snapshots`, b), removeSnapshot: (sid) => del(`/snapshots/${E(sid)}`), compare: (before, after) => get('/snapshots/compare', { before, after }),
  finish: (id, b, o) => post(`/questions/${E(id)}/attempts/finish`, b, o), timeline: (id) => get(`/questions/${E(id)}/timeline`)
};
export const prep = {
  companies: (f) => get('/prep/companies', f), plan: () => get('/prep/queue'), build: (b) => post('/prep/queue', b), change: (id, action) => post(`/prep/queue/${E(id)}`, { action }),
  revisions: () => get('/review'), postpone: (id, days = 1) => post(`/review/${E(id)}/postpone`, { days }), map: () => get('/learning/map'), paths: () => get('/learning/paths'), topic: (node) => get(`/learning/nodes/${E(node)}/problems`),
  report: (days) => get('/reports/preparation', { days })
};
const SLOW = { timeout: 120e3 }; // a model writes these
export const practice = {
  startPattern: (company) => post('/practice/pattern-challenges', company ? { company } : {}, SLOW), guess: (id, b) => post(`/practice/pattern-challenges/${E(id)}/answer`, b),
  constraint: (qid) => post(`/questions/${E(qid)}/challenges/constraint`, {}, SLOW), answerConstraint: (id, answer) => post(`/practice/constraints/${E(id)}/answer`, { answer }),
  cases: (qid) => get(`/questions/${E(qid)}/edge-cases`), addCase: (qid, b) => post(`/questions/${E(qid)}/edge-cases`, b), suggestCases: (qid) => post(`/questions/${E(qid)}/edge-cases/suggest`, {}, SLOW), observe: (id, b) => patch(`/practice/edge-cases/${E(id)}`, b), removeCase: (id) => del(`/practice/edge-cases/${E(id)}`),
  explanations: (qid) => get(`/questions/${E(qid)}/explanations`), explain: (qid, b) => post(`/questions/${E(qid)}/explanations`, b, SLOW)
};
export const memory = {
  observations: () => get('/memory/observations'), editObservation: (id, b) => patch(`/memory/observations/${E(id)}`, b),
  mistakes: () => get('/memory/mistakes'), addMistake: (b) => post('/memory/mistakes', b), suggestMistakes: (qid) => post(`/questions/${E(qid)}/mistakes/suggest`, {}, SLOW), editMistake: (id, b) => patch(`/memory/mistakes/${E(id)}`, b), removeMistake: (id) => del(`/memory/mistakes/${E(id)}`),
  cards: () => get('/memory/flashcards'), addCard: (b) => post('/memory/flashcards', b), cardFrom: (mistake) => post(`/memory/mistakes/${E(mistake)}/flashcard`), editCard: (id, b) => patch(`/memory/flashcards/${E(id)}`, b), reviewCard: (id, result) => post(`/memory/flashcards/${E(id)}/review`, { result }), removeCard: (id) => del(`/memory/flashcards/${E(id)}`)
};
export const interviews = {
  list: () => get('/interviews'), start: (b) => post('/interviews', b, SLOW), get: (id) => get(`/interviews/${E(id)}`), advance: (id, from) => post(`/interviews/${E(id)}/advance`, { from_stage: from }),
  pause: (id) => post(`/interviews/${E(id)}/pause`), resume: (id) => post(`/interviews/${E(id)}/resume`), say: (id, b) => post(`/interviews/${E(id)}/messages`, b, SLOW), finish: (id, b) => post(`/interviews/${E(id)}/finish`, b),
  replay: (id) => get(`/interviews/${E(id)}/replay`), retrospective: (id) => post(`/interviews/${E(id)}/retrospective`, {}, SLOW)
};
export const hintFeedback = (qid, level, b) => post(`/questions/${E(qid)}/hints/${level}/feedback`, b);

// ---- keep the server awake and the session fresh, on the current app's schedule ----
export function keepAlive({ slow, awake, gone }) {
  let last = 0, busy = false;
  const ping = async () => {
    if (busy || document.hidden || Date.now() - last < 25 * 60e3) return; busy = true; let said = false; const t0 = Date.now(), id = setTimeout(() => { said = true; slow?.(); }, 500);
    while (Date.now() - t0 < 15e3) { try { await server.ping(); last = Date.now(); break; } catch { await new Promise((r) => setTimeout(r, 750)); } }
    clearTimeout(id); if (Date.now() - last > 20e3) { last = Date.now() - 24 * 60e3; gone?.(); } else if (said) awake?.(); busy = false;
  };
  ['pointermove', 'pointerdown', 'keydown', 'touchstart'].forEach((e) => addEventListener(e, ping, { passive: true })); document.addEventListener('visibilitychange', ping);
  setInterval(() => { if (user() && !document.hidden) refresh().catch(() => {}); }, 10 * 60e3);
}
