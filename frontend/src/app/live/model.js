// The learner's own work in the app. Drafts, notes, copies and what happened stay in this
// browser, kept apart per account; solved marks, time, help and settings belong to the server.
import { createPractice } from '../../lib/session.js';
import { user } from '../../assets/js/api.js';
import { editedOf } from '../../assets/js/route.js';
import { esc } from '../../lib/ui.js';
import { HINT_LEVELS } from '../../lib/data.js';

const cache = new Map();
/** What is kept on the account, read from the browser's record. The first approach is kept as written. */
export function syncFields(s) {
  const notes = (s.notes || '').slice(0, 8000), first = s.approach?.initial || '';
  return {
    code: s.touched || s.sync?.version ? (s.drafts[s.lang] || '').slice(0, 20000) : '', language: s.lang === 'plain' ? '' : s.lang,
    notes, approach_initial: first, approach_revised: first && notes.slice(0, 2000) !== first ? notes.slice(0, 2000) : '',
    approach_final: s.approach?.final || '', reflection: (s.reflection || '').slice(0, 4000)
  };
}
export const differs = (a, b) => ['code', 'language', 'notes', 'approach_initial', 'approach_revised', 'approach_final', 'reflection'].some((k) => (a?.[k] || '') !== (b?.[k] || ''));
export function work() {
  const id = user()?.id || 'guest'; if (cache.has(id)) return cache.get(id);
  const p = createPractice(`live-${id}`);
  if (id !== 'guest') { // what was written before logging in comes along
    const g = work.guest ||= createPractice('live-guest'), a = g.store.get('sessions'); const b = p.store.get('sessions'); let n = 0;
    for (const [k, s] of Object.entries(a)) if (!b[k]) { b[k] = s; n++; } if (n) p.store.set('sessions', b); if (Object.keys(a).length) g.store.set('sessions', {});
  }
  const touched = (s) => Boolean(editedOf(s) || s.hints || s.notes || s.turns.length || s.sync?.version);
  const up = (ref, fn, o) => p.write(ref, (s) => { fn(s); s.touched = touched(s); }, o);
  const log = (s, type, meta) => { s.events.push({ at: Date.now(), type, ...meta }); if (s.events.length > 60) s.events.shift(); };
  const copy = (s, reason) => { const code = s.drafts[s.lang] || '', l = s.snapshots.at(-1); if (l && l.code === code && l.lang === s.lang) return; s.snapshots.push({ at: Date.now(), reason, lang: s.lang, code, hints: s.hints }); if (s.snapshots.length > 12) s.snapshots.splice(1, 1); };
  const helped = (s) => { const l = s.events.at(-1); if (l && ['hint', 'feedback', 'ask'].includes(l.type)) log(s, 'revise'); };
  const w = {
    ...p,
    /** Called each time a question arrives from the server. Never replaces something the learner wrote. */
    prepare(ref, q, snippets) {
      return up(ref, (s) => {
        s.meta = { ...s.meta, id: q.id, title: q.title, difficulty: (q.difficulty || '').toLowerCase(), company: q.company_name || s.meta?.company || '', companyRef: w.store.get('lastCompany') || s.meta?.companyRef || '', link: safeLink(q.link) };
        if (snippets?.length) { const st = Object.fromEntries(snippets.map((x) => [x.langSlug, x.code])); if (!s.starter || s.bare) { const wrote = s.starter ? editedOf(s) : false; s.langs = snippets.map((x) => [x.langSlug, x.lang]); if (!wrote) { s.lang = ['python3', 'python', snippets[0].langSlug].find((k) => k in st); s.drafts = { [s.lang]: st[s.lang] }; s.caret = null; } else { s.langs = [...s.langs.filter(([k]) => k !== 'plain'), ...(s.drafts.plain != null ? [['plain', 'Plain text']] : [])]; st.plain = ''; } s.starter = st; s.bare = false; } }
        else if (!s.starter) { s.starter = { plain: '' }; s.langs = [['plain', 'Plain text']]; s.lang = 'plain'; s.drafts = { plain: '' }; s.bare = true; }
        s.hintText ||= {}; if (q.solved && s.outcome !== 'solved') { s.outcome = 'solved'; s.state = 'solved'; } if (!q.solved && s.outcome === 'solved') { s.outcome = null; s.state = 'attempting'; }
      }, { touch: false });
    },
    saveDraft: (ref, code, caret) => up(ref, (s) => { const was = s.drafts[s.lang]; s.drafts[s.lang] = code; s.caret = caret; if (was !== code) { if (s.state === 'not_started') { s.state = 'attempting'; log(s, 'attempt'); } helped(s); } }),
    setLang: (ref, l) => up(ref, (s) => { s.lang = l; s.caret = null; s.drafts[l] ??= s.starter?.[l] || ''; }),
    saveNotes: (ref, v) => up(ref, (s) => { s.notes = v; }),
    setApproach: (ref, which, v) => up(ref, (s) => { s.approach = { ...s.approach, [which]: v.slice(0, 2000) }; }),
    setSync: (ref, sync) => p.write(ref, (s) => { s.sync = sync; }, { touch: false }),
    /** The account's copy replaces this browser's. */
    applyRemote: (ref, r) => up(ref, (s) => {
      if (r.language) s.lang = r.language; if (r.code || r.version) s.drafts[s.lang] = r.code || s.starter?.[s.lang] || ''; s.caret = null;
      s.notes = r.notes || ''; s.reflection = r.reflection || ''; s.approach = { initial: r.approach_initial || '', final: r.approach_final || '' };
      s.sync = { version: r.version }; s.sync.sent = { ...syncFields({ ...s, touched: true }) };
    }),
    /** Holds on to a copy that is about to be replaced. */
    keepText: (ref, code, lang) => up(ref, (s) => { if (code) { s.snapshots.push({ at: Date.now(), reason: 'manual', lang: lang || s.lang, code, hints: s.hints }); if (s.snapshots.length > 12) s.snapshots.splice(1, 1); } }),
    setOutcome: (ref, o) => up(ref, (s) => { s.outcome = o; s.state = o; copy(s, o); log(s, 'outcome', { outcome: o }); }),
    keep: (ref, reason) => up(ref, (s) => copy(s, reason)),
    addHint: (ref, level, text) => up(ref, (s) => { const fresh = level > s.hints; if (fresh) copy(s, 'hint'); s.hintText[level] = text; if (fresh) { s.hints = level; log(s, 'hint', { level }); if (s.state === 'not_started') s.state = 'attempting'; } }),
    syncHints: (ref, levels) => up(ref, (s) => { let n = 0; while (levels.includes(n + 1)) n++; s.hints = Math.max(n, 0); }, { touch: false }),
    revealed: (ref) => { const s = p.get(ref); return HINT_LEVELS.slice(0, s.hints).map((h) => ({ level: h.level, name: h.name, text: s.hintText?.[h.level] || '' })); },
    addTurn: (ref, t) => up(ref, (s) => { s.turns.push({ at: Date.now(), ...t }); if (s.turns.length > 60) s.turns.shift(); s.tutorInput = ''; log(s, 'ask', { mode: t.mode }); }),
    clearTurns: (ref) => up(ref, (s) => { s.turns = []; s.feedback = null; }),
    addNotesOnDraft: (ref, text) => up(ref, (s) => { s.feedback = { at: Date.now(), text }; log(s, 'feedback'); }),
    setElapsed: (ref, n) => p.write(ref, (s) => { s.elapsed = n; }, { touch: false }),
    startOver: (ref) => p.write(ref, (s) => { const { slug, meta, starter, langs, bare, lang, hintText, hints, elapsed } = s; Object.assign(s, { slug, meta, starter, langs, bare, lang, hintText, hints, elapsed, drafts: { [lang]: starter?.[lang] || '' }, caret: null, notes: '', reflection: '', approach: {}, sync: null, turns: [], tutorInput: '', feedback: null, snapshots: [], events: [], state: 'not_started', outcome: null, startedAt: Date.now(), touched: false }); }),
    started: () => Object.values(p.store.get('sessions')).filter((s) => s.startedAt && s.meta).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0)),
    resumable: () => w.started().filter((s) => s.outcome !== 'solved' && touched(s)),
    byId: (id) => Object.values(p.store.get('sessions')).find((s) => s.meta?.id === id) || null
  };
  cache.set(id, w); return w;
}

