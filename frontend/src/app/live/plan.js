// Preparing for particular companies, and what to do today.
import { $, $$, esc, announce, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { page, keep, num, pl, dataLine } from './page.js';
import { work } from './model.js';
import { E, need, hard, forms, head, select, input, empty, day, diffTag } from './kit.js';

const KIND = { revision: 'Revision', company: 'Company list', weak_area: 'Practice', assessment: 'First look' };
const companyList = () => keep('companies', 5 * 60e3, api.companies.list);
const ref = (c) => c.slug || c.id;

// ---- choosing several companies ----
const pickerHTML = (id, all) => `<div class="fld"><label for="${id}">Companies, up to six</label><div class="pick"><input class="inp" id="${id}" list="${id}-l" autocomplete="off" placeholder="Type a company name"><button class="btn" type="button" data-add>Add</button></div><datalist id="${id}-l">${all.map((c) => `<option value="${esc(c.name)}"></option>`).join('')}</datalist><div class="cs" data-chips></div></div>`;
function picker(root, all, chosen) {
  const box = $('.pick input', root), chips = $('[data-chips]', root);
  const list = [...new Set(chosen)].filter((r) => all.some((c) => ref(c) === r));
  const draw = () => { chips.innerHTML = list.map((r) => { const n = all.find((c) => ref(c) === r).name; return `<button type="button" class="chip chip-x" data-drop="${esc(r)}" aria-label="Remove ${esc(n)}">${esc(n)} <span aria-hidden="true">×</span></button>`; }).join(''); };
  const add = () => {
    const v = box.value.trim().toLowerCase(); if (!v) return;
    const c = all.find((x) => x.name.toLowerCase() === v) || all.find((x) => x.name.toLowerCase().startsWith(v));
    if (!c) return toast('No company has that name here.');
    if (list.length >= 6) return toast('Six is the most. Remove one first.');
    if (!list.includes(ref(c))) list.push(ref(c)); box.value = ''; draw(); announce(`${c.name} added.`);
  };
  $('[data-add]', root).addEventListener('click', add);
  box.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); add(); } });
  chips.addEventListener('click', (e) => { const b = e.target.closest('[data-drop]'); if (!b) return; list.splice(list.indexOf(b.dataset.drop), 1); draw(); box.focus(); });
  draw(); return () => [...list];
}

// ---- today ----
export const planRows = (items, actions = true) => `<ol class="rows">${items.map((i) => `<li class="${i.status === 'done' ? 'is-done' : ''}" data-q="${esc(i.question_id)}"><div><a class="row-t" href="#/focus/${E(i.question_id)}">${esc(i.title)}</a><p class="small muted">${i.status === 'done' ? 'Done today. ' : ''}${KIND[i.kind] || ''}, about ${i.minutes} min. ${diffTag(i.difficulty)}</p><p class="small">${esc(i.reason)}</p></div>${actions && i.status !== 'done' ? `<div class="acts"><button class="btn btn-sm" type="button" data-item="postpone">Tomorrow<span class="k-sr">: ${esc(i.title)}</span></button><button class="btn btn-sm" type="button" data-item="remove">Remove<span class="k-sr">: ${esc(i.title)}</span></button></div>` : ''}</li>`).join('')}</ol>`;

export const plan = page({ title: 'Today’s plan', nav: 'dashboard',
  async load() { need(); const [q, all, map] = await Promise.all([api.prep.plan(), companyList(), api.prep.map()]); return { q, all, map }; },
  view(ctx, { q, all, map }, { again }) {
    const s = q.settings || {}, topics = [...new Set(map.nodes.flatMap((n) => n.topics))].sort();
    return { title: 'Today’s plan', html: `<div class="frame pgx">${head('Today’s plan', `${day(q.date)}. ${esc(q.note)}`)}
<div class="cols"><div>${q.items.length ? `<p class="muted">${num(q.planned_minutes)} of ${num(s.minutes || 60)} minutes planned.${q.waiting_revisions ? ` ${pl(q.waiting_revisions, 'revision')} more can wait for another day.` : ''}</p>${planRows(q.items)}` : empty('Nothing planned yet', 'Choose your companies or simply set the time you have, then build the plan.')}</div>
<aside><h2>Plan around</h2><form data-f="plan" novalidate>${input('pm', 'minutes', 'Minutes today', { type: 'number', value: s.minutes || 60, extra: 'min="15" max="480" step="5"' })}${input('pd', 'interview_date', 'Interview date, if you have one', { type: 'date', value: s.interview_date || '' })}${select('pf', 'difficulty', 'Difficulty', [['', 'Any'], ['EASY', 'Easy'], ['MEDIUM', 'Medium'], ['HARD', 'Hard']], s.difficulty || '')}${pickerHTML('pc', all)}<details class="fld"><summary class="tlink">Only some topics${s.topics?.length ? ` (${s.topics.length} chosen)` : ''}</summary><div class="checks">${topics.map((t) => `<label class="ck"><input type="checkbox" name="t" value="${esc(t)}"${s.topics?.includes(t) ? ' checked' : ''}>${esc(t)}</label>`).join('')}</div></details><div class="acts" style="margin-top:16px"><button class="btn btn-1" type="submit">Rebuild today’s plan</button></div></form><p class="small muted" style="margin-top:16px"><a class="tlink" href="#/compare">Compare company lists</a></p></aside></div></div>`,
      mount(root) {
        const chosen = picker(root, all, s.companies || []);
        forms(root, { plan: async (v, form) => {
          const topicsChosen = $$('[name=t]:checked', form).map((x) => x.value);
          if (topicsChosen.length > 12) return toast('Twelve topics is the most.');
          await api.prep.build({ minutes: Math.min(480, Math.max(15, Number(v.minutes) || 60)), companies: chosen(), interview_date: v.interview_date || null, difficulty: v.difficulty || null, topics: topicsChosen });
          toast('Plan rebuilt.'); again();
        } });
        $('.frame', root).addEventListener('click', (e) => { const b = e.target.closest('[data-item]'); if (!b) return; hard(b, async () => { await api.prep.change(b.closest('[data-q]').dataset.q, b.dataset.item); toast(b.dataset.item === 'remove' ? 'Removed from today.' : 'Moved to another day.'); again(); }); });
      } };
  } });

