// The A3 elevation profile: a side-on section through six strata (one per hint level),
// with one trail across the surface and five stations. Pure geometry, used by Node and the browser.
export const MOMENTS = [
  { key: 'begin', label: 'Begin' }, { key: 'attempt', label: 'Attempt' }, { key: 'ask', label: 'Ask' },
  { key: 'revise', label: 'Revise' }, { key: 'review', label: 'Review' }
];
export const STOPS = [0.075, 0.29, 0.5, 0.715, 0.925];
export const STOPS_EVEN = [0.1, 0.3, 0.5, 0.7, 0.9];
const HEIGHTS = [0.1, 0.4, 0.5, 0.74, 0.965];

const r1 = (n) => Math.round(n * 10) / 10;
const ease = (t) => t * t * (3 - 2 * t);
function controls(stops) {
  const [a, b, c, d, e] = stops; const mid = (x, y, t) => x + (y - x) * t;
  return [[0, 0.055], [a, HEIGHTS[0]], [mid(a, b, 0.35), 0.13], [b, HEIGHTS[1]], [mid(b, c, 0.4), 0.3], [c, HEIGHTS[2]], [mid(c, d, 0.42), 0.6], [d, HEIGHTS[3]], [mid(d, e, 0.26), 0.705], [mid(d, e, 0.6), 0.955], [e, HEIGHTS[4]], [1, 0.93]];
}
function interp(pts, u) {
  for (let i = 1; i < pts.length; i++) if (u <= pts[i][0]) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i]; return y0 + (y1 - y0) * ease((u - x0) / (x1 - x0 || 1)); }
  return pts[pts.length - 1][1];
}
// Soft terraces: the surface steps up one slab at a time, like Ascend's contour slabs seen from the side.
const terrace = (e, n) => { const v = e * n, i = Math.floor(v), f = v - i; const s = ease(Math.min(1, Math.max(0, (f - 0.22) / 0.56))); return (i + f * 0.12 + s * 0.88) / n; };
export function elevation(u, { stops = STOPS, slabs = 18 } = {}) { return terrace(interp(controls(stops), u), slabs); }

export function geometry(o = {}) {
  const { w = 1440, h = 420, slabs = 18, stops = STOPS, top = 34, bottom = 0, vertical = false } = o;
  const span = (vertical ? w : h) - top - bottom;
  const at = (u, e = elevation(u, { stops, slabs })) => vertical ? [bottom + e * span, u * h] : [u * w, h - bottom - e * span];
  return { w, h, slabs, stops, vertical, at, pct(u) { const [x, y] = at(u); return [r1((x / w) * 100), r1((y / h) * 100)]; }, step: span / slabs };
}
export const stationU = (g, p) => { const i = Math.max(0, Math.min(3, Math.floor(p))); return g.stops[i] + (g.stops[i + 1] - g.stops[i]) * (p - i); };

export function profileSVG(o = {}) {
  const { id = 'pf', points = 420, back = true, cls = '' } = o; const g = geometry(o); const { w, h, slabs, at, vertical } = g;
  const surf = Array.from({ length: points + 1 }, (_, i) => at(i / points).map(r1));
  const line = 'M' + surf.map((p) => p.join(' ')).join('L');
  const close = vertical ? `L0 ${h}L0 0Z` : `L${w} ${h}L0 ${h}Z`;
  const wave = (k, u) => k / slabs + 0.0055 * Math.sin(u * 9 + k * 1.7) + 0.004 * Math.sin(u * 21 + k * 0.9);
  const bound = (k) => { const n = 40; return Array.from({ length: n + 1 }, (_, i) => at(i / n, k === 0 ? -0.02 : k >= slabs ? 1.12 : wave(k, i / n)).map(r1)); };
  let bands = '', lines = '', help = '';
  for (let b = 0; b < 6; b++) {
    const lo = bound(b * slabs / 6), hi = bound((b + 1) * slabs / 6);
    bands += `<path class="pf-band" data-band="${b + 1}" d="M${lo.map((p) => p.join(' ')).join('L')}L${hi.slice().reverse().map((p) => p.join(' ')).join('L')}Z"/>`;
    help += `<path class="pf-help" data-band="${b + 1}" d="M${bound((b + 0.5) * slabs / 6).map((p) => p.join(' ')).join('L')}"/>`;
  }
  for (let k = 1; k < slabs; k++) { const d = 'M' + bound(k).map((p) => p.join(' ')).join('L'); lines += `<path class="pf-side" data-band="${Math.floor((k - 1) / (slabs / 6)) + 1}" d="${d}"/><path class="pf-line${k % (slabs / 6) ? '' : ' is-major'}" d="${d}"/>`; }
  let ridge = '';
  if (back && !vertical) for (const [amp, off, c] of [[0.8, 0.13, 'far'], [0.9, 0.07, 'near']]) ridge += `<path class="pf-ridge pf-${c}" d="M${Array.from({ length: 91 }, (_, i) => { const u = i / 90; const e = interp(controls(g.stops), Math.min(1, Math.max(0, u + off))) * amp + 0.1 + 0.035 * Math.sin(u * 17 + off * 60) + 0.02 * Math.sin(u * 31); return at(u, e).map(r1).join(' '); }).join('L')}L${w} ${h}L0 ${h}Z"/>`;
  return `<svg class="pf ${cls}" id="${id}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true" focusable="false"><defs><clipPath id="${id}-c"><path d="${line}${close}"/></clipPath><clipPath id="${id}-t"><rect class="pf-reach" x="0" y="-60" width="${vertical ? w + 60 : 0}" height="${vertical ? 0 : h + 120}"/></clipPath></defs>${ridge}<g clip-path="url(#${id}-c)">${bands}${lines}${help}</g><path class="pf-cap" d="${line}"/><path class="pf-todo" d="${line}"/><g clip-path="url(#${id}-t)"><path class="pf-done" d="${line}"/></g></svg>`;
}

