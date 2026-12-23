let activeThemeKey = 'shared';
const params = () => new URLSearchParams(window.location.search);
const storage = {
  get(key) { try { return window.localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { window.localStorage.setItem(key, value); } catch {} }
};

export function initTheme(conceptKey = 'shared') {
  activeThemeKey = conceptKey;
  const key = `gm-${conceptKey}-theme`;
  const query = params().get('theme');
  const preferred = window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  const theme = ['light', 'dark'].includes(query) ? query : (['light', 'dark'].includes(storage.get(key)) ? storage.get(key) : preferred);
  document.documentElement.dataset.theme = theme;
  if (['light', 'dark'].includes(query)) storage.set(key, theme);
  return theme;
}

export function toggleTheme() {
  const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
  document.documentElement.dataset.theme = next;
  storage.set(`gm-${activeThemeKey}-theme`, next);
  return next;
}

export function prefersReducedMotion() {
  const forced = params().get('motion') === 'reduced';
  const media = Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const reduced = forced || media;
  if (reduced) document.documentElement.dataset.motion = 'reduced';
  else delete document.documentElement.dataset.motion;
  return reduced;
}

export function hasWebGL() {
  if (params().get('webgl') === 'off') return false;
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

