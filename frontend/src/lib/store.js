export function createStore(conceptKey, defaults = {}) {
  const prefix = `gm-${conceptKey}-`;
  const listeners = new Map();
  const memory = new Map();
  const available = (() => {
    try {
      const probe = `${prefix}probe`;
      window.localStorage.setItem(probe, '1');
      window.localStorage.removeItem(probe);
      return true;
    } catch { return false; }
  })();
  const clone = (value) => value == null ? value : JSON.parse(JSON.stringify(value));
  const read = (key) => {
    if (!available) return memory.has(key) ? clone(memory.get(key)) : clone(defaults[key]);
    try {
      const raw = window.localStorage.getItem(prefix + key);
      return raw == null ? clone(defaults[key]) : JSON.parse(raw);
    } catch { return clone(defaults[key]); }
  };
  const notify = (key, value) => {
    for (const fn of listeners.get(key) || []) fn(clone(value), key);
    for (const fn of listeners.get('*') || []) fn(clone(value), key);
  };
  return {
    get(key) { return read(key); },
    set(key, value) {
      const safe = clone(value);
      if (available) {
        try { window.localStorage.setItem(prefix + key, JSON.stringify(safe)); } catch {}
      } else memory.set(key, safe);
      notify(key, safe);
      return safe;
    },
    subscribe(key, fn) {
      if (!listeners.has(key)) listeners.set(key, new Set());
      listeners.get(key).add(fn);
      return () => listeners.get(key)?.delete(fn);
    },
    reset(keys = Object.keys(defaults)) {
      for (const key of keys) {
        if (available) { try { window.localStorage.removeItem(prefix + key); } catch {} }
        memory.delete(key);
        notify(key, clone(defaults[key]));
      }
    },
    keys() { return Object.keys(defaults); }
  };
}
