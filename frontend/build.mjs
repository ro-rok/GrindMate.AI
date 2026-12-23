// Builds the site into dist/. No packages needed.
//   VITE_API_URL=https://your-backend node build.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { doc, KEY, markSVG, themeIcon } from './pages/layout.mjs';
import { home } from './pages/home.mjs';
import { pages } from './pages/pages.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)), out = path.join(here, 'dist');
const api = String(process.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
if (!/^https?:\/\/[^\s/]+/.test(api)) { console.error('Set VITE_API_URL to the address of the backend, for example https://api.example.com or http://localhost:8000.'); process.exit(1); }

const write = (rel, text) => { const f = path.join(out, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, text); };
fs.rmSync(out, { recursive: true, force: true });
fs.cpSync(path.join(here, 'src'), out, { recursive: true });
write('config.js', `window.GM_API = ${JSON.stringify(api)};\n`);
for (const [rel, html] of Object.entries({ 'index.html': home(), ...pages() })) write(rel, html);

// ---- the app: one page, its own screens after the #
const ic = { dashboard: 'M3 19h5v-5h5V9h5V4h3', companies: 'M4 6h16M4 12h16M4 18h10', analytics: 'M5 20V11M12 20V4M19 20v-6', history: 'M4 5h16v11H9l-5 4z', profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4.5 20.5c1-4 4-5.5 7.500-5.500s6.500 1.500 7.500 5.500' };
const nav = [['dashboard', 'Your route'], ['companies', 'Questions'], ['analytics', 'Analytics'], ['history', 'Tutor history'], ['profile', 'Profile']];
const css = ['tokens', 'workspace', 'app', 'phone'].map((x) => `/assets/css/${x}.css`);
const modules = ['/lib/app.js', '/lib/ui.js', '/lib/session.js', '/lib/data.js', '/app/live/model.js', '/app/live/page.js', '/app/live/focus.js', '/app/focus.js', '/assets/js/route.js', '/assets/js/api.js'];
write('app/index.html', doc({ key: KEY, title: 'GrindMate.AI', desc: 'Your questions, drafts and help.', index: false, css, modules, scripts: ['/app/live/app.js'], body: `<a class="skip" href="#view" data-skip>Skip to content</a>
<header class="bar"><div class="frame"><a class="logo" href="/" aria-label="GrindMate.AI home page">${markSVG}<span>GrindMate.AI</span></a><nav aria-label="App"><ul>${nav.map(([k, l]) => `<li><a data-nav="${k}" href="#/${k}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ic[k]}"/></svg><span>${l}</span></a></li>`).join('')}</ul></nav><div class="bar-a"><button class="icon" type="button" data-theme-toggle aria-label="Switch theme">${themeIcon}</button><span data-acct></span></div></div></header>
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
console.log(`Built dist/ for ${api}`);
