// Which model answers, how hard it thinks, and the learner's own provider keys. Keys go to the
// server, are stored encrypted there, and are never sent back.
import { $, esc, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { forget } from './page.js';
import { hard, forms, select, input } from './kit.js';

const EFFORT = { none: 'None', low: 'Low', medium: 'Medium', high: 'High', xhigh: 'Extra high', max: 'Max', default: 'Default' };
const effortName = (e) => EFFORT[e] || e;
const price = (m) => (m.input_price == null ? '' : `$${m.input_price} per million tokens read, $${m.output_price} written.`);
const usable = (d, m) => m.free || d.providers.find((p) => p.id === m.provider)?.saved;
const value = (m) => `${m.provider}|${m.id}`;

export function settingsHTML(d) {
  if (!d) return '<p>The model settings didn’t load. Reload the page to try again.</p>';
  const cur = d.current, chosen = d.models.find((m) => m.provider === cur.provider && m.id === cur.model) || d.models[0];
  return `<p>${cur.problem ? `<span class="err-msg">${esc(cur.problem)}</span>` : cur.own_key ? 'Requests use your own key. The provider bills you for them.' : 'Requests use this server’s shared free key, within a daily limit.'}</p>
<form data-f="model" novalidate><div class="fld"><label for="md">Model</label><select class="inp" id="md" name="model">${d.providers.map((p) => `<optgroup label="${esc(p.name)}">${d.models.filter((m) => m.provider === p.id).map((m) => `<option value="${esc(value(m))}"${m === chosen ? ' selected' : ''}${usable(d, m) ? '' : ' disabled'}>${esc(m.label)}${m.preview ? ' (preview)' : ''}${usable(d, m) ? '' : ' (add a key first)'}</option>`).join('')}</optgroup>`).join('')}</select></div>${select('ef', 'effort', 'Effort', chosen.efforts.map((e) => [e, effortName(e)]), cur.effort || chosen.default_effort, 'More effort means slower, costlier replies. It never unlocks a higher help level.')}<p class="small muted" data-price>${price(chosen)}</p><div class="acts" style="margin-top:12px"><button class="btn btn-1" type="submit">Use this model</button></div></form>
<h3 class="hs3">Your own keys</h3><p class="small muted">${esc(d.billing_note)}</p>${d.providers.map((p) => `<div class="key">${p.saved ? `<div class="note"><span>${esc(p.name)} key saved, ending ${esc(p.last4 || '')}.</span><button class="btn btn-sm" type="button" data-unkey="${p.id}">Remove<span class="k-sr"> ${esc(p.name)} key</span></button></div>` : `<form data-f="key" data-provider="${p.id}" novalidate>${input(`k-${p.id}`, 'key', `${esc(p.name)} key`, { type: 'password', max: 400, required: true })}<div class="acts" style="margin-top:8px"><button class="btn btn-sm" type="submit">Save key</button></div></form>`}</div>`).join('')}`;
}

export function mountSettings(root, data, again) {
  if (!data) return;
  let d = data;
  const modelBox = $('#md', root), effort = $('#ef', root);
  modelBox?.addEventListener('change', () => {
    const m = d.models.find((x) => value(x) === modelBox.value);
    effort.innerHTML = m.efforts.map((e) => `<option value="${e}"${e === m.default_effort ? ' selected' : ''}>${effortName(e)}</option>`).join('');
    $('[data-price]', root).textContent = price(m);
  });
  const changed = (msg) => { forget('analytics'); toast(msg); again(); };
  forms(root, {
    model: async (v) => { const [provider, model] = v.model.split('|'); d = await api.llm.choose({ provider, model, effort: v.effort }); changed('Saved.'); },
    key: async (v, form) => { await api.llm.saveKey(form.dataset.provider, v.key.trim()); form.reset(); changed('Key saved. It is encrypted on the server.'); }
  });
  root.firstElementChild.addEventListener('click', (e) => { const b = e.target.closest('[data-unkey]'); if (b) hard(b, async () => { await api.llm.removeKey(b.dataset.unkey); changed('Key removed.'); }); });
}
