// Code-native SVG art for Ascend. Generated at build time so every page has a composed first frame.
import { terracedMountain, contourField, rng, smoothClosed } from './contour.mjs';
import { HINT_LEVELS } from '../src/lib/fixtures.js';

const r1 = (n) => Math.round(n * 10) / 10;

export const HERO_MTN = { cx: 440, baseY: 610, R0: 400, H: 420, tilt: 0.42, profile: 1.2, noise: 1.9, shift: [150, -10], layers: 18, points: 64, seed: 11, thick: 0.72 };

function star4(x, y, s) {
  return `M${x} ${y - s}Q${x} ${y} ${x + s} ${y}Q${x} ${y} ${x} ${y + s}Q${x} ${y} ${x - s} ${y}Q${x} ${y} ${x} ${y - s}Z`;
}

/** The hero terrain: six bands (hint levels) × three contour slabs. */
export function heroMountain({ id = 'hero-mtn', labels = true, cls = '' } = {}) {
  const m = terracedMountain(HERO_MTN);
  const W = labels ? 1180 : 1000;
  let layers = '';
  for (const L of m.layers) {
    layers += `<g class="layer" data-band="${L.band + 1}" style="--lift:${L.lift}px;--i:${L.i}"><path class="slab-side" d="${L.side}"/><path class="slab-top" d="${L.top}"/></g>`;
  }
  const ropes = m.bandRoutes.map((d, b) => `<path class="rope" data-band="${b + 1}" d="${d}"/>`).join('');
  let lab = '';
  if (labels) {
    m.anchors.forEach(([x, y], b) => {
      const ly = 520 - b * 68;
      const lv = HINT_LEVELS[b];
      lab += `<g class="band-label" data-band="${b + 1}"><path class="leader" d="M${x + 8} ${y}C${x + 60} ${y} ${880} ${ly} ${905} ${ly}"/><circle class="leader-dot" cx="${x + 6}" cy="${y}" r="3.5"/><text x="915" y="${ly - 6}" class="lbl-n">L${lv.level}</text><text x="915" y="${ly + 14}" class="lbl-t">${lv.name}</text></g>`;
    });
  }
  const [bx, by] = m.base;
  const [sx, sy] = m.summit;
  return `<svg class="mtn ${cls}" id="${id}" viewBox="0 0 ${W} 800" preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false">
<defs>
<radialGradient id="${id}-ground" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="var(--ground-shadow)" stop-opacity=".55"/><stop offset="1" stop-color="var(--ground-shadow)" stop-opacity="0"/></radialGradient>
<linearGradient id="${id}-light" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="${id}-glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="8"/></filter>
</defs>
<ellipse class="ground" cx="${HERO_MTN.cx + 40}" cy="${HERO_MTN.baseY + 30}" rx="${HERO_MTN.R0 * 1.25}" ry="${HERO_MTN.R0 * 0.42}" fill="url(#${id}-ground)"/>
<g class="terrain">${layers}</g>
<path class="trail" d="${m.route}"/>
<g class="ropes">${ropes}</g>
<g class="ropes-glow" filter="url(#${id}-glow)">${m.bandRoutes.map((d, b) => `<path class="rope-glow" data-band="${b + 1}" d="${d}"/>`).join('')}</g>
<g class="summit-flag" transform="translate(${sx} ${sy - 6})"><path class="flag-pole" d="M0 0V-38"/><path class="flag" d="M0 -38L24 -31L0 -24Z"/></g>
<g class="climber" transform="translate(${bx} ${by})"><g class="climber-in"><circle class="climber-halo" r="16"/><circle class="climber-dot" r="7"/><path class="climber-stem" d="M0 -8V-42"/><rect class="climber-tag" x="-58" y="-70" width="116" height="26" rx="13"/><text class="climber-txt" x="0" y="-52.5" text-anchor="middle">your attempt</text></g></g>
<g class="labels">${lab}</g>
</svg>`;
}

