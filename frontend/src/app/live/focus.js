// The workspace on a real question: text and starter code from the server, time and help kept there too.
import { $, $$, esc, announce, openDialog, toast } from '../../lib/ui.js';
import { attachPracticeEditor } from '../../lib/practice.js';
import { HINT_LEVELS, TUTOR_MODES } from '../../lib/data.js';
import { clock } from '../../lib/session.js';
import * as api from '../../assets/js/api.js';
import { workspace } from '../focus.js';
import { work, cleanHTML, plain, prose, safeLink } from './model.js';
import { page, keep, forget, loginLink, until, problem, NO_LIMIT } from './page.js';
import { syncWorkspace } from './sync.js';
import { day, OUTCOME } from './kit.js';

export const MODEL_NOTE = 'Written by an AI model. It can be wrong.';
const MODE = (k) => (k === 'interviewer' ? 'interview' : k);
const ASKS = [['A hint to start', 'Can you give me a hint to help me get started?'], ['The approach', 'Can you explain the general approach to solve this problem?'], ['Edge cases', 'What are the important edge cases I should consider?'], ['Time and space', 'Can you explain the time and space complexity of the optimal solution?'], ['Test my idea', 'Can you help me test if my solution approach is correct?'], ['Improve my draft', 'Can you suggest optimizations for my current solution?'], ['Concepts to know', 'Can you explain the underlying concepts and data structures needed for this problem?'], ['Similar questions', 'Can you suggest similar problems I should practice?']];
const REPORT = [['incorrect', 'It’s wrong'], ['excessive', 'Gave away too much'], ['irrelevant', 'Not about this problem'], ['confusing', 'Confusing']];
const reportHTML = (level) => `<details class="fbk"><summary class="tlink">Report a problem with this hint</summary><label class="small muted" for="fbk-${level}">What happened (optional)</label><input class="inp" id="fbk-${level}" maxlength="500" autocomplete="off"><div class="cs" role="group" aria-label="What kind of problem">${REPORT.map(([k, l]) => `<button class="chip" type="button" data-report="${k}" data-at="${level}">${l}</button>`).join('')}</div></details>`;
const who = (m) => TUTOR_MODES.find((x) => MODE(x.key) === m)?.label || 'Tutor';
export const turnHTML = (t) => `<li class="turn"><p class="turn-ask">${esc(t.ask)}</p><div class="md-b">${prose(t.text)}</div><p class="sim">${esc(who(t.mode))}. ${MODEL_NOTE}</p></li>`;
const hintHTML = (h, i, n) => `<li class="hint" data-level="${h.level}"><details${i === n - 1 ? ' open' : ''}><summary><h3>Level ${h.level}: ${esc(h.name)}</h3></summary><div tabindex="-1">${h.text ? `<div class="md-b hint-text">${prose(h.text)}</div><p class="sim">${MODEL_NOTE}</p>${reportHTML(h.level)}` : `<p>You opened this level before, on another device or browser.</p><button class="btn btn-sm" type="button" data-hint-load="${h.level}" style="margin-top:10px">Show it here</button>`}</div></details></li>`;

