// The timed interview and its replay. The learner writes and submits on LeetCode and says what
// happened; nothing is executed here and nothing predicts a hiring outcome.
import { $, esc, announce, openDialog, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { clock } from '../../lib/session.js';
import { page, confirmBox } from './page.js';
import { safeLink } from './model.js';
import { E, need, hard, forms, head, area, select, span, stamp, diffTag } from './kit.js';

const STAGE = { understanding: 'Understand', approach: 'Approach', implementation: 'Write', follow_up: 'Follow-up', complexity: 'Complexity', review: 'Review', completed: 'Done' };
const RESULT = [['accepted', 'Accepted on LeetCode'], ['wrong_answer', 'Wrong answer'], ['time_limit', 'Time limit exceeded'], ['runtime_error', 'Runtime error'], ['not_run', 'I didn’t submit it']];
const problemHTML = (d) => `<p class="small muted">${diffTag(d.difficulty)}</p><p class="pre">${esc(d.statement || 'The statement isn’t available here. Read it on LeetCode.')}</p>${d.examples ? `<h3>Examples</h3><pre tabindex="0">${esc(d.examples)}</pre>` : ''}${d.constraints ? `<h3>Constraints</h3><pre tabindex="0">${esc(d.constraints)}</pre>` : ''}${safeLink(d.link) ? `<p><a class="tlink" href="${esc(safeLink(d.link))}" target="_blank" rel="noopener noreferrer">Write and submit on LeetCode</a></p>` : ''}`;
const turn = (t) => `<li class="turn" data-who="${t.role}"><p class="small muted">${t.role === 'interviewer' ? 'Interviewer (AI)' : 'You'}, ${STAGE[t.stage]}</p><p class="pre">${esc(t.text)}</p>${t.code ? `<pre tabindex="0" aria-label="Code you shared">${esc(t.code)}</pre>` : ''}</li>`;

export const interviewRoom = page({ title: 'Interview', nav: 'challenge',
  async load(ctx) { need(); return api.interviews.get(ctx.params.id); },
  view(ctx, first) {
    return { title: `Interview: ${first.title}`, html: `<div class="frame pgx">${head(first.title, 'A practice interview. Say your thinking aloud as you type it.')}<div class="cols cols-iv"><section class="prob" aria-label="The problem">${problemHTML(first)}</section><section aria-label="The interview" data-iv></section></div>
<dialog class="dl" id="fin" aria-labelledby="fin-h"><h2 id="fin-h">End the interview</h2><p>What did LeetCode say? Paste your code if you want it kept with this attempt.</p><form data-f="finish" novalidate>${select('fr', 'external_result', 'Result', RESULT, 'not_run')}${area('fc', 'code', 'Your code (optional)', { max: 20000, rows: 6, mono: true })}<div class="acts"><button class="btn btn-1" type="submit">Finish</button><button class="btn" type="button" data-dialog-close>Keep going</button></div></form></dialog>${confirmBox('ab', 'Abandon this interview?', 'It is recorded as left unfinished. The replay stays.', 'Abandon')}</div>`,
      mount(root) {
        let d = first, at = Date.now(), alive = true, draft = '', code = '';
        const box = $('[data-iv]', root), dlg = $('#fin', root);
        const left = () => Math.max(0, d.remaining_seconds - (d.status === 'running' ? Math.floor((Date.now() - at) / 1000) : 0));
        const tick = () => { const t = $('[data-left]', box); if (!t) return; const n = left(); t.textContent = clock(n); if (!n && d.status === 'running') $('[data-up]', box).hidden = false; };
        const draw = () => {
          if (d.status === 'completed' || d.status === 'abandoned') return ctx.go(`/replay/${E(d.id)}`);
          const i = d.stages.indexOf(d.stage), paused = d.status === 'paused';
          box.innerHTML = `<ol class="stg" aria-label="Stages">${d.stages.slice(0, -1).map((s, n) => `<li class="${n < i ? 'done' : ''}"${n === i ? ' aria-current="step"' : ''}>${STAGE[s]}</li>`).join('')}</ol><div class="clockline"><span class="bigclock" data-left role="timer" aria-label="Time left"></span><button class="btn btn-sm" type="button" data-pause>${paused ? 'Resume' : 'Pause'}</button></div><p class="small" data-up hidden role="status">Time is up. Finish when you’re ready.</p><p class="ask">${esc(d.prompt)}</p><ol class="turns">${d.transcript.map(turn).join('')}</ol>
${paused ? '<p class="muted">Paused. The clock is stopped.</p>' : `<form data-f="say" novalidate>${area('sa', 'text', 'Your answer', { max: 3000, required: true, value: draft })}<details${d.stage === 'implementation' || code ? ' open' : ''}><summary class="tlink">Share code with this answer</summary>${area('sc', 'code', 'Code', { max: 20000, rows: 7, mono: true, value: code })}</details><label class="ck" style="margin-top:12px"><input type="checkbox" name="ask_interviewer" checked>Ask the AI interviewer to respond</label><div class="acts" style="margin-top:14px"><button class="btn btn-1" type="submit">Send</button>${d.stage !== 'review' ? '<button class="btn" type="button" data-next>Next stage</button>' : ''}</div></form>`}
<div class="acts iv-end"><button class="btn btn-sm" type="button" data-finish>Finish</button><button class="btn btn-sm btn-bad" type="button" data-abandon>Abandon</button></div>`;
          tick();
        };
        const take = (next) => { d = next; at = Date.now(); if (alive) draw(); };
        const reload = async () => take(await api.interviews.get(d.id));
        const guard = async (fn) => { try { await fn(); } catch (e) { if (e.data?.code === 'interview_moved') await reload(); throw e; } };
        box.addEventListener('input', (e) => { if (e.target.name === 'text') draft = e.target.value; if (e.target.name === 'code') code = e.target.value; });
        box.addEventListener('click', (e) => {
          const b = e.target.closest('button'); if (!b) return;
          if (b.matches('[data-pause]')) hard(b, () => guard(async () => take(await api.interviews[d.status === 'paused' ? 'resume' : 'pause'](d.id))));
          else if (b.matches('[data-next]')) hard(b, () => guard(async () => { take(await api.interviews.advance(d.id, d.stage)); announce(`Next: ${STAGE[d.stage]}. ${d.prompt}`); }));
          else if (b.matches('[data-finish]')) { $('#fc', dlg).value = code; openDialog(dlg, { opener: b }); }
          else if (b.matches('[data-abandon]')) openDialog($('#ab', root), { opener: b, onClose: (v) => { if (v === 'yes') hard(b, () => guard(async () => take(await api.interviews.finish(d.id, { external_result: 'abandoned' })))); } });
        });
        forms(root, {
          say: (v) => guard(async () => { const next = await api.interviews.say(d.id, { text: v.text.trim(), code: v.code || '', ask_interviewer: Boolean(v.ask_interviewer) }); draft = ''; take(next); $('[name=text]', box)?.focus(); if (v.ask_interviewer) announce('The interviewer replied.'); }),
          finish: (v) => guard(async () => { const next = await api.interviews.finish(d.id, v); dlg.close(); toast('Interview finished.'); take(next); })
        });
        draw(); const t = setInterval(tick, 1000);
        return () => { alive = false; clearInterval(t); dlg.close(); };
      } };
  } });

const KIND = { interview_started: 'Started', interview_stage: 'Moved to', interview_answer: 'Answered', interview_paused: 'Paused', interview_resumed: 'Resumed', hint: 'Opened help', tutor: 'Asked the tutor', snapshot: 'Saved a version', finished: 'Ended', opened: 'Opened the question', plan: 'Wrote a plan', approach_initial: 'First approach', approach_revised: 'Revised approach', approach_final: 'Final approach', explanation: 'Explained it back' };
export const eventLine = (e) => { const x = e.data || {}; return `${KIND[e.kind] || e.kind}${e.kind === 'interview_stage' ? ` ${STAGE[x.stage] || x.stage}` : e.kind === 'hint' ? ` level ${x.level}` : e.kind === 'finished' ? `: ${String(x.outcome || '').replace(/_/g, ' ')}` : x.text ? `: ${x.text}` : x.label ? `: ${x.label}` : ''}`; };
const retroHTML = (r, events) => { if (!r) return ''; const at = new Map(events.map((e) => [e.id, e])); return `<ul class="rows">${r.points.map((p) => `<li><div><p><b>${p.kind === 'strength' ? 'Went well' : 'To improve'}.</b> ${esc(p.text)}</p><p class="small muted">Based on: ${p.event_ids.map((i) => `<a class="tlink" href="#ev-${esc(i)}" data-ev="${esc(i)}">${esc(eventLine(at.get(i) || { kind: 'event' }).slice(0, 40))}</a>`).join(', ')}</p></div></li>`).join('')}</ul><p class="sim">Written by an AI model from the record below. It can be wrong and it is not a rating.</p>`; };

export const replay = page({ title: 'Replay', nav: 'challenge',
  async load(ctx) { need(); return api.interviews.replay(ctx.params.id); },
  view(ctx, { interview: d, facts, events, note }) {
    const said = d.transcript.filter((t) => t.role === 'learner'); let n = 0;
    const result = facts.external_result === 'abandoned' ? 'Abandoned' : RESULT.find(([k]) => k === facts.external_result)?.[1] || 'Not finished';
    return { title: `Replay: ${d.title}`, html: `<div class="frame pgx"><p style="margin-bottom:8px"><a class="tlink" href="#/challenge">Challenge</a></p>${head(d.title, `${result}. ${esc(note)}`, `<a class="btn" href="#/focus/${E(d.question_id)}">Open the question</a>`)}
<div class="cols"><div><h2>Timeline</h2><ol class="tl">${events.map((e) => { const t = e.kind === 'interview_answer' ? said[n++] : null; return `<li id="ev-${esc(e.id)}" tabindex="-1" class="${e.kind === 'hint' || e.kind === 'tutor' ? 'g' : ''}"><b>${esc(eventLine(e))}</b>${t ? `<span class="pre">${esc(t.text)}</span>` : ''}<span>${stamp(e.at)}</span></li>`; }).join('')}</ol>
<section class="blk"><h2>Retrospective</h2><div data-retro>${retroHTML(d.retrospective, events) || '<p class="muted">An AI can point to what went well and what to work on, citing moments from the timeline.</p>'}</div>${d.status === 'completed' || d.status === 'abandoned' ? `<div class="acts" style="margin-top:12px"><button class="btn" type="button" data-write-retro>${d.retrospective ? 'Write it again' : 'Write a retrospective'}</button></div>` : ''}</section></div>
<aside><h2>Measured</h2><dl class="dfl"><div><dt>Time used</dt><dd>${span(facts.total_seconds)} of ${span(facts.allowed_seconds)}</dd></div><div><dt>Answers</dt><dd>${facts.answers}</dd></div><div><dt>Interviewer replies</dt><dd>${facts.interviewer_questions}</dd></div><div><dt>Hints opened</dt><dd>${facts.hints_opened}</dd></div></dl><h3 class="hs3">Time per stage</h3><ul class="bars">${Object.entries(facts.seconds_per_stage).map(([k, v]) => `<li><span>${STAGE[k] || k}</span><span class="mb" aria-hidden="true"><i style="width:${(v / Math.max(1, facts.total_seconds)) * 100}%"></i></span><b>${span(v)}</b></li>`).join('')}</ul>${facts.stages_not_reached.length ? `<p class="small muted">Not reached: ${facts.stages_not_reached.map((s) => STAGE[s]).join(', ')}.</p>` : ''}</aside></div></div>`,
      mount(root) {
        root.addEventListener('click', jump);
        function jump(e) { const a = e.target.closest('[data-ev]'); if (!a) return; e.preventDefault(); const t = document.getElementById(`ev-${a.dataset.ev}`); t?.scrollIntoView({ block: 'center' }); t?.focus({ preventScroll: true }); }
        $('[data-write-retro]', root)?.addEventListener('click', (e) => hard(e.currentTarget, async () => { const r = await api.interviews.retrospective(d.id); $('[data-retro]', root).innerHTML = retroHTML(r, events) || '<p class="muted">The record was too short to say anything.</p>'; announce('The retrospective is ready.'); }));
        return () => root.removeEventListener('click', jump);
      } };
  } });
