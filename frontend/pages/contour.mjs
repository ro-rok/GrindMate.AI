// Ascend — code-native contour terrain geometry.
// Pure functions (no DOM) so the page generator (Node) and the browser share one source.
// A mountain is a stack of closed contour rings. Six "bands" of rings = the six real hint levels.

const TAU = Math.PI * 2;

export function rng(seed = 1) {
  let s = seed >>> 0;
  return function next() {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const r1 = (n) => Math.round(n * 10) / 10;

// Closed Catmull-Rom spline → cubic Bézier path.
export function smoothClosed(pts, tension = 0.5) {
  const n = pts.length;
  if (!n) return '';
  let d = `M${r1(pts[0][0])} ${r1(pts[0][1])}`;
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i], p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n];
    const c1x = p1[0] + (p2[0] - p0[0]) * tension / 3;
    const c1y = p1[1] + (p2[1] - p0[1]) * tension / 3;
    const c2x = p2[0] - (p3[0] - p1[0]) * tension / 3;
    const c2y = p2[1] - (p3[1] - p1[1]) * tension / 3;
    d += `C${r1(c1x)} ${r1(c1y)} ${r1(c2x)} ${r1(c2y)} ${r1(p2[0])} ${r1(p2[1])}`;
  }
  return d + 'Z';
}

export function smoothOpen(pts, tension = 0.5) {
  const n = pts.length;
  if (n < 2) return '';
  let d = `M${r1(pts[0][0])} ${r1(pts[0][1])}`;
  for (let i = 0; i < n - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(n - 1, i + 2)];
    const c1x = p1[0] + (p2[0] - p0[0]) * tension / 3;
    const c1y = p1[1] + (p2[1] - p0[1]) * tension / 3;
    const c2x = p2[0] - (p3[0] - p1[0]) * tension / 3;
    const c2y = p2[1] - (p3[1] - p1[1]) * tension / 3;
    d += `C${r1(c1x)} ${r1(c1y)} ${r1(c2x)} ${r1(c2y)} ${r1(p2[0])} ${r1(p2[1])}`;
  }
  return d;
}

function angDist(a, b) {
  let d = ((a - b) % TAU + TAU) % TAU;
  return d > Math.PI ? TAU - d : d;
}

/**
 * Terraced (laser-cut contour model) mountain in oblique projection.
 * Returns layers bottom→top. Each layer: top face path, side wall path, band index 0..5.
 */