export const focus = page({ title: 'Question', nav: 'focus',
  async load(ctx) {
    const q = await api.questions.one(ctx.params.ref); let c = null;
    try { c = await keep(`content:${q.id}`, 36e5, () => api.questions.content(q.id)); } catch (e) { c = { failed: e }; }
    return { q, c };
  },
  view(ctx, { q, c }, { again }) {
    const w = work(), key = q.titleSlug || q.id, me = api.user(), html = c.failed ? '' : cleanHTML(c.content), link = safeLink(q.link);
    w.prepare(key, q, c.codeSnippets); const s = w.get(key), m = s.meta;
    const facts = `<p class="qx">${m.company ? `<span>${esc(m.company)}</span>` : ''}${q.topics ? `<span>${esc(q.topics)}</span>` : ''}${link ? `<a class="tlink" href="${esc(link)}" target="_blank" rel="noopener noreferrer">Open on LeetCode</a>` : ''}</p>`;
    return workspace(ctx, {
      practice: w, slug: key, ref: q.id, title: q.title, difficulty: m.difficulty, back: m.companyRef ? [m.companyRef, m.company || 'the list'] : ['', 'Questions'],
      short: html ? plain(c.content) : `${q.title}. The full text didn’t load.`,
      full: `${html ? `<div class="lc">${html}</div>` : `<p class="bq">${esc(q.title)}</p><p class="muted" style="margin-top:14px">${c.failed ? `${esc(c.failed.message)} ` : ''}The question text isn’t available here right now. ${link ? 'You can read it on LeetCode and still write, save and ask for help here.' : 'You can still write a draft and notes.'}</p>${c.failed ? '<p><button class="btn btn-sm" type="button" data-text-again>Load the text again</button></p>' : ''}`}${facts}`,
      langs: s.langs, modes: TUTOR_MODES.map((x) => [MODE(x.key), x.label]),
      notesText: 'Get notes on the draft as it stands. It isn’t a grade, and a copy of the draft is kept first. The draft is sent to the tutor.',
      versionNote: me ? 'A copy you keep is also saved to your account. Compare saved versions under Review.' : 'Copies are kept in this browser.',
      canLeave: Boolean(me),
      planExtra: '<div class="first" data-first hidden><p class="small muted">Your first approach, kept as you wrote it</p><p data-first-text></p></div>',
      onKeep: (code, language) => { if (me && code.trim()) api.workspaces.keep(q.id, { code: code.slice(0, 20000), language: language === 'plain' ? '' : language, label: 'Copy you kept' }).catch((e) => toast(`Kept in this browser. ${e.message}`)); },
      onStartOver: () => { if (me) api.workspaces.clear(q.id).catch(() => toast('Your account copy could not be cleared, so it may come back.')); },
      banner: q.solved ? '<div class="res" data-solved><p>You logged this as solved.</p><button class="btn btn-sm" type="button" data-unsolve>Mark as not solved</button></div>' : me ? '' : `<div class="res"><p>You’re not logged in. Your draft is saved in this browser. Help, time and solved marks need an account.</p><a class="btn btn-sm btn-1" href="${esc(loginLink(`/focus/${q.id}`))}">Log in</a></div>`,
      finishExtra: '<p class="fin-t">Time on this question: <b data-timer></b> <button class="tlink" type="button" data-timer-reset>Reset</button></p>',
      tutorExtra: `<details class="asks"><summary>Common questions</summary><div class="cs">${ASKS.map(([l], i) => `<button class="chip" type="button" data-ask-one="${i}">${l}</button>`).join('')}</div></details><p class="small muted">Replies stay within the help level you’ve opened. The full solution is level 6, under Levels.</p><p data-clear-row hidden><button class="tlink" type="button" data-tutor-clear>Clear this conversation</button></p>`,
      renderHint: hintHTML, renderTurn: turnHTML, renderFeedback: (f) => `<h3 tabindex="-1">Notes on your draft</h3><div class="md-b">${prose(f.text)}</div><p class="sim">${MODEL_NOTE}</p>`,
      bind: (root, p, k, opts) => bindLive(root, w, k, { ...opts, q, again })
    });
  } });

