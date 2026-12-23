// A1's opening on A3's page: the same mountain, headline and panel. The clouds are separate
// elements so they can cross the sky on the compositor instead of repainting the drawing.
import { B } from './layout.mjs';
import { terrain, sky } from './terrain.mjs';
import { HINT_LEVELS } from '../src/lib/data.js';
const PUFF = [
  [[46, 40, 34, 15], [82, 27, 33, 20], [124, 23, 38, 22], [164, 34, 36, 17], [110, 42, 74, 13]],
  [[40, 42, 32, 13], [76, 32, 36, 17], [118, 34, 30, 15], [150, 43, 34, 11]],
  [[52, 38, 40, 18], [96, 24, 36, 21], [138, 30, 34, 18], [172, 40, 30, 13], [112, 44, 80, 12]]
];
/* x: where it stands when still, % of the width. y: % of the height. w: px. t: seconds to cross.
   p*: the same for phones. A negative delay starts every cloud part-way, so the sky is never empty. */
const CLOUDS = [
  { x: 8, y: 13, w: 150, t: 96, o: .8, k: 1, px: 4, py: 17, pw: 84, pt: 40 },
  { x: 33, y: 9, w: 210, t: 74, o: .95, k: 0, px: 58, py: 11, pw: 112, pt: 30 },
  { x: 52, y: 24, w: 120, t: 118, o: .7, k: 1, px: 30, py: 26, pw: 66, pt: 52 },
  { x: 68, y: 12, w: 260, t: 62, o: 1, k: 2, px: 80, py: 21, pw: 132, pt: 26 },
  { x: 86, y: 31, w: 170, t: 86, o: .85, k: 0 },
  { x: 20, y: 33, w: 96, t: 132, o: .6, k: 1 }
];
const cloud = (c, i) => {
  const dl = (x, t) => (-t * (x + 12) / 124).toFixed(1);
  const v = { x: c.x, y: c.y, w: `${c.w}px`, t: `${c.t}s`, dl: `${dl(c.x, c.t)}s`, o: c.o, ...(c.pw ? { px: c.px, py: c.py, pw: `${c.pw}px`, pt: `${c.pt}s`, pdl: `${dl(c.px, c.pt)}s` } : {}) };
  return `<i class="cld${c.pw ? '' : ' cld-lg'}" style="${Object.entries(v).map(([k, x]) => `--${k}:${x}`).join(';')}"><svg viewBox="0 0 220 66" focusable="false"><g class="cld-s">${PUFF[c.k].map(([x, y, a, b]) => `<ellipse cx="${x}" cy="${y + 6}" rx="${a}" ry="${b}"/>`).join('')}</g><g class="cld-b">${PUFF[c.k].map(([x, y, a, b]) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}"/>`).join('')}</g></svg></i>`;
};
const SHORT = 'Return the positions of the two numbers that add up to the target.';
const APP = `${B}/app/#/focus/two-sum`;
export const hero = () => `<section class="hero" aria-labelledby="hero-h" data-hero>${sky({ seed: 4, id: 'hero-sky', clear: 700, clouds: 0 })}<div class="clds" aria-hidden="true">${CLOUDS.map(cloud).join('')}</div>
<div class="hero-in"><div class="hero-mtn">${terrain({ id: 'hero-mtn', view: '-50 160 1210 650', labels: true, start: true, flag: true, ropes: true })}</div>
<div class="hero-copy"><h1 id="hero-h">Take only the help you need.</h1>
<p class="lead">Practise company interview questions. When you get stuck, open one of six hint levels.</p>
<div class="hero-acts"><a class="btn btn-1 btn-lg" data-start href="${APP}">Start with Two Sum</a><a class="btn btn-1 btn-lg" data-resume href="${APP}" hidden>Continue Two Sum</a><button class="btn btn-lg" type="button" data-next>I’m stuck, show level 1</button></div>
<p class="hero-resume" data-resume-when hidden></p>
<div class="hero-panel"><p class="hp-top">Two Sum <span>Easy</span></p><div class="hp-body" data-panel tabindex="0" role="region" aria-label="Two Sum and the hint you opened"><p>${SHORT}</p><pre>nums = [2,7,11,15]
target = 9
→ [0,1]</pre><p class="hp-next">You haven’t opened a hint. Level 1 is ${HINT_LEVELS[0].name}.</p></div></div></div></div>
<button class="scenery" type="button" data-scenery aria-pressed="false" aria-label="Pause clouds"><svg class="ps" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 2h4v12H3zM9 2h4v12H9z"/></svg><svg class="pl" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.500v13l11-6.500z"/></svg><span>Pause clouds</span></button></section>`;