export function terracedMountain({
  cx = 500, baseY = 600, R0 = 360, H = 420, layers = 18, tilt = 0.36, seed = 11,
  points = 72, shift = [70, 0], profile = 0.8, ridges, noise = 1, thick = 0.92
} = {}) {
  const rand = rng(seed);
  const harmonics = [2, 3, 4, 5, 6, 7, 9].map((k) => ({
    k, a: noise * (0.16 / Math.pow(k, 0.9)) * (0.55 + rand() * 0.9), p: rand() * TAU, drift: (rand() - 0.5) * 2.6
  }));
  const rid = ridges || [
    { ang: 2.35, w: 0.42, a: 0.26 },
    { ang: 0.35, w: 0.36, a: 0.2 },
    { ang: -1.2, w: 0.5, a: 0.12 },
    { ang: 1.35, w: 0.22, a: 0.1 }
  ];
  const perBand = layers / 6;
  const thickness = (H / layers) * thick;
  const radiusAt = (theta, t) => {
    const prof = Math.pow(1 - t, profile) * (1 - 0.1 * t);
    const R = R0 * (0.07 + 0.93 * prof);
    let n = 1;
    for (const h of harmonics) n += h.a * (0.65 + 0.7 * t) * Math.sin(h.k * theta + h.p + h.drift * t);
    for (const r of rid) n += r.a * (1 - 0.55 * t) * Math.exp(-Math.pow(angDist(theta, r.ang) / r.w, 2));
    return R * Math.max(0.25, n);
  };
  const centreAt = (t) => [cx + shift[0] * t, baseY - H * t + shift[1] * t];
  const pointAt = (theta, t) => {
    const r = radiusAt(theta, t);
    const [ccx, ccy] = centreAt(t);
    return [ccx + r * Math.cos(theta), ccy + r * Math.sin(theta) * tilt];
  };
  const out = [];
  for (let i = 0; i < layers; i++) {
    const t = i / layers;
    const pts = [];
    for (let j = 0; j < points; j++) pts.push(pointAt((j / points) * TAU, t));
    const side = pts.map(([x, y]) => [x, y + thickness]);
    out.push({
      i, t, band: Math.min(5, Math.floor(i / perBand)), sub: i % perBand,
      lift: r1(H * t),
      top: smoothClosed(pts), side: smoothClosed(side)
    });
  }
  // Switchback trail up the front face; one waypoint per layer.
  const route = [];
  for (let i = 0; i < layers; i++) {
    const t = i / layers;
    const swing = (i % 2 ? 1 : -1) * (0.32 - 0.16 * t);
    route.push(pointAt(Math.PI / 2 + 0.28 + swing, t));
  }
  const topT = (layers - 1) / layers;
  const summit = centreAt(topT + 0.5 / layers);
  route.push([summit[0], summit[1] + 4]);
  const bandRoutes = [];
  for (let b = 0; b < 6; b++) {
    const from = b * perBand, to = Math.min(route.length - 1, (b + 1) * perBand);
    bandRoutes.push(smoothOpen(route.slice(from, to + 1), 0.4));
  }
  // Label anchors: right-most point of each band's middle layer.
  const anchors = [];
  for (let b = 0; b < 6; b++) {
    const t = (b * perBand + perBand / 2) / layers;
    let best = null;
    for (let j = 0; j < 48; j++) {
      const th = -0.9 + (j / 48) * 1.6;
      const p = pointAt(th, t);
      if (!best || p[0] > best[0]) best = p;
    }
    anchors.push([r1(best[0]), r1(best[1] + thickness * 0.5)]);
  }
  return {
    layers: out, thickness: r1(thickness), base: route[0].map(r1), summit: summit.map(r1),
    route: smoothOpen(route, 0.4), bandRoutes, anchors, perBand
  };
}

/** One terrace band (cross-section of a contour slab) for the app's hint-band stack, in a 0..w × 0..h box. */
export function bandStrip({ w = 400, h = 60, seed = 3, inset = 0, wobble = 0.08, points = 32, dy = 0 } = {}) {
  const rand = rng(seed);
  const ph = [rand() * TAU, rand() * TAU, rand() * TAU];
  const top = [], bottom = [];
  for (let j = 0; j <= points; j++) {
    const u = j / points;
    const x = inset + u * (w - inset * 2);
    const end = 1 - Math.sin(Math.PI * u);
    const n1 = Math.sin(u * 7 + ph[0]) * 0.6 + Math.sin(u * 15 + ph[1]) * 0.4;
    const n2 = Math.sin(u * 6 + ph[2]) * 0.6 + Math.sin(u * 12 + ph[0]) * 0.4;
    top.push([x, dy + h * (0.06 + 0.3 * Math.pow(end, 7) + wobble * n1)]);
    bottom.push([x, dy + h * (0.9 - 0.22 * Math.pow(end, 7) + wobble * 0.6 * n2)]);
  }
  return smoothOpen(top) + 'L' + smoothOpen(bottom.reverse()).slice(1) + 'Z';
}

/** Flat topographic field (map view) — concentric irregular rings, for wells and backgrounds. */
export function contourField({ cx = 200, cy = 160, R = 180, rings = 12, seed = 5, points = 56, squash = 0.7 } = {}) {
  const rand = rng(seed);
  const hs = [2, 3, 5, 7].map((k) => ({ k, a: 0.12 / k * (0.6 + rand()), p: rand() * TAU, d: (rand() - 0.5) * 3 }));
  const paths = [];
  for (let i = 0; i < rings; i++) {
    const t = i / rings;
    const pts = [];
    for (let j = 0; j < points; j++) {
      const th = (j / points) * TAU;
      let n = 1;
      for (const h of hs) n += h.a * Math.sin(h.k * th + h.p + h.d * t);
      const r = R * (1 - t * 0.92) * n;
      pts.push([cx + r * Math.cos(th) + t * 30, cy + r * Math.sin(th) * squash - t * 14]);
    }
    paths.push(smoothClosed(pts));
  }
  return paths;
}
