import { $$ } from '../../lib/ui.js';
// Colour, gold rope and labels follow the number of levels opened in this session.
export function paint(root, n) {
  $$('.layer', root).forEach((g) => g.classList.toggle('is-lit', +g.dataset.band <= n));
  $$('.band-label', root).forEach((g) => { const b = +g.dataset.label; g.classList.toggle('is-lit', b <= n); g.classList.toggle('is-next', b === n + 1); });
  $$('.rope', root).forEach((r) => r.classList.toggle('is-on', +r.dataset.rope <= n));
}