/** Sky scene: clouds, gold survey lines, glints, stars. Colours come from CSS so each theme is drawn separately. */
export function sky({ seed = 4, id = 'sky', clouds = 7, w = 1440, h = 900, horizon = 0.62 } = {}) {
  const rand = rng(seed);
  const vx = w * 0.64, vy = h * horizon;
  let lines = '';
  for (let i = -6; i <= 6; i++) {
    const x2 = vx + i * 260;
    lines += `<path d="M${vx} ${vy}L${x2} ${h + 40}"/>`;
  }
  for (let k = 1; k <= 4; k++) {
    const y = vy + Math.pow(k / 4, 1.8) * (h - vy + 40);
    lines += `<path d="M0 ${r1(y)}H${w}"/>`;
  }
  const circles = `<circle cx="${w * 0.66}" cy="${h * 0.3}" r="${h * 0.22}"/><circle cx="${w * 0.66}" cy="${h * 0.3}" r="${h * 0.3}"/>`;
  let cl = '';
  for (let c = 0; c < clouds; c++) {
    const cx = rand() * w, s = 0.42 + rand() * 0.72; const cy = h * (cx < w * 0.42 ? 0.08 + rand() * 0.2 : 0.1 + rand() * 0.42);
    const blur = rand() < 0.4;
    let shadow = '', body = '';
    const n = 5 + Math.floor(rand() * 5);
    for (let k = 0; k < n; k++) {
      const ex = cx + (k - n / 2) * 34 * s + rand() * 20, ey = cy - Math.sin((k / (n - 1)) * Math.PI) * 26 * s + rand() * 8;
      const rx = (36 + rand() * 40) * s, ry = (18 + rand() * 16) * s;
      shadow += `<ellipse cx="${r1(ex)}" cy="${r1(ey + 6 * s)}" rx="${r1(rx)}" ry="${r1(ry)}"/>`;
      body += `<ellipse cx="${r1(ex)}" cy="${r1(ey)}" rx="${r1(rx * 0.96)}" ry="${r1(ry * 0.9)}"/>`;
    }
    cl += `<g class="cloud${blur ? ' cloud-soft' : ''}" style="--d:${r1(18 + rand() * 30)}px"><g class="cloud-shadow">${shadow}</g><g class="cloud-body">${body}</g></g>`;
  }
  let glints = '';
  for (let g = 0; g < 9; g++) glints += `<path class="glint" style="--g:${g}" d="${star4(r1(rand() * w), r1(rand() * h * 0.55), r1(4 + rand() * 6))}"/>`;
  let stars = '';
  for (let s = 0; s < 70; s++) stars += `<circle cx="${r1(rand() * w)}" cy="${r1(rand() * h * 0.62)}" r="${r1(0.6 + rand() * 1.3)}"/>`;
  return `<svg class="sky" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
<defs><filter id="${id}-soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6"/></filter></defs>
<g class="stars">${stars}</g>
<g class="survey">${lines}${circles}</g>
<g class="clouds">${cl.replace(/class="cloud cloud-soft"/g, `class="cloud cloud-soft" filter="url(#${id}-soft)"`)}</g>
<g class="glints">${glints}</g>
</svg>`;
}

/** Grain: low-opacity monochrome turbulence (Trajectory/co2.is borrowed texture). */
export function grain(id = 'grain') {
  return `<svg class="grain" aria-hidden="true" focusable="false"><filter id="${id}"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .9 0"/></filter><rect width="100%" height="100%" filter="url(#${id})"/></svg>`;
}

/** Small route-map mountain for chapter openings, with a "you are here" pin on the trail. */
export function routeMap({ chapter = 1, id = 'route-map', seed = 11 } = {}) {
  const m = terracedMountain({ ...HERO_MTN, layers: 12, points: 44, seed });
  let layers = '';
  for (const L of m.layers) layers += `<g class="layer" data-band="${L.band + 1}"><path class="slab-side" d="${L.side}"/><path class="slab-top" d="${L.top}"/></g>`;
  // Pin positions: six chapters spread along trail bands.
  const pinBand = Math.max(0, Math.min(5, chapter - 1));
  const anchor = m.anchors[pinBand];
  return `<svg class="mtn route-map" id="${id}" viewBox="0 0 1000 800" aria-hidden="true" focusable="false">
<g class="terrain">${layers}</g><path class="trail" d="${m.route}"/>
<path class="rope route-walked" d="${m.bandRoutes.slice(0, pinBand + 1).join('')}"/>
<g class="here" transform="translate(${anchor[0] - 30} ${anchor[1] - 8})"><circle class="here-halo" r="22"/><circle class="here-dot" r="9"/></g>
</svg>`;
}

const iso = (ox, oy, s = 1) => (x, y, z) => [r1(ox + (x - y) * 0.866 * s), r1(oy + (x + y) * 0.5 * s - z * s)];
const poly = (pts, cls) => `<path class="${cls}" d="M${pts.map((p) => p.join(' ')).join('L')}Z"/>`;
function box(P, x, y, z, w, d, h, pre = 'w') {
  const top = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)];
  const left = [P(x, y + d, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x, y + d, z)];
  const right = [P(x + w, y, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x + w, y, z)];
  return poly(left, `${pre}-left`) + poly(right, `${pre}-right`) + poly(top, `${pre}-top`);
}

