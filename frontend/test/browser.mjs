// Just enough of a browser for the app's modules to load under Node. Requests go to `server.handle`.
export const server = { calls: [], handle: () => [404, { detail: 'Not found' }] };
const kept = new Map();
const storage = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, String(v)), removeItem: (k) => kept.delete(k) };
const fetch = async (url, init = {}) => {
  const call = { method: init.method || 'GET', path: new URL(url).pathname, body: init.body ? JSON.parse(init.body) : null };
  server.calls.push(call);
  const [status, data] = server.handle(call);
  return new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json' } });
};
Object.assign(globalThis, {
  window: { GM_API: 'http://api.test', fetch, localStorage: storage, location: { search: '', hash: '', pathname: '/' }, addEventListener() {} },
  localStorage: storage, sessionStorage: storage, fetch,
  document: { addEventListener() {}, documentElement: { dataset: {} }, querySelector: () => null, cookie: '' },
  addEventListener() {}, removeEventListener() {},
});
