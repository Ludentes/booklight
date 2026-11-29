import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import type { AddressInfo } from 'node:net';
import { fileURLToPath } from 'node:url';
import { loadConfig } from '../src/config.ts';
import { createAuthServer } from '../src/server.ts';
import { openStore } from '../src/store.ts';
import { baseEnv } from './helpers.ts';

const ANNA = '\u0410\u043d\u043d\u0430';   // a non-ASCII name, without Cyrillic in the source (the public scan refuses it)

async function start(over: Record<string, string> = {}) {
  const config = loadConfig(baseEnv(over));
  const store = openStore(config.db);
  const server = createAuthServer(config, store);
  await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const get = (path: string, headers: Record<string, string> = {}) =>
    fetch(url + path, { redirect: 'manual', headers });
  return { config, store, url, get, close: () => new Promise<void>((r) => server.close(() => r())) };
}
const cookieOf = (r: Response) => (r.headers.get('set-cookie') ?? '').split(';')[0];

test('redeem sets the cookie, check names the member, revoke ends it', async () => {
  const s = await start();
  try {
    const { invite, token } = s.store.createInvite({ kind: 'personal', name: 'Anna' });
    const r = await s.get(`/book/_auth/redeem?t=${token}`);
    assert.equal(r.status, 303); assert.equal(r.headers.get('location'), '/book/');
    assert.equal(r.headers.get('referrer-policy'), 'no-referrer'); assert.equal(r.headers.get('cache-control'), 'no-store');
    const sc = r.headers.get('set-cookie')!;
    for (const part of ['HttpOnly', 'SameSite=Lax', 'Path=/book/', 'Max-Age=15552000', 'Secure']) assert.ok(sc.includes(part), part);
    const c = await s.get('/book/_auth/check', { cookie: cookieOf(r) });
    assert.equal(c.status, 204);
    assert.equal(c.headers.get('x-booklight-user'), 'Anna'); assert.equal(c.headers.get('x-booklight-role'), 'member');
    assert.equal(c.headers.get('x-booklight-id'), `inv-${invite.id}`);
    s.store.revoke(invite.id);
    assert.equal((await s.get('/book/_auth/check', { cookie: cookieOf(r) })).status, 401);
  } finally { await s.close(); }
});
test('insecure drops Secure', async () => {
  const s = await start({ BOOKLIGHT_AUTH_INSECURE: '1' });
  try {
    const { token } = s.store.createInvite({ kind: 'personal', name: 'A' });
    assert.ok(!(await s.get(`/book/_auth/redeem?t=${token}`)).headers.get('set-cookie')!.includes('Secure'));
  } finally { await s.close(); }
});
test('test_check_encodes_non_ascii_name', async () => {
  const s = await start();
  try {
    const { token } = s.store.createInvite({ kind: 'personal', name: ANNA });
    const c = await s.get('/book/_auth/check', { cookie: cookieOf(await s.get(`/book/_auth/redeem?t=${token}`)) });
    assert.equal(c.status, 204); assert.equal(c.headers.get('x-booklight-user'), '%D0%90%D0%BD%D0%BD%D0%B0');
  } finally { await s.close(); }
});
test('each redeem of the guest link is a different guest', async () => {
  const s = await start();
  try {
    const { token } = s.store.createInvite({ kind: 'guest' });
    const ids = [];
    for (let i = 0; i < 2; i++) {
      const c = await s.get('/book/_auth/check', { cookie: cookieOf(await s.get(`/book/_auth/redeem?t=${token}`)) });
      assert.equal(c.headers.get('x-booklight-role'), 'guest'); assert.equal(c.headers.get('x-booklight-user'), 'guest');
      ids.push(c.headers.get('x-booklight-id'));
    }
    assert.match(ids[0]!, /^guest-/); assert.notEqual(ids[0], ids[1]);
  } finally { await s.close(); }
});
test('open mode makes a guest session on the first check', async () => {
  const s = await start({ BOOKLIGHT_AUTH_MODE: 'open' });
  try {
    const c = await s.get('/book/_auth/check');
    assert.equal(c.status, 204); assert.equal(c.headers.get('x-booklight-role'), 'guest');
    const set = c.headers.get('x-booklight-set-cookie')!;
    assert.match(set, /^booklight_session=.+; Path=\/book\/; Max-Age=15552000; HttpOnly; SameSite=Lax; Secure$/);
    const again = await s.get('/book/_auth/check', { cookie: set.split(';')[0] });
    assert.equal(again.headers.get('x-booklight-id'), c.headers.get('x-booklight-id'));
    assert.equal(again.headers.get('x-booklight-set-cookie'), null);
  } finally { await s.close(); }
});
test('closed mode without a session is 401 everywhere but redeem', async () => {
  const s = await start();
  try {
    assert.equal((await s.get('/book/_auth/check')).status, 401);
    const me = await s.get('/book/_auth/me');
    assert.equal(me.status, 401); assert.deepEqual(await me.json(), {});
  } finally { await s.close(); }
});
test('test_redeem_next_stays_in_base', async () => {
  const s = await start();
  try {
    const { token } = s.store.createInvite({ kind: 'personal', name: 'A' });
    const loc = async (next: string) =>
      (await s.get(`/book/_auth/redeem?t=${token}&next=${encodeURIComponent(next)}`)).headers.get('location');
    assert.equal(await loc('/book/p/3/?x=1#s'), '/book/p/3/?x=1#s');
    for (const bad of ['//evil.example', 'https://evil.example/', '/\\evil', '/other/', '/book//evil.example', 'x'])
      assert.equal(await loc(bad), '/book/', bad);
  } finally { await s.close(); }
});
test('a bad token goes to the invite page; redeem is rate-limited per IP', async () => {
  const s = await start();
  try {
    const r = await s.get('/book/_auth/redeem?t=nope', { 'x-real-ip': '10.0.0.1' });
    assert.equal(r.status, 303); assert.equal(r.headers.get('location'), '/book/invite-needed/');
    assert.equal(r.headers.get('set-cookie'), null);
    for (let i = 0; i < 9; i++) await s.get('/book/_auth/redeem?t=nope', { 'x-real-ip': '10.0.0.1' });
    assert.equal((await s.get('/book/_auth/redeem?t=nope', { 'x-real-ip': '10.0.0.1' })).status, 429);
    assert.equal((await s.get('/book/_auth/redeem?t=nope', { 'x-real-ip': '10.0.0.2' })).status, 303);
  } finally { await s.close(); }
});
test('me and logout', async () => {
  const s = await start();
  try {
    const { invite, token } = s.store.createInvite({ kind: 'personal', name: ANNA });
    const c = cookieOf(await s.get(`/book/_auth/redeem?t=${token}`));
    const me = await s.get('/book/_auth/me', { cookie: c });
    assert.equal(me.status, 200); assert.deepEqual(await me.json(), { name: ANNA, role: 'member', id: `inv-${invite.id}` });
    const post = (origin: string) => fetch(`${s.url}/book/_auth/logout`, { method: 'POST', redirect: 'manual',
                                                                          headers: { cookie: c, origin } });
    assert.equal((await post('https://evil.example')).status, 403);
    const out = await post('https://x.org');
    assert.equal(out.status, 303); assert.equal(out.headers.get('location'), '/book/invite-needed/');
    assert.match(out.headers.get('set-cookie')!, /^booklight_session=; Path=\/book\/; Max-Age=0/);
    assert.equal((await s.get('/book/_auth/logout', { cookie: c })).status, 405);
  } finally { await s.close(); }
});
test('unknown paths are 404; another base is served', async () => {
  const s = await start({ BOOKLIGHT_AUTH_BASE: '/docs/' });
  try {
    assert.equal((await s.get('/docs/_auth/nope')).status, 404);
    assert.equal((await s.get('/book/_auth/check')).status, 404);
    assert.equal((await s.get('/elsewhere')).status, 404);
    assert.equal((await s.get('/docs/_auth/check')).status, 401);
  } finally { await s.close(); }
});
test('main refuses to start without a secret', () => {
  const env = baseEnv(); delete env.BOOKLIGHT_AUTH_SECRET;
  const r = spawnSync(process.execPath, [fileURLToPath(new URL('../src/main.ts', import.meta.url))],
                      { env: { ...env, PATH: process.env.PATH ?? '' }, encoding: 'utf8', timeout: 10000 });
  assert.equal(r.status, 1); assert.match(r.stderr, /BOOKLIGHT_AUTH_SECRET/);
});
test('test_redeem_next_canonical: dot segments, controls and non-ASCII never escape or crash', async () => {
  const s = await start();
  try {
    const { token } = s.store.createInvite({ kind: 'personal', name: 'A' });
    const loc = async (next: string) =>
      (await s.get(`/book/_auth/redeem?t=${token}&next=${encodeURIComponent(next)}`)).headers.get('location');
    for (const bad of ['/book/../other-book/', '/book/%2e%2e/other-book/', '/book/%2E%2E/x', '/book/x\r\nX-Test: yes', '/book/\u0000'])
      assert.equal(await loc(bad), '/book/', JSON.stringify(bad));
    assert.equal(await loc('/book/a/../p/'), '/book/p/');
    assert.equal(await loc('/book/été/'), '/book/%C3%A9t%C3%A9/');
    assert.equal((await s.get('/book/_auth/me')).status, 401);   // still alive
  } finally { await s.close(); }
});
test('test_logout_origin_canonical: host case and default port are the same origin', async () => {
  const s = await start({ BOOKLIGHT_AUTH_ORIGIN: 'https://X.org:443' });
  try {
    const out = await fetch(`${s.url}/book/_auth/logout`, { method: 'POST', redirect: 'manual', headers: { origin: 'https://x.org' } });
    assert.equal(out.status, 303);
  } finally { await s.close(); }
});
