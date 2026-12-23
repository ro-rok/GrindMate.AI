// What the record shows: a preparation report, the knowledge map and the learning paths.
// Measured figures are kept apart from suggestions, and nothing estimates a chance of passing.
import { $, esc } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { page, num, pl } from './page.js';
import { E, need, head, sub, span, diffTag, OUTCOME } from './kit.js';

export const PROGRESS_NAV = [['progress', 'Report and map'], ['analytics', 'Analytics'], ['history', 'Tutor history']];
const STATE = { independent: 'Demonstrated independence', practising: 'Practising', needs_help: 'Needs assistance', unassessed: 'Unassessed' };
const stateTag = (s) => `<span class="st-tag" data-k="${s}">${STATE[s]}</span>`;

export const progress = page({ title: 'Progress', nav: 'progress',
  async load(ctx) { need(); const days = [7, 30, 90, 365].includes(Number(ctx.query.get('days'))) ? Number(ctx.query.get('days')) : 30; const [r, m, p] = await Promise.all([api.prep.report(days), api.prep.map(), api.prep.paths()]); return { r, m, p, days }; },
  view(ctx, { r, m, p, days }) {
    const x = r.measured, title = new Map(m.nodes.map((n) => [n.id, n.title]));
    return { title: 'Progress', html: `<div class="frame pgx">${sub(PROGRESS_NAV, 'progress')}${head('Progress', esc(r.note), `<div><label class="k-sr" for="days">Period</label><select class="inp" id="days">${[[7, 'Last 7 days'], [30, 'Last 30 days'], [90, 'Last 90 days'], [365, 'Last year']].map(([v, l]) => `<option value="${v}"${v === days ? ' selected' : ''}>${l}</option>`).join('')}</select></div>`)}
<div class="cols"><section aria-labelledby="m-h"><h2 id="m-h">Measured</h2><dl class="stt">${[['Attempts', num(x.attempts)], ['Questions', num(x.distinct_problems)], ['Days active', num(x.active_days)], ['Time recorded', span(x.seconds_recorded)], ['Revisions due', num(x.revisions_due_now)], ['Interviews', num(x.interviews_completed)]].map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl><div class="tw"><table><caption class="k-sr">How attempts ended</caption><thead><tr><th scope="col">How attempts ended</th><th scope="col">Count</th></tr></thead><tbody>${Object.entries(x.outcomes).map(([k, v]) => `<tr><th scope="row">${OUTCOME[k] || k}</th><td>${num(v)}</td></tr>`).join('')}</tbody></table></div><h3 class="hs3">Highest help level used per attempt</h3><ul class="bars">${Object.entries(x.highest_help_level_used).map(([k, v]) => `<li><span>${k === '0' ? 'None' : `Level ${k}`}</span><span class="mb" aria-hidden="true"><i style="width:${x.attempts ? (v / x.attempts) * 100 : 0}%"></i></span><b>${num(v)}</b></li>`).join('')}</ul></section>
<aside aria-labelledby="s-h"><h2 id="s-h">Suggested next</h2>${r.suggestions.length ? `<ol class="rows">${r.suggestions.map((s) => `<li><div><p><b>${esc(s.text)}</b></p><p class="small muted">${esc(s.because)}</p></div></li>`).join('')}</ol>` : '<p class="muted">Nothing to suggest yet. Suggestions appear when the record shows something worth revisiting.</p>'}</aside></div>
<section class="blk" aria-labelledby="k-h"><h2 id="k-h">Knowledge map</h2><p class="muted">Each topic’s state comes only from recorded attempts.</p><details class="rules"><summary class="tlink">What the states mean</summary><dl class="dfl">${Object.entries(m.rules).map(([k, v]) => `<div><dt>${stateTag(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl></details>
<ul class="map">${m.nodes.map((n) => `<li data-k="${n.state}"><h3>${esc(n.title)}</h3>${stateTag(n.state)}<p class="small muted">${esc(n.about)}${n.prerequisites.length ? ` After ${n.prerequisites.map((i) => esc(title.get(i))).join(' and ')}.` : ''}</p>${n.evidence.length ? `<details><summary class="tlink">${pl(n.attempts, 'attempt')}</summary><ul class="md">${n.evidence.map((e) => `<li><a class="tlink" href="#/focus/${E(e.question_id)}">${esc(e.title)}</a>, ${esc((OUTCOME[e.outcome] || e.outcome).toLowerCase())}${e.max_level ? `, level ${e.max_level}` : ''}</li>`).join('')}</ul></details>` : ''}</li>`).join('')}</ul></section>
<section class="blk" aria-labelledby="p-h"><h2 id="p-h">Learning paths</h2><p class="muted">Written by hand, in the order each topic builds on the last.</p>${p.paths.map((path) => `<details class="path"><summary><h3>${esc(path.title)}</h3><span class="small muted">${path.nodes.filter((n) => n.state !== 'unassessed').length} of ${path.nodes.length} started. ${esc(path.about)}</span></summary><ol>${path.nodes.map((n) => `<li><div class="rw"><b>${esc(n.title)}</b>${stateTag(n.state)}<button class="btn btn-sm" type="button" data-node="${esc(n.id)}" aria-expanded="false">Questions<span class="k-sr"> on ${esc(n.title)}</span></button></div><div data-list hidden></div></li>`).join('')}</ol></details>`).join('')}</section></div>`,
      mount(root) {
        $('#days', root).addEventListener('change', (e) => ctx.go(`/progress?days=${e.target.value}`));
        root.addEventListener('click', onNode);
        async function onNode(e) {
          const b = e.target.closest('[data-node]'); if (!b) return;
          const list = b.closest('li').querySelector('[data-list]'), show = list.hidden; list.hidden = !show; b.setAttribute('aria-expanded', String(show));
          if (!show || list.dataset.ready) return;
          list.innerHTML = '<p class="muted">Loading…</p>';
          try { const d = await api.prep.topic(b.dataset.node); list.dataset.ready = '1'; list.innerHTML = d.problems.length ? `<ul class="md">${d.problems.slice(0, 12).map((q) => `<li><a class="tlink" href="#/focus/${E(q.id)}">${esc(q.title)}</a> ${diffTag(q.difficulty)}${q.solved ? ', solved' : ''}</li>`).join('')}</ul>` : '<p class="muted">No questions carry this topic yet.</p>'; }
          catch (x) { list.innerHTML = `<p class="err-msg" role="alert">${esc(x.message)}</p>`; }
        }
        return () => root.removeEventListener('click', onNode);
      } };
  } });
