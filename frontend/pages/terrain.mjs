// All of A1's mountain drawings: one terrain (HERO_MTN), different framings.
import { HERO_MTN, sky as baseSky } from './art.mjs';
import { terracedMountain } from './contour.mjs';
import { HINT_LEVELS } from '../src/lib/data.js';

/** Ropes are off in the markup. assets/js/mountain.js turns them on for levels opened in this session. */
export function terrain({ id, view, labels = false, start = false, flag = false, ropes = false, fit = 'xMidYMid meet', cls = '' }) {
  const m = terracedMountain(HERO_MTN), [bx, by] = m.base, [sx, sy] = m.summit;
  const layers = m.layers.map((L) => `<g class="layer" data-band="${L.band + 1}" style="--lift:${L.lift}px;--i:${L.i}"><path class="slab-side" d="${L.side}"/><path class="slab-top" d="${L.top}"/></g>`).join('');
  const names = m.anchors.map(([x, y], b) => {
    const ly = 540 - b * 66;
    return `<g class="band-label" data-label="${b + 1}"><path class="leader" d="M${x + 8} ${y}C${x + 70} ${y} 850 ${ly} 896 ${ly}"/><circle class="leader-dot" cx="${x + 6}" cy="${y}" r="4.5"/><text class="lbl-n" x="908" y="${ly + 7}">${b + 1}</text><text class="lbl-t" x="934" y="${ly + 7}">${HINT_LEVELS[b].name}</text></g>`;
  }).join('');
  const parts = [
    `<defs><radialGradient id="${id}-g"><stop offset="0" stop-color="var(--ground-shadow)" stop-opacity=".55"/><stop offset="1" stop-color="var(--ground-shadow)" stop-opacity="0"/></radialGradient></defs>`,
    `<ellipse class="ground" cx="480" cy="640" rx="500" ry="168" fill="url(#${id}-g)"/><g class="terrain">${layers}</g>`,
    ropes || start ? `<path class="trail" d="${m.route}"/>` : '',
    ropes ? `<g class="ropes">${m.bandRoutes.map((d, b) => `<path class="rope" data-rope="${b + 1}" d="${d}"/>`).join('')}</g>` : '',
    flag ? `<g class="summit-flag" transform="translate(${sx} ${sy - 6})"><path class="flag-pole" d="M0 0V-38"/><path class="flag" d="M0 -38L24 -31L0 -24Z"/></g>` : '',
    start ? `<g class="climber" transform="translate(${bx} ${by})"><circle class="climber-halo" r="18"/><circle class="climber-dot" r="8"/><path class="climber-stem" d="M0 -9V-40"/><rect class="climber-tag" x="-72" y="-74" width="144" height="36" rx="18"/><text class="climber-txt" y="-49" text-anchor="middle">Your attempt</text></g>` : '',
    labels ? `<g class="labels">${names}</g>` : ''
  ];
  return `<svg class="mtn ${cls}" id="${id}" viewBox="${view}" preserveAspectRatio="${fit}" aria-hidden="true" focusable="false">${parts.join('')}</svg>`;
}

/** The baseline sky with its clouds moved: `spots` gives each cloud's left edge and vertical centre in the 1440 x 900 frame.
    `clear` drops stars left of that x, so none sits behind the copy. */
export function sky({ spots, clear = 0, ...o }) {
  const svg = baseSky({ ...o, clouds: spots ? spots.length : o.clouds }).replace(/<path class="glint"[^>]* d="M([\d.]+)[^>]*>/g, (g, x) => (Number(x) < clear ? '' : g));
  if (!spots) return svg;
  let i = 0;
  return svg.replace(/<g class="cloud(?: cloud-soft)?" [\s\S]*?<\/g><\/g>/g, (g) => {
    const e = [...g.matchAll(/cx="([-\d.]+)" cy="([-\d.]+)" rx="([\d.]+)"/g)].map((x) => x.slice(1).map(Number));
    const left = Math.min(...e.map(([x, , r]) => x - r)), mid = e.reduce((t, [, y]) => t + y, 0) / e.length, [x, y] = spots[i++];
    return `<g transform="translate(${(x - left).toFixed(1)} ${(y - mid).toFixed(1)})">${g}</g>`;
  });
}
