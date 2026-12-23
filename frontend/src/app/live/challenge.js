// Practice beyond solving: spotting the pattern unaided, changed constraints, edge cases,
// explaining it back, and starting a timed interview. Nothing here runs code.
import { $, $$, esc, announce, bindTabs, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { page, keep } from './page.js';
import { work, prose } from './model.js';
import { E, need, hard, forms, head, input, area, select, empty, day, stamp, diffTag } from './kit.js';

const companyList = () => keep('companies', 5 * 60e3, api.companies.list);
const companyField = (id, all) => `<div class="fld"><label for="${id}">From one company (optional)</label><input class="inp" id="${id}" name="company" list="${id}-l" autocomplete="off"><datalist id="${id}-l">${all.map((c) => `<option value="${esc(c.name)}"></option>`).join('')}</datalist></div>`;
const companyRef = (all, name) => { const c = all.find((x) => x.name.toLowerCase() === String(name || '').trim().toLowerCase()); if (name?.trim() && !c) throw new api.ApiError(404, 'No company has that name here.'); return c ? c.slug || c.id : null; };
const RESULT = { accepted: 'Accepted', wrong_answer: 'Wrong answer', time_limit: 'Time limit', runtime_error: 'Runtime error', not_run: 'Not run', abandoned: 'Abandoned' };

export const challengeHub = page({ title: 'Challenge', nav: 'challenge',
  async load() { need(); const [all, past] = await Promise.all([companyList(), api.interviews.list()]); return { all, past: past.interviews }; },
  view(ctx, { all, past }) {
    const open = past.find((i) => i.status === 'running' || i.status === 'paused');
    const mine = work().started().slice(0, 8);
    return { title: 'Challenge', html: `<div class="frame pgx">${head('Challenge', 'Ways to test what you understand, not only what you remember.')}
<div class="cols"><div>
<section class="blk" aria-labelledby="iv-h"><h2 id="iv-h">Timed interview</h2><p class="muted">Explain, plan, write on LeetCode, then talk through follow-ups and complexity against a clock. Nothing is run or graded here.</p>${open ? `<div class="note"><span>${esc(open.title)} is ${open.status}.</span><a class="btn btn-sm btn-1" href="#/interview/${E(open.id)}">Return to it</a></div>` : `<form data-f="interview" novalidate><div class="pair">${input('iv-m', 'minutes', 'Minutes', { type: 'number', value: 35, extra: 'min="10" max="90"' })}${companyField('iv-c', all)}</div><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Start an interview</button></div></form>`}</section>
<section class="blk" aria-labelledby="bp-h"><h2 id="bp-h">Spot the pattern</h2><p class="muted">A problem with its labels hidden. Say which technique you would reach for, and why.</p><div class="acts" style="margin-top:14px"><a class="btn" href="#/challenge/pattern">Try one</a></div></section>
<section class="blk" aria-labelledby="ex-h"><h2 id="ex-h">On a question you’ve worked on</h2><p class="muted">Change a constraint, hunt for edge cases, or explain your solution back.</p>${mine.length ? `<ul class="rows">${mine.map((s) => `<li><div><a class="row-t" href="#/challenge/q/${E(s.meta.id)}">${esc(s.meta.title)}</a><p class="small muted">${diffTag(s.meta.difficulty)}</p></div></li>`).join('')}</ul>` : '<p>Questions you open will appear here. <a class="tlink" href="#/companies">Pick one</a></p>'}</section></div>
<aside><h2>Past interviews</h2>${past.length ? `<ul class="rows">${past.slice(0, 10).map((i) => `<li><div><a class="row-t" href="#/${i.status === 'completed' || i.status === 'abandoned' ? 'replay' : 'interview'}/${E(i.id)}">${esc(i.title)}</a><p class="small muted">${day(i.started_at)}, ${i.external_result ? RESULT[i.external_result] : i.status}</p></div></li>`).join('')}</ul>` : '<p class="muted">None yet.</p>'}</aside></div></div>`,
      mount(root) {
        forms(root, { interview: async (v) => {
          try { const d = await api.interviews.start({ minutes: Math.min(90, Math.max(10, Number(v.minutes) || 35)), company: companyRef(all, v.company) }); ctx.go(`/interview/${E(d.id)}`); }
          catch (e) { if (e.data?.interview_id) return ctx.go(`/interview/${E(e.data.interview_id)}`); throw e; }
        } });
      } };
  } });

export const patternChallenge = page({ title: 'Spot the pattern', nav: 'challenge',
  async load() { need(); return { all: await companyList() }; },
  view(ctx, { all }) {
    return { title: 'Spot the pattern', html: `<div class="frame pgx narrow-page"><p style="margin-bottom:8px"><a class="tlink" href="#/challenge">Challenge</a></p>${head('Spot the pattern', 'Topic and company labels stay hidden until you answer.')}<form data-f="next" novalidate>${companyField('bp-c', all)}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Give me a problem</button></div></form><div data-out></div></div>`,
      mount(root) {
        const out = $('[data-out]', root); let current = null;
        forms(root, {
          next: async (v) => {
            const d = await api.practice.startPattern(companyRef(all, v.company)); current = d;
            out.innerHTML = `<article class="prob"><h2 tabindex="-1">${esc(d.title)}</h2><p class="small muted">${diffTag(d.difficulty)}</p><p class="pre">${esc(d.statement || 'The statement isn’t available here. Open the question on LeetCode to read it.')}</p>${d.examples ? `<h3>Examples</h3><pre tabindex="0">${esc(d.examples)}</pre>` : ''}${d.constraints ? `<h3>Constraints</h3><pre tabindex="0">${esc(d.constraints)}</pre>` : ''}</article><form data-f="guess" novalidate>${select('bp-g', 'guess', 'Which technique would you reach for first?', d.choices.map((c) => [c, c]))}${area('bp-r', 'reasoning', 'Why that one?', { max: 1000 })}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Check</button></div></form><div data-answer aria-live="polite"></div>`;
            $('h2', out).focus();
          },
          guess: async (v, form) => {
            const d = await api.practice.guess(current.id, v); $$('select,textarea,button', form).forEach((x) => { x.disabled = true; });
            $('[data-answer]', out).innerHTML = `<div class="verdict" data-k="${d.matched ? 'solid' : 'gap'}"><h3>${d.matched ? 'That matches a label on this problem' : 'Not one of its labels'}</h3><p>Labels: ${d.labels.map(esc).join(', ') || 'none recorded'}.</p><p class="sim">${esc(d.note)}</p></div><div class="acts" style="margin-top:14px"><a class="btn btn-1" href="#/focus/${E(current.question_id)}">Solve it</a></div>`;
            announce(d.matched ? 'Your guess matches.' : 'Your guess does not match the labels.');
          }
        });
      } };
  } });

const FIELDS = [['main_idea', 'The main idea', true], ['correctness', 'Why it is correct', false], ['complexity', 'Time and space complexity, and why', false], ['assumptions', 'What you assumed', false], ['edge_cases', 'Edge cases you considered', false]];
const feedbackHTML = (f) => (f ? `<div class="verdicts"><h3>AI feedback</h3><dl class="dfl">${FIELDS.map(([k, l]) => `<div><dt>${l}</dt><dd><b data-k="${f[k].verdict}">${{ solid: 'Solid', gap: 'Gap', unclear: 'Unclear' }[f[k].verdict]}</b> ${esc(f[k].comment)}</dd></div>`).join('')}</dl><p>${esc(f.summary)}</p><p class="sim">Written by an AI model. It can be wrong, and it has not run your code.</p></div>` : '');
const caseRow = (c) => `<li data-case="${esc(c.id)}"><div><p><code>${esc(c.input)}</code></p><p class="small muted">${c.source === 'ai' ? 'Suggested by AI. ' : ''}${esc(c.reason || '')}</p>${c.expected_output ? `<p class="small">You expect <code>${esc(c.expected_output)}</code></p>` : ''}${c.ai_predicted_output ? `<p class="small">AI predicts <code>${esc(c.ai_predicted_output)}</code> (a guess, not run)</p>` : ''}<div class="obs"><label class="k-sr" for="or-${esc(c.id)}">What happened when you ran it</label><select class="inp" id="or-${esc(c.id)}" data-result>${[['not_run', 'Not run yet'], ['passed', 'Passed on LeetCode'], ['failed', 'Failed on LeetCode'], ['error', 'Errored'], ['time_limit', 'Too slow']].map(([v, l]) => `<option value="${v}"${v === c.observed_result ? ' selected' : ''}>${l}</option>`).join('')}</select><label class="k-sr" for="oo-${esc(c.id)}">Output you saw</label><input class="inp" id="oo-${esc(c.id)}" data-output maxlength="300" placeholder="Output you saw" value="${esc(c.observed_output || '')}"></div></div><button class="btn btn-sm" type="button" data-drop-case>Delete<span class="k-sr"> case ${esc(c.input)}</span></button></li>`;

export const exercises = page({ title: 'Exercises', nav: 'challenge',
  async load(ctx) { need(); const q = await api.questions.one(ctx.params.ref); const [c, x] = await Promise.all([api.practice.cases(q.id), api.practice.explanations(q.id)]); return { q, cases: c.cases, past: x.explanations }; },
  view(ctx, { q, cases, past }) {
    const tabs = [['constraint', 'Changed constraint'], ['edges', 'Edge cases'], ['explain', 'Explain it back']];
    const at = tabs.some(([k]) => k === ctx.query.get('at')) ? ctx.query.get('at') : 'constraint';
    return { title: `${q.title} exercises`, html: `<div class="frame pgx narrow-page adm"><p style="margin-bottom:8px"><a class="tlink" href="#/challenge">Challenge</a></p>${head(q.title, 'Exercises on this question.', `<a class="btn" href="#/focus/${E(q.id)}">Open the workspace</a>`)}
<div role="tablist" aria-label="Exercises">${tabs.map(([k, l]) => `<button type="button" role="tab" id="xt-${k}" aria-controls="xp-${k}" data-tab="${k}" aria-selected="${k === at}" tabindex="${k === at ? 0 : -1}">${l}</button>`).join('')}</div>
<div role="tabpanel" id="xp-constraint" aria-labelledby="xt-constraint"${at === 'constraint' ? '' : ' hidden'}><p>One requirement of the problem changes. Say how your approach would change.</p><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="button" data-constraint>Change a constraint</button></div><div data-c-out aria-live="polite"></div></div>
<div role="tabpanel" id="xp-edges" aria-labelledby="xt-edges"${at === 'edges' ? '' : ' hidden'}><p>List the inputs that could break a solution, say what you expect, then try them on LeetCode and record what you saw.</p><ul class="rows" data-cases>${cases.map(caseRow).join('')}</ul><form data-f="case" novalidate>${input('ec-i', 'input', 'Input', { max: 400, required: true })}${input('ec-e', 'expected_output', 'Output you expect', { max: 300 })}${input('ec-r', 'reason', 'Why it could break', { max: 300 })}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Add case</button><button class="btn" type="button" data-suggest>Suggest some (AI)</button></div></form></div>
<div role="tabpanel" id="xp-explain" aria-labelledby="xt-explain"${at === 'explain' ? '' : ' hidden'}><form data-f="explain" novalidate>${FIELDS.map(([k, l, req]) => area(`ex-${k}`, k, l, { max: k === 'main_idea' || k === 'correctness' ? 2000 : 600, required: req, rows: 2 })).join('')}<label class="ck" style="margin-top:12px"><input type="checkbox" name="feedback" checked>Ask the AI where the reasoning has gaps</label><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Save explanation</button></div></form><div data-e-out aria-live="polite"></div>${past.length ? `<h2 style="margin:36px 0 8px">Earlier explanations</h2>${past.map((p) => `<details class="past"><summary class="tlink">${stamp(p.created_at)}</summary><p class="pre">${esc(p.main_idea)}</p>${feedbackHTML(p.feedback)}</details>`).join('')}` : ''}</div></div>`,
      mount(root) {
        bindTabs($('[role=tablist]', root), (k) => history.replaceState(null, '', `#/challenge/q/${E(ctx.params.ref)}?at=${k}`));
        const list = $('[data-cases]', root), cOut = $('[data-c-out]', root); let change = null;
        $('[data-constraint]', root).addEventListener('click', (e) => hard(e.currentTarget, async () => {
          cOut.innerHTML = '<p class="muted" style="margin-top:14px">Thinking of a change…</p>';
          try { change = await api.practice.constraint(q.id); } catch (x) { cOut.innerHTML = ''; throw x; }
          cOut.innerHTML = `<div class="verdict"><h3 tabindex="-1">${esc(change.new_constraint)}</h3><p>${esc(change.question_for_learner)}</p></div><form data-f="answer" novalidate>${area('c-a', 'answer', 'How would your approach change?', { required: true })}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Compare</button></div></form>`;
          $('h3', cOut).focus();
        }));
        $('[data-suggest]', root).addEventListener('click', (e) => hard(e.currentTarget, async () => { const d = await api.practice.suggestCases(q.id); list.insertAdjacentHTML('beforeend', d.cases.map(caseRow).join('')); announce(`${d.cases.length} cases suggested.`); }));
        list.addEventListener('change', async (e) => { const li = e.target.closest('[data-case]'); if (!li) return; try { await api.practice.observe(li.dataset.case, { observed_result: $('[data-result]', li).value, observed_output: $('[data-output]', li).value }); toast('Recorded.'); } catch (x) { toast(x.message); } });
        list.addEventListener('click', (e) => { const b = e.target.closest('[data-drop-case]'); if (!b) return; hard(b, async () => { const li = b.closest('li'); await api.practice.removeCase(li.dataset.case); li.remove(); toast('Deleted.'); }); });
        forms(root, {
          answer: async (v) => { const d = await api.practice.answerConstraint(change.id, v.answer); cOut.insertAdjacentHTML('beforeend', `<div class="verdict"><h3>What the model expected</h3><div class="md-b">${prose(d.expected_shift)}</div><p class="sim">${esc(d.note)}</p></div>`); announce('The comparison is shown.'); },
          case: async (v, form) => { const c = await api.practice.addCase(q.id, v); list.insertAdjacentHTML('beforeend', caseRow(c)); form.reset(); $('input', form).focus(); toast('Case added.'); },
          explain: async (v) => { const d = await api.practice.explain(q.id, { ...v, feedback: Boolean(v.feedback) }); $('[data-e-out]', root).innerHTML = `${feedbackHTML(d.feedback)}<p class="note" role="status"><span>Saved.${d.review_moved_to ? ` Revision moved up to ${day(d.review_moved_to)}.` : ''}</span></p>`; announce('Saved.'); }
        });
      } };
  } });