export const safeLink = (u) => { try { const x = new URL(u); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : ''; } catch { return ''; } };
// Problem text arrives as HTML from a third party. It is rebuilt from a short list of plain tags; nothing else survives.
const OK = new Set(['P', 'UL', 'OL', 'LI', 'PRE', 'CODE', 'STRONG', 'EM', 'B', 'I', 'SUB', 'SUP', 'BR', 'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD', 'BLOCKQUOTE', 'SPAN', 'DIV']), DROP = new Set(['SCRIPT', 'STYLE', 'IFRAME', 'OBJECT', 'EMBED', 'TEMPLATE', 'NOSCRIPT', 'SVG', 'MATH', 'FORM', 'LINK', 'META']);
export function cleanHTML(html) {
  const doc = new DOMParser().parseFromString(String(html || ''), 'text/html');
  const walk = (n) => [...n.childNodes].map((c) => {
    if (c.nodeType === 3) return esc(c.data); if (c.nodeType !== 1 || DROP.has(c.tagName.toUpperCase())) return '';
    const t = c.tagName; if (t === 'IMG') { const u = safeLink(c.getAttribute('src')); return u.startsWith('https:') ? `<p><a class="tlink" href="${esc(u)}" target="_blank" rel="noopener noreferrer">Open the figure${c.getAttribute('alt') ? `: ${esc(c.getAttribute('alt'))}` : ''}</a></p>` : ''; }
    if (t === 'A') { const u = safeLink(c.getAttribute('href')); return u ? `<a class="tlink" href="${esc(u)}" target="_blank" rel="noopener noreferrer">${walk(c)}</a>` : walk(c); }
    if (/^H[1-6]$/.test(t)) return `<h3>${walk(c)}</h3>`; if (!OK.has(t)) return walk(c); if (t === 'BR') return '<br>';
    const k = t.toLowerCase(), inner = walk(c); return k === 'p' && !c.textContent.replace(/\u00a0/g, ' ').trim() && !c.querySelector('img') ? '' : k === 'pre' ? `<pre tabindex="0" aria-label="Example">${inner}</pre>` : `<${k}>${inner}</${k}>`;
  }).join('');
  return walk(doc.body);
}
export const plain = (html, n = 150) => { const d = new DOMParser().parseFromString(String(html || ''), 'text/html'); d.querySelectorAll('script,style').forEach((x) => x.remove()); const t = (d.querySelector('p')?.textContent || d.body.textContent || '').replace(/\s+/g, ' ').trim(); return t.length > n ? `${t.slice(0, n).replace(/\s\S*$/, '')}…` : t; };
// Replies from the tutor use light Markdown: paragraphs, lists, bold, `code` and fenced code.
export function prose(text) {
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
  return String(text || '').split(/```/).map((part, i) => {
    if (i % 2) return `<pre tabindex="0" aria-label="Code">${esc(part.replace(/^[\w+#-]*\n/, '').trimEnd())}</pre>`;
    return part.split(/\n{2,}/).map((b) => { const l = b.split('\n').filter((x) => x.trim()); if (!l.length) return ''; if (l.every((x) => /^\s*([-*•]|\d+[.)])\s+/.test(x))) { const o = /^\s*\d/.test(l[0]) ? 'ol' : 'ul'; return `<${o} class="md">${l.map((x) => `<li>${inline(x.replace(/^\s*([-*•]|\d+[.)])\s+/, ''))}</li>`).join('')}</${o}>`; } return /^#{1,6}\s/.test(l[0]) && l.length === 1 ? `<p><b>${inline(l[0].replace(/^#+\s*/, ''))}</b></p>` : `<p>${l.map((x) => inline(x.replace(/^#+\s*/, ''))).join('<br>')}</p>`; }).join('');
  }).join('');
}
