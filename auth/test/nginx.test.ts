// The nginx snippet with a real nginx (auth plan, Task 5): auth/nginx-book.conf.example in nginx:alpine on the host
// network, in front of the service and a tiny dist. Skipped when Docker or the nginx:alpine image is not there.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer, type AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadConfig } from '../src/config.ts';
import { createAuthServer } from '../src/server.ts';
import { openStore } from '../src/store.ts';
import { baseEnv } from './helpers.ts';

const docker = (...args: string[]) => spawnSync('docker', args, { encoding: 'utf8', timeout: 60000 });
const haveDocker = docker('image', 'inspect', 'nginx:alpine').status === 0;
const EXAMPLE = fileURLToPath(new URL('../nginx-book.conf.example', import.meta.url));
const freePort = () => new Promise<number>((resolve) => {
  const s = createServer(); s.listen(0, '127.0.0.1', () => { const p = (s.address() as AddressInfo).port; s.close(() => resolve(p)); });
});

async function stack(over: Record<string, string> = {}) {
  const example = readFileSync(EXAMPLE, 'utf8');   // before anything listens, so a missing snippet fails, not hangs
  const authPort = await freePort(), webPort = await freePort();
  const config = loadConfig(baseEnv({ BOOKLIGHT_AUTH_LISTEN: `127.0.0.1:${authPort}`, ...over }));
  const store = openStore(config.db);
  const auth = createAuthServer(config, store);
  await new Promise<void>((r) => auth.listen(authPort, '127.0.0.1', r));
  const dir = mkdtempSync(join(tmpdir(), 'booklight-nginx-'));
  mkdirSync(join(dir, 'dist/invite-needed'), { recursive: true });
  writeFileSync(join(dir, 'dist/index.html'), 'the book\n');
  writeFileSync(join(dir, 'dist/invite-needed/index.html'), 'need an invite\n');
  const snippet = example.replaceAll('127.0.0.1:4390', `127.0.0.1:${authPort}`);
  writeFileSync(join(dir, 'nginx.conf'), `events {}\nhttp {\n include /etc/nginx/mime.types;\n access_log off;\n` +
    ` server {\n  listen 127.0.0.1:${webPort};\n${snippet}\n }\n}\n`);
  const name = `booklight-nginx-test-${webPort}`;
  const run = docker('run', '-d', '--rm', '--name', name, '--network', 'host',
                     '-v', `${join(dir, 'nginx.conf')}:/etc/nginx/nginx.conf:ro`, '-v', `${join(dir, 'dist')}:/srv/booklight/dist:ro`,
                     'nginx:alpine');
  assert.equal(run.status, 0, run.stderr);
  const url = `http://127.0.0.1:${webPort}`;
  for (let i = 0; i < 100; i++) {
    try { await fetch(url + '/'); break; } catch { await new Promise((r) => setTimeout(r, 100)); }
  }
  const get = (path: string, headers: Record<string, string> = {}) => fetch(url + path, { redirect: 'manual', headers });
  const stopAuth = () => new Promise<void>((r) => auth.close(() => r()));
  const logs = () => { const l = docker('logs', name); return l.stdout + l.stderr; };
  return { store, get, stopAuth, logs, close: async () => { docker('rm', '-f', name); if (auth.listening) await stopAuth(); } };
}

test('nginx gates the book through the service', { skip: !haveDocker && 'docker or nginx:alpine missing' }, async () => {
  const s = await stack();
  try {
    const anon = await s.get('/book/');
    assert.equal(anon.status, 302); assert.equal(new URL(anon.headers.get('location')!, 'http://h').pathname, '/book/invite-needed/');
    const invite = await s.get('/book/invite-needed/');
    assert.equal(invite.status, 200); assert.equal(await invite.text(), 'need an invite\n');
    assert.equal((await s.get('/book/_auth/check')).status, 404);   // internal: only nginx asks it
    const { token } = s.store.createInvite({ kind: 'personal', name: 'Anna' });
    const r = await s.get(`/book/_auth/redeem?t=${token}`);
    assert.equal(r.status, 303);
    const cookie = r.headers.get('set-cookie')!.split(';')[0];
    const page = await s.get('/book/', { cookie });
    assert.equal(page.status, 200); assert.equal(await page.text(), 'the book\n');
    assert.equal(page.headers.get('x-booklight-user'), null);   // identity headers stay inside
    const me = await s.get('/book/_auth/me', { cookie });
    assert.deepEqual(await me.json(), { name: 'Anna', role: 'member', id: 'inv-1' });
  } finally { await s.close(); }
});

test('over plain HTTP the insecure service sets a cookie without Secure', { skip: !haveDocker && 'docker or nginx:alpine missing' }, async () => {
  const s = await stack({ BOOKLIGHT_AUTH_INSECURE: '1', BOOKLIGHT_AUTH_ORIGIN: 'http://x.org' });
  try {
    const { token } = s.store.createInvite({ kind: 'guest' });
    const r = await s.get(`/book/_auth/redeem?t=${token}`);
    assert.ok(!r.headers.get('set-cookie')!.includes('Secure'));
    assert.equal((await s.get('/book/', { cookie: r.headers.get('set-cookie')!.split(';')[0] })).status, 200);
  } finally { await s.close(); }
});

test('open mode: the first request gets the book and a guest cookie', { skip: !haveDocker && 'docker or nginx:alpine missing' }, async () => {
  const s = await stack({ BOOKLIGHT_AUTH_MODE: 'open' });
  try {
    const r = await s.get('/book/');
    assert.equal(r.status, 200); assert.match(r.headers.get('set-cookie') ?? '', /^booklight_session=/);
    const again = await s.get('/book/', { cookie: r.headers.get('set-cookie')!.split(';')[0] });
    assert.equal(again.status, 200); assert.equal(again.headers.get('set-cookie'), null);
  } finally { await s.close(); }
});

test('nginx fails closed when the service is down', { skip: !haveDocker && 'docker or nginx:alpine missing' }, async () => {
  const s = await stack({ BOOKLIGHT_AUTH_MODE: 'open' });
  try {
    await s.stopAuth();
    const r = await s.get('/book/');
    assert.equal(r.status, 500); assert.notEqual(await r.text(), 'the book\n');
  } finally { await s.close(); }
});

test('test_redeem_token_not_in_nginx_logs: an upstream failure on redeem logs no token', { skip: !haveDocker && 'docker or nginx:alpine missing' }, async () => {
  const s = await stack();
  try {
    const { token } = s.store.createInvite({ kind: 'personal', name: 'Anna' });
    await s.stopAuth();
    const r = await s.get(`/book/_auth/redeem?t=${token}`);
    assert.equal(r.status, 502);
    await s.get('/book/_auth/me');   // a non-redeem failure is still logged, so the log is being read
    const logs = s.logs();
    assert.match(logs, /connect\(\) failed/);
    assert.ok(!logs.includes(token), 'token in nginx logs');
  } finally { await s.close(); }
});
