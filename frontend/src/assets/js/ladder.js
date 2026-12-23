import { practice } from './site.js';
import { $ } from '../../lib/ui.js'; import { announce } from '../../lib/ui.js';
import { HINT_LEVELS } from '../../lib/data.js'; import { renderHint } from './hints.js';
const ask = $('[data-ask]'), next = $('[data-hint-next]', ask);
const draw = () => { const n = practice.get('two-sum').hints; $('[data-hints]', ask).innerHTML = practice.revealed('two-sum').map(renderHint()).join(''); $('[data-hint-empty]', ask).hidden = n > 0; $('[data-hint-next-label]').textContent = n >= 5 ? 'Continue in the workspace' : `Show level ${n + 1}: ${HINT_LEVELS[n].name}`; };
next.addEventListener('click', () => { if (practice.get('two-sum').hints >= 5) { location.href = '/app/#/focus/two-sum?at=ask'; return; } practice.begin('two-sum'); const h = practice.revealNext('two-sum'); draw(); announce(`Level ${h.level}, ${h.name}, is now shown.`); }); draw();