/** Mechanism wells (Trajectory "isometric mechanism studies", re-cast as terrain objects). */
export function well(kind, seed = 3) {
  const field = contourField({ cx: 200, cy: 285, R: 230, rings: 10, seed, squash: 0.42 }).map((d) => `<path d="${d}"/>`).join('');
  const P = iso(200, 212, 1);
  let obj = '';
  if (kind === 'lists') {
    // A trail signpost: one post, three boards pointing to company lists.
    obj += `<ellipse class="w-shadow" cx="205" cy="222" rx="70" ry="16"/>`;
    obj += box(P, -6, -6, 0, 12, 12, 150);
    const boards = [['Amazon · 14', -1, 128], ['Google · 12', 1, 96], ['Meta · 11', -1, 64]];
    boards.forEach(([t, dir, z], k) => {
      const y0 = 212 - z;
      const x0 = dir > 0 ? 212 : 88;
      const pts = dir > 0 ? `M${x0} ${y0 - 14}H${x0 + 96}L${x0 + 112} ${y0}L${x0 + 96} ${y0 + 14}H${x0}Z` : `M${x0 + 100} ${y0 - 14}H${x0 + 4}L${x0 - 12} ${y0}L${x0 + 4} ${y0 + 14}H${x0 + 100}Z`;
      obj += `<path class="w-board${k === 0 ? ' w-board-on' : ''}" d="${pts}"/><text class="w-mono" x="${dir > 0 ? x0 + 10 : x0 + 2}" y="${y0 + 4}">${t}</text>`;
    });
  } else if (kind === 'workspace') {
    // A focus desk: problem on the top face, code on the front, notes card leaning.
    obj += `<ellipse class="w-shadow" cx="200" cy="300" rx="130" ry="26"/>`;
    obj += box(P, -70, -50, 0, 140, 100, 46);
    const t = [P(-60, -40, 47), P(10, -40, 47)];
    for (let k = 0; k < 5; k++) {
      const a = P(-58, -38 + k * 15, 46.5), b = P(-58 + (k % 2 ? 70 : 104), -38 + k * 15, 46.5);
      obj += `<path class="w-ink" d="M${a.join(' ')}L${b.join(' ')}"/>`;
    }
    // screen slab standing at the back
    obj += box(P, -70, -58, 46, 140, 8, 92, 'w2');
    for (let k = 0; k < 6; k++) {
      const a = P(-60 + (k % 3) * 10, -58, 120 - k * 12), b = P(-60 + (k % 3) * 10 + 40 + (k * 13) % 50, -58, 120 - k * 12);
      obj += `<path class="w-code" d="M${a.join(' ')}L${b.join(' ')}"/>`;
    }
    const caret = P(-20, -58, 60);
    obj += `<path class="w-caret" d="M${caret[0]} ${caret[1]}v-10"/>`;
  } else {
    // A cairn of six slabs with a fixed rope and one glowing core at the lit level.
    obj += `<ellipse class="w-shadow" cx="200" cy="292" rx="120" ry="24"/>`;
    for (let k = 0; k < 6; k++) {
      const s = 1 - k * 0.13, w = 150 * s, z = k * 22;
      obj += `<g class="${k < 2 ? 'w-lit' : ''}">${box(P, -w / 2, -w / 2, z, w, w, 18, k < 2 ? 'w3' : 'w')}</g>`;
    }
    const ropePts = [];
    for (let k = 0; k < 6; k++) { const w = 150 * (1 - k * 0.13); ropePts.push(P((k % 2 ? -0.28 : 0.3) * w, w / 2, k * 22 + 9)); }
    obj += `<path class="w-rope" d="M${ropePts.slice(0, 3).map((p) => p.join(' ')).join('L')}"/>`;
    obj += `<path class="w-rope-dash" d="M${ropePts.slice(2).map((p) => p.join(' ')).join('L')}"/>`;
    ropePts.slice(0, 3).forEach((p) => { obj += `<circle class="w-knot" cx="${p[0]}" cy="${p[1]}" r="3.2"/>`; });
    const core = P(0, 0, 136);
    obj += `<circle class="w-core-glow" cx="${core[0]}" cy="${core[1]}" r="18"/><circle class="w-core" cx="${core[0]}" cy="${core[1]}" r="6"/>`;
  }
  return `<svg class="well-art" viewBox="0 0 400 320" aria-hidden="true" focusable="false"><g class="w-field">${field}</g>${obj}</svg>`;
}

