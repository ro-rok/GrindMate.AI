// The part of a question's review that lives on the account: how the approach changed, versions
// worth comparing, and everything that happened, in order. Nothing here runs or marks code.
import { $, $$, esc, announce, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { syncWorkspace } from './sync.js';
import { eventLine } from './interview.js';
import { E, hard, forms, input, area, select, stamp, diffText } from './kit.js';

const RESULT = [['not_run', 'Not run'], ['accepted', 'Accepted on LeetCode'], ['wrong_answer', 'Wrong answer'], ['time_limit', 'Time limit exceeded'], ['runtime_error', 'Runtime error']];
const label = (v) => `${v.label || 'Version'}, ${stamp(v.at)}`;
const version = (v) => `<li data-version="${esc(v.id)}"><div><p><b>${esc(v.label || 'Version')}</b></p><p class="small muted">${stamp(v.at)}${v.language ? `, ${esc(v.language)}` : ''}, ${RESULT.find(([k]) => k === v.external_result)?.[1] || 'Not run'}${v.help_level ? `, after level ${v.help_level} help` : ''}${v.time_complexity ? `, time ${esc(v.time_complexity)}` : ''}${v.space_complexity ? `, space ${esc(v.space_complexity)}` : ''}</p>${v.explanation ? `<p class="small pre">${esc(v.explanation)}</p>` : ''}${v.code ? `<details><summary class="tlink">Code</summary><pre tabindex="0">${esc(v.code)}</pre></details>` : ''}</div><button class="btn btn-sm" type="button" data-drop-version>Delete<span class="k-sr"> ${esc(label(v))}</span></button></li>`;

export const recordHTML = '<section class="blk adm" data-record aria-label="On your account"><p class="muted">Loading what your account holds…</p></section>';

export function mountRecord(root, { w, slug, id, onApply }) {
  const box = $('[data-record]', root); if (!box) return { queue() {}, destroy() {} };
  let alive = true, versions = [];
  const sync = syncWorkspace({ w, key: slug, id, onStatus: (t) => { const el = $('[data-sync]', box); if (el) el.textContent = t; }, onApply });
  const S = () => w.get(slug);
  const picks = () => versions.map((v) => [v.id, label(v)]);

  const drawVersions = () => {
    $('[data-versions]', box).innerHTML = versions.length ? `<ul class="rows">${versions.map(version).join('')}</ul>` : '<p class="muted">None saved yet.</p>';
    $('[data-compare]', box).innerHTML = versions.length > 1 ? `<form data-f="diff" novalidate><div class="pair">${select('cmp-a', 'before', 'Earlier', picks(), versions.at(-1).id)}${select('cmp-b', 'after', 'Later', picks(), versions[0].id)}</div><div class="acts" style="margin-top:12px"><button class="btn" type="submit">Compare</button></div></form><div data-diff aria-live="polite"></div>` : '';
  };

  async function draw() {
    await sync.load();
    let snaps, line;
    try { [snaps, line] = await Promise.all([api.workspaces.snapshots(id), api.workspaces.timeline(id)]); }
    catch (e) { if (alive) box.innerHTML = `<p class="muted">Your account record didn’t load. ${esc(e.message)}</p>`; return; }
    if (!alive) return;
    versions = snaps.snapshots;
    const s = S(), first = s.approach?.initial || '', events = line.events;
    box.innerHTML = `<p class="small muted" data-sync role="status"></p>
<section class="blk"><h2>Your approach, then and now</h2>${first ? `<h3 class="hs3">First</h3><p class="pre">${esc(first)}</p>` : '<p class="muted">No first approach was recorded for this question.</p>'}${s.notes && s.notes !== first ? `<h3 class="hs3">As your notes stand</h3><p class="pre">${esc(s.notes)}</p>` : ''}<label for="af" class="hs3">Final approach, in your own words</label><textarea class="inp" id="af" rows="3" maxlength="2000">${esc(s.approach?.final || '')}</textarea></section>
<section class="blk"><h2>Saved versions</h2><p class="muted">Keep a brute-force attempt and the better one, then put them side by side.</p><div data-versions></div><div data-compare></div>
<details style="margin-top:20px"><summary class="tlink">Save the current draft as a version</summary><form data-f="version" novalidate>${input('v-l', 'label', 'Name', { max: 80, value: versions.length ? '' : 'First working idea' })}${area('v-e', 'explanation', 'How it works', { max: 2000 })}<div class="pair">${input('v-t', 'time_complexity', 'Time complexity', { max: 40 })}${input('v-s', 'space_complexity', 'Space complexity', { max: 40 })}</div>${select('v-r', 'external_result', 'What LeetCode said', RESULT, 'not_run')}<div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Save version</button></div></form></details></section>
<section class="blk"><h2>Timeline</h2>${events.length ? `<ol class="tl">${events.map((e) => `<li class="${e.kind === 'hint' || e.kind === 'tutor' ? 'g' : ''}"><b>${esc(eventLine(e))}</b><span>${stamp(e.at)}</span></li>`).join('')}</ol>` : '<p class="muted">Nothing recorded on your account yet.</p>'}</section>
<div class="acts"><a class="btn" href="#/challenge/q/${E(id)}?at=explain">Explain it back</a><a class="btn" href="#/challenge/q/${E(id)}?at=edges">Edge cases</a><a class="btn" href="#/revise?at=mistakes">Note a mistake</a></div>`;
    drawVersions();
    $('#af', box).addEventListener('input', (e) => { w.setApproach(slug, 'final', e.target.value); sync.queue(); });
    forms(root, {
      version: async (v, form) => {
        const code = (S().drafts[S().lang] || '').slice(0, 20000);
        if (!code.trim() && !v.explanation.trim()) return toast('Write some code or an explanation first.');
        const saved = await api.workspaces.keep(id, { ...v, code, language: S().lang === 'plain' ? '' : S().lang });
        versions = [saved, ...versions]; form.reset(); drawVersions(); toast('Version saved.');
      },
      diff: async (v) => {
        const d = await api.workspaces.compare(v.before, v.after);
        $('[data-diff]', box).innerHTML = `<h3 class="hs3">Code</h3>${diffText(d.code_diff, 'Code changes')}${d.explanation_diff ? `<h3 class="hs3">Explanation</h3>${diffText(d.explanation_diff, 'Explanation changes')}` : ''}<p class="sim">${esc(d.note)}</p>`;
        announce('The comparison is shown.');
      }
    });
  }
  box.addEventListener('click', (e) => { const b = e.target.closest('[data-drop-version]'); if (!b) return; hard(b, async () => { const vid = b.closest('[data-version]').dataset.version; await api.workspaces.removeSnapshot(vid); versions = versions.filter((v) => v.id !== vid); drawVersions(); toast('Version deleted.'); }); });
  draw();
  return { queue: () => sync.queue(), destroy() { alive = false; sync.destroy(); } };
}
