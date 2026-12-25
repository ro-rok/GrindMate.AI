// Screens that wait for the server: a heading and placeholder at once, then the content, or a plain reason why not.
import { $, $$, esc, announce } from '../../lib/ui.js';
export const B = '';
export const nav = { prev: '', now: '', first: true };
const mem = new Map();
/** Remember a server answer for a moment so going back is instant and the 100-a-minute limit is never near. */
export async function keep(key, ms, fn) { const h = mem.get(key); if (h && Date.now() - h.at < ms) return h.v; const v = await fn(); mem.set(key, { v, at: Date.now() }); return v; }
export const forget = (...starts) => { for (const k of [...mem.keys()]) if (!starts.length || starts.some((s) => k.startsWith(s))) mem.delete(k); };
export const loginLink = (path) => `${B}/login/?next=${encodeURIComponent(path || '/dashboard')}`;
export const until = (e) => (e.retryAt ? ` You can ask again ${new Date(e.retryAt).toLocaleString('en', { weekday: 'short', hour: 'numeric', minute: '2-digit' })}.` : '');
export const problem = (e, path, h = 'h2') => e.status === 401 ? `<div class="stx"><${h}>Log in to see this</${h}><p>This page comes from your account.</p><div class="acts"><a class="btn btn-1" href="${esc(loginLink(path))}">Log in</a><a class="btn" href="${B}/signup/">Sign up</a><a class="btn" href="#/companies">Browse questions</a></div></div>`
  : e.status === 404 ? `<div class="stx"><${h}>Not on this server</${h}><p>It may have been removed, or the link is old. Anything you wrote is still in this browser.</p><div class="acts"><a class="btn btn-1" href="#/companies">Browse questions</a><a class="btn" href="#/dashboard">Your route</a></div></div>`
  : `<div class="stx" role="alert"><${h}>This page didn’t load</${h}><p>${esc(e.message)} Drafts and notes are in this browser and are safe.</p><div class="acts"><button class="btn btn-1" type="button" data-again>Try again</button><a class="btn" href="#/companies">Browse questions</a></div></div>`;
export const page = ({ title, h1 = title, nav: tab, load, view, bare }) => (ctx) => {
  const t = typeof h1 === 'function' ? h1(ctx) : h1;
  return { title: t, nav: tab, html: `<div class="frame pgx"><h1>${esc(t)}</h1><div class="sk" aria-busy="true"><span class="k-sr">Loading</span><i></i><i></i><i></i></div></div>`, mount(root) {
    let alive = true, clean; const from = nav.prev, first = nav.first;
    const run = async (again) => {
      let out; try { const d = await load(ctx); if (!alive) return; out = view(ctx, d, { again: () => run(true) }); }
      catch (e) { if (!alive) return; if (!e.status && e.status !== 0) console.error(e); const x = e.status == null ? { status: 500, message: 'Something in this page went wrong.' } : e; const own = x.status === 401 || x.status === 404; out = { html: `<div class="frame pgx">${own ? problem(x, ctx.path, 'h1') : `<div class="ph"><h1>${esc(t)}</h1></div>${problem(x, ctx.path)}`}</div>`, mount: (r) => { $('[data-again]', r)?.addEventListener('click', () => { r.innerHTML = `<div class="frame pgx"><h1>${esc(t)}</h1><div class="sk" aria-busy="true"><i></i><i></i><i></i></div></div>`; run(true); }); } }; }
      if (typeof clean === 'function') clean(); const a = document.activeElement, mine = a === document.body || root.contains(a), y = scrollY;
      root.innerHTML = out.html; clean = out.mount?.(root); if (out.title) document.title = `${out.title} · GrindMate.AI`;
      if (mine && (!first || again)) { const id = /^\/(focus|review)\/([^?]+)/.exec(from)?.[2], back = !again && id && !ctx.path.startsWith('/review/') && $$('a[href^="#/focus/"]', root).find((x) => x.getAttribute('href').includes(id)); const h = back || $('h1', root); if (h && !bare) { if (h.tagName === 'H1') h.tabIndex = -1; h.focus({ preventScroll: true }); if (back) back.scrollIntoView({ block: 'center' }); } }
      if (again) scrollTo(0, y); else announce(document.title);
    };
    run(); return () => { alive = false; if (typeof clean === 'function') clean(); };
  } };
};
export const confirmBox = (id, h, p, yes, inner = '') => `<dialog class="dl" id="${id}" aria-labelledby="${id}-h"><h2 id="${id}-h">${h}</h2><p>${p}</p>${inner}<div class="acts"><button class="btn btn-bad" type="button" value="yes" data-dialog-close>${yes}</button><button class="btn" type="button" data-dialog-close>Cancel</button></div></dialog>`;
export const num = (n) => Number(n || 0).toLocaleString('en');
export const pl = (n, w) => `${num(n)} ${w}${n === 1 ? '' : 's'}`;
export const NO_LIMIT = 900000;
export const dataDay = (iso) => new Date(`${String(iso).slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
/** Where the company lists came from and how old they are. Nothing to say until an import is live. */
export function dataLine(status) {
  const a = status?.active; if (!a) return '';
  const name = a.source_url?.startsWith('https://') ? `<a class="tlink" href="${esc(a.source_url)}" target="_blank" rel="noopener noreferrer">${esc(a.source_name)}</a>` : esc(a.source_name);
  const age = status.freshness === 'aging' || status.freshness === 'old' ? ` That is ${num(status.age_days)} days ago.` : '';
  return `<p class="small muted data-line">Company lists from ${name}${a.snapshot_date ? `, dated ${dataDay(a.snapshot_date)}` : ', date unknown'}.${age} They are community reports, not live interview data.</p>`;
}
