// Builds the site into dist/. No packages needed.
//   VITE_API_URL=https://your-backend node build.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { createHash } from 'node:crypto';
import { doc, KEY, markSVG, themeIcon } from './pages/layout.mjs';
import { home } from './pages/home.mjs';
import { pages } from './pages/pages.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)), out = path.join(here, process.env.GM_OUT || 'dist');
const api = String(process.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
if (!/^https?:\/\/[^\s/]+/.test(api)) { console.error('Set VITE_API_URL to the address of the backend, for example https://api.example.com or http://localhost:8000.'); process.exit(1); }

// Each page gets a content security policy naming exactly the inline code it carries and the one backend it may call.
const sha = (s) => `'sha256-${createHash('sha256').update(s).digest('base64')}'`;
const found = (html, re) => [...new Set([...html.matchAll(re)].map((m) => sha(m[1])))];
function secure(html) {
  const handlers = found(html, /\son[a-z]+="([^"]*)"/g);
  const scripts = ["'self'", ...found(html, /<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g), ...(handlers.length ? ["'unsafe-hashes'", ...handlers] : [])];
  const policy = `default-src 'self'; script-src ${scripts.join(' ')}; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ${new URL(api).origin}; object-src 'none'; base-uri 'self'; form-action 'self'`;
  return html.replace('<meta charset="utf-8">', (m) => `${m}<meta http-equiv="Content-Security-Policy" content="${policy}">`);
}
const write = (rel, text) => { const f = path.join(out, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, rel.endsWith('.html') ? secure(text) : text); };
fs.rmSync(out, { recursive: true, force: true });
fs.cpSync(path.join(here, 'src'), out, { recursive: true });
write('config.js', `window.GM_API = ${JSON.stringify(api)};\n`);
for (const [rel, html] of Object.entries({ 'index.html': home(), ...pages() })) write(rel, html);

// ---- the app: one page, its own screens after the #
const ic = { dashboard: 'M3 19h5v-5h5V9h5V4h3', companies: 'M4 6h16M4 12h16M4 18h10', challenge: 'M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18', revise: 'M20 12a8 8 0 1 1-2.500-5.800M18 2.500v4h-4', progress: 'M5 20V11M12 20V4M19 20v-6', profile: 'M4 7h10M18 7h2M4 17h2M10 17h10M16 4.500v5M8 14.500v5' };
const nav = [['dashboard', 'Your route'], ['companies', 'Questions'], ['challenge', 'Challenge'], ['revise', 'Review'], ['progress', 'Progress']];
const css = ['tokens', 'workspace', 'app', 'phone'].map((x) => `/assets/css/${x}.css`);
const modules = ['/lib/app.js', '/lib/ui.js', '/lib/session.js', '/lib/data.js', '/app/live/model.js', '/app/live/page.js', '/app/live/kit.js', '/app/live/sync.js', '/app/live/focus.js', '/app/focus.js', '/assets/js/route.js', '/assets/js/api.js'];
write('app/index.html', doc({ key: KEY, title: 'GrindMate.AI', desc: 'Your questions, drafts and help.', index: false, css, modules, scripts: ['/app/live/app.js'], body: `<a class="skip" href="#view" data-skip>Skip to content</a>
<header class="bar"><div class="frame"><a class="logo" href="/" aria-label="GrindMate.AI home page">${markSVG}<span>GrindMate.AI</span></a><nav aria-label="App"><ul>${nav.map(([k, l]) => `<li><a data-nav="${k}" href="#/${k}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ic[k]}"/></svg><span>${l}</span></a></li>`).join('')}</ul></nav><div class="bar-a"><a class="icon" data-nav="profile" href="#/profile" aria-label="Settings"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ic.profile}"/></svg></a><button class="icon" type="button" data-theme-toggle aria-label="Switch theme">${themeIcon}</button><span data-acct></span></div></div></header>
<main id="view" tabindex="-1"><noscript><p class="frame">GrindMate.AI needs JavaScript for this page.</p></noscript></main>
<footer class="af frame"><p data-status></p><p><a class="tlink" href="#/admin" data-admin-link hidden>Admin</a></p></footer>` }));

// ---- addresses of the previous React site, listed in vercel.json, are answered by this page
write('moved/index.html', `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>GrindMate.AI</title>
<script>(function () {
  var p = location.pathname.split('/').filter(Boolean), to = '/' + p.join('/');
  if (p[0] === 'companies' && p[2] === 'focus' && p[3]) to = '/focus/' + p[3];
  else if (p[0] === 'companies' && p[2]) to = '/companies/' + p[1];
  else if (p[0] === 'admin') to = '/admin';
  location.replace('/app/#' + to);
})();</script></head>
<body><p><a href="/app/">This page has moved. Open the app.</a></p></body></html>
`);
console.log(`Built ${path.basename(out)}/ for ${api}`);
