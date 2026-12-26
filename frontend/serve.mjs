// Local server for dist/, with the same rewrites as vercel.json.   node serve.mjs [port]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.join(here, process.env.GM_OUT || 'dist'), port = Number(process.argv[2] || process.env.PORT || 5173);
const conf = JSON.parse(fs.readFileSync(path.join(here, 'vercel.json'), 'utf8'));
const pattern = (s) => new RegExp(`^${s.replace(/\/:\w+\*/g, '(?:/.*)?').replace(/:\w+/g, '[^/]+')}/?$`);
const rewrites = conf.rewrites.map((r) => [pattern(r.source), r.destination]), redirects = conf.redirects.map((r) => [pattern(r.source), r.destination]);
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const find = (p) => { const f = path.join(root, path.normalize(p)); if (f !== root && !f.startsWith(root + path.sep)) return null; for (const x of [f, path.join(f, 'index.html')]) if (fs.existsSync(x) && fs.statSync(x).isFile()) return x; return null; };
http.createServer((req, res) => {
  let p = '/'; try { p = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch {}
  const away = redirects.find(([r]) => r.test(p)); if (away) { res.writeHead(308, { Location: away[1] }); return res.end(); }
  let f = find(p), code = 200;
  if (!f) { const r = rewrites.find(([x]) => x.test(p)); f = r && find(r[1]); }
  if (!f) { f = path.join(root, '404.html'); code = 404; }
  res.writeHead(code, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
  if (req.method === 'HEAD') return res.end(); fs.createReadStream(f).pipe(res);
}).listen(port, '127.0.0.1', () => console.log(`http://localhost:${port}`));
