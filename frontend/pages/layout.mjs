import { doc as baseDoc } from './pagekit.mjs';
import { sky } from './art.mjs';
import { profileHTML } from '../src/assets/js/profile.mjs';
export const B = ''; export const KEY = 'web';
const F = '/fonts';
const HEAD = `<meta name="theme-color" content="#cdd6fa" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#090b18" media="(prefers-color-scheme: dark)">
<script src="${B}/config.js"></script>
<link rel="preload" href="${F}/familjen-grotesk/familjen-grotesk-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="${F}/familjen-grotesk/familjen-grotesk-latin-500-normal.woff2" as="font" type="font/woff2" crossorigin>
`;
/** The kernel's page writer plus: API config before paint, safe areas, font preload, and the module graph up front. */
export const doc = ({ modules = [], ...o }) => baseDoc(o).replace('width=device-width, initial-scale=1,', 'width=device-width, initial-scale=1, viewport-fit=cover,').replace('<link rel="icon"', `${HEAD}${modules.map((m) => `<link rel="modulepreload" href="${m}">\n`).join('')}<link rel="icon"`);
const K = '/lib', J = `${B}/assets/js`;
export const SITE_MODULES = ['app', 'ui', 'forms', 'session', 'data'].map((x) => `${K}/${x}.js`).concat(['env', 'store', 'fixtures'].map((x) => `/lib/${x}.js`), `${J}/profile.mjs`);
export const NAV = [['how-it-works/', 'How it works'], ['ladder/', 'Help levels'], ['focus-mode/', 'Workspace'], ['practice/', 'Questions'], ['free-tier/', 'Free tier']];
export const markSVG = '<svg viewBox="0 0 30 24" aria-hidden="true"><path d="M1 21h6v-5h6v-5h6V6h5V2h5v19z" fill="currentColor" opacity=".16"/><path d="M1 21h6v-5h6v-5h6V6h5V2h5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="13" cy="11" r="3.6" fill="#5b6bf0" stroke="var(--paper)" stroke-width="1.6"/></svg>';
export const themeIcon = '<svg class="ti-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg><svg class="ti-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M19.5 14.6A8 8 0 0 1 9.4 4.5a8 8 0 1 0 10.1 10.1z"/></svg>';
export const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
// Stars only. Clouds are placed by hand (cloud()) in strips that never hold text.
export const skyb = (id, seed = 9, h = 900) => `<div class="skyb" aria-hidden="true">${sky({ seed, id, clouds: 0, h })}</div>`;
const puff = [[46, 40, 34, 15], [82, 27, 33, 20], [124, 23, 38, 22], [164, 34, 36, 17], [110, 42, 74, 13]];
export const cloud = (cls) => `<svg class="cl ${cls}" viewBox="0 0 210 66" aria-hidden="true" focusable="false"><g class="cl-s">${puff.map(([x, y, a, b]) => `<ellipse cx="${x}" cy="${y + 6}" rx="${a}" ry="${b}"/>`).join('')}</g><g class="cl-b">${puff.map(([x, y, a, b]) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}"/>`).join('')}</g></svg>`;
export const small = (o = {}) => profileHTML({ w: 1440, h: 160, slabs: 12, top: 16, stations: false, back: false, points: 300, ...o }).replace(/<span class="pf-me"[^>]*><\/span>/, '');
const header = (cur) => `<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="frame"><a class="logo" href="${B}/">${markSVG}<span>GrindMate.AI</span></a>
<nav aria-label="Main"><ul>${NAV.map(([h, l]) => `<li><a href="${B}/${h}"${cur === h ? ' aria-current="page"' : ''}>${l}</a></li>`).join('')}</ul></nav>
<div class="top-act"><button class="icon" type="button" data-theme-toggle aria-label="Switch theme">${themeIcon}</button><span data-acct><a class="btn lg" href="${B}/login/">Log in</a><a class="btn btn-1" href="${B}/signup/">Sign up</a></span><button class="btn menu-b" type="button" data-menu-open>Menu</button></div></div></header>
<dialog class="menu" aria-labelledby="menu-h"><div class="menu-h"><h2 id="menu-h">Menu</h2><button class="btn" type="button" data-dialog-close>Close</button></div><ul>${[...NAV, ['start/', 'Getting started'], ['app/', 'Open the app'], ['faq/', 'Questions and answers'], ['support/', 'Support']].map(([h, l]) => `<li><a href="${B}/${h}">${l}</a></li>`).join('')}</ul><div class="menu-a"><a class="btn" href="${B}/login/">Log in</a><a class="btn btn-1" href="${B}/signup/">Sign up</a></div></dialog>`;
const col = (t, l) => `<div><h2>${t}</h2><ul>${l.map(([h, x]) => `<li><a href="${B}/${h}">${x}</a></li>`).join('')}</ul></div>`;
export const footer = () => `<footer class="foot"><div class="foot-l">${small({ id: 'pf-foot', wrapCls: 'pf-foot' })}</div><div class="foot-b"><div class="frame foot-g"><div><a class="logo" href="${B}/">${markSVG.replace('var(--paper)', '#1b1d2a')}<span>GrindMate.AI</span></a><p>Interview practice where you do the thinking. Drafts and notes stay in this browser.</p></div>${col('Practise', [['how-it-works/', 'How it works'], ['ladder/', 'Help levels'], ['focus-mode/', 'Workspace'], ['practice/', 'Questions'], ['start/', 'Getting started']])}${col('Account', [['signup/', 'Sign up'], ['login/', 'Log in'], ['forgot/', 'Reset password'], ['free-tier/', 'Free tier and your own key']])}<div><h2>About</h2><ul>${[['about/', 'About'], ['faq/', 'Questions and answers'], ['support/', 'Support'], ['privacy/', 'Privacy'], ['terms/', 'Terms'], ['app/', 'Open the app']].map(([h, x]) => `<li><a href="${B}/${h}">${x}</a></li>`).join('')}</ul></div></div></div></footer>`;
export const page = ({ title, desc, cur = '', body, scripts = [], css = [], foot = true }) => doc({ key: KEY, title: `${title} · GrindMate.AI`, desc: desc || title, css: [`${B}/assets/css/tokens.css`, `${B}/assets/css/site.css`, ...css.map((c) => `${B}/assets/css/${c}`), `${B}/assets/css/phone.css`], modules: SITE_MODULES, body: `${header(cur)}<main id="main" tabindex="-1">${body}</main>${foot ? footer() : ''}`, scripts: [`${B}/assets/js/site.js`, ...scripts.map((s) => `${B}/assets/js/${s}`)] });
const AT = { how: 4, ladder: 2, work: 3, prac: 0, start: 1 };
export const head = (title, lead, id) => `<section class="head${AT[id] == null ? " head-p" : ""}">${skyb(`sky-${id}`, id.length + 6, 560)}<div class="frame head-g"><h1>${title}</h1><p class="lead">${lead}</p></div>${AT[id] == null ? "" : `<div class="head-land" data-at="${AT[id]}">${cloud("cl-h")}${small({ id: `pf-${id}` })}</div>`}</section>`;
