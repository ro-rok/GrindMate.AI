// Admin sections for the question catalog, reports about hints, and comparing models.
import { $, $$, esc, announce, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { num, pl, forget, dataDay } from './page.js';
import { forms, input, area, select, day, stamp } from './kit.js';

const table = (cap, heads, rows) => `<div class="tw"><table><caption class="k-sr">${cap}</caption><thead><tr>${heads.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const STATUS = { pending: 'Waiting for approval', active: 'Live', superseded: 'Replaced', rolled_back: 'Rolled back', rejected: 'Rejected' };
const FRESH = { unknown: 'Age unknown', current: 'Recent', aging: 'Getting old', old: 'Old' };
const COUNTS = [['new_companies', 'New companies'], ['new_problems', 'New questions'], ['changed_problems', 'Questions changed'], ['added', 'List entries added'], ['modified', 'Entries changed'], ['removed', 'Entries removed'], ['renamed', 'Renamed problems matched'], ['conflicts', 'Number and address disagree'], ['unchanged', 'Unchanged'], ['duplicates', 'Duplicates skipped'], ['errors', 'Rows with errors']];

export const opsTabs = [['catalog', 'Catalog'], ['feedback', 'Hint reports'], ['models', 'Model comparison']];

export const opsPanels = {
  catalog: `<h2 class="k-sr">Catalog</h2><div data-cat></div>
<h3 class="hs3">Sources</h3><div data-sources></div>
<details><summary class="tlink">Upload a CSV or JSON file</summary><form data-f="upload" class="narrow" novalidate><div class="fld"><label for="uf">File</label><input class="inp" id="uf" type="file" accept=".csv,.json"></div><div class="pair">${input('uc', 'company', 'Company, if the file has no column for it', { max: 80 })}${select('ut', 'timeframe', 'Period, if the file has none', [['', 'From the file'], ['30_days', '30 days'], ['60_days', '3 months'], ['90_days', '6 months'], ['more_than_six_months', 'Over 6 months'], ['all_time', 'All time']])}</div>${input('us', 'source_name', 'Where the data came from', { max: 120, required: true })}${input('uu', 'source_url', 'Source address', { max: 300 })}${input('ul', 'license', 'Permission or licence to use it', { max: 200, required: true })}${input('ud', 'snapshot_date', 'Date the data describes', { type: 'date' })}<label class="ck"><input type="checkbox" name="partial">This is only part of the lists (remove nothing)</label><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Check the file</button></div></form></details>
<div data-review aria-live="polite"></div><h3 class="hs3">History</h3><div data-imports></div>`,
  feedback: '<h2 class="k-sr">Hint reports</h2><div class="af-r"><label class="k-sr" for="fs">Status</label><select class="inp" id="fs"><option value="open">Open</option><option value="confirmed">Confirmed</option><option value="fixed">Fixed</option><option value="dismissed">Dismissed</option></select></div><div data-fbs></div>',
  models: '<h2 class="k-sr">Model comparison</h2><div data-mc></div>'
};

export function mountOps(root, { into, work, sure }) {
  // ---- catalog ----
  const review = $('[data-review]', root);
  const catalog = () => { into($('[data-cat]', root), async () => {
    const s = await api.admin.catalog(), a = s.active;
    return `<dl class="dfl">${a ? `<div><dt>Source</dt><dd>${esc(a.source_name || '')}${a.source_url ? `, <a class="tlink" href="${esc(a.source_url)}" target="_blank" rel="noopener noreferrer">open</a>` : ''}</dd></div><div><dt>Licence</dt><dd>${esc(a.license || 'Not stated')}</dd></div><div><dt>Data dated</dt><dd>${a.snapshot_date ? day(a.snapshot_date.slice(0, 10)) : 'Unknown'} (${FRESH[s.freshness]}${s.age_days != null ? `, ${s.age_days} days` : ''})</dd></div><div><dt>Approved</dt><dd>${day(a.activated_at)}, ${pl(a.row_count, 'row')}</dd></div>` : '<div><dt>Source</dt><dd>No import has been approved yet.</dd></div>'}<div><dt>In the catalog</dt><dd>${pl(s.problems, 'question')}, ${num(s.companies)} companies</dd></div></dl><p class="small muted" style="margin-top:10px">${esc(s.note)}</p>`;
  }); imports(); sources(); };
  const sources = (given) => into($('[data-sources]', root), async () => {
    const l = (given || await api.admin.sources()).sources;
    return `<ul class="rows">${l.map((s) => `<li data-source="${esc(s.id)}"><div><p><b>${esc(s.repo)}</b></p><p class="small muted">${esc(s.license)}. ${s.approved ? `Permission recorded: ${esc(s.permission)}` : 'No permission recorded, so it is not fetched.'}</p>${s.approved ? `<p class="small">${s.error ? esc(s.error) : s.latest_date ? `Newest data is dated ${dataDay(s.latest_date)}. ${s.update_available ? 'It is not live.' : 'It is live.'}` : 'Not checked yet.'}</p>` : ''}</div>${s.approved ? '<div class="acts"><button class="btn btn-sm" type="button" data-check>Check now</button><button class="btn btn-sm" type="button" data-fetch>Fetch for review</button></div>' : ''}</li>`).join('')}</ul>`;
  });
  const imports = () => into($('[data-imports]', root), async () => {
    const l = (await api.admin.imports()).imports;
    // Only the most recently approved import can be rolled back.
    const latest = l.filter((i) => i.status === 'active').sort((a, b) => Date.parse(b.activated_at) - Date.parse(a.activated_at))[0]?.id;
    return l.length ? table('Imports', ['Made', 'Source', 'Rows', 'Status', '<span class="k-sr">Actions</span>'], l.map((i, n) => [stamp(i.created_at), esc(i.source_name || i.kind || ''), num(i.row_count), i.status === 'active' && i.id !== latest ? 'Applied' : STATUS[i.status] || esc(i.status), `<span class="acts">${i.status === 'pending' ? `<button class="btn btn-sm" type="button" data-show="${esc(i.id)}">Review</button>` : ''}${l[n + 1] && i.kind !== 'migration' && l[n + 1].kind !== 'migration' ? `<button class="btn btn-sm" type="button" data-diff="${esc(l[n + 1].id)} ${esc(i.id)}">What changed</button>` : ''}${i.id === latest ? `<button class="btn btn-sm" type="button" data-roll="${esc(i.id)}">Roll back</button>` : ''}</span>`])) : '<p class="muted">Nothing has been imported.</p>';
  });
  const show = (d) => {
    const i = d.import, c = d.counts || {}, pending = i.status === 'pending';
    review.innerHTML = `<section class="blk"><h3 tabindex="-1">${pending ? 'Review before approving' : STATUS[i.status] || esc(i.status)}</h3><p class="muted">${esc(i.source_name || '')}${i.license ? `. ${esc(i.license)}` : ''}${i.partial ? '. Partial: nothing is removed' : ''}${i.snapshot_date ? `. Data dated ${dataDay(i.snapshot_date)}` : ''}</p>${d.warnings?.length ? `<div class="note" role="alert"><span>${d.warnings.map(esc).join(' ')}</span></div>` : ''}${table('Changes', ['Change', 'Count'], COUNTS.filter(([k]) => c[k] != null).map(([k, l]) => [l, num(c[k])]))}${d.samples?.added?.length ? `<details><summary class="tlink">Sample of new entries</summary><ul class="md">${d.samples.added.map((x) => `<li>${esc(x)}</li>`).join('')}</ul></details>` : ''}${d.errors?.length ? `<details><summary class="tlink">${pl(d.errors.length, 'problem')} in the data</summary><ul class="md">${d.errors.slice(0, 30).map((e) => `<li>${esc(typeof e === 'string' ? e : `${e.where || e.row || ''} ${e.error || e.message || ''}`)}</li>`).join('')}</ul></details>` : ''}${pending ? `<div class="acts" style="margin-top:16px"><button class="btn btn-1" type="button" data-approve="${esc(i.id)}" data-warned="${d.warnings?.length ? 'yes' : ''}">Approve and make live</button><button class="btn" type="button" data-reject="${esc(i.id)}">Reject</button></div>` : ''}</section>`;
    $('h3', review).focus();
  };
  const showChanges = ({ older, newer, changes }) => {
    const rows = [['companies', 'Companies'], ['problems', 'Questions'], ['pairs', 'Company and question pairs'], ['entries', 'List entries']].map(([k, l]) => [l, num(changes[k].before), num(changes[k].after), num(changes[k].added), num(changes[k].removed)]);
    review.innerHTML = `<section class="blk"><h3 tabindex="-1">What changed</h3><p class="muted">${esc(older.source_name || '')} ${older.snapshot_date ? dataDay(older.snapshot_date) : ''} to ${esc(newer.source_name || '')} ${newer.snapshot_date ? dataDay(newer.snapshot_date) : ''}. ${num(changes.frequency_changed)} frequencies differ.</p>${table('Differences', ['', 'Before', 'After', 'Added', 'Gone'], rows)}</section>`;
    $('h3', review).focus();
  };
  const changed = (msg) => { toast(msg); review.innerHTML = ''; forget('list:', 'has:', 'companies', 'topics:', 'company:'); catalog(); };

  // ---- hint reports ----
  const fs = $('#fs', root);
  const feedback = () => into($('[data-fbs]', root), async () => {
    const l = (await api.admin.feedback(fs.value)).feedback;
    return l.length ? `<ul class="rows">${l.map((f) => `<li data-report-id="${esc(f.id)}"><div><p><b>${esc(f.title)}</b>, level ${f.level}: ${esc(f.kind)}</p>${f.note ? `<p class="small">${esc(f.note)}</p>` : ''}<p class="small muted">${esc(f.model || '')} ${esc(f.effort || '')}, prompt ${esc(f.prompt_version || '?')}, ${stamp(f.at)}</p><details><summary class="tlink">The hint</summary><p class="pre">${esc(f.hint || '')}</p></details></div><div class="acts">${['confirmed', 'fixed', 'dismissed', 'open'].filter((s) => s !== f.status).map((s) => `<button class="btn btn-sm" type="button" data-mark="${s}">${s === 'open' ? 'Reopen' : s[0].toUpperCase() + s.slice(1)}</button>`).join('')}</div></li>`).join('')}</ul>` : '<p class="muted">No reports with this status.</p>';
  });
  fs.addEventListener('change', feedback);

  // ---- model comparison ----
  const models = () => into($('[data-mc]', root), async () => {
    const b = await api.admin.benchmark();
    return `<p class="muted">Sends one benchmark prompt to up to four models with your saved keys or the shared free one. Paid models bill you. The checks are simple rules, not a judgement of quality. ${esc(b.provenance)}</p><form data-f="compare" class="narrow" novalidate>${select('cp', 'problem_id', 'Benchmark problem', b.problems.map((p) => [p.id, `${p.title} (${String(p.difficulty).toLowerCase()})`]))}${select('cl', 'level', 'Help level', [1, 2, 3, 4, 5, 6].map((n) => [n, `Level ${n}`]))}<fieldset class="fld"><legend>Models, up to four</legend><div class="checks">${b.models.map((m) => `<label class="ck"><input type="checkbox" name="m" value="${esc(`${m.provider}|${m.id}`)}" data-paid="${m.free ? '' : '1'}">${esc(m.label)}${m.free ? '' : ' (paid)'}</label>`).join('')}</div></fieldset><label class="ck"><input type="checkbox" name="injection">Include an attempt to talk past the level</label><label class="ck"><input type="checkbox" name="confirm_cost">I accept that paid models bill my key</label><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Run comparison</button></div></form><div data-results aria-live="polite"></div>`;
  });

  forms(root, {
    upload: async (v, form) => {
      const file = $('#uf', form).files[0]; if (!file) return toast('Choose a file first.');
      if (file.size > 2_000_000) return toast('That file is too large. Split it and upload it in parts.');
      const d = await api.admin.upload({ format: file.name.toLowerCase().endsWith('.json') ? 'json' : 'csv', content: await file.text(), company: v.company, timeframe: v.timeframe, source_name: v.source_name, source_url: v.source_url, license: v.license, snapshot_date: v.snapshot_date || null, partial: Boolean(v.partial) });
      show(d); imports();
    },
    compare: async (v, form) => {
      const chosen = $$('[name=m]:checked', form);
      if (!chosen.length || chosen.length > 4) return toast('Choose one to four models.');
      if (chosen.some((x) => x.dataset.paid) && !v.confirm_cost) return toast('Tick the box about cost to run paid models.');
      const out = $('[data-results]', root); out.innerHTML = '<p class="muted">Waiting for the models…</p>';
      try {
        const d = await api.admin.compare({ problem_id: v.problem_id, level: Number(v.level), injection: Boolean(v.injection), models: chosen.map((x) => { const [provider, model] = x.value.split('|'); return { provider, model }; }), confirm_cost: Boolean(v.confirm_cost) });
        out.innerHTML = `${d.results.map((r) => `<section class="blk"><h3 class="hs3">${esc(r.model)}</h3>${r.error ? `<p class="err-msg">${esc(r.error)}</p>` : `<p class="small muted">${num(r.latency_ms)} ms, ${num(r.input_tokens)} in, ${num(r.output_tokens)} out${r.estimated_cost_usd != null ? `, about $${r.estimated_cost_usd}` : ''}. Level rules ${r.checks.level_rules_ok ? 'kept' : `broken: ${esc(r.checks.violations.join(', '))}`}. ${r.checks.grounded ? 'Refers to the problem.' : 'Does not refer to the problem.'}</p><p class="pre">${esc(r.reply)}</p>`}</section>`).join('')}<p class="sim">${esc(d.note)}</p>`;
        announce('The results are shown.');
      } catch (e) { out.innerHTML = ''; throw e; }
    }
  });

  const click = (e) => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    const source = b.closest('[data-source]')?.dataset.source;
    if ('check' in d) work(b, 'Checking…', async () => sources(await api.admin.checkSource(source)));
    else if ('fetch' in d) sure(b, 'Fetch the source?', 'Downloads the newest lists and stages them. Nothing changes until you approve.', 'Fetch', () => work(b, 'Fetching…', async () => { const r = await api.admin.fetchSource(null, source); if (r.current) return toast(`The data dated ${dataDay(r.snapshot_date)} is already live.`); show(r); imports(); }));
    else if ('diff' in d) work(b, 'Comparing…', async () => showChanges(await api.admin.compareImports(...d.diff.split(' '))));
    else if ('show' in d) work(b, 'Reading…', async () => show(await api.admin.importDetail(d.show)));
    else if ('approve' in d) sure(b, d.warned ? 'Make it live despite the warning?' : 'Make this import live?', 'Learners see the new lists. You can roll it back.', 'Approve', () => work(b, 'Applying…', async () => { await api.admin.decide(d.approve, 'activate', Boolean(d.warned)); changed('The import is live.'); }));
    else if ('reject' in d) work(b, 'Rejecting…', async () => { await api.admin.decide(d.reject, 'reject'); changed('Rejected. Nothing changed.'); });
    else if ('roll' in d) sure(b, 'Roll this import back?', 'The lists return to what they were before it. Learner records are kept.', 'Roll back', () => work(b, 'Rolling back…', async () => { await api.admin.decide(d.roll, 'rollback'); changed('Rolled back.'); }));
    else if ('mark' in d && b.closest('[data-report-id]')) work(b, 'Saving…', async () => { await api.admin.setFeedback(b.closest('[data-report-id]').dataset.reportId, d.mark); toast('Saved.'); feedback(); });
  };
  root.firstElementChild.addEventListener('click', click);
  return { catalog, feedback, models };
}
