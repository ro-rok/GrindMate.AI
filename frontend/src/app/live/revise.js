// What to come back to: due revisions, flashcards, the mistake notebook, and what the record shows.
// An AI suggestion stays a suggestion until the learner confirms it.
import { $, $$, esc, announce, bindTabs, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { page, num, pl } from './page.js';
import { work } from './model.js';
import { E, need, hard, forms, head, input, area, select, empty, day, diffTag, OUTCOME } from './kit.js';

const CATEGORY = { understanding: 'Understanding', approach: 'Approach', edge_case: 'Edge case', complexity: 'Complexity', implementation: 'Implementation', off_by_one: 'Off by one', other: 'Other' };
let find = '', kind = 'all'; // kept while the screen redraws after a change
const STATES = [['open', 'Open'], ['reviewing', 'Reviewing'], ['resolved', 'Resolved']];
const stateOf = (m) => (m.status === 'suggested' ? 'suggested' : m.review_status);

// Where a question stands on the 3, 7, 21 day climb.
const climb = (stage, gaps) => `<p class="rv-climb"><span class="k-sr">Step ${Math.min(stage, gaps.length)} of ${gaps.length}. </span>${gaps.map((d, i) => `<span${i < stage ? ' class="is-done"' : i === stage ? ' class="is-next"' : ''}>${d} d</span>`).join('')}</p>`;
const revision = (gaps) => (i) => `<li class="rv-item" data-q="${esc(i.question_id)}"><div class="rv-top"><h3><a class="row-t" href="#/focus/${E(i.question_id)}">${esc(i.title)}</a></h3>${diffTag(i.difficulty)}</div>
<p class="small muted">Last time: ${esc((OUTCOME[i.last_outcome] || 'recorded').toLowerCase())}${i.last_level ? `, level ${i.last_level} help` : ''}. ${esc(i.reason || '')}</p>
<p class="rv-goal"><b>Goal:</b> ${esc(i.goal || '')}</p>
<div class="rv-foot">${climb(i.stage || 0, gaps)}<div class="acts"><button class="btn btn-sm" type="button" data-postpone>Tomorrow<span class="k-sr">: ${esc(i.title)}</span></button><a class="btn btn-sm btn-1" href="#/focus/${E(i.question_id)}">Solve it<span class="k-sr">: ${esc(i.title)}</span></a></div></div></li>`;
const coming = (list) => {
  const days = new Map(); list.forEach((i) => days.set(i.due_on, [...(days.get(i.due_on) || []), i]));
  return `<ol class="rv-trail">${[...days].map(([d, items]) => `<li><p class="small muted">${day(d)}</p><ul>${items.map((i) => `<li data-q="${esc(i.question_id)}"><a href="#/focus/${E(i.question_id)}">${esc(i.title)}</a></li>`).join('')}</ul></li>`).join('')}</ol>`;
};
// One card at a time, so the answer to the next one stays out of sight.
const card = (c, n) => `<li class="rv-card" data-card="${esc(c.id)}"${n ? ' hidden' : ''}><p class="rv-front pre">${esc(c.front)}</p><p class="pre back" hidden>${esc(c.back)}</p><div class="acts"><button class="btn btn-1" type="button" data-flip>Show answer</button><button class="btn" type="button" data-grade="again" hidden>Again tomorrow</button><button class="btn btn-1" type="button" data-grade="good" hidden>I knew it</button></div></li>`;
const deck = (cards) => `<section class="rv-sec" aria-labelledby="rv-deck"><div class="rv-h"><h2 id="rv-deck">Cards due</h2><p class="small muted" data-count>1 of ${cards.length}</p></div><div class="rv-bar" aria-hidden="true">${cards.map(() => '<i></i>').join('')}</div><ul>${cards.map(card).join('')}</ul><p class="small muted" data-last role="status"></p></section>`;
const editor = (name, [formName, fields]) => `<details class="edit"><summary class="tlink">Edit<span class="k-sr"> ${esc(name)}</span></summary><form data-f="${formName}" novalidate>${fields}<div class="acts"><button class="btn btn-sm btn-1" type="submit">Save changes</button></div></form></details>`;
const searchText = (m) => [m.title, m.description, m.correction, CATEGORY[m.category], m.title_of_problem].filter(Boolean).join(' ').toLowerCase();
const mistakeEditor = (m) => editor(m.title, ['editm', `${input(`et-${m.id}`, 'title', 'In a few words', { value: m.title, max: 120, required: true })}${select(`ec-${m.id}`, 'category', 'Kind', Object.entries(CATEGORY), m.category)}${area(`ed-${m.id}`, 'description', 'What happened', { value: m.description || '', max: 600, rows: 2 })}${area(`ex-${m.id}`, 'correction', 'What to do instead', { value: m.correction || '', max: 600, rows: 2 })}`]);
const mistake = (m) => {
  const ask = m.status === 'suggested';
  const acts = ask ? `<button class="btn btn-sm btn-1" type="button" data-confirm>Confirm<span class="k-sr"> ${esc(m.title)}</span></button>` : `<label class="k-sr" for="rs-${esc(m.id)}">Where you are with ${esc(m.title)}</label><select class="inp inp-sm" id="rs-${esc(m.id)}" data-status>${STATES.map(([v, l]) => `<option value="${v}"${v === m.review_status ? ' selected' : ''}>${l}</option>`).join('')}</select><button class="btn btn-sm" type="button" data-to-card>Make a flashcard</button>`;
  return `<li class="rv-item${ask ? ' is-ask' : ''}" data-mistake="${esc(m.id)}" data-state="${stateOf(m)}" data-find="${esc(searchText(m))}">${ask ? '<p class="rv-flag">Suggested by AI, not yet confirmed.</p>' : ''}<h3><b>${esc(m.title)}</b></h3>
<p class="small muted">${CATEGORY[m.category] || m.category}${m.title_of_problem ? `, <a class="tlink" href="#/focus/${E(m.question_id)}">${esc(m.title_of_problem)}</a>` : ''}${!ask && m.source === 'ai' ? '. Confirmed by you' : ''}</p>
${m.description ? `<p>${esc(m.description)}</p>` : ''}${m.correction ? `<p class="rv-fix"><b>Instead:</b> ${esc(m.correction)}</p>` : ''}
<div class="rv-foot"><div class="acts">${acts}</div><button class="tlink" type="button" data-drop>${ask ? 'Dismiss' : 'Delete'}<span class="k-sr"> ${esc(m.title)}</span></button></div>${mistakeEditor(m)}</li>`;
};
const listed = (x, due) => `<li class="rv-item" data-card="${esc(x.id)}"><p class="small ${due ? 'rv-now' : 'muted'}">${due ? 'Due now' : `Due ${day(x.due_on)}`}</p><p class="rv-q pre">${esc(x.front)}</p><p class="rv-a pre">${esc(x.back)}</p><div class="rv-foot">${editor(x.front, ['editc', `${area(`ef-${x.id}`, 'front', 'Question side', { value: x.front, max: 600, rows: 2, required: true })}${area(`eb-${x.id}`, 'back', 'Answer side', { value: x.back, max: 1500, rows: 3, required: true })}`])}<button class="tlink" type="button" data-drop-card>Delete<span class="k-sr"> ${esc(x.front)}</span></button></div></li>`;
const observation = (o) => `<li class="rv-item" data-obs="${esc(o.id)}"><h3><b>${esc(o.text)}</b></h3>${o.correction ? `<p>Your note: ${esc(o.correction)}</p>` : ''}<details><summary class="tlink">The ${pl(o.evidence.length, 'attempt')} behind this</summary><ul class="md">${o.evidence.map((e) => `<li><a class="tlink" href="#/focus/${E(e.question_id)}">${esc(e.title)}</a>, ${esc((OUTCOME[e.outcome] || e.outcome || '').toLowerCase())}, ${day(e.at)}</li>`).join('')}</ul></details><form data-f="correct" novalidate class="inline"><label class="k-sr" for="co-${esc(o.id)}">Add your correction</label><input class="inp" id="co-${esc(o.id)}" name="correction" maxlength="600" placeholder="Add context or a correction" value="${esc(o.correction || '')}"><button class="btn btn-sm" type="submit">Save note</button></form><div class="rv-foot"><span></span><button class="tlink" type="button" data-dismiss>Remove</button></div></li>`;
const two = (main, side) => `<div class="rv"><div class="rv-main">${main}</div><aside class="rv-side">${side}</aside></div>`;
const newButton = (form, label) => `<button class="btn btn-sm rv-jump" type="button" data-jump="${form}">${label}</button>`;

export const revise = page({ title: 'Review', nav: 'revise',
  async load() { need(); const [r, c, m, o] = await Promise.all([api.prep.revisions(), api.memory.cards(), api.memory.mistakes(), api.memory.observations()]); return { r, c, m: m.mistakes, o: o.observations }; },
  view(_, { r, c, m, o }, { again }) {
    const all = c.due.length + c.later.length;
    const tabs = [['due', 'Due', r.due.length + c.due.length], ['mistakes', 'Mistakes', m.length], ['cards', 'Flashcards', all], ['noticed', 'Noticed', o.length]];
    const asked = new URLSearchParams(location.hash.split('?')[1]).get('at'); // the address follows the tabs; ctx keeps the one first opened
    const at = tabs.some(([k]) => k === asked) ? asked : 'due';
    const panel = (k, inner) => `<div role="tabpanel" id="rp-${k}" aria-labelledby="rt-${k}"${k === at ? '' : ' hidden'}>${inner}</div>`;
    const mine = work().started().map((s) => [s.meta.id, s.meta.title]);
    const count = (k) => m.filter((x) => stateOf(x) === k).length;
    const kinds = [['all', 'All', m.length], ['suggested', 'To confirm', count('suggested')], ...STATES.map(([k, l]) => [k, l, count(k)])];
    if (!kinds.some(([k, , n]) => k === kind && n)) kind = 'all';

    const due = two(`${r.due.length ? `<section class="rv-sec" aria-labelledby="rv-again"><div class="rv-h"><h2 id="rv-again">Solve again</h2><p class="small muted">${pl(r.due.length, 'question')}</p></div><ul class="rv-list">${r.due.map(revision(r.intervals)).join('')}</ul></section>` : ''}${c.due.length ? deck(c.due) : ''}${!r.due.length && !c.due.length ? empty('Nothing is due', 'Questions you finish are scheduled here automatically.', '<a class="btn btn-1" href="#/companies">Pick a question</a>') : ''}`,
      `<h2>Coming up</h2>${r.upcoming.length ? coming(r.upcoming) : '<p class="muted">Nothing scheduled yet.</p>'}<p class="small muted rv-note">A question you solved comes back after ${r.intervals.join(', ')} days. One you needed more help with comes back sooner.</p>`);

    const order = [...m].sort((x, y) => (y.status === 'suggested') - (x.status === 'suggested'));
    const mistakes = two(`${m.length ? `<div class="rv-tools"><label class="k-sr" for="find-m">Search your mistakes</label><input class="inp" id="find-m" type="search" data-find-input placeholder="Search your mistakes" value="${esc(find)}" autocomplete="off">${newButton('mistake', 'Add a mistake')}</div><div class="rv-kinds" role="group" aria-label="Show">${kinds.filter(([k, , n]) => k === 'all' || n).map(([k, l, n]) => `<button type="button" class="chip" data-kind="${k}" aria-pressed="${k === kind}">${l} <span>${n}</span></button>`).join('')}</div><p class="muted" data-none role="status"></p><ul class="rv-list">${order.map(mistake).join('')}</ul>` : empty('Nothing written down yet', 'When something trips you up, write it here while you remember why.')}`,
      `<section><h2>Add a mistake</h2><form data-f="mistake" novalidate>${input('mt', 'title', 'In a few words', { max: 120, required: true })}${select('mc', 'category', 'Kind', Object.entries(CATEGORY))}${area('md', 'description', 'What happened', { max: 600, rows: 2 })}${area('mx', 'correction', 'What to do instead', { max: 600, rows: 2 })}${mine.length ? select('mq', 'question_id', 'Question (optional)', [['', 'None'], ...mine]) : ''}<div class="acts"><button class="btn btn-1" type="submit">Add</button></div></form></section>${mine.length ? `<section><h2>Ask for suggestions</h2><p class="small muted">An AI reads your saved draft, notes and tutor conversation for one question and suggests mistakes to confirm or dismiss.</p><form data-f="suggest" novalidate>${select('sq', 'question_id', 'Question', mine)}<div class="acts"><button class="btn" type="submit">Suggest (AI)</button></div></form></section>` : ''}`);

    const cards = two(all ? `<div class="rv-tools"><h2>Your cards</h2>${newButton('card', 'New card')}</div><ul class="rv-grid">${c.due.map((x) => listed(x, true)).join('')}${c.later.map((x) => listed(x, false)).join('')}</ul>` : empty('No cards yet', 'Write one, or make one from a mistake you have confirmed.'),
      `<section><h2>New card</h2><form data-f="card" novalidate>${area('cf', 'front', 'Question side', { max: 600, rows: 3, required: true })}${area('cb', 'back', 'Answer side', { max: 1500, rows: 4, required: true })}<div class="acts"><button class="btn btn-1" type="submit">Add card</button></div></form></section>`);

    const noticed = o.length ? two(`<ul class="rv-list">${o.map(observation).join('')}</ul>`, '<h2>Where this comes from</h2><p class="muted">Worked out from your recorded attempts, with no model involved. Correct or remove anything that is wrong.</p>') : empty('Nothing noticed yet', 'A statement appears once at least two attempts on a topic point the same way.');

    return { title: 'Review', html: `<div class="frame pgx rv-page adm">${head('Review', 'Go back over what you’ve done, while it can still stick. A missed day costs nothing.')}
<div role="tablist" aria-label="What to review">${tabs.map(([k, l, n]) => `<button type="button" role="tab" id="rt-${k}" aria-controls="rp-${k}" data-tab="${k}" aria-selected="${k === at}" tabindex="${k === at ? 0 : -1}">${l} <span class="rv-n">${n}</span></button>`).join('')}</div>
${panel('due', due)}${panel('mistakes', mistakes)}${panel('cards', cards)}${panel('noticed', noticed)}</div>`,
      mount(root) {
        let tab = at;
        bindTabs($('[role=tablist]', root), (k) => { tab = k; history.replaceState(null, '', `#/revise?at=${k}`); });
        const redo = (msg) => { toast(msg); again(); };
        const advance = (done, said) => {
          const deck = done.closest('section'), rest = done.parentElement, total = $$('.rv-bar i', deck).length;
          done.remove();
          const next = rest.firstElementChild, at = total - rest.children.length;
          $$('.rv-bar i', deck).forEach((i, n) => i.classList.toggle('is-done', n < at));
          $('[data-count]', deck).textContent = next ? `${at + 1} of ${total}` : `${total} of ${total}`;
          $('[data-last]', deck).textContent = next ? said : `${said} That’s all the cards for today.`;
          if (next) { next.hidden = false; $('[data-flip]', next).focus(); }
        };
        forms(root, {
          mistake: async (v) => { await api.memory.addMistake({ ...v, question_id: v.question_id || null }); redo('Added.'); },
          suggest: async (v) => { const d = await api.memory.suggestMistakes(v.question_id); if (!d.mistakes.length) return toast('It found no clear mistake in what you’ve written.'); redo(`${pl(d.mistakes.length, 'suggestion')} to check.`); },
          card: async (v) => { await api.memory.addCard(v); redo('Card added.'); },
          editm: async (v, form) => { await api.memory.editMistake(form.closest('[data-mistake]').dataset.mistake, v); redo('Saved.'); },
          editc: async (v, form) => { await api.memory.editCard(form.closest('[data-card]').dataset.card, v); redo('Card saved.'); },
          correct: async (v, form) => { await api.memory.editObservation(form.closest('[data-obs]').dataset.obs, { correction: v.correction }); toast('Note saved.'); }
        });
        const filter = () => {
          const rows = $$('[data-find]', root), words = find.toLowerCase().split(/\s+/).filter(Boolean);
          rows.forEach((li) => { li.hidden = (kind !== 'all' && li.dataset.state !== kind) || !words.every((w) => li.dataset.find.includes(w)); });
          const none = $('[data-none]', root); if (none) none.textContent = rows.length && rows.every((li) => li.hidden) ? 'No mistake matches that.' : '';
        };
        filter();
        root.firstElementChild.addEventListener('input', (e) => { if (e.target.matches('[data-find-input]')) { find = e.target.value; filter(); } });
        root.firstElementChild.addEventListener('change', async (e) => { if (!e.target.matches('[data-status]')) return; try { await api.memory.editMistake(e.target.closest('[data-mistake]').dataset.mistake, { review_status: e.target.value }); toast('Saved.'); } catch (x) { toast(x.message); } });
        root.firstElementChild.addEventListener('click', (e) => {
          const b = e.target.closest('button'); if (!b) return;
          const q = b.closest('[data-q]')?.dataset.q, m2 = b.closest('[data-mistake]')?.dataset.mistake, li = b.closest('[data-card]'), o2 = b.closest('[data-obs]')?.dataset.obs;
          if (b.matches('[data-postpone]')) hard(b, async () => { await api.prep.postpone(q); redo('Moved to tomorrow.'); });
          else if (b.matches('[data-flip]')) { $('.back', li).hidden = false; $$('[data-grade]', li).forEach((x) => { x.hidden = false; }); b.hidden = true; announce($('.back', li).textContent); $('[data-grade]', li).focus(); }
          else if (b.matches('[data-grade]')) hard(b, async () => { const d = await api.memory.reviewCard(li.dataset.card, b.dataset.grade); advance(li, `Next on ${day(d.due_on)}.`); });
          else if (b.matches('[data-kind]')) { kind = b.dataset.kind; $$('[data-kind]', root).forEach((x) => x.setAttribute('aria-pressed', String(x === b))); filter(); }
          else if (b.matches('[data-jump]')) { const f = $(`[data-f="${b.dataset.jump}"]`, root); f.scrollIntoView({ block: 'center' }); $('input, textarea', f).focus({ preventScroll: true }); }
          else if (b.matches('[data-drop-card]')) hard(b, async () => { await api.memory.removeCard(li.dataset.card); li.remove(); toast('Deleted.'); });
          else if (b.matches('[data-confirm]')) hard(b, async () => { await api.memory.editMistake(m2, { status: 'confirmed' }); redo('Confirmed.'); });
          else if (b.matches('[data-to-card]')) hard(b, async () => { await api.memory.cardFrom(m2); redo('A flashcard is ready.'); });
          else if (b.matches('[data-drop]')) hard(b, async () => { await api.memory.removeMistake(m2); redo('Removed.'); });
          else if (b.matches('[data-dismiss]')) hard(b, async () => { await api.memory.editObservation(o2, { status: 'dismissed' }); redo('Removed. It will stay removed.'); });
        });
      } };
  } });
