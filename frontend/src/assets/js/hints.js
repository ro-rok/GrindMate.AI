import { esc } from '../../lib/ui.js';
import { SIMULATED_LABEL } from '../../lib/data.js';
export const renderHint = (tag = 'h3') => (h, i, n) => `<li class="hint" data-level="${h.level}"><details${i === n - 1 ? ' open' : ''}><summary><${tag}>Level ${h.level}: ${esc(h.name)}</${tag}></summary><div tabindex="-1"><p class="hint-text"${h.level === 4 ? ' style="font:400 .875rem/1.6 var(--mono);white-space:pre-wrap"' : ''}>${esc(h.text)}</p>${h.code ? `<pre tabindex="0" aria-label="${esc(h.name)} code">${esc(h.code)}</pre>` : ''}<p class="sim">${SIMULATED_LABEL}</p></div></details></li>`;
