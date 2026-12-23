import * as api from './api.js';
import { bindAccount } from './account.js';
import { boot } from '../../lib/app.js';
import { $, $$, bindTheme, openDialog, bindTabs } from '../../lib/ui.js';
import { mountProfile } from './profile.mjs';
export const { practice, reduced } = boot('web');
/** The question to go back to, from this browser's drafts. */
export function saved() {
  let all = {}; try { all = JSON.parse(localStorage.getItem(`gm-live-${api.user()?.id || 'guest'}-sessions`)) || {}; } catch {}
  const s = Object.values(all).filter((x) => x.startedAt && x.outcome !== 'solved' && x.touched && x.meta).sort((x, y) => y.updatedAt - x.updatedAt)[0]; return s ? { ref: s.meta.id, title: s.meta.title, updatedAt: s.updatedAt } : null;
}
bindTheme();
const menu = $('dialog.menu'); $('[data-menu-open]')?.addEventListener('click', (e) => openDialog(menu, { opener: e.currentTarget }));
matchMedia('(min-width:1181px)').addEventListener('change', (e) => { if (e.matches && menu?.open) menu.close(); });
$$('[data-profile]').forEach((w) => { if (!w.closest('.walk-nav')) { const at = Number(w.closest('[data-at]')?.dataset.at ?? 4); const h = w.closest('[data-at]')?.dataset; mountProfile(w, { reduced: true }).set({ at, to: Number(h?.to ?? at), hints: Number(h?.hints ?? 0) }); } });
$$('.shapes [role=tablist]').forEach((l) => bindTabs(l));
bindAccount();
// Stars never sit behind words: hide the ones within 12px of any text, again when the layout changes.
const skies = $$('.sky .stars');
const TEXT = '.top,.hero-copy,.head-g,.acct,.lost,.pf-lab';
function clearStars() {
  const rects = []; const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    if (!t.data.trim() || !t.parentElement.closest(TEXT)) continue;
    const g = document.createRange(); g.selectNodeContents(t); rects.push(...g.getClientRects());
  }
  for (const s of skies) {
    for (const c of s.children) {
      const q = c.getBoundingClientRect();
      const hit = rects.some((b) => b.width && q.left < b.right + 12 && q.right > b.left - 12 && q.top < b.bottom + 12 && q.bottom > b.top - 12);
      c.style.visibility = hit ? 'hidden' : '';
    }
    s.classList.add('is-set');
  }
}
if (skies.length) document.fonts.ready.then(() => {
  let id; const again = () => { clearTimeout(id); id = setTimeout(clearStars, 120); };
  clearStars(); new ResizeObserver(again).observe(document.body);
});
