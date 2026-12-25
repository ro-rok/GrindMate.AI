// What to come back to: due revisions, flashcards, the mistake notebook, and what the record shows.
// An AI suggestion stays a suggestion until the learner confirms it.
import { $, $$, esc, announce, bindTabs, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { page, num, pl } from './page.js';
import { work } from './model.js';
import { E, need, hard, forms, head, input, area, select, empty, day, diffTag, OUTCOME } from './kit.js';

const CATEGORY = { understanding: 'Understanding', approach: 'Approach', edge_case: 'Edge case', complexity: 'Complexity', implementation: 'Implementation', off_by_one: 'Off by one', other: 'Other' };
let find = ''; // kept while the screen redraws after a change
const revision = (i, due) => `<li data-q="${esc(i.question_id)}"><div><a class="row-t" href="#/focus/${E(i.question_id)}">${esc(i.title)}</a><p class="small muted">${diffTag(i.difficulty)} ${due ? '' : `Due ${day(i.due_on)}. `}Last time: ${esc((OUTCOME[i.last_outcome] || 'recorded').toLowerCase())}${i.last_level ? `, level ${i.last_level} help` : ''}.</p><p class="small">${esc(i.reason || '')} <b>Goal: ${esc(i.goal || '')}</b></p></div>${due ? '<button class="btn btn-sm" type="button" data-postpone>Tomorrow</button>' : ''}</li>`;
const card = (c) => `<li class="flash" data-card="${esc(c.id)}"><p class="pre">${esc(c.front)}</p><p class="pre back" hidden>${esc(c.back)}</p><div class="acts"><button class="btn btn-sm" type="button" data-flip>Show answer</button><button class="btn btn-sm" type="button" data-grade="again" hidden>Again tomorrow</button><button class="btn btn-sm btn-1" type="button" data-grade="good" hidden>I knew it</button></div></li>`;
const editor = (name, fields) => `<details class="edit"><summary class="tlink">Edit<span class="k-sr"> ${esc(name)}</span></summary><form data-f="${fields[0]}" novalidate>${fields[1]}<div class="acts"><button class="btn btn-sm btn-1" type="submit">Save changes</button></div></form></details>`;
const searchText = (m) => [m.title, m.description, m.correction, CATEGORY[m.category], m.title_of_problem].filter(Boolean).join(' ').toLowerCase();
const mistakeEditor = (m) => editor(m.title, ['editm', `${input(`et-${m.id}`, 'title', 'In a few words', { value: m.title, max: 120, required: true })}${select(`ec-${m.id}`, 'category', 'Kind', Object.entries(CATEGORY), m.category)}${area(`ed-${m.id}`, 'description', 'What happened', { value: m.description || '', max: 600, rows: 2 })}${area(`ex-${m.id}`, 'correction', 'What to do instead', { value: m.correction || '', max: 600, rows: 2 })}`]);
const mistake = (m) => `<li data-mistake="${esc(m.id)}" data-find="${esc(searchText(m))}"><div><p><b>${esc(m.title)}</b></p><p class="small muted">${CATEGORY[m.category] || m.category}${m.title_of_problem ? `, <a class="tlink" href="#/focus/${E(m.question_id)}">${esc(m.title_of_problem)}</a>` : ''}. ${m.status === 'suggested' ? 'Suggested by AI, not yet confirmed.' : m.source === 'ai' ? 'Confirmed by you.' : ''}</p>${m.description ? `<p class="small">${esc(m.description)}</p>` : ''}${m.correction ? `<p class="small">Instead: ${esc(m.correction)}</p>` : ''}${mistakeEditor(m)}</div><div class="acts">${m.status === 'suggested' ? '<button class="btn btn-sm btn-1" type="button" data-confirm>Confirm</button>' : `<label class="k-sr" for="rs-${esc(m.id)}">Where you are with it</label><select class="inp inp-sm" id="rs-${esc(m.id)}" data-status>${[['open', 'Open'], ['reviewing', 'Reviewing'], ['resolved', 'Resolved']].map(([v, l]) => `<option value="${v}"${v === m.review_status ? ' selected' : ''}>${l}</option>`).join('')}</select><button class="btn btn-sm" type="button" data-to-card>Make a flashcard</button>`}<button class="btn btn-sm" type="button" data-drop>${m.status === 'suggested' ? 'Dismiss' : 'Delete'}<span class="k-sr"> ${esc(m.title)}</span></button></div></li>`;
const listed = (x, due) => `<li data-card="${esc(x.id)}"><div><p class="pre">${esc(x.front)}</p><p class="small muted">${due ? 'Due now' : `Due ${day(x.due_on)}`}</p>${editor(x.front, ['editc', `${area(`ef-${x.id}`, 'front', 'Question side', { value: x.front, max: 600, rows: 2, required: true })}${area(`eb-${x.id}`, 'back', 'Answer side', { value: x.back, max: 1500, rows: 3, required: true })}`])}</div><button class="btn btn-sm" type="button" data-drop-card>Delete<span class="k-sr"> ${esc(x.front)}</span></button></li>`;
const observation = (o) => `<li data-obs="${esc(o.id)}"><div><p><b>${esc(o.text)}</b></p>${o.correction ? `<p class="small">Your note: ${esc(o.correction)}</p>` : ''}<details><summary class="tlink">The ${pl(o.evidence.length, 'attempt')} behind this</summary><ul class="md">${o.evidence.map((e) => `<li><a class="tlink" href="#/focus/${E(e.question_id)}">${esc(e.title)}</a>, ${esc((OUTCOME[e.outcome] || e.outcome || '').toLowerCase())}, ${day(e.at)}</li>`).join('')}</ul></details><form data-f="correct" novalidate class="inline"><label class="k-sr" for="co-${esc(o.id)}">Add your correction</label><input class="inp" id="co-${esc(o.id)}" name="correction" maxlength="600" placeholder="Add context or a correction" value="${esc(o.correction || '')}"><button class="btn btn-sm" type="submit">Save note</button></form></div><button class="btn btn-sm" type="button" data-dismiss>Remove</button></li>`;

export const revise = page({ title: 'Review', nav: 'revise',
  async load() { need(); const [r, c, m, o] = await Promise.all([api.prep.revisions(), api.memory.cards(), api.memory.mistakes(), api.memory.observations()]); return { r, c, m: m.mistakes, o: o.observations }; },
  view(ctx, { r, c, m, o }, { again }) {
    const tabs = [['due', `Due (${r.due.length + c.due.length})`], ['mistakes', `Mistakes (${m.length})`], ['cards', `Flashcards (${c.due.length + c.later.length})`], ['noticed', `Noticed (${o.length})`]];
    const at = tabs.some(([k]) => k === ctx.query.get('at')) ? ctx.query.get('at') : 'due';
    const panel = (k, inner) => `<div role="tabpanel" id="rp-${k}" aria-labelledby="rt-${k}"${k === at ? '' : ' hidden'}>${inner}</div>`;
    const mine = work().started().map((s) => [s.meta.id, s.meta.title]);
    return { title: 'Review', html: `<div class="frame pgx narrow-page adm">${head('Review', `Revisions come back after ${r.intervals.join(', ')} days, sooner if you needed help. A missed day costs nothing.`)}
<div role="tablist" aria-label="What to review">${tabs.map(([k, l]) => `<button type="button" role="tab" id="rt-${k}" aria-controls="rp-${k}" data-tab="${k}" aria-selected="${k === at}" tabindex="${k === at ? 0 : -1}">${l}</button>`).join('')}</div>
${panel('due', `${r.due.length ? `<h2>Solve again</h2><ul class="rows">${r.due.map((i) => revision(i, true)).join('')}</ul>` : ''}${c.due.length ? `<h2>Cards due</h2><ul class="rows">${c.due.map(card).join('')}</ul>` : ''}${!r.due.length && !c.due.length ? empty('Nothing is due', 'Questions you finish are scheduled here automatically.', '<a class="btn btn-1" href="#/companies">Pick a question</a>') : ''}${r.upcoming.length ? `<details style="margin-top:28px"><summary class="tlink">Coming up (${r.upcoming.length})</summary><ul class="rows">${r.upcoming.map((i) => revision(i, false)).join('')}</ul></details>` : ''}`)}
${panel('mistakes', `${m.length ? `<label class="k-sr" for="find-m">Search your mistakes</label><input class="inp find" id="find-m" type="search" data-find-input placeholder="Search your mistakes" value="${esc(find)}" autocomplete="off"><p class="muted" data-none role="status"></p><ul class="rows">${m.map(mistake).join('')}</ul>` : '<p class="muted">Nothing written down yet.</p>'}<section class="blk"><h2>Add a mistake</h2><form data-f="mistake" novalidate>${input('mt', 'title', 'In a few words', { max: 120, required: true })}${select('mc', 'category', 'Kind', Object.entries(CATEGORY))}${area('md', 'description', 'What happened', { max: 600, rows: 2 })}${area('mx', 'correction', 'What to do instead', { max: 600, rows: 2 })}${mine.length ? select('mq', 'question_id', 'Question (optional)', [['', 'None'], ...mine]) : ''}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Add</button></div></form></section>${mine.length ? `<section class="blk"><h2>Ask for suggestions</h2><p class="muted">An AI reads your saved draft, notes and tutor conversation for one question and suggests mistakes to confirm or dismiss.</p><form data-f="suggest" novalidate>${select('sq', 'question_id', 'Question', mine)}<div class="acts" style="margin-top:14px"><button class="btn" type="submit">Suggest (AI)</button></div></form></section>` : ''}`)}
${panel('cards', `${c.due.length + c.later.length ? `<h2>Your cards</h2><ul class="rows">${c.due.map((x) => listed(x, true)).join('')}${c.later.map((x) => listed(x, false)).join('')}</ul>` : ''}<section class="blk"><h2>New card</h2><form data-f="card" novalidate>${area('cf', 'front', 'Question side', { max: 600, rows: 2, required: true })}${area('cb', 'back', 'Answer side', { max: 1500, rows: 3, required: true })}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Add card</button></div></form></section>`)}
${panel('noticed', o.length ? `<p class="muted">Worked out from your recorded attempts, with no model involved. Correct or remove anything that is wrong.</p><ul class="rows">${o.map(observation).join('')}</ul>` : empty('Nothing noticed yet', 'A statement appears once at least two attempts on a topic point the same way.'))}</div>`,
      mount(root) {
        let tab = at;
        bindTabs($('[role=tablist]', root), (k) => { tab = k; history.replaceState(null, '', `#/revise?at=${k}`); });
        const redo = (msg) => { toast(msg); again(); };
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
          rows.forEach((li) => { li.hidden = !words.every((w) => li.dataset.find.includes(w)); });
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
          else if (b.matches('[data-grade]')) hard(b, async () => { const d = await api.memory.reviewCard(li.dataset.card, b.dataset.grade); li.innerHTML = `<p class="muted" role="status">Next on ${day(d.due_on)}.</p>`; });
          else if (b.matches('[data-drop-card]')) hard(b, async () => { await api.memory.removeCard(li.dataset.card); li.remove(); toast('Deleted.'); });
          else if (b.matches('[data-confirm]')) hard(b, async () => { await api.memory.editMistake(m2, { status: 'confirmed' }); redo('Confirmed.'); });
          else if (b.matches('[data-to-card]')) hard(b, async () => { await api.memory.cardFrom(m2); redo('A flashcard is ready.'); });
          else if (b.matches('[data-drop]')) hard(b, async () => { await api.memory.removeMistake(m2); redo('Removed.'); });
          else if (b.matches('[data-dismiss]')) hard(b, async () => { await api.memory.editObservation(o2, { status: 'dismissed' }); redo('Removed. It will stay removed.'); });
        });
      } };
  } });