/* Wrapper with HTML stations and marker, so text and dots never stretch with the drawing. */
export function profileHTML(o = {}) {
  const { labels = false, bandLabels = false, stations = true } = o; const g = geometry(o);
  const st = stations ? MOMENTS.map((m, i) => { const [x, y] = g.pct(g.stops[i]); return `<span class="pf-st" data-i="${i}" style="left:${x}%;top:${y}%">${labels ? `<span class="pf-lab">${m.label}</span>` : ''}</span>`; }).join('') : '';
  const bl = bandLabels ? bandLabels.map((t, i) => { const y = (g.at(0.9, (i + 0.5) / 6)[1] / g.h) * 100; return `<span class="pf-bl" data-band="${i + 1}" style="top:${r1(y)}%"><b>${i + 1}</b> ${t}</span>`; }).join('') : '';
  const [mx, my] = g.pct(g.stops[0]);
  return `<div class="pf-wrap ${o.wrapCls || ''}" data-profile='${JSON.stringify({ w: g.w, h: g.h, slabs: g.slabs, stops: g.stops, top: o.top ?? 34, bottom: o.bottom ?? 0, vertical: g.vertical })}' aria-hidden="true">${profileSVG(o)}${bl}${st}<span class="pf-me" style="left:${mx}%;top:${my}%"></span></div>`;
}

/* Browser control. p is 0..4 along the five stations. */
export function mountProfile(wrap, { reduced = false } = {}) {
  const g = geometry(JSON.parse(wrap.dataset.profile)); const me = wrap.querySelector('.pf-me'), rect = wrap.querySelector('.pf-reach');
  let pos = 0, reach = 0, raf = 0;
  const paint = () => {
    const u = stationU(g, pos), [x, y] = g.pct(u); if (me) { me.style.left = `${x}%`; me.style.top = `${y}%`; }
    const ru = stationU(g, reach); if (g.vertical) rect.setAttribute('height', r1(ru * g.h + 60)); else rect.setAttribute('width', r1(ru * g.w));
    wrap.querySelectorAll('.pf-st').forEach((s) => { const i = Number(s.dataset.i); s.classList.toggle('is-done', i <= reach + 0.02); s.classList.toggle('is-here', Math.abs(i - pos) < 0.02); });
  };
  const api = {
    set({ at = pos, to = at, hints }, { animate = true, ms = 700 } = {}) {
      if (hints != null) wrap.querySelectorAll('.pf-band,.pf-help,.pf-bl,.pf-side').forEach((b) => b.classList.toggle('is-asked', Number(b.dataset.band) <= hints));
      cancelAnimationFrame(raf);
      if (reduced || !animate) { pos = at; reach = to; paint(); return; }
      const p0 = pos, r0 = reach, t0 = performance.now();
      const tick = (t) => { const k = Math.max(0, Math.min(1, (t - t0) / ms)), e = 1 - Math.pow(1 - k, 3); pos = p0 + (at - p0) * e; reach = r0 + (to - r0) * e; paint(); if (k < 1) raf = requestAnimationFrame(tick); };
      raf = requestAnimationFrame(tick);
    }
  };
  paint(); return api;
}
