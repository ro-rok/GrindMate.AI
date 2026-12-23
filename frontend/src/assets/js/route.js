// What a saved session says about the five moments. Facts only; nothing is scored.
import { ago, isEdited } from '../../lib/session.js';
import { HINT_LEVELS, STATE_LABEL } from '../../lib/data.js';
// Live questions carry their own starter code from the server; the sample uses the kernel's.
export const editedOf = (s) => s?.starter ? Object.entries(s.drafts).some(([l, v]) => v.trim() !== (s.starter[l] || '').trim()) : isEdited(s);
export const helped = (s) => s.hints > 0 || s.turns.length > 0 || Boolean(s.feedback);
export function revisedSince(s) { const i = Math.max(...['hint', 'feedback', 'ask'].map((t) => s.events.map((e) => e.type).lastIndexOf(t))); return i >= 0 && s.events.slice(i + 1).some((e) => e.type === 'revise'); }
const everRevised = (s) => s.events.some((e) => e.type === 'revise');
export function reached(s) { if (!s?.startedAt) return 0; if (s.outcome) return 4; if (everRevised(s)) return 3; if (helped(s)) return 2; return editedOf(s) ? 1 : 0; }
export function current(s) { if (!s?.startedAt) return 'begin'; if (helped(s) && revisedSince(s)) return 'revise'; if (helped(s)) return 'ask'; return editedOf(s) ? 'attempt' : 'begin'; }
export const mins = (n) => n < 60 ? 'under a minute' : `${Math.round(n / 60)} min`;
export function facts(s) {
  const started = Boolean(s?.startedAt), h = s?.hints || 0;
  return {
    begin: started ? (s.notes.trim() ? 'Plan written' : `Opened ${ago(s.startedAt)}`) : 'Not opened yet',
    attempt: started && editedOf(s) ? (s.elapsed >= 60 ? `Draft, ${mins(s.elapsed)}` : 'Draft started') : 'No draft yet',
    ask: h ? `Level ${h} of 6 shown` : s?.turns.length ? `${s.turns.length} tutor ${s.turns.length === 1 ? 'reply' : 'replies'}` : s?.feedback ? 'Notes on draft' : 'No help yet',
    revise: !started || !helped(s) ? 'Nothing to compare' : revisedSince(s) ? (h ? `Changed since level ${h}` : 'Changed since') : everRevised(s) ? (h ? `Changed before level ${h}` : 'Changed before that') : 'No change since',
    review: s?.outcome ? `Logged ${s.outcome}` : 'Not logged yet'
  };
}
export function momentText(s) { if (!s?.startedAt) return 'Not started'; if (s.outcome === 'solved' || s.outcome === 'stuck') return STATE_LABEL[s.outcome]; if (s.hints) return `Asked level ${s.hints}`; if (s.turns.length) return 'Asked the tutor'; return editedOf(s) ? 'Attempting' : 'Opened'; }
export const lastLine = (s) => (s.drafts[s.lang] || '').split('\n').map((l) => l.trim()).filter(Boolean).pop() || '';
export function stoppedAt(s) { const c = current(s); return { begin: 'reading the question', attempt: 'writing your attempt', ask: s.hints ? `after opening level ${s.hints}, ${HINT_LEVELS[s.hints - 1].name}` : 'after asking for help', revise: 'revising your draft' }[c]; }
export const EVENT = { open: () => ['Opened the question'], attempt: () => ['First change to the draft'], hint: (e) => [`Asked for level ${e.level}`, HINT_LEVELS[e.level - 1].name], ask: () => ['Asked the tutor'], feedback: () => ['Asked for notes on the draft'], revise: () => ['Changed the draft after help'], outcome: (e) => [`Logged ${e.outcome}`], reopen: () => ['Reopened'] };
export const HELP_EVENTS = ['hint', 'ask', 'feedback'];
// The end of a draft, moved left so the last lines stay readable in a small box.
export function tail(s, n) { const l = (s.drafts[s.lang] || '').trimEnd().split('\n').slice(-n); const pad = Math.min(...l.filter((x) => x.trim()).map((x) => x.match(/^\s*/)[0].length)); return l.map((x) => x.slice(Number.isFinite(pad) ? pad : 0)).join('\n'); }
