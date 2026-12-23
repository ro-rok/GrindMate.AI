// Clouds move by CSS. This only stops them when nobody can see them, and remembers "pause".
import { $ } from '../../lib/ui.js';
const root = document.documentElement, KEY = 'gm-clouds';
export function clouds() {
  const hero = $('.hero'), b = $('[data-scenery]'); if (!hero || !b) return;
  const set = (off) => { root.classList.toggle('scenery-paused', off); b.setAttribute('aria-pressed', String(off)); const t = off ? 'Move clouds' : 'Pause clouds'; b.setAttribute('aria-label', t); b.querySelector('span').textContent = t; };
  let off = false; try { off = localStorage.getItem(KEY) === 'off'; } catch {}
  set(off);
  b.addEventListener('click', () => { off = !off; set(off); try { localStorage.setItem(KEY, off ? 'off' : 'on'); } catch {} });
  new IntersectionObserver(([e]) => hero.classList.toggle('is-off', !e.isIntersecting)).observe(hero);
}
