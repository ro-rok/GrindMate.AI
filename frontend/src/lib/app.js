// Hash-routed app shell. Screens pass their own view functions; this owns titles, focus
// and Back/refresh behaviour.
import { initTheme, prefersReducedMotion } from './env.js';
import { createPractice } from './session.js';
import { $, $$, bindTheme, announce } from './ui.js';

export function boot(key) {
  initTheme(key); const reduced = prefersReducedMotion();
  const practice = createPractice(key);
  return { practice, reduced };
}

/* routes: [[pattern, viewFn, {nav, title}]] — pattern like '/companies/:slug'.
   viewFn(ctx) → { html, mount(root) → cleanup?, title?, nav?, bodyClass? }.
   ctx: { params, query, practice, go, refresh, reduced } */
export function createApp({ key, mount = '#view', routes, notFound, home = '/companies', brand = 'GrindMate.AI', onRoute, transition }) {
  const { practice, reduced } = boot(key);
  const root = $(mount);
  let cleanup = null, first = true, current = '', focusReturn = null;
  const syncTheme = bindTheme();
  const compiled = routes.map(([p, view, meta = {}]) => ({ view, meta, keys: p.split('/').filter(Boolean) }));
  const parse = () => { const raw = location.hash.replace(/^#/, '') || home; const [path, q] = raw.split('?'); return { path: path.startsWith('/') ? path : `/${path}`, query: new URLSearchParams(q || '') }; };
  const match = (path) => {
    const parts = path.split('/').filter(Boolean).map((x) => { try { return decodeURIComponent(x); } catch { return x; } });
    for (const r of compiled) { if (r.keys.length !== parts.length) continue; const params = {}; if (r.keys.every((k, i) => (k[0] === ':' ? ((params[k.slice(1)] = parts[i]), true) : k === parts[i]))) return { ...r, params }; }
    return null;
  };
  const go = (path) => { if (location.hash === `#${path}`) render(); else location.hash = `#${path}`; };

  function render({ keepScroll = false, keepFocus = false } = {}) {
    const { path, query } = parse(); const m = match(path);
    const ctx = { params: m?.params || {}, query, practice, go, refresh: (o) => render({ keepScroll: true, keepFocus: true, ...o }), reduced, path };
    const out = (m ? m.view(ctx) : notFound(ctx)) || notFound(ctx);
    const swap = () => {
      if (typeof cleanup === 'function') cleanup(); cleanup = null;
      const prev = current; current = path;
      // leaving a task: remember which link opened it so focus can go back there
      if (/^\/(focus|review)\//.test(prev) && prev !== path) focusReturn = prev; else if (prev !== path) focusReturn = null;
      root.innerHTML = out.html; document.body.dataset.route = (out.nav || m?.meta.nav || path.split('/')[1] || ''); document.body.dataset.path = path;
      document.title = `${out.title || m?.meta.title || 'Page not found'} · ${brand}`;
      $$('[data-nav]').forEach((a) => { if (a.dataset.nav === document.body.dataset.route) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      cleanup = out.mount?.(root, ctx) || null; syncTheme(); onRoute?.(ctx, out);
      if (!keepScroll) window.scrollTo(0, 0);
      if (!first && !keepFocus) {
        // finishing is a step forward, not a way back: the review page starts at its heading
        const slug = path.startsWith('/review/') ? null : focusReturn?.split('/')[2];
        const back = slug && $$(`a[href^="#/focus/${CSS.escape(slug)}"]`, root).find((a) => a.offsetParent !== null);
        const auto = $('[data-autofocus]', root);
        const target = back || auto || $('h1', root) || root;
        if (target.tagName === 'H1' || target === root) target.setAttribute('tabindex', '-1');
        target.focus({ preventScroll: !back }); if (back) back.scrollIntoView({ block: 'center' });
        if (!back) announce(document.title);
      }
      first = false;
    };
    if (transition && !first && !reduced && !keepFocus) transition(swap, { from: current, to: path }); else swap();
  }
  window.addEventListener('hashchange', () => render());
  render();
  return { practice, go, render };
}
