// The whole website with sample data and no backend, to look at:   node preview.mjs [port]
// Builds into dist-preview/ (never dist/), adds preview/mock.js to every page, lists all pages at /preview/, and serves
// the folder. The sample data comes from preview/data.json; fastapi_backend/scripts/preview_data.py records it.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
import { doc, KEY } from './pages/layout.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)), out = path.join(here, 'dist-preview'), from = path.join(here, 'preview');
process.env.VITE_API_URL = 'http://preview.invalid'; // .invalid never resolves: the mock answers, or nothing does
process.env.GM_OUT = 'dist-preview';
await import('./build.mjs');

const answers = JSON.parse(fs.readFileSync(path.join(from, 'data.json'), 'utf8')).answers;
const listed = Object.entries(answers).find(([k]) => /^GET \/companies\/[^/]+\/questions\.json\?timeframe=all_time$/.test(k))[1];
const qid = (title) => listed.find((q) => q.title === title).id;
const interviews = answers['GET /interviews'].interviews;
const running = interviews.find((x) => x.status === 'running').id, done = interviews.find((x) => x.status === 'completed').id;

const groups = [
  ['The website', [['/', 'Home'], ['/how-it-works/', 'How it works'], ['/ladder/', 'Help levels'], ['/focus-mode/', 'Workspace'], ['/practice/', 'Questions'], ['/start/', 'Getting started'], ['/free-tier/', 'Free tier'], ['/faq/', 'Questions and answers'], ['/about/', 'About'], ['/support/', 'Support'], ['/privacy/', 'Privacy'], ['/terms/', 'Terms']]],
  ['Accounts', [['/signup/', 'Sign up'], ['/login/', 'Log in', 'Any email and password work here'], ['/forgot/', 'Reset password']]],
  ['Review', [['/app/#/revise', 'Due today'], ['/app/#/revise?at=mistakes', 'Mistake notebook'], ['/app/#/revise?at=cards', 'Flashcards'], ['/app/#/revise?at=noticed', 'Noticed']]],
  ['Practise', [['/app/#/dashboard', 'Your route'], ['/app/#/companies', 'Companies'], ['/app/#/companies/acme-labs', 'One company'], ['/app/#/compare', 'Compare companies'], [`/app/#/focus/${qid('Meeting Rooms Needed')}`, 'Workspace', 'A question with a draft'], [`/app/#/focus/${qid('Coin Change Table')}`, 'Workspace with help open'], ['/app/#/plan', 'Plan']]],
  ['Challenge', [['/app/#/challenge', 'Challenge'], ['/app/#/challenge/pattern', 'Pattern challenge'], [`/app/#/challenge/q/${qid('Pair With Target Sum')}`, 'Question exercises'], [`/app/#/interview/${running}`, 'Mock interview'], [`/app/#/replay/${done}`, 'Interview replay']]],
  ['Progress and account', [['/app/#/progress', 'Progress'], ['/app/#/analytics', 'Numbers'], ['/app/#/history', 'History'], ['/app/#/profile', 'Settings'], ['/app/#/admin', 'Admin']]]
];
const map = `<main class="frame pv-map"><div><h1>Every page</h1><p class="muted">Sample data: invented companies and one invented learner. Nothing is sent anywhere, and changes are forgotten on reload.</p></div>${groups.map(([title, pages]) => `<section><h2>${title}</h2><ul>${pages.map(([href, name, note]) => `<li><a href="${href}">${name}${note ? `<span>${note}</span>` : ''}</a></li>`).join('')}</ul></section>`).join('')}</main>`;

fs.cpSync(from, path.join(out, 'preview'), { recursive: true });
fs.writeFileSync(path.join(out, 'preview', 'index.html'), doc({ key: KEY, title: 'Every page · GrindMate.AI preview', desc: 'Preview', index: false, css: ['tokens', 'workspace', 'app'].map((x) => `/assets/css/${x}.css`), body: map, scripts: [] }));

const add = (dir) => { for (const e of fs.readdirSync(dir, { withFileTypes: true })) { const f = path.join(dir, e.name); if (e.isDirectory()) add(f); else if (e.name.endsWith('.html')) fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace('<script src="/config.js"></script>', '<script src="/config.js"></script>\n<script src="/preview/mock.js"></script>\n<link rel="stylesheet" href="/preview/preview.css">')); } };
add(out);

const port = process.argv[2] || process.env.PORT || '4600'; // not 5173, which the real app's local server uses
process.argv[2] = port;
await import('./serve.mjs');
console.log(`Every page: http://localhost:${port}/preview/`);