// ---- several companies side by side ----
const results = (d) => {
  const small = (o) => Math.min(...d.companies.filter((c) => c.name === o.a || c.name === o.b).map((c) => c.total)) || 1;
  return `<h2 style="margin:40px 0 12px">Coverage</h2><div class="tw"><table><thead><tr><th scope="col">Company</th><th scope="col">Listed</th><th scope="col">You’ve solved</th><th scope="col">Only on this list</th></tr></thead><tbody>${d.companies.map((c) => `<tr><th scope="row">${esc(c.name)}</th><td>${num(c.total)}</td><td>${num(c.solved)}</td><td>${num(c.only_here)}</td></tr>`).join('')}</tbody></table></div>
${d.overlap.length ? `<h2 style="margin:40px 0 4px">Overlap</h2><p class="muted">${pl(d.shared_by_all, 'question')} on every list.</p><ul class="bars">${d.overlap.map((o) => `<li><span>${esc(o.a)} and ${esc(o.b)}</span><span class="mb" aria-hidden="true"><i style="width:${(o.shared / small(o)) * 100}%"></i></span><b>${num(o.shared)} shared</b></li>`).join('')}</ul>` : ''}
<h2 style="margin:40px 0 4px">Where to start</h2><p class="muted">${esc(d.note)}</p><ol class="rows">${d.problems.map((p) => `<li class="${p.solved ? 'is-done' : ''}"><div><a class="row-t" href="#/focus/${E(p.id)}">${esc(p.title)}</a><p class="small muted">${p.solved ? 'Solved. ' : ''}${diffTag(p.difficulty)} ${esc(p.topics || '')}</p><p class="small">${esc(p.why)}</p><details><summary class="tlink">Place in each list</summary><ul class="md">${p.listed_by.map((b) => `<li>${esc(b.company)}: higher than ${Math.round(b.place * 100)}% of that list</li>`).join('')}</ul></details></div><b class="cov" aria-label="On ${p.coverage} of ${d.companies.length} lists">${p.coverage}/${d.companies.length}</b></li>`).join('')}</ol>${d.total_problems > d.problems.length ? `<p class="muted">The first ${d.problems.length} of ${num(d.total_problems)} are shown.</p>` : ''}`;
};
export const compare = page({ title: 'Compare companies', nav: 'companies',
  async load() { need(); const [all, info] = await Promise.all([companyList(), keep('catalog', 5 * 60e3, api.companies.status).catch(() => null)]); return { all, info }; },
  view(ctx, { all, info }) {
    const w = work(), saved = w.store.get('compare') || { companies: [], timeframe: 'all_time', difficulty: '' };
    return { title: 'Compare companies', html: `<div class="frame pgx"><p style="margin-bottom:8px"><a class="tlink" href="#/companies">Companies</a></p>${head('Compare companies', 'See what several companies share, and what only one of them asks.')}${dataLine(info)}<form data-f="compare" class="narrow" novalidate>${pickerHTML('cc', all)}<div class="pair">${select('ct', 'timeframe', 'Asked in', [['all_time', 'All time'], ['30_days', '30 days'], ['60_days', '3 months'], ['90_days', '6 months'], ['more_than_six_months', 'Over 6 months']], saved.timeframe)}${select('cd', 'difficulty', 'Difficulty', [['', 'Any'], ['EASY', 'Easy'], ['MEDIUM', 'Medium'], ['HARD', 'Hard']], saved.difficulty)}</div><div class="acts" style="margin-top:16px"><button class="btn btn-1" type="submit">Compare</button></div></form><div data-out aria-live="polite"></div></div>`,
      mount(root) {
        const chosen = picker(root, all, saved.companies), out = $('[data-out]', root);
        const run = async (v) => { const companies = chosen(); if (!companies.length) return toast('Add at least one company.'); w.store.set('compare', { companies, timeframe: v.timeframe, difficulty: v.difficulty }); const d = await api.prep.companies({ companies, timeframe: v.timeframe, difficulty: v.difficulty, limit: 60 }); out.innerHTML = results(d); announce(`${d.total_problems} questions across ${d.companies.length} companies.`); };
        forms(root, { compare: run });
        if (saved.companies.length) run(saved).catch((e) => { out.innerHTML = `<p class="err-msg" role="alert">${esc(e.message)}</p>`; });
      } };
  } });
