import { test, before } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), dist = path.join(root, 'dist');
const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]));
const at = (from, spec) => (spec.startsWith('/') ? path.join(dist, spec) : path.resolve(path.dirname(from), spec));
let files;
before(() => {
  execFileSync(process.execPath, ['build.mjs'], { cwd: root, env: { ...process.env, VITE_API_URL: process.env.VITE_API_URL || 'http://localhost:8000' } });
  files = walk(dist);
});

test('every module the app imports or preloads exists', () => {
  const missing = [];
  for (const f of files.filter((x) => /\.(m?js|html)$/.test(x))) {
    const text = fs.readFileSync(f, 'utf8');
    const specs = f.endsWith('.html')
      ? [...text.matchAll(/(?:rel="modulepreload" href|<script[^>]* src)="([^"]+)"/g)]
      : [...text.matchAll(/^\s*(?:import|export)\b[^'"\n]*?from\s*'([^']+)'|^\s*import\s*'([^']+)'/gm)];
    for (const m of specs) { const spec = m[1] || m[2]; if (!fs.existsSync(at(f, spec))) missing.push(`${path.relative(dist, f)} -> ${spec}`); }
  }
  assert.deepEqual(missing, []);
});

test('every page has a policy that allows its own inline code and nothing else inline', () => {
  const hash = (s) => `'sha256-${createHash('sha256').update(s).digest('base64')}'`;
  for (const f of files.filter((x) => x.endsWith('.html'))) {
    const html = fs.readFileSync(f, 'utf8'), name = path.relative(dist, f);
    const policy = html.match(/http-equiv="Content-Security-Policy" content="([^"]+)"/)?.[1];
    assert.ok(policy, `${name} has no policy`);
    const scripts = policy.match(/script-src ([^;]+)/)[1];
    assert.ok(!scripts.includes('unsafe-inline') && !scripts.includes('unsafe-eval'), name);
    for (const m of html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>|\son[a-z]+="([^"]*)"/g)) assert.ok(scripts.includes(hash(m[1] ?? m[2])), `${name} blocks its own code`);
  }
});

test('a form submitted before the script loads never puts its fields in the address', () => {
  for (const f of files.filter((x) => x.endsWith('.html'))) {
    for (const [form] of fs.readFileSync(f, 'utf8').matchAll(/<form\b[^>]*>/g)) {
      if (form.includes('data-form=')) assert.match(form, /method="post"/, path.relative(dist, f));
    }
  }
});

test('no markup relies on an inline event handler, which the content security policy blocks', () => {
  for (const f of files.filter((x) => /\.(m?js|html)$/.test(x))) {
    assert.doesNotMatch(fs.readFileSync(f, 'utf8'), /\son(submit|click|change|input|load|error|toggle|keydown)=["']/, path.relative(dist, f));
  }
});