/** Abstract terrain strip used behind the closing signature and the night proof panel. */
export function terrainField({ seed = 9, w = 1440, h = 420, rows = 22, cls = 'terrain-field' } = {}) {
  const rand = rng(seed);
  const ph = Array.from({ length: 6 }, () => rand() * Math.PI * 2);
  let d = '';
  for (let r = 0; r < rows; r++) {
    const base = h * (0.18 + (r / rows) * 0.9);
    const pts = [];
    for (let x = -20; x <= w + 20; x += 24) {
      const u = x / w;
      const y = base - (Math.sin(u * 5 + ph[0] + r * 0.18) * 22 + Math.sin(u * 11 + ph[1] - r * 0.1) * 9 + Math.exp(-Math.pow((u - 0.62) / 0.12, 2)) * (90 - r * 3));
      pts.push(`${r1(x)} ${r1(y)}`);
    }
    d += `<path d="M${pts.join('L')}"/>`;
  }
  return `<svg class="${cls}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">${d}</svg>`;
}

export function markSVG() {
  // Original GrindMate.AI mark for this concept: a terraced peak inside a rounded tile.
  return `<svg class="mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><rect class="mark-bg" width="32" height="32" rx="9"/><path class="mark-l1" d="M5 24c4-1.6 18-1.6 22 0l-2 2.6H7z"/><path class="mark-l2" d="M8.5 20c3-1.2 12-1.2 15 0l-1.6 2.6H10z"/><path class="mark-l3" d="M12 15.6c2-.8 6-.8 8 0l-1.4 2.6h-5.2z"/><path class="mark-l4" d="M14.6 11.6c.8-.4 2-.4 2.8 0L16 6z"/></svg>`;
}

/** Pastel topographic plan: two summits, filled rings, a dotted route and a pin. */
export function topoMap({ w = 700, h = 520, seed = 5, id = 'topo' } = {}) {
  const a = contourField({ cx: w * 0.42, cy: h * 0.5, R: w * 0.46, rings: 14, seed, squash: 0.62 });
  const b = contourField({ cx: w * 0.78, cy: h * 0.3, R: w * 0.2, rings: 7, seed: seed + 9, squash: 0.7 });
  const ring = (d, i, n, set) => `<path class="tm-r tm-${set}" style="--k:${(i / n).toFixed(2)}" d="${d}"/>`;
  const rand = rng(seed + 3);
  const route = [[w * 0.12, h * 0.92], [w * 0.24, h * 0.76], [w * 0.3, h * 0.62], [w * 0.4, h * 0.56], [w * 0.46, h * 0.45], [w * 0.52, h * 0.4]];
  const rd = 'M' + route.map(([x, y]) => `${r1(x + rand() * 6)} ${r1(y)}`).join('L');
  return `<svg class="topo" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
<g>${a.map((d, i) => ring(d, i, a.length, 'a')).join('')}${b.map((d, i) => ring(d, i, b.length, 'b')).join('')}</g>
<path class="tm-route" d="${rd}"/>
<g class="tm-pin" transform="translate(${r1(route[5][0] + 3)} ${r1(route[5][1])})"><circle r="16" class="tm-halo"/><circle r="7" class="tm-dot"/></g>
<g class="tm-note" transform="translate(${r1(route[5][0] + 26)} ${r1(route[5][1] - 30)})"><rect x="0" y="-16" width="168" height="28" rx="14"/><text x="14" y="3">no verdict up here</text></g>
</svg>`;
}

/** Night terrain: luminous contour lines only (dark proof panel). */
export function nightMountain({ id = 'night-mtn' } = {}) {
  const m = terracedMountain({ ...HERO_MTN, layers: 24, points: 56, seed: 17, cx: 470, baseY: 700, R0: 430, H: 520 });
  const lines = m.layers.map((L) => `<path class="nm-l" style="--k:${(L.i / 24).toFixed(2)}" d="${L.top}"/>`).join('');
  return `<svg class="night-mtn" viewBox="0 0 1000 800" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false"><defs><filter id="${id}-g" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="3"/></filter></defs><g filter="url(#${id}-g)" opacity=".55">${lines}</g><g class="nm-solid">${lines}</g><path class="nm-route" d="${m.route}"/></svg>`;
}