function bindLive(root, w, key, o) {
  const { q } = o, me = api.user(), id = q.id, off = []; let alive = true, dirty = false, saveT, sid = null, state = 'not_started', solved = Boolean(q.solved);
  const on = (el, ev, fn, x) => { if (el) { el.addEventListener(ev, fn, x); off.push(() => el.removeEventListener(ev, fn, x)); } };
  w.begin(key); const S = () => w.get(key);
  const quiet = (p) => p.catch((e) => { if (e.status !== 401) console.info('[GrindMate]', e.message); });
  const fail = (el, e, retry) => { if (!el) return toast(e.message); el.hidden = false; el.dataset.k = 'error'; el.innerHTML = `<p class="err-msg" role="alert">${esc(e.status === 401 ? 'Log in to ask for help. Your draft stays here.' : e.message)}${esc(until(e))}</p>${e.status === 401 ? `<a class="btn btn-sm btn-1" href="${esc(loginLink(`/focus/${id}`))}">Log in</a>` : e.status === 429 ? '<a class="tlink" href="#/profile">Use your own key</a>' : '<button type="button" class="retry" data-retry>Try again</button>'}`; $('[data-retry]', el)?.addEventListener('click', () => { el.hidden = true; retry(); }); };
  const busy = (b, v) => { if (b) { b.setAttribute('aria-disabled', String(v)); b.classList.toggle('is-busy', v); } };

  // ---- draft: saved in this browser as you type ----
  const ed = $('[data-ed]', root), gut = $('[data-ed-gutter]', root), stat = $('[data-ed-status]', root), lang = $('[data-ed-lang]', root);
  const lines = () => { const n = ed.value.split('\n').length; if (gut.childElementCount !== n) gut.innerHTML = Array.from({ length: n }, (_, i) => `<span>${i + 1}</span>`).join(''); gut.scrollTop = ed.scrollTop; };
  const at = () => ({ start: ed.selectionStart, end: ed.selectionEnd, top: ed.scrollTop });
  const flush = () => { if (!alive) return; clearTimeout(saveT); if (dirty) { w.saveDraft(key, ed.value, at()); dirty = false; stat.textContent = 'Saved in this browser'; if (state !== 'attempting' && !solved) setState('attempting'); keepFirst(); sync?.queue(); o.onSaved?.(S()); } else if (document.activeElement === ed) w.saveCaret(key, at()); };
  const load = () => { const s = S(); ed.value = s.drafts[s.lang] ?? ''; const c = s.caret, e = ed.value.trimEnd().length; ed.setSelectionRange(c?.start ?? e, c?.end ?? e); lines(); if (c?.top) ed.scrollTop = c.top; stat.textContent = s.touched ? 'Saved in this browser' : 'Saves in this browser as you type'; };
  const focusEditor = () => { const c = S().caret; ed.focus({ preventScroll: true }); if (c) ed.setSelectionRange(c.start, c.end); };
  lang.value = S().lang; load(); const handle = attachPracticeEditor(ed);
  on(ed, 'input', () => { dirty = true; stat.textContent = 'Saving…'; lines(); clearTimeout(saveT); saveT = setTimeout(flush, 300); }); on(ed, 'blur', flush); on(ed, 'scroll', () => { gut.scrollTop = ed.scrollTop; });
  on(lang, 'change', () => { flush(); w.setLang(key, lang.value); load(); sync?.queue(); announce(`Editor switched to ${lang.selectedOptions[0].text}. Your other draft is kept.`); });
  const notes = $('[data-notes]', root); notes.value = S().notes; on(notes, 'input', () => { w.saveNotes(key, notes.value); sync?.queue(); o.onChange?.('notes'); });
  // ---- approach first: what was planned before any code is kept for comparing later ----
  const firstBox = $('[data-first]', root);
  const drawFirst = () => { const v = S().approach?.initial; firstBox.hidden = !v || v === S().notes; $('[data-first-text]', firstBox).textContent = v || ''; };
  function keepFirst() { const s = S(); if (!s.approach?.initial && s.notes.trim()) { w.setApproach(key, 'initial', s.notes.trim()); sync?.queue(); drawFirst(); } }
  on(notes, 'blur', drawFirst); $$('[data-write]', root).forEach((b) => on(b, 'click', keepFirst));
  const sync = me ? syncWorkspace({ w, key, id, onStatus: (text) => { stat.textContent = text; }, onApply: () => { dirty = false; lang.value = S().lang; load(); notes.value = S().notes; drawFirst(); o.onChange?.('sync'); } }) : null;
  on(stat, 'click', () => sync?.resolve());
  const retext = $('[data-text-again]', root); on(retext, 'click', () => { flush(); forget(`content:${id}`); o.again(); });

  // ---- time: the server keeps it, this counts between answers ----
  const clocks = $$('[data-timer]', root), tt = $('[data-timer-toggle]', root); let base = me ? 0 : S().elapsed, t0 = null;
  const elapsed = () => Math.floor(base + (t0 ? (Date.now() - t0) / 1000 : 0));
  const draw = () => { const n = elapsed(); clocks.forEach((c) => { c.textContent = clock(n); }); w.setElapsed(key, n); };
  const syncT = () => { tt.setAttribute('aria-pressed', String(!t0)); tt.setAttribute('aria-label', t0 ? 'Pause the timer' : 'Resume the timer'); tt.dataset.k = t0 ? 'running' : 'paused'; draw(); };
  const setT = (d, run) => { if (d) base = Number(d.elapsed_seconds) || 0; else base = elapsed(); t0 = run ? Date.now() : null; if (alive) syncT(); };
  const start = async () => { if (!me) return setT(null, true); try { setT(await api.timer.start(id), true); } catch { setT(null, true); } };
  const stop = async () => { if (!me) return setT(null, false); try { setT(await api.timer.stop(id), false); } catch { setT(null, false); } };
  (async () => { if (me) { try { const d = await api.timer.state(id); if (!alive) return; setT(d, d.is_running && !solved); if (!d.is_running && !solved) await start(); else if (d.is_running && solved) await stop(); return; } catch { base = S().elapsed; } } if (alive) setT(null, !solved); })();
  const ticker = setInterval(() => { if (t0) draw(); }, 1000); syncT();
  on(tt, 'click', () => (t0 ? stop() : start()));
  on($('[data-timer-reset]', root), 'click', async (e) => { const b = e.currentTarget; busy(b, true); const run = Boolean(t0); if (me) { if (run) await quiet(api.timer.stop(id)); await quiet(api.timer.reset(id)); } base = 0; t0 = run ? Date.now() : null; if (alive) { syncT(); busy(b, false); toast('Timer is back to zero on this screen.'); } });

  // ---- tutor session: a record of time, help and outcome ----
  const report = (x) => (sid ? quiet(api.tutor.update(sid, { elapsed: elapsed(), state, hints: S().hints }, x)) : null);
  function setState(v) { state = v; report(); }
  if (me) quiet(api.tutor.open(id).then((d) => { sid = d.session_id; }));

  // ---- levels of help ----
  const list = $('[data-hints]', root), next = $('[data-hint-next]', root), conf = $('[data-hint-confirm]', root), herr = $('[data-hint-error]', root);
  const drawHints = () => { const s = S(), h = w.revealed(key), n = s.hints, up = HINT_LEVELS[n]; list.innerHTML = h.map((x, i) => hintHTML(x, i, h.length)).join(''); $('[data-hint-empty]', root).hidden = n > 0; $('[data-hint-count]', root).textContent = `${n} of 6`; $('[data-hint-next-label]', root).textContent = up ? `Show level ${up.level}: ${up.name}` : 'All six levels shown'; next.disabled = !up; $$('[data-hint-step]', root).forEach((x) => { const l = Number(x.dataset.hintStep); x.dataset.k = l <= n ? 'open' : l === n + 1 ? 'next' : 'closed'; }); root.dataset.hints = String(n); };
  let opening = false;
  const open = async (level, btn) => {
    if (opening) return; opening = true; flush(); busy(btn, true); herr.hidden = true; conf.hidden = true; announce('Asking for the next level.');
    try { const d = await api.questions.unlock(id, level); if (!alive) return; w.addHint(key, level, d.hint_content); forget('analytics'); drawHints(); drawBudget(); report(); announce(`Level ${level}, ${HINT_LEVELS[level - 1].name}, is now shown. Your draft has not changed.`); o.onHint?.(level, null, $(`[data-level="${level}"]`, list)); o.onChange?.('hint'); }
    catch (e) { if (!alive) return; const l = e.data?.detail?.unlocked_levels; if (e.status === 403 && Array.isArray(l)) { w.syncHints(key, l); drawHints(); } fail(herr, e, () => open(S().hints + 1, next)); }
    finally { opening = false; busy(btn, false); }
  };
  on(next, 'click', () => { const n = S().hints; if (n >= 6) return; if (n === 5) { conf.hidden = false; $('[data-hint-no]', conf).focus(); return; } open(n + 1, next); });
  const back = () => { conf.hidden = true; next.focus(); }; on($('[data-hint-yes]', conf), 'click', () => open(6, next)); on($('[data-hint-no]', conf), 'click', back); on(conf, 'keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); back(); } });
  on(list, 'click', (e) => { const b = e.target.closest('[data-hint-load]'); if (b) open(Number(b.dataset.hintLoad), b); });
  on(list, 'click', async (e) => { const b = e.target.closest('[data-report]'); if (!b) return; const panel = b.closest('.fbk'); busy(b, true);
    try { await api.hintFeedback(id, Number(b.dataset.at), { kind: b.dataset.report, note: $('input', panel).value.trim() }); panel.outerHTML = '<p class="sim" role="status">Recorded for review. Thank you.</p>'; announce('Your report was recorded.'); }
    catch (x) { toast(x.message); busy(b, false); } });
  if (me) quiet(api.questions.hints(id).then((d) => { if (!alive) return; w.syncHints(key, d.unlocked_levels || []); drawHints(); o.onChange?.('hint'); }));

  // ---- tutor ----
  const sel = $('[data-tutor-mode-select]', root), box = $('[data-tutor-input]', root), log = $('[data-tutor-log]', root), terr = $('[data-tutor-error]', root), sendB = $('[data-tutor-send]', root), clearRow = $('[data-clear-row]', root), budget = $('[data-budget]', root);
  if (![...sel.options].some((x) => x.value === S().mode)) w.setMode(key, 'socratic'); sel.value = S().mode; on(sel, 'change', () => w.setMode(key, sel.value));
  box.value = S().tutorInput || ''; on(box, 'input', () => w.saveTutorInput(key, box.value)); on(box, 'keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); say(box.value.trim()); } });
  const drawTurns = () => { const t = S().turns; log.innerHTML = [...t].map(turnHTML).join(''); clearRow.hidden = !t.length; };
  const setBudget = (n) => { budget.textContent = n == null ? '' : n >= NO_LIMIT ? 'No daily limit' : `${n} requests left today`; };
  const drawBudget = () => (me ? quiet(keep('analytics', 60e3, api.account.analytics).then((a) => { if (alive) setBudget(a.rate_budget?.byok_enabled ? NO_LIMIT : a.rate_budget?.requests_remaining); })) : (budget.textContent = 'Log in to ask'));
  const chat = (text, mode) => api.tutor.chat({ id, text, mode, code: ed.value, language: S().lang === 'plain' ? '' : S().lang });
  let talking = false;
  const say = async (text) => {
    if (talking) return; if (!text) { terr.hidden = false; terr.dataset.k = 'error'; terr.innerHTML = '<p class="err-msg" role="alert">Write a question first, even a rough one.</p>'; box.focus(); return; }
    talking = true; flush(); busy(sendB, true); terr.hidden = true; const wait = document.createElement('li'); wait.className = 'turn'; wait.innerHTML = `<p class="turn-ask">${esc(text)}</p><p class="muted">Waiting for a reply…</p>`; log.append(wait); wait.scrollIntoView({ block: 'nearest' }); announce('Asking the tutor.');
    try { const d = await chat(text, sel.value); if (!alive) { w.addTurn(key, { ask: text, text: d.response_text, mode: sel.value }); return; } if (box.value.trim() === text) box.value = ''; const keepText = box.value; w.addTurn(key, { ask: text, text: d.response_text, mode: sel.value }); w.saveTutorInput(key, keepText); forget('analytics'); drawTurns(); setBudget(d.requests_remaining); log.lastElementChild?.scrollIntoView({ block: 'nearest' }); announce('The tutor replied.'); o.onChange?.('turn'); }
    catch (e) { if (alive) { drawTurns(); if (!box.value) { box.value = text; w.saveTutorInput(key, text); } fail(terr, e, () => say(text)); if (e.status === 429) setBudget(0); } }
    finally { talking = false; busy(sendB, false); }
  };
  on(sendB, 'click', () => say(box.value.trim()));
  $$('[data-ask-one]', root).forEach((b) => on(b, 'click', () => say(ASKS[Number(b.dataset.askOne)][1])));
  on($('[data-tutor-clear]', root), 'click', async () => { try { await api.tutor.reset(id); w.clearTurns(key); drawTurns(); drawFb(); box.focus(); toast('Conversation cleared.'); } catch (e) { fail(terr, e, () => $('[data-tutor-clear]', root).click()); } });

  // ---- notes on the draft: the tutor's code review mode ----
  const fb = $('[data-fb]', root), fbB = $('[data-fb-request]', root); const drawFb = () => { const f = S().feedback; fb.hidden = !f; if (f) { fb.dataset.k = 'ready'; fb.innerHTML = o.renderFeedback(f); } };
  const review = async () => { if (fbB.classList.contains('is-busy')) return; flush(); w.keep(key, 'feedback'); busy(fbB, true); fb.hidden = false; fb.dataset.k = 'loading'; fb.innerHTML = '<p class="fb-loading">Reading your draft…</p>'; announce('Asking for notes on your draft.');
    try { const d = await chat('Can you review my code and provide feedback?', 'code_review'); w.addNotesOnDraft(key, d.response_text); if (!alive) return; forget('analytics'); setBudget(d.requests_remaining); drawFb(); $('h3', fb).focus(); announce('Notes on your draft are ready.'); if (!solved) setState('review'); o.onChange?.('feedback'); } catch (e) { if (alive) { fail(fb, e, review); $('[data-retry]', fb)?.focus(); } } finally { busy(fbB, false); } };
  on(fbB, 'click', review);

  // ---- how it went ----
  const dlg = $('[data-outcome-dialog]', root), done = $('[data-done]', root);
  let endKey = '';
  const finish = async (v) => {
    keepFirst(); sync?.flush();
    if (!me) { if (v === 'solved') { toast('Log in to record it as solved. Your draft is saved here.'); return; } w.setOutcome(key, v); setState(v); return o.onOutcome?.(v); }
    busy(done, true); done.textContent = 'Saving…'; const n = elapsed(); await stop();
    try {
      // The same key on a retry means the server records this ending once.
      const a = await api.workspaces.finish(id, { outcome: v, seconds: n, client_key: endKey });
      solved = v === 'solved'; w.setOutcome(key, v); state = v; await report(); if (sid) await quiet(api.tutor.end(sid, v, n)); sid = null; forget('list:', 'analytics', 'streak', 'recent', 'sessions');
      toast(`${OUTCOME[a.outcome] || 'Recorded'}.${a.review_due_on ? ` Back for revision on ${day(a.review_due_on)}.` : ''}`);
      if (alive) o.onOutcome?.(v);
    } catch (e) { if (alive) { toast(`It wasn’t recorded. ${e.message}`); start(); } } finally { busy(done, false); done.textContent = 'Finish'; }
  };
  on(done, 'click', () => { flush(); draw(); endKey = crypto.randomUUID(); openDialog(dlg, { opener: done, onClose: (v) => { if (['solved', 'stuck', 'abandoned'].includes(v)) finish(v); } }); });
  $$('[data-outcome]', dlg).forEach((b) => on(b, 'click', () => dlg.close(b.dataset.outcome)));
  on($('[data-unsolve]', root), 'click', async (e) => { const b = e.currentTarget; busy(b, true); try { await api.questions.unsolve(id); solved = false; w.reopen(key); setState('not_started'); forget('list:', 'analytics', 'streak', 'recent'); if (alive) { $('[data-solved]', root).remove(); focusEditor(); start(); o.onChange?.('outcome'); toast('Marked as not solved.'); } } catch (x) { busy(b, false); toast(`That didn’t save. ${x.message}`); } });

  // ---- solved on another device? Look again when the learner comes back. ----
  let seen = Date.now(); const look = async () => { if (document.hidden || Date.now() - seen < 15e3) return; seen = Date.now(); try { const n = await api.questions.one(id); if (alive && Boolean(n.solved) !== solved) { flush(); o.again(); } } catch {} };
  on(document, 'visibilitychange', () => { if (document.hidden) { flush(); sync?.flush({ keepalive: true }); report({ keepalive: true }); } else look(); }); on(window, 'focus', look); on(window, 'pagehide', () => { flush(); sync?.flush({ keepalive: true }); report({ keepalive: true }); if (me && t0) quiet(api.timer.stop(id, { keepalive: true })); });
  const pulse = setInterval(() => quiet(api.server.health()), 14 * 60e3);
  drawHints(); drawTurns(); drawFb(); drawBudget(); drawFirst(); sync?.load();
  return { flush, focusEditor, editor: ed, destroy() { flush(); draw(); sync?.destroy(); if (me) { if (t0) quiet(api.timer.stop(id)); report(); } alive = false; clearInterval(ticker); clearInterval(pulse); clearTimeout(saveT); handle?.destroy?.(); off.forEach((f) => f()); } };
}
