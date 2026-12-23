// Keeps a logged-in learner's draft, notes and approach on the account as well as in this browser.
// This browser stays the offline copy. Each save names the version it was based on, so two tabs or
// devices can never overwrite each other without the learner choosing.
import { $, openDialog, toast } from '../../lib/ui.js';
import * as api from '../../assets/js/api.js';
import { syncFields, differs } from './model.js';

const SAY = {
  saved: 'Saved to your account', saving: 'Saving…', offline: 'Saved in this browser. It reaches your account when the server answers.',
  local: 'Saved in this browser', conflict: 'Two different copies. Choose one to carry on saving.'
};

/** `w` is the browser store, `key` the question in it, `id` the server's id for it. */
export function syncWorkspace({ w, key, id, onStatus = () => {}, onApply = () => {} }) {
  let alive = true, timer, busy = false, again = false, ready = false, blocked = null, dialog = null;
  const S = () => w.get(key);
  const state = () => S().sync || { version: 0, sent: null };
  const hasWork = () => { const s = S(), f = syncFields(s); return Boolean((s.touched && f.code.trim()) || f.notes || f.reflection || f.approach_final); };
  const changed = () => { const { sent } = state(); return sent ? differs(syncFields(S()), sent) : hasWork(); };
  const say = (k) => { if (alive) onStatus(SAY[k], k); };

  function apply(remote) { w.applyRemote(key, remote); if (alive) onApply(); say('saved'); }

  function choose(remote) {
    blocked = remote; say('conflict');
    if (!alive || dialog) return;
    dialog = document.createElement('dialog'); dialog.className = 'dl'; dialog.setAttribute('aria-labelledby', 'sync-h');
    const when = remote.updated_at ? new Date(remote.updated_at).toLocaleString('en', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : 'earlier';
    dialog.innerHTML = `<h2 id="sync-h">Two copies of this draft</h2><p>Your account has a different copy, saved ${when}, probably from another tab or device. Choose which to keep. The other stays in this browser as a copy you can compare under Revise in this workspace.</p><pre class="sync-pre" tabindex="0" aria-label="The account copy"></pre><div class="acts"><button class="btn btn-1" type="button" value="mine" data-dialog-close>Keep this browser’s copy</button><button class="btn" type="button" value="theirs" data-dialog-close>Use the account copy</button></div>`;
    $('pre', dialog).textContent = remote.code?.trim() ? remote.code.split('\n').slice(0, 12).join('\n') : (remote.notes || '(no code in the account copy)');
    document.body.append(dialog);
    openDialog(dialog, { onClose: (v) => {
      dialog.remove(); dialog = null; if (!blocked) return;
      const theirs = blocked;
      if (v === 'mine') { w.keepText(key, theirs.code, theirs.language); w.setSync(key, { version: theirs.version, sent: null }); blocked = null; push(); }
      else if (v === 'theirs') { w.keep(key, 'manual'); blocked = null; apply(theirs); }
      else { toast('Nothing was overwritten. Choose a copy to carry on saving.'); }
    } });
  }

  async function push(options) {
    if (blocked || !ready) return;
    if (busy) { again = true; return; }
    if (!changed()) return;
    const fields = syncFields(S()), { version } = state();
    busy = true; say('saving');
    try {
      const saved = await api.workspaces.save(id, version, fields, options);
      w.setSync(key, { version: saved.version, sent: fields }); say('saved');
    } catch (e) {
      if (e.status === 409 && e.data?.current) choose(e.data.current);
      else if (e.status === 401) say('local');
      else if (e.status === 0 || e.status === 408 || e.status >= 500) say('offline');
      else { say('local'); toast(e.message); }
    } finally { busy = false; if (again) { again = false; queue(); } }
  }
  const queue = () => { if (!alive) return; clearTimeout(timer); timer = setTimeout(push, 2500); };

  async function load() {
    let remote;
    try { remote = await api.workspaces.load(id); } catch (e) { if (e.status !== 401) say('offline'); return; }
    if (!alive) return;
    ready = true;
    const { version } = state();
    if (remote.version === version) return changed() ? push() : version ? say('saved') : undefined;
    if (remote.version === 0) { w.setSync(key, { version: 0, sent: null }); return push(); }
    const mine = syncFields(S());
    if (!changed() || !differs(mine, remote)) return apply(remote);
    return choose(remote);
  }

  const online = () => { if (ready) push(); else load(); };
  addEventListener('online', online);
  return {
    load, queue,
    /** Save now, for leaving the page. */
    flush: (options) => { clearTimeout(timer); return push(options); },
    /** Choose again after the dialog was dismissed. */
    resolve: () => { if (blocked) choose(blocked); },
    destroy() { clearTimeout(timer); push(); alive = false; dialog?.close(); removeEventListener('online', online); }
  };
}
